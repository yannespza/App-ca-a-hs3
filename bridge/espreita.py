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
MAX_BANDOS = 8           # 07/12 22h15: as zonas com bicho mais perto de você (a do bicho da missão entra sempre)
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
PASSO_PASSAGEM_M = 40     # 07/12 12h12: mexeu menos que isso entre dois pontos da simulação = pastando, não passando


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
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*kg", t)       # 08/12: "peso mínimo de 48 kg" → 48.0
        if m and "mínimo" in t or m and "minimo" in t:
            r["peso_min"] = float(m.group(1).replace(",", "."))
    return r


# ------------------------------------------------------------------ 08/12: peso que a espécie alcança (seus abates)
def pesos_vistos(c):
    """{(espécie, sexo, classe de idade): [pesos em kg]} dos abates do caçador (o jogo dá peso, sexo e classe no abate).
    É o que o app sabe sobre peso: o censo do save não tem."""
    ab = (c.dados or {}).get("abates") or []
    try:
        import populacao
        do_save = populacao.ABATES_SAVE          # 08/12: todos os abates da carreira, lidos do save (peso, sexo, classe)
    except Exception:
        do_save = []
    cache = c.__dict__.get("_pesos_vistos")
    if cache and cache[0] == (len(ab), len(do_save)):
        return cache[1]
    out = {}
    ids_save = {a.get("id") for a in do_save}
    for a in list(do_save) + [a for a in ab if a.get("id") not in ids_save]:
        p, k = a.get("peso_kg"), a.get("faixa_idade")
        if isinstance(p, (int, float)) and p > 0 and isinstance(k, int) and a.get("sexo") in (0, 1) and a.get("especie"):
            out.setdefault((a["especie"], a["sexo"], k), []).append(float(p))
    c.__dict__["_pesos_vistos"] = ((len(ab), len(do_save)), out)
    return out


def peso_alcanca(c, especie, sexo, k, minimo):
    """Um bicho dessa espécie, sexo e classe pode pesar `minimo` kg? True/False pelos seus abates; None sem abate
    nenhum desse tipo (não dá para saber: vale como "pode"). Folga de 10% (20% com um abate só)."""
    v = pesos_vistos(c).get((especie, sexo, k)) if c is not None else None
    if not v:
        return None
    return max(v) * (1.10 if len(v) >= 2 else 1.20) >= minimo


def requisitos(c, tag):
    """O que as missões ativas pedem dessa espécie e que o censo sabe conferir (sexo, classe de idade, potencial, o
    animal certo). Lista de dicts; vazia = qualquer um serve (nada para dizer)."""
    out, qualquer = [], False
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
        else:
            qualquer = True          # 07/12 23h33: uma missão que aceita qualquer um da espécie libera todos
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
            else:
                qualquer = True
    return [] if qualquer else out


def _censo_bichos(c):
    try:
        import populacao
        if hasattr(c, "calibrar_regua"):
            c.calibrar_regua()
        pop = c.pop_aqui() or {}
        return pop.get("animais") or {}, populacao, pop
    except Exception:
        return {}, None, {}


def ao_vivo(c):
    """08/12: {id: bicho} dos bichos carregados perto de você para os quais o jogo deu peso, classe de idade, dias e
    sexo (mod: AnimalCosmeticsComponent, sem precisar do binóculo). É o dado exato; o censo do save é a estimativa."""
    try:
        base = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        return {}
    cache = c.__dict__.get("_esp_ao_vivo")
    if cache and cache[0] is base:
        return cache[1]
    out = {str(a.get("id")): a for a in base if isinstance(a.get("peso_kg"), (int, float)) and a["peso_kg"] > 0
           and a.get("comp") != "Dead"}      # 08/12: morto de velho não é bicho de missão
    c.__dict__["_esp_ao_vivo"] = (base, out)
    return out


def _com_vivo(c, a, id_):
    """O registro do censo com o que o jogo deu ao vivo por cima (peso, classe, dias, sexo)."""
    v = ao_vivo(c).get(str(id_)) if c is not None else None
    if not v:
        return a
    b = dict(a or {})
    b.setdefault("especie", v.get("especie"))
    for k in ("peso_kg", "faixa_idade", "idade_dias", "sexo", "genetica"):
        if v.get(k) is not None:
            b[k] = v[k]
    return b


def _bate(a, r, populacao, pop, id_, c=None):
    if r.get("id") is not None and str(id_) != r["id"]:
        return False
    if r.get("sexo") is not None and a.get("sexo") != r["sexo"]:
        return False
    k = None
    if r.get("classes") or r.get("peso_min"):
        try:
            maior = populacao._maiores(pop).get(a.get("especie"))
            # abate: a classe que o jogo deu (faixa_idade); censo: pela idade real
            k = populacao.classe_idx(a.get("idade_dias"), a.get("especie"), maior, faixa_jogo=a.get("faixa_idade"))
        except Exception:
            k = None
    if r.get("classes") and (k is None or k not in r["classes"]):
        return False
    # 08/12 (missão "jovem com peso mínimo de 48 kg": o app contava as fêmeas jovens, que pesam 32 kg): no abate o
    # jogo dá o peso; no censo não há peso, então sai quem, pelos seus abates, não chega lá (mesma espécie, sexo e classe)
    if r.get("peso_min"):
        if isinstance(a.get("peso_kg"), (int, float)) and a["peso_kg"] > 0:
            if a["peso_kg"] < r["peso_min"]:
                return False
        elif k is not None and peso_alcanca(c, a.get("especie"), a.get("sexo"), k, r["peso_min"]) is False:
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
    # o que o jogo deu no abate (peso, classe, dias, sexo) vale mais que o censo
    a = dict(a or {}, **{k: ab[k] for k in ("especie", "peso_kg", "faixa_idade", "idade_dias", "sexo") if ab.get(k) is not None})
    return any(_bate(a, r, populacao, pop, id_, c) for r in reqs)


def quem_na_zona(c, ids, censo=None, reqs=None):
    """07/12 22h55 (usuário: "a espreita que dizia ter o veado da missão tinha só 1 macho adulto"): quem são os bichos
    da zona pelo censo do save: sexo e classe de idade de cada um (sem o censo: só quantos)."""
    animais, populacao, pop = censo or _censo_bichos(c)
    out = []
    for id_ in ids or []:
        a = animais.get(id_) if animais else None
        if a is None and animais:
            a = animais.get(str(id_)) if not isinstance(id_, str) else (animais.get(int(id_)) if str(id_).isdigit() else None)
        a = _com_vivo(c, a, id_)
        if not a:
            out.append({"id": str(id_), "sexo": None, "classe": None})
            continue
        try:
            maior = populacao._maiores(pop).get(a.get("especie")) if pop else None
            k = populacao.classe_idx(a.get("idade_dias"), a.get("especie"), maior, faixa_jogo=a.get("faixa_idade"))
        except Exception:
            k = None
        out.append({"id": str(id_), "sexo": a.get("sexo"), "classe": populacao.CLASSES[k] if k is not None else None,
                    "idade_dias": a.get("idade_dias"),
                    "peso_kg": round(a["peso_kg"], 1) if isinstance(a.get("peso_kg"), (int, float)) else None,
                    "serve": bool(reqs) and any(_bate(a, r, populacao, pop, id_, c) for r in reqs)})
    return out


def virada_ano_h(c):
    """Horas do jogo até a virada de ano dos bichos (todos ganham 1 ano de uma vez; um ano deles = 3 dias do jogo).
    Pelo cabeçalho do save (populacao.ano_do_bloco) e a data/hora do jogo de agora. None se não dá para saber."""
    try:
        import calendar
        ano = (c.pop_aqui() or {}).get("ano")
        st = c.estado or {}
        data, h = (st.get("clima") or {}).get("data"), st.get("hora")
        if not ano or not isinstance(h, (int, float)) or not (isinstance(data, list) and len(data) == 3):
            return None
        agora = calendar.timegm((int(data[0]), int(data[1]), int(data[2]), 0, 0, 0)) * 1000 + h * 3_600_000
        falta = (ano["fim"] - agora) / 3_600_000
        return falta if 0 < falta <= 96 else None
    except Exception:
        return None


def texto_virada(c, reqs):
    """Aviso de que a classe de idade vai mudar logo (missão que pede idade e virada em até 24 h do jogo)."""
    if not any(r.get("classes") for r in reqs or []):
        return None
    falta = virada_ano_h(c)
    if falta is None or falta > 24:
        return None
    reais = falta * painel.HORA_JOGO_S / 60
    quando = f"{falta:.0f} h do jogo" if falta >= 1.5 else f"{falta * 60:.0f} min do jogo"
    return (f"Em {quando} (~{reais:.0f} min reais) todos os bichos ficam um ano mais velhos de uma vez: os jovens de agora "
            "mudam de classe e a lista de quem serve muda.")


def texto_peso(c, tag, reqs):
    """Frase sobre o peso mínimo da missão: o que os seus abates dizem de cada sexo nas classes pedidas. None sem
    exigência de peso em kg."""
    r = next((r for r in reqs or [] if r.get("peso_min")), None)
    if not r:
        return None
    vistos = pesos_vistos(c)
    partes = []
    for sexo, nome, os_, o_ in ((0, "machos", "os seus", "o seu"), (1, "fêmeas", "as suas", "a sua")):
        if r.get("sexo") is not None and r["sexo"] != sexo:
            continue
        v = [p for (e, sx, k), ps in vistos.items() if painel._mesma(e, tag) and sx == sexo
             and (not r.get("classes") or k in r["classes"]) for p in ps]
        if not v:
            partes.append(f"{nome}: você ainda não abateu nenhum dessa idade, o app não sabe o peso")
        elif max(v) * (1.10 if len(v) >= 2 else 1.20) < r["peso_min"]:
            partes.append(f"{nome} não chegam lá ({os_} pesaram até {max(v):.0f} kg) e ficam de fora")
        else:
            partes.append(f"{nome}: {os_} pesaram de {min(v):.0f} a {max(v):.0f} kg" if len(v) > 1 else f"{nome}: {o_} pesou {v[0]:.0f} kg")
    return (f"A missão pede peso mínimo de {r['peso_min']:g} kg. O save não guarda o peso; pelos seus abates, "
            + "; ".join(partes) + ". Confira no binóculo antes de atirar.")


def servem(c, ids, reqs, censo=None):
    """Quantos dos bichos (ids) atendem a alguma exigência da missão (censo)."""
    if not reqs or not ids:
        return 0
    animais, populacao, pop = censo or _censo_bichos(c)
    if not animais and not ao_vivo(c):
        return 0
    n = 0
    for id_ in ids:
        a = animais.get(id_) if animais else None
        if a is None and animais:
            a = animais.get(str(id_)) if not isinstance(id_, str) else (animais.get(int(id_)) if str(id_).isdigit() else None)
        a = _com_vivo(c, a, id_)
        if a and any(_bate(a, r, populacao, pop, id_, c) for r in reqs):
            n += 1
    return n


def tem_exato(c, ids, reqs, censo=None):
    """Algum dos bichos (ids) atende a alguma exigência da missão?"""
    if not reqs or not ids:
        return False
    animais, populacao, pop = censo or _censo_bichos(c)
    if not animais and not ao_vivo(c):
        return False
    for id_ in ids:
        a = animais.get(id_) if animais else None
        if a is None and animais:
            a = animais.get(str(id_)) if not isinstance(id_, str) else (animais.get(int(id_)) if str(id_).isdigit() else None)
        a = _com_vivo(c, a, id_)
        if a and any(_bate(a, r, populacao, pop, id_, c) for r in reqs):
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
        # 08/12 (teste no jogo: o ponto saiu "visão ruim, com um morro no meio" e os vizinhos nem eram olhados): a
        # visão estimada (mata no caminho do olhar, altura, visada medida no jogo quando há) entra na escolha, e o
        # leque vai até 60° de cada lado (ainda fora do caminho do cheiro até a zona).
        try:
            alturas = c.alturas()
        except Exception:
            alturas = None
        cands = []
        for desvio in (0, -15, 15, -30, 30, -45, 45, -60, 60):
            p = painel._ponto(z["x"], z["y"], vp5 + desvio, tiro)
            if painel._na_agua(terr, p) or cheiro(p, tiro):
                continue
            try:
                vj = c.visada(p, z) if hasattr(c, "visada") else None
                nota = painel.visao(terr, alturas, p, z, vj)["nota"]
            except Exception:
                nota = 0.6
            pen = abs(desvio) / 15 + 6 * len(_outras_zonas_perto(zonas, p, z, 60)) + (1 - nota) * 8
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


def ponto_oficial(c, z, vp=None, pv=None):
    """07/12 22h15 (usuário, regra 1 da espreita: "mandar pro teleporte oficial (agentes, cabanas, barracas, torres)
    mais próximo"): o ponto de viagem rápida descoberto mais perto da zona, com altura conhecida. Só fica de fora o
    que está a menos de 120 m da zona (chegaria em cima do bicho). cheiro=True: o vento leva o seu cheiro dali até a
    zona (o app avisa para dar a volta)."""
    pv = painel.pontos_viagem(c, c.zonas_ro()) if pv is None else pv
    melhor = None
    for p in pv:
        if not isinstance(p.get("z"), (int, float)) or not p["z"]:
            continue
        d = painel._dist(p, z)
        if d < 120:
            continue
        if melhor is None or d < melhor["metros"]:
            melhor = {**p, "metros": round(d)}
    if melhor:
        melhor["barraca"] = bool(melhor.get("barraca"))      # barraca sem chegada exata: chega 10 m ao lado
        melhor["cheiro"] = bool(vp is not None and painel._cheiro_chega(melhor, z, vp, alcance=400))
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
                if len(r) >= 2:
                    ant = {"x": r[1][0], "y": r[1][1]}
                    passo = painel._dist(ant, a)
                    # 07/12 12h12 (carneiros pastando na zona de comer e nenhuma espreita): passo curto = pastando, conta.
                    # Só fica de fora quem está ATRAVESSANDO: passo longo (> 40 m) indo para fora da zona.
                    if passo > PASSO_PASSAGEM_M and painel._dist(ant, z) <= dz + 5:
                        continue
                    if passo > PASSO_PASSAGEM_M and painel._dist(ant, z) > dz + 5:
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


def zonas_com_bicho(c, tag, zonas, pos, pausa=()):
    """As zonas da espécie com bicho dentro agora (a mesma leitura dos selos verdes do mapa: bichos a até 120 m do
    centro). Zonas coladas com os mesmos bichos viram uma."""
    vivos = painel._vivos_da(c, tag)
    cands = []
    if not vivos:
        return cands
    # 08/12 (teste no jogo: 4 veados a 5 m do centro de uma zona de comer e a 110–119 m da zona vizinha; a lista
    # trocava de zona conforme a ordem): cada bicho conta só na zona da espécie MAIS PERTO dele (até 120 m). Antes
    # valiam todas as zonas a até 120 m e, entre duas com os mesmos bichos, ficava a primeira da lista.
    # 09/12 (usuário: "o mesmo bando aparece nas duas zonas; para as espreitas a informação tem que ser precisa"):
    # a regra acima ainda dividia um bando parado entre duas zonas (metade mais perto de cada uma). Agora cada bando
    # conta numa zona só, a mesma dos selos verdes do mapa (painel.bichos_por_zona).
    zs = [z for z in zonas if z.get("especie") == tag]
    por_zona = {i: [a.get("id") for a in bs] for i, bs in painel.bichos_por_zona(c, tag, zs, vivos=vivos, raio=RAIO_NA_ZONA).items()}
    for i in sorted(por_zona):
        z, ids = zs[i], por_zona[i]
        cands.append({"z": z, "n": len(ids), "ids": ids, "pausa": _chave_bando(z) in pausa or painel.chave_zona(z) in pausa,
                      "dist": painel._dist(pos, z)})
    return cands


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
    zonas = c.zonas_ro()
    try:
        terr = painel.rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    except Exception:
        terr = None
    estruturas = _estruturas(c)
    pv = painel.pontos_viagem(c, zonas)
    agora = time.time()
    pausa = bandos_em_pausa(c, agora)
    lista = []
    sem_leitura, nao_servem = [], []
    for tag, missoes_ in alvos.items():
        # 07/12 22h15 (usuário, regra 2, "inegociável"): espreita SÓ onde há bicho da missão na zona agora, em qualquer
        # tipo de zona, pela mesma leitura dos selos verdes do mapa (bichos a até 120 m do centro). Sem tipo de zona,
        # sem zona cansada, sem filtro de quem está andando. Coelho e aves o jogo só cria perto de você: sem leitura,
        # sem espreita.
        if por_horario(tag):
            sem_leitura.append(painel.nome_especie(tag) or tag)
            continue
        cands = zonas_com_bicho(c, tag, zonas, pos, pausa)
        if not cands:
            continue
        # regra 3: a zona com o animal exato da missão (censo) aparece marcada e em primeiro
        reqs = requisitos(c, tag)
        censo = _censo_bichos(c) if reqs else None
        # 07/12 22h55 (usuário: "dizia ter o veado da missão e só tinha 1 macho adulto"): todas as 16 zonas de veado
        # tinham algum jovem (1 ano), então a ★ não dizia nada. Agora conta QUANTOS servem para a missão em cada zona
        # e a lista vem por esse número (depois pela distância); o peso o censo não sabe.
        for v in cands:
            v["servem"] = servem(c, v["ids"], reqs, censo) if reqs else 0
            v["exato"] = v["servem"] > 0
        # 07/12 23h33 (usuário: "certifique que a espreita indicará bandos que sirvam de acordo com a missão"): com a
        # missão pedindo sexo, idade, potencial ou o animal certo, só entram as zonas com pelo menos um que serve
        if reqs:
            cands = [v for v in cands if v["servem"] > 0]
            if not cands:
                nao_servem.append(painel.nome_especie(tag) or tag)
                continue
        cands.sort(key=lambda v: (-v["servem"], v["dist"]))
        escolhidos = cands[:MAX_BANDOS]
        bandos = []
        for i, v in enumerate(escolhidos):
            z = v["z"]
            pt = pontos(c, z, tag, vp, terr, zonas, estruturas)
            hh = historico_zona(c, z)
            of = ponto_oficial(c, z, vp, pv)
            quando = f"{v['n']} na zona agora"
            if v["exato"]:
                com_peso = any(r.get("peso") for r in reqs)
                vivo = ao_vivo(c)
                # 08/12: com você perto, o jogo dá o peso de cada bicho carregado: aí o "serve" é certo
                pesado = com_peso and all(str(i) in vivo for i in v["ids"])
                incerto = com_peso and not pesado
                quando = (f"★ {v['servem']} {('pode servir' if v['servem'] == 1 else 'podem servir') if incerto else ('serve' if v['servem'] == 1 else 'servem')}"
                          f" para a missão" + (" (peso: confira no binóculo)" if incerto else " (peso lido no jogo)" if pesado else "")
                          + " · " + quando)
            if v["pausa"]:
                quando += " · você já fez espreita neste bando nos últimos 3 dias"
            bandos.append({"n": i + 1, "zx": z["x"], "zy": z["y"], "zona": painel.NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                           "tipo": z.get("tipo"), "na_zona": v["n"], "aberta": True, "quando": quando, "exato": v["exato"],
                           "quem": quem_na_zona(c, v["ids"], censo or _censo_bichos(c), reqs),
                           "resta_min": None, "chegando": False, "fecha": None, "abre_h": None,
                           "local": "estrutura" if pt["estrutura"] else "chao",
                           "hist": ({"total": hh["total"], "com_bicho": hh["com_bicho"], "conferidas": hh["conferidas"]}
                                    if hh.get("total") else None),
                           "dist": round(painel._dist(pos, z)), **pt,
                           "viagem": ({"nome": of["nome"], "x": of["x"], "y": of["y"], "z": of["z"], "metros": of["metros"],
                                       "min_reais": of["min_reais"], "cheiro": of["cheiro"], "barraca": of["barraca"]} if of else None)})
        try:
            lic = painel.licenca_ficha(c, tag)
        except Exception:
            lic = None
        exato = any(v["exato"] for v in escolhidos)
        lista.append({"especie": tag, "nome": painel.nome_especie(tag) or tag.split(".")[-1], "porte": porte(tag),
                      "predador": False, "por_horario": False, "missoes": missoes_, "bandos": bandos,
                      "poucos": len(bandos) < MIN_BANDOS, "exato": exato,
                      "exato_peso": exato and any(r.get("peso") for r in reqs),
                      "peso_info": texto_peso(c, tag, reqs), "virada_info": texto_virada(c, reqs), "licenca": lic})
    lista.sort(key=lambda o: (o["por_horario"], -len(o["bandos"]), o["nome"]))
    sem_bicho = [painel.nome_especie(t) or t for t in alvos if t not in {o["especie"] for o in lista}
                 and (painel.nome_especie(t) or t) not in sem_leitura and (painel.nome_especie(t) or t) not in nao_servem]
    # 07/12 22h28 (usuário): "ESPREITAS ANIMAIS GERAIS: só as 3 zonas de cada espécie que tenham mais animais (espécie com
    # 1 animal por zona: 3 opções também)". As outras espécies da reserva (as das missões ficam na lista de cima), só
    # as que o app vê (coelho e aves fora), com o ponto de viagem rápida de cada zona.
    gerais = []
    censo_g = _censo_bichos(c)
    for tag in _tags_reserva(c):
        if tag in alvos or por_horario(tag):
            continue
        cands = zonas_com_bicho(c, tag, zonas, pos, pausa)
        if not cands:
            continue
        cands.sort(key=lambda v: (-v["n"], v["dist"]))
        bandos = []
        for i, v in enumerate(cands[:3]):
            z = v["z"]
            of = ponto_oficial(c, z, vp, pv)
            quando = f"{v['n']} na zona agora" + (" · você já fez espreita neste bando nos últimos 3 dias" if v["pausa"] else "")
            bandos.append({"n": i + 1, "zx": z["x"], "zy": z["y"], "zona": painel.NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                           "tipo": z.get("tipo"), "na_zona": v["n"], "aberta": True, "quando": quando, "exato": False,
                           "quem": quem_na_zona(c, v["ids"], censo_g),
                           "dist": round(v["dist"]),
                           "viagem": ({"nome": of["nome"], "x": of["x"], "y": of["y"], "z": of["z"], "metros": of["metros"],
                                       "min_reais": of["min_reais"], "cheiro": of["cheiro"], "barraca": of["barraca"]} if of else None)})
        gerais.append({"especie": tag, "nome": painel.nome_especie(tag) or tag.split(".")[-1], "porte": porte(tag),
                       "geral": True, "bandos": bandos})
    gerais.sort(key=lambda o: o["nome"])
    return {"ok": True, "lista": lista, "gerais": gerais, "sem_missao": not alvos, "sem_bicho": sem_bicho, "nao_servem": nao_servem,
            "sem_leitura": sem_leitura, "vento_para": round(vp)}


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
    perto = [a for a in vivos if painel._dist(a, z) < RAIO_SAIU]
    n = len(perto)
    # 08/12 (usuário: "quero as espreitas funcionando corretamente"): com a missão pedindo sexo, idade, peso ou o animal
    # certo, o que vale é quem SERVE. Se a espreita começou com bicho que serve e agora só sobraram os que não servem,
    # é como o bando ter saído: avisa e sugere outro. (Espreita que já começou sem nenhum que serve fica como estava.)
    so_outros = False
    try:
        reqs = requisitos(c, tag)
    except Exception:
        reqs = []
    if reqs and n:
        ns = servem(c, [a.get("id") for a in perto], reqs)
        if ns:
            reg["servia"] = True
        elif reg.get("servia"):
            so_outros, n = True, 0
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
    saiu = (f"Na zona da espreita só ficaram {nome.lower()}s que não servem para a missão." if so_outros
            else f"O bando de {nome.lower()} saiu da zona da espreita.")
    if sug:
        texto = f"{saiu} Sugiro ir para o bando {sug['n']}, na zona de {str(sug['zona'] or '').lower()}."
    else:
        texto = (f"{saiu} Nenhum outro bando de {nome.lower()} "
                 + ("com bicho que sirva está numa zona agora." if so_outros else "está numa zona agora."))
    if hasattr(c, "avisar"):
        try:
            c.avisar(texto, titulo="Espreita", sub=nome, icone="trilha", falar=True, card=False)
        except Exception as x:
            print("aviso da espreita:", x)
    return texto
