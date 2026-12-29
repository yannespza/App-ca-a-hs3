"""O Earl acha um animal pelo que o caçador descreve: espécie, sexo, faixa de idade, peso e genética (28/12/2026).

28/12 20h44 (usuário: "Sempre que pergunto ao Earl sobre um animal específico, como idade, peso, ele nunca sabe precisar
onde está") e 20h47 ("certifique que ele saiba as faixas de idade dos animais"). O app já lia tudo isso, mas o Earl só
recebia os 25 bichos mais perto, sem idade nem genética, e o pino dele só entendia espécie e sexo.

De onde vem cada coisa:
  * perto (animais.json, do mod): posição, sexo, peso exato, faixa de idade do jogo, dias e genética;
  * longe: sexo, dias e potencial do censo do save; posição aproximada da simulação; o peso é a faixa de quem o app já
    viu da mesma espécie, sexo e idade (o jogo só dá o peso exato de perto);
  * faixas de idade: as seis do jogo. Onde cada uma começa, em dias, sai dos abates e dos animais vistos (idade_vista).
"""
import time

import censo
import espreita
import genetica
import painel
import populacao
from cacapequena import pequeno
from especies import nome_especie

IDADES = [x.lower() for x in populacao.CLASSES]        # filhote, jovem, adulto jovem, adulto, adulto maduro, veterano
FAZENDO = {"Eating": "comendo", "Walking": "andando", "Running": "correndo", "Resting": "descansando", "Sleeping": "dormindo",
           "Drinking": "bebendo", "Idle": "parado", "Idling": "parado", "Fleeing": "fugindo", "Alert": "em alerta"}
SEXO = {0: "macho", 1: "fêmea"}
MEDALHA = {0: "sem medalha", 1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}
CITADO_S = 180                 # "marca esse": vale para o animal citado nos últimos 3 minutos
APRENDE_S = 60


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


# ---------------------------------------------------------------- faixas de idade
def aprender_idades(c, agora=None):
    """Guarda, por espécie e faixa de idade, os dias e os pesos dos animais que o jogo mostrou perto (é o dado exato do
    jogo). dados["idade_vista"][espécie][faixa] = {"dias": [menor, maior], "0": [peso menor, maior], "1": [...]}."""
    agora = agora or time.time()
    if agora - c.__dict__.get("_idade_vista_em", 0) < APRENDE_S:
        return
    c.__dict__["_idade_vista_em"] = agora
    vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    visto = c.dados.setdefault("idade_vista", {})
    mudou = False
    for a in vivos:
        e, k, d, p, s = a.get("especie"), a.get("faixa_idade"), a.get("idade_dias"), a.get("peso_kg"), a.get("sexo")
        if not e or not isinstance(k, int) or not 0 <= k < len(IDADES) or not _num(d) or d <= 0:
            continue
        por = visto.setdefault(e, {})
        # um dia que cairia dentro de outra faixa não entra: a régua não pode se contradizer
        if any((int(q) < k and v["dias"][1] >= d) or (int(q) > k and v["dias"][0] <= d) for q, v in por.items()):
            continue
        mudou = _guardar_peso(c, a, k) or mudou
        v = por.get(str(k))
        if not v:
            v = por[str(k)] = {"dias": [d, d]}
            mudou = True
        for chave, x in (("dias", d), (str(s) if s in (0, 1) else None, p)):
            if chave is None or not _num(x) or x <= 0:
                continue
            x = round(x, 2) if chave != "dias" else int(x)
            f = v.get(chave)
            if not f or x < f[0] or x > f[1]:
                v[chave] = [min(f[0], x), max(f[1], x)] if f else [x, x]
                mudou = True
    if mudou:
        c.dados["idade_vista_n"] = (c.dados.get("idade_vista_n") or 0) + 1
        c.salvar_pendente = True


def _guardar_peso(c, a, k):
    """29/12: (genética, kg) dos animais perto, para a conta do peso. Até 16 por espécie, sexo e faixa, sem repetir iguais."""
    g, p, s = a.get("genetica"), a.get("peso_kg"), a.get("sexo")
    if not _num(g) or not _num(p) or p <= 0 or s not in (0, 1):
        return False
    v = c.dados.setdefault("peso_visto", {}).setdefault(f"{a['especie']}|{s}|{k}", [])
    if len(v) >= 16 or any(abs(x - g) < 0.03 and abs(q / p - 1) < 0.04 for x, q in v):
        return False
    v.append([round(g, 4), round(p, 3)])
    return True


def para_regua(dados):
    """Os animais vistos no formato dos abates, para populacao.calibrar."""
    return [{"especie": e, "faixa_idade": int(k), "idade_dias": d}
            for e, por in (dados.get("idade_vista") or {}).items() for k, v in por.items() for d in set(v.get("dias") or [])]


def _pesos(c, especie, sexo, k):
    """[menor, maior] em kg de quem o app já viu (abates e animais perto) dessa espécie, sexo e faixa; None sem nenhum."""
    v = list(espreita.pesos_vistos(c).get((especie, sexo, k)) or [])
    v += (((c.dados.get("idade_vista") or {}).get(especie) or {}).get(str(k)) or {}).get(str(sexo)) or []
    return [min(v), max(v)] if v else None


def peso_faixa(c, a):
    """(menor, maior) em kg de um animal que não está perto, pela genética dele. None sem nenhum parecido já visto."""
    if a.get("k") is None:
        return None
    f = genetica.peso(espreita.amostras_peso(c, a["especie"], a["sexo"], a["k"]), genetica.de(a))
    if not f:                                          # só a faixa já vista (idade_vista), sem saber a genética de cada um
        f = _pesos(c, a["especie"], a["sexo"], a["k"])
    return tuple(f) if f else None


def _kg(x):
    return f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",") if x < 5 else str(int(round(x)))


def _faixa_kg(f):
    a, b = _kg(f[0]), _kg(f[1])
    return a if a == b else f"{a} a {b}"


def _anos(dias):
    return f"{dias / 365:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def anos_txt(dias):
    t = _anos(dias)
    return t + (" ano" if t in ("0", "1") or t.startswith("0,") else " anos")


faixa_kg = _faixa_kg


def faixas_texto(c, especie, maior=None):
    """{"Jovem": "1 a 2 anos; macho 40 a 52 kg; fêmea 32 a 36 kg", ...} da espécie, para o Earl. None sem base nenhuma."""
    out, medidas = {}, populacao.faixas(especie, maior)
    for k, de, ate in medidas:
        a_ = lambda d: _anos(d) + (" ano" if _anos(d) in ("1", "0") or _anos(d).startswith("0,") else " anos")      # noqa: E731
        t = [f"até {a_(ate)}" if not de and ate else f"{a_(de)} ou mais" if ate is None else f"{_anos(de)} a {a_(ate)}"]
        for s in (0, 1):
            p = _pesos(c, especie, s, k)
            if p:
                t.append(f"{SEXO[s]} {_faixa_kg(p)} kg")
        out[populacao.CLASSES[k]] = "; ".join(t)
    faltam = [n for i, n in enumerate(populacao.CLASSES) if medidas and n not in out]
    if faltam:                                         # espécie que o app viu pouco: não inventa onde a faixa começa
        out[" e ".join(faltam)] = "o app ainda não viu nenhum desta espécie nessa idade"
    return out or None


# ---------------------------------------------------------------- os animais
def todos(c):
    """Todos os animais que o app conhece na reserva: os vistos agora pelo jogo, os de longe com posição aproximada (simulação)
    e os do censo sem posição ("fonte": visto | longe | censo), cada um com a faixa de idade ("k") já resolvida."""
    animais, _, pop = espreita._censo_bichos(c)
    maiores = populacao._maiores(pop) if pop.get("animais") else {}
    marc = c.dados.get("marcados") or {}
    lidos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    vistos = [a for a in painel._sem_abatidos(c, lidos) if _num(a.get("x")) and _num(a.get("y"))]
    out, ids = [], {str(a.get("id")) for a in lidos}
    ids |= {str(x.get("id")) for x in (c.dados.get("abates") or [])[-400:]}

    def junta(id_, a, fonte):
        cen = animais.get(int(id_)) if str(id_).isdigit() else None
        cen, m = cen or {}, marc.get(str(id_)) or {}
        if a.get("especie") and m.get("especie") not in (None, a["especie"]):
            m = {}                                     # o id se repete entre reservas
        r = {"id": str(id_), "fonte": fonte, "x": a.get("x"), "y": a.get("y"), "comp": a.get("comp"), "alerta": a.get("alerta")}
        for campo in ("especie", "sexo", "idade_dias", "peso_kg", "genetica", "faixa_idade", "lendario"):
            r[campo] = a[campo] if a.get(campo) is not None else cen.get(campo)
        r["potencial"] = cen.get("potencial") if cen.get("potencial") is not None else m.get("potencial")
        r["vida_max"] = cen.get("vida_max")
        r["gen_lida"] = r["genetica"] is not None
        r["genetica"] = genetica.de(r)                   # 29/12: de longe, a genética sai da conta do jogo
        r["k"] = populacao.classe_idx(r["idade_dias"], r["especie"], maiores.get(r["especie"]), r["faixa_idade"])
        out.append(r)

    for a in vistos:
        junta(a.get("id"), a, "visto")
    try:
        longe = [v for v in painel._vivos_tocaia(c) if v.get("fonte") == "simulacao" and str(v.get("id")) not in ids]
    except Exception as e:
        print("Earl (animais de longe):", repr(e))
        longe = []
    for v in longe:
        junta(v["id"], v, "longe")
        ids.add(str(v["id"]))
    for id_, a in animais.items():
        if str(id_) not in ids:
            junta(id_, dict(a, x=None, y=None), "censo")
    return out


def _peso_de(c, a):
    """(menor, maior) em kg: o exato de perto, ou a faixa de quem já foi visto igual a ele. None se não dá para saber."""
    if a["fonte"] == "visto" and _num(a.get("peso_kg")) and a["peso_kg"] > 0:
        return a["peso_kg"], a["peso_kg"]
    return peso_faixa(c, a)


def trofeu(c, a):
    """(pontos estimados hoje, nível da medalha 0–4) do animal; (None, None) sem genética ou sem a tabela da espécie."""
    e = c.dados_especie_jogo(a["especie"]) or {} if hasattr(c, "dados_especie_jogo") else {}
    faixas, maximo = censo.medalhas_do_sexo(e, a.get("sexo"))
    p = genetica.pontos(a["especie"], a.get("sexo"), genetica.de(a), maximo)
    return (round(p), censo.nivel_medalha(faixas, p)) if p is not None and faixas else (None, None)


def _peso_cabe(c, a, lo, hi):
    """O peso dele cabe no pedido? O de perto é exato; o de longe é a faixa da conta, que já tem a folga
    (sem amostra com genética, vale a faixa vista, com 10%)."""
    p = _peso_de(c, a)
    if p is None:
        return a["fonte"] != "visto"                   # longe e sem base: pode ser, o texto diz que o peso não é conhecido
    g = 0 if a["fonte"] == "visto" or espreita.amostras_peso(c, a["especie"], a["sexo"], a["k"]) else 0.10
    return not ((lo is not None and p[1] * (1 + g) < lo) or (hi is not None and p[0] * (1 - g) > hi))


def _serve(c, a, f, sem_peso=False):
    if f.get("tags") and a["especie"] not in f["tags"]:
        return False
    if f.get("sexo") is not None and a.get("sexo") != f["sexo"]:
        return False
    if f.get("idades") and a.get("k") not in f["idades"]:
        return False
    if f.get("genetica_min") is not None:
        g = a["genetica"] if _num(a.get("genetica")) else a.get("potencial")
        if not _num(g) or g * 100 + 0.2 < f["genetica_min"]:
            return False
    if f.get("medalha_min") and (trofeu(c, a)[1] or 0) < f["medalha_min"]:
        return False
    lo, hi = f.get("peso_min"), f.get("peso_max")
    if not sem_peso and (lo is not None or hi is not None):
        return _peso_cabe(c, a, lo, hi)
    return True


def _ordenar(c, lista, eu, f):
    dist = lambda a: ((a["x"] - eu["x"]) ** 2 + (a["y"] - eu["y"]) ** 2) ** 0.5 / 100 if _num(a.get("x")) and eu else 1e9   # noqa: E731
    for a in lista:
        a["dist"] = dist(a)
    o = f.get("ordem")
    if o == "mais pesado":
        chave = lambda a: (-(_peso_de(c, a) or (0, 0))[1], a["dist"])                          # noqa: E731
    elif o == "mais velho":
        chave = lambda a: (-(a.get("idade_dias") or 0), a["dist"])                             # noqa: E731
    elif o == "melhor genética":
        chave = lambda a: (-(a["genetica"] if _num(a.get("genetica")) else a.get("potencial") or 0), a["dist"])   # noqa: E731
    elif o == "melhor troféu":
        chave = lambda a: (-(trofeu(c, a)[1] or 0), -(trofeu(c, a)[0] or 0), a["dist"])        # noqa: E731
    elif f.get("peso") is not None:                    # "um de 48 quilos": o peso mais parecido primeiro
        chave = lambda a: (abs(sum(_peso_de(c, a) or (0, 0)) / 2 - f["peso"]), a["dist"])      # noqa: E731
    else:
        chave = lambda a: a["dist"]                                                            # noqa: E731
    return sorted(lista, key=chave)


def ficha(c, a, eu):
    """O animal em campos prontos para o Earl (nos dados e na resposta da busca)."""
    p = _peso_de(c, a)
    pct = lambda x: int(round(x * 100)) if _num(x) else None      # noqa: E731
    d = {"id": a["id"], "especie": nome_especie(a["especie"]) or a["especie"], "sexo": SEXO.get(a.get("sexo")),
         "idade": populacao.CLASSES[a["k"]] if a.get("k") is not None else None,
         "anos": round(a["idade_dias"] / 365, 1) if _num(a.get("idade_dias")) else None,
         "peso_kg": None if not p else round(p[0], 1 if p[0] < 5 else 0) if p[0] == p[1] and a["fonte"] == "visto" else f"{_faixa_kg(p)} (estimado)",
         "genetica_pct": pct(a.get("genetica")), "potencial_genetico_pct": pct(a.get("potencial")),
         "lendario": True if a.get("lendario") else None}
    pts, nivel = trofeu(c, a)
    if nivel:
        d["trofeu_se_abater_hoje"] = f"{MEDALHA[nivel]}, uns {pts} pontos (estimativa)"
    esp = genetica.espera(a)
    if esp:                                            # "vale esperar?": quando a genética chega ao auge
        d["auge_da_genetica"] = "morre de velho antes" if esp["morre_antes"] else f"em {_kg(esp['dias_jogo']) if esp['dias_jogo'] < 5 else round(esp['dias_jogo'])} dias do jogo"
    if _num(a.get("x")) and eu:
        d["distancia_m"] = int(((a["x"] - eu["x"]) ** 2 + (a["y"] - eu["y"]) ** 2) ** 0.5 / 100)
        d["direcao"] = painel._rumo_nome(painel._rumo_bussola(eu, a))
    if a["fonte"] == "visto":
        d["fazendo"] = FAZENDO.get(a.get("comp"), a.get("comp"))
        d["alerta"] = True if a.get("alerta") else None
    d["fonte"] = {"visto": "visto agora pelo jogo", "longe": "longe: posição aproximada, por onde deve andar",
                  "censo": "vivo na reserva, mas o app não sabe onde está"}[a["fonte"]]
    if isinstance(d.get("peso_kg"), float) and d["peso_kg"].is_integer():
        d["peso_kg"] = int(d["peso_kg"])
    return {k: v for k, v in d.items() if v is not None}


def perto(c, eu, grandes=30, por_pequeno=3):
    """Os vistos agora, do mais perto para o mais longe. 28/12: a caça pequena não ocupa mais o lugar da grande (eram os 25
    mais perto de todas as espécies, e coelho e pato enchiam a lista)."""
    out, n, por = [], 0, {}
    for a in _ordenar(c, [a for a in todos(c) if a["fonte"] == "visto"], eu, {}):
        if pequeno(a["especie"]):
            por[a["especie"]] = por.get(a["especie"], 0) + 1
            if por[a["especie"]] > por_pequeno:
                continue
        else:
            n += 1
            if n > grandes:
                continue
        out.append(ficha(c, a, eu))
    return out


# ---------------------------------------------------------------- a resposta
def _e(nomes, liga=" ou "):
    nomes = list(dict.fromkeys(nomes))
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + liga + nomes[-1] if nomes else ""


def descricao(f):
    """"veado-de-cauda-branca macho jovem com 48 quilos ou mais"."""
    t = [_e([str(n).lower() for n in f.get("nomes") or []]) or "animal"]
    if f.get("sexo") is not None:
        t.append(SEXO[f["sexo"]])
    if f.get("idades"):
        ks = sorted(f["idades"])
        t.append(IDADES[ks[0]] + (" ou mais velho" if len(ks) > 1 and ks[-1] == len(IDADES) - 1 else ""))
    if f.get("peso") is not None:
        t.append(f"de uns {_kg(f['peso'])} quilos")
    elif f.get("peso_min") is not None and f.get("peso_max") is not None:
        t.append(f"de {_kg(f['peso_min'])} a {_kg(f['peso_max'])} quilos")
    elif f.get("peso_min") is not None:
        t.append(f"com {_kg(f['peso_min'])} quilos ou mais")
    elif f.get("peso_max") is not None:
        t.append(f"com até {_kg(f['peso_max'])} quilos")
    if f.get("genetica_min") is not None:
        t.append(f"com genética de {int(f['genetica_min'])}% ou mais")
    if f.get("medalha_min"):
        t.append(f"que dá {MEDALHA[f['medalha_min']]}" + (" ou mais" if f["medalha_min"] < 4 else ""))
    return " ".join(t)


def _detalhes(d, f):
    t = []
    if len(f.get("nomes") or []) != 1:
        t.append(d["especie"].lower())
    if f.get("sexo") is None and d.get("sexo"):
        t.append(d["sexo"])
    if d.get("idade") and len(f.get("idades") or ()) != 1:
        t.append(d["idade"].lower())
    if d.get("anos") is not None:
        t.append(f"{str(d['anos']).removesuffix('.0').replace('.', ',')} {'ano' if d['anos'] <= 1 else 'anos'}")
    if d.get("peso_kg") is not None:
        t.append(f"{str(d['peso_kg']).replace(' (estimado)', '').replace('.', ',')} quilos" + (", pelo que já vi da idade dele" if "estimado" in str(d["peso_kg"]) else ""))
    elif f.get("peso_min") is not None or f.get("peso_max") is not None:
        t.append("peso que ainda não sei")
    if d.get("genetica_pct") is not None:
        t.append(f"genética {d['genetica_pct']}%")
    if d.get("trofeu_se_abater_hoje") and (f.get("medalha_min") or f.get("ordem") == "melhor troféu"):
        t.append("deve dar " + d["trofeu_se_abater_hoje"].replace(" (estimativa)", ""))
    if d.get("genetica_pct") is None and d.get("potencial_genetico_pct") is not None and (f.get("genetica_min") is not None or f.get("ordem") == "melhor genética"):
        t.append(f"potencial genético {d['potencial_genetico_pct']}%")
    if d.get("fazendo"):
        t.append(d["fazendo"])
    return ", ".join(t)


def procurar(c, f):
    """Procura quem serve: primeiro os vistos agora, depois os de longe (posição aproximada), depois os do censo sem posição.
    f = {tags, nomes, sexo, idades, peso, peso_min, peso_max, genetica_min, ordem} → {"ok", "falar", "animais", "achado"}."""
    eu = c._earl_eu()
    lista = todos(c)
    ok = [a for a in lista if _serve(c, a, f)]
    qual = {"mais pesado": "O mais pesado", "mais velho": "O mais velho", "melhor genética": "O de melhor genética", "melhor troféu": "O melhor troféu"}.get(
        f.get("ordem")) or ("O de peso mais parecido" if f.get("peso") is not None else "O mais perto")
    desc = descricao(f)
    for fonte in ("visto", "longe"):
        ach = _ordenar(c, [a for a in ok if a["fonte"] == fonte and _num(a.get("x"))], eu, f)
        if not ach:
            continue
        d = ficha(c, ach[0], eu)
        onde = f"a {d['distancia_m']} metros, para o {d['direcao']}"
        det = _detalhes(d, f)
        if fonte == "visto":
            falar = f"Tem {len(ach)} desses à vista: {desc}. {qual} está {onde}: {det}." if len(ach) > 1 else f"Tem um {desc} {onde}: {det}."
        else:
            falar = (f"Perto não tem {desc}. Longe, " + (f"são {len(ach)}; {qual[0].lower() + qual[1:]} deve andar" if len(ach) > 1 else "tem um, que deve andar")
                     + f" {onde}: {det}. A posição é aproximada.")
        return {"ok": True, "falar": falar, "total": len(ach), "animais": [ficha(c, a, eu) for a in ach[:4]], "achado": ach[0]}
    resto = [a for a in ok if a["fonte"] == "censo"]
    if resto:
        return {"ok": False, "falar": (f"Tem {len(resto)} desses vivos na reserva ({desc}), mas ainda não sei onde estão agora." if len(resto) > 1
                                      else f"Tem um {desc} vivo na reserva, mas ainda não sei onde está agora."), "total": len(resto), "animais": [ficha(c, a, eu) for a in resto[:4]]}
    falar = f"Não achei nenhum {desc} agora."
    if f.get("peso_min") is not None or f.get("peso_max") is not None:       # existe, mas não com esse peso
        pesos = [p for p in (_peso_de(c, a) for a in lista if _serve(c, a, f, sem_peso=True)) if p]
        if pesos:
            sem = {k: v for k, v in f.items() if k not in ("peso", "peso_min", "peso_max")}
            falar = f"Não tem nenhum {desc}. Os que conheço de {descricao(sem)} pesam {_faixa_kg((min(p[0] for p in pesos), max(p[1] for p in pesos)))} quilos."
    elif f.get("tags") and all(pequeno(t) for t in f["tags"]):
        falar += " Caça pequena só aparece quando você está perto dela."
    return {"ok": False, "falar": falar, "total": 0}


def por_id(c, id_):
    return next((a for a in todos(c) if a["id"] == str(id_)), None)
