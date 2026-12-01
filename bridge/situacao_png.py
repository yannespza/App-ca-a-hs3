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

K = 2.1                    # tamanho no jogo: ~1060 px de largura (o jogo mostra a imagem pixel por pixel; em 4K 1.0 ficou pequeno)
LARG = 560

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
    w = max(2, round(r / 7))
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


def _silhueta(pasta_web, grupo, especie, h, cor):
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
    w = max(1, round(a.width * _s(h) / max(1, a.height)))
    a = a.resize((w, _s(h)), Image.LANCZOS)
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
    linhas = [(a, b) for a, b in (s.get("linhas") or []) if b not in (None, "")][:4]
    H = 58 + 30 * max(2, len(linhas)) + 6
    W = LARG
    im = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, _s(W), _s(H)), fill=(24, 30, 18, 228))
    d.rectangle((0, 0, _s(6), _s(H)), fill=cor + (255,))
    # medalhão com o ícone da situação e a silhueta do animal embaixo
    d.ellipse((_s(22), _s(16), _s(104), _s(98)), fill=cor + (255,), outline=(236, 228, 200), width=_s(2))
    _icone(d, icone, 63, 57, 26, (255, 255, 255, 255), cor + (255,))
    grupo, esp = s.get("silhueta") or (None, None)
    sl = _silhueta(pasta_web, grupo, esp, 26, (210, 200, 170))
    if sl is not None and H >= 130:
        im.alpha_composite(sl, (_s(63) - sl.width // 2, _s(106)))
    x, dir_ = 122, W - 16
    f_tit = _f(pasta_web, "oswald-latin-700-normal", 21)
    f_esp = _f(pasta_web, "oswald-latin-500-normal", 14)
    tit = (s.get("titulo") or "").upper()
    d.text((_s(x), _s(10)), tit, font=f_tit, fill=(236, 228, 200))
    larg_tit = d.textlength(tit, font=f_tit)
    esp_txt = _cortar(d, s.get("especie_nome") or "", f_esp, _s(dir_ - x) - larg_tit - _s(14))
    cor_esp = cor if sum(cor) > 330 else (200, 190, 150)
    d.text((_s(dir_), _s(15)), esp_txt, font=f_esp, fill=cor_esp, anchor="ra")
    d.line((_s(x), _s(44), _s(dir_), _s(44)), fill=cor + (255,), width=_s(2))
    f_rot = _f(pasta_web, "roboto-slab-latin-400-normal", 13)
    f_val = _f(pasta_web, "oswald-latin-500-normal", 14)
    y = 52
    for rot, val in linhas:
        d.text((_s(x), _s(y)), rot, font=f_rot, fill=(180, 172, 140))
        larg_rot = d.textlength(rot, font=f_rot)
        d.text((_s(dir_), _s(y)), _cortar(d, str(val), f_val, _s(dir_ - x) - larg_rot - _s(12)),
               font=f_val, fill=(240, 234, 214), anchor="ra")
        y += 30
    return im
