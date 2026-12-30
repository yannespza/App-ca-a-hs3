"""Análise do censo da reserva (o save do jogo lido por populacao.py).

Guarda em dados["censo"][reserva]:
  ultimo     {id: [espécie, sexo, potencial, bando, lendário, chifre, idade, idade máxima]} do último save lido
  ultimo_ts  hora do save (mtime) já registrado
  fotos      uma por dia do jogo: {ts, dia, especies: {tag: [total, machos, femeas, pot_medio, lendarios, idade_media]}}
  eventos    mortes e animais novos entre um save e outro: {ts, dia, tipo, id, especie, sexo, pot, causa}
Daí saem: histórico e alertas, cotas pela população real, plano de abate por bando, nota de cada bando,
efeito do manejo (potencial ao longo do tempo), troféus/lendários/promessas e o relatório do ano.
"""
import genetica
import populacao
import dia_reserva

FOTOS_MAX = 120
EVENTOS_MAX = 1500


# ------------------------------------------------------------------ registro (um save novo)
def compactar(pop):
    return {str(a["id"]): [a["especie"], a["sexo"], a["potencial"], a["bando"], 1 if a.get("lendario") else 0,
                           a.get("chifre"), a["idade_dias"], a.get("vida_max")] for a in pop["animais"].values()}


def _foto(pop, dia):
    por = {}
    for a in pop["animais"].values():
        e = por.setdefault(a["especie"], [0, 0, 0, 0.0, 0, 0])
        e[0] += 1
        e[1 if a["sexo"] == 0 else 2] += 1
        e[3] += a["potencial"]
        e[4] += 1 if a.get("lendario") else 0
        e[5] += a.get("idade_dias") or 0          # 13/12: idade média (gráfico da aba Abates × reserva)
    for e in por.values():
        e[3] = round(e[3] / e[0], 4) if e[0] else None
        e[5] = round(e[5] / e[0]) if e[0] else None
    return {"ts": pop["mtime"], "dia": dia, "especies": por}


def limpar_pequenos(r):
    """14/12: tira do censo gravado a caça pequena (não fica no save: as entradas e saídas dela eram nascimentos e
    mortes falsos). Devolve quantos eventos saíram."""
    if not r:
        return 0
    p = populacao.pequeno_fora_do_save
    antes = len(r.get("eventos") or [])
    r["eventos"] = [e for e in r.get("eventos") or [] if not p(e.get("especie"))]
    for f in r.get("fotos") or []:
        for t in [t for t in (f.get("especies") or {}) if p(t)]:
            del f["especies"][t]
    if r.get("ultimo"):
        r["ultimo"] = {i: v for i, v in r["ultimo"].items() if not p(v[0])}
    return antes - len(r["eventos"])


def registrar(reg, reserva, pop, dia, abates_ids):
    """Compara o save novo com o anterior. Devolve a lista de eventos novos ([] se o save é o mesmo)."""
    r = reg.setdefault(reserva, {"fotos": [], "eventos": []})
    limpar_pequenos(r)
    if r.get("ultimo_ts") == pop["mtime"]:
        return []
    novo = compactar(pop)
    ev = []
    velho = r.get("ultimo")
    if velho:
        for i in set(velho) - set(novo):
            v = velho[i]
            ev.append({"ts": pop["mtime"], "dia": dia, "tipo": "morte", "id": int(i), "especie": v[0], "sexo": v[1],
                       "pot": v[2], "causa": "abate" if int(i) in abates_ids else "natural",
                       "idade": v[6] if len(v) > 6 else None,        # 13/12: idade ao morrer (aba Abates × reserva)
                       "vida_max": v[7] if len(v) > 7 else None})    # 19/12: idade em que morre de velho (jornal)
        for i in set(novo) - set(velho):
            v = novo[i]
            ev.append({"ts": pop["mtime"], "dia": dia, "tipo": "novo", "id": int(i), "especie": v[0], "sexo": v[1],
                       "pot": v[2], "idade": v[6]})
    r["ultimo"], r["ultimo_ts"] = novo, pop["mtime"]
    f = _foto(pop, dia)
    if r["fotos"] and r["fotos"][-1]["dia"] == dia:
        r["fotos"][-1] = f
    else:
        r["fotos"].append(f)
    del r["fotos"][:-FOTOS_MAX]
    r["eventos"].extend(ev)
    del r["eventos"][:-EVENTOS_MAX]
    return ev


RENOVACAO_MIN = 10   # animais novos numa mesma leitura do save para contar como renovação da população


def renovacoes(r, nome, minimo=RENOVACAO_MIN, eventos=None):
    """12/12 (usuário: "já temos avisos de quantos animais nasceram?"): o jogo não faz nascer filhote um a um. Quando
    o ano do jogo vira, tira os velhos (morte natural) e põe animais novos já com 1, 2 ou 3 anos (cópias do save: Colorado
    06->08/12 +275 / -258; Texas 08->10/12 +48 / -58). Agrupa os eventos do censo por leitura do save (mesmo ts) e
    devolve as leituras com pelo menos `minimo` novos, da mais nova para a mais velha."""
    por = {}
    for e in (eventos if eventos is not None else (r or {}).get("eventos", [])):
        g = por.setdefault(e.get("ts"), {"ts": e.get("ts"), "dia": e.get("dia"), "novos": {}, "naturais": {}, "abates": 0})
        if e["tipo"] == "novo":
            g["novos"][e["especie"]] = g["novos"].get(e["especie"], 0) + 1
        elif e.get("causa") == "natural":
            g["naturais"][e["especie"]] = g["naturais"].get(e["especie"], 0) + 1
        else:
            g["abates"] += 1
    saida = []
    for g in sorted(por.values(), key=lambda g: -(g["ts"] or 0)):
        n = sum(g["novos"].values())
        if n < minimo:
            continue
        lista = lambda d: [{"especie": t, "especie_nome": nome(t), "n": k} for t, k in sorted(d.items(), key=lambda x: -x[1])]
        saida.append({"ts": g["ts"], "dia": g["dia"], "novos": n, "naturais": sum(g["naturais"].values()), "abates": g["abates"],
                      "novos_especies": lista(g["novos"]), "naturais_especies": lista(g["naturais"])})
    return saida


def reclassificar(r, abates_ids):
    """Uma morte marcada como natural que depois aparece nos seus abates passa a ser abate."""
    for e in (r or {}).get("eventos", []):
        if e["tipo"] == "morte" and e.get("causa") == "natural" and e["id"] in abates_ids:
            e["causa"] = "abate"


# ------------------------------------------------------------------ histórico, movimento e alertas
def historico(r, nome):
    """Série por espécie (dia, total, potencial médio), para os gráficos."""
    series = {}
    for f in (r or {}).get("fotos", []):
        for t, e in f["especies"].items():
            series.setdefault(t, []).append([f["dia"], e[0], e[3]])
    return [{"especie": t, "especie_nome": nome(t), "pontos": p} for t, p in series.items()]


def movimento(r, nome, dia_ini=None):
    """Por espécie: novos, mortes naturais e abates (desde dia_ini, ou tudo)."""
    por = {}
    for e in (r or {}).get("eventos", []):
        if dia_ini is not None and (e.get("dia") or 0) < dia_ini:
            continue
        m = por.setdefault(e["especie"], {"especie": e["especie"], "especie_nome": nome(e["especie"]),
                                          "novos": 0, "naturais": 0, "abates": 0})
        if e["tipo"] == "novo":
            m["novos"] += 1
        elif e.get("causa") == "abate":
            m["abates"] += 1
        else:
            m["naturais"] += 1
    return sorted(por.values(), key=lambda m: -(m["novos"] + m["naturais"] + m["abates"]))


def _foto_antiga(fotos, dias=3):
    """A foto de pelo menos `dias` dias atrás (ou a mais antiga)."""
    if len(fotos) < 2:
        return None
    hoje = fotos[-1]["dia"]
    velhas = [f for f in fotos[:-1] if hoje - f["dia"] >= dias]
    return velhas[-1] if velhas else fotos[0]


def alertas(r, nome, grupo_de, predadores):
    """Espécies caindo 20%+ e predadores subindo 20%+ (em relação a uns dias atrás)."""
    fotos = (r or {}).get("fotos", [])
    antes = _foto_antiga(fotos)
    if not antes:
        return []
    agora, saida = fotos[-1], []
    for t, e in agora["especies"].items():
        a = antes["especies"].get(t)
        if not a or a[0] < 8 or grupo_de(t) in predadores:
            continue
        var = (e[0] - a[0]) / a[0]
        if var <= -0.20:
            saida.append({"tipo": "queda", "especie": t, "especie_nome": nome(t), "de": a[0], "para": e[0],
                          "variacao": round(var, 3), "desde_dia": antes["dia"],
                          "texto": f"{nome(t)} caiu {round(-var * 100)}% ({a[0]} → {e[0]}) desde o dia {dia_reserva.dia(antes['dia'])}"})
    pa = sum(a[0] for t, a in antes["especies"].items() if grupo_de(t) in predadores)
    pn = sum(e[0] for t, e in agora["especies"].items() if grupo_de(t) in predadores)
    if pa >= 8 and (pn - pa) / pa >= 0.20:
        saida.append({"tipo": "predadores", "de": pa, "para": pn, "variacao": round((pn - pa) / pa, 3), "desde_dia": antes["dia"],
                      "texto": f"Predadores subiram {round((pn - pa) / pa * 100)}% ({pa} → {pn}) desde o dia {dia_reserva.dia(antes['dia'])}"})
    return saida


# ------------------------------------------------------------------ efeito do manejo
def efeito(r, nome, dia_ini=None):
    """Potencial médio de cada espécie: na primeira foto (ou no início do ano) e agora."""
    fotos = (r or {}).get("fotos", [])
    if len(fotos) < 2:
        return []
    base = next((f for f in fotos if dia_ini is None or f["dia"] >= dia_ini), fotos[0])
    agora, saida = fotos[-1], []
    if base is agora:
        return []
    for t, e in agora["especies"].items():
        b = base["especies"].get(t)
        if b and b[3] is not None and e[3] is not None and e[0] >= 3:
            saida.append({"especie": t, "especie_nome": nome(t), "antes": b[3], "agora": e[3],
                          "delta": round(e[3] - b[3], 4), "desde_dia": base["dia"]})
    saida.sort(key=lambda x: -x["delta"])
    return saida


# ------------------------------------------------------------------ cotas pela população real
def cotas(pop, ini_resumo, abates, nome):
    """Cota do ano por espécie: 15% dos machos adultos + 5% das fêmeas adultas, pela população do início do ano
    (ou a de agora, se o ano começou antes do censo). Mínimo 1 para espécies com 5 ou mais animais."""
    base = {}
    if ini_resumo:
        for t, v in ini_resumo.items():
            base[t] = v
    elif pop:
        maior = populacao._maiores(pop)
        for a in pop["animais"].values():
            v = base.setdefault(a["especie"], [0, 0, 0])
            v[0] += 1
            if populacao.faixa(a["idade_dias"], maior.get(a["especie"])) != "jovem":
                v[1 if a["sexo"] == 0 else 2] += 1
    feitos = {}
    for a in abates:
        if a.get("especie"):
            feitos[a["especie"]] = feitos.get(a["especie"], 0) + 1
    saida = []
    for t in set(base) | set(feitos):
        total, ma, fa = base.get(t, [0, 0, 0])
        cota = int(round(0.15 * ma + 0.05 * fa))
        if total >= 5:
            cota = max(1, cota)
        f = feitos.get(t, 0)
        saida.append({"tag": t, "nome": nome(t), "contados": total, "cota": cota, "feitos": f, "fonte": "censo",
                      "situacao": "estourou" if f > cota else "no limite" if f == cota and cota else "ok"})
    saida.sort(key=lambda x: (x["situacao"] != "estourou", -x["feitos"], -x["cota"], x["nome"] or ""))
    return saida


def base_cotas(pop):
    """[total, machos adultos, fêmeas adultas] por espécie, para guardar no início do ano."""
    if not pop:
        return None
    maior, base = populacao._maiores(pop), {}
    for a in pop["animais"].values():
        v = base.setdefault(a["especie"], [0, 0, 0])
        v[0] += 1
        if populacao.faixa(a["idade_dias"], maior.get(a["especie"])) != "jovem":
            v[1 if a["sexo"] == 0 else 2] += 1
    return base


# ------------------------------------------------------------------ bandos: plano de abate e nota
def _bandos(pop):
    populacao.bando_de(pop, next(iter(pop["animais"]), 0))   # monta o índice pop["_bandos"]
    return pop.get("_bandos") or {}


def nota_bando(membros, maior):
    """0–100: potencial médio (40), proporção de sexos perto de 1 macho para 2 fêmeas (30) e idades (30)."""
    n = len(membros)
    if not n:
        return 0
    pot = sum(a["potencial"] for a in membros) / n
    m = sum(1 for a in membros if a["sexo"] == 0)
    f = n - m
    if n == 1:
        sexo = 15
    else:
        r = m / f if f else 9
        sexo = max(0, 30 - abs(r - 0.5) * 30)
    fx = [populacao.faixa(a["idade_dias"], maior) for a in membros]
    jov, vel = fx.count("jovem") / n, fx.count("velho") / n
    idade = max(0, 30 - abs(jov - 0.25) * 40 - max(0, vel - 0.2) * 60)
    return int(round(min(100, pot * 40 / 0.7 if pot < 0.7 else 40) + sexo + idade))


def membro(a, pop, maior):
    mae = pop["animais"].get(a["mae"]) if a.get("mae") is not None else None
    return {"id": a["id"], "sexo": a["sexo"], "faixa": populacao.faixa(a["idade_dias"], maior),
            "classe": populacao.classe(a["idade_dias"], a["especie"], maior), "idade_dias": a["idade_dias"], "pot": a["potencial"],
            "chifre": a.get("chifre"), "lendario": bool(a.get("lendario")),
            "mae": None if a.get("mae") is None else ("viva" if mae else "morta")}


def plano(pop, nome):
    """Por espécie: bandos, o macho a abater (o pior, se 5 pontos abaixo do melhor) e o a proteger (o melhor)."""
    if not pop:
        return []
    maior = populacao._maiores(pop)
    por = {}
    for (t, b), membros in _bandos(pop).items():
        e = por.setdefault(t, {"especie": t, "especie_nome": nome(t), "bandos": 0, "abater": [], "proteger": [],
                               "notas": []})
        e["bandos"] += 1
        e["notas"].append({"bando": b, "nota": nota_bando(membros, maior.get(t)), "n": len(membros),
                           "pot": round(sum(a["potencial"] for a in membros) / len(membros), 3)})
        machos = sorted((a for a in membros if a["sexo"] == 0 and populacao.faixa(a["idade_dias"], maior.get(t)) != "jovem"),
                        key=lambda a: a["potencial"])
        if len(machos) >= 2 and machos[-1]["potencial"] - machos[0]["potencial"] >= 0.05:
            e["abater"].append({"id": machos[0]["id"], "pot": machos[0]["potencial"], "bando": b, "n": len(machos)})
            e["proteger"].append({"id": machos[-1]["id"], "pot": machos[-1]["potencial"], "bando": b})
    saida = []
    for e in por.values():
        e["notas"].sort(key=lambda x: -x["nota"])
        # ficha completa de cada bando (para abrir no painel)
        e["lista"] = sorted(({"bando": x["bando"], "nota": x["nota"], "n": x["n"], "pot": x["pot"],
                              "membros": [membro(m_, pop, maior.get(e["especie"])) for m_ in sorted(_bandos(pop)[(e["especie"], x["bando"])],
                                                                                       key=lambda m_: (m_["sexo"], -m_["potencial"]))]}
                             for x in e["notas"]), key=lambda x: x["bando"])
        e["nota_media"] = int(round(sum(x["nota"] for x in e["notas"]) / len(e["notas"]))) if e["notas"] else None
        e["melhores"], e["piores"] = e["notas"][:3], e["notas"][-3:][::-1] if len(e["notas"]) > 3 else []
        del e["notas"]
        e["abater"].sort(key=lambda x: x["pot"])
        saida.append(e)
    saida.sort(key=lambda e: (-len(e["abater"]), e["especie_nome"] or ""))
    return saida


# ------------------------------------------------------------------ troféus, lendários e promessas
def medalhas_do_sexo(e, sexo):
    """(faixas, pontos máximos) da espécie `e` (item de jogo_dados.json › especies) para o sexo do bicho (1 = fêmea).
    14/12 22h40 (usuário: "tava dando 30% de genética potencial, mas no abate deu prata"): a fêmea de veado-mula de
    69 pts ganhou prata no jogo e o app dizia "sem medalha", porque usava para todo bicho a tabela do MACHO (bronze 92,
    prata 147). O jogo tem uma tabela por sexo (Male e Female, FAnimalGenderData). Sem a da fêmea (dados do jogo
    ainda na versão antiga), vale a do macho, como antes."""
    e = e or {}
    if sexo == 1 and e.get("medalhas_femea"):
        return e["medalhas_femea"], e.get("medalha_max_femea") or e.get("medalha_max")
    return e.get("medalhas") or {}, e.get("medalha_max")


def nivel_medalha(faixas, pts):
    """0 sem medalha, 1 bronze, 2 prata, 3 ouro, 4 platina."""
    ordem = {"Bronze": 1, "Silver": 2, "Gold": 3, "Diamond": 4, "Platinum": 4}
    return max([ordem.get(k.split(".")[-1], 0) for k, v in (faixas or {}).items()
                if isinstance(v, (int, float)) and pts >= v], default=0)


def trofeu_estimado(a, med):
    """Pontos de troféu que ele daria HOJE. med = (ouro, acima_de_ouro, maximo). 29/12: pela genética de hoje (genetica.de)
    e pela reta dos abates; antes era potencial × máximo, que contava como pronto quem ainda não chegou ao auge."""
    if not med or not isinstance(med[2], (int, float)) or a.get("potencial") is None:
        return None
    g = genetica.de(a)
    return genetica.pontos(a.get("especie"), a.get("sexo"), g if g is not None else a["potencial"], med[2])


def e_lendario(a, med, faixa=None):
    """07/12 (usuário): "animal lendário somente se o troféu for ACIMA DE OURO. Genética ouro = potencial troféu apenas".
    Adulto (não jovem) com troféu estimado na faixa acima do ouro (Platina, "Platinum" no jogo)."""
    est = trofeu_estimado(a, med)
    return est is not None and isinstance(med[1], (int, float)) and est >= med[1] and faixa != "jovem"


def trofeus(pop, nome, medalhas=None):
    """medalhas(tag, sexo) -> (pontos do ouro, pontos acima do ouro, máximo) ou None. Lendário = troféu acima de ouro
    (07/12); a pelagem rara do jogo (LegendaryStatus) é outra coisa: fica em "raros"."""
    if not pop:
        return None
    maior = populacao._maiores(pop)
    adultos = [a for a in pop["animais"].values() if a["sexo"] == 0 and populacao.faixa(a["idade_dias"], maior.get(a["especie"])) != "jovem"]
    chave = lambda a: (a["potencial"], a.get("chifre") or 0)
    item = lambda a: {"id": a["id"], "especie": a["especie"], "especie_nome": nome(a["especie"]), "pot": a["potencial"],
                      "chifre": a.get("chifre"), "lendario": bool(a.get("lendario")), "bando": a["bando"],
                      "faixa": populacao.faixa(a["idade_dias"], maior.get(a["especie"])),
                      "classe": populacao.classe(a["idade_dias"], a["especie"], maior.get(a["especie"]))}
    top = sorted(adultos, key=chave, reverse=True)[:10]
    lend = [a for a in pop["animais"].values() if medalhas
            and e_lendario(a, medalhas(a["especie"], a.get("sexo")), populacao.faixa(a["idade_dias"], maior.get(a["especie"])))]
    raros = [a for a in pop["animais"].values() if a.get("lendario")]
    prom = sorted((a for a in pop["animais"].values() if a["sexo"] == 0 and a["potencial"] >= 0.7
                   and populacao.faixa(a["idade_dias"], maior.get(a["especie"])) == "jovem"), key=chave, reverse=True)[:10]
    return {"top": [item(a) for a in top], "lendarios": [dict(item(a), pontos_est=round(trofeu_estimado(a, medalhas(a["especie"], a.get("sexo")))))
                                                         for a in sorted(lend, key=chave, reverse=True)],
            "raros": [item(a) for a in raros], "promessas": [item(a) for a in prom]}


# ------------------------------------------------------------------ 08/12: quem vai morrer de velho
DIAS_POR_DIA_JOGO = 365 / 3      # um ano dos bichos = 3 dias do jogo (populacao.ano_do_bloco)
PEQUENOS_VELHICE = ("Rabbit", "Hare", "Bird", "Dove", "Duck", "Goose", "Turkey", "Pheasant", "Quail", "Squirrel", "PrairieDog")


def idade_morte(e):
    """19/12: anos que o bicho tinha ao morrer de velho. O save some com ele só depois de passar da idade máxima
    (na virada do ano dos bichos ou na limpeza dos velhos), e a última leitura pode ser de antes: vale a maior das duas.
    Em anos do jogo (365 dias de vida = 1 ano). None sem dado."""
    vals = [v for v in (e.get("idade"), e.get("vida_max")) if isinstance(v, (int, float)) and v > 0]
    return round(max(vals) / 365, 1) if vals else None


def vida_por_especie(pops):
    """19/12 23h14 (usuário: "colocar no diário a estimativa de vida de cada animal em anos, do jogo"): a idade em que
    cada bicho morre de velho (vida_max do save), por espécie, juntando as reservas. Em anos do jogo. Os pequenos
    ficam de fora (o jogo cria e apaga esses perto do caçador)."""
    por = {}
    for pop in (pops or {}).values():
        for a in ((pop or {}).get("animais") or {}).values():
            vm, esp = a.get("vida_max"), a.get("especie") or ""
            if not isinstance(vm, (int, float)) or vm <= 0 or any(p in esp for p in PEQUENOS_VELHICE):
                continue
            por.setdefault(esp, []).append(vm / 365)
    out = {}
    for esp, v in por.items():
        v.sort()
        n = len(v)
        out[esp] = {"n": n, "min": round(v[int(n * 0.05)], 1), "max": round(v[min(n - 1, int(n * 0.95))], 1),
                    "media": round(sum(v) / n, 1)}
    return out


def vida_restante(a):
    """Dias de vida que restam ao bicho (idade máxima do save − idade real) e o mesmo em dias do jogo. None sem o
    dado ou para os bichos pequenos (o jogo cria e apaga esses perto do caçador: passam da idade máxima)."""
    vm, idade = a.get("vida_max"), a.get("idade_dias")
    if not isinstance(vm, (int, float)) or not isinstance(idade, (int, float)) or vm <= 0:
        return None
    if any(p in (a.get("especie") or "") for p in PEQUENOS_VELHICE):
        return None
    resta = vm - idade
    return {"dias": round(resta), "dias_jogo": round(resta / DIAS_POR_DIA_JOGO, 1)}


def velhice(pop, nome, medalhas=None, ate_dias_jogo=2.0, minimo_pot=0.6):
    """Machos adultos bons (potencial 60%+, troféu acima de ouro ou pelagem rara) que morrem de velho em até
    `ate_dias_jogo` dias do jogo, do que morre primeiro para o que morre depois. O troféu some com eles."""
    if not pop:
        return []
    maior = populacao._maiores(pop)
    out = []
    for a in pop["animais"].values():
        v = vida_restante(a)
        if not v or v["dias_jogo"] > ate_dias_jogo or v["dias_jogo"] < -0.5 or a.get("sexo") != 0:
            continue
        fx = populacao.faixa(a["idade_dias"], maior.get(a["especie"]))
        med = medalhas(a["especie"], a.get("sexo")) if medalhas else None
        lend = e_lendario(a, med, fx)
        if not (a["potencial"] >= minimo_pot or lend or a.get("lendario")):
            continue
        est = trofeu_estimado(a, med)
        out.append({"id": a["id"], "especie": a["especie"], "especie_nome": nome(a["especie"]), "pot": a["potencial"],
                    "bando": a["bando"], "classe": populacao.classe(a["idade_dias"], a["especie"], maior.get(a["especie"])),
                    "resta_dias_jogo": max(0.0, v["dias_jogo"]), "resta_h_jogo": max(0, round(v["dias_jogo"] * 24)),
                    "acima_ouro": bool(lend), "pelagem_rara": bool(a.get("lendario")),
                    "pontos_est": round(est) if est is not None else None})
    out.sort(key=lambda x: (x["resta_dias_jogo"], -x["pot"]))
    return out


def destaque(pop, id_, especie=None):
    """Posição do animal entre os machos adultos da espécie na reserva, ou se é promessa (jovem forte)."""
    if not pop or not str(id_).isdigit():
        return None
    a = pop["animais"].get(int(id_))
    if not a or a["sexo"] != 0 or (especie and a["especie"] != especie):
        return None
    maior = populacao._maiores(pop).get(a["especie"])
    fx = populacao.faixa(a["idade_dias"], maior)
    if fx == "jovem":
        return {"promessa": True} if a["potencial"] >= 0.7 else None
    rivais = [b for b in pop["animais"].values() if b["especie"] == a["especie"] and b["sexo"] == 0
              and populacao.faixa(b["idade_dias"], maior) != "jovem"]
    pos = 1 + sum(1 for b in rivais if (b["potencial"], b.get("chifre") or 0) > (a["potencial"], a.get("chifre") or 0))
    return {"posicao": pos, "de": len(rivais)}


# ------------------------------------------------------------------ fiscalização e relatório
def infracao(pop, ab, tag):
    """Multa do fiscal para um abate (o censo é de antes do tiro): melhor macho do bando ou fêmea de espécie
    com poucas fêmeas. Devolve {"valor", "motivo"} ou None."""
    if (tag or {}).get("papel") == "proteger":
        return {"valor": 300, "motivo": "abateu o melhor macho do bando (marcado PROTEGER)"}
    if not pop or ab.get("sexo") not in (1, "1") and not str(ab.get("sexo_nome") or "").lower().startswith("f"):
        return None
    t = ab.get("especie")
    m = f = 0
    for a in pop["animais"].values():
        if a["especie"] == t:
            if a["sexo"] == 0:
                m += 1
            else:
                f += 1
    if m + f >= 5 and (f < 6 or f < m):
        return {"valor": 200, "motivo": f"fêmea de uma espécie com poucas fêmeas ({f} fêmeas para {m} machos)"}
    return None


def resumo_ano(r, inicio, fim, nome):
    """População no começo e no fim do ano, novos, mortes naturais, abates e potencial médio."""
    fotos = [f for f in (r or {}).get("fotos", []) if inicio <= f["dia"] <= fim]
    if not fotos:
        return None
    a, b = fotos[0], fotos[-1]
    mov = movimento({"eventos": [e for e in (r or {}).get("eventos", []) if inicio <= (e.get("dia") or 0) <= fim]}, nome)
    tot = lambda f: sum(e[0] for e in f["especies"].values())
    pm = lambda f: round(sum(e[3] * e[0] for e in f["especies"].values() if e[3] is not None) / max(1, tot(f)), 4)
    return {"pop_ini": tot(a), "pop_fim": tot(b), "pot_ini": pm(a), "pot_fim": pm(b),
            "novos": sum(m["novos"] for m in mov), "naturais": sum(m["naturais"] for m in mov),
            "abates": sum(m["abates"] for m in mov),
            "especies": [{"especie_nome": nome(t), "ini": a["especies"].get(t, [0])[0], "fim": e[0]} for t, e in b["especies"].items()]}


# ------------------------------------------------------------------ ficha: bando, linhagem e "já visto"
def info_animal(pop, id_, especie=None, avistamentos=None):
    """Para a ficha: o bando do animal (tamanho, machos, fêmeas, melhor macho), mãe e pai (vivos ou não),
    quantos filhos vivos e quantas vezes você já marcou esse mesmo animal."""
    if not pop or not str(id_).isdigit():
        return None
    a = pop["animais"].get(int(id_))
    if not a or (especie and a["especie"] != especie):
        return None
    membros = populacao.bando_de(pop, id_) or [a]
    machos = [b for b in membros if b["sexo"] == 0]
    r = {"bando": a["bando"], "n": len(membros), "machos": len(machos), "femeas": len(membros) - len(machos),
         "melhor_macho": round(max(b["potencial"] for b in machos), 3) if machos else None}
    # 16/12: aqui só a mãe. O "pai" do save é o líder do bando (às vezes fêmea); o pai conferido vem em marcos.familia
    pid = a.get("mae")
    if pid is not None:
        p = pop["animais"].get(pid)
        r["mae"] = {"vivo": bool(p), "pot": p["potencial"] if p else None}
    r["filhos"] = sum(1 for b in membros if b.get("mae") == a["id"])
    v = vida_restante(a)
    if v:
        r["vida"] = v
    if avistamentos is not None:
        vistos = [x for x in avistamentos if str(x.get("id")) == str(id_)]
        if vistos:
            r["visto"] = {"vezes": len(vistos), "primeiro_dia": min((x.get("dia") or 0) for x in vistos)}
    return r


def procurados(pop):
    """Ids dos machos que o plano de abate manda tirar (o pior de cada bando)."""
    if not pop:
        return set()
    if "_procurados" not in pop:
        pop["_procurados"] = {t["id"] for e in plano(pop, lambda t: t) for t in e["abater"]}
    return pop["_procurados"]


# ------------------------------------------------------------------ defeso, preços e selo
def novos_defesos(alertas_, defesos, dia, dias=3):
    """Espécie que caiu 30% ou mais fica fechada por `dias` dias do jogo. Devolve as que entraram agora."""
    novos = []
    for a in alertas_ or []:
        if a.get("tipo") == "queda" and a.get("variacao", 0) <= -0.30:
            d = defesos.get(a["especie"])
            if not d or d["ate"] < dia:
                defesos[a["especie"]] = {"ate": dia + dias, "desde": dia, "motivo": a["texto"]}
                novos.append(a["especie"])
    return novos


def defeso_ativo(defesos, especie, dia):
    d = (defesos or {}).get(especie)
    return d if d and d["ate"] >= dia else None


def fatores(resumo, defesos, dia, predadores):
    """Preço da licença e da carne pela população: {tag: (fator_licenca, fator_carne, motivo)}."""
    if not resumo:
        return {}
    queda = {a["especie"] for a in resumo.get("alertas") or [] if a.get("tipo") == "queda"}
    caca = sum(e["total"] for e in resumo["especies"] if e.get("grupo") not in predadores)
    npred = sum(e["total"] for e in resumo["especies"] if e.get("grupo") in predadores)
    out = {}
    for e in resumo["especies"]:
        t = e["especie"]
        if defeso_ativo(defesos, t, dia):
            out[t] = (2.0, 0.7, "em defeso (população em queda)")
        elif t in queda:
            out[t] = (1.5, 0.8, "população em queda")
        elif e.get("grupo") in predadores and caca and npred / caca >= 0.12:
            out[t] = (0.7, 1.0, "predadores demais na reserva")
        elif e.get("razao_sexo") and e["razao_sexo"] >= 0.9 and e["total"] >= 8:
            out[t] = (0.75, 1.15, "machos sobrando")
        elif e["total"] >= 80:
            out[t] = (0.85, 1.1, "população grande")
    return out


