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

K = 1.85                   # tamanho no jogo: ~1110 px de largura (02/12: 12% menor que os 2,1 de antes, pedido do usuário)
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


def _caber(d, texto, pasta_web, nome_fonte, tamanhos, largura, max_linhas):
    """12/12 (usuário: "os avisos estão sendo cortados no card; faça o texto se adaptar"): o maior tamanho de letra em
    que o texto inteiro cabe em até max_linhas; se nem o menor couber, o menor tamanho com o texto todo (o card cresce)."""
    for px in tamanhos:
        f = _f(pasta_web, nome_fonte, px)
        linhas = _quebrar_tudo(d, texto, f, largura)
        if len(linhas) <= max_linhas:
            return f, px, linhas
    return f, px, linhas


def _quebrar(d, texto, fonte, largura, max_linhas=3):
    """Quebra o texto em até max_linhas que caibam na largura (a última leva … se ainda sobrar)."""
    linhas = _quebrar_tudo(d, texto, fonte, largura)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas - 1] + [_cortar(d, " ".join(linhas[max_linhas - 1:]), fonte, largura)]
    return [_cortar(d, l, fonte, largura) for l in linhas]


def _quebrar_tudo(d, texto, fonte, largura):
    """Quebra o texto inteiro em linhas que caibam na largura, sem limite de linhas."""
    palavras, linhas, atual = str(texto).split(), [], ""
    for p in palavras:
        t = (atual + " " + p).strip()
        if d.textlength(t, font=fonte) <= largura or not atual:
            atual = t
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


FUNDO_ALFA = 178    # 0 = invisível, 255 = sólido
SETA_R = 12          # raio do ponteiro da seta (unidades do card, antes do K)
SETA_LADO = 30       # lado da imagem da seta viva (seta.png)


ANEL_QUADROS = 12   # quadros do anel do "segure E" (0 = vazio ... 12 = cheio)


def desenhar_anel_quadro(i, cor=(214, 178, 74)):
    """Anel do "segure E" com i/ANEL_QUADROS preenchido, como o do jogo. O mod troca os quadros enquanto você segura E."""
    lado = _s(SETA_LADO)
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = _s(SETA_R) * 1.25
    c = lado / 2
    larg = max(3, round(r / 3.2))
    box = (c - r, c - r, c + r, c + r)     # mesmo raio do anel cinza do card (a linha cresce para dentro)
    if i > 0:
        d.arc(box, -90, -90 + 360 * min(1, i / ANEL_QUADROS), fill=cor + (255,), width=larg)
    return im


def desenhar_seta_viva():
    """Ponteiro sozinho (fundo transparente, apontando para cima). O mod põe por cima do card e gira com a câmera."""
    lado = _s(SETA_LADO)
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r, c = _s(SETA_R), lado / 2
    d.polygon([(c, c - r), (c + r * 0.62, c + r * 0.55), (c, c + r * 0.25), (c - r * 0.62, c + r * 0.55)],
              fill=(250, 246, 230, 255))
    return im


def desenhar(s, pasta_web):
    """Desenha o card. Se uma linha tiver seta ({"rumo": graus da bússola}), o card leva só o anel e anota em
    s["_seta"] = (cx, cy, rumo) em pixels da imagem: o ponteiro é uma imagem à parte que o mod gira (02/12)."""
    icone, cor = TIPOS.get(s.get("tipo"), TIPOS["som" if s.get("categoria") == "som" else "zona"])
    icone, cor = s.get("icone") or icone, tuple(s.get("cor") or cor)
    linhas = [tuple(l) for l in (s.get("linhas") or []) if l[1] not in (None, "")][:4]
    PASSO, PASSO_EXTRA = 40, 30
    TOPO = 90                # título + nome do animal em linha própria, em destaque
    W = LARG
    x, dir_ = 146, W - 18
    f_rot = _f(pasta_web, "roboto-slab-latin-400-normal", 16)
    f_val = _f(pasta_web, "oswald-latin-700-normal", 21)
    # 1º passo: onde cada valor cabe. Valor comprido desce para as linhas de baixo, quebrado (02/12: a dica cortava)
    medida = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    plano = []
    for lin in linhas:
        rot, val = lin[0], str(lin[1])
        seta = lin[2] if len(lin) > 2 and isinstance(lin[2], dict) else None
        larg_rot = medida.textlength(rot, font=f_rot)
        extra_seta = _s(40) if seta else 0
        espaco = _s(dir_ - x) - larg_rot - _s(14) - extra_seta
        if medida.textlength(val, font=f_val) <= espaco:
            plano.append((rot, [val], seta, False))
        else:
            # valor comprido: cabe inteiro em até 5 linhas com a letra de 21 a 16; se não, letra 16 e o card cresce
            fv, px, vals = _caber(medida, val, pasta_web, "oswald-latin-700-normal", (21, 19, 17, 16), _s(dir_ - x - 12), 5)
            plano.append((rot, vals, seta, (fv, round(PASSO_EXTRA * px / 21))))
    alt_linhas = sum(PASSO + (q[1] * len(v) - 6 if q else 0) for _, v, _, q in plano)
    H = max(184, TOPO + alt_linhas + 10)
    im = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # fundo semitransparente (02/12: ~70% opaco; antes 91%). Texto, silhueta e ícones continuam sólidos.
    d.rectangle((0, 0, _s(W), _s(H)), fill=(24, 30, 18, FUNDO_ALFA))
    d.rectangle((0, 0, _s(7), _s(H)), fill=cor + (255,))
    # medalhão grande com a silhueta do animal; o ícone da situação (som, zona, pegada) num selo pequeno
    # no canto (01/12: o usuário pediu a espécie maior que o ícone)
    grupo, esp = s.get("silhueta") or (None, None)
    sl = _silhueta(pasta_web, grupo, esp, 66, (240, 232, 204), max_w=88)
    if sl is not None:
        d.ellipse((_s(18), _s(14), _s(130), _s(126)), fill=(40, 48, 30, 225), outline=cor + (255,), width=_s(3.5))
        im.alpha_composite(sl, (_s(74) - sl.width // 2, _s(72) - sl.height // 2))
        d.ellipse((_s(92), _s(110), _s(140), _s(158)), fill=cor + (255,), outline=(236, 228, 200), width=_s(2.5))
        _icone(d, icone, 116, 134, 15, (255, 255, 255, 255), cor + (255,))
    else:                                  # sem silhueta conhecida: o ícone da situação ocupa o medalhão
        d.ellipse((_s(22), _s(16), _s(126), _s(120)), fill=cor + (255,), outline=(236, 228, 200), width=_s(2.5))
        _icone(d, icone, 74, 68, 34, (255, 255, 255, 255), cor + (255,))
    f_tit = _f(pasta_web, "oswald-latin-700-normal", 25)
    f_esp = _f(pasta_web, "oswald-latin-700-normal", 23)
    tit = (s.get("titulo") or "").upper()
    # 12/12: título e nome comprido diminuem a letra antes de cortar
    f_tit = _caber(d, tit, pasta_web, "oswald-latin-700-normal", (25, 23, 21, 19), _s(dir_ - x), 1)[0]
    f_esp = _caber(d, s.get("especie_nome") or "", pasta_web, "oswald-latin-700-normal", (23, 21, 19, 17), _s(dir_ - x), 1)[0]
    d.text((_s(x), _s(6)), _cortar(d, tit, f_tit, _s(dir_ - x)), font=f_tit, fill=(246, 240, 216))
    d.text((_s(x), _s(42)), _cortar(d, s.get("especie_nome") or "", f_esp, _s(dir_ - x)), font=f_esp, fill=(236, 204, 110))
    d.line((_s(x), _s(TOPO - 6), _s(dir_), _s(TOPO - 6)), fill=cor + (255,), width=_s(2.5))
    y = TOPO - 2
    s.pop("_seta", None)
    s.pop("_anel", None)
    for rot, vals, seta, quebrado in plano:
        meio = _s(y + PASSO / 2 - 2)
        d.text((_s(x), meio), rot, font=f_rot, fill=(190, 182, 150), anchor="lm")
        larg_rot = d.textlength(rot, font=f_rot)
        if seta is not None and seta.get("anel_e") and "_anel" not in s:
            # 02/12: anel do "segure E" com a letra; o mod enche o anel enquanto você segura E (como no jogo)
            r = _s(SETA_R)
            cx = _s(x) + larg_rot + _s(10) + r * 1.25
            d.ellipse((cx - r * 1.25, meio - r * 1.25, cx + r * 1.25, meio + r * 1.25), outline=(120, 112, 90, 255),
                      width=max(3, round(r * 1.25 / 3.2)))
            d.text((cx, meio), "E", font=_f(pasta_web, "oswald-latin-700-normal", 15), fill=(246, 240, 216), anchor="mm")
            s["_anel"] = (round(cx), round(meio))
        elif seta is not None and "rumo" in seta and "_seta" not in s:     # anel logo depois do rótulo; o ponteiro gira no jogo
            r = _s(SETA_R)
            cx = _s(x) + larg_rot + _s(10) + r * 1.25
            d.ellipse((cx - r * 1.25, meio - r * 1.25, cx + r * 1.25, meio + r * 1.25), outline=cor + (255,),
                      width=max(2, round(r / 5)))
            s["_seta"] = (round(cx), round(meio), float(seta.get("rumo") or 0))
        if not quebrado:
            d.text((_s(dir_), meio), vals[0], font=f_val, fill=(250, 246, 230), anchor="rm")
            y += PASSO
        else:
            fv, passo = quebrado
            yy = y + PASSO - 4
            for v in vals:
                d.text((_s(x + 12), _s(yy + passo / 2)), _cortar(d, v, fv, _s(dir_ - x - 12)), font=fv, fill=(250, 246, 230), anchor="lm")
                yy += passo
            y += PASSO + passo * len(vals) - 6
    return im
