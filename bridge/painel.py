"""Lote de 02/12: estande de tiro, coleção, lucro por espécie, gráfico da população, temporada do Earl,
preço do Earl pelo censo, comparação de armas, energia e licença no card, zonas de cada animal, tocaia,
dossiê, calendário de maturação, troféu para compartilhar e cópia automática do save.

As funções recebem o Companion (c). Os ajudantes do companion (nome_especie, grupo_de, distancia_m...) são postos
aqui por ele ao iniciar (painel.ligar(...)), para não importar o companion de volta.
"""
import math
import os
import random
import re
import shutil
import time

import balistica
import extras
import rotas
import dia_reserva

nome_especie = grupo_de = distancia_m = nome_grupo = None
NOME_ZONA_TIPO = {}
AVES, PREDADORES_G = set(), set()


def ligar(**kw):
    globals().update(kw)


def _mesma(a, b):
    return bool(a and b) and (a == b or a.startswith(b + ".") or b.startswith(a + "."))


def _dados_jogo(c):
    return c.cache.json(c.caminho("jogo_dados.json"), None) or {}


def _abates(c):
    return [a for a in c.dados.get("abates") or [] if not a.get("natural")]


def _nome_arma(itens_por_item, arma_id):
    if not arma_id:
        return None
    a = str(arma_id).removesuffix("_C")
    it = itens_por_item.get("HS3InventoryItemDefinition:" + a)
    return (it or {}).get("nome") or a.replace("ID_", "").replace("_", " ")


# ------------------------------------------------------------------ armas na mochila e energia no card (66, 68)
def armas_mochila(c):
    """Armas que estão na mochila, com a munição montada (armas.json) ou a primeira que a arma aceita."""
    eq = c.equipamento() or {}
    montadas = (c.cache.json(c.caminho("armas.json"), None) or {}).get("municao") or {}
    return _armas_de(c, eq.get("mochila") or [], montadas)


def _armas_de(c, mochila, montadas):
    """Armas de uma lista de itens da mochila (a de agora ou a de um setup salvo), com a munição montada."""
    dados = _dados_jogo(c)
    itens = dados.get("itens") or []
    por_item = {i.get("item"): i for i in itens}
    por_item.update({str(i.get("item") or "").split(":")[-1]: i for i in itens if i.get("item")})
    por_id = {i.get("id"): i for i in itens}
    out = []
    for m in mochila or []:
        if not str(m.get("tipo") or "").startswith("Inventory.Weapon"):
            continue
        it = por_item.get(m.get("item")) or por_item.get(str(m.get("item") or "").split(":")[-1])
        if not it:
            continue
        cals = [t for t in it.get("compat") or [] if t.startswith("Inventory.Ammo")]
        mun = None
        for a in montadas.get(it["id"]) or []:
            ai = por_id.get(a)
            if ai and str(ai.get("tipo") or "").endswith("Attachments.Ammo"):
                mun = next((t for t in ai.get("compat") or [] if t.startswith("Inventory.Ammo")), None)
        out.append({"id": it["id"], "item": it["item"], "nome": it.get("nome"), "calibre": mun or (cals[0] if cals else None),
                    "calibres": cals, "icone": it.get("icone")})
    return out


def arma_na_mao(c):
    """02/12: a arma que está na sua mão agora (o mod lê a barra de itens do jogo; arma_mao.json). Devolve o id do
    item (ex.: "ID_Winchester_Model70_ExtremeWeatherSS") só se for uma arma da mochila; senão None."""
    if not c.conectado():
        return None
    try:
        r = c.cache.json(c.caminho("arma_mao.json"), None) or {}
    except Exception:
        return None
    item = str(r.get("item") or "").removesuffix("_C")
    if not item:
        return None
    # 02/12 (sonda no jogo): o mod lê HS3InventoryManagerComponent.EquippedInstance (B_GunInstance_<arma>_C → ID_<arma>)
    nomes = {item, item.removeprefix("ID_"), "ID_" + item.removeprefix("ID_")}
    for x in armas_mochila(c):
        it = str(x.get("item") or "").split(":")[-1]
        if it in nomes:
            return it
    # 26/12 (no jogo: a BRX 1 Carbon, ID_Beretta_BRX1_C, na mão vira B_GunInstance_Beretta_BRX1_C): variantes da mesma arma
    # dividem o objeto, e o nome não bate com o da mochila. Vale a única arma da mochila que começa por ele; se as duas
    # começam (BRX 1 de duas cores), o espaço decide: 0 = arma 1, 4 = arma 2
    if "GunInstance" in str(r.get("classe") or ""):
        raiz = "ID_" + item.removeprefix("ID_") + "_"
        var = [m for m in (c.equipamento() or {}).get("mochila") or [] if m.get("tipo") == "Inventory.Weapon"
               and str(m.get("item") or "").split(":")[-1].startswith(raiz)]
        if len(var) > 1:
            var = [m for m in var if m.get("idx") == {0: 0, 4: 1}.get(r.get("espaco"), -1)]
        if var:
            return str(var[0]["item"]).split(":")[-1]
    return None                                   # binóculo, chamador, mão vazia...


def _arma_recente(c):
    """Arma na mão agora (02/12); senão a do último tiro (abate ou animal alvejado) nos últimos 30 min."""
    mao = arma_na_mao(c)
    if mao:
        return mao
    agora = time.time()
    tiros = [(a.get("ts") or 0, a.get("arma")) for a in (c.dados.get("abates") or [])[-15:] if a.get("arma")]
    for a in (c.alvejados() or {}).values():
        if a.get("arma"):
            tiros.append((a.get("ts") or 0, a.get("arma")))
    tiros = [t for t in tiros if agora - t[0] <= 1800]
    return str(max(tiros)[1]).removesuffix("_C") if tiros else None


def energia_ficha(c, a):
    """68: energia da bala no animal, pela distância. Arma: a do último tiro; senão a melhor da mochila para a espécie."""
    esp, dist = a.get("especie"), a.get("distancia_m")
    if not esp or not isinstance(dist, (int, float)):
        return None
    armas = [x for x in armas_mochila(c) if x.get("calibre")]
    if not armas:
        return None
    linha = next((l for l in c.tabela_calibres() if l.get("animal") == esp), None) \
        or next((l for l in c.tabela_calibres() if _mesma(l.get("animal"), esp)), None)
    serve = (lambda cal: extras.carga_serve(linha, cal)) if linha else (lambda cal: None)
    notas = []
    for x in armas:
        r = balistica.avaliar(x["calibre"], dist, esp, serve(x["calibre"]))
        if r:
            notas.append((x, r))
    if not notas:
        return None
    recente = _arma_recente(c)
    ordem = {"boa": 0, "fraca": 1, "ineficaz": 2}
    escolhida = next((n for n in notas if recente and n[0]["item"].endswith(":" + recente)), None) \
        or min(notas, key=lambda n: (ordem[n[1]["nivel"]], -(n[1].get("energia") or 0)))
    x, r = escolhida
    out = dict(r, arma=x["nome"])
    melhor = min(notas, key=lambda n: (ordem[n[1]["nivel"]], -(n[1].get("energia") or 0)))
    if ordem[melhor[1]["nivel"]] < ordem[r["nivel"]]:
        out["outra"] = melhor[0]["nome"]
    return out


def _melhor_para(c, armas, tag, dist):
    """(posição no ranking, nome da arma, nível) da melhor arma da lista para a espécie à distância; None = nenhuma serve."""
    linha = next((l for l in c.tabela_calibres() if l.get("animal") == tag), None) \
        or next((l for l in c.tabela_calibres() if _mesma(l.get("animal"), tag)), None)
    ordem = {"boa": 0, "fraca": 1, "ineficaz": 2}
    melhor = None
    for x in armas:
        if not x.get("calibre"):
            continue
        r = balistica.avaliar(x["calibre"], dist, tag, extras.carga_serve(linha, x["calibre"]) if linha else None)
        if r and r.get("nivel") in ordem:
            n = (ordem[r["nivel"]], -(r.get("energia") or 0), x.get("nome"), r["nivel"])
            if melhor is None or n < melhor:
                melhor = n
    return (melhor[0], melhor[2], melhor[3]) if melhor else None


AVES_TIRO = ("Bird", "Duck", "Goose", "Teal", "Turkey", "Pheasant", "Quail", "Dove", "Grouse", "Partridge", "Woodcock",
             "Mallard", "Pintail", "Bufflehead", "Chukar")


def dist_tipica(tag):
    """Distância de tiro de referência para comparar armas: aves ~30 m (chumbo), bicho pequeno ~80 m, o resto 150 m."""
    t = tag or ""
    if any(k in t for k in AVES_TIRO):
        return 30
    return 80 if balistica.porte(t) == "pequeno" else 150


def sugerir_setup(c, tag, dist=None):
    """04/12: ao aceitar um contrato, um setup salvo serve melhor para a espécie do que a mochila de agora?
    Devolve {idx, nome, arma, nivel, agora, dist} ou None. Só sugere; trocar a mochila continua sendo um toque seu."""
    if not tag or not (c.dados.get("setups") or []):
        return None
    dist = dist or dist_tipica(tag)
    eq = (c.equipamento() or {}).get("mochila")
    if not eq:
        return None                                   # mochila ainda não lida: não dá para comparar
    agora = _melhor_para(c, armas_mochila(c), tag, dist)
    if agora and agora[0] == 0:
        return None                                   # a mochila já tem arma boa para ela
    melhor = None
    for i, s in enumerate(c.dados.get("setups") or []):
        foto = s.get("foto") or {}
        armas = _armas_de(c, [x for x in foto.get("itens") or [] if x.get("tipo") == "Inventory.Weapon"], foto.get("armas") or {})
        n = _melhor_para(c, armas, tag, dist)
        if n and (melhor is None or n[0] < melhor[0][0]):
            melhor = (n, i, s.get("nome"))
    if not melhor or (agora and melhor[0][0] >= agora[0]):
        return None
    (_, arma, nivel), i, nome = melhor
    return {"idx": i, "nome": nome, "arma": arma, "nivel": nivel, "agora": agora[2] if agora else None,
            "arma_agora": agora[1] if agora else None, "dist": dist}


def licenca_ficha(c, tag):
    """86: licenças que restam da espécie (None = espécie sem licença no jogo)."""
    try:
        lic_mod, todas = c.licencas()
        info = extras.licenca_da_especie(tag, lic_mod, todas)
    except Exception:
        return None
    if not info:
        return None
    return {"restam": info.get("restam"), "max": info.get("max"), "ilimitada": info.get("ilimitada"), "tem": info.get("tem"),
            "preco": info.get("preco"), "comprar_aqui": info.get("comprar_aqui"), "tag": tag}


def comparar_armas(c):
    """66: todas as armas do jogo com as munições, energia na boca e a 100/200/300 m, e as suas."""
    dados = _dados_jogo(c)
    itens = dados.get("itens") or []
    tem = extras.Posse(c.equipamento(), itens).tem
    out = []
    for it in itens:
        if not str(it.get("tipo") or "").startswith("Inventory.Weapon") or it.get("desativado"):
            continue
        cals = [t for t in it.get("compat") or [] if t.startswith("Inventory.Ammo")]
        muns = []
        for cal in cals:
            inf = balistica.info(cal)
            if inf:
                muns.append({"calibre": cal, "nome": inf["nome"], "tipo": inf["tipo"], "curva": balistica.curva(cal)})
        if not muns:
            continue
        tipo = extras._nome_tipo_arma(it.get("tipo"))
        out.append({"id": it["id"], "nome": it.get("nome"), "tipo": tipo, "preco": it.get("preco"), "tem": bool(tem(it)),
                    "icone": it.get("icone"), "municoes": muns, "max_j": max(m["curva"][0][1] for m in muns)})
    out.sort(key=lambda a: (not a["tem"], -a["max_j"]))
    return {"armas": out, "limites": balistica.LIMITES,
            "nota": "Energia de referência das cargas de fábrica de cada calibre; o jogo não mostra estes números."}


# ------------------------------------------------------------------ 72: coleção de espécies
def colecao(c):
    dados = _dados_jogo(c)
    ab = _abates(c)
    vistas = set(c.dados.get("especies_vistas") or {})
    med_nome = {1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}
    lista = []
    por_tag = {}
    for an in dados.get("animais") or []:      # a mesma espécie aparece uma vez por reserva no Diário: junta
        tag = an.get("tag") or ""
        if not tag or tag.endswith(".Hub"):
            continue
        r = sorted({extras.nome_mapa(m) for m in an.get("mapas") or []} - {"Rancho", ""})
        if not r:
            continue
        if tag in por_tag:
            por_tag[tag][1].update(r)
        else:
            por_tag[tag] = (an, set(r))
    for tag, (an, rs) in por_tag.items():
        reservas = sorted(rs)
        meus = [a for a in ab if _mesma(a.get("especie"), tag)]
        pts = [a["pontos_trofeu"] for a in meus if isinstance(a.get("pontos_trofeu"), (int, float))]
        meds = sorted({a.get("medalha_nivel") for a in meus if a.get("medalha_nivel")})
        visto = any(_mesma(v, tag) for v in vistas)
        lista.append({"tag": tag, "nome": nome_especie(tag) or an.get("titulo"), "imagem": an.get("imagem"), "reservas": reservas,
                      "estado": "abatida" if meus else "vista" if visto else "falta",
                      "abates": len(meus), "melhor_pts": round(max(pts), 1) if pts else None,
                      "medalhas": [med_nome[m] for m in meds if m in med_nome],
                      "machos": sum(1 for a in meus if a.get("sexo") == 0), "femeas": sum(1 for a in meus if a.get("sexo") == 1),
                      "primeiro": min((a.get("ts") or 0 for a in meus), default=None)})
    lista.sort(key=lambda e: ({"abatida": 0, "vista": 1, "falta": 2}[e["estado"]], e["nome"] or ""))
    return {"especies": lista, "abatidas": sum(1 for e in lista if e["estado"] == "abatida"),
            "vistas": sum(1 for e in lista if e["estado"] != "falta"), "total": len(lista),
            "medalhas": sum(len(e["medalhas"]) for e in lista)}


# ------------------------------------------------------------------ 73: lucro por espécie
def lucro(c):
    ab = _abates(c)
    lic_mod, todas = c.licencas()
    por = {}

    def linha(tag):
        k = tag or "?"
        if k not in por:
            info = extras.licenca_da_especie(tag, lic_mod, todas) if tag else None
            por[k] = {"tag": tag, "nome": nome_especie(tag) or "?", "abates": 0, "jogo": 0, "contratos": 0, "multas": 0,
                      "licencas": 0, "preco_licenca": (info or {}).get("preco_base") or (info or {}).get("preco"),
                      "ilimitada": (info or {}).get("ilimitada")}
        return por[k]
    for a in ab:
        l = linha(a.get("especie"))
        l["abates"] += 1
        l["jogo"] += a.get("creditos_jogo") or 0
        l["multas"] += (a.get("multa_fiscal") or {}).get("valor") or 0
    for l in por.values():
        if l["preco_licenca"] and not l["ilimitada"]:
            l["licencas"] = l["abates"] * l["preco_licenca"]      # cada abate gasta uma vaga da licença
    for m in c.dados.get("missoes") or []:
        if m.get("status") != "paga":
            continue
        tag = (m.get("cond") or {}).get("especie") or m.get("especie")
        if not tag and m.get("grupo"):
            cand = [k for k in por if k != "?" and grupo_de(k)[0] == m["grupo"]]
            tag = max(cand, key=lambda k: por[k]["abates"]) if cand else None
        if tag:
            linha(tag)["contratos"] += m.get("creditos_pagos") or m.get("creditos") or 0
    out = []
    por.pop("?", None)          # abates antigos sem a espécie gravada
    for l in por.values():
        l["receita"] = l["jogo"] + l["contratos"]
        l["custo"] = l["licencas"] + l["multas"]
        l["lucro"] = l["receita"] - l["custo"]
        l["por_abate"] = round(l["lucro"] / l["abates"]) if l["abates"] else None
        out.append(l)
    out.sort(key=lambda l: -l["lucro"])
    return {"especies": out, "total": sum(l["lucro"] for l in out),
            "nota": "Receita: o que o jogo pagou no abate + contratos pagos. Custo: uma vaga de licença por abate (preço da loja) e multas do fiscal."}


# ------------------------------------------------------------------ 62: gráfico da população
def pop_grafico(c, nivel=None):
    import censo
    nv = nivel or c.nivel()
    reg = (c.dados.get("censo") or {}).get(nv) or {}
    fotos = reg.get("fotos") or []
    series = {}
    for f in fotos:
        for t, v in (f.get("especies") or {}).items():
            series.setdefault(t, []).append({"dia": f.get("dia"), "ts": f.get("ts"), "total": v[0], "machos": v[1], "femeas": v[2],
                                             "pot": v[3] if len(v) > 3 else None})
    try:
        al = censo.alertas(reg, nome_especie, lambda t: grupo_de(t)[0], set())
    except Exception:
        al = []
    defesos = (c.dados.get("defeso") or {}).get(nv) or {}
    dia = c.dados.get("dia_jogo", 0)
    out = []
    for t, s in series.items():
        if max(p["total"] for p in s) < 2:
            continue
        a = [x["texto"] for x in al if x.get("especie") == t]
        if len(s) >= 2:
            fim = s[-1]["total"]
            if fim and s[-1]["machos"] / max(1, fim) >= 0.5 and fim >= 8:
                a.append("Machos demais: metade ou mais da população")
            if s[-1]["femeas"] <= 2 and fim >= 5:
                a.append("Poucas fêmeas: a espécie pode não repor")
        d = defesos.get(t)
        if d and d.get("ate", -1) >= dia:
            a.append(f"Em defeso até o dia {dia_reserva.dia(d['ate'])}")
        out.append({"especie": t, "nome": nome_especie(t) or t, "pontos": s, "alertas": a})
    out.sort(key=lambda e: (not e["alertas"], e["nome"]))
    return {"reserva": nv, "especies": out, "fotos": len(fotos)}


# ------------------------------------------------------------------ 99 e 57: preço do Earl pelo censo e temporada
def fatores_earl(c):
    """{grupo: (fator, motivo)}: espécie sobrando paga mais (o Earl quer tirar), espécie em queda paga menos."""
    out = {}
    for t, f in (getattr(c, "fatores_censo", {}) or {}).items():
        lic = f.get("licenca") or 1.0
        fe = max(0.7, min(1.3, round(1 / lic, 2)))
        if abs(fe - 1) < 0.05:
            continue
        g = grupo_de(t)[0]
        if g not in out or abs(fe - 1) > abs(out[g][0] - 1):
            out[g] = (fe, f.get("motivo"))
    return out


DIAS_TEMPORADA = 4      # só sem o ano do save (censo ainda não lido): o contador do app, como antes de 18/12
BONUS_TEMPORADA = 0.30


def temporada(c, grupos=None):
    """57: a espécie da temporada do Earl na reserva atual. Prefere a que o censo diz que está sobrando.
    18/12 (usuário: "achar a conta correta do jogo"): a temporada dura o ano dos bichos DESTA reserva (3 dias do
    calendário dela, ano_jogo) e troca na virada. Antes trocava a cada 4 dias do contador do app, que é um só para
    as duas reservas e não acompanha o jogo. Sem o ano do save, cai na regra antiga."""
    nv = c.nivel()
    if not nv or not c.em_reserva():
        return None
    try:
        a = c.ano_reserva(nv)
    except Exception:
        a = None
    regs = c.dados.setdefault("temporada", {})
    t = regs.get(nv)
    if a:
        chave = f"ano{a['ano']}"
        import ano_jogo
        extra = {"ano": a["ano"], "falta_h": a["falta_h"], "falta_min_reais": a["falta_min_reais"],
                 "dias_restantes": max(1, math.ceil(a["falta_h"] / 24)), "dia_reserva": a["dia"]}
        ini_d, fim_d = ano_jogo.numero_dia(a["inicio"]), ano_jogo.numero_dia(a["fim"] - 1)
    else:
        dia = c.dados.get("dia_jogo", 0)
        ini = dia - (dia - 1) % DIAS_TEMPORADA
        chave = ini
        extra = {"dias_restantes": ini + DIAS_TEMPORADA - dia}
        ini_d, fim_d = ini, ini + DIAS_TEMPORADA - 1
    if t and t.get("inicio") == chave:
        return dict(t, **extra)
    if grupos is None:
        try:
            grupos = list(c.info_gerador()[0])
        except Exception:
            grupos = []
    if not grupos:
        return None
    fe = fatores_earl(c)
    sobrando = [g for g in grupos if fe.get(g, (1, None))[0] > 1]
    anterior = (t or {}).get("grupo")
    candidatos = [g for g in (sobrando or grupos) if g != anterior] or grupos
    g = random.Random(f"{nv}-{chave}").choice(sorted(candidatos))
    t = {"grupo": g, "nome": nome_grupo(g) if nome_grupo else g, "inicio": chave, "dia_ini": ini_d, "fim": fim_d,
         "bonus": BONUS_TEMPORADA, "motivo": (fe.get(g) or (None, None))[1]}
    regs[nv] = t
    c.salvar_pendente = True
    return dict(t, **extra)


def quantos_temporada(na_mesa, novas, mesa_max=4):
    """07/12 21h50: quantas das ofertas novas são da espécie da temporada. Meta: metade da mesa do Earl (2 de 4),
    contando as que já estão lá (ofertas e em andamento); no mínimo 1 nova se ainda não tem nenhuma."""
    alvo = max(1, math.ceil(mesa_max / 2))
    return max(0, min(novas, alvo - na_mesa))


def vaga_fora_da_temporada(ofertas, novas, grupo_temp):
    """02/01/2027 15h05 (usuário: "Pode ser"): com 2 missões aceitas, as 2 vagas livres eram sempre da espécie da temporada, e predador nunca
    aparecia. Com 2 ou mais vagas livres, uma é de outra espécie. True = ainda falta essa oferta na mesa. Com 1 vaga só, vale a temporada."""
    return len(ofertas) + novas >= 2 and not any(m.get("grupo") != grupo_temp for m in ofertas)


def escolher_temporada(cands, agentes_na_mesa, quero, agente_de):
    """Escolhe `quero` contratos da temporada variando o agente: primeiro os agentes que ainda não têm contrato
    dessa espécie na mesa, cada agente uma vez; depois completa com o que sobrar."""
    saida, vistos = [], set(agentes_na_mesa or ())
    for m in cands:
        if len(saida) >= quero:
            break
        a = agente_de(m)
        if a not in vistos:
            vistos.add(a)
            saida.append(m)
    for m in cands:
        if len(saida) >= quero:
            break
        if m not in saida:
            saida.append(m)
    return saida


def ajustar_oferta(c, m, temp, fe):
    """Aplica a temporada (+30%, selo) e o fator do censo (99) num contrato novo do Earl."""
    g = m.get("grupo") or (grupo_de((m.get("cond") or {}).get("especie"))[0] if (m.get("cond") or {}).get("especie") else None)
    if not g or not m.get("creditos"):
        return m
    f = 1.0
    if g in fe and fe[g][0] > 1 and not m.get("vendedor"):
        m["sobrando"] = True        # 07/12: espécie sobrando é controle de população: Guarda-florestal (missoes.agente_de)
    if temp and g == temp.get("grupo"):
        m["temporada"] = True
        m["temporada_bonus"] = temp["bonus"]
        f *= 1 + temp["bonus"]
    if g in fe and m.get("vendedor") != "NPC.Vendor.Butcher":     # o Açougueiro já usa o preço da carne
        f *= fe[g][0]
        m["fator_censo"] = {"fator": fe[g][0], "motivo": fe[g][1]}
    if abs(f - 1) >= 0.05:
        m["creditos"] = int(round(m["creditos"] * f / 10) * 10)
    return m


# ------------------------------------------------------------------ 92: zonas de cada animal
def zonas_do_animal(c, pos, especie):
    """As zonas do bando do animal: a zona da espécie mais perto dele dá o bando (grupo do jogo) e daí todas as dele."""
    if not isinstance(pos, dict) or not especie:
        return []
    zs = [z for z in c.zonas() if _mesma(z.get("especie"), especie)]
    if not zs:
        return []
    perto = min(zs, key=lambda z: (z["x"] - pos["x"]) ** 2 + (z["y"] - pos["y"]) ** 2)
    if math.hypot(perto["x"] - pos["x"], perto["y"] - pos["y"]) / 100 > 900:
        return []
    chave = perto.get("bando_jogo")
    mesmas = [z for z in zs if z.get("especie") == perto.get("especie") and z.get("bando_jogo") == chave] if chave is not None else [perto]
    out = []
    for z in mesmas or [perto]:
        out.append({"x": z["x"], "y": z["y"], "tipo": z.get("tipo"), "tipo_nome": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                    "descoberta": bool(z.get("descoberta")), "horas": horario_zona(c, z),
                    "dist": round(math.hypot(z["x"] - pos["x"], z["y"] - pos["y"]) / 100)})
    return sorted(out, key=lambda z: z["dist"])


HORARIO_PADRAO = {"Eating": [5, 6, 7, 8, 17, 18, 19], "Drinking": [9, 10, 15, 16], "Sleeping": [11, 12, 13, 14, 22, 23, 0, 1, 2, 3],
                  "Roaming": [4, 20, 21]}


def horario_zona(c, z):
    """Horas em que o bando costuma estar na zona: as aprendidas/vistas pelo app, senão o padrão do tipo de zona."""
    return c.faixas_horas(horas_da_zona(z))


# ------------------------------------------------------------------ 02/12: o app aprende as zonas olhando o jogo
def chave_zona(z):
    return f"{round(z['x'])},{round(z['y'])}"


def observar_zonas(c):
    """A cada ~60 s reais: para cada zona a até 600 m de você (o jogo mostra os animais ali), anota se tinha
    animal da espécie dentro dela (até 80 m) naquela hora do jogo. Com o tempo vira o horário real da zona."""
    agora = time.time()
    if agora - getattr(c, "_obs_zonas", 0) < 60:
        return
    c._obs_zonas = agora
    pos, h = (c.estado or {}).get("pos"), (c.estado or {}).get("hora")
    nv = c.nivel()
    if not isinstance(pos, dict) or not isinstance(h, (int, float)) or not nv or "Hub" in nv:
        return
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        return
    if (c.cache.json(c.caminho("animais.json"), None) or {}).get("ts", agora) < agora - 30:
        return                                        # leitura velha: não vale como "zona vazia"
    obs = c.dados.setdefault("zona_presenca", {}).setdefault(nv, {})
    dia, hr = c.dados.get("dia_jogo", 0), int(h) % 24
    guiadas = getattr(c, "_guia_especies", None) or ()          # 30/12: bicho levado pelo app não ensina o horário da zona
    por_esp = {}
    for a in vivos:
        if isinstance(a.get("x"), (int, float)):
            por_esp.setdefault(a.get("especie"), []).append(a)
    for z in c.zonas():
        if _dist(pos, z) > 600 or not z.get("especie") or re.search(r"Bird|Rabbit|Hare", z.get("especie") or "") or z["especie"] in guiadas:
            continue
        tem = any(_dist(a, z) < 80 for a in por_esp.get(z["especie"], []))
        r = obs.setdefault(chave_zona(z), {"sim": [0] * 24, "nao": [0] * 24, "dias": []})
        r["sim" if tem else "nao"][hr] += 1
        if dia not in r["dias"]:
            r["dias"] = (r["dias"] + [dia])[-30:]
    c.salvar_depois = True          # 22/12: sem pressa (ver Companion.GRAVAR_DEPOIS_S)


def horas_aprendidas(r):
    """(horas com bando, horas vazias) a partir das observações de uma zona. Precisa de 2 dias do jogo.
    Hora com bando: viu animal em ≥40% das olhadas (mín. 2 olhadas). Vazia: ≥5 olhadas e nunca viu."""
    if not r or len(r.get("dias") or []) < 2:
        return None, None
    sim, nao = r["sim"], r["nao"]
    com = [h for h in range(24) if sim[h] + nao[h] >= 2 and sim[h] / (sim[h] + nao[h]) >= 0.4]
    vazias = [h for h in range(24) if nao[h] >= 5 and sim[h] == 0]
    return (com or None), (vazias or None)


def registrar_tocaia(c, e, veio, motivo=""):
    """Resultado de uma tocaia (veio ou não o bando), uma vez por plano: aparece na janela da tocaia."""
    if not e or e.get("registrada"):
        return
    e["registrada"] = True
    hist = c.dados.setdefault("tocaias_hist", [])
    hist.append({"ts": time.time(), "dia": c.dados.get("dia_jogo", 0), "nivel": c.nivel(), "especie": e.get("especie"),
                 "zona": chave_zona(e["zona"]), "veio": bool(veio), "motivo": motivo,
                 "espera_min": round((time.time() - e["no_ponto_desde"]) / 60) if e.get("no_ponto_desde") else None})
    del hist[:-300]
    c.salvar_pendente = True


def anotar_resultado_tocaia(c):
    """03/12: sem aviso nenhum (o app não ajuda mais na caçada), só ANOTA o resultado da tocaia para aprender a zona
    (janela da tocaia e horas da zona): bicho da espécie chegou à zona (< 60 m) → veio; você no ponto há 10 min
    reais, depois da hora prevista, e nenhum a menos de 250 m da zona → não veio. Uma vez por plano."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or e.get("registrada") or e.get("guiada") or not isinstance(e.get("zona"), dict) or not isinstance(pos, dict):
        return                              # guiada (30/12): o app trouxe ou segurou o bando; não ensina nada sobre a zona
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        vivos = []
    esp = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), e.get("especie"))]
    alvo = None
    if e.get("missao"):
        m = next((m for m in (c.dados or {}).get("missoes") or [] if m.get("id") == e["missao"]), None)
        alvo = str(((m or {}).get("cond") or {}).get("alvo_id") or "") or None
    if any(_dist(a, e["zona"]) < 60 and (alvo is None or str(a.get("id")) == alvo) for a in esp):
        registrar_tocaia(c, e, True, "o alvo chegou" if alvo else "o bando chegou")
        return
    if _dist(pos, e["espera"]) > 25:
        e.pop("no_ponto_desde", None)
        return
    agora = time.time()
    m_ = re.match(r"^(\d+)h(\d+)$", str(e.get("chegada") or ""))
    h = (c.estado or {}).get("hora")
    if m_ and isinstance(h, (int, float)) and 0.05 < ((int(m_.group(1)) + int(m_.group(2)) / 60 - h) % 24) < 12:
        e.pop("no_ponto_desde", None)
        return
    e.setdefault("no_ponto_desde", agora)
    if agora - e["no_ponto_desde"] >= 600 and not any(_dist(a, e["zona"]) < 250 for a in esp):
        registrar_tocaia(c, e, False, "10 min sem o bando")

def historico_zona(c, z):
    hs = [t for t in c.dados.get("tocaias_hist") or [] if t.get("zona") == chave_zona(z) and t.get("nivel") == c.nivel()]
    if not hs:
        return None
    return {"total": len(hs), "veio": sum(1 for t in hs if t["veio"])}


# ---------------------------------------------------------------- 06/12: relatório de cada tocaia (sugestão 3)
FIM_TOCAIA = {"abate": "Espreita encerrada no abate.", "abandonada": "Você abandonou a missão.", "parada": "Você parou a espreita.",
              "expirou": "A espreita passou de 3 horas reais e acabou sozinha.", "prazo": "O prazo da missão acabou.",
              "trocada": "Você começou outra espreita."}
NO_HORARIO_MIN = 30          # chegou até 30 min de jogo antes ou depois da hora prevista = no horário


def _hora_jogo(c):
    h = (c.estado or {}).get("hora")
    return float(h) % 24 if isinstance(h, (int, float)) else None


def _bichos_da_tocaia(c, e):
    """(id do alvo da missão ou None, bichos vivos que contam: o alvo ou, sem missão, os da espécie)."""
    alvo = None
    if e.get("missao"):
        m = next((x for x in c.dados.get("missoes") or [] if x.get("id") == e["missao"]), None)
        alvo = str(((m or {}).get("cond") or {}).get("alvo_id") or "") or None
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        vivos = []
    esp = e.get("especie") or ""
    return alvo, [a for a in vivos if isinstance(a.get("x"), (int, float))
                  and (str(a.get("id")) == alvo if alvo else (a.get("especie") == esp or _mesma(a.get("especie"), esp)))]


def acompanhar_tocaia(c):
    """06/12 (usuário: "no final, um resumo: quanto tempo esperou, se o alvo chegou no horário previsto, por qual lado
    veio, se abateu"): anota no plano em uso, sem aviso nenhum, os momentos do relatório: a previsão no começo (hora e
    lado), quando você chegou ao ponto de espera, o lado por onde o bicho entrou nos ~110 m da zona e a hora em que
    chegou nela (< 60 m). Bicho que já estava na zona quando a tocaia começou não conta como chegada."""
    e = getattr(c, "emboscada_ativa", None)
    if not e or not isinstance(e.get("zona"), dict) or e.get("relatado"):
        return
    h, agora, z = _hora_jogo(c), time.time(), e["zona"]
    mudou = False
    if "previsto" not in e:
        e["previsto"] = e.get("chegada")
        e["lado_previsto"] = (e.get("vem_de") or {}).get("rumo") if isinstance(e.get("vem_de"), dict) else None
        e["hora_ini"] = h
        mudou = True
    pos = (c.estado or {}).get("pos")
    if (not e.get("no_ponto_em") and isinstance(pos, dict) and isinstance(e.get("espera"), dict)
            and _dist(pos, e["espera"]) <= 25):
        e["no_ponto_em"], e["no_ponto_hora"] = agora, h
        mudou = True
    if not e.get("chegou_em"):
        alvo, bichos = _bichos_da_tocaia(c, e)
        if "dentro_ini" not in e:
            if bichos or alvo is None:
                e["dentro_ini"] = [str(a.get("id")) for a in bichos if _dist(a, z) <= 110]
                e["ja_estava"] = bool(e["dentro_ini"])
                mudou = True
        else:
            for a in bichos:
                if str(a.get("id")) in e["dentro_ini"]:
                    continue
                d = _dist(a, z)
                if d <= 110 and not e.get("lado"):
                    e["lado"] = _rumo_nome(_rumo_bussola(z, a))
                    mudou = True
                if d < 60:
                    e["chegou_em"], e["chegou_hora"] = agora, h
                    e.setdefault("lado", _rumo_nome(_rumo_bussola(z, a)))
                    mudou = True
                    break
    if mudou:
        c.salvar_pendente = True


def texto_relatorio(r):
    if r.get("espreita"):
        partes = [f"Espreita de {r.get('especie_nome') or 'animal'}: {'abatido' if r.get('abatido') else 'sem abate'}."]
        if r.get("conferiu"):
            partes.append("O bando ainda estava na zona quando você chegou ao ponto." if r.get("chegou")
                          else "O bando já tinha saído da zona quando você chegou ao ponto.")
        elif not r.get("no_ponto"):
            partes.append("Você não chegou ao ponto da espreita.")
        if r.get("saiu_hora"):
            partes.append(f"O bando saiu da zona às {r['saiu_hora']}.")
        if r.get("fim") != "abate" and FIM_TOCAIA.get(r.get("fim")):
            partes.append(FIM_TOCAIA[r["fim"]].replace("tocaia", "espreita"))
        return " ".join(partes)
    quem = "o alvo" if r.get("alvo") else "o bando"
    partes = [f"Espreita de {r.get('especie_nome') or 'animal'}: {'abatido' if r.get('abatido') else 'sem abate'}."]
    if r.get("ja_estava") and not r.get("chegou"):
        partes.append(f"{quem.capitalize()} já estava na zona quando a espreita começou.")
    elif r.get("chegou"):
        t = f"{quem.capitalize()} chegou à zona às {r['chegou_hora']}" if r.get("chegou_hora") else f"{quem.capitalize()} chegou à zona"
        if r.get("lado"):
            t += f", vindo pelo {r['lado']}"
            if r.get("lado_previsto") and r["lado_previsto"] != r["lado"]:
                t += f" (o previsto era pelo {r['lado_previsto']})"
        dif = r.get("dif_min")
        if dif is not None:
            t += (f". Previsão {r['previsto']}: no horário" if abs(dif) <= NO_HORARIO_MIN else
                  f". Previsão {r['previsto']}: {abs(dif)} min de jogo {'antes' if dif < 0 else 'depois'}")
        partes.append(t + ".")
    else:
        partes.append(f"{quem.capitalize()} não chegou à zona" + (f" (previsão era {r['previsto']})." if r.get("previsto") else "."))
    if r.get("no_ponto"):
        partes.append(f"Você esperou {r['espera_min']} min no ponto." if r.get("espera_min") else "Você chegou ao ponto na hora certa.")
    else:
        partes.append("Você não chegou ao ponto de espera.")
    if r.get("fim") != "abate" and FIM_TOCAIA.get(r.get("fim")):
        partes.append(FIM_TOCAIA[r["fim"]])
    return " ".join(partes)


def relatorio_tocaia(c, e, fim, abatido=False):
    """06/12: no fim da tocaia (abate, abandono, parada, 3 h, prazo da missão, outra tocaia), monta o relatório com o
    que acompanhar_tocaia anotou e guarda em dados["tocaias_relatorios"] (Diário › Tocaias, com o acerto por espécie).
    Uma vez por plano. O aviso é SÓ TEXTO e sai uns segundos depois (para não cobrir a voz do abate)."""
    if not e or not isinstance(e.get("zona"), dict) or e.get("relatado"):
        return None
    try:
        acompanhar_tocaia(c)
    except Exception as x:
        print("acompanhar espreita:", x)
    e["relatado"] = True
    try:                                  # 06/12 22h43: a espreita aprende com o que aconteceu
        import espreita
        espreita.registrar_fim(c, e, fim)
    except Exception as x:
        print("espreita (registro):", x)
    agora = time.time()
    m_ = re.match(r"^(\d+)h(\d+)$", str(e.get("previsto") or e.get("chegada") or ""))
    prev_h = int(m_.group(1)) + int(m_.group(2)) / 60 if m_ else None
    dif = None
    if prev_h is not None and isinstance(e.get("chegou_hora"), (int, float)):
        dif = round(((e["chegou_hora"] - prev_h + 12) % 24 - 12) * 60)
    espera = None
    if e.get("no_ponto_em"):
        espera = max(0, round(((e.get("chegou_em") or agora) - e["no_ponto_em"]) / 60))
    r = {"ts": agora, "dia": c.dados.get("dia_jogo", 0), "nivel": e.get("nivel") or c.nivel(), "especie": e.get("especie"),
         "especie_nome": e.get("especie_nome") or nome_especie(e.get("especie") or ""), "alvo": bool(e.get("missao")),
         "fim": fim, "abatido": bool(abatido), "chegou": bool(e.get("chegou_em")), "ja_estava": bool(e.get("ja_estava")),
         "lado": e.get("lado"), "lado_previsto": e.get("lado_previsto"), "previsto": e.get("previsto") or e.get("chegada"),
         "chegou_hora": _hora_txt(e["chegou_hora"]) if isinstance(e.get("chegou_hora"), (int, float)) else None,
         "dif_min": dif, "no_ponto": bool(e.get("no_ponto_em")), "espera_min": espera,
         "duracao_min": round((agora - (e.get("criada") or agora)) / 60),
         "inicio": _hora_txt(e["hora_ini"]) if isinstance(e.get("hora_ini"), (int, float)) else None}
    if e.get("espreita"):
        # 06/12 23h32: na espreita o bicho já estava na zona; vale se ele ainda estava lá quando você chegou ao ponto
        reg = e.get("esp_reg") or {}
        r.update(espreita=True, ja_estava=True, chegou=bool(reg.get("chegou")), conferiu=isinstance(reg.get("chegou"), bool),
                 saiu_hora=_hora_txt(reg["saiu_h"]) if isinstance(reg.get("saiu_h"), (int, float)) else None,
                 local="estrutura" if e.get("estrutura") else "chao")
    r["texto"] = texto_relatorio(r)
    lst = c.dados.setdefault("tocaias_relatorios", [])
    lst.append(r)
    del lst[:-200]
    c.salvar_pendente = True
    c._relatorio_pendente = {"ts": agora, "texto": r["texto"], "especie_nome": r["especie_nome"]}
    return r


def encerrar_tocaia(c, fim, abatido=False):
    """06/12: fim da tocaia em uso, com relatório. Limpa o plano e o mapa do jogo como antes."""
    e = getattr(c, "emboscada_ativa", None)
    r = None
    try:
        r = relatorio_tocaia(c, e, fim, abatido)
    except Exception as x:
        print("relatório da espreita:", x)
    c.emboscada_ativa = None
    c.dados.pop("emboscada", None)
    c._emb_jogo_em = 0
    c.salvar_pendente = True
    return r


def mostrar_relatorio_pendente(c, espera_s=8):
    """O aviso do relatório (só texto) sai ≥ 8 s depois do fim e de qualquer outro aviso, para não cobrir a voz."""
    p = getattr(c, "_relatorio_pendente", None)
    if not p:
        return None
    ult = (getattr(c, "aviso_tecla", None) or {}).get("ts") or 0
    agora = time.time()
    if agora - p["ts"] < espera_s or agora - ult < espera_s:
        return None
    c._relatorio_pendente = None
    if hasattr(c, "avisar"):
        c.avisar(p["texto"], titulo="Relatório da espreita", sub=p.get("especie_nome"), icone="trilha", falar=False, card=False, tipo="tocaia")
    return p["texto"]


def resumo_relatorios(c, n=60):
    """Diário › Tocaias: os últimos relatórios e o acerto por espécie (abates / tocaias, chegou, no horário)."""
    lst = list(c.dados.get("tocaias_relatorios") or [])
    por = {}
    for r in lst:
        k = r.get("especie") or "?"
        s = por.setdefault(k, {"especie": k, "nome": r.get("especie_nome") or nome_especie(k) or k, "total": 0, "abatidos": 0,
                               "chegou": 0, "no_horario": 0, "com_previsao": 0, "esperas": []})
        s["total"] += 1
        s["abatidos"] += 1 if r.get("abatido") else 0
        s["chegou"] += 1 if r.get("chegou") else 0
        if r.get("dif_min") is not None:
            s["com_previsao"] += 1
            s["no_horario"] += 1 if abs(r["dif_min"]) <= NO_HORARIO_MIN else 0
        if r.get("espera_min") is not None:
            s["esperas"].append(r["espera_min"])
    especies = []
    for s in por.values():
        es = sorted(s.pop("esperas"))
        s["espera_media"] = round(sum(es) / len(es)) if es else None
        s["taxa"] = round(100 * s["abatidos"] / s["total"])
        especies.append(s)
    especies.sort(key=lambda s: (-s["total"], s["nome"]))
    tot = len(lst)
    return {"ok": True, "total": tot, "abatidos": sum(1 for r in lst if r.get("abatido")),
            "taxa": round(100 * sum(1 for r in lst if r.get("abatido")) / tot) if tot else None,
            "especies": especies, "lista": [dict(r, reserva=extras.nome_mapa(r.get("nivel") or "")) for r in reversed(lst[-n:])]}


# ---------------------------------------------------------------- 06/12: agenda dos bichos (sugestão 2)
PERIODO_PT = {"Diurnal": "diurnos", "Crepuscular": "crepusculares", "Nocturnal": "noturnos"}
ORDEM_PERIODO = {"Crepuscular": 0, "Diurnal": 1, "Nocturnal": 2}


def _em_intervalo(h, iv):
    a, b = iv
    return a <= h < b if a <= b else (h >= a or h < b)


def _rotina(v):
    """(comer, dormir) arredondados de um horário do jogo, ou None se vazio."""
    if not isinstance(v, dict):
        return None
    ok = lambda a, b: isinstance(a, (int, float)) and isinstance(b, (int, float))
    comer = [[round(a, 3), round(b, 3)] for a, b in v.get("comer") or [] if ok(a, b)]
    dormir = [[round(a, 3), round(b, 3)] for a, b in v.get("dormir") or [] if ok(a, b)]
    return (comer, dormir) if comer or dormir else None


def _agora_rotina(g, hora):
    """Põe em g (com comer/dormir) o que o bicho faz na hora do jogo: comendo até X, ou dormindo/andando e quando volta."""
    if not isinstance(hora, (int, float)):
        return g
    h = hora % 24
    comendo = next((iv for iv in g["comer"] if _em_intervalo(h, iv)), None)
    if comendo:
        g["agora"], g["agora_txt"] = "comendo", f"Comendo agora, até {_hora_txt(comendo[1])}"
        return g
    prox = min(g["comer"], key=lambda iv: (iv[0] - h) % 24, default=None)
    dorme = any(_em_intervalo(h, iv) for iv in g["dormir"])
    g["agora"] = "dormindo" if dorme else "ativo"
    if prox:
        falta = (prox[0] - h) % 24
        quando = f"{round(falta * 60)} min" if falta < 1 else f"{str(round(falta, 1)).replace('.', ',')} h"
        g["agora_txt"] = f"{'Dormindo' if dorme else 'Andando'}; volta a comer às {_hora_txt(prox[0])} (daqui a {quando} de jogo)"
    return g


def _bloco_rotina(comer, dormir, periodo):
    return {"periodo": periodo, "periodo_nome": PERIODO_PT.get(periodo, periodo or ""), "comer": comer, "dormir": dormir,
            "comer_txt": [f"{_hora_txt(a)}–{_hora_txt(b)}" for a, b in comer],
            "dormir_txt": [f"{_hora_txt(a)}–{_hora_txt(b)}" for a, b in dormir]}


def agenda_especie(horarios, especie, hora=None):
    """06/12 (usuário, sugestão 4): a agenda do dia de UMA espécie para a ficha do animal (app e jogo) e a página
    dela no Diário: quando come e dorme (horário do jogo) e o que faz agora. None sem o horário do jogo."""
    v = horario_especie(horarios, especie)
    r = _rotina(v)
    if not r:
        return None
    g = _bloco_rotina(r[0], r[1], v.get("periodo"))
    if isinstance(hora, (int, float)):
        g["hora"] = round(hora % 24, 3)
    return _agora_rotina(g, hora)


def montar_agenda(por_nivel, hora=None, nivel_atual=None):
    """06/12 (usuário, sugestão 2): agenda do dia de cada reserva com os horários que o mod lê do jogo (comer e
    dormir de cada espécie). Espécies com a mesma agenda ficam juntas. por_nivel = {nivel: {tag: {comer, dormir,
    periodo}}}. A reserva atual vem primeiro; com a hora do jogo, diz quem está comendo agora e quando volta."""
    reservas = []
    for nivel, esps in por_nivel.items():
        grupos = {}
        for tag, v in (esps or {}).items():
            r = _rotina(v)
            if not r:
                continue
            chave = (str(r[0]), str(r[1]), v.get("periodo"))
            g = grupos.setdefault(chave, dict(_bloco_rotina(r[0], r[1], v.get("periodo")), especies=[]))
            g["especies"].append({"tag": tag, "nome": nome_especie(tag) or tag.split(".")[-1]})
        lista = []
        for g in grupos.values():
            g["especies"].sort(key=lambda x: x["nome"])
            if nivel == nivel_atual:
                _agora_rotina(g, hora)
            lista.append(g)
        lista.sort(key=lambda g: (ORDEM_PERIODO.get(g["periodo"], 9), -len(g["especies"])))
        if lista:
            reservas.append({"nivel": nivel, "reserva": extras.nome_mapa(nivel), "atual": nivel == nivel_atual, "grupos": lista})
    reservas.sort(key=lambda r: (not r["atual"], r["reserva"]))
    return {"ok": True, "hora": round(hora % 24, 3) if isinstance(hora, (int, float)) else None,
            "hora_txt": _hora_txt(hora) if isinstance(hora, (int, float)) else None, "reservas": reservas}


def horas_de_intervalos(ivs):
    """05/12: intervalos do jogo [[início, fim], ...] em horas do dia (fim < início = passa da meia-noite) -> horas
    cheias em que o bicho está ali pelo menos meia hora."""
    horas = set()
    for iv in ivs or []:
        try:
            a, b = float(iv[0]) % 24, float(iv[1]) % 24
        except (TypeError, ValueError, IndexError):
            continue
        trechos = [(a, b)] if a <= b else [(a, 24.0), (0.0, b)]
        for h in range(24):
            dentro = sum(max(0.0, min(h + 1, y) - max(h, x)) for x, y in trechos)
            if dentro >= 0.5:
                horas.add(h)
    return sorted(horas)


def horario_especie(horarios, especie):
    """O horário do jogo da espécie (horarios_<mapa>.json do mod). Aceita etiqueta mais curta ou mais longa
    (Deer.WhiteTail x Deer.WhiteTail.Colorado)."""
    if not horarios or not especie:
        return None
    if especie in horarios:
        return horarios[especie]
    for tag, h in horarios.items():
        if tag.startswith(especie + ".") or especie.startswith(tag + "."):
            return h
    return None


def horas_jogo(horarios, especie, tipo):
    """05/12 (usuário: "fica mais real e menos artificial"): horas da zona pelo horário real da espécie no jogo.
    Comer = horário de comer; Dormir = horário de dormir; Beber/Andar = as horas da tabela padrão em que a espécie
    está acordada (noturno sem nenhuma: todas as horas acordadas). None se o jogo não deu horário dessa espécie (fica a tabela padrão)."""
    h = horario_especie(horarios, especie)
    if not isinstance(h, dict):
        return None
    comer, dormir = horas_de_intervalos(h.get("comer")), horas_de_intervalos(h.get("dormir"))
    if tipo == "Eating":
        return comer or None
    if tipo == "Sleeping":
        return dormir or None
    if tipo in ("Drinking", "Roaming") and dormir:
        no_padrao = [x for x in HORARIO_PADRAO.get(tipo, []) if x not in dormir]
        # bicho noturno (raposa): nenhuma hora da tabela padrão está acordada -> todas as horas acordadas
        return no_padrao or [x for x in range(24) if x not in dormir] or None
    return None


def horas_da_zona(z):
    """Horas em que o bando costuma estar na zona. 02/12: o que o app aprendeu olhando a zona no jogo vem
    primeiro; depois as marcações no binóculo; senão o horário da espécie no jogo (05/12) ou o padrão do tipo de
    zona, sem as horas em que o app já viu a zona vazia várias vezes."""
    hs = z.get("horas_brutas") or z.get("horas")
    if hs:
        return hs
    padrao = z.get("horas_jogo") or HORARIO_PADRAO.get(z.get("tipo"), [])
    vazias = set(z.get("horas_vazias") or [])
    sobra = [x for x in padrao if x not in vazias]
    return sobra or padrao


def _falta(z, h):
    hs = horas_da_zona(z)
    if any(int(h) % 24 == int(x) % 24 for x in hs if isinstance(x, (int, float))):
        return 0.0                          # a hora cheia de agora está na lista: o bando já está no horário dele
    return min((((x - h) % 24) for x in hs), default=None)


# ------------------------------------------------------------------ 93, 95: tocaia
ALCANCE_ARMA = {"Rifle": 120, "Arma curta": 50, "Espingarda": 30, "Arco": 30, "Besta": 35, "Arma": 100}
VEL_ANDAR = 1.2           # m/s agachado e com cuidado
# 02/12 (usuário): "vou sempre CORRENDO até perto da zona; só agacho a uns 200 m". Tempo a pé = correndo até 200 m
# do ponto + agachado nos últimos 200 m. A velocidade de corrida é medida nos seus próprios passos no jogo.
VEL_CORRER_PADRAO = 4.5   # m/s (até o app medir a sua)
AGACHADO_M = 200


def vel_correr(c):
    v = ((getattr(c, "dados", None) or {}).get("vel_correr") or {}).get("v")
    return v if isinstance(v, (int, float)) and 2.5 <= v <= 9 else VEL_CORRER_PADRAO


def segundos_a_pe(c, metros):
    """Segundos reais para andar `metros`: correndo até faltar 200 m, agachado no fim."""
    m = max(0.0, metros)
    return max(0.0, m - AGACHADO_M) / vel_correr(c) + min(m, AGACHADO_M) / VEL_ANDAR


def horas_a_pe(c, metros):
    return segundos_a_pe(c, metros) / HORA_JOGO_S


def medir_meu_passo(c):
    """Mede a sua velocidade de corrida pelas posições do jogo (a pé, no chão, entre 2,5 e 9 m/s; carro passa disso)."""
    st = c.estado or {}
    p, ts = st.get("pos"), st.get("ts")
    if not isinstance(p, dict) or not isinstance(ts, (int, float)) or not st.get("chao"):
        c.__dict__.pop("_passo_ant", None)
        return
    ant = getattr(c, "_passo_ant", None)
    c._passo_ant = (ts, p["x"], p["y"])
    if not ant or ts - ant[0] < 2 or ts - ant[0] > 6:
        return
    v = math.hypot(p["x"] - ant[1], p["y"] - ant[2]) / 100 / (ts - ant[0])
    if 2.5 <= v <= 9:
        vc = c.dados.setdefault("vel_correr", {"v": VEL_CORRER_PADRAO, "n": 0})
        vc["n"] = vc.get("n", 0) + 1
        a = 0.2 if vc["n"] > 5 else 0.5
        vc["v"] = round(vc["v"] * (1 - a) + v * a, 2)
HORA_JOGO_S = 900         # 1 hora do jogo = 15 min reais
VEL_SIM_M_S = 1.1         # 06/12: bicho andando na simulação do jogo (medido em 221 bichos)


def _vento_para(c):
    ang = ((c.estado or {}).get("vento") or {}).get("angulo")
    if not isinstance(ang, (int, float)):
        return None
    return (ang if c.VENTO_SOPRA_PARA else ang + 180) % 360


def _na_agua(terr, p):
    """O ponto cai em água (lago, rio) pela máscara do terreno?"""
    try:
        return bool(terr) and terr.agua[terr.cel(p["x"], p["y"])] > 127
    except Exception:
        return False


def _seco_mais_perto(terr, p, evitar=None, raio_max=400):
    """06/12: o ponto seco mais perto de `p` (anéis de 10 em 10 m). evitar(q) -> True descarta (ex.: o cheiro chega
    à zona) enquanto houver outro seco. None se não achar."""
    if not _na_agua(terr, p):
        return p
    reserva = None
    for r in range(10, raio_max + 1, 10):
        for a in range(0, 360, 15):
            q = _ponto(p["x"], p["y"], a, r)
            if _na_agua(terr, q):
                continue
            if evitar is None or not evitar(q):
                return q
            reserva = reserva or q
    return reserva


def _ponto(x, y, ang, m):
    r = math.radians(ang)
    return {"x": x + math.cos(r) * m * 100, "y": y + math.sin(r) * m * 100}


def _dist(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100


def _segmentos_cruzam(a, b, c_, d):
    """Os segmentos a-b e c_-d se cruzam?"""
    def lado(p, q, r):
        return (q["x"] - p["x"]) * (r["y"] - p["y"]) - (q["y"] - p["y"]) * (r["x"] - p["x"])
    return lado(a, b, c_) * lado(a, b, d) < 0 and lado(c_, d, a) * lado(c_, d, b) < 0


def _dist_segmento(p, a, b):
    ax, ay, bx, by, px, py = a["x"], a["y"], b["x"], b["y"], p["x"], p["y"]
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx - px, ay + t * dy - py) / 100


def _cheiro_chega(ponto, alvo, vento_para, alcance=350):
    """O vento leva o cheiro de `ponto` até `alvo`?"""
    d = _dist(ponto, alvo)
    if d > alcance or d < 1:
        return False
    rumo = math.degrees(math.atan2(alvo["y"] - ponto["y"], alvo["x"] - ponto["x"]))
    return abs((vento_para - rumo + 540) % 360 - 180) <= 40


def _rumo_bussola(a, b):
    ang = math.degrees(math.atan2(b["y"] - a["y"], b["x"] - a["x"]))
    return (ang + 90) % 360


def _rumo_nome(graus):
    nomes = ["norte", "nordeste", "leste", "sudeste", "sul", "sudoeste", "oeste", "noroeste"]
    return nomes[int(((graus % 360) + 22.5) // 45) % 8]


def _hora_txt(h):
    h = h % 24
    return f"{int(h)}h{int(round((h % 1) * 60)):02d}".replace("h60", "h59")


def visao(terr, alturas, p, z, jogo=None, posturas=None):
    """Visão estimada do ponto até a zona (0 a 1): pouca mata no caminho do olhar, chão sem rocha no ponto e,
    quando o app já conhece a altura dos dois lugares (anotada por onde você e os animais passaram), ponto mais alto
    que a zona e nenhum morro conhecido no meio. Estimativa: o app não tem o relevo completo."""
    if not terr:
        return {"nota": 0.6, "texto": "sem dados do mapa"}
    mata = [terr.valor("mata", p["x"] + (z["x"] - p["x"]) * k / 12, p["y"] + (z["y"] - p["y"]) * k / 12) for k in range(1, 12)]
    linha = 1 - sum(mata) / len(mata)                      # olhar livre até a zona
    em_volta = abertura(terr, p, 40)                        # você não está dentro da mata
    rocha = terr.valor("relevo", p["x"], p["y"])
    nota = linha * 0.55 + em_volta * 0.25 + (1 - rocha) * 0.2
    altura_txt = None
    hp, hz = altura_em(alturas, p), altura_em(alturas, z)
    if hp is not None and hz is not None:
        dif = (hp - hz) / 100
        nota += max(-0.2, min(0.2, dif / 40))
        altura_txt = f"{abs(round(dif))} m {'acima' if dif >= 0 else 'abaixo'} da zona"
        for k in range(2, 11):          # morro conhecido no meio do olhar
            t = k / 12
            hm = altura_em(alturas, {"x": p["x"] + (z["x"] - p["x"]) * t, "y": p["y"] + (z["y"] - p["y"]) * t})
            if hm is not None and hm > hp + (hz - hp) * t + 300:
                nota -= 0.35
                altura_txt += ", com um morro no meio"
                break
    medida = False
    if jogo is not None:
        # 02/12 (foto do usuário: ponto "boa" no meio do pinheiral escuro, sem ver nada): linhas de visada traçadas
        # no próprio jogo, do olho até a zona. Árvore e morro tapam; vale mais que a estimativa pelo mapa.
        nota = jogo * 0.8 + linha * 0.1 + (1 - rocha) * 0.1
        medida = True
    nota = max(0.0, min(1.0, nota))
    texto = "boa" if nota >= 0.7 else "média" if nota >= 0.45 else "ruim"
    if medida:
        texto += " (medida no jogo)"
    if posturas and len(posturas) > 1:          # 02/12: de que jeito dá para ver a zona
        veem = [n for k, n in (("pe", "em pé"), ("agachado", "agachado"), ("deitado", "deitado")) if (posturas.get(k) or 0) >= 0.6]
        texto += f" · {', '.join(veem)}" if veem else " · só com sorte"
    return {"nota": round(nota, 2), "texto": texto, "altura": altura_txt, "medida": medida}


def abertura(terr, p, raio_m):
    """0 a 1: quanto de campo aberto há em volta do ponto (mapa: mata de encosta e capões fecham)."""
    if not terr:
        return 0.5
    pts = [(0, 0)] + [(math.cos(math.radians(a)) * raio_m * 100, math.sin(math.radians(a)) * raio_m * 100) for a in range(0, 360, 45)]
    return 1 - sum(terr.valor("mata", p["x"] + dx, p["y"] + dy) for dx, dy in pts) / len(pts)


CEL_ALTURA = 5000          # 50 m


def altura_em(alturas, p):
    if not alturas:
        return None
    v = alturas.get(f"{int(p['x'] // CEL_ALTURA)},{int(p['y'] // CEL_ALTURA)}")
    return v[0] / v[1] if v else None


def anotar_altura(alturas, x, y, z):
    k = f"{int(x // CEL_ALTURA)},{int(y // CEL_ALTURA)}"
    v = alturas.get(k)
    if v is None:
        alturas[k] = [z, 1]
        return True
    if v[1] < 20:
        v[0] += z
        v[1] += 1
        return True
    return False


def emboscada(c, tag, arma_tipo=None, fixo=None, zona_escolhida=None, origem=None):
    """93: onde esperar a espécie: a zona ativa (agora ou na próxima janela), um ponto a favor do vento a uma boa
    distância (perto de torre ou esconderijo, se houver), a rota que chega por trás do vento, longe da água e de
    outros bandos, e a hora de sair. 95: zona cansada (abates recentes) fica de fora.
    fixo = {"zona": {...}, "espera": {...}}: replaneja só a rota e a hora a partir de onde você está agora
    (o plano em uso acompanha você; a zona e o ponto de espera não mudam)."""
    st = c.estado or {}
    pos, h = st.get("pos"), st.get("hora")
    if not c.em_reserva() or not isinstance(pos, dict) or not isinstance(h, (int, float)):
        return {"ok": False, "erro": "Entre numa reserva para planejar a espreita."}
    if isinstance(origem, dict):
        # 06/12 23h33: espreita: o plano parte do ponto de chegada (você vai por teleporte ou viagem rápida). Partindo
        # de onde você está (km de distância), a rota pedia ao jogo o relevo de uma área enorme (9 mil pontos) e
        # deixava o mod lento (barraca 3D, bichos no mapa)
        pos = {"x": origem["x"], "y": origem["y"], "z": origem.get("z", pos.get("z"))}
    vp = _vento_para(c)
    if vp is None:
        return {"ok": False, "erro": "O jogo ainda não mandou o vento."}
    todas = c.zonas()
    alvo = [z for z in todas if _mesma(z.get("especie"), tag)]
    if not alvo:
        return {"ok": False, "erro": "O jogo não exportou zonas dessa espécie nesta reserva."}
    cansadas = c.zonas_cansadas()
    livres = [z for z in alvo if not any(math.hypot(z["x"] - k["x"], z["y"] - k["y"]) / 100 < 50 for k in cansadas)]
    tiradas = len(alvo) - len(livres)
    if not livres:
        return {"ok": False, "erro": "Todas as zonas conhecidas dessa espécie estão cansadas (abates recentes). Volte em 2 dias do jogo."}
    alcance = ALCANCE_ARMA.get(arma_tipo or "", None)
    if alcance is None:
        armas = armas_mochila(c)
        mao = arma_na_mao(c)              # 02/12: com a arma na mão conhecida, o alcance é o dela
        if mao:
            armas = [a for a in armas if str(a.get("item") or "").endswith(":" + mao)] or armas
        tipos = [extras._nome_tipo_arma(next((i.get("tipo") for i in _dados_jogo(c).get("itens") or [] if i.get("id") == a["id"]), "")) for a in armas]
        alcance = max((ALCANCE_ARMA.get(t, 100) for t in tipos), default=100)
    aguas = [z for z in todas if z.get("tipo") == "Drinking"]
    estruturas = [p for p in c.pois() if p.get("categoria") in ("torre", "estrutura")]
    for z in livres:
        z.setdefault("horas_brutas", z.get("horas") or None)
    melhor = None
    terr0 = rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    fz = (fixo or {}).get("zona") or zona_escolhida
    if fz and fz.get("vivo"):
        # 08/12 06h50 (usuário: "me mandou para a zona errada, o bando estava em outra; já monitoramos o bando em tempo
        # real"): missão com o animal certo: a espreita fica ONDE ELE ESTÁ agora (leitura da reserva), mesmo fora das zonas
        livres = [{"x": fz["x"], "y": fz["y"], "especie": tag, "tipo": "Bando", "descoberta": True, "vivo": True,
                   "horas": list(range(24))}]
    elif fz:
        livres = [min(alvo, key=lambda z: (z["x"] - fz["x"]) ** 2 + (z["y"] - fz["y"]) ** 2)]
    bandos = bandos_vistos(c, tag, alvo)
    vivos_esp = _vivos_da(c, tag)
    opcoes = []
    pv = pontos_viagem(c, todas)                                   # 02/12: viagem rápida conta no tempo até a zona
    for z in livres:
        viagem = horas_a_pe(c, _dist(pos, z) * 1.15)                 # horas do jogo correndo/agachado até lá
        vr_z = viagem_rapida_para(c, z, z, pos, vp, pv)
        if vr_z and vr_z["viagem_h"] < viagem:
            viagem = vr_z["viagem_h"]
        espera_h = _falta(z, (h + viagem + 0.25) % 24)                 # depois de chegar, quanto falta para o bando vir
        # 02/12: animal da espécie vindo para a zona agora (visto pelo jogo) vale mais que o horário
        vivo = previsao_viva(c, z, tag)
        atrasado = False
        # 02/12 (o urso/veado que "devia" vir e não veio): o bando visto agora pelo jogo manda mais que o horário
        ocupada = z.get("vivo") or next((g for g in bandos if _dist(g, z) < 120), None) or (na_zona(c, tag, z, vivos=vivos_esp) > 0)
        longe_parado = not ocupada and not vivo and any(_dist(g, z) < 900 and g["zona_perto"] is not z for g in bandos)
        no_alcance = _dist(pos, z) <= LEITURA_M          # o jogo mostra os animais dela: sabemos o que está acontecendo
        ac = a_caminho(c, z, tag)                       # 02/12: bando a 200 m+ vindo para a zona
        antes = bool(ac) and ac["eta_h"] >= viagem + 0.25  # você chega antes dele e monta a tocaia
        if antes:
            espera_h = max(0.0, ac["eta_h"] - viagem - 0.25)
        elif ocupada:
            espera_h = 0.0
        elif vivo:
            espera_h = max(0.0, vivo["eta_h"] - viagem - 0.25)
            atrasado = vivo["eta_h"] < viagem            # ele chega antes de você: risco de espantar na chegada
        if espera_h is None or viagem + espera_h > 8:
            continue
        aberta = abertura(terr0, z, 80)                    # zona em campo aberto: dá para ver o bando chegar
        nota = -espera_h * 2 - viagem * 3 + (2 if z.get("descoberta") else 0) + (z.get("vistos") or 0) * 0.5 + aberta * 4
        if no_alcance:
            nota += 6                                      # 02/12 (pedido do usuário): zonas dentro dos 750 m primeiro
        if antes:
            # 02/12 (regra do usuário): bando a caminho e você chega antes; quanto mais direto e perto ele vem, melhor
            nota += 18 - min(6.0, ac["eta_h"] * 6) + min(3.0, ac["vel"] * 2)
        elif ocupada:
            nota += 8                                      # o bando já está lá (dá, mas chega com ele na zona)
        elif vivo and not atrasado:
            nota += 10                                     # chegada vista agora: espera curta garantida
        elif atrasado:
            nota -= 3
        elif longe_parado:
            nota -= 6                                      # o bando está parado em outro lugar: o horário não vale agora
        elif not z.get("horas"):
            nota -= 1.5                                    # só o horário padrão do tipo de zona: menos certeza
        # zona no meio de outras (de outros bandos): o ponto de espera acaba em cima de alguma; prefere zonas mais isoladas
        nota -= 1.5 * sum(1 for o in todas if 5 < _dist(o, z) < alcance + 120)
        opcoes.append((nota, z, viagem + 0.25 + espera_h, aberta))
        if melhor is None or nota > melhor[0]:
            melhor = (nota, z, viagem + 0.25 + espera_h)
    if not melhor and fz:
        z = livres[0]
        vr_z = viagem_rapida_para(c, z, z, pos, vp, pv)
        vg = min(horas_a_pe(c, _dist(pos, z) * 1.15), vr_z["viagem_h"] if vr_z else 99)
        melhor = (0, z, vg + 0.25 + (_falta(z, (h + vg + 0.25) % 24) or 0))
    if not melhor:
        return {"ok": False, "erro": "Nenhuma zona dessa espécie fica ativa a tempo (nas próximas 8 horas do jogo)."}
    nivel, mundo = c.nivel(), c.mundo_cm()
    terr = rotas.terreno(nivel, mundo) if mundo else None
    alturas = c.alturas() if hasattr(c, "alturas") else {}

    rel = c.relevo_obj() if hasattr(c, "relevo_obj") else None
    pedir_vis = []
    trajetos = trajetos_bichos(c, pos)          # 02/12: caminhos dos bichos até as zonas (não cruzar)
    bandos_z = {}

    def bando_de(zz):
        k_ = (round(zz["x"]), round(zz["y"]))
        if k_ not in bandos_z:
            bandos_z[k_] = _bando_da_tocaia(c, zz, tag)
        return bandos_z[k_]

    def perto_trajeto(pt, zz):
        # 06/12 (usuário: "só desviar do bando da tocaia"): só os caminhos dos bichos do bando desta zona
        ids = {str(a.get("id")) for a in bando_de(zz)[0]}
        return min((_dist_segmento(pt, b, z2) for b, z2, i in trajetos if str(i) in ids), default=1e9)

    def ponto_de_espera(z, falta):
        vem = _de_onde_vem(c, z, tag, todas, (h + falta) % 24)
        # ponto de espera: atrás do vento (o vento vai da zona para você), perto de `alcance` metros, com boa visão:
        # pouca mata entre você e a zona, chão firme (sem rocha) e, quando o app já sabe a altura, um pouco mais alto
        cands = []
        # 02/12 (monitoramento): o vento oscila uns graus a cada leitura; com o ângulo exato os candidatos mudavam de
        # lugar a cada replanejamento e o app pedia a visão de 1 ponto novo a cada ~5 s. Em passos de 5°, ficam parados.
        vp_c = round(vp / 5) * 5
        for desvio in (0, -15, 15, -30, 30, -45, 45, -60, 60, -75, 75):
            for fator in (1.0, 0.8, 1.2, 0.65, 1.45):
                cands.append((_ponto(z["x"], z["y"], vp_c + desvio, alcance * fator), None, desvio, fator))
        for e in estruturas:                      # torres e esconderijos foram feitos para ver longe
            d = _dist(e, z)
            if 40 <= d <= max(250, alcance * 1.8):
                rumo = math.degrees(math.atan2(e["y"] - z["y"], e["x"] - z["x"]))
                desvio = (rumo - vp + 540) % 360 - 180
                # 02/12: toda estrutura perto entra; o vento decide (se ele leva o seu cheiro para a zona, pesa)
                if abs(desvio) <= 100 and not _cheiro_chega({"x": e["x"], "y": e["y"]}, z, vp, alcance=max(350, d + 50)):
                    cands.append(({"x": e["x"], "y": e["y"]}, e, min(abs(desvio), 45), d / alcance))
        vizinhas = [o for o in todas if _dist(o, z) > 5 and _dist(o, z) < alcance * 1.3 + 250]
        avaliados = []
        for p, est, desvio, fator in cands:
            vj = c.visada(p, z) if hasattr(c, "visada") else None
            if vj is None and not fixo:          # ponto já fixo: os outros candidatos não importam (só o dele)
                pedir_vis.append((p, z))
            vis = visao(terr, alturas, p, z, vj, c.visada_detalhe(p, z) if hasattr(c, "visada_detalhe") else None)
            penal = abs(desvio) / 15 + abs(1 - fator) * 4 + (1 - vis["nota"]) * 25      # visão pesa (02/12)
            # 02/12: nada de esperar em cima da zona de outro bando (um veado atacou o usuário assim): qualquer zona
            # que não seja a do alvo, de qualquer espécie e tipo (até as outras zonas do mesmo bando)
            for o in vizinhas:
                do = _dist(o, p)
                if do < 120:
                    penal += 60 * (1 - do / 120) + 25
                elif do < 200:
                    penal += 6 * (1 - (do - 120) / 80)
            penal += sum(2 for a in aguas if _dist(a, p) < 40 and a is not z)
            dt = perto_trajeto(p, z)
            if dt < 100:                      # 02/12: esperar em cima do caminho de um bicho espanta ele
                penal += 40 * (1 - dt / 100) + 10
            if _na_agua(terr, p):
                penal += 500                  # 06/12 (usuário: teleportou para o meio do lago e desmaiou): nunca na água
            if _cheiro_chega(p, z, vp):
                penal += 20
            if vem:
                # 02/12: de onde o bando vem. Nada de esperar no caminho dele (passaria por você antes da zona);
                # de lado para o caminho é o melhor (vê chegar e tem tiro de lado); se o caminho cruza o seu cheiro, ruim
                dc = _dist_segmento(p, vem, z)
                if dc < 90:
                    penal += 40 * (1 - dc / 90) + 15
                ang_g = _angulo_entre(p, z, vem)
                penal += abs(math.cos(math.radians(ang_g))) * 6
                if ang_g > 125:
                    penal += 6          # do outro lado da zona: o bando vem andando de frente para você
                if _cruza_cheiro(p, vem, z, vp):
                    penal += 15
                # 02/12 22h23 (tocaia da raposa): ponto do outro lado do caminho do bando (você de um lado, o ponto do
                # outro) obriga a rota a cortar o caminho dele. Prefere o ponto do seu lado.
                if _segmentos_cruzam(pos, p, vem, z):
                    penal += 20
            if vj is not None and vj < 0.4:
                penal += 40                     # o jogo mostrou árvore/morro tapando a zona: não serve
            if rel is not None:
                penal += rotas.custo_declive(rel.declive(p["x"], p["y"], 800)) * 2     # encosta forte/paredão
            if est:
                # estrutura com vento bom e ao alcance da arma: é onde esperar (pedido do usuário, 02/12)
                penal -= 14 if _dist(p, z) <= alcance * 1.4 else 7
            avaliados.append((penal, p, est, vis))
        # 02/12 (pedido do usuário): com estrutura de caça perto da zona, ao alcance da arma e com o vento a favor,
        # é nela que se espera (torre e esconderijo protegem e veem longe). Só cai fora se a visão dela for muito ruim.
        com_est = [x for x in avaliados if x[2] and _dist(x[1], z) <= alcance * 1.4 and x[3]["nota"] >= 0.3
                   and not _cheiro_chega(x[1], z, vp, alcance=max(350, _dist(x[1], z) + 50))
                   and all(_dist(o, x[1]) >= 60 for o in vizinhas)]          # em cima da zona de outro bando, não
        penal, espera, est, vis = min(com_est or avaliados, key=lambda x: x[0])
        return penal, espera, est, vis, vem, vizinhas

    # 02/12 (foto do usuário: ponto no meio do bosque de álamos, sem visada): a visão do ponto de espera entra na
    # escolha da zona. Das melhores zonas, fica a que tem ponto com boa visão; visão ruim só se nenhuma tiver.
    if fz or fixo:
        escolhas = [(0, melhor[1], melhor[2])]
    else:
        escolhas = sorted(((o[0], o[1], o[2]) for o in opcoes), key=lambda o: -o[0])[:6]
    final = None
    for nota_z, z_, falta_ in escolhas:
        r_ = ponto_de_espera(z_, falta_)
        nv = r_[3]["nota"]
        total = nota_z - max(0.0, 0.6 - nv) * 40 - r_[0] * 0.15
        if final is None or total > final[0]:
            final = (total, z_, falta_, r_)
    _, z, falta, (penal, espera, est, vis, vem, vizinhas) = final
    if fixo and _na_agua(terr, fixo["espera"]):
        fixo = None                           # 06/12: ponto antigo na água (lago): escolhe outro
    if fixo:
        espera = {"x": fixo["espera"]["x"], "y": fixo["espera"]["y"]}
        est = next((e for e in estruturas if _dist(e, espera) < 5), None)
        vj = c.visada(espera, z) if hasattr(c, "visada") else None
        if vj is None:
            pedir_vis.append((espera, z))
        vis = visao(terr, alturas, espera, z, vj, c.visada_detalhe(espera, z) if hasattr(c, "visada_detalhe") else None)
    # rota: pelas trilhas do mapa até um ponto de aproximação atrás do vento, desviando de morro, água, outros bandos
    # e dos lugares de onde o vento leva o seu cheiro até a zona; de lá, os últimos metros com o vento no rosto
    def extra(x, y):
        pt = {"x": x, "y": y}
        v = 0.0
        if _cheiro_chega(pt, z, vp):
            v += 8
        dz = _dist(pt, z)
        if dz < 200:                      # passar pela zona espanta o bando: contorna
            v += 25 * (1 - dz / 200) + 4
        if vem and _dist_segmento(pt, vem, z) < 90:     # não cruzar o caminho do bando até a zona
            v += 8
        for b in bichos:                    # animais vivos perto do caminho (o lince da manhã): passa longe
            db = _dist(b, pt)
            if db < 150:
                v += 10 * (1 - db / 150) + 2
        if caminhos:                        # 02/12 (regra do usuário): nunca cruzar nem passar perto de um bicho ou do caminho dele
            dt = perto_caminho(pt)
            if dt < 150:
                v += 60 * (1 - dt / 150) + 15
        if rel is not None:                 # 02/12: relevo medido no jogo (encosta forte e paredão)
            v += rotas.custo_declive(rel.declive(x, y))
        return v

    def extra_final(x, y):
        """Últimos metros (aproximação até o ponto de espera): só o terreno e os animais vivos."""
        v = 0.0
        for b in bichos:
            db = _dist(b, {"x": x, "y": y})
            if db < 100:
                v += 8 * (1 - db / 100)
        if caminhos:
            dt = perto_caminho({"x": x, "y": y})
            if dt < 90:
                v += 40 * (1 - dt / 90) + 10
        if rel is not None:
            v += rotas.custo_declive(rel.declive(x, y))
        return v
    # 06/12 (usuário: "só desviar do bando da tocaia; outros animais, paciência"): a rota desvia só do bando da
    # tocaia (cada bicho dele, onde está agora, com o caminho até a zona) e do caminho de onde o plano espera o
    # bando chegar (vem → zona). Outros bichos e zonas de outros bandos não entram mais no desvio. Com a simulação,
    # o bando é acompanhado mesmo longe de você.
    membros, bando_c = bando_de(z)
    bichos = []
    caminhos = []
    if vem:
        caminhos.append(({"x": vem["x"], "y": vem["y"]}, z, None))
    for a in membros[:16]:
        caminhos.append(({"x": a["x"], "y": a["y"]}, z, a.get("id")))

    def perto_caminho(pt):
        return min((_dist_segmento(pt, b, zz) for b, zz, _ in caminhos), default=1e9)
    rotas_c = []
    for giro in (0, -35, 35, -70, 70):
        aprox = _ponto(espera["x"], espera["y"], vp + giro, 120)
        pen = abs(giro) / 20 + max(0.0, _dist(pos, aprox) - _dist(pos, espera)) / 40   # sem passar do ponto e voltar
        if terr and terr.agua[terr.cel(aprox["x"], aprox["y"])] > 127:
            pen += 30
        if terr:
            pen += terr.valor("relevo", aprox["x"], aprox["y"]) * 10
        if _cheiro_chega(aprox, z, vp):
            pen += 10
        if rel is not None:
            pen += rotas.custo_declive(rel.declive(aprox["x"], aprox["y"], 800)) * 1.5
        rotas_c.append((pen, aprox))
    pen_aprox, aprox = min(rotas_c, key=lambda x: x[0])
    trilha_m = 0
    try:
        cam = rotas.caminhada(nivel, mundo, (pos["x"], pos["y"]), (aprox["x"], aprox["y"]), extra, vento_para=vp) if mundo else None
    except Exception as e_:
        print("rota da espreita:", e_)
        cam = None
    pontos = (cam or {}).get("pontos") or [[pos["x"], pos["y"]], [aprox["x"], aprox["y"]]]
    trilha_m = (cam or {}).get("trilha_m") or 0
    # 02/12 (foto do usuário: a reta final subia um paredão): os últimos metros também seguem o terreno
    try:
        fim = rotas.caminhada(nivel, mundo, (aprox["x"], aprox["y"]), (espera["x"], espera["y"]), extra_final,
                              vento_para=vp) if mundo else None
    except Exception as e_:
        print("rota final da espreita:", e_)
        fim = None
    fim_pts = (fim or {}).get("pontos") or [[aprox["x"], aprox["y"]], [espera["x"], espera["y"]]]
    rota = [{"x": p_[0], "y": p_[1]} for p_ in pontos] + [{"x": p_[0], "y": p_[1]} for p_ in fim_pts[1:]]
    metros = sum(_dist(rota[k], rota[k + 1]) for k in range(len(rota) - 1))
    # 02/12: a rota (inteira, menos os últimos metros junto do ponto) passa a menos de 60 m do caminho de um bicho?
    cruza_m = None
    if caminhos and len(rota) >= 2:
        amostra = []
        for k in range(len(rota) - 1):
            a_, b_ = rota[k], rota[k + 1]
            n_ = max(1, int(_dist(a_, b_) // 20))
            amostra += [{"x": a_["x"] + (b_["x"] - a_["x"]) * t / n_, "y": a_["y"] + (b_["y"] - a_["y"]) * t / n_} for t in range(n_)]
        amostra = [q for q in amostra if _dist(q, espera) > 40]
        cruza_m = min((perto_caminho(q) for q in amostra), default=None)
    pen_rota = pen_aprox + sum(1 for k in range(0, len(rota), max(1, len(rota) // 20)) if extra(rota[k]["x"], rota[k]["y"]) >= 8)
    viagem_h = horas_a_pe(c, metros)
    chegada = (h + falta) % 24
    sair = (chegada - viagem_h - 0.25) % 24
    # 02/12 (usuário: chegou e o app mandou esperar 223 min): "sair já" só quando a hora de sair já chegou. A regra
    # antiga ("sair" mais de 12 h à frente = já passou) virava "agora" quando a próxima janela da zona era no dia
    # seguinte (janela das 15–17h acabando, próxima às 9h).
    ja = falta - viagem_h - 0.25 <= 0
    medindo = False
    if hasattr(c, "pedir_relevo"):
        try:
            xs = [p_["x"] for p_ in rota] + [z["x"]]
            ys = [p_["y"] for p_ in rota] + [z["y"]]
            m = 15000
            r1 = c.pedir_relevo(min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)
            r2 = c.pedir_visada(pedir_vis) if r1 != "lendo" else None
            medindo = "lendo" in (r1, r2) or (r1 == "lendo")
        except Exception as e_:
            print("medir relevo/visada:", e_)
    rv = None
    try:
        vr = viagem_rapida_para(c, espera, z, pos, vp, pv)
        if vr and vr["viagem_h"] < viagem_h:
            sair_v = (chegada - vr["viagem_h"] - 0.25) % 24
            ja_v = falta - vr["viagem_h"] - 0.25 <= 0
            rv = {"nome": vr["nome"], "x": vr["x"], "y": vr["y"], "z": vr["z"], "metros": vr["metros"],
                  "min_reais": vr["min_reais"], "sair": "agora" if ja_v else _hora_txt(sair_v), "sair_h": round(sair_v, 2),
                  "ja": ja_v, "poupa_min": max(0, round((viagem_h - vr["viagem_h"]) * HORA_JOGO_S / 60))}
    except Exception as e_:
        print("viagem rápida da espreita:", e_)
    # 06/12 (usuário): o plano diz a hora exata em que você chega ao ponto e em que o bando chega à zona
    horarios = None
    try:
        voce_s = segundos_a_pe(c, metros)
        via = "a pé"
        if rv and rv.get("min_reais") is not None and rv["min_reais"] * 60 < voce_s:
            voce_s, via = rv["min_reais"] * 60, f"com a viagem rápida até {rv['nome']}"
        hb = chegada_bando(c, z, tag, h, falta)
        horarios = {"voce": {"min_reais": round(voce_s / 60), "hora": _hora_txt((h + voce_s / HORA_JOGO_S) % 24), "via": via},
                    "bando": ({**hb, "hora": _hora_txt(hb["hora_h"])} if hb else None)}
        if hb:
            horarios["folga_min"] = hb["min_reais"] - round(voce_s / 60)
    except Exception as e_:
        print("horários da espreita:", e_)
    rumo_espera = _rumo_bussola(espera, z)
    ate_aprox = round(metros - _dist(aprox, espera))
    passos = [
        f"Vá até o ponto de aproximação ({ate_aprox} m pela rota do mapa{f', {round(trilha_m)} m por trilha ou estrada' if trilha_m else ''}).",
        f"De lá, entre devagar até o ponto de espera ({round(_dist(aprox, espera))} m), com o vento no rosto.",
        f"Espere olhando para o {_rumo_nome(rumo_espera)}: "
        + (f"o bando estava a {round(_dist(espera, z))} m quando marquei (o círculo no mapa segue ele)." if z.get("vivo")
           else f"a zona de {NOME_ZONA_TIPO.get(z.get('tipo'), '')} fica a {round(_dist(espera, z))} m."),
    ]
    if est:
        passos[1] = f"De lá, entre devagar até a {est.get('nome', 'estrutura').lower()} ({round(_dist(aprox, espera))} m), com o vento no rosto."
    avisos = []
    if tiradas:
        avisos.append(f"{tiradas} zona(s) cansada(s) ficaram de fora (abates recentes).")
    if pen_rota >= 3:
        avisos.append("Em alguns trechos o vento pode levar o seu cheiro até a zona: passe rápido e agachado.")
    if vis["nota"] < 0.45:
        avisos.append("Visão estimada ruim (muita mata entre o ponto e a zona). Se puder, chegue mais perto pelo mesmo lado.")
    if not z.get("descoberta"):
        avisos.append("A zona ainda não foi descoberta por você: o app sabe dela pelo jogo.")
    if cruza_m is not None and cruza_m < 80:
        avisos.append(f"Atenção: não há rota que fique longe de um bicho ou do caminho dele até a zona (passa a {round(cruza_m)} m). "
                      "Se puder, espere ele passar.")
    boas = [e for e in estruturas if 40 <= _dist(e, z) <= max(250, alcance * 1.8) and _dist(e, espera) > 15
            and not _cheiro_chega(e, z, vp, alcance=max(350, _dist(e, z) + 50)) and all(_dist(o, e) >= 60 for o in vizinhas)]
    if boas:
        b = min(boas, key=lambda e: _dist(e, z))
        avisos.append(f"Tem também {(b.get('nome') or 'uma estrutura').lower()} a {round(_dist(b, z))} m da zona, lado "
                      f"{_rumo_nome(_rumo_bussola(z, b))}, com o vento a favor: dá para esperar lá.")
    if vem and _cruza_cheiro(espera, vem, z, vp):
        avisos.append("O vento pode levar o seu cheiro para o caminho do bando: ele pode sentir você antes de chegar. "
                      "Se puder, escolha outra zona ou espere o vento virar.")
    viz = min(((_dist(o, espera), o) for o in vizinhas), key=lambda t: t[0], default=None)
    if viz and viz[0] < 150:
        o = viz[1]
        avisos.append(f"Cuidado: o ponto de espera fica a {round(viz[0])} m de uma zona de "
                      f"{(NOME_ZONA_TIPO.get(o.get('tipo'), o.get('tipo')) or 'animais').lower()} de {nome_especie(o.get('especie') or '') or 'outro bando'}."
                      " Animais podem aparecer (e atacar) por ali.")
    equip = None
    if not fixo:
        try:
            equip = equipamento_emboscada(c, tag, _dist(espera, z))
        except Exception as e_:
            print("equipamento da espreita:", e_)
    return {"ok": True, "especie": tag, "especie_nome": nome_especie(tag), "equipamento": equip,
            "origem": {"x": pos["x"], "y": pos["y"]},
            "alternativas": [{"x": o[1]["x"], "y": o[1]["y"], "tipo_nome": NOME_ZONA_TIPO.get(o[1].get("tipo"), o[1].get("tipo")),
                              "aberta": "aberta" if o[3] >= 0.65 else "meio fechada" if o[3] >= 0.4 else "fechada",
                              "dist": round(_dist(pos, o[1])), "falta_h": round(o[2], 1), "faixas": horario_zona(c, o[1])}
                             for o in sorted(opcoes, key=lambda o: -o[0]) if o[1] is not z][:3] if not fixo else [],
            "zona_aberta": round(abertura(terr0, z, 80), 2),
            "zona": {"x": z["x"], "y": z["y"], "tipo": z.get("tipo"), "tipo_nome": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                     "descoberta": bool(z.get("descoberta")), "faixas": [] if z.get("vivo") else horario_zona(c, z),
                     "vivo": bool(z.get("vivo")),
                     "horas_fonte": z.get("horas_fonte") or ("binóculo" if z.get("horas") else ("horário do jogo" if z.get("horas_jogo") else "padrão")),
                     "historico": historico_zona(c, z)},
            "espera": {"x": espera["x"], "y": espera["y"], "dist_zona": round(_dist(espera, z)), "estrutura": (est or {}).get("nome"),
                       "visao": vis},
            "aproximacao": {"x": aprox["x"], "y": aprox["y"]},
            "rota": rota, "trilha_m": round(trilha_m),
            "vem_de": ({"x": vem["x"], "y": vem["y"], "fonte": vem["fonte"], "rumo": _rumo_nome(_rumo_bussola(z, vem)),
                        "dist": round(_dist(vem, z)), "texto": vem["texto"]} if vem else None),
            "cruza_caminho_m": round(cruza_m) if cruza_m is not None and cruza_m < 1e8 else None,
            "cruza": bool(cruza_m is not None and cruza_m < 80),
            "indo": _indo_txt(c, z, tag),
            "vel_correr": vel_correr(c),
            "metros": round(metros), "viagem_min_reais": round(segundos_a_pe(c, metros) / 60),
            "hora": h, "chegada": _hora_txt(chegada), "sair": "agora" if ja else _hora_txt(sair), "ja": ja,
            "sair_h": round(sair, 2), "viagem_rapida": rv, "medindo": medindo, "horarios": horarios,
            "sair_usar": rv["sair"] if rv else ("agora" if ja else _hora_txt(sair)),
            "vento_para": vp, "vento_rumo": _rumo_nome((vp + 90) % 360), "alcance": alcance,
            "previsao": _texto_previsao(c, z, tag, ja, falta, viagem_h),
            "passos": ([f"Faça viagem rápida até {rv['nome']} (botão Viajar) e de lá ande ~{rv['metros']} m até o ponto: "
                        "a rota no mapa se refaz quando você chegar."] + passos[1:]) if rv else passos, "avisos": avisos}


# ------------------------------------------------------------------ 02/12: animais vivos com rumo e velocidade
TRILHA_S = 90            # guarda as posições dos últimos 90 s de cada animal


def rastrear_animais(c):
    """Guarda as últimas posições de cada animal que o jogo mostra (animais.json), para saber para onde vai e
    a que velocidade. Chamado a cada ~3 s pelo ciclo do app."""
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        return
    agora = time.time()
    tr = c.__dict__.setdefault("_trilhas_animais", {})
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or a.get("id") is None:
            continue
        lst = tr.setdefault(str(a["id"]), {"especie": a.get("especie"), "pts": [], "desde": agora})
        lst["visto"] = agora
        lst["pts"].append((agora, a["x"], a["y"]))
        lst["pts"] = [q for q in lst["pts"] if agora - q[0] <= TRILHA_S]
        # 02/12: o que ele está fazendo e o trecho que está andando (o mod lê do jogo; sem isso, só a trilha)
        if "comp" in a:
            lst["comp"], lst["alerta"] = a.get("comp"), bool(a.get("alerta"))
            if isinstance(a.get("dx"), (int, float)):
                z, unica, do_bando = _zona_do_trecho(c, a, detalhe=True)
                if z is not None:
                    pernas = lst.setdefault("pernas", [])
                    chave = (round(z["x"]), round(z["y"]))
                    if not pernas or pernas[-1][1] != chave or agora - pernas[-1][0] > 20:
                        pernas.append((agora, chave, _dist({"x": a["dx"], "y": a["dy"]}, z), bool(unica and do_bando)))
                    lst["pernas"] = [q for q in pernas if agora - q[0] <= 240][-6:]
                lst["bando"] = _bando_censo(c, a["id"])
    # 03/12: aprende de que bando do mapa (as 7 zonas dele) é cada bando do censo
    try:
        aprender_bando_zonas(c, vivos)
    except Exception as e_:
        print("bando das zonas:", e_)
    # 02/12: último lugar onde o jogo mostrou cada animal (para achar o veterano da missão urgente depois)
    try:
        nv = c.nivel()
        # 08/12 (revisão): a lista só crescia (6456 bichos guardados para ~700 vivos, 300 KB regravados a cada
        # mudança) e guardava também o acampamento (L_Hub). Agora: só reserva, e o registro some depois de 7 dias do jogo.
        tudo = (c.dados or {}).setdefault("ultimo_visto", {})
        for k in [k for k in tudo if "Hub" in k]:
            tudo.pop(k, None)
        uv = tudo.setdefault(nv, {}) if nv and "Hub" not in nv else None
        if uv is not None:
            dia = (c.dados or {}).get("dia_jogo", 0)
            for a in vivos:
                if isinstance(a.get("x"), (int, float)) and a.get("id") is not None:
                    uv[str(a["id"])] = [round(a["x"]), round(a["y"]), dia]
            if getattr(c, "_uv_limpo", None) != (nv, dia):
                c._uv_limpo = (nv, dia)
                for k in [k for k, v in uv.items() if not (isinstance(v, list) and len(v) == 3 and 0 <= dia - v[2] <= ULTIMO_VISTO_DIAS)]:
                    uv.pop(k, None)
    except Exception:
        pass
    # 06/12: os bichos longe (fora dos ~800 m), pela simulação lida na memória do jogo
    try:
        _rastrear_simulacao(c, tr, agora, {str(a.get("id")) for a in vivos})
    except Exception as e_:
        print("trilhas da simulação:", e_)
    for k in [k for k, v in tr.items() if agora - v.get("visto", 0) > 120]:
        tr.pop(k, None)


ULTIMO_VISTO_DIAS = 7    # dias do jogo que o "último lugar visto" de cada bicho fica guardado
TRILHA_SIM_S = 300       # a simulação deixa um ponto a cada ~60 s: a velocidade sai de uma janela maior


def _rastrear_simulacao(c, tr, agora, vistos):
    """06/12 (usuário: "quero tudo"): cada bicho da simulação que o jogo não está mostrando entra nas mesmas trilhas
    dos bichos à vista, com o comportamento "Walking"/"Idling" (andando = o ponto mais novo mudou há < 2 min) e, a
    cada ponto novo, o trecho para onde o rastro aponta (80 m à frente) → a zona do bando para onde ele vai
    (_zona_do_trecho). Assim indo_para, a_caminho, previsao_viva e as ofertas de tocaia valem na reserva toda."""
    import simulacao
    bs = simulacao.bichos(c)
    if not bs:
        return
    animais = (c.pop_aqui() or {}).get("animais") or {}
    # 06/12 20h33 (abate de teste): o bicho abatido continua na simulação, parado onde caiu
    mortos = {str(x.get("id")) for x in ((getattr(c, "dados", None) or {}).get("abates") or [])[-400:]}
    for id_, b in bs.items():
        k = str(id_)
        info = animais.get(id_)
        if k in vistos or not info or k in mortos:
            continue
        lst = tr.setdefault(k, {"especie": info.get("especie"), "pts": [], "desde": agora})
        if b.get("salto") and lst.get("_salto") != b["salto"]:
            lst.update(pts=[], _salto=b["salto"])      # a simulação refez o rastro: nada do antes vale
            lst.pop("pernas", None)
        lst["visto"], lst["fonte"] = agora, "simulacao"
        if not lst["pts"] or (lst["pts"][-1][1], lst["pts"][-1][2]) != (b["x"], b["y"]) or agora - lst["pts"][-1][0] > 15:
            lst["pts"].append((agora, b["x"], b["y"]))
        lst["pts"] = [q for q in lst["pts"] if agora - q[0] <= TRILHA_SIM_S]
        anda = simulacao.andando(b, agora)
        lst["comp"], lst["alerta"] = ("Walking" if anda else "Idling"), False
        lst["bando"] = _chave_bando(info) if info.get("bando") is not None else None
        if not anda:
            lst.pop("pernas", None)
            continue
        if b.get("mudou") == lst.get("_mudou"):
            continue
        lst["_mudou"] = b.get("mudou")
        r = simulacao.rumo(b)
        if not r:
            continue
        n = math.hypot(r[0], r[1])
        a = {"id": id_, "especie": info.get("especie"), "x": b["x"], "y": b["y"],
             "dx": b["x"] + r[0] / n * 8000, "dy": b["y"] + r[1] / n * 8000}
        z, unica, do_bando = _zona_do_trecho(c, a, detalhe=True)
        if z is None:
            continue
        pernas = lst.setdefault("pernas", [])
        chave = (round(z["x"]), round(z["y"]))
        if not pernas or pernas[-1][1] != chave or agora - pernas[-1][0] > 20:
            pernas.append((agora, chave, _dist({"x": a["dx"], "y": a["dy"]}, z), bool(unica and do_bando)))
        lst["pernas"] = [q for q in pernas if agora - q[0] <= 240][-6:]


def _vivos_tocaia(c):
    """animais.json (o que o jogo mostra perto) + os bichos da simulação longe, com a espécie do censo. Só para a
    tocaia e as zonas (nunca para voz, cards ou avisos de bicho perto)."""
    try:
        todos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        todos = []
    base = _sem_abatidos(c, todos)       # 08/12 21h25: morto de velho contava "4 lobos na zona" (só havia corpos)
    try:
        import simulacao
        bs = simulacao.bichos(c)
    except Exception:
        bs = {}
    chave = (id(todos), len(todos), simulacao._estado(c)["ts"] if bs else None)
    cache = c.__dict__.get("_vivos_tocaia")
    if cache and cache[0] == chave:
        return cache[1]
    vivos = list(base)
    try:
        animais = ((c.pop_aqui() or {}).get("animais") or {}) if bs else {}
        ids = {str(a.get("id")) for a in todos}     # o morto também fica fora da simulação (o rastro dele continua lá)
        ids |= {str(x.get("id")) for x in ((getattr(c, "dados", None) or {}).get("abates") or [])[-400:]}   # abatido fica na simulação
        for id_, b in bs.items():
            info = animais.get(id_)
            if info and str(id_) not in ids:
                vivos.append({"id": id_, "especie": info.get("especie"), "sexo": info.get("sexo"), "x": b["x"], "y": b["y"],
                              "fonte": "simulacao"})
    except Exception as e_:
        print("bichos da simulação:", e_)
    c.__dict__["_vivos_tocaia"] = (chave, vivos, base)     # guarda base: o id dela não pode ser reaproveitado
    return vivos


def _bando_da_tocaia(c, z, tag):
    """06/12: os bichos do bando da zona da tocaia, onde estão agora ([{"id","x","y","fonte"}]) e o meio deles
    ({"x","y","n","fonte"} ou None). Bando aprendido: os bichos dele (à vista e pela simulação). Sem o bando
    aprendido: os da espécie a até 1 km da zona."""
    g = z.get("bando_jogo")
    g = str(g) if g is not None else None
    vivos = _vivos_tocaia(c)
    membros = []
    ids_sim = set()
    if g is not None:
        try:
            import simulacao
            v = simulacao.bandos_vivos(c).get(g)
            if v and not v.get("estimado"):
                ids_sim = {str(i) for i in v["ids"]}
        except Exception:
            pass
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or not _mesma(a.get("especie"), tag):
            continue
        k = str(a.get("id"))
        if k in ids_sim or (g is not None and bando_do_mapa(c, a.get("id")) == g):
            membros.append({"id": a.get("id"), "x": a["x"], "y": a["y"], "fonte": a.get("fonte") or "jogo"})
    if not membros:
        membros = [{"id": a.get("id"), "x": a["x"], "y": a["y"], "fonte": a.get("fonte") or "jogo"} for a in vivos
                   if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), tag) and _dist(a, z) <= 1000]
    if not membros:
        return [], None
    return membros, {"x": _mediana([a["x"] for a in membros]), "y": _mediana([a["y"] for a in membros]), "n": len(membros),
                     "fonte": "simulacao" if all(a["fonte"] == "simulacao" for a in membros) else "jogo"}


def chegada_bando(c, z, tag, h, falta):
    """06/12 (usuário: "tempo exato de chegada minha e do bando"): quando o bando chega à zona.
    {"min_reais","hora_h","texto","dist"} ou None. Indo para a zona (jogo/simulação): distância ÷ velocidade.
    Já na zona: agora. Parado longe: sai quando a zona abre (horário) e anda até lá a ~1,1 m/s."""
    membros, meio = _bando_da_tocaia(c, z, tag)
    vivo = previsao_viva(c, z, tag, raio=3000)
    if vivo:
        s_ = vivo["eta_s"]
        return {"min_reais": round(s_ / 60), "hora_h": round((h + s_ / HORA_JOGO_S) % 24, 2), "dist": vivo["dist"],
                "texto": "já está na zona" if s_ < 30 else f"indo para a zona agora, a {vivo['dist']} m"}
    if meio is None:
        return None
    d = _dist(meio, z)
    if d < 120:
        return {"min_reais": 0, "hora_h": round(h % 24, 2), "dist": round(d), "texto": "já está na zona"}
    s_ = (falta or 0) * HORA_JOGO_S + d / VEL_SIM_M_S
    return {"min_reais": round(s_ / 60), "hora_h": round((h + s_ / HORA_JOGO_S) % 24, 2), "dist": round(d),
            "texto": f"parado a {round(d)} m; pelo horário sai para a zona perto das {_hora_txt((h + (falta or 0)) % 24)}"}


# ------------------------------------------------------------------ 03/12: o bando de cada animal (zonas dele)
BANDO_VOTOS_MIN = 2


def _chave_bando(info):
    """O índice do bando no censo é contado dentro da espécie (o bando 0 do veado não é o bando 0 do alce):
    a chave do bando é espécie + índice (Colorado: 164 bandos = 164 grupos de 7 zonas no mapa)."""
    return f"{info.get('especie')}|{info.get('bando')}"


def _bando_censo(c, id_):
    """Chave do bando do animal no censo do save (espécie|índice), ou None."""
    try:
        pop = c.pop_aqui()
        info = (pop or {}).get("animais", {}).get(int(id_)) if str(id_).lstrip("-").isdigit() else None
        return _chave_bando(info) if info and info.get("bando") is not None else None
    except Exception:
        return None


def aprender_bando_zonas(c, vivos, avisar=True):
    """03/12 (sondas no jogo): cada bando tem 7 zonas fixas no mapa (comida, bebida, descanso), e o bicho só anda
    entre as zonas DO BANDO DELE. O jogo não diz o bando de um bicho ao vivo, mas o censo do save diz o bando (índice)
    e as zonas trazem o bando do mapa (`bando_jogo`). Quando o bicho está parado e calmo dentro de uma zona da
    espécie (até 100 m), ou andando com o trecho terminando dentro de uma zona (até 40 m), e todas as zonas ali são do
    mesmo bando do mapa, conta um voto: bando do censo → bando do mapa. Vale zona descoberta ou não (o mapa do jogo
    traz todas). Um voto por bicho a cada 60 s; fica guardado (as zonas não mudam)."""
    nv = c.nivel()
    if not nv or not c.pop_aqui():
        return
    agora = time.time()
    ult = c.__dict__.setdefault("_bando_voto_em", {})
    zs = None
    tabela = (c.dados or {}).setdefault("bando_zonas", {}).setdefault(nv, {})
    for k in [k for k in tabela if "|" not in k]:
        tabela.pop(k, None)                        # 03/12: chave antiga (só o índice) misturava espécies
    for a in vivos:
        if a.get("id") is None or not isinstance(a.get("x"), (int, float)) or a.get("alerta"):
            continue
        if "comp" not in a or agora - ult.get(str(a["id"]), 0) < 60:
            continue
        b = _bando_censo(c, a["id"])
        if b is None:
            continue
        if zs is None:
            zs = c.zonas()
        # parado: a zona onde ele está; andando (03/12): a zona onde termina o trecho que ele anda (o último trecho
        # da viagem acaba dentro da zona de destino, que é do bando dele)
        if isinstance(a.get("dx"), (int, float)):
            ponto, raio = {"x": a["dx"], "y": a["dy"]}, 40
        else:
            ponto, raio = a, 100
        perto = [z for z in zs if _mesma(z.get("especie"), a.get("especie")) and z.get("bando_jogo") is not None
                 and _dist(ponto, z) <= raio]
        grupos = {str(z["bando_jogo"]) for z in perto}
        if len(grupos) != 1:
            continue
        ult[str(a["id"])] = agora
        g = grupos.pop()
        votos = tabela.setdefault(str(b), {})
        votos[g] = votos.get(g, 0) + 1
        c.salvar_pendente = True
    if not avisar:
        return
    try:
        avisar_bandos_da_area(c, [a for a in vivos if a.get("id") is not None])
    except Exception as e_:
        print("aviso dos bandos:", e_)


def _bando_aprendido(c, b, nivel=None):
    votos = (((c.dados or {}).get("bando_zonas") or {}).get(nivel or c.nivel() or "") or {}).get(str(b)) or {}
    if not votos:
        return False
    n = max(votos.values())
    return n >= BANDO_VOTOS_MIN and n >= 0.7 * sum(votos.values())


def resumo_bandos(c):
    """Por reserva (do censo do save): quantos bandos médios e grandes existem e quantos o app já aprendeu,
    por espécie. [{"reserva", "sabe", "total", "especies": [{"nome", "sabe", "total"}]}]"""
    import missoes
    out = []
    for nv, pop in sorted((getattr(c, "populacao", None) or {}).items()):
        todos = {}
        for info in (pop or {}).get("animais", {}).values():
            if info.get("bando") is not None and grupo_de(info.get("especie"))[0] not in missoes.PEQUENOS:
                todos.setdefault(_chave_bando(info), info.get("especie"))
        if not todos:
            continue
        por_esp = {}
        for b, esp in todos.items():
            e = por_esp.setdefault(esp, [0, 0])
            e[1] += 1
            e[0] += 1 if _bando_aprendido(c, b, nv) else 0
        out.append({"reserva": nv, "sabe": sum(v[0] for v in por_esp.values()), "total": len(todos),
                    "especies": sorted(({"nome": nome_especie(e) or e, "sabe": v[0], "total": v[1]} for e, v in por_esp.items()),
                                       key=lambda x: x["nome"])})
    return out


def avisar_bandos_da_area(c, vivos):
    """03/12 (usuário: "uma msg de alerta pra eu saber que ele aprendeu os bandos daquela região"): cada bando novo
    aprendido entre os que o jogo mostra à sua volta vira um aviso só de texto no app ("3 de 5 à sua volta"); quando
    todos os bandos (médios e grandes) à sua volta estão aprendidos, o aviso vai também como card no jogo. Diz
    quantos bandos da reserva o app já sabe."""
    # 03/12: bandos avisados antes de existir o histórico de avisos entram uma vez, juntos, no histórico
    if not c.dados.get("avisos_hist_bandos_ini"):
        c.dados["avisos_hist_bandos_ini"] = True
        for nv_, lst in (c.dados.get("bando_zonas_avisados") or {}).items():
            if lst and hasattr(c, "guardar_aviso"):
                nomes_ = sorted({(nome_especie(str(k).split("|")[0]) or str(k)).lower() for k in lst})
                c.guardar_aviso(f"Bandos aprendidos antes do histórico começar: {len(lst)} ({', '.join(nomes_)}).",
                                "Bandos aprendidos", "bandos")
                c.dados["avisos_hist"][-1]["reserva"] = nv_
    if c.cfg.get("aviso_bandos_aprendidos", True) is False:
        return
    pop, nv = c.pop_aqui(), c.nivel()
    if not pop or not nv:
        return
    import missoes
    presentes = {}
    for a in vivos:
        info = pop["animais"].get(int(a["id"])) if str(a.get("id")).lstrip("-").isdigit() else None
        if not info or info.get("especie") != a.get("especie") or grupo_de(a.get("especie"))[0] in missoes.PEQUENOS:
            continue
        presentes.setdefault(_chave_bando(info), a.get("especie"))
    sabidos = [b for b in presentes if _bando_aprendido(c, b)]
    avisados = c.dados.setdefault("bando_zonas_avisados", {}).setdefault(nv, [])
    novos = [b for b in sabidos if b not in avisados]
    if not novos:
        return
    avisados.extend(novos)
    c.salvar_pendente = True
    todos = {}
    for info in pop["animais"].values():
        if grupo_de(info.get("especie"))[0] not in missoes.PEQUENOS:
            todos.setdefault(_chave_bando(info), info.get("especie"))
    sabe = sum(1 for b in todos if _bando_aprendido(c, b))

    def nomes(bs):
        cont = {}
        for b in bs:
            n_ = (nome_especie(presentes[b]) or presentes[b]).lower()
            cont[n_] = cont.get(n_, 0) + 1
        return ", ".join(f"{n_} ×{k}" if k > 1 else n_ for n_, k in cont.items())
    q, faltam = len(presentes), [b for b in presentes if b not in sabidos]
    if not faltam:
        texto = (f"Aprendi {'o bando' if q == 1 else f'os {q} bandos'} à sua volta ({nomes(presentes)}). "
                 f"Na reserva: {sabe} de {len(todos)} bandos.")
        c.avisar(texto, titulo="Bandos desta área aprendidos", sub=f"{sabe} de {len(todos)} na reserva", icone="trilha",
                 linhas=[("Área", f"{q} {'bando' if q == 1 else 'bandos'}: {nomes(presentes)}"),
                         ("Reserva", f"{sabe} de {len(todos)} bandos")], falar=False, tipo="bandos")
    else:
        c.avisar(f"Aprendi o bando de {nomes(novos)}. À sua volta: {len(sabidos)} de {q} (falta: {nomes(faltam)}; "
                 f"ele aprende quando o bando para numa zona). Na reserva: {sabe} de {len(todos)}.", falar=False, card=False,
                 tipo="bandos")


# ---------------------------------------------------------------- 06/12: camada "Bandos" do mapa
GRANDES_BANDO = ("Deer", "Elk", "Sheep", "Bison", "Bear", "Wolf", "Feline", "Fox", "Canine", "Pig", "Peccary",
                 "Antelope", "Pronghorn", "Goat", "Moose")
VIVO_BANDO_M = 300          # bicho a até 300 m de uma zona do próprio bando (sem o bando aprendido) conta como dele
ECO_BANDO_M = 2500          # bando do censo ainda não aprendido: vai para o bando da espécie com o centro mais perto


def _g_aprendido(votos):
    """Bando do mapa pelos votos (bando do censo → bando do mapa), ou None."""
    if not votos:
        return None
    g, n = max(votos.items(), key=lambda t: t[1])
    return str(g) if n >= BANDO_VOTOS_MIN and n >= 0.7 * sum(votos.values()) else None


def _estado_memoria(c):
    if c.cfg.get("bandos_memoria", True) is False:
        return "desligado"
    try:
        import memoria
        return memoria.RASTRO.estado
    except Exception:
        return "indisponível"


GRUPO_LIGA_M = 120     # bichos do mesmo bando a até 120 m um do outro (em cadeia) estão juntos


def grupos_de_pontos(pts, liga_m=GRUPO_LIGA_M):
    """08/12 21h23 (usuário: "fala de um bando de 10 carneiros, mas só tem uma fêmea"): o bando do jogo se espalha em
    grupos a centenas de metros um do outro, e a média de todos caía num lugar vazio. pts = [(x, y, item)]. Devolve os
    grupos (encadeados a até liga_m), o maior primeiro: [{"x", "y", "n", "itens"}]."""
    n = len(pts)
    pai = list(range(n))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    lim = (liga_m * 100) ** 2
    for i in range(n):
        for j in range(i + 1, n):
            if (pts[i][0] - pts[j][0]) ** 2 + (pts[i][1] - pts[j][1]) ** 2 <= lim:
                pai[raiz(i)] = raiz(j)
    por = {}
    for i in range(n):
        por.setdefault(raiz(i), []).append(pts[i])
    out = [{"x": sum(p[0] for p in g) / len(g), "y": sum(p[1] for p in g) / len(g), "n": len(g), "itens": [p[2] for p in g]}
           for g in por.values()]
    return sorted(out, key=lambda g: -g["n"])


def vivo_por_grupos(pts, cx, cy):
    """Onde o bando está: o maior grupo; os outros vão em "partes" (para o mapa mostrar cada um)."""
    gs = grupos_de_pontos(pts)
    g0 = gs[0]
    return {"x": round(g0["x"], 1), "y": round(g0["y"], 1), "n": g0["n"], "total": len(pts),
            "longe_centro_m": round(((g0["x"] - cx) ** 2 + (g0["y"] - cy) ** 2) ** 0.5 / 100),
            "partes": [{"x": round(g["x"], 1), "y": round(g["y"], 1), "n": g["n"], "_itens": g["itens"],
                        "dist_m": round(((g["x"] - g0["x"]) ** 2 + (g["y"] - g0["y"]) ** 2) ** 0.5 / 100)} for g in gs[1:]],
            "_itens": g0["itens"]}


def _melhores_do_bando(vivo, animais, eu):
    """30/12 21h10 (dono: "mostrou 6 com máximo de 75%... a ficha mostrou no máximo um de 47%"): o melhor do bando podia estar
    separado do grupo do ícone. Diz o melhor de cada grupo e onde está o melhor do bando. Tira os "_itens"."""
    def melhor(itens):
        l = [animais.get(int(i)) for i in ((x.get("id") if isinstance(x, dict) else x) for x in itens or []) if str(i).isdigit()]
        a = max((x for x in l if x and x.get("potencial") is not None), key=lambda x: x["potencial"], default=None)
        return a and {"id": a["id"], "pot": round(a["potencial"], 2), "sexo": a.get("sexo")}
    grupos = [vivo] + (vivo.get("partes") or [])
    for g in grupos:
        m = melhor(g.pop("_itens", None))
        if m:
            g["melhor"] = m
    com = [g for g in grupos if g.get("melhor")]
    if com:
        g = max(com, key=lambda g: g["melhor"]["pot"])
        vivo["melhor_visto"] = dict(g["melhor"], x=g["x"], y=g["y"], junto=g is vivo)
        if isinstance(eu, dict) and isinstance(eu.get("x"), (int, float)):
            vivo["melhor_visto"]["dist_m"] = round(_dist(eu, g))
    return vivo


def _mediana(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def _zonas_ro(c):
    """Zonas só para ler (sem cópia) quando o app oferece; senão c.zonas()."""
    f = getattr(c, "zonas_ro", None)
    return f() if callable(f) else c.zonas()


def _zona_por_ponto(c, chave, especie=None):
    """A zona com o centro em `chave` (x, y arredondados), com índice guardado (06/12: indo_para é chamada
    milhares de vezes com a simulação)."""
    zs = _zonas_ro(c)
    idx = c.__dict__.get("_zonas_idx")
    if not idx or idx[0] is not zs:
        m = {}
        for z in zs:
            if isinstance(z.get("x"), (int, float)):
                m.setdefault((round(z["x"]), round(z["y"])), []).append(z)
        idx = (zs, m)
        c.__dict__["_zonas_idx"] = idx
    return next((z for z in idx[1].get(chave, ()) if especie is None or _mesma(z.get("especie"), especie)), None)


def centros_bandos(c):
    """{bando do mapa (str): {"x","y","especie","nome","grupo","zonas": [zonas]}}: centro das zonas de cada bando."""
    zs = c.zonas() or []
    chave = (c.nivel(), len(zs), zs[0].get("hash") if zs else None, zs[-1].get("hash") if zs else None)
    cache = c.__dict__.get("_centros_bandos")
    if cache and cache[0] == chave:
        return cache[1]
    out = {}
    for z in zs:
        g = z.get("bando_jogo")
        if g is None or not isinstance(z.get("x"), (int, float)):
            continue
        b = out.setdefault(str(g), {"especie": z.get("especie"), "nome": z.get("especie_nome"), "grupo": z.get("grupo"), "zonas": []})
        b["zonas"].append(z)
    for b in out.values():
        b["x"] = sum(z["x"] for z in b["zonas"]) / len(b["zonas"])
        b["y"] = sum(z["y"] for z in b["zonas"]) / len(b["zonas"])
    c.__dict__["_centros_bandos"] = (chave, out)
    return out


def bandos_mapa(c):
    """06/12 (usuário: "um mod mostra onde os bandos estão no mapa"; sondas sonda_bandos1–3): o mapa do jogo tem
    um ícone por bando (HerdNavigationIconWidget, 782 no Colorado) e o ícone fica no CENTRO das zonas do bando
    (média das 7 zonas na caça grande; a própria zona na caça pequena), conferido a 1 cm em todos. O jogo não
    move esse ícone: a posição ao vivo do bando só existe para os bichos a até ~800 m (animais.json). Então:
    centro do território de cada bando (das zonas que o mod já exporta), tamanho pelo censo do save quando o
    bando já foi aprendido, e, perto de você, onde ele está agora."""
    zs = c.zonas() or []
    bandos = {}
    for z in zs:
        g = z.get("bando_jogo")
        if g is None or not isinstance(z.get("x"), (int, float)):
            continue
        b = bandos.setdefault(g, {"id": str(g), "especie": z.get("especie"), "grupo": z.get("grupo"), "nome": z.get("especie_nome"),
                                  "_xs": [], "_ys": [], "zonas": 0, "descobertas": 0, "tipos": set()})
        b["_xs"].append(z["x"])
        b["_ys"].append(z["y"])
        b["zonas"] += 1
        b["descobertas"] += 1 if z.get("descoberta") else 0
        if z.get("tipo"):
            b["tipos"].add(z["tipo"])
    # tamanho pelo censo: bando do censo (espécie|índice) → bando do mapa pelos votos aprendidos
    tam = {}
    pop = c.pop_aqui() if hasattr(c, "pop_aqui") else None
    tabela = ((c.dados or {}).get("bando_zonas") or {}).get(c.nivel() or "") or {}
    if pop:
        por_chave = {}
        mortos = {str(x.get("id")) for x in (c.dados or {}).get("abates") or []}
        for a in (pop.get("animais") or {}).values():
            if a.get("bando") is not None and str(a.get("id")) not in mortos:       # o save demora a tirar quem você abateu
                por_chave.setdefault(_chave_bando(a), []).append(a)
        for chave, votos in tabela.items():
            g = _g_aprendido(votos)
            if g is None or chave not in por_chave:
                continue
            membros = por_chave[chave]
            tam[str(g)] = {"tamanho": len(membros), "machos": sum(1 for a in membros if a.get("sexo") == 0),
                           "femeas": sum(1 for a in membros if a.get("sexo") == 1),
                           "pot_max": round(max((a.get("potencial") or 0) for a in membros), 2)}
    # ao vivo: bichos que o jogo mostra agora (até ~800 m), cada um no bando dele
    vivos = []
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        pass
    por_esp = {}
    for z in zs:
        if z.get("bando_jogo") is not None:
            por_esp.setdefault(z.get("especie"), []).append(z)
    ao_vivo = {}
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or not a.get("especie"):
            continue
        g = bando_do_mapa(c, a.get("id")) if a.get("id") is not None else None
        if g is None:
            perto = [z for e_, l in por_esp.items() if _mesma(e_, a["especie"]) for z in l if _dist(a, z) <= VIVO_BANDO_M]
            gs = {str(z["bando_jogo"]) for z in perto}
            if len(gs) == 1:
                g = gs.pop()
        if g is None:
            continue
        ao_vivo.setdefault(str(g), []).append(a)
    for b in bandos.values():
        b["_cx"], b["_cy"] = sum(b.pop("_xs")) / b["zonas"], sum(b.pop("_ys")) / b["zonas"]
    # 06/12 (pedidos t1–t3): a reserva toda ao vivo pela simulação lida na memória do jogo (simulacao.bandos_vivos)
    longe = {}
    if pop:
        try:
            import simulacao
            centros = {str(k): {"x": b["_cx"], "y": b["_cy"], "especie": b["especie"]} for k, b in bandos.items()}
            for g, v in simulacao.bandos_vivos(c, pop, centros).items():
                longe[g] = {"x": v["x"], "y": v["y"], "n": v["n"], "estimado": v["estimado"], "total": v.get("total", v["n"]),
                            "partes": [dict(q) for q in v.get("partes") or []], "_itens": v.get("_itens")}
        except Exception as e_:
            print("bandos ao vivo:", e_)
    eu = (c.estado or {}).get("pos")
    saida = []
    for g, b in bandos.items():
        k = str(g)
        cx, cy = b.pop("_cx"), b.pop("_cy")
        b.update({"x": round(cx, 1), "y": round(cy, 1), "tipos": sorted(b["tipos"]),
                  "grande": any(f".{t}" in f".{b['especie'] or ''}" for t in GRANDES_BANDO)})
        b.update(tam.get(k, {}))
        b["aprendido"] = k in tam
        vv = ao_vivo.get(k)
        if vv:
            v_ = vivo_por_grupos([(a["x"], a["y"], a) for a in vv], cx, cy)
            v_["alerta"] = sum(1 for a in v_["_itens"] if a.get("alerta"))
            b["vivo"] = dict(v_, fonte="perto")
        elif k in longe:
            v_ = dict(longe[k])
            v_["longe_centro_m"] = round(((v_["x"] - cx) ** 2 + (v_["y"] - cy) ** 2) ** 0.5 / 100)
            b["vivo"] = dict(v_, fonte="memoria", alerta=0)
        if b.get("vivo"):
            _melhores_do_bando(b["vivo"], (pop or {}).get("animais") or {}, eu)
        if isinstance(eu, dict) and isinstance(eu.get("x"), (int, float)):
            ref = b.get("vivo") or b
            b["dist_m"] = round(_dist(eu, ref))
        saida.append(b)
    esp = {}
    for b in saida:
        e = esp.setdefault(b["especie"], {"especie": b["especie"], "nome": b["nome"], "grupo": b["grupo"], "bandos": 0,
                                          "grande": b["grande"], "aprendidos": 0, "animais": 0})
        e["bandos"] += 1
        e["aprendidos"] += 1 if b["aprendido"] else 0
        e["animais"] += b.get("tamanho") or 0
    return {"ok": True, "nivel": c.nivel(), "bandos": saida, "memoria": _estado_memoria(c),
            "ao_vivo_memoria": sum(1 for b in saida if (b.get("vivo") or {}).get("fonte") == "memoria"),
            "especies": sorted(esp.values(), key=lambda e: (not e["grande"], e["nome"] or ""))}


def bando_do_mapa(c, id_):
    """O bando do mapa (chave `bando_jogo` das zonas) do animal, pelos votos aprendidos, ou None."""
    b = _bando_censo(c, id_)
    if b is None:
        return None
    votos = (((c.dados or {}).get("bando_zonas") or {}).get(c.nivel() or "") or {}).get(str(b)) or {}
    if not votos:
        return None
    g, n = max(votos.items(), key=lambda t: t[1])
    if n < BANDO_VOTOS_MIN or n < 0.7 * sum(votos.values()):
        return None
    return g


def zonas_candidatas(c, a):
    """As zonas para onde o bicho pode ir: as do bando dele (quando o app já sabe), senão as da espécie a até 1 km."""
    g = bando_do_mapa(c, a.get("id"))
    zs = [z for z in _zonas_ro(c) if _mesma(z.get("especie"), a.get("especie"))]
    if g is not None:
        dele = [z for z in zs if str(z.get("bando_jogo")) == g and _dist(a, z) <= 2500]
        if dele:
            return dele, True
    return [z for z in zs if _dist(a, z) <= 1000], False


def _zona_do_trecho(c, a, detalhe=False):
    """02/12 (sonda no jogo): o trecho que o bicho está andando (destino dx, dy) aponta para qual zona da espécie?
    O bando anda em trechos de 25–150 m; o último termina dentro da zona. Vale a zona que o trecho aproxima mais na
    direção dela (rumo até ~35°), ou a zona onde o trecho termina (até 60 m). 03/12: só as zonas do bando dele
    quando o app já sabe o bando (7 zonas em vez de todas da espécie). detalhe=True: (zona, só_ela, do_bando)."""
    dest = {"x": a["dx"], "y": a["dy"]}
    passo = _dist(a, dest)
    melhor, nota_m, n_ok, coss = None, None, 0, []
    cands, do_bando = zonas_candidatas(c, a)
    for z in cands:
        dz = _dist(a, z)
        fim = _dist(dest, z)
        if fim <= 60 and dz > 30:
            nota = 2.0 - fim / 100                 # o trecho termina na zona
        else:
            if passo < 8 or dz < 60:
                continue
            qx, qy, vx, vy = z["x"] - a["x"], z["y"] - a["y"], dest["x"] - a["x"], dest["y"] - a["y"]
            cos = (qx * vx + qy * vy) / (math.hypot(qx, qy) * math.hypot(vx, vy) or 1)
            if cos < 0.82 or dz - fim < passo * 0.6:
                continue
            nota = cos - dz / 5000
        n_ok += 1
        coss.append((nota, cos if nota < 1.0 else 1.0))
        if nota_m is None or nota > nota_m:
            melhor, nota_m = z, nota
    if detalhe:
        coss.sort(reverse=True)
        clara = len(coss) >= 2 and coss[0][1] >= 0.97 and coss[1][1] < 0.9     # uma só bem na frente, a outra de lado
        return melhor, n_ok == 1 or (nota_m or 0) >= 1.0 or clara, do_bando
    return melhor


def indo_para(c, id_, especie=None):
    """Zona para onde o bicho está indo pelos trechos lidos do jogo: o último trecho termina nela, ou os 2 últimos
    apontam para ela. Bicho em alerta não conta. Devolve a zona (dict) ou None."""
    v = (getattr(c, "_trilhas_animais", {}) or {}).get(str(id_))
    if not v or v.get("alerta"):
        return None
    pernas = [q for q in v.get("pernas") or [] if time.time() - q[0] <= 120]
    if not pernas:
        return None
    alvo = None
    ult = pernas[-1]
    if v.get("fonte") == "simulacao":
        # 06/12 20h33 (usuário: a tocaia do lince falhou, "ele não estava mais vindo"): pela simulação só se vê o
        # rastro (1 ponto a cada ~70 m), sem o destino que o jogo dá para os bichos perto. Vale só com pontos novos
        # seguidos apontando para a MESMA zona e chegando mais perto dela (2; predador, que vagueia: 3).
        precisa = 3 if grupo_de(v.get("especie") or "")[0] in _PREDADORES_SIM else 2
        ult_n = [q for q in (v.get("pernas") or [])[-precisa:] if time.time() - q[0] <= 240]
        if (len(ult_n) < precisa or any(q[1] != ult[1] for q in ult_n)
                or any(ult_n[k + 1][2] > ult_n[k][2] - 20 for k in range(len(ult_n) - 1))):
            return None
        return _zona_por_ponto_copia(c, ult[1], especie)
    if ult[2] <= 60:
        alvo = ult[1]                                  # o trecho termina dentro da zona
    elif len(pernas) >= 2 and ult[1] == pernas[-2][1]:
        alvo = ult[1]                                  # dois trechos seguidos para a mesma zona
    elif len(ult) > 3 and ult[3]:
        alvo = ult[1]                                  # 03/12: só uma zona do bando dele naquela direção
    elif v.get("bando") is not None:
        # 03/12: outro bicho do mesmo bando (censo) andando para a mesma zona confirma
        for k, o in (getattr(c, "_trilhas_animais", {}) or {}).items():
            if k == str(id_) or o.get("bando") != v.get("bando") or o.get("especie") != v.get("especie") or o.get("alerta"):
                continue
            op = [q for q in o.get("pernas") or [] if time.time() - q[0] <= 90]
            if op and op[-1][1] == ult[1]:
                alvo = ult[1]
                break
    if alvo is None:
        return None
    return _zona_por_ponto_copia(c, alvo, especie)


_PREDADORES_SIM = ("lobo", "coiote", "raposa", "urso", "felino", "puma", "lince")


def _zona_por_ponto_copia(c, chave, especie):
    z = _zona_por_ponto(c, chave, especie)
    return dict(z) if z is not None else None


def trajetos_bichos(c, perto, raio_m=1500):
    """02/12 (regra do usuário): o caminho de cada bicho que o jogo mostra indo para uma zona (dele até a zona).
    O seu caminho nunca cruza nem passa perto: espantado, ele demora muito mais para voltar a seguir.
    Lista de (ponto do bicho, zona, id)."""
    out = []
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        return out
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or "comp" not in a or _dist(a, perto) > raio_m:
            continue
        zi = indo_para(c, a.get("id"))
        if zi is not None:
            out.append(({"x": a["x"], "y": a["y"]}, zi, a.get("id")))
    return out


def _indo_txt(c, z, tag):
    """O bicho que o jogo mostra indo para esta zona: {"dist","min_reais","fonte","texto"} ou None."""
    try:
        ac = a_caminho(c, z, tag, min_m=60, max_m=1000)
    except Exception:
        return None
    if not ac:
        return None
    nome = (nome_especie(tag) or "O animal")
    return {"dist": ac["dist"], "min_reais": max(1, round(ac["eta_s"] / 60)), "fonte": ac.get("fonte"),
            "texto": f"{nome} a {ac['dist']} m da zona e indo para ela (chega em ~{max(1, round(ac['eta_s'] / 60))} min)"
                     + ("" if ac.get("fonte") == "jogo" else ", pelo rumo")}


def zona_do_alvo(c, alvo_id, tag):
    """02/12 (usuário: "o app devia ter previsto isso antes de marcar a tocaia aqui"): a zona certa para a tocaia de
    UM animal = para onde o jogo mostra ele indo; se está parado dentro de uma zona dele, essa. Senão None: ainda
    não dá para prever (não marca tocaia em zona qualquer). Devolve (zona, "indo"|"na zona") ou (None, motivo)."""
    vivos = _vivos_tocaia(c)          # 06/12: com a simulação, o alvo é acompanhado na reserva toda
    a = next((x for x in vivos if str(x.get("id")) == str(alvo_id) and isinstance(x.get("x"), (int, float))), None)
    if a is None:
        return None, "fora da leitura do jogo"
    # 08/12 06h50 (usuário: "me mandou fora do horário e para a zona errada; o bando estava em outra. Não entendo por
    # que é tão difícil se já monitoramos o bando em tempo real"): acabou o palpite de "para onde ele vai" (lobo vagueia e
    # troca de destino a toda hora; a zona marcada ficava vazia). Vale ONDE ELE ESTÁ agora: dentro de uma zona dele
    # (até 120 m), essa zona; fora de todas, o próprio lugar do bicho (zona "viva", que o app move junto com ele).
    zs = [z for z in c.zonas() if _mesma(z.get("especie"), tag)]
    perto = min(zs, key=lambda z: _dist(a, z)) if zs else None
    if perto is not None and _dist(a, perto) < 120:
        return perto, "na zona"
    return {"x": a["x"], "y": a["y"], "especie": tag, "tipo": "Bando", "descoberta": True, "vivo": True}, "fora das zonas"


def zona_ref(z):
    """O que se guarda de uma zona na missão/plano: x, y e, na zona viva (o lugar do bicho), a marca "vivo"."""
    d = {"x": z["x"], "y": z["y"]}
    if z.get("vivo"):
        d["vivo"] = True
    return d


def tem_leitura_destino(c, id_):
    v = (getattr(c, "_trilhas_animais", {}) or {}).get(str(id_))
    return bool(v and "comp" in v)


def _movimento(c, id_, alvo):
    """(distância agora em m, velocidade de aproximação em m/s reais) do animal até o alvo, ou None."""
    v = (getattr(c, "_trilhas_animais", {}) or {}).get(str(id_))
    if not v or len(v["pts"]) < 2:
        return None
    (t0, x0, y0), (t1, x1, y1) = v["pts"][0], v["pts"][-1]
    if t1 - t0 < 6:
        return None
    d0 = _dist({"x": x0, "y": y0}, alvo)
    d1 = _dist({"x": x1, "y": y1}, alvo)
    return d1, (d0 - d1) / (t1 - t0)


def previsao_viva(c, z, tag, raio=900):
    """Animal da espécie que o jogo mostra indo para a zona: o mais perto que se aproxima. Devolve
    {"id","dist","vel","eta_s","eta_h"} (eta em segundos reais e em horas do jogo) ou None."""
    melhor = None
    for a in _vivos_da(c, tag):          # 06/12: com a simulação, a reserva toda
        d = _dist(a, z)
        if d > raio:
            continue
        mv = _movimento(c, a.get("id"), z)
        if d >= 40 and tem_leitura_destino(c, a.get("id")):
            # 02/12 (usuário, carneiro a 400 m numa tocaia de "quase nada de espera"): com a leitura do jogo,
            # chegar mais perto de passagem não basta; só conta se o jogo diz que ele vai para ESTA zona
            zi = indo_para(c, a.get("id"), tag)
            if zi is None or _dist(zi, z) > 5:
                continue
        if d < 40:
            eta = 0.0
        elif a.get("fonte") == "simulacao" and d >= 40 and tem_leitura_destino(c, a.get("id")):
            eta = d / VEL_SIM_M_S                  # 06/12: indo para ESTA zona pela simulação (conferido acima)
        elif mv and mv[1] > 0.15:
            eta = d / max(mv[1], 0.3)
        else:
            continue
        if melhor is None or eta < melhor["eta_s"]:
            melhor = {"id": a.get("id"), "dist": round(d), "vel": round(mv[1], 2) if mv else 0, "eta_s": eta,
                      "eta_h": eta / HORA_JOGO_S}
    return melhor


def a_caminho(c, z, tag, min_m=200, max_m=900):
    """02/12 (regra do usuário): animal da espécie a pelo menos 200 m da zona e andando para ela (o jogo mostra).
    O melhor para a tocaia: dá para chegar antes do bando e montar a espera. {"id","dist","vel","eta_h"} ou None."""
    melhor = None
    for a in _vivos_da(c, tag):
        d = _dist(a, z)
        if d < min_m or d > max_m:
            continue
        if tem_leitura_destino(c, a.get("id")):
            # 02/12: o jogo diz para onde ele anda (trechos até a zona): só conta se for ESTA zona
            zi = indo_para(c, a.get("id"), tag)
            if zi is None or _dist(zi, z) > 5:
                continue
            mv = _movimento(c, a.get("id"), z)
            vel = mv[1] if mv and mv[1] >= 0.3 else 0.6      # o bando come andando e para: ~0,6 m/s de média
            if a.get("fonte") == "simulacao":
                vel = VEL_SIM_M_S                            # 06/12: medido na simulação (bicho longe andando)
            eta = d / vel
            if melhor is None or eta < melhor["eta_s"]:
                melhor = {"id": a.get("id"), "dist": round(d), "vel": round(vel, 2), "eta_s": eta, "eta_h": eta / HORA_JOGO_S,
                          "fonte": "jogo", "x": a["x"], "y": a["y"]}
            continue
        mv = _movimento(c, a.get("id"), z)
        if not mv or mv[1] < 0.3:
            continue
        # indo PARA esta zona: o rumo dele aponta para ela (até ~25°), não só "chegando mais perto" de passagem
        v = (getattr(c, "_trilhas_animais", {}) or {}).get(str(a.get("id"))) or {}
        pts = v.get("pts") or []
        if len(pts) >= 2 and pts[-1][0] > pts[0][0]:
            dx, dy = pts[-1][1] - pts[0][1], pts[-1][2] - pts[0][2]
            vel = math.hypot(dx, dy) / 100 / (pts[-1][0] - pts[0][0])
            if vel > 0 and mv[1] / vel < 0.9:
                continue
            # duas zonas no mesmo rumo: vale a que ele mira mais direto (e, empatando, a mais perto)
            def mira(q):
                qx, qy = q["x"] - a["x"], q["y"] - a["y"]
                n = math.hypot(qx, qy) * math.hypot(dx, dy)
                return (qx * dx + qy * dy) / n if n else -1
            minha = mira(z)
            if any(_dist(q, z) > 50 and min_m <= _dist(a, q) <= max_m and
                   (mira(q) > minha + 0.02 or (abs(mira(q) - minha) <= 0.02 and _dist(a, q) < d))
                   for q in _zonas_ro(c) if _mesma(q.get("especie"), tag)):
                continue
        eta = d / max(mv[1], 0.3)
        if melhor is None or eta < melhor["eta_s"]:
            melhor = {"id": a.get("id"), "dist": round(d), "vel": round(mv[1], 2), "eta_s": eta, "eta_h": eta / HORA_JOGO_S,
                      "fonte": "trilha", "x": a["x"], "y": a["y"]}
    return melhor


def pontos_viagem(c, zonas=None):
    """Os lugares para onde o app deixa viajar: agentes, acampamentos e torres descobertos e as barracas do app
    (marcas de tocaia NÃO entram). Com zonas: tira os que ficam a menos de 60 m de alguma zona de animal."""
    out = []
    try:
        for p in c.pois():
            if p.get("categoria") in ("npc", "acampamento", "torre") and p.get("descoberto") and "x" in p:
                out.append({"nome": p.get("nome") or p.get("categoria"), "x": p["x"], "y": p["y"], "z": p.get("z") or 0, "categoria": p["categoria"]})
        for b in c.barracas():
            if not b.get("pendente") and "x" in b:
                ch = b.get("chegada") if isinstance(b.get("chegada"), dict) and (b.get("chegada") or {}).get("z") else None
                if ch:        # 07/12 23h35: chegada exata (onde você ficou de pé): o teleporte vai direto para ela
                    out.append({"nome": b.get("nome") or "Barraca", "x": ch["x"], "y": ch["y"], "z": ch["z"], "barraca": False})
                else:
                    out.append({"nome": b.get("nome") or "Barraca", "x": b["x"], "y": b["y"], "z": b.get("z") or 0, "barraca": True})
    except Exception as e:
        print("pontos de viagem:", e)
    if zonas:
        out = [p for p in out if not any(abs(p["x"] - k["x"]) < 6000 and abs(p["y"] - k["y"]) < 6000
                                         and _dist(p, k) < 60 for k in zonas)]
    return out


def viagem_rapida_para(c, alvo, zona, pos, vp=None, pontos=None):
    """02/12 (pedido do usuário): o ponto de viagem rápida de onde se chega mais rápido a pé ao ponto da tocaia.
    Fica de fora o ponto a menos de 120 m da zona alvo (chegaria em cima do bicho), a menos de 60 m de outra zona,
    ou de onde o vento leva o seu cheiro até a zona. Só vale se poupar caminhada de verdade."""
    pontos = pontos_viagem(c, c.zonas()) if pontos is None else pontos     # já sem os pontos colados em zonas
    andar = _dist(pos, alvo) * 1.15
    melhor = None
    for p in pontos:
        if _dist(p, zona) < 120:
            continue
        if vp is not None and _cheiro_chega(p, zona, vp, alcance=350):
            continue
        m = _dist(p, alvo) * 1.15
        if m + 150 > andar or _dist(p, pos) < 200:      # quase igual a ir a pé, ou o ponto é aqui do lado
            continue
        if melhor is None or m < melhor["metros"]:
            melhor = {**p, "metros": round(m)}
    if melhor:
        melhor["viagem_h"] = horas_a_pe(c, melhor["metros"]) + 0.02     # + o mapa carregar
        melhor["min_reais"] = max(1, round(segundos_a_pe(c, melhor["metros"]) / 60))
    return melhor


def opcoes_tocaia(c):
    """02/12 (pedido do usuário): quais espécies dá para fazer tocaia AGORA (sair já e esperar até ~10 min reais no
    ponto) e quais só mais tarde (com a hora de sair). Conta rápida, sem a visão do ponto: o plano completo, com
    todas as regras, é feito quando você escolhe a espécie."""
    pos = (c.estado or {}).get("pos")
    h = (c.estado or {}).get("hora")
    if not isinstance(pos, dict) or not isinstance(h, (int, float)):
        return []
    todas = c.zonas()
    cansadas = c.zonas_cansadas()
    por_esp = {}
    for z in todas:
        t = z.get("especie")
        if not t or re.search(r"Bird|Rabbit|Hare", t):
            continue
        if any(math.hypot(z["x"] - k["x"], z["y"] - k["y"]) / 100 < 50 for k in cansadas):
            continue
        por_esp.setdefault(t, []).append(z)
    dez_min = 600 / HORA_JOGO_S                       # 10 minutos reais em horas do jogo
    pontos = pontos_viagem(c, todas)
    vp = _vento_para(c)
    out = []
    for tag, zs in por_esp.items():
        bandos = bandos_vistos(c, tag, zs)
        vivos_esp = _vivos_da(c, tag)
        melhor = None
        for z in zs:
            viagem = horas_a_pe(c, _dist(pos, z) * 1.15)
            vr = viagem_rapida_para(c, z, z, pos, vp, pontos)
            if vr and vr["viagem_h"] < viagem:
                viagem = vr["viagem_h"]
            else:
                vr = None
            if viagem > 1.2:                          # mais de ~18 min reais a pé: fica de fora da lista rápida
                continue
            ac = a_caminho(c, z, tag)
            ocupada = any(_dist(g, z) < 120 for g in bandos) or na_zona(c, tag, z, vivos=vivos_esp)
            nivel = 3
            if ac and ac["eta_h"] >= viagem + 0.25:
                fonte, bando_h, nivel = f"bando a caminho ({ac['dist']} m da zona), você chega antes", ac["eta_h"], 0
            elif ac:
                fonte, bando_h, nivel = f"bando a caminho ({ac['dist']} m da zona), chega antes de você", ac["eta_h"], 1
            elif ocupada:
                fonte, bando_h, nivel = "bando na zona agora", 0.0, 2
            else:
                vivo = previsao_viva(c, z, tag)
                if vivo:
                    fonte, bando_h, nivel = "bando a caminho", vivo["eta_h"], 1
                else:
                    # 02/12: o horário vale na hora em que você CHEGA (às 16h59 a janela das 15–17h ainda "está
                    # no horário", mas quem chega às 17h15 encontra a zona vazia até o dia seguinte)
                    fc = _falta(z, (h + viagem + 0.25) % 24)
                    if fc is None:
                        continue
                    f = viagem + 0.25 + fc
                    parado_longe = any(_dist(g, z) < 900 for g in bandos)
                    fonte, bando_h = ("horário (bando visto parado em outro lugar)" if parado_longe else "horário"), f
                    nivel = 4 if parado_longe else 3
                    if parado_longe:
                        bando_h += 0.5                # menos certeza: empurra para depois
            chegada = viagem + 0.25
            espera = max(0.0, bando_h - chegada)      # saindo agora, quanto espera no ponto
            sair_em = max(0.0, espera - dez_min)      # saindo mais tarde, a espera fica em até 10 min
            perto = _dist(pos, z) <= LEITURA_M
            # 02/12: dentro dos 750 m (o jogo mostra os animais) vem antes; bando visto antes do horário
            # 02/12 (regra do usuário): bando a caminho e você chegando antes > bando a caminho > bando na zona > horário
            nota = (round(sair_em, 1), nivel, 0 if perto else 1, chegada + max(0.0, espera - sair_em))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, z, fonte, sair_em, chegada, espera, vr, nivel)
        if not melhor:
            continue
        nota, z, fonte, sair_em, chegada, espera, vr, nivel = melhor
        # 02/12 (regra do usuário): a tocaia é decidida pelo que o JOGO diz que o bicho vai fazer. Só pelo horário
        # (nenhum bicho à vista na zona ou indo para ela) não entra em "Dá para fazer agora": vai para a lista
        # "Só pelo horário", sem prometer espera curta.
        so_horario = nivel >= 3
        out.append({"especie": tag, "nome": nome_especie(tag), "agora": sair_em <= 0.01 and not so_horario,
                    "so_horario": so_horario, "fonte": fonte,
                    "zona": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")), "zx": z["x"], "zy": z["y"],
                    "perto": _dist(pos, z) <= LEITURA_M, "dist": round(_dist(pos, z)), "nivel": nivel,
                    "min_ate_bando": round((chegada + max(0.0, espera - sair_em)) * HORA_JOGO_S / 60) if sair_em <= 0.01 else None,
                    "sair": _hora_txt((h + sair_em) % 24) if sair_em > 0.01 else "agora",
                    "sair_h": round((h + sair_em) % 24, 2), "ordem": sair_em + (chegada + espera) / 100,
                    "viagem": ({"nome": vr["nome"], "x": vr["x"], "y": vr["y"], "z": vr["z"], "min_reais": vr["min_reais"]}
                               if vr else None)})
    out.sort(key=lambda o: (not o["agora"], o["nivel"], not o["perto"], o["ordem"]))
    return out


LEITURA_M = 750          # o jogo só mostra animais até ~750 m de você


def _vivos_da(c, tag):
    vivos = _vivos_tocaia(c)          # 06/12: com a simulação, a reserva toda (lista por espécie guardada)
    cache = c.__dict__.get("_vivos_da")
    if not cache or cache[0] is not vivos:
        cache = (vivos, {})
        c.__dict__["_vivos_da"] = cache
    r = cache[1].get(tag)
    if r is None:
        r = cache[1][tag] = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), tag)]
    return r


def bichos_por_zona(c, tag, zonas_esp, vivos=None, raio=120):
    """09/12 (usuário: "quando as zonas são perto uma da outra, o app lê que o mesmo bando está nas duas"; no jogo:
    197 zonas com selo verde, 62 pares de zonas do MESMO bando acesas juntas e 17 pares de bandos diferentes, a 25–340 m
    uma da outra): cada bando conta numa zona só. Bando = o do censo do save (sem censo: bichos juntos a até
    GRUPO_LIGA_M); um bando espalhado em grupos longe um do outro conta em uma zona por grupo. A zona do grupo: entre
    as zonas da espécie com algum bicho dele a até `raio` m do centro, a do PRÓPRIO bando (quando o app já sabe qual é),
    a com mais bichos dele dentro e, empatando, a mais perto do meio do grupo. Conta os bichos do grupo a até `raio` m
    dessa zona (quem já saiu dela não conta, como antes). Devolve {índice em zonas_esp: [bichos]}."""
    vivos = _vivos_da(c, tag) if vivos is None else vivos
    if not zonas_esp or not vivos:
        return {}
    cache = c.__dict__.get("_bichos_por_zona")     # guarda as próprias listas (comparadas com "is"), não o id delas
    if cache and cache[0] is vivos and cache[1] is zonas_esp and cache[2] == (tag, raio, len(vivos), len(zonas_esp)):
        return cache[3]
    tabela = ((c.dados or {}).get("bando_zonas") or {}).get(c.nivel() or "") or {}
    try:
        censo = (c.pop_aqui() or {}).get("animais") or {}
    except Exception:
        censo = {}
    por_bando = {}
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)):
            continue
        id_ = a.get("id")
        info = censo.get(int(id_)) if str(id_).lstrip("-").isdigit() else None
        b = _chave_bando(info) if info and info.get("bando") is not None else None
        por_bando.setdefault(b, []).append(a)
    out = {}
    for b, lst in por_bando.items():
        g = _g_aprendido(tabela.get(b)) if b is not None else None
        for grupo in grupos_de_pontos([(a["x"], a["y"], a) for a in lst]):
            membros = grupo["itens"]
            dentro = {}
            for i, z in enumerate(zonas_esp):
                k = [a for a in membros if _dist(a, z) < raio]
                if k:
                    dentro[i] = k
            if not dentro:
                continue
            proprias = [i for i in dentro if g is not None and str(zonas_esp[i].get("bando_jogo")) == g]
            meio = {"x": _mediana([a["x"] for a in membros]), "y": _mediana([a["y"] for a in membros])}
            i = max(proprias or list(dentro), key=lambda i: (len(dentro[i]), -_dist(meio, zonas_esp[i])))
            out.setdefault(i, []).extend(dentro[i])
    c.__dict__["_bichos_por_zona"] = (vivos, zonas_esp, (tag, raio, len(vivos), len(zonas_esp)), out)
    return out


def na_zona(c, tag, z, raio=120, vivos=None):
    """02/12: quantos animais da espécie estão agora na zona. 09/12: cada bando conta numa zona só (bichos_por_zona),
    entre as zonas da espécie no mapa (descobertas ou não)."""
    vivos = _vivos_da(c, tag) if vivos is None else vivos
    zs = _zonas_da_especie(c, tag)
    if not any(x is z or (x.get("x") == z.get("x") and x.get("y") == z.get("y")) for x in zs):
        zs = zs + [z]
    i = next(i for i, x in enumerate(zs) if x is z or (x.get("x") == z.get("x") and x.get("y") == z.get("y")))
    return len(bichos_por_zona(c, tag, zs, vivos=vivos, raio=raio).get(i, []))


def _zonas_da_especie(c, tag):
    """As zonas da espécie no mapa (lista guardada enquanto as zonas não mudam)."""
    try:
        todas = c.zonas_ro()
    except Exception:
        todas = []
    cache = c.__dict__.get("_zonas_da_especie")
    if not cache or cache[0] is not todas:
        cache = (todas, {})
        c.__dict__["_zonas_da_especie"] = cache
    r = cache[1].get(tag)
    if r is None:
        r = cache[1][tag] = [z for z in todas if _mesma(z.get("especie"), tag)]
    return r


def bandos_vistos(c, tag, zonas_esp):
    """Animais da espécie que o jogo mostra agora, juntos em bandos (até 150 m um do outro): o meio de cada bando,
    quantos são e a zona da espécie mais perto dele."""
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        return []
    pts = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), tag)]
    grupos = []
    for a in pts:
        g = next((g for g in grupos if _dist(g, a) < 150), None)
        if g:
            g["n"] += 1
            g["x"] += (a["x"] - g["x"]) / g["n"]
            g["y"] += (a["y"] - g["y"]) / g["n"]
        else:
            grupos.append({"x": a["x"], "y": a["y"], "n": 1})
    for g in grupos:
        g["zona_perto"] = min(zonas_esp, key=lambda z: _dist(z, g), default=None)
    return grupos


def _min_reais(h_jogo):
    m = h_jogo * HORA_JOGO_S / 60
    return "menos de 1 min" if m < 1 else f"~{round(m)} min"


def _texto_previsao(c, z, tag, ja, falta, viagem_h):
    """Quanto você espera no ponto e de onde vem a previsão (para a janela da tocaia)."""
    try:
        n = na_zona(c, tag, z)
        g = {"n": n} if n else next((g for g in bandos_vistos(c, tag, [z]) if _dist(g, z) < 120), None)
    except Exception:
        g = None
    if g:
        return f"nenhuma: o bando está lá agora ({g['n']} {'animal' if g['n'] == 1 else 'animais'}); chegue devagar e contra o vento"
    vivo = previsao_viva(c, z, tag)
    if vivo:
        espera = max(0.0, vivo["eta_h"] - viagem_h)
        if vivo["eta_h"] < viagem_h:
            return (f"um animal da espécie já está indo para a zona e chega antes de você (em {_min_reais(vivo['eta_h'])} reais): "
                    "chegue devagar, ele pode estar lá")
        return f"{_min_reais(espera)} reais (tem um animal vindo agora, a {vivo['dist']} m da zona)"
    espera = max(0.0, falta - viagem_h) if ja else 0.25
    fonte = "pelos horários que você já viu" if z.get("horas") else "pelo horário padrão desse tipo de zona"
    # 02/12 (usuário): sem bicho na zona nem indo para ela, o app não sabe a espera; não promete "quase nenhuma"
    quanto = "no horário da zona" if espera * HORA_JOGO_S < 60 else f"horário daqui a {_min_reais(espera)} reais"
    return f"sem previsão do jogo (nenhum bicho à vista na zona ou indo para ela; {quanto}, {fonte})"


# ------------------------------------------------------------------ 02/12: Earl responde com os dados do jogo
TIPOS_PERGUNTA = (("Drinking", ("bebe", "bebida", "beber", "bebedouro", "agua", "água")),
                  ("Eating", ("come", "comer", "comida", "aliment", "pasto", "pastar")),
                  ("Sleeping", ("dorm", "descans", "cama", "repous")),
                  ("Roaming", ("circul", "passagem", "passa ")))


def _sem_acento(t):
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(ch) != "Mn")


# como as pessoas chamam os bichos (fala solta): palavra dita -> pedaço da tag do jogo
APELIDOS = {"puma": "Cougar", "leao da montanha": "Cougar", "onca": "Cougar", "cervo": "Deer", "veado": "Deer",
            "corca": "Deer", "alce": "Elk", "uapiti": "Elk", "urso": "Bear", "javali": "Boar", "porco": "Boar",
            "lobo": "Wolf", "coiote": "Coyote", "raposa": "Fox", "lince": "Bobcat", "gato do mato": "Bobcat",
            "carneiro": "Sheep", "bode": "Goat", "bisao": "Bison", "bufalo": "Bison", "antilope": "Pronghorn",
            "peru": "Turkey", "pato": "Duck", "ganso": "Goose", "pomba": "Dove", "faisao": "Pheasant",
            "coelho": "Rabbit", "lebre": "Rabbit", "javelina": "Javelina", "caititu": "Javelina"}


def _especie_na_pergunta(c, t):
    """A espécie citada na pergunta (entre as da reserva): pelo nome do jogo, por uma palavra dele ou pelo apelido
    ("veado", "puma", "urso"). Empate (ex.: dois veados): a que tem zona mais perto de você."""
    nomes = {}
    for z in c.zonas():
        tg = z.get("especie")
        if tg and tg not in nomes:
            nomes[tg] = _sem_acento(nome_especie(tg) or "")
    pos = (c.estado or {}).get("pos")
    perto = {}
    if isinstance(pos, dict):
        for z in c.zonas():
            tg = z.get("especie")
            d = _dist(pos, z)
            if tg and d < perto.get(tg, 1e9):
                perto[tg] = d
    melhor = None
    for tg, n in nomes.items():
        if not n:
            continue
        if n in t:
            pts = len(n) + 100
        else:
            ps = [w for w in n.replace("-", " ").split() if len(w) >= 4 and w not in ("das", "dos", "montanhas", "rochosas", "planicies")]
            pts = sum(len(w) for w in ps if re.search(r"\b" + re.escape(w), t))
            for ap, pedaco in APELIDOS.items():
                if re.search(r"\b" + ap, t) and pedaco.lower() in tg.lower():
                    pts = max(pts, len(ap) + 1)
        if pts:
            chave = (pts, -perto.get(tg, 1e9))
            if melhor is None or chave > melhor[0]:
                melhor = (chave, tg)
    return melhor[1] if melhor else None


NAO_CONTO = ("Onde os bichos estão agora é com você e o binóculo, parceiro: assim tem graça. "
             "Me pergunte de zona, horário, vento, arma ou espreita.")


def earl_responder(c, texto):
    """Resposta do Earl (fala solta, sem frase pronta): a zona da espécie mais perto de você (ou a zona onde você
    está), o horário de costume do bando, o vento, a arma certa e a tocaia. 03/12 (usuário: o app não ajuda mais na
    caçada, pela imersão): o Earl NÃO conta onde estão os bichos agora, quem está indo para a zona nem de que lado
    vem: isso é com o binóculo. None = assunto que o app não sabe (fica a dica pronta)."""
    t = _sem_acento(texto)
    pos = (c.estado or {}).get("pos")
    if not c.em_reserva() or not isinstance(pos, dict):
        return None
    tag = _especie_na_pergunta(c, t)
    tipo = next((k for k, ps in TIPOS_PERGUNTA if any(p in t for p in ps)), None)
    pede_tempo = bool(re.search(r"quanto (tempo|falta)|falta quanto|quando|que horas?|demora|vai (chegar|vir|aparecer)|chega|aparece", t))
    pede_lado = bool(re.search(r"de onde|vem de|vindo de|que lado|qual lado|direcao|por onde", t))
    pede_onde = bool(re.search(r"\bonde\b|acho|encontr|fica|achar|cade", t)) and not pede_lado
    pede_vento = "vento" in t
    pede_arma = bool(re.search(r"calibre|municao|arma|bala|rifle|espingarda|arco|serve|derruba", t))
    aqui = bool(re.search(r"\b(aqui|nessa zona|nesta zona|essa zona|esta zona|onde (eu )?(estou|to|t[oô])|que (eu )?(estou|to)|daqui)\b", t))
    if not tag and not tipo and re.search(r"(bicho|animal|animais|caca)\b.*\b(perto|aqui|em volta|redor)|tem (algum )?(bicho|animal)|o que tem", t):
        return NAO_CONTO
    if tag and pede_arma:
        return _arma_para(c, tag)
    if tag and re.search(r"\b(emboscad|tocai)", t):
        return _resumo_emboscada(c, tag)
    if aqui and not tipo:
        # "nessa zona que estou": a zona mais perto de você (da espécie, se disse qual)
        zs_aqui = [z for z in c.zonas() if (not tag or _mesma(z.get("especie"), tag)) and _dist(pos, z) < 300]
        if zs_aqui:
            za = min(zs_aqui, key=lambda q: _dist(pos, q))
            tipo = za.get("tipo")
            tag = tag or za.get("especie")
    if not tag and not tipo:
        if pede_vento:
            vp = _vento_para(c)
            if vp is None:
                return None
            return (f"O vento agora sopra para o {_rumo_nome((vp + 90) % 360)}. Chegue nos bichos andando contra ele, "
                    f"vindo do {_rumo_nome((vp + 90) % 360)}: assim o seu cheiro fica para trás.")
        return None
    zs = [z for z in c.zonas() if (not tag or _mesma(z.get("especie"), tag)) and (not tipo or z.get("tipo") == tipo)]
    nome = (nome_especie(tag) if tag else "bicho") or "bicho"
    tipo_nome = (NOME_ZONA_TIPO.get(tipo, tipo) or "").lower() if tipo else None
    if not zs:
        return (f"Aqui nesta reserva eu não conheço zona de {tipo_nome or 'nenhum tipo'} de {nome.lower()}."
                if tag else None)
    z = min(zs, key=lambda q: _dist(pos, q))
    h = (c.estado or {}).get("hora")
    nada_especifico = not (pede_tempo or pede_lado or pede_onde or pede_vento)
    linhas = []
    tz = tipo_nome or (NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")) or "").lower()
    dz = _dist(pos, z)
    if aqui and dz < 120:
        linhas.append(f"Você está na zona de {tz} de {nome.lower()}.")
    else:
        linhas.append(f"A zona de {tz} de {nome.lower()} mais perto fica a {round(dz)} m, para o {_rumo_nome(_rumo_bussola(pos, z))}.")
    if pede_lado:
        linhas.append("De que lado ele vem quem diz é o binóculo e o rastro. Eu conto o horário de costume e o vento.")
    if isinstance(h, (int, float)) and (pede_tempo or pede_onde or nada_especifico):
        f = _falta(z, h)
        fx = ", ".join(horario_zona(c, z)[:2])
        fonte = "pelo que você já viu" if z.get("horas") else "pelo costume desse tipo de zona"
        if f is not None and f < 0.5:
            linhas.append(f"Pelo horário, ele está lá agora ({fx}, {fonte}).")
        elif f is not None:
            linhas.append(f"Pelo horário ({fx}, {fonte}), ele volta lá em {_min_reais(f)} reais, às {_hora_txt((h + f) % 24)}.")
    vp = _vento_para(c)
    if vp is not None and (pede_vento or nada_especifico):
        linhas.append(f"O vento sopra para o {_rumo_nome((vp + 90) % 360)}: espere do lado {_rumo_nome((vp + 90) % 360)} da zona.")
    return " ".join(linhas)


def _arma_para(c, tag):
    try:
        q = equipamento_emboscada(c, tag, 100)
    except Exception as e:
        print("Earl arma:", e)
        q = None
    nome = (nome_especie(tag) or "esse bicho").lower()
    if not q or not q.get("armas"):
        return f"Das suas armas eu não achei uma que sirva bem para {nome}. Veja o Diário, em Montar a caçada."
    a = q["armas"][0]
    txt = f"Para {nome} a 100 m a melhor das suas é a {a['nome']} com {a['municao']} ({a['texto']})."
    m = q.get("na_mochila")
    if m and m["nome"] != a["nome"]:
        txt += f" Na mochila você está com a {m['nome']}: {m['texto']}."
    elif m:
        txt += " Ela já está na mochila." + ("" if a.get("municao_montada") else " Monte essa munição.")
    return txt


def _resumo_emboscada(c, tag):
    try:
        pl = emboscada(c, tag)
    except Exception as e:
        print("Earl espreita:", e)
        return None
    if not pl.get("ok"):
        return (pl.get("erro") or "Não achei como montar essa espreita agora.")
    z, e = pl["zona"], pl["espera"]
    onde = f"na {e['estrutura'].lower()}" if e.get("estrutura") else f"a {e['dist_zona']} m da zona"
    vr = pl.get("viagem_rapida")
    if vr:
        sair = "agora" if vr.get("ja") else f"às {vr['sair']}"
        ida = f"Faça viagem rápida até {vr['nome']} e de lá ande {vr['metros']} m. "
    else:
        sair = "agora" if pl.get("ja") else f"às {pl['sair']}"
        ida = f"Caminhada de {pl['metros']} m. "
    return (f"Para {pl['especie_nome'].lower()}: zona de {(z.get('tipo_nome') or '').lower()}, espere {onde}, "
            f"saia {sair} e chegue até {pl['chegada']}. " + ida +
            "Abra a Espreita no app para usar o plano e ver a rota.")


def primeiro_nome(c):
    """Primeiro nome do caçador do save (PlayerState do jogo, ex.: "Fulano_Silva" -> "Fulano")."""
    n = str((c.dados or {}).get("jogador") or "").strip()
    n = re.split(r"[_\s.\-]+", n)[0] if n else ""
    return n[:1].upper() + n[1:] if n else ""


def _angulo_entre(p, z, o):
    """Ângulo (graus, 0–180) em z entre a direção de p e a de o."""
    a1 = math.atan2(p["y"] - z["y"], p["x"] - z["x"])
    a2 = math.atan2(o["y"] - z["y"], o["x"] - z["x"])
    return abs((math.degrees(a1 - a2) + 540) % 360 - 180)


def _cruza_cheiro(p, o, z, vp):
    """O caminho do bando (de o até z) passa por onde o vento leva o cheiro de quem está em p?"""
    if vp is None:
        return False
    for k in range(0, 11):
        q = {"x": o["x"] + (z["x"] - o["x"]) * k / 10, "y": o["y"] + (z["y"] - o["y"]) * k / 10}
        if _cheiro_chega(p, q, vp, alcance=300):
            return True
    return False


def _de_onde_vem(c, z, tag, todas, hora_chegada):
    """02/12: de onde o bando chega à zona alvo. 1º) animais da espécie que o jogo mostra perto (até 900 m da zona):
    o meio deles; 2º) a zona do mesmo bando (mesmo grupo do jogo) onde ele costuma estar logo antes da hora de
    chegada (horários vistos por você ou o padrão do tipo de zona); empate: a mais perto. None se não der."""
    # 06/12: com o bando acompanhado (à vista ou pela simulação), de onde ele vem = onde ele está agora
    try:
        membros, meio = _bando_da_tocaia(c, z, tag)
    except Exception:
        meio = None
    if meio and 60 < _dist(meio, z) < 3000 and z.get("bando_jogo") is not None:
        fonte_t = "pela simulação do jogo" if meio["fonte"] == "simulacao" else "à vista"
        return {"x": meio["x"], "y": meio["y"], "fonte": "animais",
                "texto": f"o bando ({meio['n']} {'animal' if meio['n'] == 1 else 'animais'}) está a {round(_dist(meio, z))} m da zona agora, {fonte_t}"}
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        vivos = []
    perto = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), tag)
             and 60 < _dist(a, z) < 900]
    if perto:
        x = sum(a["x"] for a in perto) / len(perto)
        y = sum(a["y"] for a in perto) / len(perto)
        n = len(perto)
        return {"x": x, "y": y, "fonte": "animais",
                "texto": f"{n} {'animal' if n == 1 else 'animais'} da espécie a {round(_dist({'x': x, 'y': y}, z))} m da zona agora"}
    g = z.get("grupo")
    if g is None:
        return None
    irmas = [o for o in todas if o.get("grupo") == g and 30 < _dist(o, z) < 1500]   # longe demais não é "a parada de antes"
    melhor = None
    for o in irmas:
        if o.get("tipo") == z.get("tipo") and not o.get("horas"):
            continue        # outra zona do mesmo tipo, sem horário visto: no padrão teria a mesma hora da alvo
        hs = horas_da_zona(o)
        hs = [x for x in hs if isinstance(x, (int, float))]
        if not hs:
            continue
        antes = min(((hora_chegada - x) % 24 for x in hs if (hora_chegada - x) % 24 > 0), default=None)
        if antes is None or antes > 8:
            continue
        chave = (round(antes), _dist(o, z))
        if melhor is None or chave < melhor[0]:
            melhor = (chave, o)
    if not melhor:
        return None
    o = melhor[1]
    nome = (NOME_ZONA_TIPO.get(o.get("tipo"), o.get("tipo")) or "outra zona").lower()
    return {"x": o["x"], "y": o["y"], "fonte": "horario", "texto": f"da zona de {nome} do mesmo bando, a {round(_dist(o, z))} m"}


def equipamento_emboscada(c, tag, dist_tiro):
    """Armas, munição, chamadores e licença para a tocaia: o que está na mochila serve? Qual das suas armas é
    melhor para a espécie à distância do tiro (energia)? Sugere a troca quando a da mochila não serve ou é fraca."""
    dados = _dados_jogo(c)
    if not dados:
        return None
    lic_mod, todas = c.licencas()
    k = extras.kit_especie(dados, c.tabela_calibres(), c.equipamento(), c._lida_mochila(pedir=False), tag, nome_especie, lic_mod, todas)
    if not k:
        return None
    por_id = {i.get("id"): i for i in dados.get("itens") or []}
    cal_de = lambda mid: next((t for t in (por_id.get(mid) or {}).get("compat") or [] if t.startswith("Inventory.Ammo")), None)
    ordem = {"boa": 0, "fraca": 1, "ineficaz": 2}
    mao = arma_na_mao(c)                   # 02/12: a arma que está na sua mão agora (se o mod souber)
    armas = []
    for a in k["armas"]:
        if not a.get("tem"):
            continue
        mun = next((m for m in a["municoes"] if m.get("atual")), None) or next((m for m in a["municoes"] if m.get("tem")), None)
        if not mun:
            continue
        nota = balistica.avaliar(cal_de(mun["id"]), dist_tiro, tag, True)
        if not nota:
            continue
        armas.append({"nome": a["nome"], "na_mochila": a.get("slot") is not None, "indicada": a.get("indicada"),
                      "municao": mun["nome"], "municao_montada": bool(mun.get("atual")), "nivel": nota["nivel"],
                      "texto": nota["texto"], "energia": nota.get("energia"),
                      "na_mao": bool(mao) and str((por_id.get(a.get("id")) or {}).get("item") or a.get("item") or "").endswith(":" + mao)})
    armas.sort(key=lambda x: (ordem[x["nivel"]], not x["indicada"], not x["na_mochila"], -(x["energia"] or 0)))
    na_mochila = [a for a in armas if a["na_mochila"]]
    melhor = armas[0] if armas else None
    melhor_mochila = na_mochila[0] if na_mochila else None
    troca = None
    if melhor and (not melhor_mochila or ordem[melhor_mochila["nivel"]] > ordem[melhor["nivel"]]):
        troca = melhor
    # mochila: arma das suas (que não serve aqui) também conta como "fora" para o aviso
    mochila_nao_serve = [x["nome"] for x in armas_mochila(c) if not any(a["nome"] == x["nome"] for a in na_mochila)]
    atrair = [{"nome": o["nome"], "papel": o["papel"], "na_mochila": o.get("slot") is not None}
              for o in k.get("objetos") or [] if o.get("tem")][:3]
    lic = k.get("licenca") or {}
    falta_lic = bool(lic) and not lic.get("ilimitada") and (not lic.get("tem") or lic.get("restam") == 0)
    return {"dist_tiro": round(dist_tiro), "armas": armas[:4], "na_mochila": melhor_mochila, "troca": troca,
            "mochila_nao_serve": mochila_nao_serve, "atrair": atrair, "comprar_armas": not armas,
            "licenca": {"falta": falta_lic, "restam": lic.get("restam"), "preco": lic.get("preco"),
                        "comprar_aqui": lic.get("comprar_aqui")} if lic else None}


def atualizar_emboscada(c):
    """O plano em uso acompanha você: andou mais de 60 m (ou o vento girou 25°+) desde o último cálculo, refaz a rota
    e a hora de sair a partir de onde você está (zona e ponto de espera ficam)."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not isinstance(pos, dict) or not c.em_reserva():
        return False
    refazer = e.pop("refazer", False)
    if e.get("espreita"):
        refazer = False                   # 06/12: na espreita o ponto final (estrutura) é fixo
        pc = e.get("ponto_chegada")
        if isinstance(pc, dict) and _dist(pos, pc) > 400:
            return False                  # 06/12 23h33: ainda longe da chegada (vai por teleporte): o plano não muda
    if refazer and time.time() - e.get("calc_em", 0) < 4:
        e["refazer"] = True
        refazer = False
    if not refazer and _dist(pos, e["espera"]) < 15:
        return False                      # chegou: a rota acabou
    vp = _vento_para(c)
    fora = min((_dist_segmento(pos, e["rota"][k], e["rota"][k + 1]) for k in range(len(e["rota"]) - 1)), default=0)
    mudou_pos = _dist(pos, e.get("origem") or pos) > 25 or fora > 30
    mudou_vento = vp is not None and e.get("vento_para") is not None and abs((vp - e["vento_para"] + 540) % 360 - 180) >= 25
    if not (mudou_pos or mudou_vento or refazer) or time.time() - e.get("calc_em", 0) < 4:
        return False
    if refazer and (e.get("missao") or _dist(pos, e["espera"]) < 300):
        # 02/12 (usuário: "mudou bem na hora do tiro"): o ponto é sugestão e fica parado. Só melhora (com o relevo e
        # a visão medidos) enquanto você ainda está longe; perto dele ou em missão do Earl, não muda mais.
        refazer = False
        if not (mudou_pos or mudou_vento):
            return False
    if refazer:
        # 02/12: chegou o relevo/visada medidos no jogo: escolhe de novo o ponto de espera (a zona fica). Se ele
        # mudou, avisa (a foto do usuário: ponto no pinheiral escuro, sem ver a zona)
        pl = emboscada(c, e["especie"], zona_escolhida=e["zona"])
        if pl.get("ok"):
            mudou = _dist(pl["espera"], e["espera"]) > 15
            e.update(espera=pl["espera"])
            if mudou:
                c._emb_jogo_em = 0
                for k in ("no_ponto_desde", "avisou_demora"):
                    e.pop(k, None)
                if hasattr(c, "avisar"):
                    try:
                        c.avisar(f"O jogo mostrou que o ponto de espera não dava visão ou subida boa. Novo ponto a "
                                 f"{round(_dist(pos, pl['espera']))} metros de você, visão {pl['espera']['visao']['texto']}.",
                                 titulo="Ponto da espreita mudou", sub=e.get("especie_nome"), icone="trilha", card=False)
                    except Exception as e_:
                        print("aviso do ponto:", e_)
    else:
        pl = emboscada(c, e["especie"], fixo={"zona": e["zona"], "espera": e["espera"]})
    e["calc_em"] = time.time()
    if not pl.get("ok"):
        return False
    e.update(vem_de=pl.get("vem_de"))
    e.update(viagem=(pl.get("viagem_rapida") or {}).get("nome"))
    e.update(rota=pl["rota"], sair=pl.get("sair_usar") or pl["sair"], chegada=pl["chegada"], origem=pl["origem"], vento_para=pl["vento_para"],
             metros=pl["metros"], passos=pl["passos"])
    return True


def vigiar_vento_emboscada(c):
    """94: com uma tocaia ativa e você perto do ponto de espera, avisa quando o vento virar e levar o seu cheiro
    para a zona. Devolve o texto do aviso (uma vez por virada) ou None."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not isinstance(pos, dict):
        return None
    if time.time() - e.get("criada", 0) > 3 * 3600:
        encerrar_tocaia(c, "expirou")
        return None
    if _dist(pos, e["espera"]) > 60:
        return None
    vp = _vento_para(c)
    if vp is None:
        return None
    ruim = _cheiro_chega(pos, e["zona"], vp, alcance=max(400, _dist(pos, e["zona"]) + 50))
    if ruim and not e.get("avisado"):
        e["avisado"] = True
        novo = _ponto(e["zona"]["x"], e["zona"]["y"], vp, _dist(e["espera"], e["zona"]))
        e["novo_ponto"] = novo
        return (f"O vento virou: agora ele leva o seu cheiro para a zona de {e['zona'].get('tipo_nome') or ''}. "
                f"Mude para o lado {_rumo_nome(_rumo_bussola(e['zona'], novo))} da zona, a uns {round(_dist(e['espera'], e['zona']))} m.")
    if not ruim and e.get("avisado"):
        e["avisado"] = False
    return None


def _sem_abatidos(c, vivos):
    """02/12 22h26 (usuário: abateu a raposa e a voz seguiu falando da posição dela): o mod lista também o bicho
    morto (a carcaça continua sendo um animal do jogo). Para a voz, quem você já abateu não conta mais.
    08/12 21h18 (usuário: "o bando mostra os lobos à minha direita, mas estão bem à minha frente"): o mod também lista
    os bichos que morreram sozinhos (velhice, predador: comportamento "Dead"). Cinco lobos mortos de velho puxavam o
    bando para o lado; o único vivo estava à frente. Morto não conta, abatido por você ou não."""
    mortos = {str(x.get("id")) for x in ((getattr(c, "dados", None) or {}).get("abates") or [])[-60:]}
    return [a for a in vivos if str(a.get("id")) not in mortos and a.get("comp") != "Dead"]


def _frase_vento(c, pos, e):
    """Sua posição em relação ao vento e à zona da tocaia (para o resumo falado)."""
    vp = _vento_para(c)
    if vp is None:
        return None
    z = e["zona"]
    if _cheiro_chega(pos, z, vp, alcance=max(400, _dist(pos, z) + 50)):
        novo = _ponto(z["x"], z["y"], vp, max(60, _dist(e.get("espera") or pos, z)))
        return (f"Cuidado: o vento está levando o seu cheiro para a zona. Fique do lado {_rumo_nome(_rumo_bussola(z, novo))} "
                "da zona.")
    rumo_zona = math.degrees(math.atan2(z["y"] - pos["y"], z["x"] - pos["x"]))
    contra = abs((vp - rumo_zona + 540) % 360 - 180) >= 135      # o vento vem da zona para você
    return ("Vento a favor: ele vem da zona para você, o seu cheiro não chega lá." if contra
            else "Vento de lado: o seu cheiro não chega à zona.")


def _frase_bicho_tocaia(c, e, vivos):
    """Só o que o usuário pediu (03/12): se o alvo (ou o bando) ainda está indo para a zona, se já está nela, ou se
    algo o assustou. Sem distância, lado nem tempo."""
    z, tag = e["zona"], e.get("especie")
    esp = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), tag)]
    m = next((m for m in (c.dados or {}).get("missoes") or [] if m.get("id") == e.get("missao")), None) if e.get("missao") else None
    aid = str(((m or {}).get("cond") or {}).get("alvo_id") or "")

    def susto(a):
        v = (getattr(c, "_trilhas_animais", {}) or {}).get(str(a.get("id"))) or {}
        return bool(a.get("alerta") or v.get("alerta")) or (a.get("comp") or v.get("comp")) == "Running"

    def indo(a):
        if not tem_leitura_destino(c, a.get("id")):
            return None
        zi = indo_para(c, a.get("id"), tag)
        return zi is not None and _dist(zi, z) < 5

    if aid:
        quem = "O veterano" if (m or {}).get("urgente") else "O alvo"
        a = next((x for x in esp if str(x.get("id")) == aid), None)
        if a is None:
            return f"{quem} está fora da leitura do jogo."
        if susto(a):
            return f"Algo assustou {quem.lower()}."
        if _dist(a, z) < 120:
            return f"{quem} já está na zona."
        r = indo(a)
        if r:
            return f"{quem} ainda está indo para a zona."
        if r is False:
            return f"{quem} não está mais indo para a zona."
        return f"{quem} ainda não está indo para a zona."
    perto = [a for a in esp if _dist(a, z) < 900]
    if e.get("espreita"):
        # 06/12 23h32 (usuário: "o aviso diz sempre que não tem nenhum animal indo até a zona"): na espreita o bicho
        # já estava NA zona; o que importa é se ainda está lá
        if any(susto(a) for a in perto if _dist(a, z) < 250):
            return "Algo assustou o bando."
        if any(_dist(a, z) < 150 for a in perto):
            return "O bando ainda está na zona."
        if hasattr(c, "guiando_espreita") and c.guiando_espreita():      # 02/01/2027: a caminho (guiados.py); "saiu" seria falso
            return "O bando ainda não chegou à zona."
        return "O bando saiu da zona."
    if any(susto(a) for a in perto):
        return "Algo assustou o bando."
    if any(_dist(a, z) < 120 for a in perto):
        return "O bando já está na zona."
    if any(indo(a) for a in perto if _dist(a, z) >= 120):
        return "O bando ainda está indo para a zona."
    return "Nenhum bicho está indo para a zona agora."


def ponto_teleporte_tocaia(c, espera, z):
    """06/12 (usuário: teleporte direto pro ponto da tocaia; "chegar contra o vento"): 10 m atrás do ponto de espera
    (do lado de fora da zona). Se o vento de agora leva o cheiro daí para a zona (o vento virou depois do plano), chega
    do lado para onde o vento sopra, à mesma distância da zona: o vento vem da zona para você. Devolve (ponto, virou)."""
    d = max(60.0, _dist(espera, z))
    fora = math.degrees(math.atan2(espera["y"] - z["y"], espera["x"] - z["x"]))
    pt = _ponto(espera["x"], espera["y"], fora, 10)
    vp = _vento_para(c)
    virou = not (vp is None or not _cheiro_chega(pt, z, vp, alcance=max(350, d + 60)))
    if virou:
        pt = _ponto(z["x"], z["y"], vp, d + 10)
    # 06/12 (usuário: "o app me mandou pro meio do lago. Desmaiei"): nunca na água; o seco mais perto, de
    # preferência sem levar o cheiro para a zona
    try:
        terr = rotas.terreno(c.nivel(), c.mundo_cm()) if c.mundo_cm() else None
    except Exception:
        terr = None
    if _na_agua(terr, pt):
        seco = _seco_mais_perto(terr, pt, evitar=(lambda q: vp is not None and _cheiro_chega(q, z, vp, alcance=max(350, d + 60))))
        if seco is not None:
            pt = seco
    return pt, virou


def aviso_camera_tocaia(c, raio=110):
    """06/12 (usuário): "Quando o animal estiver a uns 100 m da zona da tocaia, aviso sonoro: De acordo com nossas
    câmeras na reserva, o animal está se aproximando da zona vindo pelo sul. Mas não fala a distância." Uma vez por
    plano: o alvo da missão (ou, sem missão, um bicho da espécie) que passa de fora para dentro dos ~110 m do centro da
    zona andando para ela. Lado = de onde ele vem, visto da zona. Texto ou None."""
    e = getattr(c, "emboscada_ativa", None)
    if not e or not isinstance(e.get("zona"), dict):
        return None
    st = c.__dict__.setdefault("_camera_toc", {})
    if st.get("plano") != e.get("criada"):
        st.clear()
        st["plano"] = e.get("criada")
        st["dist"] = {}
    if st.get("feito"):
        return None
    z, esp = e["zona"], e.get("especie") or ""
    alvo = None
    if e.get("missao"):
        m = next((x for x in c.dados.get("missoes") or [] if x.get("id") == e["missao"]), None)
        alvo = str(((m or {}).get("cond") or {}).get("alvo_id") or "") or None
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        vivos = []
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)):
            continue
        id_ = str(a.get("id"))
        if alvo:
            if id_ != alvo:
                continue
        elif not (a.get("especie") == esp or _mesma(a.get("especie"), esp)):
            continue
        d = _dist(a, z)
        antes = st["dist"].get(id_)
        st["dist"][id_] = d
        if antes is None or a.get("alerta") or not (d <= raio < antes):
            continue
        indo = indo_para(c, a.get("id"), a.get("especie")) if tem_leitura_destino(c, a.get("id")) else None
        if indo is not None and _dist(indo, z) > 60:
            continue                                   # passando por perto a caminho de outra zona
        st["feito"] = True
        lado = _rumo_nome(_rumo_bussola(z, a))
        quem = "o alvo" if alvo else "o animal"
        return f"De acordo com nossas câmeras na reserva, {quem} está se aproximando da zona, vindo pelo {lado}."
    return None


def briefing_tocaia(c, raio=100):
    """Resumo falado ao entrar no círculo da tocaia (100 m do ponto), uma vez por plano (de novo só depois de sair a
    mais de 200 m). 03/12 (regras do usuário, "não auxilia mais nas caçadas para não perder a imersão"): SÓ a sua
    posição em relação ao vento e se o bicho ainda está indo para a zona ou se algo o assustou. Sem distância, lado,
    tempo de chegada, predador nem conselho. Texto ou None."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not isinstance(e.get("zona"), dict) or not isinstance(pos, dict) or not isinstance(e.get("espera"), dict):
        return None
    st = c.__dict__.setdefault("_briefing", {})
    if st.get("plano") != e.get("criada"):
        st.clear()
        st["plano"] = e.get("criada")
    d_ponto = _dist(pos, e["espera"])
    if d_ponto > 200:
        st["feito"] = False
        return None
    if d_ponto > raio or st.get("feito"):
        return None
    st["feito"] = True
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        vivos = []
    frases = ["Chegou na espreita.", _frase_vento(c, pos, e), _frase_bicho_tocaia(c, e, vivos)]
    return " ".join(f for f in frases if f)


def resumo_zona_veterano(c, m):
    """03/12 (usuário): "ao aceitar a missão do veterano, o aviso faz um resumo sobre a zona que estou indo". Usa o
    plano em uso dessa missão: que zona, a que distância e em que direção fica o ponto, se o veterano vai para lá
    (ou já está) e por que lado chegar com o vento. Texto ou None."""
    e = getattr(c, "emboscada_ativa", None) or {}
    pos = (c.estado or {}).get("pos")
    if e.get("missao") != m.get("id") or not isinstance(e.get("zona"), dict) or not isinstance(e.get("espera"), dict):
        return None
    z, esp_pt = e["zona"], e["espera"]
    nome = (nome_especie(e.get("especie")) or "").lower()
    tipo = (z.get("tipo_nome") or NOME_ZONA_TIPO.get(z.get("tipo"), "animais")).lower()
    fr = [(f"A espreita é onde o {nome or 'animal'} está agora, fora das zonas" if z.get("vivo")
           else f"A espreita é na zona de {tipo}" + (f" de {nome}" if nome else ""))]
    if isinstance(pos, dict):
        fr[0] += f", a {round(_dist(pos, esp_pt) / 10) * 10} metros de você, para o {_rumo_nome(_rumo_bussola(pos, esp_pt))}"
    fr[0] += "."
    alvo = (m.get("cond") or {}).get("alvo_id")
    if alvo is not None:
        zz, motivo = zona_do_alvo(c, alvo, e.get("especie"))
        if zz is not None and _dist(zz, z) < 130:
            fr.append("Ele está andando: o círculo no mapa segue ele." if z.get("vivo") else "O veterano está lá agora.")
    fr.append(f"Espere do lado {_rumo_nome(_rumo_bussola(z, esp_pt))} {'dele' if z.get('vivo') else 'da zona'}, com o vento a favor.")
    if e.get("viagem"):
        fr.append(f"Viagem rápida até {e['viagem']}.")
    return " ".join(fr)


# ------------------------------------------------------------------ 58: troféu para compartilhar
def cartao_trofeu(c, arquivo, pasta_trofeus, pasta_web):
    """Foto do F9 com uma faixa embaixo: espécie, pontos, medalha, distância, arma, data e o caçador."""
    from PIL import Image, ImageDraw, ImageFont
    t = next((x for x in c.dados.get("trofeus") or [] if x.get("arquivo") == arquivo), None)
    if not t:
        return None
    im = Image.open(os.path.join(pasta_trofeus, arquivo)).convert("RGB")
    W = 1600
    im = im.resize((W, round(im.height * W / im.width)))
    ab = _abates(c)
    perto = [a for a in ab if 0 <= (t.get("ts") or 0) - (a.get("ts") or 0) <= 1800 and (not t.get("reserva") or a.get("reserva") == t.get("reserva"))]
    a = max(perto, key=lambda a: a.get("ts") or 0) if perto else {}
    por_item = {i.get("item"): i for i in _dados_jogo(c).get("itens") or []}
    fonte = lambda n, px: ImageFont.truetype(os.path.join(pasta_web, "fontes", n + ".ttf"), px)
    faixa_h = 230
    out = Image.new("RGB", (W, im.height + faixa_h), (28, 34, 22))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    y0 = im.height
    MED = {1: ("BRONZE", (176, 112, 60)), 2: ("PRATA", (190, 196, 204)), 3: ("OURO", (214, 178, 74)), 4: ("PLATINA", (150, 214, 236))}
    med = MED.get(a.get("medalha_nivel"))
    d.rectangle((0, y0, W, y0 + 8), fill=(med or ("", (150, 110, 60)))[1])
    nome = a.get("especie_nome") or a.get("grupo_nome") or "Troféu"
    d.text((48, y0 + 30), nome, font=fonte("rye-latin-400-normal", 64), fill=(246, 240, 216))
    sub = " · ".join(x for x in [a.get("sexo_nome"), a.get("idade_classe"),
                                 f"{a['peso_kg']:.0f} kg" if isinstance(a.get("peso_kg"), (int, float)) else None] if x)
    d.text((50, y0 + 112), sub, font=fonte("roboto-slab-latin-400-normal", 34), fill=(205, 196, 168))
    tiro = " · ".join(x for x in [f"{a['distancia_m']:.0f} m" if isinstance(a.get("distancia_m"), (int, float)) else None,
                                  _nome_arma(por_item, a.get("arma"))] if x)
    d.text((50, y0 + 160), tiro, font=fonte("roboto-slab-latin-400-normal", 30), fill=(170, 162, 136))
    # pontos e medalha à direita
    if isinstance(a.get("pontos_trofeu"), (int, float)):
        pts = f"{a['pontos_trofeu']:.1f}".replace(".", ",")
        f_p = fonte("oswald-latin-700-normal", 92)
        w = d.textlength(pts, font=f_p)
        d.text((W - 48 - w, y0 + 18), pts, font=f_p, fill=(246, 240, 216))
        rot = "PONTOS" + (f"  ·  {med[0]}" if med else "")
        f_r = fonte("oswald-latin-700-normal", 30)
        w = d.textlength(rot, font=f_r)
        d.text((W - 48 - w, y0 + 132), rot, font=f_r, fill=med[1] if med else (205, 196, 168))
    quando = time.strftime("%d/%m/%Y", time.localtime(t.get("ts") or 0))
    rod = " · ".join(x for x in [c.dados.get("jogador"), extras.nome_mapa(t.get("reserva") or ""), quando] if x)
    f_q = fonte("roboto-slab-latin-400-normal", 26)
    w = d.textlength(rod, font=f_q)
    d.text((W - 48 - w, y0 + 182), rod, font=f_q, fill=(150, 142, 118))
    import io
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=90)
    return buf.getvalue()


# ------------------------------------------------------------------ 88: cópia automática do save
def copias_a_manter(nomes, prefixo, recentes=6, dias=7, hoje=None):
    """03/12 (usuário): ficam as 6 cópias mais novas e uma por dia (a última do dia) dos últimos 7 dias.
    Os nomes têm o carimbo AAAA-MM-DD_HHMMSS logo depois do prefixo."""
    nomes = sorted(nomes)
    fica = set(nomes[-recentes:])
    hoje = hoje or time.strftime("%Y-%m-%d")
    t0 = time.mktime(time.strptime(hoje, "%Y-%m-%d"))
    limite = {time.strftime("%Y-%m-%d", time.localtime(t0 - k * 86400)) for k in range(dias)}
    por_dia = {}
    for n in nomes:
        dia = n[len(prefixo):len(prefixo) + 10]
        if dia in limite:
            por_dia[dia] = n                        # ordenado: fica a última do dia
    return fica | set(por_dia.values())


def copiar_save(c, pasta_destino):
    """Copia o save do jogo (saveslot_N.sav e o saveslotinfo.sav) toda vez que ele muda, depois de 20 s parado
    (o jogo terminou de gravar). Guarda as 6 últimas e uma por dia dos últimos 7 dias. Não mexe no save original."""
    agora = time.time()
    if agora - getattr(c, "_save_visto", 0) < 30:
        return
    c._save_visto = agora
    base = os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "SaveGames")
    if not os.path.isdir(base):
        return
    feitas = c.dados.get("copias_save") or {}
    for conta in os.listdir(base):
        pasta = os.path.join(base, conta)
        if not os.path.isdir(pasta):
            continue
        for nome in os.listdir(pasta):
            if not (nome.lower().startswith("saveslot_") and nome.lower().endswith(".sav")):
                continue
            arq = os.path.join(pasta, nome)
            try:
                mt = os.path.getmtime(arq)
            except OSError:
                continue
            chave = f"{conta}/{nome}"
            if feitas.get(chave) == mt or agora - mt < 20:
                continue
            slot = nome[:-4]
            dest = os.path.join(pasta_destino, slot)
            try:
                os.makedirs(dest, exist_ok=True)
                carimbo = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(mt))
                shutil.copy2(arq, os.path.join(dest, f"{slot}_{carimbo}.sav"))
                info = os.path.join(pasta, "saveslotinfo.sav")
                if os.path.isfile(info):
                    shutil.copy2(info, os.path.join(dest, f"saveslotinfo_{carimbo}.sav"))
                for prefixo in (slot + "_", "saveslotinfo_"):
                    todas = sorted(f for f in os.listdir(dest) if f.startswith(prefixo))
                    for f in todas:
                        if f not in copias_a_manter(todas, prefixo):
                            os.remove(os.path.join(dest, f))
                with c.lock:                    # 29/12: roda em segundo plano (Companion.copiar_save_fundo)
                    c.dados.setdefault("copias_save", {})[chave] = mt
                    c.salvar_pendente = True
                print("cópia do save:", slot, carimbo)
            except Exception as e:
                print("cópia do save falhou:", e)
