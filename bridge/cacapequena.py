"""14/12 (usuário: "Quero: 1, 5, 6, 7, 11, 12" da lista da caça pequena): aba "Caça pequena" do app.

  1  Colônias    cada grupo de tocas (cão-da-pradaria, coelho) e de codorna: tocas, hora de comer, sua última
                 passagem, bichos que o app já reconheceu ali e o que você abateu nele
  5  Caderno     seus abates de caça pequena: por espécie, arma e munição, distância e recordes
  6  Lagoas      cada lagoa com as espécies de pato, os horários delas e onde você já abateu
  7  Contratos   contratos do Earl só de caça pequena (missoes.contrato_pequeno; os campos do abate saem de anotar_abate)
  11 Álbum       cada espécie pequena de cada reserva com o emblema do jogo: abatida ou não, machos e fêmeas, pelagens
  12 Pelagens    as pelagens raras que o jogo tem para cada espécie pequena (web/pelagens_jogo.json, lido da memória
                 do jogo em 14/12) e quais você já viu ou abateu

Dados: tocas (companion.tocas, mod Scripts\\tocas.lua), horários (horarios_<mapa>.json), abates, pequenos_vistos
(pequenos.py), jogo_dados.json (espécies, licenças, ícones) e pontos do mapa (nome do lugar mais perto).
"""
import json
import math
import os
from collections import Counter

import populacao
from caminhos import WEB_DIR
from especies import grupo_de, nome_especie

PATOS = ("Duck", "Goose", "Teal")
PELAGEM_NOME = {"Albino": "Albino", "Melanistic": "Melânico", "Piebald": "Malhado", "Event": "Pelagem de evento"}
LEGENDARIO_TIPO = {1: "Albino", 2: "Melanistic", 3: "Piebald", 4: "Event"}
RAIO_COLONIA_CM = 15000          # abate ou bicho a até 150 m do centro conta para a colônia
RAIO_LAGOA_CM = 30000            # zonas de pato a até 300 m uma da outra são a mesma lagoa
_PELAGENS = None


def pequeno(t):
    return populacao.pequeno_fora_do_save(t)


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _casa(t, esp):
    t, esp = str(t or ""), str(esp or "")
    return bool(t and esp) and (t == esp or t.startswith(esp + ".") or esp.startswith(t + "."))


def _faixas_texto(lst):
    def h(x):
        x = x % 24
        return f"{int(x):02d}h{int(round((x % 1) * 60)) % 60:02d}"
    return ", ".join(f"{h(a)}–{h(b)}" for a, b in lst or [])


def _agora_dentro(hora, lst):
    if not isinstance(hora, (int, float)):
        return None
    return any((a <= hora < b) if a < b else (hora >= a or hora < b) for a, b in lst or [])


def _lugar(pois, x, y):
    """Nome do lugar descoberto do mapa mais perto (até 1,5 km), para chamar a colônia ou a lagoa. Só nomes que
    existem uma vez na reserva ("Acampamento" e "Estrutura de caça" se repetem e não dizem onde é)."""
    vezes = Counter(p.get("nome") for p in pois or [])
    melhor = None
    for p in pois or []:
        nome = p.get("nome") or ""
        if not nome or "_" in nome or vezes[nome] > 1 or not p.get("descoberto") or p.get("x") is None:
            continue
        d = _d((p["x"], p["y"]), (x, y))
        if d <= 150000 and (melhor is None or d < melhor[0]):
            melhor = (d, nome)
    if not melhor:
        return None
    m = melhor[0] / 100       # várias colônias ficam perto do mesmo lugar: a distância diz qual é qual
    return melhor[1] if m < 150 else f"{melhor[1]} ({round(m / 50) * 50} m)" if m < 1000 else f"{melhor[1]} ({m / 1000:.1f} km)".replace(".", ",")


def _sexo(a):
    """0 macho, 1 fêmea (abates antigos só têm o nome do sexo)."""
    if a.get("sexo") in (0, 1):
        return a["sexo"]
    n = (a.get("sexo_nome") or "").lower()
    return 0 if n.startswith("macho") else 1 if n.startswith("fêmea") or n.startswith("femea") else None


def _pos(a):
    p = a.get("pos") or {}
    return (p["x"], p["y"]) if isinstance(p.get("x"), (int, float)) and isinstance(p.get("y"), (int, float)) else None


# ------------------------------------------------------------------ 1 colônias e 6 lagoas
def colonias_e_lagoas(app, nivel):
    tc = app.tocas(nivel)
    pois = app.pois() if nivel == app.nivel() else []
    hor = app.horarios_especies(nivel) or {}
    hora = (app.estado or {}).get("hora")
    eu = (app.estado or {}).get("pos") or {}
    eu = (eu["x"], eu["y"]) if nivel == app.nivel() and eu.get("x") is not None else None
    abates = [a for a in app.dados.get("abates") or [] if a.get("reserva") in (None, nivel) and pequeno(a.get("especie")) and _pos(a)]
    vistos = (app.dados.get("pequenos_vistos") or {}).get(nivel) or []

    def horario(esp):
        h = next((v for t, v in hor.items() if _casa(t, esp)), None) or {}
        return {"comer": _faixas_texto(h.get("comer")), "comendo_agora": _agora_dentro(hora, h.get("comer")),
                "periodo": h.get("periodo")}

    def resumo_de(ab, vi):
        ultima = max([a.get("ts") or 0 for a in ab] + [v.get("ultimo") or 0 for v in vi], default=0) or None
        return {"abates": len(ab), "abates_ids": [[a.get("id"), a.get("ts")] for a in ab][-5:],
                "conhecidos": len(vi), "voltaram": sum(1 for v in vi if (v.get("visitas") or 1) > 1),
                "machos_vistos": sum(1 for v in vi if v.get("sexo") == 0), "femeas_vistas": sum(1 for v in vi if v.get("sexo") == 1),
                "ultima_ts": ultima, "ultima_dia": max([a.get("dia_jogo") or 0 for a in ab] + [v.get("ultimo_dia") or 0 for v in vi], default=0) or None}

    def repartir(lugares, esp_ok, raio):
        """Cada abate e cada bicho reconhecido vai para o lugar MAIS PERTO dele (até o raio): sem contar duas vezes o
        que fica entre duas lagoas, e sem comparar tudo com tudo (grade: 14/12, conferência)."""
        grade = {}
        for i, lg in enumerate(lugares):
            grade.setdefault((int(lg["x"] // raio), int(lg["y"] // raio)), []).append(i)

        def dono(p):
            gx, gy = int(p[0] // raio), int(p[1] // raio)
            melhor = None
            for cx in (gx - 1, gx, gx + 1):
                for cy in (gy - 1, gy, gy + 1):
                    for i in grade.get((cx, cy), ()):
                        d = _d(p, (lugares[i]["x"], lugares[i]["y"]))
                        if d <= raio and (melhor is None or d < melhor[0]):
                            melhor = (d, i)
            return melhor[1] if melhor else None
        ab, vi = [[] for _ in lugares], [[] for _ in lugares]
        for a in abates:
            if esp_ok(a.get("especie")):
                i = dono(_pos(a))
                if i is not None:
                    ab[i].append(a)
        for v in vistos:
            if esp_ok(v.get("esp")):
                i = dono((v.get("x") or 0, v.get("y") or 0))
                if i is not None:
                    vi[i].append(v)
        for i, lg in enumerate(lugares):
            lg.update(resumo_de(ab[i], vi[i]))

    colonias, zonas_pato = [], []
    for g in tc.get("grupos") or []:
        esp = g.get("especie") or ""
        if any(k in esp for k in PATOS):
            for z in (g.get("aves") or []) + (g.get("comer") or []):
                zonas_pato.append(dict(z, especie=esp, especie_nome=g.get("especie_nome"), grupo=g.get("grupo")))
            continue
        pts = [(c["x"], c["y"]) for c in g.get("comer") or []] or [(c["x"], c["y"]) for c in g.get("aves") or []] \
            or [tuple(t) for t in g.get("tocas") or []]
        if not pts:
            continue
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        tipo = "toca" if g.get("tocas") else "aves"
        c = {"chave": f"{esp}:{g.get('grupo')}", "especie": esp, "especie_nome": g.get("especie_nome"), "grupo": g.get("grupo"),
             "grupo_ic": g.get("grupo_ic"), "tipo": tipo, "tocas": len(g.get("tocas") or []), "pontos": len(g.get("aves") or []),
             "x": round(cx), "y": round(cy),
             "lugar": _lugar(pois, cx, cy), "dist_m": round(_d(eu, (cx, cy)) / 100) if eu else None, "horario": horario(esp)}
        colonias.append(c)
    por_esp = {}
    for c in colonias:
        por_esp.setdefault(c["especie"], []).append(c)
    for esp, lst in por_esp.items():
        repartir(lst, lambda t, e=esp: _casa(t, e), RAIO_COLONIA_CM)
    # lagoas: zonas de pato juntas (até 300 m) viram uma lagoa
    grupos_l = []
    for z in zonas_pato:
        alvo = next((l for l in grupos_l if any(_d((z["x"], z["y"]), (o["x"], o["y"])) <= RAIO_LAGOA_CM for o in l)), None)
        if alvo is None:
            grupos_l.append([z])
        else:
            alvo.append(z)
    lagoas = []
    for zs in grupos_l:
        cx, cy = sum(z["x"] for z in zs) / len(zs), sum(z["y"] for z in zs) / len(zs)
        esps = {}
        for z in zs:
            esps.setdefault(z["especie"], z.get("especie_nome"))
        lg = {"chave": f"lagoa:{round(cx / 1000)}:{round(cy / 1000)}", "x": round(cx), "y": round(cy), "zonas": len(zs),
              "lugar": _lugar(pois, cx, cy), "dist_m": round(_d(eu, (cx, cy)) / 100) if eu else None,
              "especies": [{"especie": t, "especie_nome": n, "horario": horario(t)} for t, n in sorted(esps.items(), key=lambda x: x[1] or "")]}
        lagoas.append(lg)
    repartir(lagoas, lambda t: any(k in str(t or "") for k in PATOS), RAIO_LAGOA_CM)
    chave = (lambda x: (x["dist_m"] is None, x["dist_m"] or 0)) if eu else (lambda x: (x.get("especie_nome") or "", x.get("lugar") or ""))
    colonias.sort(key=chave)
    lagoas.sort(key=lambda x: (x["dist_m"] is None, x["dist_m"] or 0, x.get("lugar") or ""))
    return colonias, lagoas


def colonia_de(app, ab):
    """Colônia (chave) e lagoa de um abate, e se a lagoa é nova para você (contratos de caça pequena)."""
    p = _pos(ab)
    if not p or not pequeno(ab.get("especie")):
        return {}
    nivel = ab.get("reserva") or app.nivel()
    col, lag = colonias_e_lagoas(app, nivel)
    r = {}
    esp = ab.get("especie")
    perto = [c for c in col if _casa(c["especie"], esp) and _d(p, (c["x"], c["y"])) <= RAIO_COLONIA_CM]
    if perto:
        r["colonia"] = min(perto, key=lambda c: _d(p, (c["x"], c["y"])))["chave"]
    if any(k in str(esp) for k in PATOS):
        perto = [l for l in lag if _d(p, (l["x"], l["y"])) <= RAIO_LAGOA_CM]
        if perto:
            lg = min(perto, key=lambda l: _d(p, (l["x"], l["y"])))
            r["lagoa"], r["lagoa_xy"] = lg["chave"], [lg["x"], lg["y"]]
            antes = [a for a in app.dados.get("abates") or [] if a.get("id") != ab.get("id") and a.get("reserva") in (None, nivel)
                     and any(k in str(a.get("especie") or "") for k in PATOS) and _pos(a)
                     and _d(_pos(a), (lg["x"], lg["y"])) <= RAIO_LAGOA_CM and (a.get("ts") or 0) < (ab.get("ts") or 9e12)]
            r["lagoa_nova"] = not antes
    return r


# ------------------------------------------------------------------ 5 caderno
def caderno(app, nome_item, nome_municao):
    ab = [a for a in app.dados.get("abates") or [] if pequeno(a.get("especie"))]
    por = {}
    for a in ab:
        e = por.setdefault(a.get("especie"), [])
        e.append(a)
    especies = []
    for t, l in por.items():
        armas = Counter(nome_item(a.get("arma")) for a in l if a.get("arma"))
        mun = Counter(nome_municao(a) for a in l if a.get("municao") or a.get("calibre"))
        dist = [a["distancia_m"] for a in l if isinstance(a.get("distancia_m"), (int, float)) and a["distancia_m"] > 0]
        pesos = [a for a in l if isinstance(a.get("peso_kg"), (int, float))]
        pts = [a for a in l if isinstance(a.get("pontos_trofeu"), (int, float))]
        longe = max(dist, default=None)
        especies.append({
            "especie": t, "especie_nome": nome_especie(t), "grupo_ic": grupo_de(t)[0], "n": len(l),
            "machos": sum(1 for a in l if _sexo(a) == 0), "femeas": sum(1 for a in l if _sexo(a) == 1),
            "reservas": dict(Counter(a.get("reserva") or "?" for a in l)),
            "armas": armas.most_common(3), "municoes": mun.most_common(3),
            "dist_media_m": round(sum(dist) / len(dist)) if dist else None, "mais_longe_m": round(longe) if longe else None,
            "maior_peso": ({"kg": max(pesos, key=lambda a: a["peso_kg"])["peso_kg"], "id": max(pesos, key=lambda a: a["peso_kg"]).get("id"),
                            "ts": max(pesos, key=lambda a: a["peso_kg"]).get("ts")} if pesos else None),
            "melhor_pontos": ({"pts": max(pts, key=lambda a: a["pontos_trofeu"])["pontos_trofeu"],
                               "id": max(pts, key=lambda a: a["pontos_trofeu"]).get("id"),
                               "ts": max(pts, key=lambda a: a["pontos_trofeu"]).get("ts")} if pts else None),
            "um_tiro": sum(1 for a in l if (a.get("tiros") or 1) == 1), "ultimo_ts": max((a.get("ts") or 0 for a in l), default=None)})
    especies.sort(key=lambda e: -e["n"])
    recentes = [{"id": a.get("id"), "ts": a.get("ts"), "especie_nome": nome_especie(a.get("especie")), "especie": a.get("especie"),
                 "grupo_ic": grupo_de(a.get("especie"))[0], "dia": a.get("dia_jogo"), "reserva": a.get("reserva"),
                 "dist_m": round(a["distancia_m"]) if isinstance(a.get("distancia_m"), (int, float)) else None,
                 "arma": nome_item(a.get("arma")) if a.get("arma") else None, "peso_kg": a.get("peso_kg"),
                 "pontos": a.get("pontos_trofeu"), "sexo_nome": a.get("sexo_nome")}
                for a in sorted(ab, key=lambda a: -(a.get("ts") or 0))[:12]]
    return {"total": len(ab), "especies": especies, "recentes": recentes}


# ------------------------------------------------------------------ 11 álbum e 12 pelagens
def pelagens_jogo():
    """Pelagens raras que o jogo tem por espécie (lido da memória do jogo em 14/12; vai junto com o app)."""
    global _PELAGENS
    if _PELAGENS is None:
        try:
            with open(os.path.join(WEB_DIR, "pelagens_jogo.json"), encoding="utf-8") as f:
                _PELAGENS = json.load(f).get("especies") or {}
        except (OSError, ValueError):
            _PELAGENS = {}
    return _PELAGENS


def _pelagens_da(tag):
    p = pelagens_jogo()
    e = p.get(tag) or next((v for t, v in p.items() if _casa(t, tag)), None)
    if not e:
        return None
    tipos = {}
    for sexo in ("macho", "femea"):
        for faixa, d in (e.get(sexo) or {}).items():
            for t in d.get("pelagens") or []:
                tipos.setdefault(t, {"macho": [], "femea": []})[sexo].append(faixa)
    return tipos


def _reserva_de_mapa(mapa):
    """/HS3DefaultMaps/Maps/Texas/Texas_a -> "Texas" (a reserva pela primeira palavra, como no resto do app)."""
    m = (mapa or "").split("/")[-1]
    return m.split("_")[0] if m and not m.startswith("L_") else None


def album(app, jd):
    especies = [e for e in jd.get("especies") or [] if pequeno(e.get("tag")) and not str(e.get("tag")).endswith(".Hub")]
    abates = [a for a in app.dados.get("abates") or [] if pequeno(a.get("especie"))]
    vistos_lend = Counter()
    for a in app.dados.get("avistamentos") or []:
        if pequeno(a.get("especie")) and a.get("lendario"):
            vistos_lend[(a.get("especie"), a.get("lendario"))] += 1
    for lst in (app.dados.get("pequenos_vistos") or {}).values():
        for v in lst:
            if v.get("lendario"):
                vistos_lend[(v.get("esp"), v.get("lendario"))] += 1
    # só as reservas que você tem (onde já caçou ou está agora), não as dos pacotes que não estão na carreira
    minhas = {(a.get("reserva") or "").split("_")[0] for a in app.dados.get("abates") or [] if a.get("reserva")}
    minhas |= {(app.nivel() or "").split("_")[0]} - {""}
    # onde cada espécie vive: o diário de campo do jogo (IncludedMaps); a licença vale para mais de uma reserva
    por_tag = {e.get("tag"): e for e in especies}
    reservas = {}
    for a in jd.get("animais") or []:
        t = a.get("tag")
        if not pequeno(t) or str(t).endswith(".Hub"):
            continue
        e = por_tag.get(t) or {"tag": t}
        for m in {_reserva_de_mapa(mp) for mp in a.get("mapas") or [] if "/DEV" not in mp and "DefaultEditor" not in mp}:
            if m and m in minhas and e not in reservas.setdefault(m, []):
                reservas[m].append(e)
    saida = []
    for res, lst in sorted(reservas.items()):
        itens = []
        for e in sorted(lst, key=lambda e: nome_especie(e.get("tag")) or ""):
            t = e["tag"]
            meus = [a for a in abates if _casa(a.get("especie"), t) and (a.get("reserva") or "").split("_")[0] == res]
            tipos = _pelagens_da(t) or {}
            pel = []
            for tp, quem in sorted(tipos.items()):
                cod = next((k for k, v in LEGENDARIO_TIPO.items() if v == tp), None)
                pel.append({"tipo": tp, "nome": PELAGEM_NOME.get(tp, tp), "macho": quem["macho"], "femea": quem["femea"],
                            "abatida": sum(1 for a in meus if a.get("lendario") == cod),
                            "vista": sum(n for (esp, lend), n in vistos_lend.items() if _casa(esp, t) and lend == cod)})
            itens.append({"tag": t, "especie_nome": nome_especie(t), "grupo_ic": grupo_de(t)[0],
                          "tipo_caca": (e.get("tipo_caca") or "").split(".")[-1], "abates": len(meus),
                          "machos": sum(1 for a in meus if _sexo(a) == 0), "femeas": sum(1 for a in meus if _sexo(a) == 1),
                          "preco_kg": e.get("preco_kg"), "pelagens": pel, "pelagens_lidas": bool(tipos) or t in pelagens_jogo(),
                          "primeiro_ts": min((a.get("ts") or 0 for a in meus), default=None)})
        saida.append({"reserva": res, "especies": itens, "feitas": sum(1 for i in itens if i["abates"]), "total": len(itens)})
    return saida


def montar(app, nivel, nome_item, nome_municao):
    jd = app.cache.json(app.caminho("jogo_dados.json"), None) or {}
    col, lag = colonias_e_lagoas(app, nivel) if nivel else ([], [])
    return {"reserva": nivel, "hora": (app.estado or {}).get("hora"), "colonias": col, "lagoas": lag,
            "caderno": caderno(app, nome_item, nome_municao), "album": album(app, jd)}
