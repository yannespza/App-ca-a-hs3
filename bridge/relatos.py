"""Erros e sugestões: o app envia para uma tabela no Supabase (só inserir); cada instalação lê só os seus relatos
e as respostas (função hs3_meus_relatos, com o token da instalação). Erros automáticos: opcionais, desligados de fábrica.

Tabela public.hs3_relatos (projeto do Banco Imobiliário): tipo erro|sugestao|auto, texto, versao, instalacao, token,
assinatura (dedupe dos automáticos, 1 por dia), dados (jsonb), status, resposta.
"""
import builtins
import hashlib
import json
import os
import platform
import secrets
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request

URL = "https://obqxbokptruohrgjohuy.supabase.co/rest/v1"
CHAVE = "sb_publishable_igUpiIoVUvw2R4SF7BtsFg_hD-sSTlu"   # chave pública: só insere e chama a função de leitura


def identidade(cfg, salvar):
    """Id e token desta instalação (gerados uma vez e guardados no config)."""
    if not cfg.get("relatos_id") or not cfg.get("relatos_token"):
        cfg["relatos_id"] = "i" + secrets.token_hex(8)
        cfg["relatos_token"] = secrets.token_hex(16)
        salvar()
    return cfg["relatos_id"], cfg["relatos_token"]


def _post(caminho, corpo, prefer=None, timeout=12):
    req = urllib.request.Request(URL + caminho, data=json.dumps(corpo).encode("utf-8"), method="POST")
    req.add_header("apikey", CHAVE)
    req.add_header("Authorization", "Bearer " + CHAVE)
    req.add_header("Content-Type", "application/json")
    if prefer:
        req.add_header("Prefer", prefer)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        txt = r.read().decode("utf-8") or "null"
    return json.loads(txt)


def enviar(inst, token, versao, tipo, texto, dados=None, assinatura=None):
    """Envia um relato. Devolve {"ok": bool, "erro": str?}."""
    corpo = {"tipo": tipo, "texto": (texto or "").strip()[:4000], "versao": str(versao)[:40], "instalacao": inst,
             "token": token, "assinatura": assinatura, "dados": dados or {}}
    if not corpo["texto"]:
        return {"ok": False, "erro": "Escreva alguma coisa."}
    try:
        _post("/hs3_relatos", corpo, prefer="return=minimal")
        return {"ok": True}
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")[:200]
        if "limite" in msg:
            return {"ok": False, "erro": "Muitos envios em pouco tempo. Tente de novo daqui a pouco."}
        return {"ok": False, "erro": f"O servidor recusou ({e.code})."}
    except Exception:
        return {"ok": False, "erro": "Sem internet ou servidor fora do ar. Tente de novo mais tarde."}


def meus(inst, token):
    try:
        return {"ok": True, "relatos": _post("/rpc/hs3_meus_relatos", {"p_instalacao": inst, "p_token": token}) or []}
    except Exception:
        return {"ok": False, "relatos": [], "erro": "Não deu para buscar as respostas agora (sem internet?)."}


def fim_do_log(caminho, linhas=60):
    try:
        with open(caminho, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 12000))
            txt = f.read().decode("utf-8", "replace")
        return "\n".join(txt.splitlines()[-linhas:])
    except OSError:
        return ""


def sistema():
    return {"os": platform.platform(), "python": sys.version.split()[0], "frozen": bool(getattr(sys, "frozen", False))}


# ------------------------------------------------------------------ erros automáticos (opcional)
class Vigia:
    """Pega as exceções que o app já registra com print("contexto:", erro) e as não tratadas,
    e manda um relato "auto" (no máximo 1 por tipo de erro por sessão; o servidor guarda 1 por dia)."""

    def __init__(self, ligado, quem, versao):
        self.ligado, self.quem, self.versao = ligado, quem, versao   # ligado(): bool; quem(): (inst, token)
        self.vistos = set()
        self.fila = []
        self._print = builtins.print
        self._lock = threading.Lock()

    def instalar(self):
        orig = self._print

        def novo_print(*args, **kw):
            orig(*args, **kw)
            try:
                exc = next((a for a in args if isinstance(a, BaseException)), None)
                if exc is not None:
                    ctx = " ".join(str(a) for a in args if not isinstance(a, BaseException)).strip().rstrip(":")
                    self.registrar(ctx or "erro", exc)
            except Exception:
                pass
        builtins.print = novo_print

        ganchos_antigos = sys.excepthook

        def gancho(t, v, tb):
            try:
                self.registrar("não tratado", v, tb)
            finally:
                ganchos_antigos(t, v, tb)
        sys.excepthook = gancho
        if hasattr(threading, "excepthook"):
            th_antigo = threading.excepthook

            def gancho_th(a):
                try:
                    self.registrar(f"thread {getattr(a.thread, 'name', '')}", a.exc_value, a.exc_traceback)
                finally:
                    th_antigo(a)
            threading.excepthook = gancho_th
        threading.Thread(target=self._enviar_fila, daemon=True, name="relatos").start()

    def registrar(self, ctx, exc, tb=None):
        if not self.ligado():
            return
        tipo = type(exc).__name__
        msg = str(exc)[:300]
        ass = hashlib.sha1(f"{ctx}|{tipo}|{msg[:80]}".encode("utf-8")).hexdigest()[:24]
        with self._lock:
            if ass in self.vistos or len(self.vistos) > 50:
                return
            self.vistos.add(ass)
            pilha = "".join(traceback.format_exception(type(exc), exc, tb or exc.__traceback__))[-3000:]
            self.fila.append({"ctx": ctx[:120], "tipo": tipo, "msg": msg, "pilha": pilha, "ass": ass, "ts": time.time()})

    def _enviar_fila(self):
        while True:
            time.sleep(15)
            with self._lock:
                fila, self.fila = self.fila, []
            for e in fila:
                try:
                    inst, token = self.quem()
                    enviar(inst, token, self.versao, "auto", f"{e['ctx']}: {e['tipo']}: {e['msg']}",
                           {"pilha": e["pilha"], **sistema()}, e["ass"])
                except Exception:
                    pass
