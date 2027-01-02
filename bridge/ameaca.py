"""Contratos de predador rondando: só valem na área da ameaça (22/12/2026).

Pedido do usuário: "para casos de predadores rondando, etc, importante que a missão só seja validada na região da ameaça".

- A área é escolhida onde HÁ predador da espécie agora (censo do save + posição ao vivo). Sem a leitura ao vivo (2 a 6 min
  depois de abrir o app), vale uma zona da espécie, trocada pelo lugar de verdade assim que der.
- O abate conta se o animal caiu dentro do círculo (com uma folga para o que ele correu depois do tiro).
- Nunca fica sem saída: contrato aceito com a área vazia por VAZIA_S muda para onde a ameaça está, com aviso.
- Contrato aceito antes desta versão continua com a regra que mostrava.
- Predador com o cão entra (22/12 17h: o motivo do morador era o urso no curral). Ficam de fora: animal marcado (alvo_id),
  troféu, desafio de tiro, do açougueiro, e os que já têm lugar próprio.
"""
import math
import random
import time

import missoes
import simulacao
from especies import grupo_de

RAIO_M = 800
RONDA_M = 750                  # lugar da ronda: até esta distância do meio do círculo (onde o predador estava)
FOLGA_CORRIDA_M = 400          # o que ele correu depois do tiro soma ao raio, até isto
PONTO_M = 400                  # em volta do lugar da ronda (guiados.py leva o predador até lá)
VAZIA_S = 600                  # área sem nenhum predador por tanto tempo: a ameaça mudou de lugar
CUIDAR_S = 20
LUGARES = ("lugar", "acampamento", "npc")
ESTILOS_FORA = ("atirador", "acougueiro")
COND_FORA = ("alvo_id", "lendario", "semana", "sem_abate", "marcar", "visitar", "zonas", "carcaca", "genetica",
             "medalha_min", "zona_tipo", "perto_de", "variedade", "comedouro")


def serve(m):
    """O contrato pede predador por estar rondando (e não por troféu, tiro ou um animal certo)?"""
    c = (m or {}).get("cond") or {}
    return (m.get("tipo") == "combo" and m.get("origem") == "local" and not m.get("tocaia_earl") and not m.get("urgente")
            and not m.get("etapas") and not m.get("especial") and m.get("estilo") not in ESTILOS_FORA
            and not any(k in c for k in COND_FORA)
            and bool(m.get("grupo") in missoes.PREDADORES or c.get("predador") or "perto_presa_m" in c))


def _d(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100


def candidatos(c, m):
    """Posições ao vivo dos predadores que servem ao contrato (None = sem leitura ao vivo agora)."""
    pop, bs = c.pop_aqui(), simulacao.bichos(c)
    if not pop or not bs:
        return None
    cond = m.get("cond") or {}
    mortos = {str(a.get("id")) for a in c.dados.get("abates") or []}
    certos, da_especie = [], []
    for id_, b in bs.items():
        info = (pop.get("animais") or {}).get(id_)
        if not info or str(id_) in mortos:
            continue
        g = grupo_de(info.get("especie"))[0]
        if g not in missoes.PREDADORES or (m.get("grupo") and g != m["grupo"]):
            continue
        if cond.get("especie") and info.get("especie") != cond["especie"]:
            continue
        p = {"x": b["x"], "y": b["y"], "id": id_}
        da_especie.append(p)
        if cond.get("sexo") and info.get("sexo") != (0 if cond["sexo"] == "macho" else 1):
            continue
        if "genetica_max" in cond and (info.get("potencial") or 0) > cond["genetica_max"]:
            continue
        p["certo"] = True
        certos.append(p)
    return certos or da_especie


def dentro(pos, area, folga=0):
    """No mapa, sem a altura: o app não sabe a altura do chão no centro da área."""
    p = area.get("ponto")                            # 30/12: o lugar da ronda também é área da ameaça
    return bool(pos) and (_d(pos, area) <= area.get("raio_m", RAIO_M) + folga or bool(p) and _d(pos, p) <= PONTO_M + folga)


def _poi(c, area):
    """O lugar com nome mais perto do centro, só dos que o jogador já descobriu (até 1,5 km)."""
    perto = [p for p in c.pois() if p.get("categoria") in LUGARES and p.get("descoberto") and isinstance(p.get("x"), (int, float))]
    p = min(perto, key=lambda q: _d(q, area), default=None)
    return p if p and _d(p, area) <= 1500 else None


def _lugar(c, area):
    return (_poi(c, area) or {}).get("nome")


def _hora(h):
    return f"{int(h)}h{int(round((h % 1) * 60)):02d}".replace("h00", "h")


def ronda(c, m):
    """30/12 (dono: a ameaça vai ao lugar na hora marcada; guiados.py): com a chave ligada, o contrato ganha o lugar da ronda
    e diz as horas; desligada, perde os dois. True = mudou."""
    a, liga = m["ameaca"], bool(getattr(c, "guiar_ligado", lambda: False)())
    if liga == bool(a.get("ponto")):
        return False
    if liga:
        # 02/01/2027: o lugar conhecido ficava a até 1,5 km do predador, e de mais de ~850 m ele não vem. Longe demais, a ronda é no
        # meio do círculo, onde ele já está
        p = _poi(c, a) or {}
        p = p if p and _d(p, a) <= RONDA_M else {}
        a["ponto"] = {"x": round(p.get("x", a["x"])), "y": round(p.get("y", a["y"])), "nome": p.get("nome")}
        if isinstance(p.get("z"), (int, float)):
            a["ponto"]["z"] = round(p["z"])
    else:
        a.pop("ponto")
    _texto(m)
    return True


def _texto(m):
    from guiados import janelas_ameaca
    base, p = m.setdefault("desc_base", str(m.get("descricao") or "").rstrip(".")), m["ameaca"].get("ponto")
    m["descricao"] = f"{base}, só na área da ameaça (círculo no mapa)."
    if p:
        horas = " e ".join(f"das {_hora(i)} às {_hora(f)}" for i, f in janelas_ameaca(m))
        m["descricao"] += f" Costuma rondar {p.get('nome') or 'o meio do círculo'} {horas}."


def escolher(c, m):
    """{"x","y","raio_m","estimada","lugar"} ou None."""
    eu = (c.estado or {}).get("pos") or {"x": 0, "y": 0}
    pts = candidatos(c, m)
    faltam = max(1, int(m.get("meta") or 1) - int(m.get("progresso") or 0))
    if pts:
        cheios = [(sum(1 for q in pts if _d(p, q) <= RAIO_M), p) for p in pts]
        alvo = min(faltam, max(n for n, _ in cheios))
        perto = sorted((p for n, p in cheios if n >= alvo), key=lambda p: _d(p, eu))
        p, estimada = random.choice(perto[:4]), False
    else:
        cond = m.get("cond") or {}
        zs = [z for z in c.zonas_ro() if isinstance(z.get("x"), (int, float)) and z.get("grupo") in missoes.PREDADORES
              and (not m.get("grupo") or z.get("grupo") == m["grupo"])
              and (not cond.get("especie") or z.get("especie") == cond["especie"])]
        if not zs:
            return None
        p, estimada = min(zs, key=lambda z: _d(z, eu)), True
    area = {"x": round(p["x"]), "y": round(p["y"]), "raio_m": RAIO_M, "estimada": estimada}
    area["lugar"] = _lugar(c, area)
    return area


def por(c, m, area):
    """Escreve a área no contrato: regra, círculo no mapa e texto."""
    cond = m.setdefault("cond", {})
    cond.pop("perto_presa_m", None)
    m["ameaca"] = area
    onde = f"perto: {area['lugar']}" if area.get("lugar") else "marcada no mapa"
    z = c.altura_conhecida(area["x"], area["y"]) or ((c.estado or {}).get("pos") or {}).get("z") or 0
    m["local"] = {"x": area["x"], "y": area["y"], "z": z, "nome": f"Área da ameaça ({onde}, ~{RAIO_M} m)", "raio_m": area["raio_m"]}
    _texto(m)
    ronda(c, m)


def garantir(c, m):
    """Na hora de aceitar: a área tem de ter predador agora. False = ainda não dá para saber onde eles estão."""
    if not serve(m):
        return True
    a = m.get("ameaca")
    pts = candidatos(c, m)
    if a and (pts is None or any(dentro(p, a) for p in pts)):
        return True
    nova = escolher(c, m)
    if nova:
        por(c, m, nova)
    return bool(m.get("ameaca"))


class Ameacas:
    def cuidar_ameacas(self):
        """No ciclo: ofertas de predador ganham a área; a de contrato aceito acompanha a ameaça; abate fora dela avisa."""
        for m in self.dados.get("missoes") or []:
            sc = m.pop("sem_cao", None) if m.get("status") == "ativa" else None
            if sc:                                   # 22/12: antes o abate sem o cão pedido ficava mudo
                self.salvar_pendente = True
                quem = f" O app viu em campo: {', '.join(sc['caes'])}." if sc.get("caes") else " O app não viu nenhum cão em campo."
                pede = (missoes.CAO_MISSAO.get((m.get("cond") or {}).get("cao_tipo")) or {}).get("cao") or "o cão certo"
                self.avisar(f"Este abate não contou para “{m['titulo']}”: precisa de {pede} junto.{quem}",
                            titulo="Faltou o cão", sub="Contrato", tipo="contrato")
            co = m.pop("sem_comedouro", None) if m.get("status") == "ativa" else None
            if co:                                   # 30/12: contrato com comedouro
                self.salvar_pendente = True
                nome = missoes.COMEDOURO_NOME.get(co.get("modelo"), "certo")
                porque = (f"o comedouro “{nome}” já foi usado neste contrato, e precisa ser outro modelo" if co.get("repetido")
                          else f"não havia um comedouro “{nome}” seu por perto" if co.get("m") is None
                          else f"o animal estava a {co['m']} m do comedouro “{nome}”, e só vale até {missoes.COMEDOURO_M} m")
                self.avisar(f"Este abate não contou para “{m['titulo']}”: {porque}.", titulo="Longe do comedouro" if co.get("m") is not None else "Faltou o comedouro",
                            sub="Contrato", tipo="contrato")
            f = m.pop("fora_area", None) if m.get("status") == "ativa" else None
            if f:
                self.salvar_pendente = True
                longe = f"{f['m']} m" if f["m"] < 1000 else f"{f['m'] / 1000:.1f} km".replace(".", ",")
                self.avisar(f"Este abate não contou para “{m['titulo']}”: foi a {longe} do centro da área da ameaça, e só "
                            f"vale até {f['raio_m']} m.", titulo="Fora da área", sub="Contrato", tipo="contrato")
        agora = time.time()
        if agora - getattr(self, "_ameaca_em", 0) < CUIDAR_S or not self.em_reserva():
            return
        self._ameaca_em = agora
        r = self.reserva()
        for m in self.dados.get("missoes") or []:
            if m.get("reserva") and m["reserva"] != r:
                continue
            if m.get("status") == "oferta" and m.get("ameaca") and serve(m) and ronda(self, m):
                self.salvar_pendente, self._snap = True, None
            if m.get("status") == "oferta" and serve(m):
                a, pts = m.get("ameaca"), candidatos(self, m)
                if a and (pts is None or (not a.get("estimada") and any(dentro(p, a) for p in pts))):
                    continue
                nova = escolher(self, m)
                if nova and (not a or not nova["estimada"]):
                    por(self, m, nova)
                    self.salvar_pendente, self._snap = True, None
            elif m.get("status") == "ativa" and m.get("ameaca"):
                if ronda(self, m):
                    self.salvar_pendente, self._snap = True, None
                self._ameaca_mudou(m, agora)

    def _ameaca_mudou(self, m, agora):
        a, pts = m["ameaca"], candidatos(self, m)
        if not pts:
            return                                   # sem leitura ao vivo (ou nenhum vivo): não mexe
        if any(dentro(p, a) for p in pts):
            a.pop("vazia_desde", None)
            return
        if agora - a.setdefault("vazia_desde", agora) < VAZIA_S:
            return
        nova = escolher(self, m)
        por(self, m, nova)
        self.salvar_pendente, self._snap = True, None
        if (self.dados.get("pino_app") or {}).get("missao") == m["id"]:
            self._pino(m["local"], m["titulo"], m["id"])
        onde = f" O lugar conhecido mais perto agora: {nova['lugar']}." if nova.get("lugar") else ""
        self.avisar(f"A ameaça de “{m['titulo']}” mudou de lugar.{onde} O círculo no mapa já foi atualizado.",
                    titulo="A ameaça mudou", sub="Contrato", tipo="contrato")
