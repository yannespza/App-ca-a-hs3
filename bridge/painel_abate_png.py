"""Ficha do app na tela de abate do jogo (22/12, opção B escolhida pelo usuário): entra no lugar do cabeçalho e das
linhas do painel do jogo; a barra "Disparo", a rapidez, a energia e o gráfico animado continuam os do jogo.

A nota da caçada e a medalha ficam de fora de propósito (o jogo mostra em "Revelar pontuação").

desenhar(p, pasta_web) -> PIL.Image. p = o que CardsJogo.painel_abate_dados monta: {"nome", "sexo", "classe", "idade",
"peso", "fatal", "fatal_img", "numeros": [(rótulo, valor, unidade)], "arma", "genetica", "potencial", "bando", "bando_sub",
"depois", "depois_sub", "dica"}. O que faltar não aparece e o resto sobe.
"""
import os

from PIL import Image, ImageDraw, ImageFont

from situacao_png import _quebrar_tudo

K = 1.853                          # 443 px do print de 2073 px de largura = 821 px numa tela 4K
LARG, ALT = 443, 563
FUNDO = (22, 15, 10, 184)          # ~72% opaco
BORDA = (232, 214, 170, 140)
CREME, OURO, CINZA = (243, 239, 228, 255), (240, 217, 160, 255), (207, 200, 180, 255)
OSW, BAR = "oswald-latin-{}-normal", "barlow-latin-{}-normal"
M = 17                             # margem de dentro
_fontes = {}


def _f(pasta, nome, peso, px):
    k = (nome, peso, px)
    if k not in _fontes:
        _fontes[k] = ImageFont.truetype(os.path.join(pasta, "fontes", nome.format(peso) + ".ttf"), round(px * K))
    return _fontes[k]


def _s(v):
    return round(v * K)


def _menor(d, texto, pasta, nome, peso, tamanhos, larg):
    """O maior tamanho de letra em que o texto cabe numa linha (o menor da lista, se nenhum couber)."""
    for px in tamanhos:
        f = _f(pasta, nome, peso, px)
        if d.textlength(texto, font=f) <= larg:
            break
    return f


def _icone(arquivo, lado):
    try:
        a = Image.open(arquivo).convert("RGBA").split()[3]
        bb = a.point(lambda v: 255 if v > 16 else 0).getbbox()
        a = a.crop(bb) if bb else a
        e = lado / max(a.size)
        a = a.resize((max(1, round(a.width * e)), max(1, round(a.height * e))), Image.LANCZOS)
        im = Image.new("RGBA", a.size, (255, 255, 255, 0))
        im.putalpha(a)
        return im
    except (OSError, ValueError, TypeError):
        return None


def _valor(d, x, y, valor, unid, f, fu, cor=CREME):
    d.text((x, y), valor, font=f, fill=cor, anchor="ls")
    if unid:
        d.text((x + d.textlength(valor, font=f) + _s(5), y), unid, font=fu, fill=cor, anchor="ls")


def desenhar(p, pasta_web):
    im = Image.new("RGBA", (_s(LARG), _s(ALT)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=_s(10), corners=(True, True, False, False), fill=FUNDO, outline=BORDA,
                        width=max(2, _s(1.5)))
    x, larg = _s(M), _s(LARG - 2 * M)
    rot = _f(pasta_web, OSW, 500, 14.5)
    # cada bloco: (altura, função que desenha a partir do y); o espaço que sobra é dividido entre os blocos
    blocos = []

    def cab(y):
        nome = (p.get("nome") or "Animal").upper()
        f = _menor(d, nome, pasta_web, OSW, 700, (31, 28, 25, 22, 19), larg)
        d.text((x, y + _s(29)), nome, font=f, fill=OURO, anchor="ls")
        partes = [t for t in (" ".join(t for t in (p.get("sexo"), (p.get("classe") or "").lower()) if t), p.get("idade"), p.get("peso")) if t]
        linha = "  ·  ".join(partes)
        d.text((x, y + _s(56)), linha, font=_menor(d, linha, pasta_web, BAR, 700, (20, 18.5, 17, 15.5), larg), fill=CREME, anchor="ls")
    blocos.append((60, cab))

    if p.get("fatal"):
        def fatal(y):
            r = _s(62)
            d.ellipse((x, y, x + r, y + r), fill=(165, 48, 31, 255))
            ic = _icone(p["fatal_img"], _s(38)) if p.get("fatal_img") else None
            if ic:
                im.alpha_composite(ic, (x + (r - ic.width) // 2, y + (r - ic.height) // 2))
            tx = x + r + _s(14)
            d.text((tx, y + _s(20)), "TIRO FATAL", font=rot, fill=CINZA, anchor="ls")
            d.text((tx, y + _s(52)), p["fatal"], font=_menor(d, p["fatal"], pasta_web, OSW, 700, (33, 29, 25, 21), larg - r - _s(14)), fill=CREME, anchor="ls")
        blocos.append((62, fatal))

    nums = [n for n in p.get("numeros") or [] if n and n[1]]
    if nums or p.get("arma"):
        def tiro(y):
            col = larg / max(1, len(nums))
            fu = _f(pasta_web, OSW, 500, 17)
            for i, (r_, v, u) in enumerate(nums):
                cx = round(x + i * col)
                sobra = col - (d.textlength(u, font=fu) + _s(5) if u else 0) - _s(8)
                d.text((cx, y + _s(14)), r_.upper(), font=rot, fill=CINZA, anchor="ls")
                _valor(d, cx, y + _s(44), v, u, _menor(d, v, pasta_web, OSW, 700, (30, 27, 24, 21, 18), sobra), fu)
            if p.get("arma"):
                d.text((x, y + _s(68 if nums else 18)), p["arma"], font=_menor(d, p["arma"], pasta_web, BAR, 500, (18, 16.5, 15), larg), fill=CREME, anchor="ls")
        blocos.append((74 if nums and p.get("arma") else 48 if nums else 22, tiro))

    pares = []
    for r_, k in (("Genética", "genetica"), ("Potencial", "potencial")):
        if isinstance(p.get(k), (int, float)):
            pares.append((r_, f"{round(p[k] * 100)}%", None, max(0.0, min(1.0, p[k]))))
    for r_, k in (("Bando", "bando"), ("Depois do tiro", "depois")):
        if p.get(k):
            pares.append((r_, str(p[k]), p.get(k + "_sub"), None))
    if pares:
        filas = [pares[i:i + 2] for i in range(0, len(pares), 2)]
        alturas = [56 if any(q[3] is not None for q in fila) else 42 for fila in filas]

        def animal(y):
            meio = _s(18)
            col = (larg - meio) // 2
            for fila, h in zip(filas, alturas):
                for i, (r_, v, sub, barra) in enumerate(fila):
                    cx = x + i * (col + meio)
                    d.text((cx, y + _s(14)), r_.upper(), font=rot, fill=CINZA, anchor="ls")
                    f = _menor(d, v, pasta_web, OSW, 700, (23, 20, 17), col)
                    d.text((cx, y + _s(37)), v, font=f, fill=CREME, anchor="ls")
                    if sub:
                        sx = cx + d.textlength(v, font=f) + _s(6)
                        d.text((sx, y + _s(37)), sub, font=_menor(d, sub, pasta_web, BAR, 500, (15, 14, 13, 12), cx + col - sx), fill=CINZA, anchor="ls")
                    if barra is not None:
                        by = y + _s(43)
                        d.rounded_rectangle((cx, by, cx + col, by + _s(7)), radius=_s(3.5), fill=(255, 255, 255, 60))
                        if barra > 0.02:
                            d.rounded_rectangle((cx, by, cx + round(col * barra), by + _s(7)), radius=_s(3.5), fill=(224, 176, 76, 255))
                y += _s(h + 6)
        blocos.append((sum(alturas) + 6 * (len(filas) - 1), animal))

    if p.get("dica"):
        f = _menor(d, p["dica"], pasta_web, BAR, 700, (19, 17.5, 16), larg - _s(24))
        linhas = _quebrar_tudo(d, p["dica"], f, larg - _s(24))[:2]
        alt = 16 + 23 * len(linhas)

        def dica(y):
            d.rounded_rectangle((x, y, x + larg, y + _s(alt)), radius=_s(6), fill=(79, 122, 52, 255))
            for i, t in enumerate(linhas):
                d.text((x + _s(12), y + _s(25 + 23 * i)), t, font=f, fill=(255, 255, 255, 255), anchor="ls")
        blocos.append((alt, dica))

    topo, base = 14, 14
    livre = ALT - topo - base - sum(h for h, _ in blocos)
    vao = min(44, livre / max(1, len(blocos) - 1)) if len(blocos) > 1 else 0
    y = topo
    for i, (h, fn) in enumerate(blocos):
        ultimo = i == len(blocos) - 1
        if ultimo and p.get("dica"):
            y = ALT - base - h                     # a dica fica sempre no pé, encostada na barra "Disparo"
        fn(_s(y))
        if i in (0, 2) and not ultimo and vao > 14:
            ly = _s(y + h + vao / 2)
            d.line((x, ly, x + larg, ly), fill=(255, 255, 255, 50), width=max(1, _s(0.7)))
        y += h + vao
    return im
