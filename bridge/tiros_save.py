"""Tiros de cada abate, lidos do save do jogo (13/12/2026, listas "da caçada" e "dos animais" do usuário).

O save guarda, para cada abate recolhido da carreira (AnimalBaggingSaveData.PastBagsPerLevel), cada tiro que pegou no
bicho com: arma, munição, postura, se foi da torre, altura sua e do bicho, estado do bicho (comendo, andando,
fugindo…), o vento na hora do tiro (velocidade e direção) e, por impacto: distância percorrida pela bala, velocidade
e energia ao chegar no bicho, se a bala atravessou ou ficou dentro, quanto entrou, órgãos atingidos com o sangramento
de cada um, onde o bicho estava e para onde estava virado. Dos troféus empalhados ele guarda também a energia em cada
órgão até a saída. Da aparência do bicho: o modelo da galhada/chifre de cada lado (com o número de pontas) e o tom do
pelo (saturação e contraste da cor).

Medido nos 429 abates do save do usuário (12/12):
- Ângulo pelo corpo do bicho: o eixo +Y do corpo aponta para a cabeça. Calculado pela posição do tiro e a rotação do
  bicho (ComponentToWorld); bate com o raio da bala no corpo (guardado só nos empalhados) com diferença de 0–2°.
- ResultType "PenetrationResolved" = a bala parou dentro (energia final 0); "PenetrationUnresolved" = atravessou.
- WindVelocity em cm/s (de 0 a 21 m/s). AnimalState: bits do EAnimalState do jogo (1 parado, 2 parado (o jogo chama de "vagando", velocidade ~0), 4 andando,
  8 fugindo, 16 espreitando, 32 atacando, 64 investindo, 128 voando, 256 comendo, 512 dormindo, 1024 investigando,
  2048 acuado); os bits altos não são conhecidos e ficam de fora.
"""
import math

import ano_jogo
import save_props

ESTADOS = [(2048, "acuado pelo cão"), (8, "fugindo"), (64, "investindo"), (32, "atacando"), (16, "espreitando"),
           (1024, "desconfiado"), (512, "deitado"), (256, "comendo"), (128, "voando"), (4, "andando"), (2, "parado"),
           (1, "parado")]
POSTURAS = {"Standing": "em pé", "Crouched": "agachado", "Proned": "deitado"}


def estado_nome(v):
    if not isinstance(v, int) or v < 0:
        return None
    for bit, nome in ESTADOS:
        if v & bit:
            return nome
    return None


def _girar(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    tx, ty, tz = 2 * (y * vz - z * vy), 2 * (z * vx - x * vz), 2 * (x * vy - y * vx)
    return (vx + w * tx + (y * tz - z * ty), vy + w * ty + (z * tx - x * tz), vz + w * tz + (x * ty - y * tx))


def angulo_tiro(origem, local, rotacao):
    """Ângulo (graus) entre o caminho da bala e a frente do bicho: 0 = bala pelas costas, 180 = de frente."""
    try:
        dx, dy = local[0] - origem[0], local[1] - origem[1]
        n = math.hypot(dx, dy)
        f = _girar(rotacao, (0.0, 1.0, 0.0))
        fn = math.hypot(f[0], f[1])
        if n < 1 or fn < 1e-6:
            return None
        c = (dx * f[0] + dy * f[1]) / (n * fn)
        return round(math.degrees(math.acos(max(-1.0, min(1.0, c)))))
    except (TypeError, ValueError, IndexError):
        return None


def lado(ang):
    if ang is None:
        return None
    if ang < 35:
        return "por trás"
    if ang < 70:
        return "diagonal, por trás"
    if ang <= 110:
        return "de lado"
    if ang <= 145:
        return "diagonal, de frente"
    return "de frente"


def vento_do_tiro(vento, origem, local):
    """(km/h, como o vento estava em relação ao tiro). O vento 'corre' no sentido do vetor."""
    try:
        v = math.hypot(vento[0], vento[1])
        if v < 30:                                    # menos de 0,3 m/s
            return 0.0, "sem vento"
        dx, dy = local[0] - origem[0], local[1] - origem[1]
        n = math.hypot(dx, dy)
        c = (vento[0] * dx + vento[1] * dy) / (v * n)
        rel = "pelas suas costas (leva seu cheiro ao bicho)" if c > 0.5 else "de frente (do bicho para você)" if c < -0.5 else "de lado"
        return round(v / 100 * 3.6, 1), rel
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return None, None


def _galhada(malha):
    """'…/SM_WhiteTailedDeer_5P_c#…' → {'pontas': 5, 'modelo': 'c'}; chifres '…Horns_Male_L8_e' → {'tamanho': 8}."""
    if not malha or malha.startswith("None"):
        return None
    nome = malha.split("#")[0].rsplit("/", 1)[-1]
    partes = nome.split("_")
    out = {"modelo": partes[-1] if len(partes[-1]) == 1 else None}
    for p in partes:
        if p.endswith("P") and p[:-1].isdigit():
            out["pontas"] = int(p[:-1])
        elif p.startswith("L") and p[1:].isdigit():
            out["tamanho"] = int(p[1:])
    return out if len(out) > 1 else None


def _tag(d, chave="TagName"):
    return (d or {}).get(chave) if isinstance(d, dict) else None


def _tiro(s):
    hits = [h for h in (s.get("SingleHits") or []) if isinstance(h, dict)]
    if not hits:
        return None
    h0 = hits[0]
    pr0 = h0.get("PenetrationResolution") or {}
    origem = s.get("ProjectileOrigin")
    local = h0.get("AnimalLocation")
    rot = (h0.get("ComponentToWorld") or {}).get("Rotation")
    ang = angulo_tiro(origem, local, rot) if origem and local and rot else None
    vkmh, vrel = vento_do_tiro(s.get("WindVelocity"), origem, local) if s.get("WindVelocity") and origem and local else (None, None)
    orgaos = {}
    energia = 0.0
    atravessou = 0
    for h in hits:
        pr = h.get("PenetrationResolution") or {}
        energia += pr.get("InitialKineticEnergy") or 0
        if str(pr.get("ResultType", "")).endswith("Unresolved"):
            atravessou += 1
        for o in pr.get("DamagePerOrganLocation") or []:
            nome = _tag(o.get("OrganLocation"))
            if nome:
                orgaos[nome] = orgaos.get(nome, 0) + int((o.get("Damage") or {}).get("BloodDamage") or 0)
    secs = pr0.get("ExitPropertiesPerSection") or []
    saida = secs[-1].get("KineticEnergy") if secs and str(pr0.get("ResultType", "")).endswith("Unresolved") else None
    vel = h0.get("AnimalVelocity") or (0, 0, 0)
    est = s.get("AnimalState")
    alt = (s.get("PlayerLocHeight") or 0) - (s.get("AnimalLocHeight") or 0)
    return {
        "arma": ((s.get("WeaponId") or {}).get("PrimaryAssetName")),
        "municao": ((s.get("ProjectileId") or {}).get("PrimaryAssetName")),
        "postura": POSTURAS.get(str(s.get("PlayerStance", "")).split("::")[-1]),
        "torre": bool(s.get("bWasShotFromHuntingStand")),
        "acima_m": round(alt / 100, 1) if s.get("PlayerLocHeight") is not None else None,
        "estado": estado_nome(est), "estado_cod": est,
        "bicho_ms": round(math.hypot(vel[0], vel[1]) / 100, 1),
        "distancia_m": round((h0.get("DistanceTraveledCm") or 0) / 100, 1),
        "velocidade_ms": round((pr0.get("InitialVelocity") or 0) / 100),
        "energia_j": round(energia),
        "bagos": len(hits) if len(hits) > 1 else None,           # espingarda: quantos bagos pegaram
        "atravessou": (atravessou > 0) if len(hits) == 1 else None,
        "energia_saida_j": round(saida) if saida else None,
        "penetrou_cm": round(pr0.get("DistanceTraveledInside") or 0, 1),
        "orgaos": [[n, v] for n, v in orgaos.items()],
        "angulo": ang, "lado": lado(ang),
        "vento_kmh": vkmh, "vento": vrel,
        "local": [round(local[0]), round(local[1]), round(local[2])] if local else None,
    }


def _dia(ticks):
    """Dia N do calendário da reserva na hora da morte (FDateTime: 100 ns desde o ano 1)."""
    return ano_jogo.numero_dia((ticks - 621355968000000000) / 10000) if isinstance(ticks, int) and ticks > 0 else None


def ler(raw):
    """{id do animal: detalhe} de todos os abates do save (raw = save já descomprimido). {} se não deu."""
    d = save_props.ler_propriedade(raw, "PastBagsPerLevel")
    out = {}
    for _nivel, v in d.get("PastBagsPerLevel") or []:
        for b in (v or {}).get("Bags") or []:
            try:
                aid = b.get("AnimalId")
                if aid is None:
                    continue
                c = b.get("AnimalCosmeticInfo") or {}
                tiros = [t for t in (_tiro(s) for s in b.get("InfoList") or []) if t]
                mp = {m.get("Name"): m.get("Value") for m in c.get("MaterialParameters") or [] if isinstance(m, dict)}
                out[aid] = {
                    "identificador": b.get("Identifier"), "dia_reserva": _dia(b.get("TimeOfDeath")),
                    "tiros": tiros,
                    "galhada": {"esq": _galhada(c.get("HeadgearMeshL")), "dir": _galhada(c.get("HeadgearMeshR"))}
                    if (_galhada(c.get("HeadgearMeshL")) or _galhada(c.get("HeadgearMeshR"))) else None,
                    "pelo": {"sat": round(mp["BC Saturation"], 3), "con": round(mp.get("BC Contrast") or 0, 3)}
                    if mp.get("BC Saturation") is not None else None,
                    "especie": _tag(c.get("AnimalTag")),
                }
            except Exception:                         # um abate estranho não derruba os outros
                continue
    return out
