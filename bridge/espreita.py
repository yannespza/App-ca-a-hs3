"""Espreita (06/12, pedido do usuário; substitui as ofertas automáticas de tocaia).

Regras do usuário:
- só espécies de missões ATIVAS (contratos do Earl e contratos dos agentes no jogo), aves e coelhos inclusive;
- caça grande/média: só quando o bicho JÁ está na zona, e só zonas de comer ou beber (descanso nunca);
- aves e coelhos: pelo horário (o chamariz traz as aves; o coelho sai da toca, sempre no mesmo lugar, para comer);
- pelo menos 3 bandos diferentes da mesma espécie por missão (se um não tiver o bicho certo, troca de bando);
- ponto de chegada a ~300 m da zona e ponto da espreita, os dois contra o vento (do lado para onde o vento sopra:
  o vento vem da zona para você); o app diz quantos metros avançar agachado até a distância de tiro;
- estrutura de caça sempre em primeiro lugar como ponto final;
- teleporte direto para o ponto de chegada, com a opção de viagem rápida para um ponto do mapa.
"""
import math
import re
import time

import painel

CHEGADA_M = 300           # a ~300 m o bicho não se espanta com a chegada
MIN_BANDOS = 3
MAX_BANDOS = 5
TIRO_M = {"grande": 150, "medio": 100, "pequeno": 40, "ave": 30}
PORTE_MEDIO = ("Fox", "Bobcat", "Coyote", "Lynx", "Javelina", "Turkey")
# 07/12 00h05 (medido no jogo): predador circula; das zonas com lobo, 2 de 5 esvaziaram em ~4 min reais e as de urso,
# todas em ~7 min. Veado, uapiti, carneiro: 0–5% no meio do horário.
CIRCULA = ("Wolf", "Bear", "Feline", "Fox", "Coyote", "Lynx", "Bobcat", "Cougar")
# 07/12 00h10 (usuário: "os predadores ficam mais nas zonas de descanso; se for o caso, a regra para predadores será
# apenas zonas de descanso") — conferido no jogo (10h20–10h33, horário de descanso deles): lobo 64–66 bichos nas zonas de
# descanso e 0 de 12 zonas esvaziaram; urso 10–11 e 0 de 10; raposa 13 e 1 de 13. Nas de comer/beber os predadores
# esvaziam em minutos. Predador = espreita SÓ em zona de descanso, enquanto dura o horário de dormir da espécie.


def predador(tag):
    return any(k in (tag or "") for k in CIRCULA)
RAIO_NA_ZONA = 120
PAUSA_BANDO_H = 72        # 06/12 23h00 (usuário): bando em que você já fez espreita só volta depois de 3 dias do jogo
PAUSA_BANDO_S = PAUSA_BANDO_H * painel.HORA_JOGO_S     # sem o relógio do jogo: o mesmo em tempo real (18 h)
FICA_MIN_H = 1.35        # 06/12 23h44 (usuário: "11 min é muito curto; uns 20 min"): janela acabando em menos de
#                          ~20 min reais (1,35 h do jogo) fica de fora: o bando está para sair (a 4ª espreita de 06/12
#                          foi às 7h25 numa zona "até 8h"; o bando saiu às 7h36)
SO_PARADO_S = 60          # bicho da simulação que se mexeu há menos disso está de passagem, não "na zona"


# ------------------------------------------------------------------ espécies
def porte(tag):
    t = tag or ""
    if any(k in t for k in painel.AVES_TIRO):
        return "ave"
    if re.search(r"Rabbit|Hare", t):
        return "pequeno"
    if any(k in t for k in PORTE_MEDIO):
        return "medio"
    return "grande"


def por_horario(tag):
    """Aves e coelhos/lebres: o jogo cria na hora, perto de você; a espreita vai pelo horário."""
    return porte(tag) in ("ave", "pequeno")


def _tags_reserva(c):
    return sorted({z.get("especie") for z in c.zonas_ro() if z.get("especie")})


def _casa(tags, t):
    return [x for x in tags if painel._mesma(x, t) or str(x).endswith("." + str(t)) or str(t).endswith("." + str(x))]


def especies_missoes(c):
    """{tag da zona: [missões]} das missões ativas (Earl + contratos do jogo) que pedem essa espécie aqui."""
    tags = _tags_reserva(c)
    if not tags:
        return {}
    out = {}

    def pega(lista_tags, grupo, info):
        achadas = []
        for t in lista_tags or []:
            achadas += _casa(tags, t)
        if not achadas and grupo and grupo != "outro":
            achadas = [t for t in tags if (painel.grupo_de(t)[0] if hasattr(painel, "grupo_de") else None) == grupo]
        for t in dict.fromkeys(achadas):
            lst = out.setdefault(t, [])
            if not any(m["id"] == info["id"] for m in lst):
                lst.append(info)

    try:
        ativas = c.por_status("ativa")
    except Exception:
        ativas = []
    for m in ativas:
        cond = m.get("cond") or {}
        ts = [m.get("especie"), cond.get("especie"), (m.get("tocaia") or {}).get("especie")] + list(m.get("especies") or [])
        info = {"id": m.get("id"), "titulo": m.get("titulo") or "Missão", "de": "Earl"}
        pega([t for t in ts if t], m.get("grupo"), info)
    try:
        jogo = c.contratos_jogo()
    except Exception:
        jogo = []
    for cj in jogo:
        objs = cj.get("objetivos") or []
        if objs and all(o.get("feito") for o in objs):
            continue
        info = {"id": cj.get("id"), "titulo": cj.get("titulo") or "Contrato", "de": cj.get("vendedor") or "Jogo"}
        pega(cj.get("especies"), cj.get("grupo"), info)
    return out


# ------------------------------------------------------------------ 06/12 22h43: o bicho exato da missão (censo)
_CLASSES_TXT = (("adulto maduro", {4}), ("adulto jovem", {2}), ("veterano", {5}), ("maduro", {4, 5}), ("jovem", {0, 1}),
                ("adulto", {3}))


def _req_texto(t):
    t = (t or "").lower()
    r = {}
    if re.search(r"\bmachos?\b", t):
        r["sexo"] = 0
    elif re.search(r"\bf[êe]meas?\b", t):
        r["sexo"] = 1
    for k, cls in _CLASSES_TXT:
        if k in t:
            r["classes"] = cls
            break
    if re.search(r"peso m[íi]nimo|\d+\s*kg", t):
        r["peso"] = True
    return r


def requisitos(c, tag):
    """O que as missões ativas pedem dessa espécie e que o censo sabe conferir (sexo, classe de idade, potencial, o
    animal certo). Lista de dicts; vazia = qualquer um serve (nada para dizer)."""
    out = []
    try:
        ativas = c.por_status("ativa")
    except Exception:
        ativas = []
    tags = [tag]
    for m in ativas:
        cond = m.get("cond") or {}
        ts = [m.get("especie"), cond.get("especie"), (m.get("tocaia") or {}).get("especie")] + list(m.get("especies") or [])
        ok = any(t and _casa(tags, t) for t in ts) or (not any(ts) and m.get("grupo") and painel.grupo_de(tag)[0] == m.get("grupo"))
        if not ok:
            continue
        r = {}
        if cond.get("alvo_id") is not None:
            r["id"] = str(cond["alvo_id"])
        if cond.get("sexo") in ("macho", "femea"):
            r["sexo"] = 0 if cond["sexo"] == "macho" else 1
        if cond.get("idade") == "jovem":
            r["classes"] = {0, 1}
        elif cond.get("idade") == "maduro":
            r["classes"] = {4, 5}
        if isinstance(cond.get("genetica"), (int, float)):
            r["pot_min"] = cond["genetica"]
        if isinstance(cond.get("genetica_max"), (int, float)):
            r["pot_max"] = cond["genetica_max"]
        if r:
            out.append(r)
    try:
        jogo = c.contratos_jogo()
    except Exception:
        jogo = []
    for cj in jogo:
        if not (any(_casa(tags, t) for t in cj.get("especies") or []) or
                (not cj.get("especies") and cj.get("grupo") and painel.grupo_de(tag)[0] == cj.get("grupo"))):
            continue
        for o in cj.get("objetivos") or []:
            if o.get("feito"):
                continue
            r = _req_texto(o.get("texto"))
            if r.get("sexo") is not None or r.get("classes"):
                out.append(r)
    return out


def _censo_bichos(c):
    try:
        import populacao
        pop = c.pop_aqui() or {}
        return pop.get("animais") or {}, populacao, pop
    except Exception:
        return {}, None, {}


def _bate(a, r, populacao, pop, id_):
    if r.get("id") is not None and str(id_) != r["id"]:
        return False
    if r.get("sexo") is not None and a.get("sexo") != r["sexo"]:
        return False
    if r.get("classes"):
        try:
            maior = populacao._maiores(pop).get(a.get("especie"))
            k = populacao.classe_idx(a.get("idade_dias"), a.get("especie"), maior)
        except Exception:
            k = None
        if k is None or k not in r["classes"]:
            return False
    pot = a.get("potencial")
    if r.get("pot_min") is not None and not (isinstance(pot, (int, float)) and pot >= r["pot_min"]):
        return False
    if r.get("pot_max") is not None and not (isinstance(pot, (int, float)) and pot <= r["pot_max"]):
        return False
    return True


def abate_encerra(c, e, ab):
    """07/12 (usuário): a espreita só acaba quando você abate o animal da missão. Bicho de outra espécie, ou da mesma
    espécie sem o que a missão pede (sexo, idade, potencial, o animal exato), não encerra: a espreita continua e o
    relatório de fim não sai. Sem missão pedindo nada além da espécie, vale qualquer um dela."""
    tag = (e or {}).get("especie")
    if not tag or not painel._mesma((ab or {}).get("especie"), tag):
        return False
    reqs = requisitos(c, tag)
    if not reqs:
        return True
    id_ = ab.get("id")
    animais, populacao, pop = _censo_bichos(c)
    a = None
    if animais and id_ is not None:
        a = animais.get(id_) or animais.get(str(id_)) or (animais.get(int(id_)) if str(id_).isdigit() else None)
    if a is None:
        a = ab
    return any(_bate(a, r, populacao, pop, id_) for r in reqs)


def tem_exato(c, ids, reqs, censo=None):
    """Algum dos bichos (ids) atende a alguma exigência da missão?"""
    if not reqs or not ids:
        return False
    animais, populacao, pop = censo or _censo_bichos(c)
    if not animais:
        return False
    for id_ in ids:
        a = animais.get(id_)
        if a is None:
            a = animais.get(str(id_)) if not isinstance(id_, str) else (animais.get(int(id_)) if str(id_).isdigit() else None)
        if a and any(_bate(a, r, populacao, pop, id_) for r in reqs):
            return True
    return False


# ------------------------------------------------------------------ 06/12 22h43: o app aprende com cada espreita
def _hist(c):
    return c.dados.setdefault("espreitas_hist", [])


def historico_zona(c, z):
    k = painel.chave_zona(z)
    nv = c.nivel()
    hs = [x for x in _hist(c) if x.get("zona") == k and x.get("nivel") == nv]
    chegadas = [x["chegou"] for x in hs if isinstance(x.get("chegou"), bool)]
    saidas = sorted(x["saiu_h"] for x in hs if isinstance(x.get("saiu_h"), (int, float)))
    return {"total": len(hs), "com_bicho": sum(chegadas), "conferidas": len(chegadas),
            "saiu_h": saidas[len(saidas) // 2] if len(saidas) >= 2 else None}


def registrar_fim(c, e, fim):
    """Fim da espreita (chamado pelo relatório da tocaia): guarda o que aconteceu, para a próxima."""
    if not e or not e.get("espreita") or e.get("esp_registrada"):
        return
    e["esp_registrada"] = True
    reg = e.get("esp_reg") or {}
    _hist(c).append({"nivel": e.get("nivel"), "zona": painel.chave_zona(e["zona"]), "especie": e.get("especie"),
                     "ts": reg.get("ini_ts") or time.time(), "ini_h": reg.get("ini_h"), "n": reg.get("n"),
                     "chegou": reg.get("chegou"), "saiu_h": reg.get("saiu_h"), "abate": fim == "abate",
                     "estrutura": bool(e.get("estrutura"))})
    del _hist(c)[:-300]
    c.salvar_pendente = True


# ------------------------------------------------------------------ 06/12 22h55: nunca o mesmo bando seguido
def _chave_bando(z):
    return str(z.get("bando_jogo") or z.get("bando") or painel.chave_zona(z))


def _tempo_jogo(c):
    """Horas do jogo contadas pelo app (dia do jogo × 24 + hora); None sem o relógio."""
    h = (c.estado or {}).get("hora")
    d = c.dados.get("dia_jogo") or 0          # ainda não virou nenhum dia: dia 0 (o mesmo que contar_dias usa)
    return d * 24 + h if isinstance(h, (int, float)) and isinstance(d, (int, float)) else None


def _em_pausa(r, agora, tj):
    """3 dias do jogo (passar o tempo e dormir contam); sem o relógio do jogo, 18 h reais."""
    if tj is not None and isinstance(r.get("t_jogo"), (int, float)):
        return -0.01 <= tj - r["t_jogo"] < PAUSA_BANDO_H - 0.01
    return agora - (r.get("ts") or 0) < PAUSA_BANDO_S


def bandos_em_pausa(c, agora=None):
    """Bandos (e zonas) em que você fez espreita há menos de 3 dias do jogo, mais o da espreita em uso."""
    agora = agora or time.time()
    nv = c.nivel()
    tj = _tempo_jogo(c)
    rec = [r for r in c.dados.get("espreitas_recentes") or [] if _em_pausa(r, agora, tj)]
    if len(rec) != len(c.dados.get("espreitas_recentes") or []):
        c.dados["espreitas_recentes"] = rec
    fora = {r.get("bando") for r in rec if r.get("nivel") == nv} | {r.get("zona") for r in rec if r.get("nivel") == nv}
    e = getattr(c, "emboscada_ativa", None)
    if e and e.get("espreita") and isinstance(e.get("zona"), dict):
        fora |= {e.get("bando"), painel.chave_zona(e["zona"])}
    fora.discard(None)
    return fora


def _anotar_recente(c, z):
    tj = _tempo_jogo(c)
    rec = [r for r in c.dados.get("espreitas_recentes") or [] if _em_pausa(r, time.time(), tj)]
    rec.append({"nivel": c.nivel(), "bando": _chave_bando(z), "zona": painel.chave_zona(z), "ts": time.time(), "t_jogo": tj})
    c.dados["espreitas_recentes"] = rec[-200:]
    c.salvar_pendente = True


# ------------------------------------------------------------------ horário
def _intervalos_comer(c, tag, chave="comer"):
    try:
        hs = c.horarios_especies(c.nivel())
        h = painel.horario_especie(hs, tag)
    except Exception:
        h = None
    iv = (h or {}).get(chave) if isinstance(h, dict) else None
    return [tuple(x) for x in iv or [] if isinstance(x, (list, tuple)) and len(x) == 2]


def _dentro(h, a, b):
    return (a <= h < b) if a <= b else (h >= a or h < b)


def janela_agora(c, tag, z, h, chave="comer"):
    """(aberta, fecha_h, abre_em_h): a janela de comer (ou dormir) da espécie (horário do jogo); sem ele, as horas da
    zona."""
    iv = _intervalos_comer(c, tag, chave)
    if iv:
        for a, b in iv:
            if _dentro(h, a, b):
                return True, b % 24, 0.0
        return False, None, min(((a - h) % 24 for a, _ in iv), default=None)
    f = painel._falta(z, h)
    if f == 0:
        hs = {int(x) % 24 for x in painel.horas_da_zona(z)}
        fim = int(h)
        while (fim + 1) % 24 in hs and fim - int(h) < 23:
            fim += 1
        return True, (fim + 1) % 24, 0.0
    return False, None, f


def fica_ate(c, tag, z, h):
    """Até que horas o bando costuma ficar na zona (pelas horas da zona); None se não sabe."""
    hs = {int(x) % 24 for x in painel.horas_da_zona(z) if isinstance(x, (int, float))}
    if int(h) % 24 not in hs:
        return None
    fim = int(h)
    while (fim + 1) % 24 in hs and fim - int(h) < 23:
        fim += 1
    return (fim + 1) % 24


# ------------------------------------------------------------------ pontos
def _estruturas(c):
    try:
        return [p for p in c.pois() if p.get("categoria") in ("estrutura", "torre") and "x" in p]
    except Exception:
        return []


def _outras_zonas_perto(zonas, p, z, raio):
    return [o for o in zonas if abs(o["x"] - p["x"]) < raio * 100 and abs(o["y"] - p["y"]) < raio * 100
            and painel._dist(o, z) > 5 and painel._dist(o, p) < raio]


def pontos(c, z, tag, vp, terr=None, zonas=None, estruturas=None):
    """Ponto de chegada (~300 m contra o vento, seco) e ponto final da espreita (estrutura de caça primeiro; senão
    no chão, na distância de tiro, contra o vento)."""
    zonas = c.zonas_ro() if zonas is None else zonas
    estruturas = _estruturas(c) if estruturas is None else estruturas
    tiro = TIRO_M[porte(tag)]
    vp5 = round(vp / 5) * 5

    def cheiro(p, d):
        return painel._cheiro_chega(p, z, vp, alcance=max(350, d + 60))

    # ponto final: estrutura de caça perto da zona, ao alcance do tiro.
    # 07/12 (usuário: "essa área é que deve priorizar estruturas de caça para eu me posicionar nela para abater";
    # "direção do vento fica a cargo do caçador"): qualquer estrutura ao alcance vale, com qualquer vento; o vento só
    # desempata. Antes só valia a do lado para onde o vento ia (até 70°) e quase sempre caía no chão em lugar ruim.
    final, est = None, None
    melhor = None
    for e in estruturas:
        d = painel._dist(e, z)
        if not (tiro * 0.3 <= d <= tiro * 1.6 + 20) or _outras_zonas_perto(zonas, e, z, 60):
            continue
        rumo = math.degrees(math.atan2(e["y"] - z["y"], e["x"] - z["x"]))
        desvio = abs((rumo - vp + 540) % 360 - 180)
        nota = abs(d - tiro) / max(tiro, 1) * 3 + desvio / 90 + (0.5 if cheiro(e, d) else 0)
        if melhor is None or nota < melhor:
            melhor, est = nota, e
    if est:
        final = {"x": est["x"], "y": est["y"], "z": est.get("z")}
    else:
        cands = []
        for desvio in (0, -15, 15, -30, 30, -45, 45):
            p = painel._ponto(z["x"], z["y"], vp5 + desvio, tiro)
            if painel._na_agua(terr, p):
                continue
            pen = abs(desvio) / 15 + 6 * len(_outras_zonas_perto(zonas, p, z, 60))
            cands.append((pen, p))
        if cands:
            final = min(cands, key=lambda x: x[0])[1]
        else:
            final = painel._seco_mais_perto(terr, painel._ponto(z["x"], z["y"], vp5, tiro),
                                            evitar=lambda q: cheiro(q, tiro)) or painel._ponto(z["x"], z["y"], vp5, tiro)
    d_final = painel._dist(final, z)

    # chegada: ~300 m da zona, contra o vento, seca, fora de outras zonas; na linha do ponto final, se der
    rumo_f = math.degrees(math.atan2(final["y"] - z["y"], final["x"] - z["x"]))
    dist_ch = max(CHEGADA_M, d_final + 120)
    cands = []
    for base, peso in ((rumo_f, 0), (vp5, 1)):
        for desvio in (0, -10, 10, -20, 20, -35, 35):
            ang = base + desvio
            if abs((ang - vp + 540) % 360 - 180) > 60:
                continue
            p = painel._ponto(z["x"], z["y"], ang, dist_ch)
            if painel._na_agua(terr, p):
                continue
            pen = peso + abs(desvio) / 10 + 8 * len(_outras_zonas_perto(zonas, p, z, 120))
            cands.append((pen, p))
    if cands:
        chegada = min(cands, key=lambda x: x[0])[1]
    else:
        p0 = painel._ponto(z["x"], z["y"], vp5, dist_ch)
        chegada = painel._seco_mais_perto(terr, p0, evitar=lambda q: cheiro(q, dist_ch)) or p0
    return {"chegada": {"x": chegada["x"], "y": chegada["y"]},
            "final": {"x": final["x"], "y": final["y"]},
            "estrutura": ({"nome": est.get("nome") or "Estrutura de caça", "categoria": est.get("categoria")} if est else None),
            "dist_final_zona": round(d_final), "dist_chegada_zona": round(painel._dist(chegada, z)),
            "avancar_m": round(painel._dist(chegada, final)), "tiro_m": tiro}


def viagem_rapida(c, chegada, z, vp, pv=None):
    """O ponto de viagem rápida de onde se anda menos até o ponto de chegada (nunca a menos de 300 m da zona, nem
    de onde o vento leva o cheiro até ela)."""
    pv = painel.pontos_viagem(c, c.zonas_ro()) if pv is None else pv
    melhor = None
    for p in pv:
        if painel._dist(p, z) < CHEGADA_M or painel._cheiro_chega(p, z, vp, alcance=400):
            continue
        m = painel._dist(p, chegada) * 1.15
        if m > 3000:
            continue
        if melhor is None or m < melhor["metros"]:
            melhor = {**p, "metros": round(m)}
    if melhor:
        melhor["min_reais"] = max(1, round(painel.segundos_a_pe(c, melhor["metros"]) / 60))
    return melhor


# ------------------------------------------------------------------ quem está na zona
def _na_zona(c, tag, z, vivos, agora, detalhe=False):
    """Quantos bichos da espécie estão na zona agora: à vista do jogo, parados na simulação ou (06/12 23h44, usuário:
    "ofereça tbm quando o bando acabou de chegar na zona") andando mas ACABANDO DE CHEGAR (o ponto mais novo do rastro
    está dentro da zona e mais perto do centro que o anterior). Andando para fora da zona = de passagem, não conta.
    detalhe=True devolve também quantos acabaram de chegar."""
    try:
        import simulacao
        bs = simulacao.bichos(c)
    except Exception:
        bs = {}
    n, ids, chegando = 0, [], 0
    for a in vivos:
        dz = painel._dist(a, z)
        if dz >= RAIO_NA_ZONA:
            continue
        if a.get("fonte") == "simulacao":
            b = bs.get(a.get("id")) or bs.get(str(a.get("id")))
            if b and b.get("mudou") is not None and agora - b["mudou"] < SO_PARADO_S:
                r = b.get("rastro") or []
                if len(r) < 2:
                    continue
                ant = {"x": r[1][0], "y": r[1][1]}
                if painel._dist(ant, z) <= dz + 5:
                    continue                 # andando para fora (ou de lado): de passagem
                chegando += 1
        n += 1
        ids.append(a.get("id"))
    return (n, ids, chegando) if detalhe else (n, ids)


def _hora_txt(h):
    try:
        return painel._hora_txt(h)
    except Exception:
        hh = int(h) % 24
        return f"{hh}h{int(round((h - int(h)) * 60)) % 60:02d}"


PARADO_FORA_S = 180      # 07/12 11h52: fora do horário, só conta o bicho parado na zona há pelo menos 3 min


def _parados(c, ids, agora, min_s=PARADO_FORA_S):
    """Quantos desses bichos estão parados há min_s ou mais (na simulação: o ponto não muda). Bicho que o jogo mostra
    perto de você (sem simulação) conta como parado: o _na_zona já tirou quem anda para fora."""
    try:
        import simulacao
        bs = simulacao.bichos(c)
    except Exception:
        bs = {}
    n = 0
    for i in ids or []:
        b = bs.get(i) or bs.get(str(i))
        if not b:
            n += 1
            continue
        ref = b.get("mudou") or b.get("desde") or agora
        if agora - ref >= min_s:
            n += 1
    return n


# ------------------------------------------------------------------ opções
def opcoes(c):
    """As espreitas de agora, por espécie das missões ativas: ≥3 bandos diferentes quando houver."""
    st = c.estado or {}
    pos, h = st.get("pos"), st.get("hora")
    if not c.em_reserva() or not isinstance(pos, dict) or not isinstance(h, (int, float)):
        return {"ok": False, "erro": "Entre numa reserva para ver as espreitas.", "lista": []}
    vp = painel._vento_para(c)
    if vp is None:
        return {"ok": False, "erro": "O jogo ainda não mandou o vento.", "lista": []}
    alvos = especies_missoes(c)
    if not alvos:
        return {"ok": True, "lista": [], "sem_missao": True}
    zonas = c.zonas_ro()
    try:
        cansadas = c.zonas_cansadas()
    except Exception:
        cansadas = []
    try:
        terr = painel.rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    except Exception:
        terr = None
    estruturas = _estruturas(c)
    pv = painel.pontos_viagem(c, zonas)
    agora = time.time()
    pausa = bandos_em_pausa(c, agora)
    lista = []
    for tag, missoes_ in alvos.items():
        hor = por_horario(tag)
        pred = predador(tag) and not hor
        tipos_ok = ("Sleeping",) if pred else ("Eating", "Drinking")
        janela = "dormir" if pred else "comer"
        zs = [z for z in zonas if z.get("especie") == tag
              and ((hor and z.get("tipo") != "Sleeping") or (not hor and z.get("tipo") in tipos_ok))
              and not any(painel._dist(z, k) < 50 for k in cansadas)
              and _chave_bando(z) not in pausa and painel.chave_zona(z) not in pausa]
        if not zs:
            continue
        cands = []
        if hor:
            for z in zs:
                aberta, fecha, abre_em = janela_agora(c, tag, z, h)
                if abre_em is None or (not aberta and abre_em > 1.5):
                    continue
                if aberta and fecha is not None and (fecha - h) % 24 < FICA_MIN_H:
                    continue                      # aves/coelhos: a janela de comer está acabando
                cands.append({"z": z, "aberta": aberta, "fecha": fecha, "abre_em": abre_em, "n": None,
                              "resta": ((fecha - h) % 24) if aberta and fecha is not None else None,
                              "dist": painel._dist(pos, z)})
        else:
            vivos = painel._vivos_da(c, tag)
            por_bando = {}
            for z in zs:
                n, ids, chegando = _na_zona(c, tag, z, vivos, agora, detalhe=True)
                if not n:
                    continue
                k = z.get("bando_jogo") or z.get("grupo") or painel.chave_zona(z)
                # 07/12 00h05 (medido no jogo aberto, 13 leituras da simulação das 9h06 às 9h46): o bando sai aos
                # poucos a partir de ~20 min (de jogo) antes do FIM do horário de comer DA ESPÉCIE (veado 9h41) e segue
                # saindo depois; no meio do horário quase nenhuma zona esvazia. Vale o fim desse horário (o do jogo),
                # não as horas arredondadas da zona.
                aberta_j, fim_j, _ = (janela_agora(c, tag, z, h, janela) if _intervalos_comer(c, tag, janela)
                                      else (False, None, None))
                fecha, aprendeu = (fim_j if aberta_j and fim_j is not None else fica_ate(c, tag, z, h)), False
                hh_ = historico_zona(c, z)
                if hh_.get("saiu_h") is not None:
                    fecha, aprendeu = hh_["saiu_h"], True
                resta = ((fecha - h) % 24) if fecha is not None else None
                sabe_horario = bool(_intervalos_comer(c, tag, janela)) or bool(painel.horas_da_zona(z))
                fora_horario = False
                if resta is not None and resta < FICA_MIN_H:
                    continue                      # o horário da zona acaba em menos de ~20 min: chegaria sem ninguém
                if resta is None and sabe_horario:
                    # 07/12 08h (dois carneiros que saíram antes de o usuário chegar): fora do horário = de passagem.
                    # 07/12 11h52 (usuário: "havia marcações nas zonas de comer de veado, com animais, e não havia
                    # espreita"): bicho PARADO na zona há uns minutos não está de passagem; vira oferta, com o aviso de
                    # que está fora do horário e pode sair. Andando (chegando ou saindo) continua de fora.
                    if _parados(c, ids, agora) < 1:
                        continue
                    fora_horario = True
                if k not in por_bando or n > por_bando[k]["n"]:
                    por_bando[k] = {"z": z, "n": n, "ids": ids, "chegando": chegando, "aberta": True, "fecha": fecha,
                                    "fora_horario": fora_horario,
                                    "aprendeu": aprendeu, "abre_em": 0.0, "resta": resta, "dist": painel._dist(pos, z)}
            cands = list(por_bando.values())

        # 06/12 23h44 (usuário: "classifique a ordem das espreitas pelo tempo que ainda resta, do maior pro menor"):
        # 1º quem está na zona agora (aves/coelhos que ainda vão sair ficam depois), 2º o tempo que resta (maior primeiro;
        # sem horário conhecido, depois), 3º estrutura de caça, 4º mais bichos, 5º o que as suas espreitas ensinaram
        def ordem(v):
            hist = v.get("nota_hist", 0.5)
            return (0 if v["aberta"] else 1, v["resta"] is None, -round(v["resta"] or 0, 2),
                    v.get("pt") is not None and v["pt"]["estrutura"] is None, -(v.get("n") or 0), -round(hist, 1),
                    (v.get("abre_em") or 0), v["dist"])

        cands.sort(key=ordem)
        vistos_b, pre = set(), []
        for v in cands:
            k = v["z"].get("bando_jogo") or painel.chave_zona(v["z"])
            if k in vistos_b:
                continue
            vistos_b.add(k)
            v["pt"] = pontos(c, v["z"], tag, vp, terr, zonas, estruturas)
            v["hist"] = historico_zona(c, v["z"])
            hh = v["hist"]
            v["nota_hist"] = (hh["com_bicho"] + 1) / (hh["conferidas"] + 2) if hh["conferidas"] else 0.5
            pre.append(v)
            if len(pre) >= 15:
                break
        escolhidos = sorted(pre, key=ordem)[:MAX_BANDOS]
        # o bicho exato da missão (censo): se um bando fora dos 5 tem, ele entra no lugar do último. O app NÃO diz qual.
        reqs = [] if hor else requisitos(c, tag)
        exato = False
        if reqs:
            censo = _censo_bichos(c)
            if any(tem_exato(c, v.get("ids"), reqs, censo) for v in escolhidos):
                exato = True
            else:
                fora = next((v for v in pre if v not in escolhidos and tem_exato(c, v.get("ids"), reqs, censo)), None)
                if fora is None:
                    for v in cands:
                        if v in pre or v["z"].get("bando_jogo") in {x["z"].get("bando_jogo") for x in escolhidos if x["z"].get("bando_jogo")}:
                            continue
                        if tem_exato(c, v.get("ids"), reqs, censo):
                            v["pt"] = pontos(c, v["z"], tag, vp, terr, zonas, estruturas)
                            v["hist"] = historico_zona(c, v["z"])
                            fora = v
                            break
                if fora is not None:
                    if len(escolhidos) >= MAX_BANDOS:
                        escolhidos[-1] = fora
                    else:
                        escolhidos.append(fora)
                    exato = True
                    fora.setdefault("nota_hist", 0.5)
                    escolhidos.sort(key=ordem)    # na mesma ordem dos outros: a posição não entrega qual bando é
        bandos = []
        for i, v in enumerate(escolhidos):
            z = v["z"]
            pt = v["pt"]
            hh = v.get("hist") or {}
            vr = viagem_rapida(c, pt["chegada"], z, vp, pv)
            fecha, aprendeu = v.get("fecha"), v.get("aprendeu")
            resta_min = round(v["resta"] * painel.HORA_JOGO_S / 60) if v.get("resta") is not None else None
            resta_txt = f" · resta ~{resta_min} min" if resta_min is not None else ""
            if hor:
                quando = (f"comendo agora, até {_hora_txt(fecha)}{resta_txt}" if v["aberta"] and fecha is not None
                          else "no horário de comer" if v["aberta"]
                          else f"sai para comer às {_hora_txt((h + v['abre_em']) % 24)}")
            else:
                chegou = v.get("chegando") or 0
                quem = (f"{v['n']} na zona agora" if not chegou else
                        f"{v['n']} na zona ({chegou} acabando de chegar)" if chegou < v["n"] else
                        f"{v['n']} acabando de chegar na zona")
                quando = (quem + (f", costuma ficar até {_hora_txt(fecha)}" if fecha is not None else "")
                          + (" (pelas suas espreitas)" if aprendeu else "") + resta_txt
                          + (" · fora do horário de comer: parado agora, mas pode sair a qualquer hora" if v.get("fora_horario") else ""))
            bandos.append({"n": i + 1, "zx": z["x"], "zy": z["y"], "zona": painel.NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                           "tipo": z.get("tipo"), "na_zona": v.get("n"), "aberta": v["aberta"], "quando": quando,
                           "resta_min": resta_min, "chegando": bool(v.get("chegando")),
                           "fecha": _hora_txt(fecha) if fecha is not None else None,
                           "abre_h": None if v["aberta"] or v.get("abre_em") is None else round((h + v["abre_em"]) % 24, 3),
                           "local": "estrutura" if pt["estrutura"] else "chao",
                           "hist": ({"total": hh["total"], "com_bicho": hh["com_bicho"], "conferidas": hh["conferidas"]}
                                    if hh.get("total") else None),
                           "dist": round(painel._dist(pos, z)), **pt,
                           "viagem": ({"nome": vr["nome"], "x": vr["x"], "y": vr["y"], "z": vr.get("z") or 0,
                                       "metros": vr["metros"], "min_reais": vr["min_reais"]} if vr else None)})
        if not bandos:
            continue
        try:
            lic = painel.licenca_ficha(c, tag)
        except Exception:
            lic = None
        lista.append({"especie": tag, "nome": painel.nome_especie(tag) or tag.split(".")[-1], "porte": porte(tag),
                      "predador": predador(tag) and not hor,
                      "por_horario": hor, "missoes": missoes_, "bandos": bandos,
                      "poucos": len(bandos) < MIN_BANDOS, "exato": exato,
                      "exato_peso": exato and any(r.get("peso") for r in reqs), "licenca": lic})
    lista.sort(key=lambda o: (o["por_horario"], -len(o["bandos"]), o["nome"]))
    sem_bicho = [painel.nome_especie(t) or t for t in alvos if t not in {o["especie"] for o in lista}]
    return {"ok": True, "lista": lista, "sem_bicho": sem_bicho, "vento_para": round(vp)}


def _zona_de(c, tag, zx, zy):
    zs = [z for z in c.zonas_ro() if painel._mesma(z.get("especie"), tag)]
    if not zs:
        return None
    z = min(zs, key=lambda z: (z["x"] - zx) ** 2 + (z["y"] - zy) ** 2)
    return z if painel._dist(z, {"x": zx, "y": zy}) < 30 else None


def usar(c, tag, zx, zy):
    """Põe a espreita em uso: o plano da tocaia com a zona e o ponto final fixos, e o ponto de chegada guardado."""
    z = _zona_de(c, tag, zx, zy)
    if not z:
        return {"ok": False, "erro": "Zona não encontrada."}
    vp = painel._vento_para(c)
    if vp is None:
        return {"ok": False, "erro": "O jogo ainda não mandou o vento."}
    try:
        terr = painel.rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    except Exception:
        terr = None
    pt = pontos(c, z, tag, vp, terr)
    pl = painel.emboscada(c, tag, fixo={"zona": {"x": z["x"], "y": z["y"]}, "espera": pt["final"]}, origem=pt["chegada"])
    if not pl.get("ok"):
        return pl
    if getattr(c, "emboscada_ativa", None):
        try:
            painel.relatorio_tocaia(c, c.emboscada_ativa, "trocada")
        except Exception as x:
            print("relatório da espreita anterior:", x)
    _anotar_recente(c, z)
    c.emboscada_ativa = {"criada": time.time(), "nivel": c.nivel(), "especie": tag, "especie_nome": pl["especie_nome"],
                         "bando": _chave_bando(z),
                         "zona": pl["zona"], "espera": pl["espera"], "sair": pl.get("sair_usar") or pl["sair"],
                         "chegada": pl["chegada"], "viagem": None, "rota": pl["rota"], "origem": pl["origem"],
                         "vento_para": pl["vento_para"], "metros": pl["metros"], "passos": pl["passos"],
                         "calc_em": time.time(), "vem_de": pl.get("vem_de"), "missao": None,
                         "espreita": True, "ponto_chegada": pt["chegada"], "estrutura": pt["estrutura"],
                         "avancar_m": pt["avancar_m"], "tiro_m": pt["tiro_m"],
                         "esp_reg": {"ini_ts": time.time(), "ini_h": (c.estado or {}).get("hora"),
                                     "n": _na_zona(c, tag, z, painel._vivos_da(c, tag), time.time())[0]}}
    c.dados["emboscada"] = c.emboscada_ativa
    c.salvar_pendente = True
    c._emb_jogo_em = 0
    pl.update(espreita=True, pontos=pt)
    return pl


def ponto_teleporte(c, e):
    """Onde o teleporte da espreita deixa você: o ponto de chegada refeito com o vento de AGORA (sempre contra o
    vento, seco). Devolve (ponto, virou): virou = o vento girou e o ponto mudou de lado."""
    z = e["zona"]
    vp = painel._vento_para(c)
    ant = e.get("ponto_chegada")
    if vp is None:
        return ant, False
    try:
        terr = painel.rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    except Exception:
        terr = None
    d = max(CHEGADA_M, painel._dist(ant, z) if isinstance(ant, dict) else CHEGADA_M)
    if isinstance(ant, dict) and not painel._cheiro_chega(ant, z, vp, alcance=d + 60) and not painel._na_agua(terr, ant):
        rumo = math.degrees(math.atan2(ant["y"] - z["y"], ant["x"] - z["x"]))
        if abs((rumo - vp + 540) % 360 - 180) <= 60:
            return ant, False
    pt = pontos(c, z, e.get("especie"), vp, terr)
    e["ponto_chegada"] = pt["chegada"]
    return pt["chegada"], True


# ------------------------------------------------------------------ 07/12: teleporte direto para a espreita
TELE_M = 300           # o teleporte deixa você a ~300 m do ponto da espreita
TELE_N = 12            # pontos medidos em volta
ZONA_LONGE_M = 400     # nenhuma etapa da viagem para a menos disto da zona


def candidatos_teleporte(c, e):
    """07/12 (usuário: "devo chegar em qualquer lugar a 300 m da área da espreita"): 12 pontos a ~300 m do ponto da
    espreita, fora da água e nunca mais perto da zona do que o próprio ponto (+50 m), para você andar até o ponto sem
    passar pelos bichos. Estrutura não conta aqui (ela vale no ponto da espreita). A escolha é feita no jogo
    (companion._escolher_chegada_espreita): chão medido primeiro, depois o mais longe da zona."""
    esp, z = e.get("espera"), e.get("zona")
    if not isinstance(esp, dict) or not isinstance(z, dict):
        return []
    try:
        terr = painel.rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    except Exception:
        terr = None
    minimo = painel._dist(esp, z) + 50
    out = []
    for k in range(TELE_N):
        ang = 2 * math.pi * k / TELE_N
        p = {"x": esp["x"] + math.cos(ang) * TELE_M * 100, "y": esp["y"] + math.sin(ang) * TELE_M * 100}
        if painel._na_agua(terr, p) or painel._dist(p, z) < minimo:
            continue
        p["dist_zona"] = round(painel._dist(p, z))
        out.append(p)
    return out


def nota_chegada(cand, chao, visao=None):
    """Ordem de escolha do ponto de chegada: chão medido > mais longe da zona."""
    return (1 if chao else 0, round((cand.get("dist_zona") or 0) / 25))


def ponto_seguro_viagem(zona, a, b, raio_m=ZONA_LONGE_M):
    """07/12: a próxima etapa da viagem (de a para b) não pode parar a menos de raio_m da zona (as etapas em linha
    reta caíam em cima do bando e espantavam). Se cair, empurra o ponto para fora do círculo."""
    if not isinstance(zona, dict):
        return b
    p = {"x": b[0], "y": b[1]}
    d = painel._dist(p, zona)
    if d >= raio_m:
        return b
    dx, dy = b[0] - zona["x"], b[1] - zona["y"]
    if math.hypot(dx, dy) < 1:
        dx, dy = a[0] - zona["x"], a[1] - zona["y"]
    n = math.hypot(dx, dy) or 1.0
    return (zona["x"] + dx / n * raio_m * 100, zona["y"] + dy / n * raio_m * 100)


def aviso_vento_chegada(c, pos, zona):
    """Texto do aviso ao chegar: contra o vento (o seu cheiro não chega à zona) ou a favor (chega). None sem vento."""
    vp = painel._vento_para(c)
    if vp is None or not isinstance(pos, dict) or not isinstance(zona, dict):
        return None
    d = painel._dist(pos, zona)
    if painel._cheiro_chega(pos, zona, vp, alcance=d + 60):
        return f"Você está a favor do vento: ele leva o seu cheiro para a zona, a {round(d)} metros. Vale dar a volta."
    return f"Você está contra o vento: o seu cheiro não vai para a zona, a {round(d)} metros."


# ------------------------------------------------------------------ 06/12 22h43: o bando saiu da zona (aviso falado)
SAIU_S = 45            # zona vazia por 45 s seguidos = o bando saiu
RAIO_SAIU = 150


def vigiar(c, agora=None):
    """Com a espreita em uso: anota a chegada (bicho ainda lá?) e, antes de você chegar ao ponto final, avisa POR VOZ
    se o bando saiu da zona, sugerindo outro bando da mesma espécie (usuário: "pode ser aviso sonoro, com a sugestão de
    ir para outro bando"). Uma vez por espreita."""
    e = getattr(c, "emboscada_ativa", None)
    if not e or not e.get("espreita") or not isinstance(e.get("zona"), dict):
        return None
    pos = (c.estado or {}).get("pos")
    h = (c.estado or {}).get("hora")
    if not isinstance(pos, dict) or not c.em_reserva() or e.get("nivel") != c.nivel():
        return None
    agora = agora or time.time()
    tag, z = e.get("especie"), e["zona"]
    reg = e.setdefault("esp_reg", {})
    vivos = painel._vivos_da(c, tag)
    n = sum(1 for a in vivos if painel._dist(a, z) < RAIO_SAIU)
    if "chegou" not in reg and painel._dist(pos, e["espera"]) <= 25:
        reg["chegou"] = n > 0
        c.salvar_pendente = True
    if por_horario(tag):
        return None
    if n:
        e.pop("vazia_desde", None)
        return None
    if not e.get("vazia_desde"):
        e["vazia_desde"] = agora
        return None
    if agora - e["vazia_desde"] < SAIU_S:
        return None
    if reg.get("saiu_h") is None and isinstance(h, (int, float)):
        reg["saiu_h"] = round(h, 2)
        c.salvar_pendente = True
    if e.get("avisou_saiu") or painel._dist(pos, e["espera"]) <= 40:
        return None
    e["avisou_saiu"] = agora
    nome = painel.nome_especie(tag) or "o bicho"
    sug = None
    try:
        op = opcoes(c)
        esp = next((o for o in op.get("lista") or [] if o["especie"] == tag), None)
        outros = [b for b in (esp or {}).get("bandos") or [] if painel._dist({"x": b["zx"], "y": b["zy"]}, z) > 50]
        if outros:
            b = outros[0]
            sug = {"especie": tag, "n": b["n"], "zx": b["zx"], "zy": b["zy"], "zona": b["zona"], "quando": b["quando"],
                   "local": b["local"], "dist_chegada_zona": b["dist_chegada_zona"]}
    except Exception as x:
        print("espreita (outro bando):", x)
    e["sugestao"] = sug
    if sug:
        texto = (f"O bando de {nome.lower()} saiu da zona da espreita. Sugiro ir para o bando {sug['n']}, "
                 f"na zona de {str(sug['zona'] or '').lower()}.")
    else:
        texto = f"O bando de {nome.lower()} saiu da zona da espreita. Nenhum outro bando de {nome.lower()} está numa zona agora."
    if hasattr(c, "avisar"):
        try:
            c.avisar(texto, titulo="Espreita", sub=nome, icone="trilha", falar=True, card=False)
        except Exception as x:
            print("aviso da espreita:", x)
    return texto
