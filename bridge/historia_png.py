"""Card da missão da história dentro do jogo (20/12, usuário: "colocar os cards da história dentro do jogo como faz
com a ficha. Sempre que finalizar uma missão, aparece o card do app na tela do jogo. Centralizada na tela mesmo.
Uns 15 s pra testar").

desenhar(c, pasta_web) -> PIL.Image. c = {
  "cap": "1", "cap_nome": "...", "id": "1.4", "titulo": "...", "objetivo": "...", "medalha": "ouro",
  "extras": [(texto, feito)], "pagamento": "$900", "agente": "Earl", "silhueta": (grupo, especie), "proximo": "..."}
Mesmo jeito dos cards de situação (situacao_png): fundo escuro meio transparente, letras do app.
"""
from PIL import Image, ImageDraw

import situacao_png as S

LARG = 560
COR_MEDALHA = {"bronze": (176, 112, 58), "prata": (168, 176, 186), "ouro": (212, 166, 44), "platina": (110, 190, 220)}
CREME = (240, 232, 204)
CINZA = (190, 182, 160)


def desenhar(c, pasta_web):
    _s, _f = S._s, S._f
    cor = COR_MEDALHA.get(c.get("medalha"), COR_MEDALHA["bronze"])
    W = LARG
    medida = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    f_sup = _f(pasta_web, "oswald-latin-700-normal", 15)
    f_cap = _f(pasta_web, "roboto-slab-latin-400-normal", 14)
    f_obj = _f(pasta_web, "roboto-slab-latin-400-normal", 15)
    f_ext = _f(pasta_web, "roboto-slab-latin-400-normal", 15)
    f_rot = _f(pasta_web, "roboto-slab-latin-400-normal", 14)
    f_val = _f(pasta_web, "oswald-latin-700-normal", 19)
    f_prox = _f(pasta_web, "roboto-slab-latin-700-normal", 15)
    f_med = _f(pasta_web, "oswald-latin-700-normal", 20)
    x = 168                                   # texto à direita do medalhão
    larg_txt = _s(W - x - 22)
    tit = f"{c.get('id', '')}  {c.get('titulo', '')}".strip()
    f_tit, _px, lin_tit = S._caber(medida, tit, pasta_web, "oswald-latin-700-normal", (30, 27, 24, 21), larg_txt, 2)
    lin_obj = S._quebrar(medida, c.get("objetivo") or "", f_obj, larg_txt, 3)
    extras = list(c.get("extras") or [])[:3]
    lin_prox = S._quebrar(medida, c.get("proximo") or "", f_prox, _s(W - 44), 2)
    # alturas (unidades do card)
    y_tit = 64
    alt_tit = len(lin_tit) * 34
    y_obj = y_tit + alt_tit + 6
    y_ext = y_obj + len(lin_obj) * 22 + (12 if lin_obj else 0)
    y_val = y_ext + len(extras) * 24 + (10 if extras else 0)
    y_fim = max(y_val + 50, 214)
    H = y_fim + (16 + len(lin_prox) * 22 + 14 if lin_prox else 14)
    im = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, _s(W), _s(H)), fill=(24, 30, 18, 205))
    d.rectangle((0, 0, _s(W) - 1, _s(H) - 1), outline=cor + (255,), width=_s(3))
    d.rectangle((0, 0, _s(W), _s(40)), fill=cor + (235,))
    # faixa de cima
    d.text((_s(18), _s(8)), "MISSÃO CUMPRIDA", font=f_sup, fill=(24, 30, 18, 255))
    marca = "A LINHAGEM"
    d.text((_s(W - 18) - d.textlength(marca, font=f_sup), _s(8)), marca, font=f_sup, fill=(24, 30, 18, 255))
    cap = f"Capítulo {c.get('cap')}" + (f" · {c['cap_nome']}" if c.get("cap_nome") else "")
    d.text((_s(x), _s(44)), S._cortar(d, cap, f_cap, larg_txt), font=f_cap, fill=CINZA + (255,))
    # medalhão: silhueta do bicho da missão, aro na cor da medalha, nome da medalha embaixo
    d.ellipse((_s(22), _s(56), _s(146), _s(180)), fill=(40, 48, 30, 235), outline=cor + (255,), width=_s(4))
    grupo, esp = c.get("silhueta") or (None, None)
    sl = S._silhueta(pasta_web, grupo, esp, 70, CREME, max_w=96)
    if sl is not None:
        im.alpha_composite(sl, (_s(84) - sl.width // 2, _s(118) - sl.height // 2))
    med = (c.get("medalha") or "").upper()
    lm = d.textlength(med, font=f_med)
    d.rounded_rectangle((_s(84) - lm / 2 - _s(12), _s(186), _s(84) + lm / 2 + _s(12), _s(214)), radius=_s(8), fill=cor + (255,))
    d.text((_s(84) - lm / 2, _s(187)), med, font=f_med, fill=(24, 30, 18, 255))
    # título, objetivo, extras
    for i, l in enumerate(lin_tit):
        d.text((_s(x), _s(y_tit + i * 34)), l, font=f_tit, fill=CREME + (255,))
    for i, l in enumerate(lin_obj):
        d.text((_s(x), _s(y_obj + i * 22)), l, font=f_obj, fill=CINZA + (255,))
    for i, (txt, feito) in enumerate(extras):
        yy = y_ext + i * 24
        marca_c = (120, 190, 90, 255) if feito else (170, 110, 100, 255)
        cx, cy = x + 7, yy + 11                  # a letra do app não tem ✓/✗: desenhados à mão
        if feito:
            d.line([(_s(cx - 6), _s(cy)), (_s(cx - 1), _s(cy + 5)), (_s(cx + 7), _s(cy - 6))], fill=marca_c, width=_s(2.6), joint="curve")
        else:
            d.line([(_s(cx - 5), _s(cy - 5)), (_s(cx + 5), _s(cy + 5))], fill=marca_c, width=_s(2.4))
            d.line([(_s(cx - 5), _s(cy + 5)), (_s(cx + 5), _s(cy - 5))], fill=marca_c, width=_s(2.4))
        d.text((_s(x + 20), _s(yy)), S._cortar(d, txt, f_ext, larg_txt - _s(20)), font=f_ext,
               fill=(CREME if feito else (150, 140, 120)) + (255,))
    # pagamento e confiança
    col = [("Pagamento", c.get("pagamento")), ("Confiança", c.get("agente"))]
    xx = x
    for rot, val in col:
        if not val:
            continue
        d.text((_s(xx), _s(y_val)), rot.upper(), font=f_rot, fill=CINZA + (255,))
        d.text((_s(xx), _s(y_val + 18)), str(val), font=f_val, fill=CREME + (255,))
        xx += 180
    # o que vem agora
    if lin_prox:
        d.line((_s(22), _s(y_fim), _s(W - 22), _s(y_fim)), fill=cor + (200,), width=_s(1.5))
        for i, l in enumerate(lin_prox):
            d.text((_s(22), _s(y_fim + 12 + i * 22)), l, font=f_prox, fill=CREME + (255,))
    return im
