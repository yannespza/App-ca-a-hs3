"""06/12/2026 (usuário: "quero tudo"): a simulação dos bichos lida da memória do jogo, para o app inteiro.

memoria.Rastro dá o rastro de cada bicho médio/grande da reserva (por onde passou, o mais novo primeiro), mesmo a
quilômetros de você. Aqui o app guarda isso entre uma leitura e outra (a cada ~5 s) e responde:
- onde cada bicho está, se está andando (o ponto mais novo mudou há pouco) e para que lado;
- de que bando do mapa é cada bando do censo (aprende sozinho com o bicho parado numa zona: sem patrulha);
- quem SUMIU da simulação (provável morte: predador, morte natural) antes de o save mostrar;
- que predadores estão encostando nos bandos agora.
Só leitura; Ajustes › "bandos_memoria" desliga tudo. Sem Windows/jogo, nada aqui roda (bichos() fica vazio).
"""
import math
import time

VEL_SIM = 1.1            # m/s reais: velocidade medida dos bichos andando na simulação (06/12, 221 bichos)
ANDANDO_S = 120          # o ponto mais novo mudou nos últimos 120 s = andando (a simulação deixa 1 ponto a cada ~60 s)
PARADO_S = 150           # parado há 150 s ou mais = parado de verdade (vale para aprender o bando)
SUMIU_S = 240            # fora da simulação por 4 min com a leitura funcionando = sumiu
LER_A_CADA_S = 5
APRENDER_A_CADA_S = 60
PREDADORES = ("Wolf", "Cougar", "Bear", "Coyote", "Bobcat", "Lynx")
PRESA_DE = {"Wolf": ("Deer", "Elk", "Sheep", "Bison", "Moose", "Pronghorn", "Antelope", "Goat"),
            "Cougar": ("Deer", "Elk", "Sheep", "Pronghorn", "Antelope", "Goat"),
            "Bear": ("Deer", "Elk", "Moose"),
            "Coyote": ("Deer", "Pronghorn", "Antelope", "Sheep"),
            "Bobcat": ("Deer",), "Lynx": ("Deer",)}
PREDADOR_PERTO_M = 250
SALTO_M = 250            # andando a ~1,1 m/s, em 5 s ninguém anda isso: mais que isso é a simulação refazendo o rastro


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1]) / 100


def ligado(c):
    return c.cfg.get("bandos_memoria", True) is not False


def _estado(c):
    return c.__dict__.setdefault("_sim", {"bichos": {}, "ts": 0.0, "nivel": None, "ok": False, "ler_em": 0.0,
                                          "aprender_em": 0.0, "aprendidos_sessao": 0, "aviso_em": 0.0})


def atualizar(c, agora=None, trilhas=None):
    """Lê a simulação (no máximo a cada 5 s) e atualiza o que o app sabe de cada bicho. trilhas: para os testes."""
    agora = agora or time.time()
    st = _estado(c)
    if not ligado(c) or not c.em_reserva():
        st["ok"] = False
        return
    if trilhas is None and agora - st["ler_em"] < LER_A_CADA_S:
        return
    st["ler_em"] = agora
    nv = c.nivel()
    if st["nivel"] != nv:
        st.update(bichos={}, nivel=nv, ok=False, trilhas=None, trilhas_hist=[])
    if trilhas is None:
        try:
            import memoria
            trilhas = memoria.trilhas_reserva()
        except Exception:
            trilhas = None
    if not trilhas:
        st["ok"] = False
        return
    # 28/12 (câmeras de trilha): o rastro inteiro de agora e os de até ~2 min atrás, para saber o que é novo depois de passar o tempo
    st["trilhas"] = (agora, trilhas)
    hist = st.setdefault("trilhas_hist", [])
    if not hist or agora - hist[-1][0] >= 30:
        hist.append((agora, trilhas))
        del hist[:-5]
    bs = st["bichos"]
    for id_, pts in trilhas.items():
        if not pts:
            continue
        x, y = pts[0]
        b = bs.get(id_)
        if b is None:
            bs[id_] = b = {"x": x, "y": y, "desde": agora, "mudou": None}
        elif abs(x - b["x"]) > 1 or abs(y - b["y"]) > 1:
            if _d((x, y), (b["x"], b["y"])) > SALTO_M:
                # 06/12 20h30: depois de o jogo salvar, a simulação refez rastros e bichos "pularam" centenas de
                # metros num instante. Pulo não é andar: recomeça o bicho do zero.
                b.update(x=x, y=y, mudou=None, desde=agora, salto=agora)
            else:
                b["x"], b["y"], b["mudou"] = x, y, agora
        b["visto"] = agora
        b["rastro"] = pts[:8]
    sumidos = [i for i, b in bs.items() if agora - b["visto"] > SUMIU_S]
    if st["ok"] and sumidos:
        try:
            registrar_sumidos(c, [(i, bs[i]) for i in sumidos], agora)
        except Exception as e:
            print("simulação: sumidos:", e)
    for i in sumidos:
        bs.pop(i, None)
    st["ok"], st["ts"] = True, agora
    if agora - st["aprender_em"] >= APRENDER_A_CADA_S:
        st["aprender_em"] = agora
        try:
            aprender_bandos(c, agora)
        except Exception as e:
            print("simulação: aprender bandos:", e)


def bichos(c, validade=30):
    """{id: {"x","y","mudou","visto","rastro"}} da última leitura boa (vazio sem simulação)."""
    st = _estado(c)
    if not st["ok"] or time.time() - st["ts"] > validade or st["nivel"] != c.nivel():
        return {}
    return st["bichos"]


def rastros(c, desde=0):
    """{id: [(x, y), ...]} com o rastro inteiro de cada bicho (mais novo primeiro) lido depois de `desde`, ou None."""
    t = _estado(c).get("trilhas")
    return t[1] if t and t[0] >= desde and _estado(c)["nivel"] == c.nivel() else None


def rastros_antes(c, ate):
    """O rastro inteiro mais recente entre os lidos até o instante `ate` (guarda uns 2 min), ou None."""
    return next((tr for ts, tr in reversed(_estado(c).get("trilhas_hist") or []) if ts <= ate), None)


def andando(b, agora=None):
    agora = agora or time.time()
    return b.get("mudou") is not None and agora - b["mudou"] <= ANDANDO_S


def parado(b, agora=None):
    agora = agora or time.time()
    ref = b.get("mudou") or b.get("desde") or agora
    return agora - ref >= PARADO_S


def rumo(b):
    """Vetor (dx, dy) em cm do rastro recente (3 pontos atrás → agora), ou None."""
    r = b.get("rastro") or []
    if len(r) < 2:
        return None
    a = r[min(2, len(r) - 1)]
    dx, dy = r[0][0] - a[0], r[0][1] - a[1]
    return (dx, dy) if math.hypot(dx, dy) > 500 else None


# ---------------------------------------------------------------- bando de cada bicho e bandos ao vivo
def bandos_vivos(c, pop=None, centros=None):
    """{bando do mapa (str): {"x","y","n","ids","estimado"}}: onde cada bando está agora pela simulação. Bando do
    censo aprendido vai para o bando dele; o não aprendido vai para o bando do mapa da mesma espécie com o centro mais
    perto (até 2,5 km), um para um. Posição = mediana dos bichos (um desgarrado não puxa)."""
    import painel
    bs = bichos(c)
    pop = pop if pop is not None else (c.pop_aqui() if hasattr(c, "pop_aqui") else None)
    if not bs or not pop:
        return {}
    if centros is None:
        centros = painel.centros_bandos(c)
    tabela = ((c.dados or {}).get("bando_zonas") or {}).get(c.nivel() or "") or {}
    mortos = {str(x.get("id")) for x in ((getattr(c, "dados", None) or {}).get("abates") or [])}
    grupos = {}
    animais = pop.get("animais") or {}
    for id_, b in bs.items():
        info = animais.get(id_)
        if not info or info.get("bando") is None or str(id_) in mortos:
            continue
        gr = grupos.setdefault(painel._chave_bando(info), {"esp": info.get("especie"), "xs": [], "ys": [], "ids": []})
        gr["xs"].append(b["x"])
        gr["ys"].append(b["y"])
        gr["ids"].append(id_)
    out, usados, pend = {}, set(), []
    for chave, gr in grupos.items():
        # 08/12: o maior grupo do bando (os bichos se espalham em grupos longe um do outro); os outros vão em "partes"
        gs = painel.grupos_de_pontos(list(zip(gr["xs"], gr["ys"], gr["ids"])))
        mx, my = gs[0]["x"], gs[0]["y"]
        gr["n0"], gr["ids0"] = gs[0]["n"], gs[0]["itens"]
        gr["partes"] = [{"x": round(g_["x"], 1), "y": round(g_["y"], 1), "n": g_["n"], "_itens": g_["itens"],
                                                "dist_m": round(math.hypot(g_["x"] - mx, g_["y"] - my) / 100)} for g_ in gs[1:]]
        g = painel._g_aprendido(tabela.get(chave))
        if g is not None and g in centros and g not in usados:
            out[g] = {"x": mx, "y": my, "n": gr["n0"], "total": len(gr["ids"]), "partes": gr["partes"], "ids": gr["ids"], "_itens": gr["ids0"],
                      "estimado": False, "chave": chave}
            usados.add(g)
        else:
            pend.append((chave, gr, mx, my))
    pares = []
    for chave, gr, mx, my in pend:
        for k, cb in centros.items():
            if k in usados or not painel._mesma(cb["especie"], gr["esp"]):
                continue
            d = math.hypot(mx - cb["x"], my - cb["y"]) / 100
            if d <= painel.ECO_BANDO_M:
                pares.append((d, chave, k, gr, mx, my))
    feitos = set()
    for d, chave, k, gr, mx, my in sorted(pares, key=lambda t: t[0]):
        if chave in feitos or k in usados:
            continue
        feitos.add(chave)
        usados.add(k)
        out[k] = {"x": mx, "y": my, "n": gr["n0"], "total": len(gr["ids"]), "partes": gr["partes"], "ids": gr["ids"], "_itens": gr["ids0"],
                  "estimado": True, "chave": chave}
    return out


def aprender_bandos(c, agora=None):
    """Bicho parado (há 2,5 min) dentro de uma zona (até 100 m) onde todas as zonas são do mesmo bando do mapa: um
    voto bando do censo → bando do mapa (painel.aprender_bando_zonas, sem o aviso de "à sua volta"). Com ~600 bichos
    lidos de uma vez, a reserva inteira fica aprendida em poucos minutos."""
    import painel
    agora = agora or time.time()
    pop = c.pop_aqui()
    if not pop:
        return 0
    nv = c.nivel()
    antes = _n_aprendidos(c, pop, nv)
    lista = []
    for id_, b in bichos(c).items():
        info = (pop.get("animais") or {}).get(id_)
        if info and parado(b, agora):
            lista.append({"id": id_, "especie": info.get("especie"), "x": b["x"], "y": b["y"], "comp": "Idling"})
    if lista:
        painel.aprender_bando_zonas(c, lista, avisar=False)
    depois = _n_aprendidos(c, pop, nv)
    novos = depois - antes
    st = _estado(c)
    if novos > 0:
        st["aprendidos_sessao"] += novos
    # aviso só de texto, no máximo a cada 10 min (e quando terminar), nunca falado
    total = _n_bandos(pop)
    if st["aprendidos_sessao"] and (agora - st["aviso_em"] >= 600 or depois >= total):
        n = st["aprendidos_sessao"]
        st["aprendidos_sessao"], st["aviso_em"] = 0, agora
        texto = (f"Aprendi {n} {'bando' if n == 1 else 'bandos'} pela simulação do jogo, sem sair do lugar. "
                 f"Na reserva: {depois} de {total} bandos médios e grandes.")
        try:
            c.avisar(texto, falar=False, card=False, tipo="bandos")
        except Exception:
            pass
    return novos


def _bandos_reserva(pop):
    import missoes
    from especies import grupo_de
    import painel
    return {painel._chave_bando(a) for a in (pop.get("animais") or {}).values()
            if a.get("bando") is not None and grupo_de(a.get("especie"))[0] not in missoes.PEQUENOS}


def _n_bandos(pop):
    return len(_bandos_reserva(pop))


def _n_aprendidos(c, pop, nv):
    import painel
    return sum(1 for k in _bandos_reserva(pop) if painel._bando_aprendido(c, k, nv))


# ---------------------------------------------------------------- manejo ao vivo
def registrar_sumidos(c, itens, agora):
    """Bicho do censo que sumiu da simulação (sem ser abate seu) = provável morte. Guarda em dados["sim_mortes"]."""
    pop = c.pop_aqui()
    if not pop:
        return
    meus = {str(x.get("id")) for x in (c.dados.get("abates") or [])}
    lst = c.dados.setdefault("sim_mortes", {}).setdefault(c.nivel() or "", [])
    ja = {str(m.get("id")) for m in lst}
    for id_, b in itens:
        info = (pop.get("animais") or {}).get(id_)
        if not info or str(id_) in meus or str(id_) in ja:
            continue
        perto = predador_perto(c, (b["x"], b["y"]), excluir=id_)
        lst.append({"id": id_, "especie": info.get("especie"), "sexo": info.get("sexo"), "potencial": info.get("potencial"),
                    "x": round(b["x"]), "y": round(b["y"]), "ts": round(agora), "dia": c.dados.get("dia_jogo"),
                    "hora": (c.estado or {}).get("hora"), "predador": perto})
    del lst[:-200]
    c.salvar_pendente = True


def _tipo_predador(esp):
    return next((p for p in PREDADORES if f".{p}" in f".{esp or ''}"), None)


def predador_perto(c, pos, excluir=None, raio_m=PREDADOR_PERTO_M):
    """Espécie do predador mais perto de `pos` (até raio_m) na simulação, ou None."""
    pop = c.pop_aqui() or {}
    melhor = None
    for id_, b in bichos(c, validade=600).items():
        if id_ == excluir:
            continue
        info = (pop.get("animais") or {}).get(id_)
        if not info or not _tipo_predador(info.get("especie")):
            continue
        d = _d((b["x"], b["y"]), pos)
        if d <= raio_m and (melhor is None or d < melhor[0]):
            melhor = (d, info.get("especie"))
    return melhor[1] if melhor else None


def predadores_nos_bandos(c):
    """Agora: cada predador a até 250 m de um bando que ele caça. [{"predador","presa","dist","x","y","bando"}]."""
    pop = c.pop_aqui()
    bs = bichos(c)
    if not pop or not bs:
        return []
    vivos = bandos_vivos(c, pop)
    import painel
    centros = painel.centros_bandos(c)
    out = []
    for id_, b in bs.items():
        info = (pop.get("animais") or {}).get(id_)
        tp = _tipo_predador((info or {}).get("especie"))
        if not tp:
            continue
        melhor = None
        for g, v in vivos.items():
            esp = (centros.get(g) or {}).get("especie") or ""
            if not any(f".{p}" in f".{esp}" for p in PRESA_DE.get(tp, ())):
                continue
            d = _d((b["x"], b["y"]), (v["x"], v["y"]))
            if d <= PREDADOR_PERTO_M and (melhor is None or d < melhor[0]):
                melhor = (d, g, esp, v)
        if melhor:
            d, g, esp, v = melhor
            out.append({"predador": info.get("especie"), "presa": esp, "dist": round(d), "bando": g,
                        "x": round(v["x"]), "y": round(v["y"]), "n": v["n"]})
    return sorted(out, key=lambda o: o["dist"])


def mortes_recentes(c, nivel=None, n=30):
    return list(reversed(((c.dados.get("sim_mortes") or {}).get(nivel or c.nivel() or "") or [])[-n:]))
