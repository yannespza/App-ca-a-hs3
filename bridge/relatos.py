"""Erros e sugestões: o app envia para uma tabela no Supabase (só inserir); cada instalação lê só os seus relatos
e as respostas (função hs3_meus_relatos, com o token da instalação). Erros automáticos: opcionais, desligados de fábrica.

Tabela public.hs3_relatos (projeto do Banco Imobiliário): tipo erro|sugestao|auto, texto, versao, instalacao, token,
assinatura (dedupe dos automáticos, 1 por dia), dados (jsonb), status, resposta.
"""
import builtins
import hashlib
import json
import platform
import re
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


_PASTA_USUARIO = re.compile(r"([\\/]+(?:Users|Usuários|Usuarios)[\\/]+)[^\\/\r\n\"'<>|:*?]+", re.I)


def sem_nome(v):
    """Tira o nome da pasta do Windows (C:\\Users\\fulano) de tudo o que vai num relato (27/12)."""
    if isinstance(v, str):
        return _PASTA_USUARIO.sub(r"\1***", v)
    if isinstance(v, dict):
        return {k: sem_nome(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [sem_nome(x) for x in v]
    return v


def enviar(inst, token, versao, tipo, texto, dados=None, assinatura=None):
    """Envia um relato. Devolve {"ok": bool, "erro": str?}."""
    texto, dados = sem_nome(texto or ""), sem_nome(dados or {})
    corpo = {"tipo": tipo, "texto": texto.strip()[:4000], "versao": str(versao)[:40], "instalacao": inst,
             "token": token, "assinatura": assinatura, "dados": dados}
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


# ------------------------------------------------------------------ erros do mod e quedas do jogo (04/12)
_ERRO_MOD = re.compile(r"(attempt to|stack traceback|\.lua:\d+:|FALHOU|\berro\b|\berror\b)", re.I)


# 22/12 (revisão): cada linha da pilha de um erro virava um relato separado ("stack traceback:", "...main.lua:2459: in
# function"), e a resposta das sondas de desenvolvimento ("script x.lua: ok ...") também. Só a linha do erro vale: ela
# começa com a data; as de continuação, não.
_SEM_RELATO = re.compile(r"^(?!\d{4}-\d\d-\d\d \d\d:\d\d:\d\d )|^\S+ \S+ script [\w\-]+\.lua: ok\b")


def _assinatura(texto):
    """Mesma assinatura para o mesmo erro (sem números, que mudam: horário, ids, posições)."""
    base = re.sub(r"\d+", "#", texto)[:160]
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:24]


def _fim_texto(caminho, linhas=60, max_bytes=16000):
    try:
        with open(caminho, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - max_bytes))
            return "\n".join(f.read().decode("utf-8", "replace").splitlines()[-linhas:])
    except OSError:
        return ""


class VigiaJogo:
    """Erros do mod (output.txt) e quedas do jogo (%LOCALAPPDATA%\\HS3\\Saved\\Crashes e crash_*.dmp do UE4SS)
    vão sozinhos para os relatos, como os erros do app. Só lê arquivos; nada é enviado com a opção desligada.
    No máximo 1 por tipo de erro por sessão (o servidor guarda 1 por dia). O arquivo .dmp não é enviado."""

    def __init__(self, ligado, quem, versao, pasta_mod, estado, salvar):
        self.ligado, self.quem, self.versao = ligado, quem, versao
        self.salvar = salvar                # grava o config (estado acima)
        self.pasta_mod = pasta_mod          # função: pasta do mod (muda se o usuário trocar)
        self.estado = estado                # função: dict guardado no config (posição lida do log, última queda vista)
        self.vistos = set()

    def instalar(self):
        threading.Thread(target=self._laco, daemon=True, name="vigia_jogo").start()

    def _laco(self):
        time.sleep(30)
        while True:
            try:
                if self.ligado():
                    antes = dict(self.estado())
                    self.passo()
                    if self.estado() != antes:
                        self.salvar()
            except Exception as e:
                print("vigia do jogo:", e)
            time.sleep(60)

    def _enviar(self, texto, dados, ass):
        if ass in self.vistos or len(self.vistos) > 40:
            return
        self.vistos.add(ass)
        inst, token = self.quem()
        enviar(inst, token, self.versao, "auto", texto, {**dados, **sistema()}, ass)

    def passo(self):
        import os
        pasta = self.pasta_mod() or ""
        est = self.estado()
        # 1) linhas novas do registro do mod com cara de erro
        saida = os.path.join(pasta, "output.txt")
        if pasta and os.path.isfile(saida):
            tam = os.path.getsize(saida)
            ini = est.get("log_mod_pos", tam)          # na primeira vez começa do fim: erros antigos não contam
            if tam < ini:
                ini = 0                                # o mod encurta o arquivo ao iniciar
            if tam > ini:
                with open(saida, "rb") as f:
                    f.seek(max(ini, tam - 200000))
                    novas = f.read().decode("utf-8", "replace").splitlines()
                for linha in novas:
                    if _ERRO_MOD.search(linha) and "pagamento repetido" not in linha and not _SEM_RELATO.search(linha):
                        txt = re.sub(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ", "", linha.strip())[:400]
                        self._enviar("Mod: " + txt, {"origem": "mod", "log_mod": _fim_texto(saida, 40)}, _assinatura("mod" + txt))
            est["log_mod_pos"] = tam
        # 2) queda do jogo: pasta nova em Saved\Crashes ou crash_*.dmp novo na pasta do UE4SS
        ultimo = est.get("queda_vista", 0)
        novos = []
        crashes = os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "Crashes")
        ue4ss = os.path.dirname(os.path.dirname(os.path.normpath(pasta))) if pasta else ""
        for base, eh_pasta in ((crashes, True), (ue4ss, False), (os.path.dirname(ue4ss) if ue4ss else "", False)):
            if not base or not os.path.isdir(base):
                continue
            for nome in os.listdir(base):
                cam = os.path.join(base, nome)
                if eh_pasta and not os.path.isdir(cam):
                    continue
                if not eh_pasta and not (nome.lower().startswith("crash") and nome.lower().endswith(".dmp")):
                    continue
                try:
                    m = os.path.getmtime(cam)
                except OSError:
                    continue
                if m > ultimo:
                    novos.append((m, cam))
        if novos:
            m, cam = max(novos)
            if ultimo:                                 # na primeira vez só anota (quedas antigas não contam)
                motivo = ""
                if os.path.isdir(cam):
                    for arq in os.listdir(cam):
                        if arq.lower().endswith((".runtime-xml", ".xml")):
                            t = _fim_texto(os.path.join(cam, arq), 400, 60000)
                            achou = re.search(r"<ErrorMessage>(.*?)</ErrorMessage>", t, re.S)
                            if achou:
                                motivo = achou.group(1).strip()[:300]
                            break
                self._enviar("Jogo fechou sozinho" + (f": {motivo}" if motivo else ""),
                             {"origem": "queda", "quando": time.strftime("%Y-%m-%d %H:%M", time.localtime(m)),
                              "log_ue4ss": _fim_texto(os.path.join(ue4ss, "UE4SS.log"), 80) if ue4ss else "",
                              "log_mod": _fim_texto(saida, 60) if pasta else ""},
                             _assinatura(f"queda{m:.0f}"))
            est["queda_vista"] = max(m, ultimo)
        elif not ultimo:
            est["queda_vista"] = time.time()
