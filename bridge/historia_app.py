"""17/12 (usuário: modo história "A Linhagem"): a parte da história que conversa com o jogo e com a página.
As regras ficam em historia.py (sem jogo); aqui estão a cópia de segurança, a mochila da missão, as pegadas lidas do
jogo, os avisos e os dados da aba.

Pedidos do usuário que mandam aqui:
- INICIAR HISTÓRIA só guarda uma cópia de segurança do save (o jogo tem 1 espaço de save só) e a história é jogada no
  save ativo. O app NÃO troca, apaga nem devolve save nenhum.
- O botão de mochila só mexe no espaço que o caçador escolher (usa a mesma rotina da Mochila do app).
"""
import hashlib
import os
import shutil
import time

import historia
from especies import nome_especie


def _sha(arq):
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


class HistoriaApp:
    SAVE_PARADO_S = 20          # o jogo terminou de gravar (a mesma espera da cópia diária)

    # ------------------------------------------------------------ cópia de segurança
    def historia_pasta_save(self):
        return os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "SaveGames")

    def historia_copia(self):
        """Copia todos os .sav do jogo e os dados da carreira do app para uma pasta própria (fora da limpeza das cópias
        automáticas) e confere arquivo por arquivo. Devolve {"ok", "pasta", "arquivos"} ou {"ok": False, "erro"}."""
        base = self.historia_pasta_save()
        if not os.path.isdir(base):
            return {"ok": False, "erro": "Não achei a pasta de save do jogo neste computador. Abra o jogo uma vez e tente de novo."}
        saves = []
        for conta in sorted(os.listdir(base)):
            d = os.path.join(base, conta)
            if os.path.isdir(d):
                saves += [(conta, n) for n in sorted(os.listdir(d)) if n.lower().endswith(".sav")]
        if not saves:
            return {"ok": False, "erro": "Não achei nenhum save do jogo para copiar."}
        agora = time.time()
        novo = max(os.path.getmtime(os.path.join(base, c, n)) for c, n in saves)
        if agora - novo < self.SAVE_PARADO_S:
            return {"ok": False, "erro": "O jogo está gravando o save agora. Espere uns 30 segundos e toque de novo."}
        pasta = os.path.join(self.pasta_carreira(), "historia_copia_" + time.strftime("%Y-%m-%d_%H%M%S"))
        try:
            for conta, nome in saves:
                os.makedirs(os.path.join(pasta, conta), exist_ok=True)
                shutil.copy2(os.path.join(base, conta, nome), os.path.join(pasta, conta, nome))
            self.salvar_dados_agora()
            for arq in self.arquivos_carreira():
                if os.path.isfile(arq):
                    shutil.copy2(arq, os.path.join(pasta, os.path.basename(arq)))
            for conta, nome in saves:                # relê e compara: cópia que não confere não vale
                a, b = os.path.join(base, conta, nome), os.path.join(pasta, conta, nome)
                if os.path.getsize(a) != os.path.getsize(b) or (os.path.getmtime(a) <= novo and _sha(a) != _sha(b)):
                    raise OSError(f"{nome} não conferiu")
            with open(os.path.join(pasta, "LEIA.txt"), "w", encoding="utf-8") as f:
                f.write("Cópia de segurança feita pelo Painel do Caçador ao iniciar a história \"A Linhagem\".\n"
                        "O app não usa esta pasta para nada: ela existe só para você.\n"
                        "Para voltar a este ponto: feche o jogo e copie os .sav da pasta com números para\n"
                        "%LOCALAPPDATA%\\HS3\\Saved\\SaveGames\\<a mesma pasta com números>.\n")
        except OSError as e:
            shutil.rmtree(pasta, ignore_errors=True)
            return {"ok": False, "erro": f"Não consegui guardar a cópia de segurança ({e}). A história não foi iniciada."}
        print(f"história: cópia de segurança com {len(saves)} saves em {pasta}")
        return {"ok": True, "pasta": pasta, "arquivos": len(saves)}

    # ------------------------------------------------------------ dados para as regras
    def historia_pegadas(self, m):
        """Pegadas da espécie da missão que o jogo já contou nessa reserva (carreira.json do mod), ou None sem leitura."""
        d = self.carreira_jogo()
        if not isinstance(d, dict) or not isinstance(d.get("mapas"), dict):
            return None
        for caminho, v in d["mapas"].items():
            if str(caminho).rstrip("/").endswith("/" + m["nivel"]) and isinstance(v, dict):
                return sum(int(n or 0) for t, n in (v.get("pegadas") or {}).items() if historia._casa(t, m["especie"]))
        return 0

    def historia_ctx(self):
        nomes = {}

        def nome_arma(id_):
            if not nomes:
                try:
                    for c in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []:
                        chave = (c.get("item") or "").split(":")[-1]
                        if chave and c.get("nome"):
                            nomes[chave] = c["nome"]
                except Exception:
                    pass
                nomes.setdefault("", "")
            id_ = str(id_ or "")
            return nomes.get(id_) or id_.replace("ID_", "").replace("_", " ")

        def janela(nivel, especie):
            try:
                hs = self.horarios_especies(nivel)
            except Exception:
                return None
            for t, v in (hs or {}).items():
                if historia._casa(t, especie) and isinstance(v, dict):
                    return [x for x in v.get("comer") or [] if isinstance(x, (list, tuple)) and len(x) == 2]
            return None

        return {"nome_arma": nome_arma, "nome_especie": lambda t: nome_especie(t) or "", "janela": janela,
                "hora": (self.estado or {}).get("hora") if self.em_reserva() else None, "nivel": self.nivel() if self.em_reserva() else None}

    def historia_kit(self, m):
        """Arma e munição que a missão pede, com o que o caçador já tem. Guardado por 10 s (a leitura da mochila é cara)."""
        if not m.get("calibre"):
            return None
        c = getattr(self, "_hist_kit", None)
        if c and c[0] == m["id"] and time.time() - c[1] < 10:
            return c[2]
        r = {"pronto": False, "arma_txt": m.get("arma_txt")}
        try:
            kit = self.dados_kit(m["especie"])
            if kit.get("pronto"):
                serve = []
                for a in kit.get("armas") or []:
                    mu = [x for x in a.get("municoes") or [] if str(x.get("calibre") or "").startswith(m["calibre"])]
                    if mu:
                        serve.append((a, sorted(mu, key=lambda x: not x.get("tem"))[0]))
                # a que já está na mochila; depois a que você tem; depois a mais barata da loja
                serve.sort(key=lambda p: (p[0].get("slot") is None, not p[0].get("tem"), p[0].get("preco") or 0))
                if serve:
                    a, mu = serve[0]
                    r = {"pronto": True, "lida": bool(kit.get("lida")), "arma_txt": m.get("arma_txt"),
                         "arma": {"id": a["id"], "nome": a["nome"], "tem": bool(a.get("tem")), "slot": a.get("slot"), "preco": a.get("preco"),
                                  "imagem": a.get("imagem")},
                         "municao": {"id": mu["id"], "nome": mu["nome"], "tem": bool(mu.get("tem"))},
                         "espacos": [{"n": s["n"], "nome": s.get("nome")} for s in kit.get("slots") or [] if s.get("tipo") == "Inventory.Weapon"],
                         "em_reserva": bool(kit.get("em_reserva"))}
        except Exception as e:
            print("história: kit da missão:", e)
        self._hist_kit = (m["id"], time.time(), r)
        return r

    # ------------------------------------------------------------ página
    def historia_painel(self):
        p = historia.painel(self.dados, self.historia_ctx())
        ms = p.get("missao")
        if ms:
            m = historia.MISSAO[ms["id"]]
            ms["kit"] = self.historia_kit(m)
            ms["mapa"] = os.path.isfile(self.caminho(f"mapa_{m['nivel']}.png"))
            ms["mundo"] = self.historia_mundo(m["nivel"])
        p["jogo"] = {"em_reserva": bool(self.em_reserva()), "nivel": self.nivel(), "mod_parado": bool(getattr(self, "mod_sem_carregar", False))}
        p["copia"] = bool((self.dados.get("historia") or {}).get("copia"))
        return p

    def historia_mundo(self, nivel):
        try:
            import json
            with open(self.caminho(f"mapa_{nivel}.json"), "r", encoding="utf-8") as f:
                return (json.load(f) or {}).get("tamanho_mundo") or 1224000
        except Exception:
            return 1224000

    def historia_acao(self, corpo):
        corpo = corpo or {}
        acao = corpo.get("acao")
        h = historia.estado(self.dados)
        if acao == "iniciar":
            if h["iniciada"]:
                return {"ok": True}
            c = corpo.get("_copia") or self.historia_copia()      # o servidor já fez a cópia fora do cadeado
            if not c.get("ok"):
                return c
            historia.iniciar(self.dados, dia=self.dados.get("dia_jogo", 0), copia=c["pasta"])
            self.salvar_pendente = True
            return {"ok": True, "copia": c["pasta"], "arquivos": c["arquivos"]}
        if not h["iniciada"]:
            return {"ok": False, "erro": "A história ainda não foi iniciada."}
        if acao in ("pausar", "retomar"):
            historia.pausar(self.dados, acao == "pausar")
        elif acao == "ajuda":
            historia.ajuda(self.dados, bool(corpo.get("ligar")))
        elif acao == "mochila":
            m = historia.MISSAO.get((h.get("ativa") or {}).get("id"))
            kit = self.historia_kit(m) if m else None
            if not kit or not kit.get("pronto"):
                return {"ok": False, "erro": "Esta missão não pede arma, ou a lista de armas ainda não foi lida do jogo."}
            self._hist_kit = None
            return self.aplicar_sugestao(m["especie"], {"tipo": "arma", "arma": kit["arma"]["id"], "espaco": corpo.get("espaco"),
                                                        "municao": kit["municao"]["id"]})
        else:
            return {"ok": False, "erro": "Pedido desconhecido."}
        self._snap = None
        self.salvar_pendente = True
        return {"ok": True}

    # ------------------------------------------------------------ ciclo
    def cuidar_historia(self):
        """Passo do ciclo: pegadas da missão de rastro, avisos da história e gravação quando algo mudou."""
        h = self.dados.get("historia")
        if not isinstance(h, dict) or not h.get("iniciada"):
            return
        m = historia.missao_ativa(self.dados)
        if m and m["tipo"] == "rastro" and self.em_reserva():
            total = self.historia_pegadas(m)
            if total is not None:
                historia.avaliar_pegadas(self.dados, total)
        av = h.pop("aviso", None)
        if av and time.time() - (av.get("ts") or 0) < 120:
            self.avisar(av["texto"], titulo="A Linhagem" if av.get("tipo") == "historia_ok" else None, sub="História",
                        tipo="historia", card=av.get("tipo") == "historia_ok")
        a = h.get("ativa") or {}
        assin = (len(h.get("feitas") or {}), a.get("id"), len(a.get("contados") or []), a.get("pegadas"), len(a.get("marcados") or {}),
                 a.get("recomecos"), len(h.get("quase") or []), len(h.get("caminho") or []), h.get("pausada"), a.get("ajuda"),
                 tuple(x.get("status") for x in h.get("pagamentos") or []))
        if assin != getattr(self, "_hist_assin", None):
            if getattr(self, "_hist_assin", None) is not None:
                self.salvar_pendente = True
                self._snap = None
            self._hist_assin = assin
