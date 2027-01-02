"""Animais no lugar certo: Espreita, contratos de ameaça e História (30/12/2026).

Dono (13h09): "3, 7, pensei na espreita tbm... Forçar o animal a ficar na zona escolhida até eu chegar no ponto. Depois o controle
sai e o animal fica por conta." 13h10: "Se o bando não estiver na zona escolhida pelo app, o controle leva eles até lá."

O app só escreve as ordens (guiados.txt); quem anda com os bichos é o mod (Scripts\\guiados.lua e conduzir.lua). Chave em Ajustes,
desligada de fábrica. Uma ordem de cada tipo por vez:
- espreita: segura o bando na zona do plano em uso; sai quando o caçador chega a CHEGOU_M do ponto (com o
  bando já na zona; se ainda não veio, espera ele chegar) e não volta mais para aquele plano;
- ameaca: nas horas da ronda (RONDAS, ou as do contrato), o predador vai ao lugar do contrato, fica uns minutos e vai embora;
- historia: no horário da espécie, os animais da missão ficam na área dela mais perto do círculo; saem com o caçador a PERTO_CENA_M.
Nada disso aparece como regra no guia em PDF (pedido do dono)."""
import math
import os
import re
import time

import ameaca
import compat
import historia
import missoes
from especies import grupo_de

CHEGOU_M = 25                  # do ponto da espreita (a mesma medida de espreita.vigiar)
NOVO_S, ENTREGA_S = 15, 900    # no ponto: notícia do mod só vale com o plano há 15 s; espera o bando até 15 min
PERTO_CENA_M = 150             # da área da missão da História
REARMA_S, REARMA_M = 1200, 500 # História: afastou-se e passou tempo, a área volta a valer
ALCANCE_M = 1100               # o jogo cria os bichos a até uns 800 m; antes disso a ordem não adianta
RONDAS = ((5.0, 8.0), (18.0, 21.0))
A_CADA_S = 2
PEQUENOS = re.compile(r"\.(Bird|Rabbit|Hare|PrairieDog)\b")      # aves e bichos de toca: a condução nunca foi testada com eles
ESPECIES_MAX, IDS_MAX = 12, 40


def _d(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100


def na_janela(h, janelas):
    """A hora do jogo está numa das janelas (ini, fim)? A que passa da meia-noite tem ini > fim."""
    if not isinstance(h, (int, float)):
        return False
    return any((a <= h < b) if a < b else (h >= a or h < b) for a, b in janelas)


def janelas_ameaca(m):
    j = (m.get("cond") or {}).get("janela")
    return (tuple(j),) if j else RONDAS


class Guiados:
    def guiar_ligado(self):
        return self.cfg.get("guiar_animais", False) is True

    def guiar_estado(self, id_):
        """O que o mod está fazendo com a ordem: {"situacao","n","chegaram","longe_m"} ou None (sem notícia dos últimos 30 s)."""
        try:
            with open(self.caminho("guiados_estado.txt"), encoding="utf-8") as f:
                linhas = f.read().splitlines()
            if time.time() - int(linhas[0].split()[1]) > 30:
                return None
            for linha in linhas[1:]:
                p = linha.split("\t")
                if p[0] == id_ and len(p) >= 5:
                    return {"situacao": p[1], "n": int(p[2]), "chegaram": int(p[3]), "longe_m": int(p[4])}
        except (OSError, ValueError, IndexError):
            pass
        return None

    def guiando_espreita(self):
        """O mod está com o bando da espreita (a caminho da zona ou nela)? Aí não vale avisar que saiu nem mudar a espreita."""
        if not self.guiar_ligado():
            return False
        e = getattr(self, "emboscada_ativa", None) or {}
        return not e.get("guia_fim") and (self.guiar_estado("espreita") or {}).get("situacao") in ("vindo", "na_zona")

    # ------------------------------------------------------------ as ordens
    def _guia_espreita(self, pos):
        e = getattr(self, "emboscada_ativa", None)
        if not e or e.get("nivel") != self.nivel() or e.get("guia_fim") or not isinstance(e.get("zona"), dict) or not isinstance(e.get("espera"), dict):
            return None
        if PEQUENOS.search(str(e.get("especie") or "")) or "x" not in e["zona"] or "x" not in e["espera"]:
            return None
        if (e.get("guia_ponto") or _d(pos, e["espera"]) <= CHEGOU_M) and self._guia_entregue(e):
            e["guia_fim"] = time.time()                      # o animal fica por conta dele, e não volta a ser guiado
            self.salvar_pendente = True
            return None
        ids = list(e.get("guia_ids") or [])
        m = next((x for x in self.dados.get("missoes") or [] if x.get("id") == e.get("missao")), None) if e.get("missao") else None
        if ((m or {}).get("cond") or {}).get("alvo_id") is not None:
            ids = [m["cond"]["alvo_id"]]
        return {"id": "espreita", "x": e["zona"]["x"], "y": e["zona"]["y"], "roda": 40, "volta": 90, "segura": 1, "especies": [e["especie"]], "ids": ids}

    def _guia_entregue(self, e):
        """02/01/2027 (teste no Texas): a viagem rápida caiu na própria torre da espreita, "chegou ao ponto" valeu na hora e o bando, a
        280 m da zona, nunca foi buscado. Com o caçador no ponto, a ordem só acaba com o bando na zona (os atrasados têm 2 min), com
        um susto, ou em ENTREGA_S."""
        agora = time.time()
        if not e.get("guia_ponto"):
            e["guia_ponto"] = agora
            self.salvar_pendente = True
        g = (self.guiar_estado("espreita") or {}) if agora - (e.get("criada") or 0) > NOVO_S else {}     # antes, ainda é notícia do plano anterior
        if g.get("situacao") == "na_zona" and (g["chegaram"] >= g["n"] or agora - e.setdefault("guia_veio", agora) > 120):
            return True
        return g.get("situacao") == "susto" or agora - e["guia_ponto"] > ENTREGA_S

    def _guia_ameaca(self, pos, hora):
        for m in self.dados.get("missoes") or []:
            a = m.get("ameaca")
            if m.get("status") != "ativa" or not a or (m.get("reserva") and m["reserva"] != self.reserva()):
                continue
            p = a.get("ponto")
            if not p or not na_janela(hora, janelas_ameaca(m)) or _d(pos, p) > ALCANCE_M:
                continue
            c = m.get("cond") or {}
            esp = [c["especie"]] if c.get("especie") else sorted({z.get("especie") for z in self.zonas_ro() if z.get("especie") and (
                g := grupo_de(z["especie"])[0]) in missoes.PREDADORES and (not m.get("grupo") or g == m["grupo"])})
            if esp:
                ids = [q["id"] for q in ameaca.candidatos(self, m) or [] if q.get("certo")]
                return {"id": "ameaca", "x": p["x"], "y": p["y"], "z": p.get("z"), "roda": 40, "volta": 90, "segura": 0, "especies": esp, "ids": ids}
        return None

    def _guia_historia(self, pos, hora):
        h = self.dados.get("historia")
        if not isinstance(h, dict) or not h.get("iniciada") or h.get("pausada"):
            return None
        m, a = historia.missao_ativa(self.dados), h.get("ativa")
        if not m or not a or m.get("nivel") != self.nivel() or PEQUENOS.search(m["especie"]):
            return None
        c, circ = m.get("cond") or {}, m.get("circulo") or {}
        if c.get("deitado") or "x" not in circ or _d(pos, circ) > circ.get("raio_m", 1200) + ALCANCE_M:
            return None
        janelas = (historia.NOITE,) if c.get("noite") else self.historia_ctx()["janela"](m["nivel"], m["especie"])
        if janelas and not na_janela(hora, janelas):
            return None
        z = self._guia_cena(m, c, circ)
        if not z:
            return None
        g, agora, d = a.setdefault("guia", {}), time.time(), _d(pos, z)
        if g.get("fim"):
            if agora - g["fim"] < REARMA_S or d < REARMA_M:
                return None
            g.pop("fim")
        if d <= PERTO_CENA_M:
            g["fim"] = agora
            self.salvar_pendente = True
            return None
        if d > ALCANCE_M:
            return None
        ids, lago = [], h.get("lago") or {}
        for k, (chave, _nome) in historia.ALVO_LAGO.items():
            if c.get(k) and lago.get(chave) is not None:
                ids = [lago[chave]]
        if not ids and "mesmo_animal" in (m.get("extras") or []) and (h.get("alvo") or {}).get("id") is not None:
            ids = [h["alvo"]["id"]]
        if not ids and (c.get("macho_adulto") or c.get("macho")):
            pop = self.pop_aqui(m["nivel"])
            if pop and pop.get("animais"):
                ids = [b["id"] for b in self._historia_machos(pop, m["especie"]) if c.get("macho") or (b.get("_classe") or 0) >= 3]
        return {"id": "historia", "x": z["x"], "y": z["y"], "roda": 40, "volta": 90, "segura": 1, "especies": [m["especie"]], "ids": ids}

    def _guia_cena(self, m, c, circ):
        """A área da espécie mais perto do meio do círculo, do tipo que a missão pede (senão, de comer)."""
        quer = c.get("zona_tipo") or ["Eating"]
        quer = [quer] if isinstance(quer, str) else quer
        zs = [z for z in self.zonas_ro() if historia._casa(z.get("especie"), m["especie"]) and _d(z, circ) <= circ.get("raio_m", 1200) * 1.3]
        zs = [z for z in zs if z.get("tipo") in quer] or [z for z in zs if z.get("tipo") in ("Eating", "Drinking")]
        return min(zs, key=lambda z: _d(z, circ), default=None)

    # ------------------------------------------------------------ no ciclo
    def cuidar_guiados(self):
        agora = time.time()
        if agora - getattr(self, "_guia_em", 0) < A_CADA_S:
            return
        self._guia_em = agora
        st = self.estado or {}
        pos, hora, ordens = st.get("pos"), st.get("hora"), []
        if self.guiar_ligado() and self.em_reserva() and isinstance(pos, dict) and "x" in pos and "comedouro" not in compat.ruins(self.dados.get("compat")):
            for nome, f in (("espreita", lambda: self._guia_espreita(pos)), ("ameaca", lambda: self._guia_ameaca(pos, hora)),
                            ("historia", lambda: self._guia_historia(pos, hora))):
                try:
                    o = f()
                except Exception as e:
                    print("animais no lugar certo,", nome + ":", repr(e))
                    o = None
                if o:
                    ordens.append(o)
        self._guia_especies = {e for o in ordens for e in o["especies"]}
        if any(o["id"] == "espreita" for o in ordens) and self.guiando_espreita():
            self.emboscada_ativa["guiada"] = True            # não vale para aprender os horários da zona (painel.py)
        self.escrever_guiados(ordens, pos)

    def escrever_guiados(self, ordens, pos):
        if os.name != "nt" and not getattr(self, "simular_windows", False):
            return
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        if not self.em_reserva() and getattr(self, "_guia_escrito", None):
            return                                     # 30/12 17h10: um atraso do app não solta os animais no meio do caminho
        corpo = ""
        for o in ordens:
            z = o.get("z") or self.altura_conhecida(o["x"], o["y"]) or (pos or {}).get("z") or 0
            ids = ",".join(str(i) for i in o["ids"][:IDS_MAX] if re.fullmatch(r"\d+", str(i))) or "-"
            corpo += (f"{o['id']}\t{o['x']:.1f}\t{o['y']:.1f}\t{z:.1f}\t{o['roda']}\t{o['volta']}\t{o['segura']}\t"
                      f"{','.join(o['especies'][:ESPECIES_MAX])}\t{ids}\n")
        caminho = os.path.join(pasta, "guiados.txt")
        chave = (nivel, re.sub(r"(?m)^((?:[^\t]*\t){3})[^\t]*", r"\1", corpo))        # a altura muda com o caçador: não reescreve por ela
        if chave == getattr(self, "_guia_escrito", None) or (not corpo and not os.path.exists(caminho)):
            return                                     # nunca ligou: nada para o mod ler
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"#versao {int(time.time() * 1000)} {nivel}\n{corpo}")
        self._guia_escrito = chave
