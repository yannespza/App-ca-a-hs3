"""Nomes das espécies e dos grupos de animais, geometria simples e tabelas fixas usadas em todo o app.
Saiu de companion.py em 03/12/2026 (divisão do arquivo grande, sem mudar o que o app faz)."""
import functools
import math


# ------------------------------------------------------------------ catálogo
GRUPOS = [
    # (chave, nome em português, palavras que identificam no tag/classe)
    ("pato", "Pato / marreca", ["duck", "mallard", "pintail", "bufflehead", "teal", "wigeon", "canvasback"]),
    ("ganso", "Ganso", ["goose"]),
    ("peru", "Peru-selvagem", ["turkey"]),
    ("faisao", "Faisão / perdiz", ["pheasant", "chukar", "partridge", "grouse", "woodcock"]),
    ("codorna", "Codorna", ["quail"]),
    ("pomba", "Pomba", ["dove", "pigeon"]),
    ("antilope", "Antílope", ["antelope", "nilgai", "oryx"]),
    ("felino", "Felino", ["feline", "bobcat", "cougar", "puma", "lion", "lynx"]),
    ("roedor", "Cão-da-pradaria", ["prairiedog"]),
    ("cervo", "Veado", ["deer", "cervidae"]),
    ("alce", "Uapiti / Alce", ["elk", "moose", "wapiti"]),
    ("antilocapra", "Antilocapra", ["pronghorn"]),
    ("porco", "Javali / queixada", ["hog", "boar", "pig", "suidae", "javelina", "peccary"]),
    ("coiote", "Coiote", ["coyote", "raccoondog"]),
    ("lobo", "Lobo", ["wolf"]),
    ("raposa", "Raposa", ["fox", "marten"]),
    ("coelho", "Coelho / lebre", ["rabbit", "hare", "jackrabbit", "cottontail"]),
    ("urso", "Urso", ["bear"]),
    ("carneiro", "Carneiro / cabra", ["sheep", "bighorn", "goat", "ram", "aoudad", "mouflon"]),
    ("bisao", "Bisão", ["bison", "buffalo"]),
]

@functools.lru_cache(maxsize=4096)
def _grupo_de(texto):
    t = texto.lower().replace("_", "")
    for chave, nome, palavras in GRUPOS:
        if any(p in t for p in palavras):
            return chave, nome
    return "outro", "Outro animal"


def grupo_de(texto):
    """(chave, nome) do grupo do animal. 22/12 (revisão): o resultado fica guardado por texto; só as zonas pediam
    isto 1.766 vezes a cada 10 s."""
    return _grupo_de(texto or "")


# Nomes em português do Brasil, iguais aos do próprio jogo (diário de campo). O app usa primeiro os
# títulos lidos do jogo (TITULOS_JOGO); esta tabela só vale enquanto os dados do jogo não foram lidos.
NOMES_PT = {
    "Antelope.Nilgai": "Nilgai", "Antelope.ScimitarOryx": "Órix-de-cimitarra", "Bear.Black": "Urso-negro",
    "Bear.Brown": "Urso-pardo", "Bird.Chukar": "Perdiz-chukar", "Bird.Dove.Mourning": "Pomba-chorona",
    "Bird.Duck.Black": "Pato-preto-americano", "Bird.Duck.Bufflehead": "Marreca-de-cabeça-bufa",
    "Bird.Duck.NorthernPintail": "Marreca-de-rabo-pintado-do-norte", "Bird.Duck.Mallard": "Pato-real",
    "Bird.Duck.Tufted": "Marreca-de-topete", "Bird.Goose.Canada": "Ganso-canadense-gigante",
    "Bird.Goose.Graylag": "Ganso-patola-cinzento", "Bird.Grouse.Black": "Galo-lira-preto",
    "Bird.MontezumaQuail": "Codorna-de-Montezuma", "Bird.Partridge.Gray": "Perdiz-cinzenta", "Bird.Pheasant": "Faisão-comum",
    "Bird.Quail": "Codorna-escamada", "Bird.Teal.GreenWinged": "Marreca-de-asa-verde",
    "Bird.Turkey.RioGrande": "Peru-selvagem do Rio Grande", "Bird.Woodcock": "Galinhola-eurasiana",
    "Bison.American": "Bisão das planícies", "Bison": "Bisão-europeu", "Boar": "Javali da Europa Central",
    "Canine.Coyote": "Coiote das planícies do Texas", "Deer.DesertMule": "Veado-mula do deserto",
    "Deer.MountainMule": "Veado-mula das Montanhas Rochosas", "Deer.Red": "Veado-vermelho", "Deer.Roe": "Corça-ocidental",
    "Deer.WhiteTail": "Veado-de-cauda-branca", "Elk": "Uapiti das Montanhas Rochosas",
    "Feline.Bobcat": "Lince-pardo", "Feline.Cougar": "Puma", "Feline.Lynx": "Lince-do-norte", "Fox.Red": "Raposa-vermelha",
    "Hare.Brown": "Lebre-comum", "Hare.JackRabbit": "Lebre-de-cauda-preta", "Marten": "Marta-do-pinheiro europeia",
    "Moose": "Alce", "Peccary.Collared": "Queixada-de-coleira", "Pig.Feral": "Javali selvagem",
    "PrairieDog.BlackTail": "Cão-da-pradaria-de-cauda-preta", "Pronghorn.American": "Antilocapra-americano",
    "Rabbit.CottonTail": "Coelho-de-cauda-de-algodão", "RaccoonDog": "Cão-guaxinim-comum",
    "Sheep.Aoudad": "Aoudad", "Sheep.Bighorn": "Carneiro-selvagem", "Sheep.Mouflon": "Muflão", "Wolf.Gray": "Lobo-cinzento",
}
TITULOS_JOGO = {}   # "Animals.Types.Deer.WhiteTail.Texas" -> "Veado-de-cauda-branca" (do diário do jogo, jogo_dados.json)


def nome_especie(tag):
    """Nome em português da espécie a partir da tag do jogo (Animals.Types.Deer.WhiteTail.Texas -> Veado-de-cauda-branca)."""
    if not tag:
        return None
    if tag in TITULOS_JOGO:
        return TITULOS_JOGO[tag]
    pref = [t for t in TITULOS_JOGO if t.startswith(tag + ".") or tag.startswith(t + ".")]
    if pref:
        return TITULOS_JOGO[sorted(pref, key=len)[0]]
    resto = tag.replace("Animals.Types.", "")
    for chave in sorted(NOMES_PT, key=len, reverse=True):
        if resto == chave or resto.startswith(chave + "."):
            return NOMES_PT[chave]

    def espacar(t):
        out = ""
        for i, c in enumerate(t):
            if i and c.isupper() and not t[i - 1].isupper():
                out += " "
            out += c
        return out

    partes = [p for p in tag.split(".")[2:] if p.lower() not in ("texas", "colorado", "a", "b")] or tag.split(".")[-1:]
    if len(partes) == 2:
        if partes[0].lower() in partes[1].lower():
            return espacar(partes[1])
        return f"{espacar(partes[1])} {espacar(partes[0])}"
    return espacar(partes[-1])


SEXO = {0: "Macho", 1: "Fêmea", 2: "Indefinido"}
# 05/12: pelagem = LegendaryStatus do jogo (ELegendaryType). O binóculo manda o número; no save vem o nome
# (conferido em 05/12 com abates: 1 = Albino, 3 = Piebald; 2 = Melanistic pela ordem do enum).
PELAGEM = {0: "Comum", 1: "Albino", 2: "Melânico", 3: "Malhado"}


def nome_pelagem(v):
    """Nome da pelagem a partir do LegendaryStatus (número do binóculo, True/False do censo antigo ou nome do save)."""
    if v is None or v is False or v == 0 or v == "None":
        return "Comum"
    if isinstance(v, bool):
        return "Rara"
    if isinstance(v, str):
        return {"Albino": "Albino", "Melanistic": "Melânico", "Piebald": "Malhado"}.get(v, v)
    return PELAGEM.get(int(v), "Rara")
NOME_ZONA_TIPO = {"Drinking": "bebida", "Eating": "alimentação", "Sleeping": "descanso", "Roaming": "circulação",
                  "Bando": "onde o bando está agora"}      # 08/12: espreita no bicho ao vivo, fora das zonas


# ------------------------------------------------------------------ geometria
def distancia_m(a, b):
    if not a or not b:
        return None
    dx, dy, dz = a["x"] - b["x"], a["y"] - b["y"], a.get("z", 0) - b.get("z", 0)
    return math.sqrt(dx * dx + dy * dy + dz * dz) / 100.0


def direcao(jogador, alvo, yaw):
    """Ângulo relativo (graus) do alvo em relação para onde o jogador olha. 0 = frente, 90 = direita."""
    if not jogador or not alvo or yaw is None:
        return None
    ang = math.degrees(math.atan2(alvo["y"] - jogador["y"], alvo["x"] - jogador["x"]))
    rel = (ang - yaw + 540) % 360 - 180
    return rel


# ------------------------------------------------------------------ missões


def nome_grupo(chave):
    return dict((g[0], g[1]) for g in GRUPOS).get(chave, chave)


ARMA_TIPOS = {}   # "ID_Browning_XBolt_EV" -> "rifle" | "espingarda" | "arco" | "curta_arma" (preenchido com jogo_dados.json)


def arma_tipo_de(arma):
    return ARMA_TIPOS.get((arma or "").split(":")[-1])


def dentro(pos, local, raio_m=60):
    d = distancia_m(pos, local)
    return d is not None and d <= raio_m
