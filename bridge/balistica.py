"""Energia das munições (joules) para comparar armas (66) e avisar no card de avistamento (68).

O jogo guarda massa e velocidade de cada bala em classes que só carregam por um caminho que derrubou o jogo
(registro de assets, 02/12). Então aqui ficam os valores de referência das cargas de fábrica de cada calibre
(energia na boca do cano) e uma perda por distância aproximada. Se um dia o jogo mostrar os números de verdade,
basta trocar a tabela.

Energia em J; perda: fração perdida a cada 100 m (E(d) = E0 * (1 - perda) ** (d / 100)).
"""

# calibre (tag do jogo) -> (nome, energia na boca em J, perda a cada 100 m, tipo)
# tipo: "bala" (rifle e bala única), "chumbo" (cartuchos de chumbo: vale o alcance), "flecha" (arco e besta)
REFERENCIA = {
    "Inventory.Ammo.Bullet.22.LR": (".22 LR", 190, 0.28, "bala"),
    "Inventory.Ammo.Bullet.22-250.Rem": (".22-250 Rem", 2200, 0.25, "bala"),
    "Inventory.Ammo.Bullet.223.Rem": (".223 Rem", 1750, 0.25, "bala"),
    "Inventory.Ammo.Bullet.243.Win": (".243 Win", 2600, 0.16, "bala"),
    "Inventory.Ammo.Bullet.270.Win": (".270 Win", 3700, 0.13, "bala"),
    "Inventory.Ammo.Bullet.270.WSM": (".270 WSM", 4100, 0.12, "bala"),
    "Inventory.Ammo.Bullet.27.Nosler": ("27 Nosler", 4800, 0.10, "bala"),
    "Inventory.Ammo.Bullet.308.Win": (".308 Win", 3600, 0.15, "bala"),
    "Inventory.Ammo.Bullet.30-06.Spr": (".30-06 Spr", 3900, 0.14, "bala"),
    "Inventory.Ammo.Bullet.300.Win": (".300 Win Mag", 4750, 0.12, "bala"),
    "Inventory.Ammo.Bullet.338.WM": (".338 WM", 5250, 0.12, "bala"),
    "Inventory.Ammo.Bullet.9-3x62": ("9.3x62", 4800, 0.16, "bala"),
    "Inventory.Ammo.Bullet.30-30": ("30-30", 2550, 0.23, "bala"),
    "Inventory.Ammo.Bullet.38-40.Win": (".38-40 Win", 750, 0.28, "bala"),
    "Inventory.Ammo.Shell.12G.Slug": ("Bala única cal. 12", 3200, 0.40, "bala"),
    "Inventory.Ammo.Shell.20G.Slug": ("Bala única cal. 20", 2400, 0.40, "bala"),
    "Inventory.Ammo.Shell.12G.Buck": ("Chumbo grosso cal. 12", 2900, 0.85, "chumbo"),
    "Inventory.Ammo.Shell.20G.Buck": ("Chumbo grosso cal. 20", 2100, 0.85, "chumbo"),
    "Inventory.Ammo.Shell.12G.Bird": ("Chumbo para aves cal. 12", 2500, 0.90, "chumbo"),
    "Inventory.Ammo.Shell.20G.Bird": ("Chumbo para aves cal. 20", 1800, 0.90, "chumbo"),
    "Inventory.Ammo.Shell.12G.Bird.Medium": ("Chumbo médio cal. 12", 2600, 0.88, "chumbo"),
    "Inventory.Ammo.Shell.20G.Bird.Medium": ("Chumbo médio cal. 20", 1900, 0.88, "chumbo"),
    "Inventory.Ammo.Arrow.350gr": ("Flecha 350 gr", 88, 0.08, "flecha"),
    "Inventory.Ammo.Arrow.450gr": ("Flecha 450 gr", 105, 0.07, "flecha"),
    "Inventory.Ammo.Arrow.550gr": ("Flecha 550 gr", 120, 0.06, "flecha"),
    "Inventory.Ammo.Bolt.350gr": ("Virote 350 gr", 105, 0.08, "flecha"),
    "Inventory.Ammo.Bolt.450gr": ("Virote 450 gr", 125, 0.07, "flecha"),
    "Inventory.Ammo.Bolt.550gr": ("Virote 550 gr", 145, 0.06, "flecha"),
}

# alcance bom / máximo (m) dos cartuchos de chumbo
ALCANCE_CHUMBO = {"Buck": (30, 45), "Bird": (35, 50)}

# energia no impacto (J): (boa a partir de, fraca a partir de) por porte do animal
LIMITES = {
    "bala": {"pequeno": (150, 80), "medio": (1600, 1000), "grande": (2700, 2000)},
    "flecha": {"pequeno": (34, 25), "medio": (57, 45), "grande": (88, 70)},
}

GRANDES = ("Elk", "Bear", "Bison", "Moose", "Cougar")
PEQUENOS = ("Rabbit", "Hare", "Fox", "Bobcat", "Coyote", "Bird", "Turkey", "Raccoon", "Squirrel")


def porte(tag):
    t = tag or ""
    if any(k in t for k in GRANDES):
        return "grande"
    if any(k in t for k in PEQUENOS):
        return "pequeno"
    return "medio"


def info(calibre):
    r = REFERENCIA.get(calibre or "")
    if not r:
        return None
    return {"calibre": calibre, "nome": r[0], "e0": r[1], "perda": r[2], "tipo": r[3]}


def energia(calibre, dist_m):
    r = REFERENCIA.get(calibre or "")
    if not r:
        return None
    d = max(0.0, float(dist_m or 0))
    return r[1] * (1 - r[2]) ** (d / 100.0)


def avaliar(calibre, dist_m, especie, compativel=None):
    """Nota do tiro: {"nivel": "boa"|"fraca"|"ineficaz", "energia": J ou None, "texto": ...}.
    compativel=False (tabela de calibres do jogo) já é ineficaz."""
    r = info(calibre)
    if not r:
        return None
    p = porte(especie)
    if compativel is False:
        return {"nivel": "ineficaz", "energia": None, "texto": "calibre não serve", "calibre": r["nome"]}
    if r["tipo"] == "chumbo":
        boa, maximo = ALCANCE_CHUMBO["Buck" if ".Buck" in calibre else "Bird"]
        d = dist_m or 0
        nivel = "boa" if d <= boa else "fraca" if d <= maximo else "ineficaz"
        return {"nivel": nivel, "energia": None, "texto": f"chumbo: bom até {boa} m", "calibre": r["nome"]}
    e = energia(calibre, dist_m)
    boa, fraca = LIMITES[r["tipo"]][p]
    nivel = "boa" if e >= boa else "fraca" if e >= fraca else "ineficaz"
    return {"nivel": nivel, "energia": round(e), "texto": f"{round(e):,} J".replace(",", "."), "calibre": r["nome"]}


def curva(calibre, distancias=(0, 50, 100, 200, 300, 400)):
    return [(d, round(energia(calibre, d) or 0)) for d in distancias]
