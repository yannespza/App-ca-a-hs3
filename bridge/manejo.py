"""Manejo de fauna: censo, equilíbrio, pressão de caça, demanda de carne, índice da reserva e boletins.

Tudo é calculado só com o que o app já guarda (avistamentos pelo binóculo e abates). Nada aqui mexe no jogo.
Sexo no jogo: 0 = macho, 1 = fêmea.
"""

JANELA_DIAS = 7


def _sexo(x):
    s = x.get("sexo")
    if s in (0, 1):
        return s
    n = (x.get("sexo_nome") or "").lower()
    return 0 if n.startswith("mach") else 1 if n.startswith("fêm") or n.startswith("fem") else None


def _dia(x):
    d = x.get("dia") if "dia" in x else x.get("dia_jogo")
    return d if isinstance(d, int) else None


def _limpo(a):
    """Abate limpo: um tiro só e calibre certo para a espécie."""
    return (a.get("tiros") or 1) == 1 and a.get("calibre_compativel") is not False


def _nivel(v, baixo, alto):
    return "baixa" if v < baixo else "alta" if v >= alto else "média"


def especies(avist, abates, dia, nome_especie, grupo_de):
    """Uma linha por espécie vista ou abatida nesta reserva."""
    ini = dia - JANELA_DIAS + 1
    esp = {}

    def linha(tag):
        if tag not in esp:
            esp[tag] = {"tag": tag, "nome": nome_especie(tag), "grupo": grupo_de(tag)[0],
                        "ids": {}, "abates": 0, "abates_7d": 0, "abates_femeas_7d": 0, "abates_limpos": 0,
                        "ultimo_abate_dia": None, "ultimo_visto_dia": None, "trofeu_max": 0}
        return esp[tag]

    for a in avist:
        if not a.get("especie"):
            continue
        l = linha(a["especie"])
        d = _dia(a)
        if d is not None and d < ini:
            continue
        l["ids"][a.get("id")] = a          # o mais recente de cada animal
        if d is not None:
            l["ultimo_visto_dia"] = max(l["ultimo_visto_dia"] or d, d)
    for a in abates:
        if not a.get("especie"):
            continue
        l = linha(a["especie"])
        l["abates"] += 1
        l["abates_limpos"] += 1 if _limpo(a) else 0
        l["trofeu_max"] = max(l["trofeu_max"], a.get("pontos_trofeu") or 0)
        d = _dia(a)
        if d is not None:
            l["ultimo_abate_dia"] = max(l["ultimo_abate_dia"] or d, d)
            if d >= ini:
                l["abates_7d"] += 1
                l["abates_femeas_7d"] += 1 if _sexo(a) == 1 else 0

    saida = []
    for l in esp.values():
        vistos = list(l.pop("ids").values())
        m = sum(1 for v in vistos if _sexo(v) == 0)
        f = sum(1 for v in vistos if _sexo(v) == 1)
        gen = [v.get("genetica") for v in vistos if isinstance(v.get("genetica"), (int, float))]
        pot = [v.get("potencial") for v in vistos if isinstance(v.get("potencial"), (int, float))]
        n = len(vistos)
        pressao_v = l["abates_7d"] / max(1, n)
        pressao = "sem dados" if not n and not l["abates_7d"] else _nivel(pressao_v, 0.34, 0.75)
        if pressao == "alta" and l["abates_7d"] < 3:
            pressao = "média"          # poucos abates: ainda não é pressão de verdade
        alertas = []
        if n >= 4 and m == 0:
            alertas.append("Bando estagnado: só fêmeas vistas. Evite abater fêmeas até aparecer macho.")
        elif f and m / f < 0.25 and n >= 5:
            alertas.append("Poucos machos para as fêmeas. Prefira descarte de fêmea velha ou genética fraca.")
        elif f and m / f > 1.5 and n >= 5:
            alertas.append("Machos demais: bom momento para colher machos maduros.")
        if pressao == "alta":
            alertas.append(f"Pressão de caça alta ({l['abates_7d']} abates em 7 dias para {n} animais vistos). Sugestão: 2 dias de defeso.")
        if l["abates_femeas_7d"] >= 3 and l["abates_femeas_7d"] > l["abates_7d"] / 2:
            alertas.append("Muitas fêmeas abatidas nesta semana.")
        if pot and max(pot) >= 0.85:
            alertas.append(f"Tem animal com potencial genético de {round(max(pot) * 100)}% circulando.")
        # Bolsa de carne: quanto mais dias sem abate da espécie, mais o açougue quer (80% a 150%)
        sem = None if l["ultimo_abate_dia"] is None else max(0, dia - l["ultimo_abate_dia"])
        if sem is not None:
            demanda = min(1.5, 0.8 + 0.1 * sem)
        else:
            demanda = 1.5 if not l["abates"] else 1.0     # abates antigos (antes do contador de dias): neutro
        if l["abates_7d"] >= 4:
            demanda = min(demanda, 0.9)
        saida.append({**l, "vistos": n, "machos": m, "femeas": f,
                      "razao": None if not f else round(m / f, 2),
                      "genetica_media": round(sum(gen) / len(gen), 3) if gen else None,
                      "potencial_max": round(max(pot), 3) if pot else None,
                      "pressao": pressao, "pressao_valor": round(pressao_v, 2),
                      "demanda": round(demanda, 2), "dias_sem_abate": sem, "alertas": alertas,
                      "defeso": pressao == "alta"})
    saida.sort(key=lambda x: (-len(x["alertas"]), -x["vistos"], x["nome"]))
    return saida


def indice(abates, linhas):
    """Índice de Sustentabilidade da reserva (0–100) e selo Reserva Modelo (≥ 80)."""
    ult = abates[-20:]
    if not ult:
        return {"valor": None, "partes": [], "selo": False}
    limpos = sum(1 for a in ult if _limpo(a)) / len(ult)
    com_pressao = [l for l in linhas if l["pressao"] != "sem dados"]
    alta = sum(1 for l in com_pressao if l["pressao"] == "alta")
    equilibrio = 1 - alta / max(1, len(com_pressao))
    # seleção: machos maduros (faixa 3+), genética fraca (descarte) ou troféu bom contam como boa escolha
    boa = 0
    for a in ult:
        if _sexo(a) == 0 and (a.get("faixa_idade") or 0) >= 3:
            boa += 1
        elif (a.get("genetica") or 1) < 0.45:
            boa += 1
        elif (a.get("pontos_trofeu") or 0) >= 60:
            boa += 1
    selecao = boa / len(ult)
    partes = [{"nome": "Abates limpos", "valor": round(limpos * 40), "max": 40, "dica": "um tiro e calibre certo"},
              {"nome": "Equilíbrio das espécies", "valor": round(equilibrio * 30), "max": 30, "dica": "nenhuma espécie com pressão alta"},
              {"nome": "Seleção", "valor": round(selecao * 30), "max": 30, "dica": "machos maduros, descarte de genética fraca ou troféus"}]
    v = sum(p["valor"] for p in partes)
    return {"valor": v, "partes": partes, "selo": v >= 80, "base": len(ult)}


def boletim(dia, avist, abates, linhas):
    """Resumo de um dia do jogo nesta reserva (o boletim da manhã fala do dia anterior)."""
    ab = [a for a in abates if _dia(a) == dia]
    av = [a for a in avist if _dia(a) == dia]
    melhor = max(ab, key=lambda a: a.get("pontos_trofeu") or 0, default=None)
    alertas = [f"{l['nome']}: {l['alertas'][0]}" for l in linhas if l["alertas"]][:4]
    procura = sorted([l for l in linhas if l["demanda"] >= 1.2], key=lambda l: -l["demanda"])[:3]
    return {"dia": dia, "abates": len(ab), "limpos": sum(1 for a in ab if _limpo(a)), "avistados": len({a.get("id") for a in av}),
            "especies_abatidas": sorted({a.get("especie_nome") or "" for a in ab if a.get("especie_nome")}),
            "melhor": {"especie": melhor.get("especie_nome"), "pontos": melhor.get("pontos_trofeu"), "peso_kg": melhor.get("peso_kg")}
            if melhor and melhor.get("pontos_trofeu") else None,
            "alertas": alertas, "procura": [{"nome": l["nome"], "demanda": l["demanda"]} for l in procura]}


def semana(dia, abates, avist):
    """Os últimos 7 dias, um número por dia (para o gráfico do boletim semanal)."""
    dias = list(range(max(0, dia - JANELA_DIAS + 1), dia + 1))
    return [{"dia": d, "abates": sum(1 for a in abates if _dia(a) == d),
             "avistados": len({a.get("id") for a in avist if _dia(a) == d})} for d in dias]


def monitorados(avist, abates, dia, nome_especie):
    """Animais bons (potencial ou genética ≥ 70%) que você marcou, não abateu e não vê há 2 dias ou mais."""
    abatidos = {str(a.get("id")) for a in abates}
    ult = {}
    for a in avist:
        if a.get("id") is not None:
            ult[str(a["id"])] = a
    saida = []
    for id_, a in ult.items():
        bom = max(a.get("potencial") or 0, a.get("genetica") or 0)
        d = _dia(a)
        if id_ in abatidos or bom < 0.7 or d is None or dia - d < 2:
            continue
        saida.append({"id": id_, "nome": nome_especie(a.get("especie")), "especie": a.get("especie"),
                      "sexo": _sexo(a), "bom": round(bom, 2), "dias": dia - d, "pos": a.get("pos")})
    saida.sort(key=lambda x: (-x["bom"], x["dias"]))
    return saida[:10]


def plano(linhas, nome_grupo=None):
    """Plano de abate da semana por espécie, a partir do censo (binóculo) e dos abates dos últimos 7 dias.
    Cota ~30% dos animais vistos; o perfil (macho, fêmea, descarte) segue o equilíbrio entre os sexos."""
    saida = []
    for l in linhas:
        n = l["vistos"]
        if n < 3 or l["grupo"] in ("outro",):
            continue
        cota = max(1, int(n * 0.3 + 0.5))
        if l["defeso"]:
            cota = 0
        m, f = l["machos"], l["femeas"]
        if l["defeso"]:
            perfil, sexo, gmax, texto = "defeso", None, None, "Em defeso: deixe a espécie descansar."
        elif f and m / f > 1.5:
            perfil, sexo, gmax, texto = "machos", "macho", None, "Machos sobrando: colha machos maduros."
        elif f and m / f < 0.25 and n >= 5:
            perfil, sexo, gmax, texto = "femeas", "femea", 0.5, "Poucos machos: abata fêmeas de genética fraca (até 50%)."
        elif m == 0 and n >= 4:
            perfil, sexo, gmax, texto = "nenhum", None, None, "Só fêmeas vistas: espere aparecer macho antes de abater."
            cota = 0
        else:
            perfil, sexo, gmax, texto = "descarte", None, 0.5, "Equilibrado: prefira descartar genética fraca (até 50%)."
        feitos = l["abates_7d"]
        saida.append({"tag": l["tag"], "nome": l["nome"], "grupo": l["grupo"], "cota": cota, "feitos": feitos,
                      "restam": max(0, cota - feitos), "perfil": perfil, "sexo": sexo, "genetica_max": gmax, "texto": texto})
    saida.sort(key=lambda x: (-x["restam"], x["nome"]))
    return saida


def zonas_cansadas(abates, zonas, dia, raio_m=300, dist=None):
    """Zona descoberta com 2+ abates por perto nos últimos 2 dias do jogo: 'deixe descansar' por 2 dias."""
    rec = [a for a in abates if _dia(a) is not None and dia - _dia(a) <= 1 and isinstance(a.get("pos"), dict)]
    saida = []
    if not rec:
        return saida
    for z in zonas:
        if not z.get("descoberta"):
            continue
        perto = [a for a in rec if dist({"x": z["x"], "y": z["y"], "z": 0}, {"x": a["pos"]["x"], "y": a["pos"]["y"], "z": 0}) <= raio_m]
        if len(perto) >= 2:
            ult = max(_dia(a) for a in perto)
            saida.append({"x": z["x"], "y": z["y"], "raio": z.get("raio"), "especie_nome": z.get("especie_nome"), "tipo": z.get("tipo"),
                          "abates": len(perto), "livre_no_dia": ult + 2})
    return saida


def qualidade(avist, abates, dia, nome_especie, semanas=4):
    """Genética média (binóculo) e peso médio (abates) por espécie, semana a semana (7 dias do jogo cada)."""
    porEsp = {}
    for a in avist:
        d, t = _dia(a), a.get("especie")
        if d is None or not t or not isinstance(a.get("genetica"), (int, float)):
            continue
        k = (dia - d) // JANELA_DIAS
        if 0 <= k < semanas:
            e = porEsp.setdefault(t, {"gen": [[] for _ in range(semanas)], "peso": [[] for _ in range(semanas)]})
            e["gen"][k].append(a["genetica"])
    for a in abates:
        d, t = _dia(a), a.get("especie")
        if d is None or not t or not isinstance(a.get("peso_kg"), (int, float)):
            continue
        k = (dia - d) // JANELA_DIAS
        if 0 <= k < semanas:
            e = porEsp.setdefault(t, {"gen": [[] for _ in range(semanas)], "peso": [[] for _ in range(semanas)]})
            e["peso"][k].append(a["peso_kg"])
    saida = []
    for t, e in porEsp.items():
        gen = [round(sum(x) / len(x), 3) if x else None for x in e["gen"]][::-1]      # mais antiga -> atual
        peso = [round(sum(x) / len(x), 1) if x else None for x in e["peso"]][::-1]
        if sum(1 for g in gen if g is not None) < 2 and sum(1 for p in peso if p is not None) < 2:
            continue
        validos = [g for g in gen if g is not None]
        tend = None if len(validos) < 2 else ("melhorando" if validos[-1] - validos[0] >= 0.03 else
                                              "piorando" if validos[0] - validos[-1] >= 0.03 else "estável")
        saida.append({"tag": t, "nome": nome_especie(t), "genetica": gen, "peso": peso, "tendencia": tend,
                      "amostras": sum(len(x) for x in e["gen"])})
    saida.sort(key=lambda x: -x["amostras"])
    return saida[:6]


def o_que_cacar(linhas, plano_, licencas=None):
    """Recomendação do dia: junta o que falta no plano, a demanda de carne e a pressão; tira defeso e licença zerada."""
    pl = {p["tag"]: p for p in plano_}
    sem_lic = {l.get("tag") for l in (licencas or []) if l.get("restam") == 0}
    cand = []
    for l in linhas:
        if l["defeso"] or l["tag"] in sem_lic or l["grupo"] == "outro":
            continue
        p = pl.get(l["tag"])
        if p and p["perfil"] in ("nenhum", "defeso"):
            continue
        pontos, porque = 0.0, []
        if p and p["restam"] > 0:
            pontos += 2 + p["restam"]
            porque.append(f"plano: faltam {p['restam']}")
        if l["demanda"] >= 1.2:
            pontos += (l["demanda"] - 1) * 6
            porque.append(f"açougue paga {round(l['demanda'] * 100)}%")
        if l["pressao"] == "baixa" and l["vistos"]:
            pontos += 1
            porque.append("pouca pressão de caça")
        if pontos < 2:            # só "pouca pressão" não basta para recomendar
            continue
        cand.append({"tag": l["tag"], "nome": l["nome"], "grupo": l["grupo"], "pontos": round(pontos, 1), "porque": porque,
                     "perfil": (p or {}).get("texto")})
    cand.sort(key=lambda x: -x["pontos"])
    return cand[:3]


def painel(dados, reserva, nome_especie, grupo_de):
    dia = dados.get("dia_jogo", 0)
    avist = [a for a in dados.get("avistamentos") or [] if reserva and a.get("reserva") and reserva in a["reserva"]]
    abates = [a for a in dados.get("abates") or [] if reserva and a.get("reserva") and reserva in a["reserva"]]
    linhas = especies(avist, abates, dia, nome_especie, grupo_de)
    bol = [b for b in dados.get("boletins") or [] if b.get("reserva") and reserva and reserva in b["reserva"]]
    return {"dia": dia, "reserva": reserva, "especies": linhas, "indice": indice(abates, linhas),
            "hoje": boletim(dia, avist, abates, linhas), "boletins": bol[-7:][::-1], "semana": semana(dia, abates, avist),
            "monitorados": monitorados(avist, abates, dia, nome_especie),
            "plano": plano(linhas), "qualidade": qualidade(avist, abates, dia, nome_especie),
            "totais": {"avistados": len({a.get("id") for a in avist}), "abates": len(abates)}}


# ------------------------------------------------------------------ bandos: saúde, etiquetas e nota do abate
# (como no Way of the Hunter 2: a genética média do bando decide a dos filhotes; tira-se o pior macho e protege-se o melhor)
ANO_DIAS = 30          # "ano de manejo": 30 dias do jogo


def bandos(marcados, zonas, reserva, dist, abatidos=(), raio_m=600):
    """Cada animal marcado (vivo, desta reserva) vai para o bando da zona da mesma espécie mais perto (até 600 m)."""
    por_esp = {}
    for z in zonas or []:
        if z.get("grupo") is not None and z.get("especie"):
            por_esp.setdefault(z["especie"], []).append(z)
    saida = {}
    for m in (marcados or {}).values():
        if reserva and m.get("reserva") and m["reserva"] != reserva:
            continue
        if str(m.get("id")) in abatidos or not isinstance(m.get("pos"), dict):
            continue
        zs = por_esp.get(m.get("especie"))
        if not zs:
            continue
        p = m["pos"]
        perto = min(zs, key=lambda z: dist(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}) or 1e12)
        d = dist(p, {"x": perto["x"], "y": perto["y"], "z": p.get("z", 0)})
        if d is None or d > raio_m:
            continue
        chave = f"{m['especie']}|{perto['grupo']}"
        b = saida.setdefault(chave, {"chave": chave, "especie": m["especie"], "especie_nome": m.get("especie_nome"),
                                     "grupo": m.get("grupo"), "bando": perto.get("bando"), "animais": []})
        b["animais"].append(m)
    for b in saida.values():
        xs = [a["pos"] for a in b["animais"]]
        b["x"], b["y"] = sum(p["x"] for p in xs) / len(xs), sum(p["y"] for p in xs) / len(xs)
    return saida


def etiquetas(bs):
    """id -> {papel, motivo}: em cada bando com 2+ machos marcados, o de menor genética é para abater e o de maior, para proteger."""
    out = {}
    for b in bs.values():
        machos = [a for a in b["animais"] if _sexo(a) == 0 and isinstance(a.get("genetica"), (int, float))]
        if len(machos) < 2:
            continue
        machos.sort(key=lambda a: a["genetica"])
        pior, melhor = machos[0], machos[-1]
        if melhor["genetica"] - pior["genetica"] < 0.05:
            continue
        n = len(machos)
        out[str(pior["id"])] = {"papel": "abater", "bando": b["chave"],
                                "motivo": f"{n} machos marcados neste bando; este tem {round(pior['genetica'] * 100)}%"}
        out[str(melhor["id"])] = {"papel": "proteger", "bando": b["chave"],
                                  "motivo": f"o melhor de {n} machos marcados ({round(melhor['genetica'] * 100)}%): ele puxa a genética dos filhotes"}
    return out


def saude(bs, hist, dia):
    """Genética média de cada bando (animais marcados vivos) e a tendência em relação a 3+ dias atrás."""
    saida = []
    for b in bs.values():
        gens = [a["genetica"] for a in b["animais"] if isinstance(a.get("genetica"), (int, float))]
        if not gens:
            continue
        media = sum(gens) / len(gens)
        antes = [h for h in (hist or {}).get(b["chave"], []) if dia - h[0] >= 3]
        tend = None
        if antes:
            dif = media - antes[-1][1]
            tend = "subindo" if dif >= 0.03 else "caindo" if dif <= -0.03 else "estável"
        saida.append({"chave": b["chave"], "especie": b["especie"], "especie_nome": b["especie_nome"], "grupo": b.get("grupo"),
                      "bando": b.get("bando"), "x": b["x"], "y": b["y"], "media": round(media, 3), "n": len(gens),
                      "machos": sum(1 for a in b["animais"] if _sexo(a) == 0),
                      "femeas": sum(1 for a in b["animais"] if _sexo(a) == 1),
                      "cor": "verde" if media >= 0.5 else "amarelo" if media >= 0.35 else "vermelho", "tendencia": tend})
    # número do bando por espécie (1, 2, 3…), estável pela chave
    por = {}
    for s_ in sorted(saida, key=lambda s_: s_["chave"]):
        por[s_["especie"]] = por.get(s_["especie"], 0) + 1
        s_["bando"] = por[s_["especie"]]
    saida.sort(key=lambda s: s["media"])
    return saida


def anotar_saude(hist, sd, dia):
    """Uma foto por dia do jogo da média de cada bando (guarda 20)."""
    for s in sd:
        h = hist.setdefault(s["chave"], [])
        if not h or h[-1][0] != dia:
            h.append([dia, s["media"]])
            del h[:-20]
    return hist


def nota_abate(ab, etiqueta, tam_bando):
    """Nota de manejo de um abate: + para o que melhora o bando, - para o que atrapalha."""
    pts, motivos = 0, []
    papel = (etiqueta or {}).get("papel")
    gen, faixa, sexo = ab.get("genetica"), ab.get("faixa_idade"), _sexo(ab)
    if papel == "abater":
        pts += 3; motivos.append("+3 era o pior macho do bando")
    elif papel == "proteger":
        pts -= 3; motivos.append("-3 era o melhor macho do bando")
    if sexo == 0 and isinstance(faixa, int) and faixa >= 4 and isinstance(gen, (int, float)) and gen < 0.5:
        pts += 2; motivos.append("+2 macho maduro de genética fraca")
    if sexo == 0 and isinstance(faixa, int) and faixa >= 4 and isinstance(gen, (int, float)) and gen >= 0.8:
        pts += 1; motivos.append("+1 troféu maduro (já passou a genética adiante)")
    if isinstance(faixa, int) and faixa <= 1:
        pts -= 2; motivos.append("-2 jovem: não teve tempo de crescer")
    if sexo == 1 and tam_bando and tam_bando <= 3:
        pts -= 1; motivos.append("-1 fêmea de bando pequeno")
    if _limpo(ab):
        pts += 1; motivos.append("+1 abate limpo")
    return {"pontos": pts, "motivos": motivos}


def ano_atual(dia):  # (não usado: o primeiro ano começa quando o app vê a reserva)
    n = dia // ANO_DIAS
    return {"numero": n + 1, "inicio": n * ANO_DIAS, "fim": (n + 1) * ANO_DIAS - 1}


def cotas(avist, abates, inicio, fim, nome_especie):
    """Cota do ano de manejo por espécie: 30% dos animais diferentes que você contou no binóculo neste ano (mínimo 1)."""
    vistos, feitos = {}, {}
    for a in avist:
        d = _dia(a)
        if d is not None and inicio <= d <= fim and a.get("especie"):
            vistos.setdefault(a["especie"], set()).add(a.get("id"))
    for a in abates:
        d = _dia(a)
        if d is not None and inicio <= d <= fim and a.get("especie"):
            feitos[a["especie"]] = feitos.get(a["especie"], 0) + 1
    saida = []
    for t in set(vistos) | set(feitos):
        n = len(vistos.get(t, ()))
        cota = max(1, int(n * 0.3 + 0.5)) if n else 0
        f = feitos.get(t, 0)
        saida.append({"tag": t, "nome": nome_especie(t), "contados": n, "cota": cota, "feitos": f,
                      "situacao": "estourou" if f > cota else "no limite" if f == cota and cota else "ok"})
    saida.sort(key=lambda x: (x["situacao"] != "estourou", -x["feitos"], x["nome"] or ""))
    return saida


def relatorio(ano, reserva, cotas_, abates, carcacas, sd_ini, sd_fim):
    """Fecho do ano de manejo: nota, cotas, bandos que melhoraram e o bônus (pago em créditos)."""
    nota = sum(((a.get("nota_manejo") or {}).get("pontos") or 0) for a in abates)
    estouros = [c["nome"] for c in cotas_ if c["situacao"] == "estourou"]
    ini = {s["chave"]: s["media"] for s in sd_ini or []}
    melhoraram = [s["especie_nome"] for s in sd_fim or [] if s["chave"] in ini and s["media"] - ini[s["chave"]] >= 0.03]
    bonus = 300 + 40 * nota + 100 * carcacas - 250 * len(estouros)
    bonus = int(max(0, min(3000, bonus)) // 10 * 10)
    return {"ano": ano["numero"], "dias": [ano["inicio"], ano["fim"]], "reserva": reserva, "abates": len(abates), "nota": nota,
            "cotas_estouradas": estouros, "bandos_melhoraram": melhoraram, "carcacas": carcacas, "bonus": bonus}


def etiqueta_para(a, bs, zonas, dist, machos_especie):
    """Etiqueta de um animal que acabou de ser marcado (ele entra na conta do bando).
    Bando com 2+ machos: o pior é ABATER e o melhor PROTEGER. Sem bando conhecido: compara com a média
    dos machos da espécie que você marcou na reserva nos últimos 10 dias (3 ou mais)."""
    if _sexo(a) != 0 or not isinstance(a.get("genetica"), (int, float)):
        return None
    g = a["genetica"]
    so = bandos({str(a.get("id")): a}, zonas, None, dist)
    chave = next(iter(so), None)
    if chave:
        machos = {str(x.get("id")): x for x in (bs.get(chave) or {}).get("animais", [])
                  if _sexo(x) == 0 and isinstance(x.get("genetica"), (int, float))}
        machos[str(a.get("id"))] = a
        if len(machos) >= 2:
            gens = sorted(x["genetica"] for x in machos.values())
            n = len(gens)
            if g <= gens[0] and gens[-1] - g >= 0.05:
                return {"papel": "abater", "motivo": f"o pior de {n} machos marcados neste bando ({round(g * 100)}%)"}
            if g >= gens[-1] and g - gens[0] >= 0.05:
                return {"papel": "proteger", "motivo": f"o melhor de {n} machos marcados neste bando ({round(g * 100)}%): ele puxa a genética dos filhotes"}
            return None
    outros = [x for x in machos_especie if str(x.get("id")) != str(a.get("id"))]
    if len(outros) >= 3:
        media = sum(x["genetica"] for x in outros) / len(outros)
        if g <= media - 0.08:
            return {"papel": "abater", "motivo": f"abaixo da média dos machos da espécie que você marcou ({round(media * 100)}%)"}
        if g >= media + 0.08:
            return {"papel": "proteger", "motivo": f"acima da média dos machos da espécie que você marcou ({round(media * 100)}%)"}
    return None
