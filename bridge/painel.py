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
import populacao
import rotas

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
    dados = _dados_jogo(c)
    itens = dados.get("itens") or []
    por_item = {i.get("item"): i for i in itens}
    por_id = {i.get("id"): i for i in itens}
    eq = c.equipamento() or {}
    montadas = (c.cache.json(c.caminho("armas.json"), None) or {}).get("municao") or {}
    out = []
    for m in eq.get("mochila") or []:
        if not str(m.get("tipo") or "").startswith("Inventory.Weapon"):
            continue
        it = por_item.get(m.get("item"))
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


# ------------------------------------------------------------------ 59: estande (estatísticas de tiro)
def estande(c):
    dados = _dados_jogo(c)
    por_item = {i.get("item"): i for i in dados.get("itens") or []}
    ab = [a for a in _abates(c) if a.get("orgaos") is not None or "vital" in a]   # abates antigos não têm os órgãos
    if not ab:
        return {"vazio": True}
    limpo = lambda a: bool(a.get("vital")) and (a.get("tiros") or 0) == 1
    pct = lambda n, d: round(100 * n / d) if d else None
    faixas = [(0, 50, "até 50 m"), (50, 100, "50–100 m"), (100, 200, "100–200 m"), (200, 300, "200–300 m"), (300, 1e9, "300 m ou mais")]
    dist = []
    for lo, hi, nome in faixas:
        f = [a for a in ab if isinstance(a.get("distancia_m"), (int, float)) and lo <= a["distancia_m"] < hi]
        dist.append({"faixa": nome, "abates": len(f), "limpos": pct(sum(1 for a in f if limpo(a)), len(f)),
                     "tiros_por_abate": round(sum(a.get("tiros") or 1 for a in f) / len(f), 2) if f else None})
    armas = {}
    for a in ab:
        n = _nome_arma(por_item, a.get("arma")) or "?"
        armas.setdefault(n, []).append(a)
    por_arma = sorted(({"arma": n, "abates": len(l), "limpos": pct(sum(1 for a in l if limpo(a)), len(l)),
                        "dist_media": round(sum(a.get("distancia_m") or 0 for a in l) / len(l)),
                        "dist_max": round(max(a.get("distancia_m") or 0 for a in l))} for n, l in armas.items()), key=lambda x: -x["abates"])
    posturas = {0: "Em pé", 1: "Agachado", 2: "Deitado"}
    por_postura = []
    for k, nome in posturas.items():
        l = [a for a in ab if a.get("postura") == k]
        if l:
            por_postura.append({"postura": nome, "abates": len(l), "limpos": pct(sum(1 for a in l if limpo(a)), len(l)),
                                "dist_media": round(sum(a.get("distancia_m") or 0 for a in l) / len(l))})
    estrut = [a for a in ab if a.get("estrutura_tipo")]
    chao = [a for a in ab if not a.get("estrutura_tipo")]
    movendo = [a for a in ab if (a.get("vel_animal") or 0) >= 2]
    orgaos = {}
    for a in ab:
        for o in a.get("orgaos_nome") or []:
            orgaos[o] = orgaos.get(o, 0) + 1
    tempos = sorted(a["segundos_ate_morte"] for a in ab if isinstance(a.get("segundos_ate_morte"), (int, float)) and a["segundos_ate_morte"] < 3600)
    ult, ant = ab[-10:], ab[-20:-10]
    feridos = sum(1 for a in (c.alvejados() or {}).values() if (a.get("estado") or "") == "ferido")
    return {
        "abates": len(ab), "tiros": sum(a.get("tiros") or 1 for a in ab),
        "um_tiro": pct(sum(1 for a in ab if (a.get("tiros") or 1) == 1), len(ab)),
        "vitais": pct(sum(1 for a in ab if a.get("vital")), len(ab)),
        "limpos": pct(sum(1 for a in ab if limpo(a)), len(ab)),
        "dist_media": round(sum(a.get("distancia_m") or 0 for a in ab) / len(ab)),
        "dist_max": round(max(a.get("distancia_m") or 0 for a in ab)),
        "tempo_mediano": round(tempos[len(tempos) // 2], 1) if tempos else None,
        "faixas": dist, "armas": por_arma[:8], "posturas": por_postura,
        "estrutura": {"abates": len(estrut), "limpos": pct(sum(1 for a in estrut if limpo(a)), len(estrut))},
        "chao": {"abates": len(chao), "limpos": pct(sum(1 for a in chao if limpo(a)), len(chao))},
        "movendo": {"abates": len(movendo), "limpos": pct(sum(1 for a in movendo if limpo(a)), len(movendo))},
        "orgaos": sorted(orgaos.items(), key=lambda x: -x[1])[:8],
        "tendencia": {"ultimos": pct(sum(1 for a in ult if limpo(a)), len(ult)), "antes": pct(sum(1 for a in ant if limpo(a)), len(ant)) if ant else None},
        "feridos_vivos": feridos,
    }


# ------------------------------------------------------------------ 72: coleção de espécies
def colecao(c):
    dados = _dados_jogo(c)
    ab = _abates(c)
    vistas = set(c.dados.get("especies_vistas") or {})
    med_nome = {1: "bronze", 2: "prata", 3: "ouro", 4: "diamante"}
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
            a.append(f"Em defeso até o dia {d['ate']}")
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


DIAS_TEMPORADA = 4      # o jogo vira o ano a cada 4 dias (idade dos animais sobe 365 de uma vez; medido no censo)
BONUS_TEMPORADA = 0.30


def temporada(c, grupos=None):
    """57: a espécie da temporada do Earl na reserva atual (muda a cada 4 dias do jogo). Prefere a que o censo diz que
    está sobrando."""
    nv = c.nivel()
    if not nv or not c.em_reserva():
        return None
    dia = c.dados.get("dia_jogo", 0)
    ini = dia - (dia - 1) % DIAS_TEMPORADA
    regs = c.dados.setdefault("temporada", {})
    t = regs.get(nv)
    if t and t.get("inicio") == ini:
        return dict(t, dias_restantes=t["fim"] - dia + 1)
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
    g = random.Random(f"{nv}-{ini}").choice(sorted(candidatos))
    t = {"grupo": g, "nome": nome_grupo(g) if nome_grupo else g, "inicio": ini, "fim": ini + DIAS_TEMPORADA - 1,
         "bonus": BONUS_TEMPORADA, "motivo": (fe.get(g) or (None, None))[1]}
    regs[nv] = t
    c.salvar_pendente = True
    return dict(t, dias_restantes=t["fim"] - dia + 1)


def ajustar_oferta(c, m, temp, fe):
    """Aplica a temporada (+30%, selo) e o fator do censo (99) num contrato novo do Earl."""
    g = m.get("grupo") or (grupo_de((m.get("cond") or {}).get("especie"))[0] if (m.get("cond") or {}).get("especie") else None)
    if not g or not m.get("creditos"):
        return m
    f = 1.0
    if temp and g == temp.get("grupo"):
        m["temporada"] = True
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
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        return
    if (c.cache.json(c.caminho("animais.json"), None) or {}).get("ts", agora) < agora - 30:
        return                                        # leitura velha: não vale como "zona vazia"
    obs = c.dados.setdefault("zona_presenca", {}).setdefault(nv, {})
    dia, hr = c.dados.get("dia_jogo", 0), int(h) % 24
    por_esp = {}
    for a in vivos:
        if isinstance(a.get("x"), (int, float)):
            por_esp.setdefault(a.get("especie"), []).append(a)
    for z in c.zonas():
        if _dist(pos, z) > 600 or not z.get("especie") or re.search(r"Bird|Rabbit|Hare", z.get("especie") or ""):
            continue
        tem = any(_dist(a, z) < 80 for a in por_esp.get(z["especie"], []))
        r = obs.setdefault(chave_zona(z), {"sim": [0] * 24, "nao": [0] * 24, "dias": []})
        r["sim" if tem else "nao"][hr] += 1
        if dia not in r["dias"]:
            r["dias"] = (r["dias"] + [dia])[-30:]
    c.salvar_pendente = True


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


def historico_zona(c, z):
    hs = [t for t in c.dados.get("tocaias_hist") or [] if t.get("zona") == chave_zona(z) and t.get("nivel") == c.nivel()]
    if not hs:
        return None
    return {"total": len(hs), "veio": sum(1 for t in hs if t["veio"])}


def horas_da_zona(z):
    """Horas em que o bando costuma estar na zona. 02/12: o que o app aprendeu olhando a zona no jogo vem
    primeiro; depois as marcações no binóculo; senão o padrão do tipo de zona, sem as horas em que o app já viu
    a zona vazia várias vezes."""
    hs = z.get("horas_brutas") or z.get("horas")
    if hs:
        return hs
    padrao = HORARIO_PADRAO.get(z.get("tipo"), [])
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


def _vento_para(c):
    ang = ((c.estado or {}).get("vento") or {}).get("angulo")
    if not isinstance(ang, (int, float)):
        return None
    return (ang if c.VENTO_SOPRA_PARA else ang + 180) % 360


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


def emboscada(c, tag, arma_tipo=None, fixo=None, zona_escolhida=None):
    """93: onde esperar a espécie: a zona ativa (agora ou na próxima janela), um ponto a favor do vento a uma boa
    distância (perto de torre ou esconderijo, se houver), a rota que chega por trás do vento, longe da água e de
    outros bandos, e a hora de sair. 95: zona cansada (abates recentes) fica de fora.
    fixo = {"zona": {...}, "espera": {...}}: replaneja só a rota e a hora a partir de onde você está agora
    (o plano em uso acompanha você; a zona e o ponto de espera não mudam)."""
    st = c.estado or {}
    pos, h = st.get("pos"), st.get("hora")
    if not c.em_reserva() or not isinstance(pos, dict) or not isinstance(h, (int, float)):
        return {"ok": False, "erro": "Entre numa reserva para planejar a tocaia."}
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
    if fz:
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
        ocupada = next((g for g in bandos if _dist(g, z) < 120), None) or (na_zona(c, tag, z, vivos=vivos_esp) > 0)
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

    def perto_trajeto(pt):
        return min((_dist_segmento(pt, b, zz) for b, zz, _ in trajetos), default=1e9)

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
            dt = perto_trajeto(p)
            if dt < 100:                      # 02/12: esperar em cima do caminho de um bicho espanta ele
                penal += 40 * (1 - dt / 100) + 10
            if terr and terr.agua[terr.cel(p["x"], p["y"])] > 127:
                penal += 50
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
        if any(_dist(o, pt) < 110 for o in outras_perto):
            v += 6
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
    meio = {"x": (pos["x"] + espera["x"]) / 2, "y": (pos["y"] + espera["y"]) / 2}
    raio_busca = _dist(pos, espera) / 2 + 300
    outras_perto = [o for o in todas if _dist(o, z) > 5 and _dist(o, meio) <= raio_busca]   # toda zona que não é a do alvo
    try:      # animais vivos que o jogo mostra agora (até ~750 m de você)
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
        vivos = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _dist(a, meio) <= raio_busca]
    except Exception:
        vivos = []
    # 02/12 22h23 (usuário, tocaia da raposa: "o caminho que ele deu passa diretamente pelo animal"): a rota só
    # desviava com força do caminho de quem o jogo mostra INDO para uma zona. A raposa andava à toa a 155 m da zona,
    # entre você e o ponto: o desvio era fraco (até +12) e o relevo ganhou; a rota passou a 52 m dela e cortou o
    # caminho dela até a zona, sem aviso. Agora contam com o mesmo peso: o caminho de onde o próprio plano espera o
    # bando chegar (vem → zona) e cada bicho médio/grande vivo (com o trecho que ele anda agora). Bicho pequeno
    # (coelho, ave: o mod não manda "comp") fica com o desvio leve.
    bichos = [{"x": a["x"], "y": a["y"]} for a in vivos if "comp" not in a]
    caminhos = list(trajetos)
    if vem:
        caminhos.append(({"x": vem["x"], "y": vem["y"]}, z, None))
    for a in vivos:
        if "comp" not in a:
            continue
        dest = {"x": a["dx"], "y": a["dy"]} if isinstance(a.get("dx"), (int, float)) and isinstance(a.get("dy"), (int, float)) else None
        if dest is None or _dist(dest, a) > 200:
            dest = {"x": a["x"], "y": a["y"]}
        caminhos.append(({"x": a["x"], "y": a["y"]}, dest, a.get("id")))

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
        print("rota da tocaia:", e_)
        cam = None
    pontos = (cam or {}).get("pontos") or [[pos["x"], pos["y"]], [aprox["x"], aprox["y"]]]
    trilha_m = (cam or {}).get("trilha_m") or 0
    # 02/12 (foto do usuário: a reta final subia um paredão): os últimos metros também seguem o terreno
    try:
        fim = rotas.caminhada(nivel, mundo, (aprox["x"], aprox["y"]), (espera["x"], espera["y"]), extra_final,
                              vento_para=vp) if mundo else None
    except Exception as e_:
        print("rota final da tocaia:", e_)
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
        print("viagem rápida da tocaia:", e_)
    rumo_espera = _rumo_bussola(espera, z)
    ate_aprox = round(metros - _dist(aprox, espera))
    passos = [
        f"Vá até o ponto de aproximação ({ate_aprox} m pela rota do mapa{f', {round(trilha_m)} m por trilha ou estrada' if trilha_m else ''}).",
        f"De lá, entre devagar até o ponto de espera ({round(_dist(aprox, espera))} m), com o vento no rosto.",
        f"Espere olhando para o {_rumo_nome(rumo_espera)}: a zona de {NOME_ZONA_TIPO.get(z.get('tipo'), '')} fica a {round(_dist(espera, z))} m.",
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
            print("equipamento da tocaia:", e_)
    return {"ok": True, "especie": tag, "especie_nome": nome_especie(tag), "equipamento": equip,
            "origem": {"x": pos["x"], "y": pos["y"]},
            "alternativas": [{"x": o[1]["x"], "y": o[1]["y"], "tipo_nome": NOME_ZONA_TIPO.get(o[1].get("tipo"), o[1].get("tipo")),
                              "aberta": "aberta" if o[3] >= 0.65 else "meio fechada" if o[3] >= 0.4 else "fechada",
                              "dist": round(_dist(pos, o[1])), "falta_h": round(o[2], 1), "faixas": horario_zona(c, o[1])}
                             for o in sorted(opcoes, key=lambda o: -o[0]) if o[1] is not z][:3] if not fixo else [],
            "zona_aberta": round(abertura(terr0, z, 80), 2),
            "zona": {"x": z["x"], "y": z["y"], "tipo": z.get("tipo"), "tipo_nome": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                     "descoberta": bool(z.get("descoberta")), "faixas": horario_zona(c, z),
                     "horas_fonte": z.get("horas_fonte") or ("binóculo" if z.get("horas") else "padrão"),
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
            "sair_h": round(sair, 2), "viagem_rapida": rv, "medindo": medindo,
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
                z = _zona_do_trecho(c, a)
                if z is not None:
                    pernas = lst.setdefault("pernas", [])
                    chave = (round(z["x"]), round(z["y"]))
                    if not pernas or pernas[-1][1] != chave or agora - pernas[-1][0] > 20:
                        pernas.append((agora, chave, _dist({"x": a["dx"], "y": a["dy"]}, z)))
                    lst["pernas"] = [q for q in pernas if agora - q[0] <= 240][-6:]
    # 02/12: último lugar onde o jogo mostrou cada animal (para achar o veterano da missão urgente depois)
    try:
        nv = c.nivel()
        uv = (c.dados or {}).setdefault("ultimo_visto", {}).setdefault(nv, {}) if nv else None
        if uv is not None:
            dia = (c.dados or {}).get("dia_jogo", 0)
            for a in vivos:
                if isinstance(a.get("x"), (int, float)) and a.get("id") is not None:
                    uv[str(a["id"])] = [round(a["x"]), round(a["y"]), dia]
    except Exception:
        pass
    for k in [k for k, v in tr.items() if agora - v.get("visto", 0) > 120]:
        tr.pop(k, None)


def _zona_do_trecho(c, a):
    """02/12 (sonda no jogo): o trecho que o bicho está andando (destino dx, dy) aponta para qual zona da espécie?
    O bando anda em trechos de 25–150 m; o último termina dentro da zona. Vale a zona da espécie a até 1 km que o
    trecho aproxima mais na direção dela (rumo até ~35°), ou a zona onde o trecho termina (até 60 m)."""
    dest = {"x": a["dx"], "y": a["dy"]}
    passo = _dist(a, dest)
    melhor, nota_m = None, None
    for z in c.zonas():
        if not _mesma(z.get("especie"), a.get("especie")):
            continue
        dz = _dist(a, z)
        if dz > 1000:
            continue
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
        if nota_m is None or nota > nota_m:
            melhor, nota_m = z, nota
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
    if pernas[-1][2] <= 60:
        alvo = pernas[-1][1]
    elif len(pernas) >= 2 and pernas[-1][1] == pernas[-2][1]:
        alvo = pernas[-1][1]
    if alvo is None:
        return None
    return next((z for z in c.zonas() if (round(z["x"]), round(z["y"])) == alvo
                 and (especie is None or _mesma(z.get("especie"), especie))), None)


def trajetos_bichos(c, perto, raio_m=1500):
    """02/12 (regra do usuário): o caminho de cada bicho que o jogo mostra indo para uma zona (dele até a zona).
    O seu caminho nunca cruza nem passa perto: espantado, ele demora muito mais para voltar a seguir.
    Lista de (ponto do bicho, zona, id)."""
    out = []
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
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
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        vivos = []
    a = next((x for x in vivos if str(x.get("id")) == str(alvo_id) and isinstance(x.get("x"), (int, float))), None)
    if a is None:
        return None, "fora da leitura do jogo"
    if tem_leitura_destino(c, alvo_id):
        zi = indo_para(c, alvo_id, tag)
        if zi is not None:
            return zi, "indo"
    zs = [z for z in c.zonas() if _mesma(z.get("especie"), tag)]
    perto = min(zs, key=lambda z: _dist(a, z)) if zs else None
    if perto is not None and _dist(a, perto) < 120:
        return perto, "na zona"
    return None, "ainda não está indo para nenhuma zona"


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
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        return None
    melhor = None
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or not _mesma(a.get("especie"), tag):
            continue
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
                   for q in c.zonas() if _mesma(q.get("especie"), tag)):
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
                out.append({"nome": p.get("nome") or p.get("categoria"), "x": p["x"], "y": p["y"], "z": p.get("z") or 0})
        for b in c.barracas():
            if not b.get("pendente") and "x" in b:
                out.append({"nome": b.get("nome") or "Barraca", "x": b["x"], "y": b["y"], "z": b.get("z") or 0})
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
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        return []
    return [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), tag)]


def na_zona(c, tag, z, raio=120, vivos=None):
    """02/12: quantos animais da espécie o jogo mostra agora dentro da zona (um a um: o bando se espalha por
    várias zonas vizinhas e o meio do bando pode cair fora de todas)."""
    vivos = _vivos_da(c, tag) if vivos is None else vivos
    return sum(1 for a in vivos if _dist(a, z) < raio)


def bandos_vistos(c, tag, zonas_esp):
    """Animais da espécie que o jogo mostra agora, juntos em bandos (até 150 m um do outro): o meio de cada bando,
    quantos são e a zona da espécie mais perto dele."""
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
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


def vigiar_troca_tocaia(c):
    """02/12 (pedido do usuário): a tocaia em uso espera numa zona vazia e o jogo mostra o bando da espécie parado em
    OUTRA zona dela a até 750 m de você: muda a tocaia para lá sozinha. Confirma em duas leituras seguidas (~20 s),
    no máximo uma troca a cada 5 min. Devolve o texto do aviso ou None."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not isinstance(pos, dict) or not e.get("zona") or e.get("missao"):
        return None                         # missão de tocaia do Earl: o alvo é um animal só, a zona fica
    agora = time.time()
    if agora - e.get("_troca_olhou", 0) < 10:
        return None
    e["_troca_olhou"] = agora
    tag = e["especie"]
    vivos = _vivos_da(c, tag)
    if not vivos or na_zona(c, tag, e["zona"], vivos=vivos) or previsao_viva(c, e["zona"], tag):
        e.pop("_troca_cand", None)
        return None
    if agora - e.get("trocou_em", e.get("criada", 0)) < 300:
        return None
    # algum animal da espécie parado numa zona dela a até 750 m? então o planejador escolhe (as mesmas regras da tocaia)
    if not any(_dist(pos, z) <= LEITURA_M and _dist(z, e["zona"]) >= 50 and na_zona(c, tag, z, vivos=vivos)
               for z in c.zonas() if _mesma(z.get("especie"), tag)):
        e.pop("_troca_cand", None)
        return None
    pl = emboscada(c, tag)
    if not pl.get("ok") or _dist(pl["zona"], e["zona"]) < 50 or not na_zona(c, tag, pl["zona"], vivos=vivos):
        e.pop("_troca_cand", None)
        return None
    z = pl["zona"]
    chave = f"{z['x']:.0f},{z['y']:.0f}"
    if e.get("_troca_cand") != chave:              # a 1ª leitura só anota; troca se a próxima (~10 s) confirmar
        e["_troca_cand"] = chave
        return None
    e.update(zona=pl["zona"], espera=pl["espera"], sair=pl.get("sair_usar") or pl["sair"], chegada=pl["chegada"],
             rota=pl["rota"], origem=pl["origem"], vento_para=pl["vento_para"], metros=pl["metros"], passos=pl["passos"],
             vem_de=pl.get("vem_de"), viagem=(pl.get("viagem_rapida") or {}).get("nome"),
             criada=agora, trocou_em=agora, calc_em=agora)
    for k in ("_troca_cand", "no_ponto_desde", "avisou_demora", "avisou_vento"):
        e.pop(k, None)
    c.dados["emboscada"] = e
    c.salvar_pendente = True
    c._emb_jogo_em = 0                              # as marcas no mapa do jogo mudam já
    dist = round(_dist(pos, pl["espera"]))
    return (f"O bando de {pl['especie_nome'].lower()} está na zona de {(pl['zona'].get('tipo_nome') or '').lower()} "
            f"a {round(_dist(pos, z))} metros de você. Mudei a tocaia para lá: o novo ponto de espera fica a {dist} metros.")


def vigiar_espera_emboscada(c):
    """02/12: no ponto de espera há mais de 10 min reais e nenhum animal da espécie a menos de 250 m da zona:
    avisa uma vez (o horário falhou; melhor ver outra zona). Devolve o texto ou None."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not isinstance(pos, dict):
        return None
    if _dist(pos, e["espera"]) > 25:
        e.pop("no_ponto_desde", None)
        return None
    agora = time.time()
    # os 10 minutos só contam a partir da hora prevista de chegada do bando (02/12: chegou ao ponto às 14h37 com o
    # bando previsto para as 17h00; não é "o bando não veio")
    m = re.match(r"^(\d+)h(\d+)$", str(e.get("chegada") or ""))
    h = (c.estado or {}).get("hora")
    if m and isinstance(h, (int, float)):
        falta = ((int(m.group(1)) + int(m.group(2)) / 60 - h) % 24)
        if 0.05 < falta < 12:
            e.pop("no_ponto_desde", None)
            return None
    e.setdefault("no_ponto_desde", agora)
    if e.get("avisou_demora") or agora - e["no_ponto_desde"] < 600:
        return None
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        vivos = []
    if any(isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), e.get("especie")) and _dist(a, e["zona"]) < 250
           for a in vivos):
        return None
    e["avisou_demora"] = True
    registrar_tocaia(c, e, False, "10 min sem o bando")
    return (f"Já são 10 minutos esperando e nenhum {(e.get('especie_nome') or 'animal').lower()} perto da zona. "
            "Abra a tocaia e escolha outra zona, ou espere mais um pouco.")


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


def earl_responder(c, texto):
    """Resposta do Earl com o que o app sabe agora (fala solta, sem frase pronta): a zona da espécie mais perto de
    você (ou a zona onde você está), o animal indo para lá (rumo e velocidade vistos pelo jogo), quanto falta, de onde
    ele vem, o horário do bando, o vento, o que tem por perto, a arma certa e a tocaia. Responde só o que foi
    perguntado. None = assunto que o app não sabe (fica a dica pronta)."""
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
        return _o_que_tem_perto(c, pos)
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
    vivo = previsao_viva(c, z, z.get("especie") or tag)
    if pede_tempo or pede_onde or nada_especifico:
        if vivo:
            if vivo["eta_s"] <= 0:
                linhas.append(f"Tem {nome.lower()} lá agora mesmo.")
            else:
                quando = f", lá pelas {_hora_txt((h + vivo['eta_h']) % 24)} do jogo" if isinstance(h, (int, float)) else ""
                linhas.append(f"Tem um a {vivo['dist']} m dela indo para lá: chega em {_min_reais(vivo['eta_h'])} reais{quando}.")
        else:
            try:
                vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
            except Exception:
                vivos = []
            perto = [a for a in vivos if isinstance(a.get("x"), (int, float)) and _mesma(a.get("especie"), z.get("especie"))]
            if perto:
                a = min(perto, key=lambda q: _dist(q, z))
                mv = _movimento(c, a.get("id"), z)
                if mv and abs(mv[1]) < 0.1:
                    indo = "parado, comendo ou descansando"
                elif mv:
                    indo = "indo para outro lado"
                else:
                    indo = "e ainda não deu para ver o rumo dele"
                linhas.append(f"Vejo um a {round(_dist(a, z))} m dela, {indo}.")
            elif pede_onde or nada_especifico:
                linhas.append(f"Não vejo nenhum {nome.lower()} por perto agora.")
    if pede_lado:
        lado = None
        if vivo and vivo["eta_s"] > 0:
            a_ = next((a for a in ((c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
                       if str(a.get("id")) == str(vivo["id"])), None)
            if a_:
                lado = f"Ele vem pelo lado {_rumo_nome(_rumo_bussola(z, a_))} da zona."
        if not lado:
            vem = _de_onde_vem(c, z, z.get("especie") or tag, c.zonas(),
                               (h + (_falta(z, h) or 0)) % 24 if isinstance(h, (int, float)) else 12)
            lado = (f"Ele deve chegar pelo lado {_rumo_nome(_rumo_bussola(z, vem))} da zona, {vem['texto']}." if vem
                    else "De onde ele vem eu ainda não sei: marque o bando nas outras zonas com o binóculo.")
        linhas.append(lado)
    if isinstance(h, (int, float)) and (pede_tempo or nada_especifico) and not (vivo and vivo["eta_s"] <= 0):
        f = _falta(z, h)
        fx = ", ".join(horario_zona(c, z)[:2])
        fonte = "pelo que você já viu" if z.get("horas") else "pelo costume desse tipo de zona"
        if vivo:
            linhas.append(f"O horário de costume dele lá é {fx}.")
        elif f is not None and f < 0.5:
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

def _o_que_tem_perto(c, pos):
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        vivos = []
    por = {}
    for a in vivos:
        if isinstance(a.get("x"), (int, float)) and a.get("especie"):
            d = _dist(pos, a)
            n = nome_especie(a["especie"]) or "bicho"
            if d < por.get(n, (1e9, 0))[0]:
                por[n] = (d, por.get(n, (0, 0))[1] + 1)
            else:
                por[n] = (por[n][0], por[n][1] + 1)
    if not por:
        return "Não vejo nenhum bicho perto de você agora (o jogo só mostra a uns 750 m)."
    itens = sorted(por.items(), key=lambda kv: kv[1][0])[:5]
    return "Perto de você tem: " + "; ".join(
        f"{n.lower()}{f' ({q})' if q > 1 else ''} a {round(d)} m" for n, (d, q) in itens) + "."


def _resumo_emboscada(c, tag):
    try:
        pl = emboscada(c, tag)
    except Exception as e:
        print("Earl tocaia:", e)
        return None
    if not pl.get("ok"):
        return (pl.get("erro") or "Não achei como montar essa tocaia agora.")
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
            "Abra a Tocaia no app para usar o plano e ver a rota.")


def primeiro_nome(c):
    """Primeiro nome do caçador do save (PlayerState do jogo, ex.: "Fulano_Silva" -> "Fulano")."""
    n = str((c.dados or {}).get("jogador") or "").strip()
    n = re.split(r"[_\s.\-]+", n)[0] if n else ""
    return n[:1].upper() + n[1:] if n else ""


def personalizar(c, texto):
    """02/12 (pedido do usuário): o Earl não começa com "Rapaz". Às vezes (4 em 10) começa pelo primeiro nome do
    caçador do save; o "rapaz" no meio das frases prontas sai."""
    t = (texto or "").strip()
    t = re.sub(r"^\s*(rapaz|garoto|parceiro)\s*,\s*", "", t, flags=re.I)
    t = re.sub(r",\s*(rapaz|garoto)\b", "", t, flags=re.I)
    t = re.sub(r"\b(rapaz|garoto)\s*,\s*", "", t, flags=re.I)
    if t:
        t = t[0].upper() + t[1:]
    nome = primeiro_nome(c)
    if nome and t and random.random() < 0.4:
        t = f"{nome}, " + t[0].lower() + t[1:]
    return t


def para_fala(texto):
    """Texto do Earl do jeito que a voz do Windows lê bem (metros, horas, sem símbolos)."""
    t = texto or ""
    t = re.sub(r"~\s*", "cerca de ", t)
    t = re.sub(r"(\d+)h00\b", r"\1 horas", t)
    t = re.sub(r"(\d+)h(\d\d)\b", r"\1 e \2", t)
    t = re.sub(r"(\d+)h[–-](\d+)h", r"das \1 às \2 horas", t)
    t = re.sub(r"(\d+)\s*h do jogo", r"\1 horas do jogo", t)
    t = re.sub(r"(\d+)\s*m\b", r"\1 metros", t)
    t = t.replace("min reais", "minutos").replace("–", " a ").replace("·", ",")
    t = t.replace("(", ", ").replace(")", "")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s+([,.:;])", r"\1", t)
    t = re.sub(r",\s*([,.])", r"\1", t)
    return t.strip()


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
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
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
                                 titulo="Ponto da tocaia mudou", sub=e.get("especie_nome"), icone="trilha", card=False)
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
        c.emboscada_ativa = None
        c.dados.pop("emboscada", None)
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
    morto (a carcaça continua sendo um animal do jogo). Para a voz, quem você já abateu não conta mais."""
    mortos = {str(x.get("id")) for x in ((getattr(c, "dados", None) or {}).get("abates") or [])[-60:]}
    return [a for a in vivos if str(a.get("id")) not in mortos] if mortos else list(vivos)


def vigiar_chegada_emboscada(c):
    """02/12: com uma tocaia ativa, avisa (voz e card) quando um animal da espécie alvo se aproxima da zona
    (a menos de 250 m) e quando chega nela (a menos de 60 m). Um aviso por animal e por etapa; se ele se afastar
    (mais de 400 m), o próximo retorno avisa de novo. Usa os animais que o jogo mostra perto de você."""
    e = getattr(c, "emboscada_ativa", None)
    if not e or not isinstance(e.get("zona"), dict) or e.get("missao"):
        return []                             # missão do Earl: quem avisa é vigiar_alvo_tocaia (o animal da missão)
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        return []
    vistos = getattr(c, "_emb_chegada", None)
    if not vistos or vistos.get("_plano") != e.get("criada"):
        vistos = c._emb_chegada = {"_plano": e.get("criada")}
    pos = (c.estado or {}).get("pos")
    z, nome = e["zona"], e.get("especie_nome") or "O animal"
    out = []
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or not _mesma(a.get("especie"), e.get("especie")):
            continue
        id_ = str(a.get("id"))
        d = _dist(a, z)
        etapa = 2 if d < 60 else 1 if d < 250 else 0
        antes = vistos.get(id_, 0)
        if d > 400:
            vistos[id_] = 0
            continue
        if etapa <= antes:
            continue
        vistos[id_] = etapa
        rumo = _rumo_nome(_rumo_bussola(z, a))
        de_voce = f" Está a {round(_dist(pos, a))} m de você." if isinstance(pos, dict) else ""
        if etapa == 2:
            registrar_tocaia(c, e, True, "o bando chegou")
            out.append((f"{nome} chegou à zona da tocaia.{de_voce} Prepare o tiro.", "Chegou à zona"))
        else:
            out.append((f"{nome} se aproximando da zona, a {round(d)} m, pelo lado {rumo}.{de_voce}", "Animal se aproximando"))
    return out[:2]


COMP_PT = {"Eating": "comendo", "EatWalking": "comendo e andando", "Walking": "andando", "Running": "correndo",
           "Sniffing": "farejando", "SniffWalking": "farejando", "Ruminating": "ruminando", "Sitting": "sentado",
           "Cleaning": "se limpando", "Scratching": "se coçando", "Sleeping": "dormindo", "Resting": "descansando",
           "Drinking": "bebendo", "Lying": "deitado", "Standing": "parado", "Idle": "parado", "Idling": "parado"}
PREDADOR_CHAVE = ("Cougar", "Bear", "Wolf", "Coyote", "Lynx", "Bobcat", "Fox")


def _lado_de_voce(c, pos, alvo):
    """Lado em relação para onde você está olhando (yaw do jogo: positivo = à direita)."""
    yaw = (c.estado or {}).get("yaw")
    if not isinstance(yaw, (int, float)):
        return "pelo lado " + _rumo_nome(_rumo_bussola(pos, alvo))
    ang = math.degrees(math.atan2(alvo["y"] - pos["y"], alvo["x"] - pos["x"]))
    rel = (ang - yaw + 540) % 360 - 180
    lado = "à direita" if rel > 0 else "à esquerda"
    r = abs(rel)
    if r < 25:
        return "à sua frente"
    if r < 70:
        return "à frente, " + lado
    if r < 115:
        return lado
    if r < 155:
        return "atrás, " + lado
    return "atrás de você"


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
    aid = str(((m or {}).get("cond") or {}).get("alvo_id") or ((m or {}).get("cond") or {}).get("campanha_alvo") or "")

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
    if any(susto(a) for a in perto):
        return "Algo assustou o bando."
    if any(_dist(a, z) < 120 for a in perto):
        return "O bando já está na zona."
    if any(indo(a) for a in perto if _dist(a, z) >= 120):
        return "O bando ainda está indo para a zona."
    return "Nenhum bicho está indo para a zona agora."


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
    frases = ["Chegou na tocaia.", _frase_vento(c, pos, e), _frase_bicho_tocaia(c, e, vivos)]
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
    fr = [f"A tocaia é na zona de {tipo}" + (f" de {nome}" if nome else "")]
    if isinstance(pos, dict):
        fr[0] += f", a {round(_dist(pos, esp_pt) / 10) * 10} metros de você, para o {_rumo_nome(_rumo_bussola(pos, esp_pt))}"
    fr[0] += "."
    alvo = (m.get("cond") or {}).get("alvo_id")
    if alvo is not None:
        zz, motivo = zona_do_alvo(c, alvo, e.get("especie"))
        if zz is not None and _dist(zz, z) < 5:
            fr.append("O veterano está indo para lá." if motivo == "indo" else "O veterano está lá agora.")
    fr.append(f"Espere do lado {_rumo_nome(_rumo_bussola(z, esp_pt))} da zona, com o vento a favor.")
    if e.get("viagem"):
        fr.append(f"Viagem rápida até {e['viagem']}.")
    return " ".join(fr)


def vigiar_chamariz(c):
    """02/12 (usuário: "tem que entender quando eu uso chamariz e dizer se teve efeito no animal ou no bando").
    O mod lê o item na sua mão (arma_mao.json): com um chamador (B_CallerInstance_*) na mão começa uma janela de
    escuta. Bicho que passa a andar até onde você está (o trecho que o jogo mostra termina a até 70 m de você,
    vindo de mais longe) respondeu: avisa uma vez quem veio (o alvo da missão primeiro), de quanto longe, de que
    lado e quantos do bando vieram junto. Sem resposta 90 s depois de guardar o chamador: avisa também.
    Devolve [(texto, título)].
    02/12 22h56 (usuário): só nas missões de tocaia (tocaia em uso ligada a uma missão aceita). Fora disso, calado."""
    pos = (c.estado or {}).get("pos")
    if not isinstance(pos, dict):
        return []
    e_m = getattr(c, "emboscada_ativa", None) or {}
    if not e_m.get("missao") or not any(m.get("id") == e_m["missao"] and m.get("status") == "ativa"
                                        for m in (c.dados or {}).get("missoes") or []):
        c.__dict__.pop("_chamariz", None)
        return []
    agora = time.time()
    st = c.__dict__.setdefault("_chamariz", {"ativo": False, "desde": 0, "ultimo_na_mao": 0, "pos": None,
                                             "responderam": {}, "avisado": False, "sem_resposta": False})
    try:
        am = c.cache.json(c.caminho("arma_mao.json"), None) or {}
    except Exception:
        am = {}
    na_mao = "Caller" in str(am.get("classe") or "") or "Caller" in str(am.get("item") or "")
    if na_mao:
        if not st["ativo"] or agora - st["ultimo_na_mao"] > 120:
            st.update(ativo=True, desde=agora, responderam={}, avisado=False, sem_resposta=False)
        st["ultimo_na_mao"], st["pos"] = agora, {"x": pos["x"], "y": pos["y"]}
    if not st["ativo"]:
        return []
    if agora - st["ultimo_na_mao"] > 240:
        st["ativo"] = False
        return []
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        return []
    ponto = st["pos"] or pos
    for a in vivos:
        if not isinstance(a.get("x"), (int, float)) or not isinstance(a.get("dx"), (int, float)) or a.get("alerta"):
            continue
        fim = _dist({"x": a["dx"], "y": a["dy"]}, ponto)
        d = _dist(a, pos)
        if fim <= 70 and d > 70 and str(a.get("id")) not in st["responderam"]:
            st["responderam"][str(a.get("id"))] = {"d": d, "especie": a.get("especie"), "a": a}
    out = []
    if st["responderam"] and not st["avisado"]:
        st["avisado"] = True
        e = getattr(c, "emboscada_ativa", None) or {}
        m = next((m for m in (c.dados or {}).get("missoes") or [] if m.get("id") == e.get("missao")), None) if e.get("missao") else None
        aid = str(((m or {}).get("cond") or {}).get("alvo_id") or "")
        r = st["responderam"]
        if aid and aid in r:
            q = r[aid]
            quem = "o veterano" if (m or {}).get("urgente") else "o alvo da missão"
        else:
            q = min(r.values(), key=lambda v: v["d"])
            quem = "um " + ((nome_especie(q["especie"]) or "animal").lower())
        junto = sum(1 for k, v in r.items() if v is not q and _mesma(v["especie"], q["especie"]))
        out.append((f"O chamariz funcionou: {quem} está vindo até você, a {round(q['d'])} metros, {_lado_de_voce(c, pos, q['a'])}"
                    + (f", com mais {junto} do bando" if junto else "") + ". Fique parado e não chame de novo.",
                    "Chamariz funcionou"))
    elif not st["responderam"] and not st["sem_resposta"] and not na_mao and agora - st["ultimo_na_mao"] > 90:
        st["sem_resposta"] = True
        out.append(("Nenhum bicho respondeu ao chamariz até agora.", "Chamariz sem resposta"))
    return out


def vigiar_alvo_tocaia(c):
    """02/12 (pedido do usuário: "esse tipo de leitura o app deve fazer e avisar por voz"): com a tocaia em uso, lê
    no jogo o alvo e avisa quando muda o que ele está fazendo:
    - missão do Earl: o animal da missão (id) — saiu da zona, voltando para a zona, vindo na sua direção (com a
      distância e o lado), a 150/100/60 m de você, se afastando, sumiu da leitura;
    - tocaia comum: animal da espécie vindo na sua direção (fora da zona) a menos de 200 m.
    Sempre diz se o vento leva o seu cheiro até ele. No máximo um aviso a cada 10 s. Devolve [(texto, título)]."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not isinstance(e.get("zona"), dict) or not isinstance(pos, dict):
        return []
    agora = time.time()
    st = getattr(c, "_alvo_vigia", None)
    if not st or st.get("_plano") != e.get("criada"):
        st = c._alvo_vigia = {"_plano": e.get("criada"), "ids": {}, "ultimo": 0}
    if agora - st["ultimo"] < 10:
        return []
    try:
        vivos = _sem_abatidos(c, (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or [])
    except Exception:
        return []
    vp = _vento_para(c)
    z = e["zona"]
    nome = (e.get("especie_nome") or "O animal")
    alvo_id = None
    if e.get("missao"):
        m = next((m for m in (c.dados or {}).get("missoes") or [] if m.get("id") == e["missao"] and m.get("status") == "ativa"), None)
        alvo_id = str(((m or {}).get("cond") or {}).get("alvo_id")) if m else None
        # 02/12 (usuário: "a voz tem que entender que eu abati o veado", e falou que ele se afastava a 2000 m):
        # alvo já abatido não é mais acompanhado
        if alvo_id and alvo_id in {str(x.get("id")) for x in ((c.dados or {}).get("abates") or [])[-60:]}:
            return []

    def cheiro(a):
        return " Cuidado: o vento leva o seu cheiro até ele." if vp is not None and _cheiro_chega(pos, a, vp, alcance=400) \
            else " O vento está a seu favor."

    def lado(a):
        return _rumo_nome(_rumo_bussola(pos, a))

    out = []
    if alvo_id:
        a = next((x for x in vivos if str(x.get("id")) == alvo_id and isinstance(x.get("x"), (int, float))), None)
        s = st["ids"].setdefault(alvo_id, {"na_zona": None, "mov": None, "volta": False, "marcos": set(), "visto": agora,
                                            "sumiu": False, "vindo_ts": 0, "vindo_d": 1e9})
        nm = f"O {nome.lower()} da missão"
        if not a:
            if not s["sumiu"] and s["na_zona"] is not None and agora - s["visto"] > 30:
                s["sumiu"] = True
                out.append((f"{nm} saiu da leitura do jogo, a mais de 750 metros de você.", "Alvo fora de vista"))
        else:
            s["visto"], s["sumiu"] = agora, False
            dz, dv = _dist(a, z), _dist(a, pos)
            mz, mv = _movimento(c, alvo_id, z), _movimento(c, alvo_id, pos)
            vz = mz[1] if mz else 0.0
            vv = mv[1] if mv else 0.0
            frases, titulo = [], None
            # 1) entrou/saiu da zona (60 m para dentro, 80 m para fora)
            na = dz < 60 if s["na_zona"] is None else (dz < 60 if not s["na_zona"] else dz < 80)
            if s["na_zona"] is not None and na != s["na_zona"]:
                if na:
                    registrar_tocaia(c, e, True, "o alvo chegou")
                    frases.append(f"{nm} voltou para a zona, a {round(dv)} metros de você.")
                    titulo = "Alvo na zona"
                else:
                    frases.append(f"{nm} saiu da zona, está a {round(dz)} metros dela e a {round(dv)} de você, ao {lado(a)}.")
                    titulo = "Alvo saiu da zona"
                s["volta"] = False
            s["na_zona"] = na
            # 2) vindo na sua direção / se afastando (fora da zona)
            mov = "vindo" if vv > 0.3 and dv < 400 else "afastando" if vv < -0.3 else s["mov"]
            if not na and mov != s["mov"]:
                if mov == "vindo" and (agora - s["vindo_ts"] > 60 or dv < s["vindo_d"] - 40):
                    frases.append(f"{'Ele' if frases else nm} está vindo na sua direção, a {round(dv)} metros, ao {lado(a)}.")
                    titulo = titulo or "Alvo vindo para você"
                    s["vindo_ts"], s["vindo_d"] = agora, dv
                    s["marcos"].update(k for k in (60, 100, 150) if dv < k + 10 and k >= 100)
                elif mov == "afastando" and s["mov"] == "vindo":
                    if dv <= 60:
                        mov = "vindo"                 # ainda colado em você: espera ele abrir distância para avisar
                    else:
                        frases.append(f"{'Ele' if frases else nm} está se afastando, a {round(dv)} metros de você, ao {lado(a)}.")
                        titulo = titulo or "Alvo se afastando"
            s["mov"] = mov
            # 3) voltando para a zona. 02/12 (usuário: "o app tinha dito que ele estava voltando pra zona aqui" e ele foi
            # para outra): com a leitura do jogo, só conta se os trechos que ele anda apontam para ESTA zona; a
            # aproximação pela trilha (passos de farejar, comer andando) não basta.
            if tem_leitura_destino(c, alvo_id):
                zi = indo_para(c, alvo_id, e.get("especie"))
                vindo_zona = zi is not None and _dist(zi, z) < 5
            else:
                vindo_zona = vz > 0.3
            if not na and vindo_zona and not s["volta"] and mov != "vindo":
                s["volta"] = True
                frases.append(f"{'Ele' if frases else nm} está voltando para a zona, a {round(dz)} metros dela.")
                titulo = titulo or "Alvo voltando"
            elif not vindo_zona and (tem_leitura_destino(c, alvo_id) or vz < 0):
                s["volta"] = False
            # 4) chegando perto de você: 150, 100 e 60 m (cada marco uma vez; vale de novo se ele se afastar)
            if mov == "vindo" and not na:
                for marco in (60, 100, 150):
                    if dv < marco and marco not in s["marcos"]:
                        s["marcos"].update(k for k in (60, 100, 150) if k >= marco)
                        if not frases:
                            frases.append(f"{nm} a {round(dv)} metros de você, ao {lado(a)}.")
                            if marco == 60:
                                frases.append("Prepare o tiro.")
                            titulo = "Alvo chegando"
                        break
            for marco in (60, 100, 150):
                if dv > marco + 60:
                    s["marcos"].discard(marco)
            if frases:
                if mov == "vindo" or dv < 200:
                    frases.append(cheiro(a).strip())
                out.append((" ".join(frases), titulo))
    else:
        for a in vivos:
            if not isinstance(a.get("x"), (int, float)) or not _mesma(a.get("especie"), e.get("especie")):
                continue
            id_ = str(a.get("id"))
            dv = _dist(a, pos)
            mv = _movimento(c, id_, pos)
            s = st["ids"].setdefault(id_, {"avisou": False})
            if dv > 300:
                s["avisou"] = False
                continue
            if not s["avisou"] and dv < 200 and _dist(a, z) > 80 and mv and mv[1] > 0.3:
                s["avisou"] = True
                out.append((f"{nome} vindo na sua direção, a {round(dv)} metros, ao {lado(a)}.{cheiro(a)}", "Animal vindo para você"))
                break
    if out:
        st["ultimo"] = agora
    return out[:1]


def card_alvo(c):
    """02/12 (em teste, a pedido do usuário): card pequeno no jogo com o alvo da missão do Earl em uso:
    distância, lado e vento. Sai a cada ~15 s enquanto ele está a até 400 m e algo mudou (≥15 m ou outro lado).
    Devolve (titulo, sub, linhas) ou None."""
    e = getattr(c, "emboscada_ativa", None)
    pos = (c.estado or {}).get("pos")
    if not e or not e.get("missao") or not isinstance(pos, dict):
        return None
    m = next((m for m in (c.dados or {}).get("missoes") or [] if m.get("id") == e["missao"] and m.get("status") == "ativa"), None)
    if not m:
        return None
    alvo = str((m.get("cond") or {}).get("alvo_id"))
    try:
        vivos = (c.cache.json(c.caminho("animais.json"), None) or {}).get("animais") or []
    except Exception:
        return None
    a = next((x for x in vivos if str(x.get("id")) == alvo and isinstance(x.get("x"), (int, float))), None)
    if not a:
        return None
    d = _dist(a, pos)
    if d > 400:
        return None
    agora = time.time()
    st = c.__dict__.setdefault("_card_alvo", {"ts": 0, "d": None, "lado": None})
    lado = _rumo_nome(_rumo_bussola(pos, a))
    if agora - st["ts"] < 15 or agora - getattr(c, "_aviso_card_em", 0) < 9:
        return None
    if st["d"] is not None and abs(st["d"] - d) < 15 and st["lado"] == lado:
        return None
    st.update(ts=agora, d=d, lado=lado)
    vp = _vento_para(c)
    vento = "leva seu cheiro até ele!" if vp is not None and _cheiro_chega(pos, a, vp, alcance=400) else "a favor"
    mv = _movimento(c, alvo, pos)
    indo = "vindo para você" if mv and mv[1] > 0.3 else "se afastando" if mv and mv[1] < -0.3 else "parado ou de lado"
    return ("Alvo da missão", e.get("especie_nome") or "",
            [("Distância", f"{round(d)} m"), ("Lado", lado), ("Movimento", indo), ("Vento", vento)])


# ------------------------------------------------------------------ 96: dossiê (só animais já vistos)
def dossie(c, id_):
    id_ = str(id_)
    avs = [a for a in c.dados.get("avistamentos") or [] if str(a.get("id")) == id_]
    marc = (c.dados.get("marcados") or {}).get(id_)
    abat = next((a for a in c.dados.get("abates") or [] if str(a.get("id")) == id_), None)
    if not avs and not marc and not abat:
        return {"ok": False, "erro": "Você ainda não viu este animal."}
    base = dict(marc or {})
    if avs:
        base.update({k: v for k, v in avs[-1].items() if v is not None})
    esp = base.get("especie") or (abat or {}).get("especie")
    reserva = base.get("reserva") or (abat or {}).get("reserva")
    vistos = [{"dia": a.get("dia"), "hora": a.get("hora"), "genetica": a.get("genetica"), "x": (a.get("pos") or {}).get("x"),
               "y": (a.get("pos") or {}).get("y")} for a in avs[-20:]]
    out = {"ok": True, "id": id_, "especie": esp, "especie_nome": nome_especie(esp), "sexo": base.get("sexo"),
           "reserva": extras.nome_mapa(reserva or ""), "potencial": base.get("potencial"), "genetica": base.get("genetica"),
           "idade_dias": base.get("idade_dias"), "lendario": bool(base.get("lendario")), "vezes": len(avs), "vistos": vistos,
           "primeiro_dia": min((a.get("dia") for a in avs if a.get("dia") is not None), default=None),
           "abatido": bool(abat), "abate": abat and {k: abat.get(k) for k in ("dia_jogo", "distancia_m", "pontos_trofeu", "medalha_nivel", "peso_kg", "ts")}}
    try:
        out["classe"] = c.classe_idade(dict(base, reserva=reserva))
    except Exception:
        pass
    horas = sorted({int(a["hora"]) for a in avs if isinstance(a.get("hora"), (int, float))})
    out["horarios"] = c.faixas_horas(horas)
    pop = c.pop_aqui(reserva) if reserva else None
    if pop:
        try:
            a = pop["animais"].get(int(id_))
        except (ValueError, TypeError):
            a = None
        out["vivo"] = a is not None if not abat else False
        if a:
            membros = populacao.bando_de(pop, int(id_), a["especie"]) or []
            out["bando"] = {"n": len(membros), "machos": sum(1 for b in membros if b["sexo"] == 0),
                            "femeas": sum(1 for b in membros if b["sexo"] == 1),
                            "melhor_macho": max((b["potencial"] for b in membros if b["sexo"] == 0), default=None)}
            mat = maturacao_animal(c, pop, a)
            if mat:
                out["maturacao"] = mat
            out["idade_dias"] = a.get("idade_dias")
    if avs and avs[-1].get("pos") and reserva == c.nivel():
        out["zonas"] = zonas_do_animal(c, avs[-1]["pos"], esp)
    return out


def dossies(c):
    """Lista curta dos animais que você já viu (para a aba)."""
    vistos = {}
    for a in c.dados.get("avistamentos") or []:
        k = str(a.get("id"))
        v = vistos.setdefault(k, {"id": k, "especie": a.get("especie"), "sexo": a.get("sexo"), "vezes": 0, "reserva": a.get("reserva")})
        v["vezes"] += 1
        v["ultimo_dia"], v["potencial"] = a.get("dia"), a.get("potencial")
    mortos = {str(a.get("id")) for a in c.dados.get("abates") or []}
    out = []
    for v in vistos.values():
        v["especie_nome"] = nome_especie(v["especie"])
        v["reserva_nome"] = extras.nome_mapa(v.get("reserva") or "")
        v["abatido"] = v["id"] in mortos
        out.append(v)
    out.sort(key=lambda v: (-(v.get("ultimo_dia") or 0), -(v["vezes"])))
    return out[:300]


# ------------------------------------------------------------------ 97: calendário de maturação
def _proxima_virada(dia):
    d = dia + 1
    while (d - 1) % DIAS_TEMPORADA:
        d += 1
    return d


def maturacao_animal(c, pop, a):
    maior = populacao._maiores(pop).get(a["especie"])
    if not maior or a.get("sexo") != 0:
        return None
    alvo = 0.78 * maior                      # "Adulto maduro" (régua do app)
    idade = a.get("idade_dias") or 0
    if idade >= alvo:
        return {"maduro": True}
    anos = math.ceil((alvo - idade) / 365)
    dia = c.dados.get("dia_jogo", 0)
    dia_mat = _proxima_virada(dia) + (anos - 1) * DIAS_TEMPORADA
    return {"maduro": False, "anos": anos, "dia": dia_mat}


def calendario(c, nivel=None):
    nv = nivel or c.nivel()
    pop = c.pop_aqui(nv)
    if not pop:
        return {"ok": False, "erro": "O censo desta reserva ainda não foi lido (aparece quando o jogo salvar)."}
    dia = c.dados.get("dia_jogo", 0)
    por_dia = {}
    vistos = {str(a.get("id")) for a in c.dados.get("avistamentos") or []}
    for a in pop["animais"].values():
        if a.get("sexo") != 0 or (a.get("potencial") or 0) < 0.55:
            continue
        m = maturacao_animal(c, pop, a)
        if not m or m.get("maduro") or m["dia"] - dia > 40:
            continue
        item = {"id": a["id"], "especie": a["especie"], "especie_nome": nome_especie(a["especie"]), "pot": a["potencial"],
                "lendario": bool(a.get("lendario")), "visto": str(a["id"]) in vistos}
        por_dia.setdefault(m["dia"], []).append(item)
    dias = []
    for d in sorted(por_dia):
        l = sorted(por_dia[d], key=lambda x: -x["pot"])
        por_esp = {}
        for x in l:
            por_esp.setdefault(x["especie_nome"], []).append(x)
        dias.append({"dia": d, "faltam": d - dia, "especies": [{"nome": n, "n": len(v), "melhor": v[0]["pot"], "animais": v[:5]}
                                                               for n, v in sorted(por_esp.items(), key=lambda kv: -kv[1][0]["pot"])]})
    return {"ok": True, "dia": dia, "dias": dias[:12],
            "nota": f"Estimativa: o jogo envelhece os animais um ano a cada {DIAS_TEMPORADA} dias. Machos com potencial de 55% ou mais que viram adulto maduro (a idade boa de troféu)."}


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
    MED = {1: ("BRONZE", (176, 112, 60)), 2: ("PRATA", (190, 196, 204)), 3: ("OURO", (214, 178, 74)), 4: ("DIAMANTE", (150, 214, 236))}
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
def copiar_save(c, pasta_destino, guardar=12):
    """Copia o save do jogo (saveslot_N.sav e o saveslotinfo.sav) toda vez que ele muda, depois de 20 s parado
    (o jogo terminou de gravar). Guarda as `guardar` últimas cópias de cada slot. Não mexe no save original."""
    agora = time.time()
    if agora - getattr(c, "_save_visto", 0) < 30:
        return
    c._save_visto = agora
    base = os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "SaveGames")
    if not os.path.isdir(base):
        return
    feitas = c.dados.setdefault("copias_save", {})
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
                    velhas = sorted(f for f in os.listdir(dest) if f.startswith(prefixo))
                    for f in velhas[:-guardar]:
                        os.remove(os.path.join(dest, f))
                feitas[chave] = mt
                c.salvar_pendente = True
                print("cópia do save:", slot, carimbo)
            except Exception as e:
                print("cópia do save falhou:", e)
