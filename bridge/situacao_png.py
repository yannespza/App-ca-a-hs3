"""Cards de situação no jogo (opção B, escolhida em 01/12): no lugar dos avisos do jogo de som dos animais
(comunicação social, alarme leve, chamado de alarme...) e de indício descoberto (área de bebida, alimentação,
descanso, circulação). Escuro como os cards do jogo, com um medalhão na cor da situação.

desenhar(s, pasta_web) -> PIL.Image. s = {"categoria": "som"|"zona", "tipo": chave em TIPOS, "titulo",
"especie_nome", "silhueta": (grupo, especie), "linhas": [(rótulo, valor), ...]}
"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

import ficha_png

K = 2.1                    # tamanho no jogo: ~1260 px de largura (o jogo mostra a imagem pixel por pixel; em 4K 1.0 ficou pequeno)
LARG = 600

# chave -> (ícone, cor)
TIPOS = {
    "Drinking": ("agua", (44, 110, 170)),
    "Eating": ("comida", (74, 122, 44)),
    "Sleeping": ("descanso", (104, 78, 150)),
    "Roaming": ("trilha", (150, 110, 60)),
    "social": ("som1", (62, 120, 60)),
    "leve": ("som2", (190, 140, 30)),
    "alarme": ("som3", (176, 52, 38)),
    "acasalamento": ("som1", (160, 70, 120)),
    "som": ("som2", (110, 110, 110)),
    "zona": ("trilha", (110, 110, 110)),
    "rastro": ("trilha", (150, 110, 60)),
    "abate": ("estrela", (74, 128, 52)),
}

_fontes = {}


def _f(pasta_web, nome, px):
    k = (nome, px)
    if k not in _fontes:
        _fontes[k] = ImageFont.truetype(os.path.join(pasta_web, "fontes", nome + ".ttf"), round(px * K))
    return _fontes[k]


def _s(v):
    return round(v * K)


def _icone(d, tipo, cx, cy, r, cor, fundo):
    cx, cy, r = _s(cx), _s(cy), _s(r)
    w = max(2, round(r / 6))
    if tipo == "agua":
        d.ellipse((cx - r * .62, cy - r * .35, cx + r * .62, cy + r * .85), fill=cor)
        d.polygon([(cx, cy - r * .95), (cx - r * .58, cy + r * .1), (cx + r * .58, cy + r * .1)], fill=cor)
    elif tipo == "comida":
        pts = []
        a = math.radians(-45)
        for i in range(0, 360, 8):
            t = math.radians(i)
            px, py = 0.85 * math.cos(t), 0.42 * math.sin(t) * (1 - 0.35 * math.cos(t))
            pts.append((cx + r * (px * math.cos(a) - py * math.sin(a)), cy + r * (px * math.sin(a) + py * math.cos(a))))
        d.polygon(pts, fill=cor)
        d.line((cx - r * .6, cy + r * .6, cx + r * .5, cy - r * .5), fill=fundo, width=max(2, w // 2))
        d.line((cx - r * .85, cy + r * .85, cx - r * .45, cy + r * .45), fill=cor, width=w)
    elif tipo == "descanso":
        d.ellipse((cx - r * .8, cy - r * .8, cx + r * .8, cy + r * .8), fill=cor)
        d.ellipse((cx - r * .4, cy - r * 1.0, cx + r * 1.1, cy + r * .5), fill=fundo)
    elif tipo == "sangue":           # gotas
        for dx, dy, k in ((-.35, -.2, .55), (.35, .25, .45), (-.1, .65, .3)):
            x, y, rr = cx + r * dx, cy + r * dy, r * k
            d.ellipse((x - rr * .62, y - rr * .35, x + rr * .62, y + rr * .85), fill=cor)
            d.polygon([(x, y - rr * .95), (x - rr * .58, y + rr * .1), (x + rr * .58, y + rr * .1)], fill=cor)
    elif tipo == "estrela":          # abate: estrela de 5 pontas
        pts = []
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            rr = r * (0.95 if i % 2 == 0 else 0.42)
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        d.polygon(pts, fill=cor)
    elif tipo == "trilha":           # pegadas: duas fileiras de patas
        for i, (dx, dy) in enumerate(((-.45, .55), (.15, .15), (-.25, -.3), (.4, -.7))):
            x, y = cx + r * dx, cy + r * dy
            d.ellipse((x - r * .2, y - r * .28, x + r * .2, y + r * .28), fill=cor)
    else:                            # som1/som2/som3: alto-falante com 1 a 3 ondas acesas
        n = {"som1": 1, "som2": 2, "som3": 3}.get(tipo, 2)
        d.polygon([(cx - r * .9, cy - r * .3), (cx - r * .5, cy - r * .3), (cx - r * .05, cy - r * .75),
                   (cx - r * .05, cy + r * .75), (cx - r * .5, cy + r * .3), (cx - r * .9, cy + r * .3)], fill=cor)
        for k in range(3):
            rr = r * (0.45 + k * 0.32)
            d.arc((cx - rr, cy - rr, cx + rr, cy + rr), -45, 45, fill=cor if k < n else cor[:3] + (70,), width=w)


def _seta(d, cx, cy, r, graus, cor):
    """Seta num círculo apontando para o rumo relativo (0 = para cima/à frente, 90 = direita)."""
    a = math.radians(graus)
    def pt(dx, dy):     # gira (dx, dy) pelo ângulo; y da tela cresce para baixo
        return (cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a))
    d.ellipse((cx - r * 1.25, cy - r * 1.25, cx + r * 1.25, cy + r * 1.25), outline=cor, width=max(2, round(r / 5)))
    d.polygon([pt(0, -r), pt(r * 0.62, r * 0.55), pt(0, r * 0.25), pt(-r * 0.62, r * 0.55)], fill=(250, 246, 230))


def _silhueta(pasta_web, grupo, especie, h, cor, max_w=None):
    try:
        m = ficha_png._silhueta(pasta_web, grupo, especie)
    except Exception:
        m = None
    if m is None:
        return None
    a = m.split()[3] if m.mode == "RGBA" else m.convert("L")
    bb = a.getbbox()
    if bb:
        a = a.crop(bb)
    alt = _s(h)
    w = max(1, round(a.width * alt / max(1, a.height)))
    if max_w and w > _s(max_w):            # bicho comprido: limita pela largura
        w = _s(max_w)
        alt = max(1, round(a.height * w / max(1, a.width)))
    a = a.resize((w, alt), Image.LANCZOS)
    im = Image.new("RGBA", a.size, cor + (0,))
    im.putalpha(a)
    return im


def _cortar(d, texto, fonte, largura):
    if d.textlength(texto, font=fonte) <= largura:
        return texto
    while texto and d.textlength(texto + "…", font=fonte) > largura:
        texto = texto[:-1]
    return texto + "…"


def desenhar(s, pasta_web):
    icone, cor = TIPOS.get(s.get("tipo"), TIPOS["som" if s.get("categoria") == "som" else "zona"])
    icone, cor = s.get("icone") or icone, tuple(s.get("cor") or cor)
    linhas = [tuple(l) for l in (s.get("linhas") or []) if l[1] not in (None, "")][:4]
    PASSO = 40
    TOPO = 90                # título + nome do animal em linha própria, em destaque
    H = max(184, TOPO + PASSO * len(linhas) + 10)
    W = LARG
    im = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, _s(W), _s(H)), fill=(24, 30, 18, 232))
    d.rectangle((0, 0, _s(7), _s(H)), fill=cor + (255,))
    # medalhão grande com a silhueta do animal; o ícone da situação (som, zona, pegada) num selo pequeno
    # no canto (01/12: o usuário pediu a espécie maior que o ícone)
    grupo, esp = s.get("silhueta") or (None, None)
    sl = _silhueta(pasta_web, grupo, esp, 66, (240, 232, 204), max_w=88)
    if sl is not None:
        d.ellipse((_s(18), _s(14), _s(130), _s(126)), fill=(40, 48, 30, 255), outline=cor + (255,), width=_s(3.5))
        im.alpha_composite(sl, (_s(74) - sl.width // 2, _s(72) - sl.height // 2))
        d.ellipse((_s(92), _s(110), _s(140), _s(158)), fill=cor + (255,), outline=(236, 228, 200), width=_s(2.5))
        _icone(d, icone, 116, 134, 15, (255, 255, 255, 255), cor + (255,))
    else:                                  # sem silhueta conhecida: o ícone da situação ocupa o medalhão
        d.ellipse((_s(22), _s(16), _s(126), _s(120)), fill=cor + (255,), outline=(236, 228, 200), width=_s(2.5))
        _icone(d, icone, 74, 68, 34, (255, 255, 255, 255), cor + (255,))
    x, dir_ = 146, W - 18
    f_tit = _f(pasta_web, "oswald-latin-700-normal", 25)
    f_esp = _f(pasta_web, "oswald-latin-700-normal", 23)
    tit = (s.get("titulo") or "").upper()
    d.text((_s(x), _s(6)), _cortar(d, tit, f_tit, _s(dir_ - x)), font=f_tit, fill=(246, 240, 216))
    d.text((_s(x), _s(42)), _cortar(d, s.get("especie_nome") or "", f_esp, _s(dir_ - x)), font=f_esp, fill=(236, 204, 110))
    d.line((_s(x), _s(TOPO - 6), _s(dir_), _s(TOPO - 6)), fill=cor + (255,), width=_s(2.5))
    f_rot = _f(pasta_web, "roboto-slab-latin-400-normal", 16)
    f_val = _f(pasta_web, "oswald-latin-700-normal", 21)
    y = TOPO - 2
    for lin in linhas:
        rot, val = lin[0], lin[1]
        seta = lin[2] if len(lin) > 2 else None      # rumo relativo (graus): 0 = à frente, 90 = direita
        meio = _s(y + PASSO / 2 - 2)
        d.text((_s(x), meio), rot, font=f_rot, fill=(190, 182, 150), anchor="lm")
        larg_rot = d.textlength(rot, font=f_rot)
        espaco = _s(dir_ - x) - larg_rot - _s(14) - (_s(34) if seta is not None else 0)
        texto = _cortar(d, str(val), f_val, espaco)
        d.text((_s(dir_), meio), texto, font=f_val, fill=(250, 246, 230), anchor="rm")
        if seta is not None:
            cx = _s(dir_) - d.textlength(texto, font=f_val) - _s(20)
            _seta(d, cx, meio, _s(12), seta, cor + (255,))
        y += PASSO
    return im
