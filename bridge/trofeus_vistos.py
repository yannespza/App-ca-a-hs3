"""Aba "Troféus vistos" (05/12/2026, pedido do usuário): só os avistamentos de possíveis troféus.

Para cada animal marcado no binóculo que pode dar troféu: o último lugar onde foi visto (com os dados dele),
a zona da espécie onde estava e o ponto de viagem rápida mais perto dessa zona (botão Viajar no app).

Tudo sai do que o app já guarda (avistamentos, abates, censo do save, zonas e pontos do mapa). Nada aqui mexe no jogo.

Quando é "possível troféu" (é estimativa, não a medalha):
- pelagem rara (lendário);
- genética × pontos máximos da espécie dá ouro ou mais (a mesma conta da "Possível taxidermia" da ficha);
- um dos 3 melhores machos adultos da espécie na reserva pelo censo do save;
- promessa: macho de potencial genético alto (>= 75%), que pode chegar lá.
Em cervos, carneiros e antílopes só o macho dá troféu (chifre); nas outras espécies vale qualquer sexo.
Animais que você já abateu ou que sumiram do censo (morreram) saem da lista.
"""
import math
import re

import censo
import genetica
from especies import nome_especie, nome_pelagem, grupo_de, NOME_ZONA_TIPO, SEXO

POTENCIAL_PROMESSA = 0.75
ZONA_RAIO_M = 400            # zona da espécie a até 400 m do avistamento = "a zona onde foi visto"
SO_MACHO = re.compile(r"Bison|Deer|Elk|Moose|Caribou|Sheep|Goat|Antelope|Pronghorn|Nilgai|Ibex|Chamois|Roe|Fallow")   # 05/12: sem "Red" (pegava a raposa-vermelha; o cervo-vermelho já é Deer)
MEDALHAS = (("Platinum", "platina"), ("Diamond", "platina"), ("Gold", "ouro"), ("Silver", "prata"), ("Bronze", "bronze"))


def _dist(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100


def _mesma(a, b):
    return bool(a and b) and (a == b or a.startswith(b + ".") or b.startswith(a + "."))


def _dados_especie(c, esp):
    """Entrada da espécie no jogo_dados.json (medalhas, pontos máximos)."""
    try:
        return c.dados_especie_jogo(esp) or {}
    except Exception:
        return {}


def medalha_estimada(c, a):
    """(pontos estimados, nome da medalha, pontos para ouro) pela genética × pontos máximos da espécie."""
    e = _dados_especie(c, a.get("especie"))
    (med, mx), gen = censo.medalhas_do_sexo(e, a.get("sexo")), a.get("genetica")
    if not isinstance(gen, (int, float)) or not isinstance(mx, (int, float)) or not med:
        return None, None, None
    est = genetica.pontos(a.get("especie"), a.get("sexo"), gen, mx)       # 29/12: reta dos abates
    ouro = next((v for k, v in med.items() if k.split(".")[-1] == "Gold"), None)
    nome = None
    for chave, pt in MEDALHAS:
        lim = next((v for k, v in med.items() if k.split(".")[-1] == chave), None)
        if isinstance(lim, (int, float)) and est >= lim:
            nome = pt
            break
    return round(est), nome, ouro


def avaliar(c, a, pop):
    """Motivos para o animal ser um possível troféu (lista vazia = não é) e o nível: 'forte' ou 'promessa'."""
    esp = a.get("especie") or ""
    if SO_MACHO.search(esp) and a.get("sexo") != 0:
        return [], None, {}
    motivos, forte = [], False
    extra = {}
    if a.get("lendario"):
        motivos.append(f"pelagem rara: {nome_pelagem(a.get('lendario')).lower()}")
        forte = True
    est, med, ouro = medalha_estimada(c, a)
    extra.update({"pontos_est": est, "medalha_est": med, "pontos_ouro": round(ouro) if isinstance(ouro, (int, float)) else None})
    if med in ("ouro", "platina"):
        motivos.append(f"pode dar {med} (cerca de {est} pts)")
        forte = True
    dq = None
    if pop:
        try:
            dq = censo.destaque(pop, a.get("id"), esp)
        except Exception:
            dq = None
    if dq and dq.get("posicao"):
        extra["posicao"], extra["de"] = dq["posicao"], dq.get("de")
        if dq["posicao"] <= 3 and (dq.get("de") or 0) >= 3:
            motivos.append(f"{dq['posicao']}º melhor macho da reserva (de {dq['de']})")
            forte = True
    pot = a.get("potencial")
    if isinstance(pot, (int, float)) and pot >= POTENCIAL_PROMESSA and (a.get("sexo") == 0 or not SO_MACHO.search(esp)):
        if not forte:
            motivos.append(f"potencial genético alto ({round(pot * 100)}%)")
    if not motivos:
        return [], None, extra
    return motivos, ("forte" if forte else "promessa"), extra


def zona_do_avistamento(zonas, a):
    """A zona da espécie mais perto de onde o animal foi visto (até ZONA_RAIO_M)."""
    pos = a.get("pos")
    if not isinstance(pos, dict) or "x" not in pos:
        return None
    zs = [z for z in zonas if _mesma(z.get("especie"), a.get("especie")) and "x" in z]
    if not zs:
        return None
    z = min(zs, key=lambda z: _dist(z, pos))
    d = _dist(z, pos)
    if d > ZONA_RAIO_M:
        return None
    return {"x": z["x"], "y": z["y"], "tipo": z.get("tipo"), "tipo_nome": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
            "descoberta": bool(z.get("descoberta")), "dist_m": round(d)}


def viagem_mais_perto(pontos, ref):
    """O ponto de viagem rápida (agente, acampamento, torre ou barraca do app) mais perto do ponto de referência."""
    if not pontos or not isinstance(ref, dict):
        return None
    p = min(pontos, key=lambda p: _dist(p, ref))
    return {"nome": p.get("nome"), "x": p["x"], "y": p["y"], "z": p.get("z") or 0, "metros": round(_dist(p, ref))}


def _acompanhar(c, painel, a, k, sim_bichos, sim_mortos):
    """Situação do troféu pela simulação (sem posição): {"estado": "vivo"|"sumiu", "tocaia": {zona}|None,
    "motivo"}. tocaia = a zona para onde ele está indo (ou onde está parado), para o botão "Tocaia para ele"."""
    if k in sim_mortos:
        return {"estado": "sumiu"}
    if not sim_bichos or not str(k).isdigit() or int(k) not in sim_bichos:
        return None
    out = {"estado": "vivo", "tocaia": None}
    try:
        z, motivo = painel.zona_do_alvo(c, int(k), a.get("especie"))
        if z is not None:
            out["tocaia"] = {"x": z["x"], "y": z["y"], "tipo_nome": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                             "indo": False, "vivo": bool(z.get("vivo"))}
        else:
            out["motivo"] = motivo
    except Exception as e:
        print("espreita do troféu:", e)
    return out


def lista(c):
    """Os possíveis troféus avistados na reserva atual (ou na última com avistamentos, fora de reserva)."""
    import painel          # painel importa muita coisa; aqui só quando a aba pede
    d = c.dados
    av = d.get("avistamentos") or []
    nivel = c.nivel() if c.em_reserva() else None
    if not nivel or nivel == "L_Hub":
        nivel = next((x.get("reserva") for x in reversed(av) if x.get("reserva") and x.get("reserva") != "L_Hub"), None)
    if not nivel:
        return {"ok": True, "reserva": None, "itens": [], "aqui": False}
    aqui = bool(c.em_reserva() and c.nivel() == nivel)
    pop = c.pop_aqui(nivel)
    abatidos = {str(x.get("id")) for x in d.get("abates") or [] if x.get("id") is not None}
    ultimo, vezes, primeiro = {}, {}, {}
    for x in av:
        if x.get("reserva") != nivel or x.get("id") is None:
            continue
        k = str(x["id"])
        ultimo[k] = x
        vezes[k] = vezes.get(k, 0) + 1
        primeiro.setdefault(k, x.get("dia"))
    zonas = c.zonas() if aqui else []
    pontos = painel.pontos_viagem(c) if aqui else []
    # 06/12 (usuário): o mapa continua com a última posição vista no binóculo, mas o app acompanha o troféu pela
    # simulação do jogo (vivo? sumiu? para que zona vai?) sem mostrar onde ele está.
    sim_bichos, sim_mortos = {}, set()
    if aqui:
        try:
            import simulacao
            sim_bichos = simulacao.bichos(c)
            sim_mortos = {str(m.get("id")) for m in simulacao.mortes_recentes(c, nivel, 200)}
        except Exception as e:
            print("troféus na simulação:", e)
    st = c.estado or {}
    itens = []
    for k, x in ultimo.items():
        if k in abatidos:
            continue
        vivo = None
        if pop and str(k).isdigit():
            vivo = int(k) in pop.get("animais", {})
            if not vivo:
                continue                                  # sumiu do censo do save: morreu (abatido por você ou natural)
        motivos, nivel_t, extra = avaliar(c, x, pop)
        if not motivos:
            continue
        a = dict(x)
        esp = a.get("especie")
        chave, nome = grupo_de(esp)
        a.update({"grupo": chave, "grupo_nome": nome, "especie_nome": nome_especie(esp) or nome,
                  "sexo_nome": SEXO.get(a.get("sexo"), "?"), "motivos": motivos, "nivel": nivel_t,
                  "vezes": vezes[k], "primeiro_dia": primeiro.get(k), **extra})
        try:
            a["idade_classe"] = c.classe_idade(a)
        except Exception:
            a["idade_classe"] = None
        zona = zona_do_avistamento(zonas, a)
        a["zona"] = zona
        ref = {"x": zona["x"], "y": zona["y"]} if zona else a.get("pos")
        a["viagem"] = viagem_mais_perto(pontos, ref)
        if a["viagem"] and isinstance(a.get("pos"), dict):
            a["viagem"]["ate_avistamento_m"] = round(_dist(a["viagem"], a["pos"]))
        a["distancia_m"] = round(_dist(st["pos"], a["pos"])) if aqui and isinstance(st.get("pos"), dict) and isinstance(a.get("pos"), dict) else None
        a["sim"] = _acompanhar(c, painel, a, k, sim_bichos, sim_mortos) if aqui else None
        itens.append(a)
    itens.sort(key=lambda a: (a["nivel"] != "forte", -(a.get("ts") or 0)))
    return {"ok": True, "reserva": nivel, "aqui": aqui, "itens": itens, "dia_jogo": d.get("dia_jogo"),
            "censo": bool(pop)}

