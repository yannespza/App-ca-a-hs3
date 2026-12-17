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
"""
import time
import uuid

import historia_roteiro as R
import historia_textos as T
from especies import nome_especie
from missoes import nao_percebeu, plural

MISSAO = {m["id"]: m for m in R.MISSOES}
ORDEM = [m["id"] for m in R.MISSOES]
MEDALHAS = ("bronze", "prata", "ouro")
CONFIANCA = {"bronze": 8, "prata": 12, "ouro": 16}
COMER_M = 250          # caiu a até 250 m de uma área de alimentação da espécie = estava comendo (o bicho corre antes de cair)
ORGAOS_VITAIS = ("Animals.Organs.Lungs", "Animals.Organs.Heart")
NOITE = (19.5, 5.0)    # das 19h30 às 5h (as espécies de hábito noturno comem das 19h35 às 4h23 no Colorado e das 20h10 às 4h59 no Texas)
ENTARDECER = (15.5, 20.5)
SEM_CHAMADOR_S = 900   # "sem chamador": nenhum chamador na mão nos últimos 15 minutos
CAES = {"Pointer": "um cão de aponte (Braco)", "Bayer": "um cão de acuar (Coonhound ou Foxhound)", "Retriever": "um cão de busca (Labrador)",
        "BloodHound": "um cão de rastro (Bávaro)"}
ZONA_PT = {"Eating": "numa área de alimentação", "Drinking": "numa área de bebida", "Sleeping": "numa área de descanso"}
ESPECIAIS = [("fim", "Até a última página", "Terminar a história"), ("sem_ajuda", "No escuro", "Terminar a história sem ligar a ajuda do mapa"),
             ("cap_ouro", "Capítulo de ouro", "Um capítulo inteiro com medalha de ouro"), ("mesmo", "Sempre o mesmo", "O mesmo animal do começo ao fim do capítulo 11"),
             ("limpo", "Mão limpa", "20 missões de abate com um tiro só em cada animal"), ("longe", "De longe", "Um abate de missão a 300 m ou mais")]


def _casa(t, esp):
    t, esp = str(t or ""), str(esp or "")
    return bool(t and esp) and (t == esp or t.startswith(esp + ".") or esp.startswith(t + "."))


def _noite(h, faixa=NOITE):
    if not isinstance(h, (int, float)):
        return None
    a, b = faixa
    return (a <= h < b) if a < b else (h >= a or h < b)


def estado(dados):
    h = dados.get("historia")
    if not isinstance(h, dict):
        h = dados["historia"] = {}
    for k, v in (("versao", 2), ("iniciada", None), ("pausada", False), ("ativa", None), ("feitas", {}), ("quase", []),
                 ("caminho", []), ("paginas", []), ("escolhas", []), ("confianca", {}), ("pagamentos", []), ("copia", None),
                 ("decisao_pendente", None), ("final", None), ("fim", None), ("alvo", None), ("divida", 0), ("agora", {}),
                 ("hall", {"finais": [], "medalhas": {}, "trofeus": [], "jornadas": 0, "especiais": []})):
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
        ag = R.AGENTES[m["agente"]]
        return {"chave": chave, "tipo": "descoberta", "cap": m["cap"], "id": i, "titulo": m["titulo"],
                "sub": f"Missão {m['cap']}.{m['n']} cumprida", "agente_nome": ag["nome"],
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
    return r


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
    return {"finais": sorted(fin), "medalhas": med, "trofeus": sorted(tro), "jornadas": int(hall.get("jornadas") or 0), "especiais": sorted(esp)}


def recomecar(dados):
    """Volta à capa guardando o que é do caçador para sempre: finais vistos, melhores medalhas, troféus e especiais.
    A jornada nova começa pelo botão INICIAR, que faz outra cópia de segurança."""
    h = estado(dados)
    hall = _hall_atual(h)
    hall["jornadas"] = int(hall.get("jornadas") or 0) + (1 if h.get("iniciada") else 0)
    pend = [p for p in h.get("pagamentos") or [] if p.get("status") == "concluida"]      # o que ainda não foi pago continua a pagar
    dados["historia"] = {"hall": hall, "pagamentos": pend, "divida": h.get("divida") or 0}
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
    if m["tipo"] in ("marcar", "escolha", "final"):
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
    if cal and not str(ev.get("calibre") or "").startswith(cal):
        f.append(f"Não foi com {m.get('arma_txt') or 'a arma da missão'}")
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
        if ev.get("zona_tipo") not in zt and not any(isinstance(perto.get(t), (int, float)) and perto[t] <= COMER_M for t in zt):
            f.append("Não estava " + " nem ".join(ZONA_PT.get(t, "na área pedida") for t in zt))
    if c.get("noite") and _noite(ev.get("hora_jogo")) is False:
        f.append("Não foi de noite")
    if c.get("cao") and not ev.get("cao"):
        f.append("Sem cão em campo")
    if c.get("torre") and not ev.get("torre"):
        f.append("Não foi de uma torre")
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
    if c.get("deitado"):
        r.append("Deitado")
    if c.get("sem_luneta"):
        r.append("Sem luneta na arma")
    if c.get("macho_adulto"):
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
    extra = (": " + ", ".join(x[0].lower() + x[1:] for x in req)) if req else ""
    if m["tipo"] == "rastro":
        return f"Examine {n} pegadas de {nome}, sem atirar nele"
    if m["tipo"] == "marcar":
        return f"Marque no binóculo {n} {plural(nome, n)}{' diferentes' if n > 1 else ''}, sem atirar{extra}"
    if m["tipo"] == "escolha":
        return f"Ache um macho de {nome}: abata, ou marque no binóculo e deixe ir"
    if m["tipo"] == "final":
        return f"Marque um {nome} no binóculo no fim da tarde. Atirar ou não é com você"
    return f"Abata {n} {plural(nome, n)}" + (f" com {m['arma_txt'][0].lower() + m['arma_txt'][1:]}" if m.get("arma_txt") else "") + extra


def _extra_ok(k, a, dia, m=None, h=None):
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
    if k == "cao_tipo":
        return bool(it) and all((x.get("cao_tipo") or "") == (m or {}).get("cao_tipo") for x in it)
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
                                   "estado_animal", "orgaos", "dia_jogo", "ts", "reserva")} | {
        "cao": bool(ev.get("cao")), "cao_nome": c.get("nome"), "cao_tipo": partes[2] if len(partes) > 2 else None}


def _avisar(h, texto, tipo="historia"):
    h["aviso"] = {"ts": time.time(), "texto": texto, "tipo": tipo}


def _quase(h, m, agora, dia, ev, faltou):
    h["quase"].append({"missao": m["id"], "ts": agora, "dia": dia, "especie": ev.get("especie") or ev.get("especie_jogo"),
                       "especie_nome": ev.get("especie_nome"), "faltou": faltou})
    del h["quase"][:-100]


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
        h["fim"] = {"em": agora, "dia": dia, "final": h["final"], "atirou": bool(a.get("atirou"))}
        h["hall"] = _hall_atual(h)
        txt = "História: a última página foi escrita. Abra a aba História."
    else:
        dec = next((n for n, d in R.DECISOES.items() if fim_cap and d["cap"] == m["cap"] and not d.get("campo") and opcao(h, n) is None), None)
        if dec:
            h["decisao_pendente"] = dec
            txt += " Há uma decisão esperando por você na aba História."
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
    """Botão da missão de escolha no campo, depois de marcar o animal: "Deixar ir" (10.6) ou "Fechar o caderno" (12.8)."""
    h = estado(dados)
    a, m = h.get("ativa"), missao_atual(h)
    if not a or not m or m["tipo"] not in ("escolha", "final") or not a.get("marcados"):
        return False
    agora, dia = agora or time.time(), dados.get("dia_jogo", 0)
    if m["tipo"] == "escolha":
        d = R.DECISOES[4]
        h["escolhas"].append({"n": 4, "opcao": "A", "dia": dia, "titulo": d["titulo"], "texto": d["A"]})
    _concluir(dados, h, m, agora, dia)
    return True


def detalhe(m, a):
    """Texto curto do que foi feito, para o Livro de missões."""
    it = a.get("itens") or []
    if m["tipo"] == "rastro":
        return f"{m['meta']} pegadas"
    if m["tipo"] in ("marcar", "final") or (m["tipo"] == "escolha" and not it):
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
        if m["tipo"] == "final":           # a última missão: atirar é permitido e muda só a última frase
            a["abateu_algo"] = a["atirou"] = True
            a["itens"].append(_resumo_abate(evento))
            a["marcados"].setdefault("x", id_)
            return _concluir(dados, h, m, agora, dia)
        if m["tipo"] == "escolha":         # decisão feita no campo: abateu
            f = faltas(m, evento, a, h)
            if f:
                _quase(h, m, agora, dia, evento, "; ".join(f))
                _avisar(h, f"História: quase valeu para \"{m['titulo']}\". {f[0]}.")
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
            _avisar(h, f"História: você abateu o animal que era para observar. A contagem de \"{m['titulo']}\" recomeçou.")
            return "recomecou"
        f = faltas(m, evento, a, h)
        if f:
            _quase(h, m, agora, dia, evento, "; ".join(f))
            _avisar(h, f"História: quase valeu para \"{m['titulo']}\". {f[0]}.")
            return "quase"
        a["contados"].append(id_)
        a["itens"].append(_resumo_abate(evento))
        if len(a["contados"]) >= m["meta"]:
            return _concluir(dados, h, m, agora, dia)
        return "contou"
    if tipo == "marcado" and m["tipo"] in ("marcar", "escolha", "final") and _casa(evento.get("especie"), m["especie"]):
        reg = (dados.get("marcados") or {}).get(id_) or {}
        if reg.get("reserva") and reg["reserva"] != m["nivel"]:
            return None
        c, agr = cond_de(m, a), h.get("agora") or {}
        sexo = reg.get("sexo", evento.get("sexo"))
        hora = evento.get("hora")
        if c.get("macho") and sexo not in (0, None):
            return None
        if c.get("noite") and _noite(hora) is False:
            return None
        if m["tipo"] == "final" and _noite(hora, ENTARDECER) is False:
            return None
        if c.get("chamador") and not _tem(a.get("chamadores"), c["chamador"]):
            return None
        if c.get("sem_chamador") and agora - (agr.get("chamador_ts") or 0) < SEM_CHAMADOR_S:
            return None
        if c.get("roupa") and not _roupa_ok(agr.get("roupa"), c["roupa"]):
            return None
        if c.get("casal"):
            if sexo not in (0, 1):
                return None
            chave = str(sexo)
        else:
            chave = id_
        if chave in a["marcados"]:
            return None
        a["marcados"][chave] = id_
        if c.get("define_alvo"):           # o animal marcado vira "o Fantasma" desta jornada
            h["alvo"] = {"id": id_, "dia": dia, "peso_kg": reg.get("peso_kg"), "sexo": sexo, "especie": evento.get("especie")}
        if m["tipo"] in ("escolha", "final"):
            return "marcou"                # falta o botão: deixar ir / fechar o caderno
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
    """Linha da missão para a caixa de objetivos do jogo (mesmo formato dos contratos do Earl)."""
    m = missao_ativa(dados)
    if not m:
        return None
    a = dados["historia"]["ativa"]
    limpo = lambda t: str(t).replace("\t", " ").replace("\n", " ").replace("\r", " ")
    return "O\t" + _caber(limpo("História: " + objetivo(m, a))) + "\t" + f"<Progress>{progresso(a, m)}</> / {m['meta']}" + "\t0"


HUD_LETRAS = 60     # conferido no jogo em 17/12: a caixa de objetivos mostra ~62 letras e corta o COMEÇO da linha


def _caber(texto, n=HUD_LETRAS):
    """Linha que não cabe na caixa do jogo é cortada no fim, numa palavra inteira, para o começo ("História: ...") aparecer."""
    if len(texto) <= n:
        return texto
    corte = texto[: n - 3]
    if " " in corte[20:]:
        corte = corte[: corte.rindex(" ")]
    return corte.rstrip(" ,;:") + "..."      # três pontos comuns: a letra do jogo pode não ter o sinal de reticências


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
    linhas.append(f"Foram {dias} dia{'s' if dias != 1 else ''} de caça e {len(itens)} animais abatidos nas missões"
                  + (f", com um tiro de {round(longe)} m que ainda vão comentar" if longe >= 150 else "") + ".")
    if cao:
        linhas.append(f"{cao} esteve ao seu lado em {caes[cao]} dessas caçadas.")
    linhas.append("O guarda, o açougueiro, o atirador e o adestrador guardaram cada um a sua página por décadas. "
                  + ("Agora ninguém precisa guardar mais nada." if h["final"] in (1, 2) else "Você sabe o peso disso."))
    linhas.append("O bando do lago atravessou o inverno." + (" O herdeiro que você poupou está entre eles." if opcao(h, 4) == "A" else ""))
    linhas.append("No último entardecer você atirou. O lago ficou em silêncio por um bom tempo." if fim.get("atirou")
                  else "No último entardecer você só olhou. Era o que Walter fazia.")
    return {"n": h["final"], "titulo": f["titulo"], "texto": linhas, "medalhas": med, "dias": dias,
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
             "esconde_mapa": esconde_mapa(dados), "jornadas": hall["jornadas"], "divida": int(h.get("divida") or 0)}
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
        elif m["tipo"] in ("escolha", "final"):
            objetivos = [{"txt": objetivo(m, a), "ok": bool(a.get("marcados"))}]
        else:
            objetivos = [{"txt": objetivo(m, a), "ok": False, "prog": pg}]
        saida["missao"] = {
            "id": m["id"], "cap": m["cap"], "n": m["n"], "de": R.TAMANHOS[m["cap"] - 1], "titulo": m["titulo"],
            "agente": m["agente"], "agente_nome": ag["nome"], "agente_icone": ag["icone"], "fala": m["fala"], "motivo": m["motivo"],
            "especie": m["especie"], "especie_nome": nome_esp(m["especie"]), "grupo": m.get("grupo") or grupo(m["especie"]), "tipo": m["tipo"],
            "objetivos": objetivos, "requisitos": requisitos(m, a), "progresso": progresso(a, m), "meta": m["meta"],
            "extras": [{"k": k, "txt": ("Com " + CAES[m["cao_tipo"]]) if k == "cao_tipo" and m.get("cao_tipo") in CAES else R.EXTRAS[k]}
                       for k in m.get("extras") or []],
            "calibre": m.get("calibre"), "arma_txt": m.get("arma_txt"), "roupa": c.get("roupa"), "chamador": c.get("chamador"),
            "chamariz": c.get("chamariz"), "lugar": m["lugar"], "nivel": m["nivel"], "reserva": cap["reserva"], "circulo": m["circulo"],
            "aqui": ctx.get("nivel") == m["nivel"], "janela": _faixas(janela), "falta_h": falta, "hora": ctx.get("hora"),
            "ajuda": bool(a.get("ajuda")), "ajuda_usada": bool(a.get("ajuda_usada")), "recomecos": a.get("recomecos") or 0,
            "creditos": m.get("creditos"),
            "solto": list(a.get("solto") or []),
            "campo": ({"marcou": bool(a.get("marcados")), "botao": "Deixar ir (poupar)" if m["tipo"] == "escolha" else "Fechar o caderno"}
                      if m["tipo"] in ("escolha", "final") else None)}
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
    # --- tabelas
    livro = []
    for i in ORDEM:
        f = feitas.get(i)
        if not f:
            continue
        mm = resolver(MISSAO[i], {"escolhas": [{"n": MISSAO[i].get("decisao"), "opcao": f.get("variante", "A")}]})
        livro.append({"id": i, "titulo": mm["titulo"], "agente": mm["agente"], "agente_nome": R.AGENTES[mm["agente"]]["nome"],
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
