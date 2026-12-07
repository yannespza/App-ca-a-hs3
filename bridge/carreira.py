"""07/12 (usuário: "Todos e também um card pequeno informando clima atual e o próximo e quanto tempo até mudar"):
números que o próprio jogo guarda, lidos pelo mod e organizados para o app.

- Clima: estado["clima"] (mod, a cada 30 s): condição de agora, previsão com início/fim em minutos desde o ano 1
  (o DateTime do jogo) e a velocidade do relógio (4 = 1 hora do jogo dura 15 min reais).
- Carreira: carreira.json (Scripts\\carreira.lua, a cada 60 s): por reserva, distância a pé, abatidos/vendidos/
  empalhados por espécie e abates por tipo de arma; objetivos do diário de campo (meta de cada um e os cumpridos);
  contratos de história já feitos.
- Contratos: contratos_catalogo.CONTRATOS (gerado de tools/dados/contratos_jogo_export.json): quanto cada contrato
  paga de reputação e quais são os contratos de história de cada vendedor.
"""
import datetime
import re

import contratos_catalogo
from especies import nome_especie

MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
ARMAS = (("Rifle.Bolt", "rifle de ferrolho"), ("Rifle.SemiAuto", "rifle semiautomático"), ("Rifle.Lever", "rifle de alavanca"),
         ("Shotgun.DoubleBarrel", "espingarda de dois canos"), ("Shotgun.SemiAuto", "espingarda semiautomática"),
         ("Shotgun.PumpAction", "espingarda de bomba"), ("CrossBow", "besta"), ("Bow.Recurved", "arco recurvo"),
         ("Bow.Compound", "arco composto"), ("Handgun", "revólver/pistola"))
# condições de clima do jogo (WeatherCondition_<nome>): pedaços do nome -> (texto, ícone). Vistas no jogo: Clear_Calm,
# LightClouds, VeryLightClouds (07/12); as outras pelo nome, se aparecerem.
CLIMA_PARTES = (("VeryLightClouds", "Quase sem nuvens", "🌤"), ("LightClouds", "Poucas nuvens", "🌤"),
                ("HeavyClouds", "Muitas nuvens", "☁"), ("Overcast", "Nublado", "☁"), ("Cloudy", "Nublado", "☁"),
                ("Clouds", "Nuvens", "⛅"), ("Thunder", "Tempestade", "⛈"), ("Storm", "Tempestade", "⛈"),
                ("HeavyRain", "Chuva forte", "🌧"), ("LightRain", "Chuva fraca", "🌦"), ("Drizzle", "Garoa", "🌦"),
                ("Rain", "Chuva", "🌧"), ("HeavyFog", "Neblina forte", "🌫"), ("Fog", "Neblina", "🌫"), ("Mist", "Névoa", "🌫"),
                ("Snow", "Neve", "❄"), ("Clear", "Céu limpo", "☀"), ("Sunny", "Ensolarado", "☀"))


def nome_arma_tipo(tag):
    for chave, nome in ARMAS:
        if chave in (tag or ""):
            return nome
    return (tag or "?").rsplit(".", 1)[-1]


def nome_clima(cond):
    """WeatherCondition_Clear_Calm -> ("Céu limpo, sem vento", "☀")."""
    n = (cond or "").replace("WeatherCondition_", "")
    for parte, texto, icone in CLIMA_PARTES:
        if parte in n:
            if "Calm" in n:
                texto += ", sem vento"
            elif "Wind" in n:
                texto += ", com vento"
            return texto, icone
    return (re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n.replace("_", " ")).strip() or "?"), "🌡"


def minutos_jogo(data, hora):
    """Data [ano, mês, dia] + hora do dia (0–24) -> minutos desde 01/01/0001, como o DateTime do jogo."""
    try:
        a, m, d = (int(x) for x in data)
        return (datetime.date(a, m, d) - datetime.date(1, 1, 1)).days * 1440 + float(hora) * 60
    except (TypeError, ValueError):
        return None


def data_texto(data):
    try:
        a, m, d = (int(x) for x in data)
        return f"{'1º' if d == 1 else d} {MESES[m - 1]}"
    except (TypeError, ValueError, IndexError):
        return None


def tempo_texto(minutos):
    m = max(0, int(round(minutos)))
    if m < 1:
        return "menos de 1 min"
    if m < 60:
        return f"{m} min"
    return f"{m // 60}h{m % 60:02d}"


def clima_info(st):
    """Card do clima: agora, o próximo e quanto falta (no relógio do jogo e em tempo real)."""
    c = (st or {}).get("clima")
    if not isinstance(c, dict) or not c.get("atual"):
        return None
    agora_txt, agora_ic = nome_clima(c.get("atual"))
    out = {"agora": agora_txt, "icone": agora_ic, "data": data_texto(c.get("data")), "proximo": None}
    agora = minutos_jogo(c.get("data"), (st or {}).get("hora"))
    prev = [p for p in c.get("prev") or [] if isinstance(p, dict) and p.get("c") and p.get("fim") is not None]
    if agora is None or not prev:
        return out
    atual_cond = c.get("atual")
    # o próximo trecho da previsão, depois de agora, com condição diferente da de agora
    for p in sorted(prev, key=lambda p: p.get("ini") or 0):
        inicio = p.get("ini")
        if inicio is None or inicio <= agora or p["c"] == atual_cond:
            continue
        falta = inicio - agora
        # 07/12 10h55: o jogo deixa a data parada em 1º nov (só a hora anda) e não renova a previsão depois que a hora
        # dá a volta (ex.: dormir): com a hora de manhã e a previsão da noite anterior, o "próximo" saía 12 h à frente.
        # A previsão do jogo cobre ~5 h: mais longe que 6 h é previsão velha, e o selo mostra só o clima de agora.
        if falta > 6 * 60:
            break
        relogio = float(c.get("relogio") or 4) or 4.0
        txt, ic = nome_clima(p["c"])
        out["proximo"] = {"texto": txt, "icone": ic, "em_jogo": tempo_texto(falta), "em_real": tempo_texto(falta / relogio)}
        break
    return out


def contrato_info(cid):
    """Do catálogo: reputação, sequência e dificuldade de um contrato do jogo (id DA_Contract_...)."""
    return contratos_catalogo.CONTRATOS.get((cid or "").split(":")[-1].split(".")[-1])


def _mapa_de(mapas, nivel):
    for k, v in (mapas or {}).items():
        if nivel and k.rsplit("/", 1)[-1] == nivel:
            return v
    return None


def historia(carreira, nivel, vendedor):
    """Contratos de história do vendedor nesta reserva: quais você já fez."""
    if not nivel:
        return None
    feitos = set((_mapa_de((carreira or {}).get("mapas"), nivel) or {}).get("historia") or [])
    lista = [{"titulo": re.sub(r"\{[^}]*\}", "…", c["titulo"] or "?"), "feito": cid in feitos}
             for cid, c in sorted(contratos_catalogo.CONTRATOS.items())
             if c["historia"] and c["vendedor"] == vendedor and nivel in c["mapas"] and "_Onboarding_" not in cid]
    if not lista:
        return None
    return {"feitos": sum(1 for x in lista if x["feito"]), "total": len(lista), "lista": lista}


def _texto_objetivo(o):
    meta = o.get("meta")
    cls = o.get("classe") or ""
    if cls.endswith("BaggedAnimal"):
        return f"Cace {meta} {nome_especie(o.get('especie')) or '?'}".lower().capitalize()
    if cls.endswith("FindAnimalTracks"):
        return f"Encontre {meta} rastro{'s' if (meta or 0) != 1 else ''} de {(nome_especie(o.get('especie')) or '?').lower()}"
    if cls.endswith("WeaponTypeKills"):
        return f"Cace {meta} {'animal' if meta == 1 else 'animais'} com {nome_arma_tipo(o.get('arma'))}"
    if cls.endswith("PlayerMovement"):
        if o.get("metros"):
            km = o["metros"] / 1000
            return f"Caminhe {km:g} km"
        return "Caminhe"
    return re.sub(r"\{[^}]*\}", "…", o.get("titulo") or "?")


def objetivos(carreira, nivel_app=None):
    """Objetivos do diário de campo da reserva em que o mod leu (o jogo monta só os da reserva atual)."""
    if not isinstance(carreira, dict):
        return None
    nivel = carreira.get("nivel") or nivel_app
    m = _mapa_de(carreira.get("mapas"), nivel) or {}
    feitos = set(m.get("objetivos_feitos") or [])
    abates, pegadas, armas = m.get("abates") or {}, m.get("pegadas") or {}, m.get("tipos_arma") or {}
    lista, gerais = [], []
    for o in carreira.get("objetivos") or []:
        if not isinstance(o, dict):
            continue
        cls = o.get("classe") or ""
        chave = f"{o.get('gerador') or ''}|{o.get('assunto') or ''}|{o.get('tipo') or ''}"
        feito = chave in feitos
        if cls.endswith("AllGeneratedObjectives"):
            gerais.append({"texto": _texto_objetivo(o), "feito": feito, "grupo": "geral"})
            continue
        prog, meta, grupo, especie = None, o.get("meta"), "outros", None
        if cls.endswith("BaggedAnimal"):
            prog, grupo, especie = (abates.get(o.get("especie")) or {}).get("n", 0), "caca", o.get("especie")
        elif cls.endswith("FindAnimalTracks"):
            prog, grupo, especie = pegadas.get(o.get("especie"), 0), "rastros", o.get("especie")
        elif cls.endswith("WeaponTypeKills"):
            prog, grupo = armas.get(o.get("arma"), 0), "armas"
        elif cls.endswith("PlayerMovement"):
            prog, meta, grupo = int(m.get("andou") or 0), o.get("metros"), "caminhada"
        if meta:
            prog = min(int(prog or 0), int(meta))
            feito = feito or prog >= meta
        lista.append({"texto": _texto_objetivo(o), "progresso": prog, "meta": meta, "feito": feito, "grupo": grupo,
                      "especie": especie, "especie_nome": nome_especie(especie) if especie else None})
    lista.sort(key=lambda x: (x["feito"], x["grupo"], x["especie_nome"] or "", x["meta"] or 0))
    todos = lista + gerais
    return {"reserva": nivel, "feitos": sum(1 for x in todos if x["feito"]), "total": len(todos), "lista": lista,
            "gerais": gerais}


def resumo(carreira):
    """Carreira por reserva (sem as pegadas, a pedido do usuário): distância a pé, abates por espécie e por tipo de arma."""
    if not isinstance(carreira, dict):
        return []
    out = []
    for caminho, m in sorted((carreira.get("mapas") or {}).items()):
        if not isinstance(m, dict) or "Lobby" in caminho or "Hub" in caminho:
            continue
        especies = [{"especie": t, "nome": nome_especie(t) or t, "n": int(v.get("n") or 0),
                     "vendidos": int(v.get("vendidos") or 0), "empalhados": int(v.get("empalhados") or 0)}
                    for t, v in (m.get("abates") or {}).items() if isinstance(v, dict)]
        especies.sort(key=lambda e: -e["n"])
        armas = sorted(({"nome": nome_arma_tipo(t), "n": int(n or 0)} for t, n in (m.get("tipos_arma") or {}).items()),
                       key=lambda a: -a["n"])
        nivel = caminho.rsplit("/", 1)[-1]
        out.append({"nivel": nivel, "km": round(float(m.get("andou") or 0) / 1000, 1),
                    "abates": sum(e["n"] for e in especies), "vendidos": sum(e["vendidos"] for e in especies),
                    "empalhados": sum(e["empalhados"] for e in especies), "especies": especies, "armas": armas,
                    "historia": len(m.get("historia") or [])})
    return out
