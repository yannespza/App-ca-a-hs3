"""Tecla da luneta (10/12): tira e põe a luneta da arma que está na mão, sem abrir a mochila.

Usuário (10/12 09h44): "liga e desliga, tecla H". Com o jogo na frente e numa reserva, apertar a tecla:
- a arma na mão tem luneta: o app guarda qual era e manda o mod tirar;
- a arma na mão está sem luneta e o app guardou uma para ela: manda pôr de volta.
O mod troca o acessório pelo save (o mesmo caminho da aba Mochila) e guarda e puxa a arma na hora (sem isso o jogo
deixa a arma na mão com o modelo velho e sem o contador de munição; teste no jogo 10/12 09h48, sonda_luneta).
A tecla fica no app (como a da voz): trocar a tecla não pede reabrir o jogo.
"""

import os
import threading
import time

import painel
import voz_cao

TECLA_PADRAO = "H"
ENCAIXE_MIRA = "Cosmetics.Weapons.Attachments.Scope"


def mira_montada(montados, tipo_de):
    """A mira montada na arma (id de loja) entre os acessórios dela, ou None."""
    for a in montados or []:
        if str(tipo_de(a) or "").startswith(ENCAIXE_MIRA):
            return a
    return None


def decidir(arma_id, montados, guardada, tipo_de):
    """("tirar", mira) | ("por", mira) | (None, motivo)."""
    m = mira_montada(montados, tipo_de)
    if m:
        return "tirar", m
    if guardada:
        return "por", guardada
    return None, "essa arma está sem luneta"


class Luneta:
    def luneta_tecla(self):
        t = self.cfg.get("luneta_tecla", TECLA_PADRAO)
        return t if t in voz_cao.TECLAS else None          # "" = desligada

    def luneta_teclas_info(self):
        """Para os Ajustes: as teclas com o que o jogo (ou a voz do cão) já faz com elas e as livres."""
        acoes, do_jogo = voz_cao.ler_teclas_jogo(self.caminho("teclas_jogo.txt"))
        ocup = voz_cao.teclas_ocupadas(acoes)
        if self.cfg.get("voz_cao"):
            ocup.setdefault(voz_cao.tecla_da_config(self.cfg.get("voz_cao_tecla")), "voz do cão (app)")
        t = self.luneta_tecla()
        return {"tecla": t or "", "ocupada": ocup.get(t) if t else None, "livres": voz_cao.teclas_livres(ocup),
                "lidas_do_jogo": do_jogo,
                "teclas": [{"k": k, "rotulo": v[2], "ocupada": ocup.get(k)} for k, v in voz_cao.TECLAS.items()]}

    def cuidar_luneta(self):
        ligado = bool(self.luneta_tecla()) and os.name == "nt"
        t = getattr(self, "_luneta_thread", None)
        if ligado and not (t and t.is_alive()):
            self._luneta_parar = False
            self._luneta_thread = threading.Thread(target=self._luneta_laco, daemon=True)
            self._luneta_thread.start()
        elif not ligado and t and t.is_alive():
            self._luneta_parar = True

    def _luneta_laco(self):
        antes = False
        while not getattr(self, "_luneta_parar", False):
            tecla = self.luneta_tecla()
            if not tecla:
                break
            agora = voz_cao.tecla_foi_apertada(voz_cao.TECLAS[tecla][0])
            if agora and not antes and self.em_reserva() and voz_cao.jogo_na_frente():
                try:
                    r = self.luneta_alternar()
                    if not r.get("ok"):
                        self.aviso_tecla = {"ts": time.time(), "texto": f"Luneta: {r.get('erro')}."}
                except Exception as e:
                    print("luneta:", e)
            antes = agora
            time.sleep(0.02)

    def _tipo_acessorio(self):
        itens = (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []
        por_id = {i.get("id"): i.get("tipo") for i in itens}
        return lambda a: por_id.get(a)

    def luneta_alternar(self):
        """Tira ou põe a luneta da arma na mão. Devolve {"ok", "acao", "mira", "arma"} ou {"ok": False, "erro"}."""
        if not self.em_reserva():
            return {"ok": False, "erro": "entre numa reserva"}
        item = painel.arma_na_mao(self)
        if not item:
            return {"ok": False, "erro": "pegue a arma na mão"}
        arma = next((a for a in painel.armas_mochila(self) if str(a.get("item") or "").split(":")[-1] == item), None)
        if not arma:
            return {"ok": False, "erro": "não achei essa arma na mochila"}
        aid = arma["id"]
        agora = time.time()
        ult = getattr(self, "_luneta_ult", None)
        if ult and ult["arma"] == aid and agora - ult["ts"] < 6:
            # trocou há pouco: o armas.json do mod ainda pode ser o de antes da troca
            montados = [ult["mira"]] if ult["acao"] == "por" else []
        else:
            montados = ((self.cache.json(self.caminho("armas.json"), None) or {}).get("municao") or {}).get(aid) or []
        guardadas = self.dados.setdefault("lunetas_guardadas", {})
        acao, mira = decidir(aid, montados, guardadas.get(aid), self._tipo_acessorio())
        if not acao:
            return {"ok": False, "erro": mira}
        if not self.enviar_comando([f"luneta {aid} {mira} {acao}"]):
            return {"ok": False, "erro": "o jogo não está aberto"}
        if acao == "tirar":
            guardadas[aid] = mira
        else:
            guardadas.pop(aid, None)
        self.salvar_pendente = True
        self._luneta_ult = {"arma": aid, "mira": mira, "acao": acao, "ts": agora}
        nome = next((i.get("nome") for i in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []
                     if i.get("id") == mira), None) or mira
        self.aviso_tecla = {"ts": agora, "texto": ("Luneta guardada: " if acao == "tirar" else "Luneta de volta: ") + str(nome)}
        print("luneta:", acao, mira, aid)
        return {"ok": True, "acao": acao, "mira": mira, "arma": aid}
