"""A genética de cada animal pela conta do próprio jogo, e o que sai dela: auge, troféu e peso (29/12/2026).

29/12 06h38 (usuário: "Quero de 1 a 5 mas apenas que o app saiba ler isso, não precisa mostrar nos cards… a genética fica
apenas pra conhecimento do app, assim se torna mais assertivo"). Nada daqui vira tela nova: serve para as contas que já
existem (Espreita, missões, medalha estimada, Earl) acertarem mais.

    genética de hoje = potencial × sen(90° × idade ÷ idade do auge da espécie)

Medido em 28/12 em 501 abates do save e 838 leituras do binóculo: fecha em todas (erro de até 0,05 ponto). Depois do auge
ela desce um pouco. O save traz potencial e idade de todo animal médio e grande; caça pequena e aves não ficam no save.
  * troféu: pontos = reta por espécie e sexo dos abates do caçador (medalha certa em 414 de 460; genética × máximo, 343).
    Muito acima da maior genética já abatida a reta chuta para cima, e por isso para ali (66 de 74 certas; solta, 56);
  * peso: dentro da mesma faixa de idade ele acompanha a genética. Sai uma faixa em kg, não um número.
"""
import math

# idade do auge, em dias, por espécie (medida nos abates de 31/10 a 28/12). Espécie fora daqui: o app mede sozinho
AUGE = {"Animals.Types." + k: v for k, v in {
    "Antelope.Nilgai": 3336, "Antelope.ScimitarOryx": 3654, "Bear.Black": 4924, "Bird.Chukar": 1112, "Bird.Dove.Mourning": 952,
    "Bird.Duck.Black": 3812, "Bird.Duck.Bufflehead": 1588, "Bird.Duck.NorthernPintail": 1430, "Bird.Goose.Canada": 4448,
    "Bird.MontezumaQuail": 1112, "Bird.Pheasant": 2700, "Bird.Quail": 1270, "Bird.Teal.GreenWinged": 3652,
    "Bird.Turkey.RioGrande": 1588, "Bison.American.Plains": 4130, "Canine.Coyote.Plains": 1748, "Deer.DesertMule": 2700,
    "Deer.MountainMule": 2700, "Deer.WhiteTail.Colorado": 1906, "Deer.WhiteTail.Texas": 1906, "Elk": 4448,
    "Feline.Bobcat.Colorado": 2860, "Feline.Bobcat.Texas": 2876, "Feline.Cougar": 3494, "Fox.Red": 1430, "Hare.JackRabbit": 1588,
    "Peccary.Collared": 2858, "Pig.Feral": 1746, "PrairieDog.BlackTail": 952, "Pronghorn.American": 2858,
    "Rabbit.CottonTail.Colorado": 1270, "Rabbit.CottonTail.Texas": 1270, "Sheep.Aoudad": 2860, "Sheep.Bighorn.Colorado": 3336,
    "Sheep.Bighorn.Texas": 3336, "Wolf.Gray": 2064}.items()}
DIAS_POR_DIA_JOGO = 365 / 3    # um ano dos bichos = 3 dias do jogo
_medido = {}                   # espécie -> auge medido nas leituras deste caçador (vale mais que a tabela)
_retas = {}                    # (espécie, sexo) -> (a, b, teto): pontos = a × genética + b, até a genética `teto`
FOLGA_RETA = 0.05              # quanto a reta vale além da maior genética já abatida


def _n(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _mediana(v):
    v = sorted(v)
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2


# ---------------------------------------------------------------- aprender
def calibrar(leituras):
    """leituras: abates e marcações com espécie, idade_dias, genetica, potencial (e sexo, faixa_idade e pontuacao/pontos_trofeu).
    Mede o auge de espécie nova (ou se o jogo mudar a conta) e a reta do troféu."""
    auge, pontos = {}, {}
    for a in leituras or []:
        e, d, g, p = a.get("especie"), a.get("idade_dias"), a.get("genetica"), a.get("potencial")
        if not e or not _n(d) or not _n(g) or d <= 0:
            continue
        if _n(p) and p >= 0.2 and 0.05 < g / p < 0.985:            # perto do auge a curva é plana: não dá para medir
            s = math.asin(g / p)
            auge.setdefault(e, []).append((d * math.pi / 2 / s, d * math.pi / 2 / (math.pi - s)))      # subindo | descendo
        pt = a.get("pontos_trofeu")
        if not _n(pt):
            pt = sum(x[1] for x in (a.get("pontuacao") or {}).get("animal") or [] if _n(x[1]))
        if pt and a.get("sexo") in (0, 1) and (a.get("faixa_idade") or 0) >= 2:       # filhote e jovem têm outro chifre
            pontos.setdefault((e, a["sexo"]), []).append((g, pt))
    _medido.clear()
    for e, v in auge.items():
        sobe = [x for x, _ in v]
        m = _mediana(sobe)
        junto = [x for x in sobe if abs(x / m - 1) < 0.01]
        if len(junto) >= 4 and len(junto) >= 0.7 * len(v):         # leituras que concordam entre si
            _medido[e] = _mediana(junto)
    _retas.clear()
    for k, v in pontos.items():
        gs = [x for x, _ in v]
        if len(v) < 4 or max(gs) - min(gs) < 0.1:
            continue
        mx, my = sum(gs) / len(v), sum(y for _, y in v) / len(v)
        a = sum((x - mx) * (y - my) for x, y in v) / sum((x - mx) ** 2 for x in gs)
        if a > 0:
            _retas[k] = (a, my - a * mx, max(gs) + FOLGA_RETA)


# ---------------------------------------------------------------- a conta
def auge(especie):
    """Idade, em dias, em que a genética da espécie chega ao potencial. None se o app ainda não mediu."""
    return _medido.get(especie) or AUGE.get(especie)


def na_idade(especie, potencial, dias):
    a = auge(especie)
    if not a or not _n(potencial) or not _n(dias) or dias <= 0:
        return None
    return max(0.0, potencial * math.sin(math.pi / 2 * min(dias / a, 2)))


def de(a):
    """A genética de hoje do animal: a que o jogo deu (visto perto ou marcado) ou a calculada. None se não dá para saber."""
    a = a or {}
    return a["genetica"] if _n(a.get("genetica")) else na_idade(a.get("especie"), a.get("potencial"), a.get("idade_dias"))


def espera(a):
    """Vale esperar? {"dias_jogo": dias do jogo até o auge, "morre_antes": bool}; None se já passou do auge ou não dá para saber."""
    au, d, v = auge((a or {}).get("especie")), (a or {}).get("idade_dias"), (a or {}).get("vida_max")
    if not au or not _n(d) or d >= au:
        return None
    return {"dias_jogo": round((au - d) / DIAS_POR_DIA_JOGO, 1), "morre_antes": bool(_n(v) and v < au)}


def pontos(especie, sexo, gen, maximo):
    """Pontos de troféu para essa genética: pela reta dos abates; sem abates que bastem, genética × máximo (a conta antiga).
    Além do que os abates mostram, os pontos ficam parados no fim da reta até a conta antiga passar deles."""
    if not _n(gen) or not _n(maximo):
        return None
    r = _retas.get((especie, 1 if sexo == 1 else 0))
    if not r:
        return gen * maximo
    p = r[0] * min(gen, r[2]) + r[1]
    return min(max(p, gen * maximo if gen > r[2] else 0.0), maximo)


# ---------------------------------------------------------------- peso
def peso(amostras, gen):
    """(menor, maior) em kg para um animal com essa genética. amostras: [(genética, kg)] da mesma espécie, sexo e faixa de
    idade. Cada amostra é levada até a genética pedida; em algumas faixas o jogo tem dois portes, e aí a faixa sai larga."""
    v = [(g, p) for g, p in amostras or [] if _n(p) and p > 0]
    if not v:
        return None
    com = [(g, p) for g, p in v if _n(g)]
    if not _n(gen) or not com:
        ps = [p for _, p in v]
        f = 0.10 if len(ps) >= 2 else 0.20
        return min(ps) * (1 - f), max(ps) * (1 + f)
    meio = _mediana([p for _, p in com])
    inc = [(q - p) / (h - g) for i, (g, p) in enumerate(com) for h, q in com[i + 1:] if abs(h - g) > 0.03]
    inc = [x for x in inc if x > 0]
    s = min(_mediana(inc) if len(com) >= 3 and inc else 0.7 * meio, 1.6 * meio)
    ps = [p + s * (gen - g) for g, p in com]
    f = 0.04 if len(com) >= 3 else 0.10
    return max(min(ps) * (1 - f), 0.01), max(ps) * (1 + f)
