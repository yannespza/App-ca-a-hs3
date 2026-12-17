"""17/12 (usuário: modo história "A Linhagem"): regras e estado da história. Sem jogo, sem rede e sem arquivos:
tudo aqui recebe o dicionário de dados da carreira e devolve dados (testes em tools/teste_historia.py).

Regras pedidas pelo usuário em 17/12:
- aba só da história; missão nova só abre ao terminar a anterior; uma missão por vez;
- jogada no save ativo, com tudo o que o caçador já tem (o botão INICIAR só guarda uma cópia de segurança);
- o círculo é só uma dica de onde há os animais: NADA aqui confere se o abate ou o caçador está dentro dele;
- caça livre: outras espécies podem ser abatidas durante a missão ("Pelo caminho"); a missão só acaba com o objetivo;
- espécie certa fora do pedido: a missão continua e o app diz o que faltou ("Quase valeu");
- filtros do mapa desligados com a história em andamento; ligar a ajuda limita a medalha daquela missão à prata.

Estado em dados["historia"]:
  iniciada, pausada, ativa {id, desde, dia, contados, itens, ajuda, ajuda_usada, ...}, feitas {id: {...}}, quase [],
  caminho [], paginas [capítulos], confianca {agente: 0-100}, pagamentos [contratos no formato de pagar_pendentes]
"""
import time
import uuid

import historia_roteiro as R
from missoes import nao_percebeu

MISSAO = {m["id"]: m for m in R.MISSOES}
ORDEM = [m["id"] for m in R.MISSOES]
MEDALHAS = ("bronze", "prata", "ouro")
CONFIANCA = {"bronze": 8, "prata": 12, "ouro": 16}
COMER_M = 250          # caiu a até 250 m de uma área de alimentação da espécie = estava comendo (o bicho corre antes de cair)
ORGAOS_VITAIS = ("Animals.Organs.Lungs", "Animals.Organs.Heart")


def _casa(t, esp):
    t, esp = str(t or ""), str(esp or "")
    return bool(t and esp) and (t == esp or t.startswith(esp + ".") or esp.startswith(t + "."))


def estado(dados):
    h = dados.get("historia")
    if not isinstance(h, dict):
        h = dados["historia"] = {}
    for k, v in (("versao", 1), ("iniciada", None), ("pausada", False), ("ativa", None), ("feitas", {}), ("quase", []),
                 ("caminho", []), ("paginas", []), ("escolhas", []), ("confianca", {}), ("pagamentos", []), ("copia", None)):
        if k not in h:
            h[k] = v
    return h


def _nova_ativa(id_, agora, dia):
    return {"id": id_, "desde": agora, "dia": dia, "contados": [], "itens": [], "vistos": [], "ajuda": False,
            "ajuda_usada": False, "abateu_algo": False, "recomecos": 0, "pegadas_base": None, "pegadas": 0, "marcados": {}}


def iniciar(dados, agora=None, dia=0, copia=None):
    """Começa a história (ou não faz nada se já começou). `copia` = pasta da cópia de segurança do save."""
    h = estado(dados)
    if h["iniciada"]:
        return h
    agora = agora or time.time()
    h.update(iniciada=agora, pausada=False, copia=copia, ativa=_nova_ativa(ORDEM[0], agora, dia))
    return h


def pausar(dados, sim=True):
    h = estado(dados)
    if h["iniciada"]:
        h["pausada"] = bool(sim)
    return h


def ajuda(dados, ligar):
    """Liga ou desliga os filtros do mapa durante a missão. Ligou uma vez: a medalha da missão vai até a prata."""
    h = estado(dados)
    a = h.get("ativa")
    if not a:
        return h
    a["ajuda"] = bool(ligar)
    if ligar:
        a["ajuda_usada"] = True
    return h


def missao_ativa(dados):
    h = dados.get("historia") or {}
    a = h.get("ativa")
    if not h.get("iniciada") or h.get("pausada") or not a:
        return None
    return MISSAO.get(a.get("id"))


def esconde_mapa(dados):
    """True = o mapa do app não mostra animais, bandos, manejo, feridos nem a Espreita (a base é o modo raiz)."""
    h = dados.get("historia") or {}
    a = h.get("ativa")
    return bool(h.get("iniciada") and not h.get("pausada") and a and not a.get("ajuda"))


def pagamentos(dados):
    return (dados.get("historia") or {}).get("pagamentos") or []


def progresso(a, m):
    if m["tipo"] == "rastro":
        return min(int(a.get("pegadas") or 0), m["meta"])
    if m["tipo"] == "marcar":
        return min(len(a.get("marcados") or {}), m["meta"])
    return min(len(a.get("contados") or []), m["meta"])


def faltas(m, ev):
    """O que faltou para este abate (da espécie certa) valer para a missão. Lista vazia = valeu."""
    c, f = m.get("cond") or {}, []
    cal = m.get("calibre")
    if cal and not str(ev.get("calibre") or "").startswith(cal):
        f.append(f"Não foi com {m.get('arma_txt') or 'a arma da missão'}")
    if c.get("um_tiro") and (ev.get("tiros") or 1) > 1:
        f.append(f"Levou {ev.get('tiros')} tiros, e não um só")
    if c.get("em_movimento") and (ev.get("vel_animal") or 0) < 2:
        f.append("Estava parado, e não em voo")
    perto = c.get("zona_tipo") == "Eating" and isinstance(ev.get("comer_m"), (int, float)) and ev["comer_m"] <= COMER_M
    if c.get("zona_tipo") and ev.get("zona_tipo") != c["zona_tipo"] and not perto:
        nomes = {"Eating": "numa área de alimentação", "Drinking": "numa área de bebida", "Sleeping": "numa área de descanso"}
        f.append(f"Não estava {nomes.get(c['zona_tipo'], 'na área pedida')}")
    return f


def _extra_ok(k, a, dia):
    it = a.get("itens") or []
    if k == "sem_alerta":
        return bool(it) and all(nao_percebeu(x.get("estado_animal")) for x in it)
    if k == "dist_30":
        return bool(it) and all((x.get("distancia_m") or 0) >= 30 for x in it)
    if k == "sem_abate":
        return not a.get("abateu_algo")
    if k == "mesmo_dia":
        return dia == a.get("dia")
    if k == "cao":
        return bool(it) and all(x.get("cao") for x in it)
    if k == "vital":
        return bool(it) and all(any(o in ORGAOS_VITAIS for o in (x.get("orgaos") or [])) for x in it)
    return False


def _resumo_abate(ev):
    return {k: ev.get(k) for k in ("id", "especie", "especie_nome", "sexo_nome", "peso_kg", "arma", "calibre", "distancia_m", "tiros",
                                   "estado_animal", "orgaos", "dia_jogo", "ts", "reserva")} | {"cao": bool(ev.get("cao"))}


def _avisar(h, texto, tipo="historia"):
    h["aviso"] = {"ts": time.time(), "texto": texto, "tipo": tipo}


def _concluir(dados, h, m, agora, dia):
    a = h["ativa"]
    feitos = [k for k in m.get("extras") or [] if _extra_ok(k, a, dia)]
    nivel = min(len(feitos), 2)
    if a.get("ajuda_usada"):
        nivel = min(nivel, 1)
    medalha = MEDALHAS[nivel]
    it = a.get("itens") or []
    h["feitas"][m["id"]] = {
        "id": m["id"], "em": agora, "dia": dia, "medalha": medalha, "extras": feitos, "ajuda": bool(a.get("ajuda_usada")),
        "itens": it, "recomecos": a.get("recomecos") or 0,
        "arma": next((x.get("arma") for x in it if x.get("arma")), None),
        "distancia_m": max((x.get("distancia_m") or 0 for x in it), default=None),
        "tiros": sum(int(x.get("tiros") or 1) for x in it) if it else None,
        "peso_kg": max((x.get("peso_kg") or 0 for x in it), default=None),
        "detalhe": detalhe(m, a)}
    ag = m["agente"]
    h["confianca"][ag] = min(100, int(h["confianca"].get(ag, 20)) + CONFIANCA[medalha])
    cred = int(m.get("creditos") or 0)
    h["pagamentos"].append({"id": "h" + m["id"].replace(".", "") + uuid.uuid4().hex[:6], "status": "concluida", "historia": m["id"],
                            "titulo": m["titulo"], "creditos": cred, "reputacao": max(5, min(100, cred // 30)),
                            "vendedor": R.AGENTES[ag]["vendedor"], "criada": agora})
    del h["pagamentos"][:-40]
    i = ORDEM.index(m["id"])
    prox = MISSAO.get(ORDEM[i + 1]) if i + 1 < len(ORDEM) else None
    fim_cap = not prox or prox["cap"] != m["cap"]
    if fim_cap and m["cap"] not in h["paginas"]:
        h["paginas"].append(m["cap"])
    h["ativa"] = _nova_ativa(prox["id"], agora, dia) if prox else None
    txt = f"História: \"{m['titulo']}\" cumprida, medalha de {medalha}."
    if fim_cap:
        txt += f" Capítulo {m['cap']} completo: uma página do caderno apareceu."
    _avisar(h, txt, "historia_ok")
    return medalha


def detalhe(m, a):
    """Texto curto do que foi feito, para o Livro de missões."""
    it = a.get("itens") or []
    if m["tipo"] == "rastro":
        return f"{m['meta']} pegadas"
    if m["tipo"] == "marcar":
        return f"{m['meta']} marcados"
    if m["meta"] > 1:
        return f"{len(it)} de {m['meta']}"
    x = it[0] if it else {}
    p = x.get("peso_kg")
    return " · ".join(t for t in ((x.get("sexo_nome") or "").lower(), f"{p:.1f} kg".replace(".", ",") if isinstance(p, (int, float)) and p else "") if t)


def avaliar(dados, evento, agora=None):
    """Um evento do jogo (abate confirmado ou marcação) conta para a missão da história? Chamado de avaliar_missoes.
    O lugar do abate e do caçador NUNCA entram na conta (o círculo é só dica)."""
    h = dados.get("historia")
    if not isinstance(h, dict) or not h.get("iniciada") or h.get("pausada") or not h.get("ativa"):
        return None
    a = h["ativa"]
    m = MISSAO.get(a.get("id"))
    if not m or (evento.get("ts") or 0) < (a.get("desde") or 0) - 2:
        return None
    agora = agora or time.time()
    dia = dados.get("dia_jogo", 0)
    tipo = evento.get("tipo")
    id_ = str(evento.get("id"))
    if tipo == "abate_confirmado":
        if id_ in a["vistos"]:
            return None
        a["vistos"].append(id_)
        del a["vistos"][:-300]
        esp = evento.get("especie") or evento.get("especie_jogo")
        certa = _casa(esp, m["especie"]) and (not evento.get("reserva") or evento.get("reserva") == m["nivel"])
        if not certa:
            a["abateu_algo"] = True
            h["caminho"].append(dict(_resumo_abate(evento), missao=m["id"]))
            del h["caminho"][:-200]
            return "caminho"
        if m["tipo"] != "abate":
            # missão de observar ou rastrear: atirar na espécie observada recomeça a contagem (em qualquer lugar)
            a["abateu_algo"] = True
            a["recomecos"] = (a.get("recomecos") or 0) + 1
            a["marcados"], a["pegadas"], a["pegadas_base"] = {}, 0, None
            h["quase"].append({"missao": m["id"], "ts": agora, "dia": dia, "especie": esp, "especie_nome": evento.get("especie_nome"),
                               "faltou": "Era para observar: a contagem recomeçou"})
            del h["quase"][:-100]
            _avisar(h, f"História: você abateu o animal que era para observar. A contagem de \"{m['titulo']}\" recomeçou.")
            return "recomecou"
        f = faltas(m, evento)
        if f:
            h["quase"].append({"missao": m["id"], "ts": agora, "dia": dia, "especie": esp, "especie_nome": evento.get("especie_nome"),
                               "faltou": "; ".join(f)})
            del h["quase"][:-100]
            _avisar(h, f"História: quase valeu para \"{m['titulo']}\". {f[0]}.")
            return "quase"
        a["contados"].append(id_)
        a["itens"].append(_resumo_abate(evento))
        if len(a["contados"]) >= m["meta"]:
            return _concluir(dados, h, m, agora, dia)
        return "contou"
    if tipo == "marcado" and m["tipo"] == "marcar" and _casa(evento.get("especie"), m["especie"]):
        reg = (dados.get("marcados") or {}).get(id_) or {}
        if reg.get("reserva") and reg["reserva"] != m["nivel"]:
            return None
        sexo = reg.get("sexo", evento.get("sexo"))
        if (m.get("cond") or {}).get("casal"):
            if sexo not in (0, 1):
                return None
            chave = str(sexo)
        else:
            chave = id_
        if chave in a["marcados"]:
            return None
        a["marcados"][chave] = id_
        if len(a["marcados"]) >= m["meta"]:
            return _concluir(dados, h, m, agora, dia)
        return "contou"
    return None


def avaliar_pegadas(dados, total, agora=None):
    """Missão de rastro: `total` = pegadas da espécie que o jogo já contou nesta reserva (carreira.json, a cada 60 s).
    A primeira leitura depois de a missão abrir (ou recomeçar) vira o zero."""
    h = dados.get("historia")
    if not isinstance(h, dict) or not h.get("iniciada") or h.get("pausada") or not h.get("ativa"):
        return None
    a = h["ativa"]
    m = MISSAO.get(a.get("id"))
    if not m or m["tipo"] != "rastro" or not isinstance(total, (int, float)):
        return None
    if a.get("pegadas_base") is None or total < a["pegadas_base"]:
        a["pegadas_base"] = total
    n = int(total - a["pegadas_base"])
    if n == a.get("pegadas"):
        return None
    a["pegadas"] = n
    if n >= m["meta"]:
        return _concluir(dados, h, m, agora or time.time(), dados.get("dia_jogo", 0))
    return "contou"


def linha_hud(dados):
    """Linha da missão para a caixa de objetivos do jogo (mesmo formato dos contratos do Earl)."""
    m = missao_ativa(dados)
    if not m:
        return None
    a = dados["historia"]["ativa"]
    limpo = lambda t: str(t).replace("\t", " ").replace("\n", " ").replace("\r", " ")
    return "O\t" + limpo("História: " + m["objetivo"]) + "\t" + f"<Progress>{progresso(a, m)}</> / {m['meta']}" + "\t0"


def _faixas(lst):
    def hh(x):
        x = x % 24
        return f"{int(x)}h{int(round((x % 1) * 60)) % 60:02d}"
    return " · ".join(f"{hh(a)}–{hh(b)}" for a, b in lst or [])


def _falta_para(hora, lst):
    """Quanto falta (em horas do jogo) para a próxima janela abrir; 0 = aberta agora; None = sem dado."""
    if not isinstance(hora, (int, float)) or not lst:
        return None
    if any((a <= hora < b) if a < b else (hora >= a or hora < b) for a, b in lst):
        return 0
    return min((a - hora) % 24 for a, _ in lst)


def painel(dados, ctx=None):
    """Tudo o que a aba História mostra. ctx (opcional): nome_arma(id) → texto, janela(nivel, especie) → [[a, b]],
    hora (do jogo), nivel (onde o caçador está), nome_especie(tag) → texto."""
    ctx = ctx or {}
    nome_arma = ctx.get("nome_arma") or (lambda x: x or "")
    nome_esp = ctx.get("nome_especie") or (lambda t: t or "")
    h = estado(dados)
    feitas = h["feitas"]
    saida = {"titulo": R.TITULO, "capa": R.CAPA, "total": R.TOTAL_MISSOES, "capitulos_total": len(R.TAMANHOS),
             "iniciada": bool(h["iniciada"]), "pausada": bool(h["pausada"]), "feitas": len(feitas),
             "esconde_mapa": esconde_mapa(dados)}
    a = h.get("ativa")
    m = MISSAO.get((a or {}).get("id"))
    cap_atual = m["cap"] if m else (max((MISSAO[i]["cap"] for i in feitas), default=1))
    saida["capitulo"] = cap_atual
    saida["fim_parcial"] = bool(h["iniciada"] and not a)     # acabou o que já foi escrito
    # --- missão ativa
    if m and h["iniciada"]:
        ag = R.AGENTES[m["agente"]]
        janela = (ctx.get("janela") or (lambda *_: None))(m["nivel"], m["especie"]) or []
        falta = _falta_para(ctx.get("hora"), janela)
        cap = R.CAPITULOS[m["cap"]]
        objetivos = []
        if m["tipo"] == "abate":
            objetivos = [{"txt": m["objetivo"], "ok": False, "prog": f"{progresso(a, m)} / {m['meta']}"}]
        elif m["tipo"] == "rastro":
            objetivos = [{"txt": m["objetivo"], "ok": False, "prog": f"{progresso(a, m)} / {m['meta']}"}]
        else:
            mc = a.get("marcados") or {}
            objetivos = [{"txt": "Marcar um macho no binóculo", "ok": "0" in mc}, {"txt": "Marcar uma fêmea no binóculo", "ok": "1" in mc}]
        saida["missao"] = {
            "id": m["id"], "cap": m["cap"], "n": m["n"], "de": R.TAMANHOS[m["cap"] - 1], "titulo": m["titulo"],
            "agente": m["agente"], "agente_nome": ag["nome"], "agente_icone": ag["icone"], "fala": m["fala"], "motivo": m["motivo"],
            "especie": m["especie"], "especie_nome": nome_esp(m["especie"]), "grupo": m["grupo"], "tipo": m["tipo"],
            "objetivos": objetivos, "progresso": progresso(a, m), "meta": m["meta"],
            "extras": [{"k": k, "txt": R.EXTRAS[k]} for k in m.get("extras") or []],
            "calibre": m.get("calibre"), "arma_txt": m.get("arma_txt"),
            "lugar": m["lugar"], "nivel": m["nivel"], "reserva": cap["reserva"], "circulo": m["circulo"],
            "aqui": ctx.get("nivel") == m["nivel"], "janela": _faixas(janela), "falta_h": falta, "hora": ctx.get("hora"),
            "ajuda": bool(a.get("ajuda")), "ajuda_usada": bool(a.get("ajuda_usada")), "recomecos": a.get("recomecos") or 0,
            "creditos": m.get("creditos"), "abertura": cap["abertura"] if m["n"] == 1 else None}
    # --- capítulos
    caps = []
    for i, tam in enumerate(R.TAMANHOS, start=1):
        c = R.CAPITULOS.get(i)
        ids = [x["id"] for x in R.MISSOES if x["cap"] == i]
        fe = [feitas[x] for x in ids if x in feitas]
        aberto = bool(c) and h["iniciada"] and (i <= cap_atual)
        med = {k: sum(1 for f in fe if f["medalha"] == k) for k in MEDALHAS}
        caps.append({"n": i, "tamanho": tam, "aberto": bool(aberto), "nome": c["nome"] if aberto else None,
                     "reserva": c["reserva"] if aberto else None, "feitas": len(fe), "medalhas": med,
                     "completo": bool(ids) and len(fe) == len(ids) == tam})
    saida["capitulos"] = caps
    # --- caderno
    pags = []
    for i in range(1, len(R.TAMANHOS) + 1):
        tem = i in h["paginas"] and i in R.CAPITULOS
        p = R.CAPITULOS[i]["pagina"] if tem else None
        pags.append({"n": i, "tem": tem, "titulo": p["titulo"] if p else None, "texto": p["texto"] if p else None,
                     "fecho": R.CAPITULOS[i]["fecho"] if tem else None})
    saida["caderno"] = {"paginas": pags, "achadas": sum(1 for p in pags if p["tem"]), "escolhas": h["escolhas"], "escolhas_total": 5}
    # --- agentes
    ags = []
    for k, ag in R.AGENTES.items():
        conf = int(h["confianca"].get(k, 20))
        fe = [f for i, f in feitas.items() if MISSAO[i]["agente"] == k]
        melhor = max((MEDALHAS.index(f["medalha"]) for f in fe), default=-1)
        ags.append({"k": k, "nome": ag["nome"], "icone": ag["icone"], "confianca": conf, "feitas": len(fe),
                    "medalha": MEDALHAS[melhor] if melhor >= 0 else None,
                    "frase": (ag["frases"][0 if conf < 45 else 1 if conf < 75 else 2] if fe or (m and m["agente"] == k)
                              else "Vocês ainda não trabalharam juntos.") if h["iniciada"] else None})
    saida["agentes"] = ags
    # --- tabelas
    livro = []
    for i in ORDEM:
        f = feitas.get(i)
        if not f:
            continue
        mm = MISSAO[i]
        livro.append({"id": i, "titulo": mm["titulo"], "agente": mm["agente"], "agente_nome": R.AGENTES[mm["agente"]]["nome"],
                      "agente_icone": R.AGENTES[mm["agente"]]["icone"], "especie": mm["especie"], "grupo": mm["grupo"],
                      "especie_nome": nome_esp(mm["especie"]), "detalhe": f.get("detalhe") or "", "arma": nome_arma(f.get("arma")) if f.get("arma") else "",
                      "distancia_m": f.get("distancia_m") if mm["tipo"] == "abate" else None,
                      "tiros": f.get("tiros") if mm["tipo"] == "abate" else None, "medalha": f["medalha"], "dia": f.get("dia"),
                      "ajuda": f.get("ajuda")})
    esp, arsenal = {}, {}
    for i, f in feitas.items():
        mm = MISSAO[i]
        e = esp.setdefault(mm["especie"], {"especie": mm["especie"], "grupo": mm["grupo"], "nome": nome_esp(mm["especie"]), "missoes": 0,
                                           "abates": 0, "longe": 0, "pesado": 0, "medalha": -1})
        e["missoes"] += 1
        e["medalha"] = max(e["medalha"], MEDALHAS.index(f["medalha"]))
        for x in f.get("itens") or []:
            e["abates"] += 1
            e["longe"] = max(e["longe"], x.get("distancia_m") or 0)
            e["pesado"] = max(e["pesado"], x.get("peso_kg") or 0)
            if x.get("arma"):
                ar = arsenal.setdefault(x["arma"], {"arma": nome_arma(x["arma"]), "missoes": set(), "abates": 0, "longe": 0, "tiros": 0})
                ar["missoes"].add(i)
                ar["abates"] += 1
                ar["tiros"] += int(x.get("tiros") or 1)
                ar["longe"] = max(ar["longe"], x.get("distancia_m") or 0)
    for e in esp.values():
        e["medalha"] = MEDALHAS[e["medalha"]] if e["medalha"] >= 0 else None
    total_esp = 37
    saida["tabelas"] = {
        "livro": livro,
        "especies": sorted(esp.values(), key=lambda e: -e["missoes"]), "especies_total": total_esp,
        "arsenal": [dict(v, missoes=len(v["missoes"]), acerto=round(100 * v["abates"] / v["tiros"]) if v["tiros"] else None)
                    for v in sorted(arsenal.values(), key=lambda v: -v["abates"])],
        "quase": [dict(q, nome=q.get("especie_nome") or nome_esp(q.get("especie"))) for q in reversed(h["quase"][-30:])],
        "caminho": [dict(c, nome=c.get("especie_nome") or nome_esp(c.get("especie"))) for c in reversed(h["caminho"][-30:])]}
    # --- medalhas e troféus
    cont = {k: sum(1 for f in feitas.values() if f["medalha"] == k) for k in MEDALHAS}
    saida["medalhas"] = {"contagem": cont,
                         "trofeus": [{"n": c["n"], "tem": c["completo"], "nome": c["nome"] if c["completo"] else None} for c in caps],
                         "finais": 4, "finais_vistos": 0, "especiais": 6, "especiais_feitos": 0}
    return saida
