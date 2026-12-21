"""Cards da história dentro do jogo (20/12).

Pedidos do usuário: "colocar os cards da história dentro do jogo como faz com a ficha. Sempre que finalizar uma missão,
aparece o card do app na tela do jogo. Centralizada na tela mesmo. Uns 15 s pra testar"; depois "o card deve ser sobre
a história, o mesmo que aparece no app. E depois desse card um outro card com a explicação da próxima missão, do mesmo
jeito que aparece no app" (com print do bloco da missão da aba História).

São as mesmas telas da aba História, no visual de papel escuro do app:
  desenhar_descoberta(t)  tela "Missão cumprida" (historia._tela "descN": título, "O que você descobriu", texto, medalha)
  desenhar_missao(m)      a missão nova (painel["missao"]: etiqueta, título, motivo, quem pede e a fala, bicho, objetivos)
  desenhar_decisao(d)     a decisão que ficou esperando (painel["decisao"])
"""
from PIL import Image, ImageDraw

import situacao_png as S

LARG = 640
PAPEL = (36, 25, 18)
PAPEL2 = (46, 33, 24)
BORDA = (236, 220, 184)
TINTA = (236, 220, 184)
TINTA2 = (201, 180, 138)
LIQUEN = (191, 169, 130)
FERRUGEM = (224, 122, 63)
AMBAR = (232, 170, 90)
COR_MEDALHA = {"bronze": (176, 112, 58), "prata": (178, 186, 196), "ouro": (226, 178, 52), "platina": (120, 196, 226)}
MARGEM = 32


def _f(pw, nome, px):
    return S._f(pw, nome, px)


def _titulo(d, xy, txt, f, cor=TINTA):
    """Título no Rye com contorno escuro, como no app."""
    d.text(xy, txt, font=f, fill=cor + (255,), stroke_width=S._s(1.2), stroke_fill=(20, 12, 8, 255))


class _Pagina:
    """Monta o card em blocos de cima para baixo: mede tudo antes, desenha depois (a altura sai do texto)."""

    def __init__(self, pw):
        self.pw, self.itens = pw, []
        self.d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        self.larg = S._s(LARG - 2 * MARGEM)

    def texto(self, txt, fonte, px, cor, alinhar="e", passo=None, antes=0, depois=0, max_linhas=12, titulo=False, largura=None):
        f = _f(self.pw, fonte, px)
        linhas = S._quebrar(self.d, txt, f, largura or self.larg, max_linhas) if txt else []
        self.itens.append(("txt", linhas, f, cor, alinhar, passo or round(px * 1.5), antes, depois, titulo))

    def linha(self, antes=10, depois=14):
        self.itens.append(("lin", antes, depois))

    def bloco(self, alt, desenho):          # desenho(d, im, y) em unidades do card
        self.itens.append(("blo", alt, desenho))

    def altura(self):
        h = MARGEM - 8
        for it in self.itens:
            if it[0] == "txt":
                h += it[6] + len(it[1]) * it[5] + it[7]
            elif it[0] == "lin":
                h += it[1] + it[2]
            else:
                h += it[1]
        return h + MARGEM - 10

    def desenhar(self):
        _s = S._s
        H = self.altura()
        im = Image.new("RGBA", (_s(LARG), _s(H)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, _s(LARG) - 1, _s(H) - 1), radius=_s(10), fill=PAPEL + (240,), outline=BORDA + (255,), width=_s(2.5))
        y = MARGEM - 8
        for it in self.itens:
            if it[0] == "txt":
                _, linhas, f, cor, al, passo, antes, depois, tit = it
                y += antes
                for l in linhas:
                    lx = d.textlength(l, font=f)
                    x = _s(LARG / 2) - lx / 2 if al == "c" else _s(MARGEM)
                    if tit:
                        _titulo(d, (x, _s(y)), l, f, cor)
                    else:
                        d.text((x, _s(y)), l, font=f, fill=cor + (255,))
                    y += passo
                y += depois
            elif it[0] == "lin":
                y += it[1]
                d.line((_s(MARGEM), _s(y), _s(LARG - MARGEM), _s(y)), fill=TINTA2 + (150,), width=_s(1.2))
                y += it[2]
            else:
                it[2](d, im, y)
                y += it[1]
        return im


def _medalha(d, cx, cy, r, medalha):
    _s = S._s
    cor = COR_MEDALHA.get(medalha, COR_MEDALHA["bronze"])
    d.ellipse((_s(cx - r), _s(cy - r), _s(cx + r), _s(cy + r)), fill=cor + (255,), outline=(60, 40, 20, 255), width=_s(2))
    d.ellipse((_s(cx - r * .62), _s(cy - r * .62), _s(cx + r * .62), _s(cy + r * .62)), outline=(255, 255, 255, 140), width=_s(1.6))


def desenhar_descoberta(t, pw):
    """Tela "Missão cumprida" da aba História."""
    p = _Pagina(pw)
    p.texto((t.get("sub") or "Missão cumprida").upper(), "oswald-latin-700-normal", 14, LIQUEN, "c", antes=4, depois=8)
    p.texto(t.get("titulo") or "", "rye-latin-400-normal", 32, TINTA, "c", passo=44, depois=2, max_linhas=2, titulo=True)
    p.texto("O QUE VOCÊ DESCOBRIU", "oswald-latin-500-normal", 14, TINTA2, "c", depois=14)
    for par in t.get("texto") or []:
        p.texto(par, "roboto-slab-latin-400-normal", 16, TINTA, "e", passo=25, depois=10)
    med, cred = t.get("medalha"), t.get("creditos")
    if med or cred:
        p.linha(2, 12)
        f = _f(pw, "oswald-latin-700-normal", 20)
        rotulo = (med or "").capitalize() + (f"  ·  $ {int(cred):,}".replace(",", ".") if cred else "")

        def ganho(d, im, y):
            lx = d.textlength(rotulo, font=f)
            if med:
                x0 = S._s(LARG / 2) - (lx + S._s(34)) / 2
                _medalha(d, x0 / S.K + 12, y + 16, 12, med)
                d.text((x0 + S._s(34), S._s(y + 3)), rotulo, font=f, fill=TINTA + (255,))
            else:
                d.text((S._s(LARG / 2) - lx / 2, S._s(y + 3)), rotulo, font=f, fill=TINTA + (255,))
        p.bloco(36, ganho)
    return p.desenhar()


def desenhar_missao(m, pw):
    """A missão nova, do jeito do bloco da missão na aba História (etiqueta, título, motivo, quem pede, fala,
    caixa do bicho, objetivos com a caixinha e o progresso)."""
    _s = S._s
    p = _Pagina(pw)
    f_etq = _f(pw, "oswald-latin-700-normal", 14)
    etq = f"CAPÍTULO {m.get('cap')} · MISSÃO {m.get('n')} DE {m.get('de')}"

    def topo(d, im, y):
        d.text((_s(MARGEM), _s(y)), etq, font=f_etq, fill=LIQUEN + (255,))
        sel = "NOVA MISSÃO"
        lx = d.textlength(sel, font=f_etq)
        x1 = _s(LARG - MARGEM)
        d.rounded_rectangle((x1 - lx - _s(22), _s(y - 3), x1, _s(y + 22)), radius=_s(12), fill=FERRUGEM + (255,))
        d.text((x1 - lx - _s(11), _s(y - 1)), sel, font=f_etq, fill=(255, 255, 255, 255))
    p.bloco(30, topo)
    p.texto(m.get("titulo") or "", "rye-latin-400-normal", 30, TINTA, passo=40, depois=8, max_linhas=2, titulo=True)
    p.texto(m.get("motivo") or "", "roboto-slab-latin-400-normal", 16, TINTA, passo=25, depois=12)
    if m.get("agente_nome"):
        p.texto(m["agente_nome"], "oswald-latin-700-normal", 16, AMBAR, passo=24, depois=2)
    if m.get("fala"):
        p.texto(f"“{m['fala']}”", "roboto-slab-latin-400-normal", 15.5, TINTA2, passo=24, depois=14)
    grupo, esp, nome = m.get("grupo"), m.get("especie"), m.get("especie_nome") or ""
    f_esp = _f(pw, "oswald-latin-700-normal", 19)

    def bicho(d, im, y):                     # a caixa do bicho, com borda clara, como no app
        d.rounded_rectangle((_s(MARGEM), _s(y), _s(LARG - MARGEM), _s(y + 70)), radius=_s(8), fill=PAPEL2 + (255,),
                            outline=BORDA + (255,), width=_s(2))
        sl = S._silhueta(pw, grupo, esp, 46, TINTA, max_w=80)
        x = MARGEM + 22
        if sl is not None:
            im.alpha_composite(sl, (_s(x + 40) - sl.width // 2, _s(y + 35) - sl.height // 2))
            x += 104
        d.text((_s(x), _s(y + 21)), nome, font=f_esp, fill=TINTA + (255,))
    p.bloco(84, bicho)
    f_obj = _f(pw, "roboto-slab-latin-400-normal", 16)
    f_pg = _f(pw, "oswald-latin-700-normal", 17)
    for o in m.get("objetivos") or []:
        linhas = S._quebrar(p.d, o.get("txt") or "", f_obj, _s(LARG - 2 * MARGEM - 34 - 60), 3)
        alt = len(linhas) * 25 + 8

        def obj(d, im, y, linhas=linhas, o=o):
            d.rectangle((_s(MARGEM), _s(y + 3), _s(MARGEM + 18), _s(y + 21)), outline=TINTA + (255,), width=_s(1.6))
            if o.get("ok"):
                d.line([(_s(MARGEM + 4), _s(y + 12)), (_s(MARGEM + 8), _s(y + 17)), (_s(MARGEM + 15), _s(y + 6))],
                       fill=TINTA + (255,), width=_s(2.2))
            for i, l in enumerate(linhas):
                d.text((_s(MARGEM + 30), _s(y + i * 25)), l, font=f_obj, fill=TINTA + (255,))
            if o.get("prog"):
                lx = d.textlength(o["prog"], font=f_pg)
                d.text((_s(LARG - MARGEM) - lx, _s(y + (len(linhas) - 1) * 25)), o["prog"], font=f_pg, fill=TINTA + (255,))
        p.bloco(alt, obj)
    k = m.get("kit") or {}
    ar, mu = k.get("arma") or {}, k.get("municao") or {}
    if ar.get("nome"):                       # 20/12: a arma e a munição exatas da missão (variam de missão para missão)
        p.texto(f"Arma da missão: {ar['nome']}" + (f"  ·  munição {mu['nome']}" if mu.get("nome") else ""),
                "oswald-latin-500-normal", 16, AMBAR, passo=24, antes=6, depois=0)
    acs = [(f"{x['nome_encaixe']} {x['nome']}" if x.get("id") else ("sem mira" if x["nome_encaixe"] == "Mira" else "sem bipé"
            if x["nome_encaixe"] == "Bipé" else "nada na ponta do cano")) for x in k.get("acessorios") or []]
    if ar.get("nome") and acs:                # 20/12: mira, ponta do cano e bipé da missão
        p.texto("Montar: " + "  ·  ".join(acs), "roboto-slab-latin-400-normal", 14.5, AMBAR, passo=22, antes=2, depois=0)
    onde = " · ".join(x for x in (m.get("reserva"), ("perto de " + m["lugar"]) if m.get("lugar") else None) if x)
    if onde:
        p.texto(onde, "roboto-slab-latin-400-normal", 14.5, LIQUEN, passo=22, antes=4, depois=2)
    ext = [e.get("txt") for e in m.get("extras") or [] if e.get("txt")]
    if ext:
        p.linha(6, 10)
        p.texto("EXTRAS: " + "  ·  ".join(ext), "oswald-latin-500-normal", 14.5, TINTA2, passo=22, depois=0)
        p.texto("Prata com um deles, ouro com os dois.", "roboto-slab-latin-400-normal", 13.5, LIQUEN, passo=20, depois=0)
    return p.desenhar()


def desenhar_decisao(dec, pw):
    """A decisão que espera no fim do capítulo (a escolha é feita no app)."""
    p = _Pagina(pw)
    p.texto(f"CAPÍTULO {dec.get('cap')} · UMA DECISÃO", "oswald-latin-700-normal", 14, FERRUGEM, "c", antes=4, depois=8)
    p.texto(dec.get("titulo") or "", "rye-latin-400-normal", 30, TINTA, "c", passo=40, depois=10, max_linhas=2, titulo=True)
    for par in ([dec["texto"]] if isinstance(dec.get("texto"), str) else dec.get("texto") or []):
        p.texto(par, "roboto-slab-latin-400-normal", 16, TINTA, passo=25, depois=10)
    for k in ("A", "B"):
        op = dec.get(k)
        txt = op.get("titulo") or op.get("texto") if isinstance(op, dict) else op
        if txt:
            p.texto(f"{k}.  {txt}", "roboto-slab-latin-700-normal", 15.5, TINTA, passo=24, depois=4)
    p.linha(6, 10)
    p.texto("Escolha na aba História do app.", "oswald-latin-500-normal", 15, TINTA2, "c")
    return p.desenhar()


def desenhar_earl(d, pw):
    """21/12: a resposta do Earl (Pergunte ao Earl) no meio da tela do jogo: a pergunta pequena em cima, a resposta embaixo."""
    p = _Pagina(pw)
    p.texto("O APP NÃO ENTENDEU" if d.get("erro") else "EARL RESPONDE", "oswald-latin-700-normal", 14, FERRUGEM if d.get("erro") else LIQUEN,
            "c", antes=4, depois=10)
    if d.get("pergunta"):
        p.texto("Você: " + d["pergunta"], "roboto-slab-latin-400-normal", 14.5, LIQUEN, "e", passo=22, depois=8)
        p.linha(2, 10)
    p.texto(d.get("resposta") or "", "roboto-slab-latin-400-normal", 18, TINTA, "e", passo=27, depois=4)
    return p.desenhar()

