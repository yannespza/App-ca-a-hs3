"""14/12 (usuário: "Vamos fazer tudo" — caça pequena, item 3): reconhecer o mesmo coelho, pato ou cão-da-pradaria
quando ele volta.

Estudo de 14/12 (docs/descobertas-tecnicas-hs3.md, "Caça pequena"): o jogo dá número novo (EcoSimCreatureId) a cada
bicho pequeno toda vez que cria o ator perto do caçador, mas o indivíduo é o mesmo (o jogo guarda um estoque por grupo,
fora do save). Pares achados: pato 41974 -> 74738 idêntico (1132 d, 0,639 kg, gen 0,284, escala 0,971); coelho
107577 -> 58340 (472 -> 474 d). "Impressão digital": espécie + sexo + genética, a idade só sobe os dias que passaram,
e o grupo fica no mesmo lugar (a escala não conta: sai da genética).

Guarda em dados["pequenos_vistos"][reserva] uma lista de indivíduos:
  {esp, sexo, gen, gen6, idade, peso, x, y, ids: [últimos números], visitas, primeiro, primeiro_dia, ultimo, ultimo_dia}
"""
import math

import populacao

MAX_POR_RESERVA = 3000
# 14/12 17h50 (conferência): a escala NÃO ajuda: é só 0,90 + 0,25 x genética (conferido em 5 grupos, erro < 0,0001). E a
# folga antiga da genética (0,002) juntava bichos diferentes: no mesmo bando havia pares a 0,0004–0,0017 um do outro.
# Agora: genética igual (as 4 casas do arquivo; 6 casas quando o mod manda "gen6"), mesma espécie e sexo, e a idade só
# pode ter subido os dias de jogo que passaram desde a última vez (o coelho do estudo foi de 472 para 474 dias).
TOL_GEN = 0.00006        # igual nas 4 casas que o mod grava
TOL_GEN6 = 1
FOLGA_IDADE = 2
LONGE_CM = 40000         # o grupo não muda de lugar: o mesmo bicho volta a menos de 400 m de onde foi visto
REGRA = 2                # sobe quando a regra muda (ver migrar)


def _numero(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def digital(a):
    """Os dados que reconhecem o bicho, ou None (não é caça pequena ou falta dado)."""
    if not isinstance(a, dict) or not populacao.pequeno_fora_do_save(a.get("especie")):
        return None
    gen, sexo = _numero(a.get("genetica")), a.get("sexo")
    if gen is None or sexo not in (0, 1) or _numero(a.get("x")) is None or a.get("id") is None:
        return None
    if a.get("x") == 0 and a.get("y") == 0:
        return None
    return {"esp": a["especie"], "sexo": sexo, "gen": gen, "gen6": _numero(a.get("gen6")), "esc": _numero(a.get("escala")),
            "idade": _numero(a.get("idade_dias")), "peso": _numero(a.get("peso_kg")), "x": a["x"], "y": a.get("y") or 0}


def _parecido(e, d, dia=None):
    if e["esp"] != d["esp"] or e["sexo"] != d["sexo"]:
        return None
    if e.get("gen6") is not None and d.get("gen6") is not None:
        if abs(e["gen6"] - d["gen6"]) > TOL_GEN6:
            return None
        dg = abs(e["gen6"] - d["gen6"]) / 1e6
    else:
        dg = abs(e["gen"] - d["gen"])
        if dg > TOL_GEN:
            return None
    if e.get("idade") is not None and d["idade"] is not None:
        if d["idade"] < e["idade"] - 1:
            return None                                   # a idade só sobe
        if isinstance(dia, (int, float)) and isinstance(e.get("ultimo_dia"), (int, float)) \
                and d["idade"] > e["idade"] + max(0, dia - e["ultimo_dia"]) + FOLGA_IDADE:
            return None                                   # ...e só os dias que passaram
    if math.hypot(e["x"] - d["x"], e["y"] - d["y"]) > LONGE_CM:
        return None
    return dg


def migrar(dados):
    """Os "já visto" contados com a regra antiga (folgada) podem ser de bichos diferentes: voltam a 1 (o número de
    agora fica). Devolve quantos foram refeitos."""
    if dados.get("pequenos_regra") == REGRA:
        return 0
    n = 0
    for lista in (dados.get("pequenos_vistos") or {}).values():
        for e in lista if isinstance(lista, list) else []:
            if (e.get("visitas") or 1) > 1:
                e["visitas"], e["ids"] = 1, (e.get("ids") or [])[-1:]
                n += 1
    dados["pequenos_regra"] = REGRA
    return n


def anotar(reg, nivel, vivos, dia, agora):
    """Anota os bichos pequenos de animais.json. Devolve quantos voltaram agora (reconhecidos com número novo)."""
    if not nivel:
        return 0
    lista = reg.setdefault(nivel, [])
    por_id = {i: e for e in lista for i in e.get("ids") or []}
    agora_ids = {a.get("id") for a in vivos or [] if isinstance(a, dict)}
    usados = {id(por_id[i]) for i in agora_ids if i in por_id}       # quem está aí agora não é outro bicho
    voltaram = 0
    for a in vivos or []:
        d = digital(a)
        if not d:
            continue
        id_ = a["id"]
        e = por_id.get(id_)
        if e is None:
            cand = [(dg, c) for c in lista if id(c) not in usados for dg in [_parecido(c, d, dia)] if dg is not None]
            if cand:
                e = min(cand, key=lambda x: x[0])[1]
                e["ids"] = (e.get("ids") or [])[-9:] + [id_]
                e["visitas"] = (e.get("visitas") or 1) + 1
                voltaram += 1
            else:
                e = {"esp": d["esp"], "sexo": d["sexo"], "gen": d["gen"], "ids": [id_], "visitas": 1,
                     "primeiro": agora, "primeiro_dia": dia}
                lista.append(e)
            por_id[id_] = e
            usados.add(id(e))
        e.update({"x": round(d["x"]), "y": round(d["y"]), "ultimo": agora, "ultimo_dia": dia})
        if d["idade"] is not None:
            e["idade"] = d["idade"]
        if d["peso"] is not None:
            e["peso"] = round(d["peso"], 3)
        if e.get("gen6") is None and d["gen6"] is not None:
            e["gen6"] = d["gen6"]
        if isinstance(a.get("lendario"), int) and a["lendario"] > 0:      # pelagem rara (aba Caça pequena › Pelagens)
            e["lendario"] = a["lendario"]
    if len(lista) > MAX_POR_RESERVA:
        lista.sort(key=lambda e: e.get("ultimo") or 0)
        del lista[:len(lista) - MAX_POR_RESERVA]
    return voltaram


def info(reg, nivel, id_):
    """Para a ficha do bicho: quantas vezes você já encontrou esse mesmo indivíduo e desde quando."""
    try:
        id_ = int(id_)
    except (TypeError, ValueError):
        return None
    for e in (reg or {}).get(nivel) or []:
        if id_ in (e.get("ids") or []):
            return {"visitas": e.get("visitas") or 1, "primeiro_dia": e.get("primeiro_dia"), "primeiro": e.get("primeiro"),
                    "outros_numeros": [i for i in e.get("ids") or [] if i != id_][-5:]}
    return None


def resumo(reg, nivel):
    lista = (reg or {}).get(nivel) or []
    return {"individuos": len(lista), "voltaram": sum(1 for e in lista if (e.get("visitas") or 1) > 1)}
