"""17/12 (usuário: modo história "A Linhagem"): regras e estado da história. Sem jogo, sem rede e sem arquivos:
tudo aqui recebe o dicionário de dados da carreira e devolve dados (testes em tools/teste_historia.py).

Regras pedidas pelo usuário em 17/12:
- aba só da história; missão nova só abre ao terminar a anterior; uma missão por vez;
- jogada no save ativo, com tudo o que o caçador já tem (o botão INICIAR só guarda uma cópia de segurança);
- o círculo é só uma dica de onde há os animais: NADA aqui confere se o abate ou o caçador está dentro dele;
- caça livre: outras espécies podem ser abatidas durante a missão ("Pelo caminho"); a missão só acaba com o objetivo;
- espécie certa fora do pedido: a missão continua e o app diz o que faltou ("Quase valeu");
- filtros do mapa desligados com a história em andamento; ligar a ajuda limita a medalha daquela missão à prata;
- não linear: 5 decisões (4 ao fim de capítulo, 1 feita no campo) trocam 21 missões pela variante B e levam a 4 finais;
- refazer missão para melhorar a medalha NÃO existe (11h18: o animal não seria o mesmo sem voltar o save).

Estado em dados["historia"]:
  iniciada, pausada, ativa {id, desde, dia, contados, itens, ajuda, ...}, feitas {id: {...}}, quase [], caminho [],
  paginas [capítulos], escolhas [{n, opcao, dia}], decisao_pendente, final, fim {...}, alvo {id, ...}, divida,
  confianca {agente: 0-100}, pagamentos [contratos no formato de pagar_pendentes], agora {roupa, chamador_ts},
  hall {finais, medalhas, trofeus, jornadas} (o que fica quando a história recomeça),
  lidos [telas de texto já lidas: "prologo", "abre<n>", "fecha<n>"]

17/12 13h08 (usuário: "Achei que teria uma tela contando a história. Que cada capitulo teria uma história pra ambientar"):
prólogo ao iniciar, tela de abertura antes da 1ª missão de cada capítulo e tela de fechamento ao terminar o capítulo
(antes da decisão, quando há). Textos em historia_textos.py. A história é só texto, sem voz (17/12 12h51).

17/12 15h18 (usuário: "Pode passar pro app e testar"): versão 3 da história (reescrita com o dono). O que mudou nas regras:
- "estrutura": o tiro (ou a marcação) sai de dentro de uma estrutura de caça fixa; "torre": de uma estrutura elevada;
- "o_grande" e "o_herdeiro": um animal certo do bando do lago (macho de uapiti), escolhido no censo do save (historia_app.historia_lago
  grava em h["lago"]). Marcar ou abater outro macho não vale e o app diz que não é ele. Sem censo, vale qualquer macho;
- a 12.7 é marcar o grande a até 80 m (marcou de longe: vale ao chegar perto dele) e a 12.8 é abater o mesmo animal;
- card de capítulo: resumo com a silhueta do animal em evidência, guardado ao ler o fim do capítulo (h["hall"]["cartoes"]);
- jornada começada na versão antiga volta para a capa (os textos e várias missões mudaram).
"""
import time
import uuid

import historia_roteiro as R
import historia_textos as T
from especies import nome_especie
from extras import nome_calibre
from missoes import nao_percebeu, plural

VERSAO = 3             # versão do roteiro: jornada de versão anterior volta para a capa (estado)
MISSAO = {m["id"]: m for m in R.MISSOES}
ORDEM = [m["id"] for m in R.MISSOES]
MEDALHAS = ("bronze", "prata", "ouro")
CONFIANCA = {"bronze": 8, "prata": 12, "ouro": 16}
COMER_M = 250          # caiu a até 250 m de uma área de alimentação da espécie = estava comendo (o bicho corre antes de cair)
ZONA_M = 80            # a até 80 m do centro = dentro da área (a mesma medida de companion.enriquecer_para_contratos)
ORGAOS_VITAIS = ("Animals.Organs.Lungs", "Animals.Organs.Heart")
NOITE = (19.5, 5.0)    # das 19h30 às 5h (as espécies de hábito noturno comem das 19h35 às 4h23 no Colorado e das 20h10 às 4h59 no Texas)
SEM_CHAMADOR_S = 900   # "sem chamador": nenhum chamador na mão nos últimos 15 minutos
MEDALHA_JOGO = {1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}
ALVO_LAGO = {"o_grande": ("grande", "o grande do lago"), "o_herdeiro": ("herdeiro", "o herdeiro")}
CAES = {"Pointer": "um cão de aponte (Braco)", "Bayer": "um cão de acuar (Coonhound ou Foxhound)", "Retriever": "um cão de busca (Labrador)",
        "BloodHound": "um cão de rastro (Bávaro)"}
ZONA_PT = {"Eating": "numa área de alimentação", "Drinking": "numa área de bebida", "Sleeping": "numa área de descanso"}
ESPECIAIS = [("fim", "Até a última página", "Terminar a história"), ("sem_ajuda", "No escuro", "Terminar a história sem ligar a ajuda do mapa"),
             ("cap_ouro", "Capítulo de ouro", "Um capítulo inteiro com medalha de ouro"), ("mesmo", "Sempre o mesmo", "O mesmo animal do começo ao fim do capítulo 11"),
             ("limpo", "Mão limpa", "20 missões de abate com um tiro só em cada animal"), ("longe", "De longe", "Um abate de missão a 300 m ou mais")]


def _casa(t, esp):
    t, esp = str(t or ""), str(esp or "")
    return bool(t and esp) and (t == esp or t.startswith(esp + ".") or esp.startswith(t + "."))


def hora_abate(ev):
    """Hora do jogo em que o bicho MORREU (19/12, melhoria 3): o evento traz morte_ticks/tiro_ticks (FDateTime do jogo;
    hora = fração do dia × 24). hora_jogo é a hora em que o app recebeu o abate e atrasa até ~1 h quando o cão busca
    ou o bicho corre. Conferido em 146 abates: bate com hora_jogo até 0,1 h quando o abate chega na hora."""
    for k in ("morte_ticks", "tiro_ticks"):
        v = ev.get(k)
        if isinstance(v, (int, float)) and v > 0:
            return ((v / 1e7 / 86400) % 1) * 24
    return ev.get("hora_jogo")


def _noite(h, faixa=NOITE):
    if not isinstance(h, (int, float)):
        return None
    a, b = faixa
    return (a <= h < b) if a < b else (h >= a or h < b)


def estado(dados):
    h = dados.get("historia")
    if not isinstance(h, dict):
        h = dados["historia"] = {}
    if int(h.get("versao") or 0) < VERSAO and (h.get("iniciada") or h.get("hall") or h.get("feitas")):
        # 17/12 15h18: a história foi reescrita (versão 3). Jornada da versão antiga volta para a capa; o que o Earl
        # ainda não pagou continua a pagar. Medalhas e finais da versão antiga não valem para a história nova.
        pend = [p for p in h.get("pagamentos") or [] if p.get("status") == "concluida"]
        h = dados["historia"] = {"pagamentos": pend, "divida": h.get("divida") or 0, "reescrita": bool(h.get("iniciada"))}
    h["versao"] = VERSAO
    for k, v in (("iniciada", None), ("pausada", False), ("ativa", None), ("feitas", {}), ("quase", []),
                 ("caminho", []), ("paginas", []), ("escolhas", []), ("confianca", {}), ("pagamentos", []), ("copia", None),
                 ("decisao_pendente", None), ("final", None), ("fim", None), ("alvo", None), ("divida", 0), ("agora", {}), ("lago", None),
                 ("hall", {"finais": [], "medalhas": {}, "trofeus": [], "jornadas": 0, "especiais": [], "cartoes": {}})):
        if k not in h:
            h[k] = v
    if "lidos" not in h:
        # história começada antes das telas de texto: o que já passou conta como lido (não abre 10 telas seguidas)
        h["lidos"] = _ja_passou(h) if h.get("iniciada") else []
    return h


# ------------------------------------------------------------------ telas de texto (prólogo, abertura e fechamento)
def _ja_passou(h):
    caps = set(h.get("paginas") or [])
    m = missao_atual(h)
    if m:
        caps_abertos = {MISSAO[i]["cap"] for i in h.get("feitas") or {}} | {m["cap"]}
    else:
        caps_abertos = {MISSAO[i]["cap"] for i in h.get("feitas") or {}}
    return (["prologo"] + [f"abre{c}" for c in sorted(caps_abertos)] + [f"fecha{c}" for c in sorted(caps)]
            + [f"desc{i}" for i in (h.get("feitas") or {})])


def _paragrafos(lista, h):
    """Lista de parágrafos com os que dependem de decisão já resolvidos pela escolha feita (ou tirados, se ainda não há)."""
    saida = []
    for p in lista or []:
        if isinstance(p, dict):
            op = opcao(h, p.get("dec"))
            if op in ("A", "B") and p.get(op):
                saida.append(p[op])
        elif p:
            saida.append(p)
    return saida


def _tela(h, chave):
    """Uma tela de texto pela chave ("prologo", "abre3", "fecha3"), já com as escolhas desta jornada."""
    if chave.startswith("desc"):
        i = chave[4:]
        f = (h.get("feitas") or {}).get(i)
        m = resolver(MISSAO.get(i), h) if f else None     # a decisão da variante já foi tomada: resolve igual a quando foi jogada
        if not m or not m.get("descoberta"):
            return None
        return {"chave": chave, "tipo": "descoberta", "cap": m["cap"], "id": i, "titulo": m["titulo"],
                "sub": f"Missão {m['cap']}.{m['n']} cumprida", "agente_nome": nome_agente(m),
                "texto": _paragrafos(m["descoberta"], h), "medalha": f.get("medalha"),
                "creditos": int(MISSAO[i].get("creditos") or 0) - int(f.get("desconto") or 0), "botao": "Continuar"}
    if chave == "prologo":
        return {"chave": chave, "tipo": "prologo", "titulo": T.PROLOGO["titulo"], "sub": "Antes do capítulo 1",
                "texto": list(T.PROLOGO["texto"]), "botao": "Começar"}
    n = int(chave[5:]) if chave.startswith("fecha") else int(chave[4:]) if chave.startswith("abre") else 0
    c = R.CAPITULOS.get(n)
    if not c:
        return None
    if chave.startswith("abre"):
        a = T.ABERTURAS.get(n) or {}
        return {"chave": chave, "tipo": "abertura", "cap": n, "titulo": c["nome"], "sub": a.get("lugar") or c["reserva"],
                "texto": _paragrafos(a.get("texto"), h) or [c["abertura"]], "botao": "Começar capítulo"}
    texto = ([c["fecho"]] if c.get("fecho") else []) + _paragrafos(T.FECHAMENTOS.get(n), h)
    ids = [x["id"] for x in R.MISSOES if x["cap"] == n]
    fe = [h["feitas"][i] for i in ids if i in h.get("feitas", {})]
    p = c.get("pagina")
    dec = next((k for k, d in R.DECISOES.items() if d["cap"] == n and not d.get("campo")), None)
    return {"chave": chave, "tipo": "fechamento", "cap": n, "titulo": c["nome"], "sub": f"Fim do capítulo {n}",
            "texto": texto, "pagina": {"titulo": p["titulo"], "texto": p["texto"]} if p else None,
            "medalhas": {k: sum(1 for f in fe if f["medalha"] == k) for k in MEDALHAS},
            "botao": "Continuar" if dec and opcao(h, dec) is None else f"Seguir para o capítulo {n + 1}"}


def tela_pendente(h):
    """A próxima tela de texto a mostrar, na ordem da história: prólogo, fechamentos de capítulo ainda não lidos
    (antes da decisão) e a abertura do capítulo da missão aberta. None = nada para ler, segue a aba normal."""
    if not h.get("iniciada"):
        return None
    lidos = set(h.get("lidos") or [])
    if "prologo" not in lidos:
        return "prologo"
    for i in ORDEM:                                    # 17/12 13h29: o que a missão cumprida revelou, antes de tudo
        if i in (h.get("feitas") or {}) and f"desc{i}" not in lidos and i in T.DESCOBERTAS:
            return f"desc{i}"
    for c in sorted(h.get("paginas") or []):
        if c != 12 and f"fecha{c}" not in lidos:       # o fechamento do capítulo 12 é o próprio final
            return f"fecha{c}"
    m = missao_atual(h)
    if m and f"abre{m['cap']}" not in lidos:
        return f"abre{m['cap']}"
    return None


def marcar_lido(dados, chave):
    """Botão da tela de texto. Só vale para a tela que está esperando (não pula nada da ordem)."""
    h = estado(dados)
    if not chave or chave != tela_pendente(h):
        return False
    h["lidos"].append(chave)
    return True


def nome_agente(m):
    """Nome de quem pede a missão. No Texas, quem cuida dos cães é uma adestradora."""
    if m.get("agente") == "adestrador" and (R.CAPITULOS.get(m.get("cap")) or {}).get("reserva") == "Texas":
        return "Adestradora"
    return R.AGENTES[m["agente"]]["nome"]


def grande_abatido(h, dados=None):
    """O grande do lago como caiu na última missão: {"peso_kg", "pontos", "medalha"} (a medalha de verdade, do jogo)."""
    it = ((h.get("feitas") or {}).get(ORDEM[-1]) or {}).get("itens") or []
    if not it:
        return None
    x = dict(it[0])
    ab = next((b for b in reversed((dados or {}).get("abates") or []) if str(b.get("id")) == str(x.get("id"))), None)
    for k in ("pontos_trofeu", "medalha_nivel", "peso_kg"):      # os pontos podem chegar depois, ao recolher o animal
        if x.get(k) is None and ab:
            x[k] = ab.get(k)
    return {"peso_kg": x.get("peso_kg"), "pontos": x.get("pontos_trofeu"), "medalha": MEDALHA_JOGO.get(x.get("medalha_nivel"))}


def cartao(h, n, dados=None):
    """17/12 15h (usuário: "ao fim de cada capítulo, gerar um card que fica guardado no app com um resumo do capítulo...
    com a silhueta do animal mais em evidência"). O card do capítulo n desta jornada, ou None se ainda não foi ganho:
    aparece depois de lido o fim do capítulo (o do 12, com o final). O resumo acompanha as escolhas feitas."""
    c, x = R.CAPITULOS.get(n), T.CARTOES.get(n)
    if not c or not x or n not in (h.get("paginas") or []):
        return None
    if not (h.get("final") if n == len(R.TAMANHOS) else f"fecha{n}" in (h.get("lidos") or [])):
        return None
    fe = [f for i, f in (h.get("feitas") or {}).items() if MISSAO[i]["cap"] == n]
    r = {"n": n, "nome": c["nome"], "reserva": c["reserva"], "animal": x["animal"], "animal_nome": nome_especie(x["animal"]) or "",
         "texto": _paragrafos(x["texto"], h), "medalhas": {k: sum(1 for f in fe if f["medalha"] == k) for k in MEDALHAS},
         "dia": max((f.get("dia") or 0 for f in fe), default=None)}
    if n == len(R.TAMANHOS):
        r["final"] = R.FINAIS[h["final"]]["titulo"]
        r["grande"] = grande_abatido(h, dados)
    return r


# ------------------------------------------------------------------ decisões e variantes
def opcao(h, n):
    """"A", "B" ou None (ainda não escolhida) para a decisão n."""
    return next((e.get("opcao") for e in (h or {}).get("escolhas") or [] if e.get("n") == n), None)


def resolver(m, h):
    """A missão como vale nesta jornada: a variante B entra quando a decisão dela foi "B". A espécie nunca muda."""
    if not m:
        return None
    v = "B" if m.get("decisao") and m.get("variantes") and opcao(h, m["decisao"]) == "B" else "A"
    r = dict(m, **(m["variantes"]["B"] if v == "B" else {}), variante=v)
    r.pop("variantes", None)
    # 17/12 13h29: o motivo é a narração da história (historia_textos.MOTIVOS), e cada missão tem o que se descobre ao cumprir
    chave = m["id"] + ("B" if v == "B" else "")
    r["motivo"] = T.MOTIVOS.get(chave, r["motivo"])
    r["descoberta"] = T.DESCOBERTAS.get(chave)
    # finais em que Walter não vem (2 e 4): duas missões do capítulo 12 mudam o motivo e o que acontece
    if v == "A" and m["id"] in R.MOTIVO_SEM_WALTER and opcao(h, 5) == "A" and (opcao(h, 3) == "B" or opcao(h, 4) == "B"):
        r["motivo"] = T.MOTIVOS_SEM_WALTER.get(m["id"]) or R.MOTIVO_SEM_WALTER[m["id"]]
        r["descoberta"] = T.DESCOBERTAS_SEM_WALTER.get(m["id"], r["descoberta"])
    # o grande do lago e o herdeiro: o círculo é o território do bando do animal escolhido (historia_app.historia_lago)
    circ = ((h or {}).get("lago") or {}).get("circulo")
    if circ and any(k in (r.get("cond") or {}) for k in ALVO_LAGO):
        r["circulo"] = dict(circ)
    return r


def alvo_lago(h, cond):
    """(id do animal certo ou None, nome dele no texto) para a missão com "o_grande" ou "o_herdeiro"; (None, None) sem isso."""
    for k, (campo, nome) in ALVO_LAGO.items():
        if (cond or {}).get(k):
            v = ((h or {}).get("lago") or {}).get(campo)
            return (str(v) if v is not None else None), nome
    return None, None


def qual_final(h):
    if opcao(h, 5) != "A":
        return 3
    if opcao(h, 3) == "B":
        return 4
    return 1 if opcao(h, 4) != "B" else 2


def _nova_ativa(id_, agora, dia):
    return {"id": id_, "desde": agora, "dia": dia, "contados": [], "itens": [], "vistos": [], "ajuda": False,
            "ajuda_usada": False, "abateu_algo": False, "recomecos": 0, "pegadas_base": None, "pegadas": 0, "marcados": {},
            "chamadores": [], "chamarizes": [], "preparada": False}


def iniciar(dados, agora=None, dia=0, copia=None):
    """Começa a história (ou não faz nada se já começou). `copia` = pasta da cópia de segurança do save."""
    h = estado(dados)
    if h["iniciada"]:
        return h
    agora = agora or time.time()
    h.update(iniciada=agora, dia_inicio=dia, pausada=False, copia=copia, ativa=_nova_ativa(ORDEM[0], agora, dia))
    h.pop("reescrita", None)
    return h


def _especiais(h):
    fe = h.get("feitas") or {}
    r = []
    if h.get("final"):
        r.append("fim")
        if not any(f.get("ajuda") for f in fe.values()):
            r.append("sem_ajuda")
    for c in R.CAPITULOS:
        ids = [m["id"] for m in R.MISSOES if m["cap"] == c]
        if ids and all(fe.get(i, {}).get("medalha") == "ouro" for i in ids):
            r.append("cap_ouro")
            break
    if all("mesmo_animal" in (fe.get(i) or {}).get("extras", []) for i in ("11.5", "11.6", "11.7")):
        r.append("mesmo")
    if sum(1 for i, f in fe.items() if MISSAO[i]["tipo"] == "abate" and f.get("itens") and all((x.get("tiros") or 1) <= 1 for x in f["itens"])) >= 20:
        r.append("limpo")
    if any((x.get("distancia_m") or 0) >= 300 for f in fe.values() for x in f.get("itens") or []):
        r.append("longe")
    return r


def _hall_atual(h):
    """O que o caçador já ganhou, somando as jornadas anteriores e a de agora."""
    hall = dict(h.get("hall") or {})
    med = dict(hall.get("medalhas") or {})
    for i, f in (h.get("feitas") or {}).items():
        med[i] = max(int(med.get(i, -1)), MEDALHAS.index(f["medalha"]))
    tro = set(hall.get("trofeus") or [])
    for c in R.CAPITULOS:
        ids = [m["id"] for m in R.MISSOES if m["cap"] == c]
        if ids and all(i in (h.get("feitas") or {}) for i in ids):
            tro.add(c)
    fin = set(hall.get("finais") or [])
    if h.get("final"):
        fin.add(h["final"])
    esp = set(hall.get("especiais") or []) | set(_especiais(h))
    cart = {str(k): v for k, v in (hall.get("cartoes") or {}).items()}
    for c in R.CAPITULOS:                       # o card desta jornada fica por cima do de uma jornada anterior
        x = cartao(h, c)
        if x:
            cart[str(c)] = x
    return {"finais": sorted(fin), "medalhas": med, "trofeus": sorted(tro), "jornadas": int(hall.get("jornadas") or 0), "especiais": sorted(esp),
            "cartoes": cart}


def recomecar(dados):
    """Volta à capa guardando o que é do caçador para sempre: finais vistos, melhores medalhas, troféus e especiais.
    A jornada nova começa pelo botão INICIAR, que faz outra cópia de segurança."""
    h = estado(dados)
    hall = _hall_atual(h)
    hall["jornadas"] = int(hall.get("jornadas") or 0) + (1 if h.get("iniciada") else 0)
    pend = [p for p in h.get("pagamentos") or [] if p.get("status") == "concluida"]      # o que ainda não foi pago continua a pagar
    dados["historia"] = {"versao": VERSAO, "hall": hall, "pagamentos": pend, "divida": h.get("divida") or 0}
    return estado(dados)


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


def missao_atual(h):
    """A missão aberta (já com a variante desta jornada), mesmo com a história pausada."""
    a = (h or {}).get("ativa")
    return resolver(MISSAO.get((a or {}).get("id")), h) if (h or {}).get("iniciada") and a else None


def missao_ativa(dados):
    h = dados.get("historia") or {}
    return None if h.get("pausada") else missao_atual(h)


def circulo_mapa(dados):
    """19/12 21h53 (usuário: "o círculo sugestivo de onde ir deve aparecer no mapa do app também, não apenas dentro do
    minimapa da história"): o círculo da missão aberta para o mapa principal (o mesmo do minimapa, já com o do bando do
    lago quando é o caso). Pausada ou sem missão: nada."""
    m = missao_ativa(dados)
    c = (m or {}).get("circulo")
    if not c:
        return None
    return {"id": m["id"], "titulo": m["titulo"], "nivel": m["nivel"], "x": c["x"], "y": c["y"], "raio_m": c["raio_m"]}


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
    if m["tipo"] in ("marcar", "escolha"):
        return min(len(a.get("marcados") or {}), m["meta"])
    return min(len(a.get("contados") or []), m["meta"])


# ------------------------------------------------------------------ condições
def cond_de(m, a=None):
    """Condições da missão já com o que o app afrouxou ao abrir (o censo não tinha o animal pedido)."""
    c = dict(m.get("cond") or {})
    for k in (a or {}).get("solto") or []:
        c.pop(k, None)
    if c.get("dist_min") and (a or {}).get("dist_fator"):
        c["dist_min"] = int(round(c["dist_min"] * a["dist_fator"] / 10) * 10)
    if c.pop("peso_regra", None) and (a or {}).get("peso_min"):
        c["peso_min"] = a["peso_min"]
    return c


def _roupa_ok(nomes, conjunto):
    """A parte de cima e a calça vestidas são do padrão da missão?"""
    pad = (R.ROUPAS.get(conjunto) or {}).get("padrao")
    nomes = nomes or {}
    return bool(pad) and all(pad in str(nomes.get(p) or "").lower() for p in ("top", "calca"))


def _tem(lista, chave):
    return any(str(chave).lower() in str(x).lower() for x in lista or [])


def faltas(m, ev, a=None, h=None):
    """O que faltou para este abate (da espécie certa) valer para a missão. Lista vazia = valeu."""
    c, f = cond_de(m, a), []
    a, agora = a or {}, (h or {}).get("agora") or {}
    cal = m.get("calibre")
    # 22/12 20h46: a munição escolhida pelo app também vale (a troca não tira a bala antiga que já estava na arma)
    escolhida = (ev.get("municao_escolhida") or {}).get("calibre")
    if cal and not any(str(x or "").startswith(cal) for x in (ev.get("calibre"), escolhida)):
        saiu = nome_calibre(ev["calibre"]) if ev.get("calibre") not in (None, "", "None") else None
        f.append(f"A bala foi {saiu}, e o pedido era {m.get('arma_txt') or nome_calibre(cal)}" if saiu
                 else f"Não foi com {m.get('arma_txt') or 'a arma da missão'}")
    elif c.get("arma") and c["arma"].lower() not in str(ev.get("arma") or "").replace("_", "").lower():
        f.append(f"Não foi com {m.get('arma_txt') or 'a arma da missão'}")
    if c.get("um_tiro") and (ev.get("tiros") or 1) > 1:
        f.append(f"Levou {ev.get('tiros')} tiros, e não um só")
    d = ev.get("distancia_m") or 0
    if c.get("dist_min") and d < c["dist_min"]:
        f.append(f"Foi a {round(d)} m, e o pedido era {c['dist_min']} m ou mais")
    if c.get("dist_max") and d > c["dist_max"]:
        f.append(f"Foi a {round(d)} m, e o pedido era até {c['dist_max']} m")
    if c.get("em_movimento") and (ev.get("vel_animal") or 0) < 2:
        f.append("Estava parado, e não em voo" if ".Bird." in m["especie"] else "Estava parado, e não em movimento")
    zt = c.get("zona_tipo")
    if zt:
        zt = [zt] if isinstance(zt, str) else list(zt)
        perto = {"Eating": ev.get("comer_m"), "Drinking": ev.get("beber_m")}
        # 22/12 20h46 (usuário: "pedia bebendo ou comendo, ele tava na zona de descanso"): a folga de 250 m é pelo que o
        # bicho corre antes de cair. Caiu numa área de descanso: só vale o que ele correu de verdade depois do tiro.
        dormia = ev.get("zona_tipo") == "Sleeping" and isinstance(ev.get("correu_m"), (int, float))
        folga = min(COMER_M, ZONA_M + ev["correu_m"]) if dormia else COMER_M
        if ev.get("zona_tipo") not in zt and not any(isinstance(perto.get(t), (int, float)) and perto[t] <= folga for t in zt):
            if ev.get("zona_tipo") == "Sleeping":
                f.append("Estava numa área de descanso, e o pedido era " + " ou ".join(ZONA_PT.get(t, "na área pedida") for t in zt))
            else:
                f.append("Não estava " + " nem ".join(ZONA_PT.get(t, "na área pedida") for t in zt))
    if c.get("noite") and _noite(hora_abate(ev)) is False:
        f.append("Não foi de noite")
    if c.get("cao") and not ev.get("cao"):
        f.append("Sem cão em campo")
    # "torre" do jogo (bWasShotFromHuntingStand) = o tiro saiu de dentro de uma estrutura de caça fixa, de qualquer tipo.
    # estrutura_tipo (companion.estrutura_do_tiro): "torre" (elevada), "esconderijo" (no chão) ou "estrutura" (não deu para saber)
    if c.get("estrutura") and not ev.get("torre"):
        f.append("Não foi de dentro de uma estrutura de caça")
    if c.get("torre") and (not ev.get("torre") or ev.get("estrutura_tipo") == "esconderijo"):
        f.append("Não foi de cima de uma torre")
    alvo, nome_alvo = alvo_lago(h, c)
    if alvo and str(ev.get("id")) != alvo:
        f.append(f"Não era {nome_alvo}")
    if c.get("deitado") and ev.get("postura") not in (2, None):
        f.append("Você não estava deitado")
    if c.get("sem_luneta") and ev.get("tem_luneta") is True:
        f.append("A arma estava com luneta")
    if (c.get("macho") or c.get("macho_adulto")) and ev.get("sexo") not in (0, None):
        f.append("Era fêmea, e o pedido era macho")
    if c.get("macho_adulto") and isinstance(ev.get("faixa_idade"), int) and ev["faixa_idade"] < 2:
        f.append("Era jovem, e o pedido era adulto")
    if c.get("orgao") and not any(o in (ev.get("orgaos") or []) for o in c["orgao"]):
        f.append("O tiro não pegou o pulmão")
    if c.get("peso_min") and (ev.get("peso_kg") or 0) < c["peso_min"]:
        f.append(f"Pesou {str(round(ev.get('peso_kg') or 0, 1)).replace('.', ',')} kg, e o pedido era {str(c['peso_min']).replace('.', ',')} kg ou mais")
    if c.get("chamador") and not (ev.get("atraido") is True or _tem(a.get("chamadores"), c["chamador"])):
        f.append(f"Sem usar o {R.CHAMADORES[c['chamador']][1].lower()}")
    if c.get("chamariz") and not _tem(a.get("chamarizes"), c["chamariz"]):
        f.append(f"Sem o {R.CHAMARIZES[c['chamariz']][1]}")
    if c.get("roupa") and not _roupa_ok(ev.get("roupa") or agora.get("roupa"), c["roupa"]):
        f.append(f"Sem a roupa da missão (conjunto {c['roupa']})")
    return f


def refazer_quase(dados):
    """22/12: o "Quase valeu" de antes dizia só "Não foi com...". Refaz o motivo com o abate guardado, uma vez por linha."""
    h, mudou = dados.get("historia") or {}, False
    for q in h.get("quase") or []:
        if q.get("v") or not str(q.get("faltou") or "").startswith("Não foi com "):
            continue
        q["v"], mudou = 2, True
        m = MISSAO.get(q.get("missao"))
        ab = next((x for x in dados.get("abates") or [] if abs((x.get("ts") or 0) - (q.get("ts") or 0)) < 5
                   and (x.get("especie") or x.get("especie_jogo")) == q.get("especie")), None)
        f = faltas(resolver(m, h), ab, {}, h) if m and ab else []
        if f:
            q["faltou"] = "; ".join(f)
    return mudou


def requisitos(m, a=None):
    """Lista do que a missão pede, em texto, para o cartão (a arma vai no kit)."""
    c, r = cond_de(m, a), []
    ave = ".Bird." in m["especie"]
    if c.get("um_tiro"):
        r.append("Um tiro só" + (" em cada" if m["meta"] > 1 else ""))
    if c.get("dist_min"):
        r.append(f"A {c['dist_min']} m ou mais")
    if c.get("dist_max"):
        r.append(f"A até {c['dist_max']} m")
    if c.get("em_movimento"):
        r.append("Em voo" if ave else "Com o animal em movimento")
    if c.get("zona_tipo"):
        zt = [c["zona_tipo"]] if isinstance(c["zona_tipo"], str) else c["zona_tipo"]
        r.append("N" + " ou n".join(ZONA_PT[t][1:] for t in zt))
    if c.get("noite"):
        r.append("De noite (das 19h30 às 5h)")
    if c.get("cao"):
        r.append("Com cão em campo")
    if c.get("torre"):
        r.append("De cima de uma torre de caça")
    if c.get("estrutura"):
        r.append("De dentro de uma estrutura de caça")
    if c.get("deitado"):
        r.append("Deitado")
    if c.get("sem_luneta"):
        r.append("Sem luneta na arma")
    if c.get("o_grande") or c.get("o_herdeiro"):
        pass                                   # o animal certo já está na frase do objetivo
    elif c.get("macho_adulto"):
        r.append("Macho adulto")
    elif c.get("macho"):
        r.append("Macho")
    if c.get("orgao"):
        r.append("Tiro no pulmão")
    if c.get("peso_min"):
        r.append(f"Com {str(c['peso_min']).replace('.', ',')} kg ou mais")
    if c.get("chamador"):
        r.append(f"Usando o {R.CHAMADORES[c['chamador']][1].lower()}")
    if c.get("sem_chamador"):
        r.append("Sem chamador na mão nos últimos 15 minutos")
    if c.get("chamariz"):
        r.append(f"Com o {R.CHAMARIZES[c['chamariz']][1]}")
    if c.get("roupa"):
        r.append(f"Vestindo a roupa da missão (conjunto {c['roupa']})")
    return r


def objetivo(m, a=None):
    """Frase do objetivo (cartão e caixa de objetivos do jogo)."""
    if m.get("objetivo"):
        return m["objetivo"]
    nome = nome_especie(m["especie"]) or "animal"
    nome = nome[0].lower() + nome[1:]                   # "Coiote das planícies do Texas" → "coiote das planícies do Texas"
    n, req = m["meta"], requisitos(m, a)
    c = cond_de(m, a)
    if c.get("o_grande") and m["tipo"] == "marcar":
        return f"Chegue a menos de {c.get('dist_max') or 80} m do grande do lago e marque ele no binóculo"
    if c.get("o_grande"):
        req = [x for x in req if not x.startswith("Macho")]
        return ("Abata o grande do lago (o mesmo que você marcou)" + (f" com {m['arma_txt'][0].lower() + m['arma_txt'][1:]}" if m.get("arma_txt") else "")
                + (": " + ", ".join(x[0].lower() + x[1:] for x in req) if req else ""))
    if c.get("o_herdeiro"):
        return "Ache o herdeiro no bando do lago: abata, ou marque no binóculo e deixe ir"
    extra = (": " + ", ".join(x[0].lower() + x[1:] for x in req)) if req else ""
    if m["tipo"] == "rastro":
        return f"Examine {n} pegadas de {nome}, sem atirar nele"
    if m["tipo"] == "marcar":
        return f"Marque no binóculo {n} {plural(nome, n)}{' diferentes' if n > 1 else ''}, sem atirar{extra}"
    if m["tipo"] == "escolha":
        return f"Ache um macho de {nome}: abata, ou marque no binóculo e deixe ir"
    return f"Abata {n} {plural(nome, n)}" + (f" com {m['arma_txt'][0].lower() + m['arma_txt'][1:]}" if m.get("arma_txt") else "") + extra


def extra_txt(k, m):
    """Texto do extra, no número certo (20/12, usuário: "o extra pede 2 animais mas a missão só tem 1")."""
    if k == "cao_tipo" and m.get("cao_tipo") in CAES:
        return "Com " + CAES[m["cao_tipo"]]
    um = int(m.get("meta") or 0) == 1
    if um and k == "um_tiro":
        return "Um tiro só"
    if um and k == "vital":
        return "No pulmão ou no coração"
    return R.EXTRAS.get(k, k)


def _extra_ok(k, a, dia, m=None, h=None):
    it = a.get("itens") or []
    if k == "sem_alerta":
        return bool(it) and all(nao_percebeu(x.get("estado_animal")) for x in it)
    if k == "dist_30":
        return bool(it) and all((x.get("distancia_m") or 0) >= 30 for x in it)
    if k == "sem_abate":
        return not a.get("abateu_algo")
    if k == "mesmo_dia":                  # saiu dos extras em 20/12 (pedido do usuário); fica para jornadas antigas
        return dia == a.get("dia")
    if k == "cao":
        if not it and (m or {}).get("tipo") == "rastro":   # 20/12: no rastro, o cão em campo ao fechar a missão
            return bool(((h or {}).get("agora") or {}).get("cao"))
        return bool(it) and all(x.get("cao") for x in it)
    if k == "dist_100":
        return bool(it) and all((x.get("distancia_m") or 0) >= 100 for x in it)
    if k == "marca_100":                  # 20/12: toda marcação da missão feita de 100 m ou mais
        dm = a.get("dist_marcas") or []
        return bool(dm) and all(x >= 100 for x in dm)
    if k == "cao_tipo":
        quer = (m or {}).get("cao_tipo")          # 22/12: vale qualquer cão em campo (abate antigo só guardou um)
        return bool(it) and all(quer in (x.get("cao_tipos") or [x.get("cao_tipo")]) for x in it)
    if k == "vital":
        return bool(it) and all(any(o in ORGAOS_VITAIS for o in (x.get("orgaos") or [])) for x in it)
    if k == "um_tiro":
        return bool(it) and all((x.get("tiros") or 1) <= 1 for x in it)
    if k == "mesmo_animal":
        alvo = str(((h or {}).get("alvo") or {}).get("id"))
        ids = [str(x.get("id")) for x in it] or [str(v) for v in (a.get("marcados") or {}).values()]
        return bool(ids) and all(i == alvo for i in ids)
    return False


def _resumo_abate(ev):
    c = ev.get("cao") if isinstance(ev.get("cao"), dict) else {}
    partes = str(c.get("raca") or "").split(".")
    return {k: ev.get(k) for k in ("id", "especie", "especie_nome", "sexo_nome", "peso_kg", "arma", "calibre", "distancia_m", "tiros",
                                   "estado_animal", "orgaos", "dia_jogo", "ts", "reserva", "pontos_trofeu", "medalha_nivel")} | {
        "cao": bool(ev.get("cao")), "cao_nome": c.get("nome"), "cao_tipo": partes[2] if len(partes) > 2 else None,
        "cao_tipos": [p[2] for p in (str(x.get("raca") or "").split(".") for x in ev.get("caes") or []) if len(p) > 2]}


def _avisar(h, texto, tipo="historia", hud=None):
    h["aviso"] = {"ts": time.time(), "texto": texto, "tipo": tipo}
    if hud:                        # 19/12 (melhoria 2): o motivo aparece por HUD_MOTIVO_S na linha da história dentro do jogo
        h["hud"] = {"ts": time.time(), "texto": hud}


HUD_MOTIVO_S = 15


def _nao_marcou(h, m, agora, dia, ev, motivo, quase=True):
    """19/12 (melhoria 1): marcação da espécie certa que não contou — antes ficava muda. Aviso no app, motivo no jogo
    e (quando é falta de condição) uma linha no "Quase valeu"."""
    if quase:
        _quase(h, m, agora, dia, ev, motivo)
    _avisar(h, f"História: essa marcação não contou para \"{m['titulo']}\". {motivo}.", hud=motivo)
    return "nao_contou"


def _quase(h, m, agora, dia, ev, faltou):
    h["quase"].append({"missao": m["id"], "ts": agora, "dia": dia, "especie": ev.get("especie") or ev.get("especie_jogo"),
                       "especie_nome": ev.get("especie_nome"), "faltou": faltou})
    del h["quase"][:-100]


EXTRAS_DISTANCIA = ("dist_30",)


def revisar_distancias(dados, dist):
    """19/12 22h55: a distância dos abates passou a ser a da bala (save). Os itens da história guardados com a conta
    antiga são corrigidos, e o extra de distância que agora se cumpre sobe a medalha (nunca desce: a medalha ganha
    fica). dist = {id do animal: metros}. Devolve [(missão, medalha antes, medalha agora)]."""
    h = dados.get("historia") or {}
    mud = []
    for it in ((h.get("ativa") or {}).get("itens") or []):
        if dist.get(it.get("id")):
            it["distancia_m"] = dist[it["id"]]
    for mid, f in (h.get("feitas") or {}).items():
        it = f.get("itens") or []
        if not any(dist.get(x.get("id")) for x in it):
            continue
        for x in it:
            if dist.get(x.get("id")):
                x["distancia_m"] = dist[x["id"]]
        f["distancia_m"] = max((x.get("distancia_m") or 0 for x in it), default=None)
        m = MISSAO.get(mid)
        if not m:
            continue
        m = resolver(m, h)
        feitos = list(f.get("extras") or [])
        for k in EXTRAS_DISTANCIA:
            if k in (m.get("extras") or []) and k not in feitos and _extra_ok(k, {"itens": it}, f.get("dia"), m, h):
                feitos.append(k)
        if feitos == list(f.get("extras") or []):
            continue
        nivel = min(len(feitos), 2)
        if f.get("ajuda"):
            nivel = min(nivel, 1)
        nova = MEDALHAS[nivel]
        antes = f.get("medalha")
        f["extras"] = feitos
        if MEDALHAS.index(nova) > MEDALHAS.index(antes if antes in MEDALHAS else "bronze"):
            f["medalha"] = nova
            ag = m["agente"]
            h.setdefault("confianca", {})
            h["confianca"][ag] = min(100, int(h["confianca"].get(ag, 20)) + CONFIANCA[nova] - CONFIANCA.get(antes, CONFIANCA[nova]))
            mud.append((mid, antes, nova))
    return mud


def _concluir(dados, h, m, agora, dia):
    a = h["ativa"]
    feitos = [k for k in m.get("extras") or [] if _extra_ok(k, a, dia, m, h)]
    nivel = min(len(feitos), 2)
    if a.get("ajuda_usada"):
        nivel = min(nivel, 1)
    medalha = MEDALHAS[nivel]
    it = a.get("itens") or []
    h["feitas"][m["id"]] = {
        "id": m["id"], "variante": m.get("variante", "A"), "em": agora, "dia": dia, "medalha": medalha, "extras": feitos,
        "ajuda": bool(a.get("ajuda_usada")), "itens": it, "recomecos": a.get("recomecos") or 0,
        "arma": next((x.get("arma") for x in it if x.get("arma")), None),
        "distancia_m": max((x.get("distancia_m") or 0 for x in it), default=None),
        "tiros": sum(int(x.get("tiros") or 1) for x in it) if it else None,
        "peso_kg": max((x.get("peso_kg") or 0 for x in it), default=None),
        "detalhe": detalhe(m, a)}
    ag = m["agente"]
    h["confianca"][ag] = min(100, int(h["confianca"].get(ag, 20)) + CONFIANCA[medalha])
    cred = int(m.get("creditos") or 0)
    desconto = min(int(h.get("divida") or 0), cred // 2)          # adiantamento do Earl: sai aos poucos, até metade de cada pagamento
    if desconto:
        h["divida"] = int(h["divida"]) - desconto
        h["feitas"][m["id"]]["desconto"] = desconto
    h["pagamentos"].append({"id": "h" + m["id"].replace(".", "") + uuid.uuid4().hex[:6], "status": "concluida", "historia": m["id"],
                            "titulo": m["titulo"], "creditos": cred - desconto, "reputacao": max(5, min(100, cred // 30)),
                            "vendedor": R.AGENTES[ag]["vendedor"], "criada": agora})
    del h["pagamentos"][:-80]
    i = ORDEM.index(m["id"])
    prox = MISSAO.get(ORDEM[i + 1]) if i + 1 < len(ORDEM) else None
    fim_cap = not prox or prox["cap"] != m["cap"]
    if fim_cap and m["cap"] not in h["paginas"]:
        h["paginas"].append(m["cap"])
    h["ativa"] = None
    txt = f"História: \"{m['titulo']}\" cumprida, medalha de {medalha}."
    if not prox:
        h["final"] = qual_final(h)
        h["fim"] = {"em": agora, "dia": dia, "final": h["final"]}
        h["hall"] = _hall_atual(h)
        txt = "História: a última página foi escrita. Abra Missões › História."
    else:
        dec = next((n for n, d in R.DECISOES.items() if fim_cap and d["cap"] == m["cap"] and not d.get("campo") and opcao(h, n) is None), None)
        if dec:
            h["decisao_pendente"] = dec
            txt += " Há uma decisão esperando por você em Missões › História."
        else:
            h["ativa"] = _nova_ativa(prox["id"], agora, dia)
            if fim_cap:
                txt += f" Capítulo {m['cap']} completo: uma página do caderno apareceu."
    _avisar(h, txt, "historia_ok")
    return medalha


def decidir(dados, n, op, agora=None):
    """Registra a decisão n ("A" ou "B") de fim de capítulo e abre o capítulo seguinte. Não tem volta nesta jornada.
    A decisão 4 não passa por aqui: é feita no campo, com o animal na frente (poupar ou abater)."""
    h = estado(dados)
    d = R.DECISOES.get(n)
    if not d or d.get("campo") or op not in ("A", "B") or opcao(h, n) is not None or h.get("decisao_pendente") != n:
        return False
    agora, dia = agora or time.time(), dados.get("dia_jogo", 0)
    h["escolhas"].append({"n": n, "opcao": op, "dia": dia, "titulo": d["titulo"], "texto": d[op]})
    h["decisao_pendente"] = None
    prox = next((i for i in ORDEM if i not in h["feitas"]), None)
    if prox:
        h["ativa"] = _nova_ativa(prox, agora, dia)
    return True


def fechar_campo(dados, agora=None):
    """Botão da missão de escolha no campo (10.6), depois de marcar o animal: "Deixar ir"."""
    h = estado(dados)
    a, m = h.get("ativa"), missao_atual(h)
    if not a or not m or m["tipo"] != "escolha" or not a.get("marcados"):
        return False
    agora, dia = agora or time.time(), dados.get("dia_jogo", 0)
    d = R.DECISOES[4]
    h["escolhas"].append({"n": 4, "opcao": "A", "dia": dia, "titulo": d["titulo"], "texto": d["A"]})
    _concluir(dados, h, m, agora, dia)
    return True


def detalhe(m, a):
    """Texto curto do que foi feito, para o Livro de missões."""
    it = a.get("itens") or []
    if m["tipo"] == "rastro":
        return f"{m['meta']} pegadas"
    if m["tipo"] == "marcar" or (m["tipo"] == "escolha" and not it):
        n = len(a.get("marcados") or {})
        return f"{n} marcado{'s' if n != 1 else ''}"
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
    m = resolver(MISSAO.get(a.get("id")), h)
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
        if m["tipo"] == "escolha":         # decisão feita no campo: abateu
            f = faltas(m, evento, a, h)
            if f:
                _quase(h, m, agora, dia, evento, "; ".join(f))
                _avisar(h, f"História: quase valeu para \"{m['titulo']}\". {f[0]}.", hud="Quase: " + f[0])
                return "quase"
            d = R.DECISOES[4]
            h["escolhas"].append({"n": 4, "opcao": "B", "dia": dia, "titulo": d["titulo"], "texto": d["B"]})
            a["abateu_algo"] = True
            a["itens"].append(_resumo_abate(evento))
            return _concluir(dados, h, m, agora, dia)
        if m["tipo"] != "abate":
            # missão de observar ou rastrear: atirar na espécie observada recomeça a contagem (em qualquer lugar)
            a["abateu_algo"] = True
            a["recomecos"] = (a.get("recomecos") or 0) + 1
            a["marcados"], a["pegadas"], a["pegadas_base"] = {}, 0, None
            _quase(h, m, agora, dia, evento, "Era para observar: a contagem recomeçou")
            _avisar(h, f"História: você abateu o animal que era para observar. A contagem de \"{m['titulo']}\" recomeçou.",
                    hud="Era para observar: recomeçou")
            return "recomecou"
        f = faltas(m, evento, a, h)
        if f:
            _quase(h, m, agora, dia, evento, "; ".join(f))
            _avisar(h, f"História: quase valeu para \"{m['titulo']}\". {'; '.join(f)}.", hud="Quase: " + "; ".join(f))
            return "quase"
        a["contados"].append(id_)
        a["itens"].append(_resumo_abate(evento))
        if len(a["contados"]) >= m["meta"]:
            return _concluir(dados, h, m, agora, dia)
        return "contou"
    if tipo == "marcado" and m["tipo"] in ("marcar", "escolha") and _casa(evento.get("especie"), m["especie"]):
        reg = (dados.get("marcados") or {}).get(id_) or {}
        if reg.get("reserva") and reg["reserva"] != m["nivel"]:
            return _nao_marcou(h, m, agora, dia, evento, f"A missão é no {R.CAPITULOS[m['cap']]['reserva']}", quase=False)
        c, agr = cond_de(m, a), h.get("agora") or {}
        sexo = reg.get("sexo", evento.get("sexo"))
        hora = evento.get("hora")
        if c.get("macho") and sexo not in (0, None):
            return _nao_marcou(h, m, agora, dia, evento, "Era fêmea, e o pedido era macho")
        if c.get("noite") and _noite(hora) is False:
            return _nao_marcou(h, m, agora, dia, evento, "Não foi de noite")
        if c.get("chamador") and not _tem(a.get("chamadores"), c["chamador"]):
            return _nao_marcou(h, m, agora, dia, evento, f"Sem usar o {R.CHAMADORES[c['chamador']][1].lower()}")
        if c.get("sem_chamador") and agora - (agr.get("chamador_ts") or 0) < SEM_CHAMADOR_S:
            return _nao_marcou(h, m, agora, dia, evento, "Você usou chamador há menos de 15 min")
        if c.get("roupa") and not _roupa_ok(agr.get("roupa"), c["roupa"]):
            return _nao_marcou(h, m, agora, dia, evento, f"Sem a roupa da missão (conjunto {c['roupa']})")
        if c.get("estrutura") and not evento.get("estrutura"):
            _avisar(h, f"História: \"{m['titulo']}\" pede a marcação de dentro de uma estrutura de caça. Entre nela e marque de novo.",
                    hud="Marque de dentro de uma estrutura")
            return None
        alvo, nome_alvo = alvo_lago(h, c)
        if nome_alvo:
            if alvo is None:               # sem censo para escolher: o macho que você marcou passa a ser ele
                h["lago"] = dict(h.get("lago") or {}, **{ALVO_LAGO["o_grande" if c.get("o_grande") else "o_herdeiro"][0]: id_})
            elif id_ != alvo:
                _avisar(h, f"História: esse não é {nome_alvo}. Continue procurando no bando.", hud=f"Esse não é {nome_alvo}")
                return None
        if c.get("dist_max") and id_ not in a["marcados"]:
            d = evento.get("distancia_m")
            if not isinstance(d, (int, float)) or d > c["dist_max"]:
                # marcou de longe: vale quando o caçador chegar perto dele (avaliar_perto, pela posição ao vivo)
                a["longe"] = {"id": id_, "dist": round(d) if isinstance(d, (int, float)) else None}
                if isinstance(d, (int, float)):
                    a.setdefault("dist_marcas", []).append(round(d, 1))
                _avisar(h, "História: é ele" + (f", a {round(d)} m" if isinstance(d, (int, float)) else "")
                        + f". Agora chegue a menos de {c['dist_max']} m dele.", hud=f"É ele: chegue a menos de {c['dist_max']} m")
                return "longe"
        if c.get("casal"):
            if sexo not in (0, 1):
                return _nao_marcou(h, m, agora, dia, evento, "Não deu para saber se era macho ou fêmea: marque de novo", quase=False)
            chave = str(sexo)
            if chave in a["marcados"] and a["marcados"][chave] != id_:
                return _nao_marcou(h, m, agora, dia, evento, "Já tem um macho; falta a fêmea" if sexo == 0 else "Já tem uma fêmea; falta o macho",
                                   quase=False)
        else:
            chave = id_
        if chave in a["marcados"]:
            return None                    # o mesmo animal marcado de novo: já contou, nada a avisar
        a["marcados"][chave] = id_
        dm = evento.get("distancia_m")
        if isinstance(dm, (int, float)) and not (c.get("dist_max") and a.get("dist_marcas")):
            a.setdefault("dist_marcas", []).append(round(dm, 1))      # 20/12: extra "marcando de 100 m ou mais"
        if c.get("define_alvo"):           # o animal marcado vira "o Fantasma" desta jornada
            h["alvo"] = {"id": id_, "dia": dia, "peso_kg": reg.get("peso_kg"), "sexo": sexo, "especie": evento.get("especie")}
        if m["tipo"] == "escolha":
            return "marcou"                # falta o botão: deixar ir
        if len(a["marcados"]) >= m["meta"]:
            return _concluir(dados, h, m, agora, dia)
        return "contou"
    return None


def avaliar_perto(dados, id_, dist_m, agora=None):
    """Missão de marcar a até X m (12.7): o animal certo já foi marcado de longe e o caçador chegou a `dist_m` dele."""
    h = dados.get("historia")
    if not isinstance(h, dict) or not h.get("iniciada") or h.get("pausada") or not h.get("ativa"):
        return None
    a = h["ativa"]
    m = resolver(MISSAO.get(a.get("id")), h)
    longe = a.get("longe") or {}
    c = cond_de(m, a) if m else {}
    if not m or m["tipo"] != "marcar" or not c.get("dist_max") or str(longe.get("id")) != str(id_):
        return None
    if not isinstance(dist_m, (int, float)) or dist_m > c["dist_max"]:
        return None
    a["marcados"][str(id_)] = str(id_)
    a.pop("longe", None)
    if len(a["marcados"]) >= m["meta"]:
        return _concluir(dados, h, m, agora or time.time(), dados.get("dia_jogo", 0))
    return "contou"


def avaliar_pegadas(dados, total, agora=None):
    """Missão de rastro: `total` = pegadas da espécie que o jogo já contou nesta reserva (carreira.json, a cada 60 s).
    A primeira leitura depois de a missão abrir (ou recomeçar) vira o zero."""
    h = dados.get("historia")
    if not isinstance(h, dict) or not h.get("iniciada") or h.get("pausada") or not h.get("ativa"):
        return None
    a = h["ativa"]
    m = resolver(MISSAO.get(a.get("id")), h)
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
    """Linha(s) da missão para a caixa de objetivos do jogo (mesmo formato dos contratos do Earl).
    19/12 9h27 (usuário, com foto: "Tela da missão corta o texto. Deve quebrar linha e aparecer a missão toda"): a caixa
    do jogo não quebra linha; o texto comprido vai em mais de uma linha da caixa (até HUD_LINHAS), o progresso na 1ª."""
    m = missao_ativa(dados)
    if not m:
        return None
    a = dados["historia"]["ativa"]
    limpo = lambda t: str(t).replace("\t", " ").replace("\n", " ").replace("\r", " ")
    hud = dados["historia"].get("hud") or {}
    if hud.get("texto") and 0 <= time.time() - (hud.get("ts") or 0) < HUD_MOTIVO_S:
        texto = hud["texto"]
    else:
        texto = objetivo(m, a)
    partes = _quebrar(limpo("História: " + texto))
    prog = f"<Progress>{progresso(a, m)}</> / {m['meta']}"
    # 21/12: da 2ª linha em diante vai a marca "c" (continua a de cima): o mod junta no mesmo objetivo
    return "\n".join("O\t" + t + "\t" + (prog if i == 0 else "") + "\t0" + ("\tc" if i else "") for i, t in enumerate(partes))


HUD_LETRAS = 60     # conferido no jogo em 17/12: a caixa de objetivos mostra ~62 letras e corta o COMEÇO da linha


def _caber(texto, n=HUD_LETRAS):
    """Linha que não cabe na caixa do jogo é cortada no fim, numa palavra inteira, para o começo ("História: ...") aparecer."""
    if len(texto) <= n:
        return texto
    corte = texto[: n - 3]
    if " " in corte[20:]:
        corte = corte[: corte.rindex(" ")]
    return corte.rstrip(" ,;:") + "..."      # três pontos comuns: a letra do jogo pode não ter o sinal de reticências


HUD_LINHAS = 3


def _quebrar(texto, n=HUD_LETRAS, maximo=HUD_LINHAS):
    """Quebra o texto em linhas de até n letras, sempre em palavra inteira; a última ainda pode ser cortada (_caber)."""
    linhas, resto = [], texto.strip()
    while resto and len(linhas) < maximo - 1 and len(resto) > n:
        corte = resto.rfind(" ", 0, n + 1)
        if corte < 10:
            corte = n
        linhas.append(resto[:corte].rstrip())
        resto = resto[corte:].strip()
    if resto:
        linhas.append(_caber(resto, n))
    return linhas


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


def epilogo(dados, h):
    """Texto do final desta jornada: o final (pelas escolhas) e o fecho com os números de verdade da caçada."""
    fim = h.get("fim") or {}
    f = R.FINAIS[h["final"]]
    fe = h["feitas"]
    itens = [x for v in fe.values() for x in v.get("itens") or []]
    dias = max(0, int(fim.get("dia") or 0) - int(h.get("dia_inicio") or 0))
    longe = max((x.get("distancia_m") or 0 for x in itens), default=0)
    caes = {}
    for x in itens:
        if x.get("cao_nome"):
            caes[x["cao_nome"]] = caes.get(x["cao_nome"], 0) + 1
    cao = max(caes, key=caes.get) if caes else None
    med = {k: sum(1 for v in fe.values() if v["medalha"] == k) for k in MEDALHAS}
    linhas = list(f["texto"])
    linhas.append(f"O jornal do condado publicou que Walter Earnshaw não matou ninguém. Foram {dias} dia{'s' if dias != 1 else ''} de caça "
                  f"e {len(itens)} animais abatidos nas missões"
                  + (f", com um tiro de {round(longe)} m que ainda vão comentar" if longe >= 150 else "") + ".")
    if cao:
        linhas.append(f"{cao} esteve ao seu lado em {caes[cao]} dessas caçadas.")
    linhas.append("O guarda, o açougueiro, o atirador e o adestrador guardaram cada um a sua página por décadas. "
                  + ("A última ficou com você." if h["final"] == 3 else "Agora ninguém precisa guardar mais nada."))
    linhas.append("O bando do lago atravessou o inverno, com o herdeiro que você poupou à frente." if opcao(h, 4) == "A"
                  else "Sem o grande e sem o herdeiro, a linhagem que Walter contou acaba neste inverno.")
    g = grande_abatido(h, dados) or {}
    kg = f"{g['peso_kg']:.1f} kg".replace(".", ",") if isinstance(g.get("peso_kg"), (int, float)) and g["peso_kg"] else None
    pts = f"{round(g['pontos'])} pontos" if isinstance(g.get("pontos"), (int, float)) and g["pontos"] > 0 else None
    if kg and pts:
        linhas.append(f"O grande do lago pesava {kg} e " + (f"deu troféu de {g['medalha']}, com {pts}." if g.get("medalha") else f"fez {pts}, sem medalha.")
                      + " Você riscou o último nome da lista de Walter.")
    else:
        linhas.append((f"O grande do lago pesava {kg}. " if kg else "") + "Você riscou o último nome da lista de Walter.")
    return {"n": h["final"], "titulo": f["titulo"], "texto": linhas, "medalhas": med, "dias": dias,
            "grande": g or None,
            "escolhas": [{"titulo": e.get("titulo"), "texto": e.get("texto"), "dia": e.get("dia")} for e in h["escolhas"]]}


def painel(dados, ctx=None):
    """Tudo o que a aba História mostra. ctx (opcional): nome_arma(id) → texto, janela(nivel, especie) → [[a, b]],
    hora (do jogo), nivel (onde o caçador está), nome_especie(tag) → texto, grupo(tag) → chave do grupo.
    O que ainda não aconteceu NÃO sai daqui (missões seguintes, capítulo fechado, página que falta, decisões futuras)."""
    ctx = ctx or {}
    nome_arma = ctx.get("nome_arma") or (lambda x: x or "")
    nome_esp = ctx.get("nome_especie") or (lambda t: nome_especie(t) or t or "")
    grupo = ctx.get("grupo") or (lambda t: None)
    h = estado(dados)
    feitas = h["feitas"]
    hall = _hall_atual(h)
    saida = {"titulo": R.TITULO, "capa": R.CAPA, "como_funciona": [{"titulo": a, "texto": b} for a, b in T.COMO_FUNCIONA], "total": R.TOTAL_MISSOES, "capitulos_total": len(R.TAMANHOS),
             "iniciada": bool(h["iniciada"]), "pausada": bool(h["pausada"]), "feitas": len(feitas),
             "esconde_mapa": esconde_mapa(dados), "jornadas": hall["jornadas"], "divida": int(h.get("divida") or 0),
             "reescrita": bool(h.get("reescrita")) and not h["iniciada"]}
    a = h.get("ativa")
    m = missao_atual(h)
    cap_atual = m["cap"] if m else max((MISSAO[i]["cap"] for i in feitas), default=1)
    saida["capitulo"] = cap_atual
    saida["fim_parcial"] = False
    # --- decisão esperando, ou o final
    dp = h.get("decisao_pendente")
    if dp and h["iniciada"]:
        d = R.DECISOES[dp]
        saida["decisao"] = {"n": dp, "cap": d["cap"], "titulo": d["titulo"], "texto": d["texto"], "A": d["A"], "B": d["B"],
                            "fecho": R.CAPITULOS[d["cap"]].get("fecho")}
    if h.get("final") and h["iniciada"]:
        saida["final"] = epilogo(dados, h)
    tp = tela_pendente(h)
    if tp:
        saida["tela"] = _tela(h, tp)
    # --- missão ativa
    if m and h["iniciada"]:
        ag = R.AGENTES[m["agente"]]
        janela = (ctx.get("janela") or (lambda *_: None))(m["nivel"], m["especie"]) or []
        falta = _falta_para(ctx.get("hora"), janela)
        cap = R.CAPITULOS[m["cap"]]
        c = cond_de(m, a)
        pg = f"{progresso(a, m)} / {m['meta']}"
        if c.get("casal"):
            mc = a.get("marcados") or {}
            objetivos = [{"txt": "Marcar um macho no binóculo", "ok": "0" in mc}, {"txt": "Marcar uma fêmea no binóculo", "ok": "1" in mc}]
        elif m["tipo"] == "escolha":
            objetivos = [{"txt": objetivo(m, a), "ok": bool(a.get("marcados"))}]
        elif m["tipo"] == "marcar" and c.get("o_grande"):       # 12.7: marcar o animal certo e chegar perto dele (em qualquer ordem)
            objetivos = [{"txt": "Marcar o grande do lago no binóculo", "ok": bool(a.get("longe") or a.get("marcados"))},
                         {"txt": f"Chegar a menos de {c.get('dist_max') or 80} m dele", "ok": bool(a.get("marcados"))}]
        else:
            objetivos = [{"txt": objetivo(m, a), "ok": False, "prog": pg}]
        saida["missao"] = {
            "id": m["id"], "cap": m["cap"], "n": m["n"], "de": R.TAMANHOS[m["cap"] - 1], "titulo": m["titulo"],
            "agente": m["agente"], "agente_nome": nome_agente(m), "agente_icone": ag["icone"], "fala": m["fala"], "motivo": m["motivo"],
            "especie": m["especie"], "especie_nome": nome_esp(m["especie"]), "grupo": m.get("grupo") or grupo(m["especie"]), "tipo": m["tipo"],
            "objetivos": objetivos, "requisitos": requisitos(m, a), "progresso": progresso(a, m), "meta": m["meta"],
            "extras": [{"k": k, "txt": extra_txt(k, m)} for k in m.get("extras") or []],
            "calibre": m.get("calibre"), "arma_txt": m.get("arma_txt"), "roupa": c.get("roupa"), "chamador": c.get("chamador"),
            "chamariz": c.get("chamariz"), "lugar": m["lugar"], "nivel": m["nivel"], "reserva": cap["reserva"], "circulo": m["circulo"],
            "aqui": ctx.get("nivel") == m["nivel"], "janela": _faixas(janela), "falta_h": falta, "hora": ctx.get("hora"),
            "ajuda": bool(a.get("ajuda")), "ajuda_usada": bool(a.get("ajuda_usada")), "recomecos": a.get("recomecos") or 0,
            "creditos": m.get("creditos"),
            "solto": list(a.get("solto") or []),
            "campo": {"marcou": bool(a.get("marcados")), "botao": "Deixar ir (poupar)"} if m["tipo"] == "escolha" else None}
        qual = next((k for k in ALVO_LAGO if c.get(k) or (m.get("cond") or {}).get(k)), None)
        if qual:                               # o animal certo desta missão (escolhido no censo do save)
            lg, campo = h.get("lago") or {}, ALVO_LAGO[qual][0]
            saida["missao"]["alvo_lago"] = {"qual": campo, "escolhido": lg.get(campo) is not None, "solto": qual in (a.get("solto") or []),
                                            "info": lg.get(campo + "_info"), "trocou": lg.get(campo + "_trocou"),
                                            "longe": (a.get("longe") or {}).get("dist") if a.get("longe") else None,
                                            "marcado_longe": bool(a.get("longe"))}
    # --- capítulos
    caps = []
    for i, tam in enumerate(R.TAMANHOS, start=1):
        c = R.CAPITULOS.get(i)
        ids = [x["id"] for x in R.MISSOES if x["cap"] == i]
        fe = [feitas[x] for x in ids if x in feitas]
        aberto = bool(c) and bool(h["iniciada"]) and (i <= cap_atual)
        med = {k: sum(1 for f in fe if f["medalha"] == k) for k in MEDALHAS}
        lidos = set(h.get("lidos") or [])
        caps.append({"n": i, "tamanho": tam, "aberto": bool(aberto), "nome": c["nome"] if aberto else None,
                     "reserva": c["reserva"] if aberto else None, "feitas": len(fe), "medalhas": med,
                     "completo": bool(ids) and len(fe) == len(ids) == tam,
                     # reler: só o que já foi mostrado nesta jornada
                     "abertura": _tela(h, f"abre{i}") if aberto and f"abre{i}" in lidos else None,
                     "fechamento": _tela(h, f"fecha{i}") if aberto and f"fecha{i}" in lidos else None})
    saida["capitulos"] = caps
    saida["prologo"] = _tela(h, "prologo") if "prologo" in set(h.get("lidos") or []) else None
    # --- caderno
    pags = []
    for i in range(1, len(R.TAMANHOS) + 1):
        tem = i in h["paginas"] and i in R.CAPITULOS
        p = R.CAPITULOS[i].get("pagina") if tem else None
        if tem and i == 12 and h.get("final"):
            p = {"titulo": "A última página", "texto": R.FINAIS[h["final"]]["texto"]}
        tem = bool(tem and p)
        pags.append({"n": i, "tem": tem, "titulo": p["titulo"] if tem else None, "texto": p["texto"] if tem else None,
                     "fecho": (R.CAPITULOS[i].get("fecho") or None) if tem else None})
    lidos_set = set(h.get("lidos") or [])
    diario = [t for t in (_tela(h, f"desc{i}") for i in ORDEM if i in feitas and f"desc{i}" in lidos_set) if t]
    saida["caderno"] = {"paginas": pags, "achadas": sum(1 for p in pags if p["tem"]), "escolhas": h["escolhas"], "escolhas_total": len(R.DECISOES),
                        "diario": [{"id": t["id"], "cap": t["cap"], "titulo": t["titulo"], "agente_nome": t["agente_nome"], "texto": t["texto"]} for t in diario]}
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
    # --- cards de capítulo: os desta jornada e, para os capítulos ainda não fechados nela, os de uma jornada anterior
    antigos = (h.get("hall") or {}).get("cartoes") or {}
    cart = []
    for i in range(1, len(R.TAMANHOS) + 1):
        x = cartao(h, i, dados) or (dict(antigos[str(i)], de_antes=True) if str(i) in antigos else None)
        cart.append(dict(x, tem=True, grupo=grupo(x["animal"])) if x else {"n": i, "tem": False})
    saida["cartoes"] = cart
    # --- tabelas
    livro = []
    for i in ORDEM:
        f = feitas.get(i)
        if not f:
            continue
        mm = resolver(MISSAO[i], {"escolhas": [{"n": MISSAO[i].get("decisao"), "opcao": f.get("variante", "A")}]})
        livro.append({"id": i, "titulo": mm["titulo"], "agente": mm["agente"], "agente_nome": nome_agente(mm),
                      "agente_icone": R.AGENTES[mm["agente"]]["icone"], "especie": mm["especie"], "grupo": mm.get("grupo") or grupo(mm["especie"]),
                      "especie_nome": nome_esp(mm["especie"]), "detalhe": f.get("detalhe") or "", "arma": nome_arma(f.get("arma")) if f.get("arma") else "",
                      "distancia_m": f.get("distancia_m") if f.get("itens") else None,
                      "tiros": f.get("tiros") if f.get("itens") else None, "medalha": f["medalha"], "dia": f.get("dia"),
                      "ajuda": f.get("ajuda")})
    esp, arsenal = {}, {}
    for i, f in feitas.items():
        mm = MISSAO[i]
        e = esp.setdefault(mm["especie"], {"especie": mm["especie"], "grupo": mm.get("grupo") or grupo(mm["especie"]), "nome": nome_esp(mm["especie"]),
                                           "missoes": 0, "abates": 0, "longe": 0, "pesado": 0, "medalha": -1})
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
    saida["tabelas"] = {
        "livro": livro,
        "especies": sorted(esp.values(), key=lambda e: -e["missoes"]), "especies_total": len({x["especie"] for x in R.MISSOES}),
        "arsenal": [dict(v, missoes=len(v["missoes"]), acerto=round(100 * v["abates"] / v["tiros"]) if v["tiros"] else None)
                    for v in sorted(arsenal.values(), key=lambda v: -v["abates"])],
        "quase": [dict(q, nome=q.get("especie_nome") or nome_esp(q.get("especie"))) for q in reversed(h["quase"][-30:])],
        "caminho": [dict(c, nome=c.get("especie_nome") or nome_esp(c.get("especie"))) for c in reversed(h["caminho"][-30:])]}
    # --- medalhas e troféus (o que já foi ganho em jornadas anteriores continua aparecendo)
    cont = {k: sum(1 for f in feitas.values() if f["medalha"] == k) for k in MEDALHAS}
    saida["medalhas"] = {
        "contagem": cont,
        "trofeus": [{"n": c["n"], "tem": c["n"] in hall["trofeus"], "nome": R.CAPITULOS[c["n"]]["nome"] if c["n"] in hall["trofeus"] else None} for c in caps],
        "finais": [{"n": n, "tem": n in hall["finais"], "titulo": R.FINAIS[n]["titulo"] if n in hall["finais"] else None} for n in sorted(R.FINAIS)],
        "especiais": [{"tem": k in hall["especiais"], "nome": nome if k in hall["especiais"] else None, "como": como if k in hall["especiais"] else None}
                      for k, nome, como in ESPECIAIS]}
    return saida
