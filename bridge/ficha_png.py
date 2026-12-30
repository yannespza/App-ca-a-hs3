"""Ficha do animal desenhada direto em imagem (Pillow), igual à do mapa do app (ficha.js + tema.css).
Serve a ficha que vai para dentro do jogo em ~0,05 s, sem abrir navegador.

As medidas abaixo são as do CSS (px) e são multiplicadas por ESCALA.
"""
import os
import re
import dia_reserva

from PIL import Image, ImageDraw, ImageFont

from especies import nome_pelagem

ESCALA = 1.75           # maior que no app: no jogo a ficha ocupa uma parte boa da tela
RECUO = 110             # px transparentes à direita da ficha: afasta da borda da tela (o mod não move a imagem)
LARG = 300              # largura da ficha no app (px CSS)

TINTA = (58, 35, 22)
LIQUEN = (107, 74, 50)
FUNDO = (228, 218, 189, 247)
BORDA = (138, 106, 74)
LINHA = (58, 35, 22, 82)
PONTILHADO = (92, 59, 38)
SIL_FUNDO = (214, 200, 161)
MUSGO = (79, 125, 42)
BLAZE = (163, 68, 28)
MANEJO = {"abater": ((156, 59, 31), (156, 59, 31, 31), (125, 44, 20), "ABATER: MENOR GENÉTICA DO BANDO"),
          "proteger": ((63, 107, 42), (63, 107, 42, 33), (47, 85, 32), "PROTEGER: MELHOR GENÉTICA DO BANDO"),
          "jovem": ((138, 109, 30), (138, 109, 30, 31), (107, 83, 18), "ESPERAR: JOVEM, DEIXE CRESCER"),
          "trofeu": ((176, 132, 28), (201, 150, 43, 38), (122, 88, 10), "TROFÉU DA RESERVA"),
          "procurado": ((139, 26, 26), (139, 26, 26, 40), (110, 16, 16), "PROCURADO: O MACHO A ABATER DO BANDO"),
          "defeso": ((40, 78, 120), (40, 78, 120, 34), (28, 58, 96), "DEFESO: ESPÉCIE FECHADA"),
          "cota": ((139, 26, 26), (139, 26, 26, 40), (110, 16, 16), "NÃO ABATA: COTA DO ANO ESGOTADA")}
ALVO = {"fatal": ((58, 35, 22), (58, 35, 22, 36)), "ferido": ((192, 57, 43), (192, 57, 43, 36)),
        "incerto": ((163, 68, 28), (163, 68, 28, 31))}

_fontes = {}
_sil_mapa = None


def _f(pasta_web, nome, px):
    chave = (nome, px)
    if chave not in _fontes:
        _fontes[chave] = ImageFont.truetype(os.path.join(pasta_web, "fontes", nome + ".ttf"), max(6, round(px * ESCALA)))
    return _fontes[chave]


def _s(v):
    return round(v * ESCALA)


def _silhueta(pasta_web, grupo, especie):
    """Mesmo critério do silhuetas.js: a silhueta do ícone do próprio jogo (14/12); sem ela, a imagem da espécie,
    senão do grupo (máscara PNG)."""
    global _sil_mapa
    try:
        import imagens
        caminho = imagens.SIL_JOGO(grupo, especie) if imagens.SIL_JOGO else None
        if caminho:
            return Image.open(caminho).convert("RGBA")
    except Exception:
        pass
    if _sil_mapa is None:
        _sil_mapa = ({}, {})
        try:
            js = open(os.path.join(pasta_web, "silhuetas.js"), encoding="utf-8").read()
            for nome, alvo in (("SIL_ESP", 0), ("SIL_GRUPO_IMG", 1)):
                m = re.search(nome + r"\s*=\s*\{(.*?)\};", js, re.S)
                if m:
                    for k, v in re.findall(r'"?([\w.]+)"?\s*:\s*"([\w.\-]+\.png)"', m.group(1)):
                        _sil_mapa[alvo][k] = v
        except OSError:
            pass
    arq = _sil_mapa[0].get(especie or "") or _sil_mapa[1].get(grupo or "")
    if not arq:
        return None
    try:
        return Image.open(os.path.join(pasta_web, "img", "sil", arq)).convert("RGBA")
    except OSError:
        return None


def _quebrar(draw, texto, fonte, largura):
    palavras, linhas, atual = texto.split(" "), [], ""
    for p in palavras:
        teste = (atual + " " + p).strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    # palavra maior que a linha (nome comprido com hífen): quebra no hífen
    saida = []
    for l in linhas:
        while draw.textlength(l, font=fonte) > largura and "-" in l[:-1]:
            corte = l.rfind("-", 0, len(l) - 1)
            while corte > 0 and draw.textlength(l[:corte + 1], font=fonte) > largura:
                corte = l.rfind("-", 0, corte)
            if corte <= 0:
                break
            saida.append(l[:corte + 1])
            l = l[corte + 1:]
        saida.append(l)
    return saida


def _pct(v):
    return "–" if v is None else f"{round(v * 100)}%"


def _metros(n):
    if n is None:
        return "–"
    return f"{n / 1000:.2f}".replace(".", ",") + " km" if n >= 1000 else f"{round(n)} m"


def _idade(a):
    """Classe de idade do jogo (o app calcula e manda em idade_classe)."""
    if a.get("idade_classe"):
        return a["idade_classe"]
    d = a.get("idade_dias")      # caça pequena não entra no censo: sem régua, mostra os dias
    return f"{d:,} dias".replace(",", ".") if isinstance(d, (int, float)) else "idade ?"


def _direcao(g):
    if g is None:
        return "–"
    a, lr = abs(g), ("direita" if g > 0 else "esquerda")
    return "à frente" if a < 15 else "atrás" if a > 165 else f"atrás, à {lr}" if a > 110 else f"à frente, à {lr}" if a < 60 else f"à {lr}"


def _num(x):
    return str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)


def _kg(f):
    return "–".join(_num(x).replace(".", ",") for x in f) + " kg"


def desenhar(a, pasta_web):
    """a = dicionário do animal (o mesmo que o mapa usa). Devolve Image RGBA já recortada."""
    W = _s(LARG)
    img = Image.new("RGBA", (W + 2, _s(1100)), (0, 0, 0, 0))   # 13/12: cabe a ficha de vida
    camada = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    P = _s(14)
    x0, x1 = P, W - P
    larg = x1 - x0
    corpo = lambda px: _f(pasta_web, "roboto-slab-latin-400-normal", px)
    cond = lambda px: _f(pasta_web, "oswald-latin-700-normal", px)
    rye = _f(pasta_web, "rye-latin-400-normal", 20)
    y = P
    elementos = []        # (função de desenho) — desenhados depois do fundo

    if a.get("carregando"):
        g, n, t = corpo(12), _f(pasta_web, "rye-latin-400-normal", 20), corpo(14)
        y += _s(12)
        for txt, f, cor, alt in (("Painel do Caçador", g, LIQUEN, 17.4), ("Lendo o animal…", n, TINTA, 26), ("a ficha aparece em um instante", t, TINTA, 20.3)):
            w = d.textlength(txt, font=f)
            elementos.append((lambda xx, yy, s=txt, f=f, c=cor: d.text((xx, yy), s, font=f, fill=c), (W - w) / 2, y))
            y += _s(alt)
        y += _s(12)
    else:
        if a.get("morto"):
            h = _s(28)
            elementos.append((lambda yy=y, h=h: (d.rounded_rectangle([x0, yy, x1, yy + h], _s(6), fill=(87, 34, 29)),
                                                  d.text((x0 + _s(8), yy + _s(5)), "Abatido — falta recolher", font=cond(14), fill=(203, 39, 11))), 0, 0))
            y += h + _s(6)
        # cabeçalho: silhueta + grupo / nome / sexo · idade
        sil_l = _s(60)
        tx = x0 + sil_l + _s(12)
        tl = x1 - tx
        nome = a.get("especie_nome") or a.get("grupo_nome") or "Animal"
        pel = nome_pelagem(a.get("lendario"))
        pel_l = pel                    # 13/12: na linha "Pelagem", o tom do pelo (lista dos animais, item 8)
        if a.get("pelo_tom") and a["pelo_tom"] != "comum":
            pel_l = f"{pel} · tom {a['pelo_tom'].replace(' que o normal', '')}"
        grupo = (a.get("grupo_nome") or "") + (f" · {pel}" if pel != "Comum" else "")
        linhas_nome = _quebrar(d, nome, rye, tl)
        sub = f"{a.get('sexo_nome') or '?'} · {_idade(a)}"
        linhas_sub = _quebrar(d, sub, corpo(14), tl)
        alt_txt = _s(17.4) + _s(21) * len(linhas_nome) + _s(20.3) * len(linhas_sub)
        alt_cab = max(sil_l, alt_txt)
        ys = y + (alt_cab - sil_l) / 2
        yt = y + (alt_cab - alt_txt) / 2

        def cab(ys=ys, yt=yt):
            d.rounded_rectangle([x0, ys, x0 + sil_l, ys + sil_l], _s(10), fill=SIL_FUNDO)
            m = _silhueta(pasta_web, a.get("grupo"), a.get("especie"))
            if m:
                m.thumbnail((sil_l, sil_l))
                cor = Image.new("RGBA", m.size, TINTA + (255,))
                cor.putalpha(m.getchannel("A"))
                camada.alpha_composite(cor, (int(x0 + (sil_l - m.width) / 2), int(ys + (sil_l - m.height) / 2)))
            yy = yt
            d.text((tx, yy), grupo, font=corpo(12), fill=LIQUEN); yy += _s(17.4)
            for l in linhas_nome:
                d.text((tx, yy - _s(2)), l, font=rye, fill=TINTA); yy += _s(21)
            for l in linhas_sub:
                d.text((tx, yy), l, font=corpo(14), fill=TINTA); yy += _s(20.3)
        elementos.append((cab, 0, 0))
        y += alt_cab + _s(10)
        am = a.get("alvo_missao")
        if am:      # 05/12 (usuário): o alvo da tocaia/contrato em destaque, logo abaixo do nome
            titulo_am = "ALVO DA SUA ESPREITA" if am.get("tocaia") else "ALVO DO SEU CONTRATO"
            sub_am = f"“{am.get('titulo')}”" + (f" · {am['agente']}" if am.get("agente") else "")
            det_am = []
            if am.get("creditos"):
                det_am.append(f"paga ${am['creditos']:,.0f}".replace(",", "."))
            if am.get("dist_zona") is not None:
                det_am.append("já na zona da espreita" if am["dist_zona"] <= 130 else f"a {_metros(am['dist_zona'])} da zona da espreita")
            linhas_am = _quebrar(d, sub_am, corpo(12.5), larg - _s(22)) + (_quebrar(d, " · ".join(det_am), corpo(12), larg - _s(22)) if det_am else [])
            h_am = _s(10) + _s(22) + _s(17.6) * len(linhas_am) + _s(6)

            def bloco_am(yy=y, h=h_am, titulo=titulo_am, linhas=linhas_am):
                d.rounded_rectangle([x0, yy, x1, yy + h], _s(7), fill=(163, 68, 28, 235), outline=(110, 40, 12), width=_s(2))
                d.text((x0 + _s(11), yy + _s(6)), titulo, font=cond(15), fill=(255, 244, 222))
                zz = yy + _s(6) + _s(23)
                for l in linhas:
                    d.text((x0 + _s(11), zz), l, font=corpo(12), fill=(255, 236, 214)); zz += _s(17.6)
            elementos.append((bloco_am, 0, 0)); y += h_am + _s(10)
        elementos.append((lambda yy=y: d.line([x0, yy, x1, yy], fill=LINHA, width=max(1, _s(1))), 0, 0))
        y += _s(1) + _s(8)

        def linha(rot, val, yy, cor=TINTA):
            d.text((x0, yy + _s(3)), rot, font=corpo(14), fill=TINTA)
            w = d.textlength(val, font=cond(14))
            d.text((x1 - w, yy + _s(3) - _s(1)), val, font=cond(14), fill=cor)
            fim = yy + _s(26)
            for xx in range(int(x0), int(x1), max(2, _s(2))):
                d.point((xx, fim), fill=PONTILHADO)

        def caixa(yy, h, borda, fundo, esquerda_so=False):
            if esquerda_so:
                d.rectangle([x0, yy, x1, yy + h], fill=fundo)
                d.rectangle([x0, yy, x0 + _s(4), yy + h], fill=borda)
            else:
                d.rounded_rectangle([x0, yy, x1, yy + h], _s(7), fill=fundo, outline=borda, width=_s(2))

        gen = a.get("genetica")
        pot = a.get("potencial") if a.get("potencial") is not None else gen
        elementos.append((lambda yy=y: linha("Genética", _pct(gen), yy), 0, 0)); y += _s(27)

        def barra(yy):
            yy += _s(3)
            d.rounded_rectangle([x0, yy, x1, yy + _s(6)], _s(4), fill=LINHA)
            if gen:
                d.rounded_rectangle([x0, yy, x0 + larg * min(1, gen), yy + _s(6)], _s(4), fill=MUSGO)
            if pot is not None:
                xp = x0 + larg * min(1, pot)
                d.rectangle([xp, yy - _s(2), xp + max(2, _s(2)), yy + _s(8)], fill=BLAZE)
        elementos.append((lambda yy=y: barra(yy), 0, 0)); y += _s(14)
        elementos.append((lambda yy=y: linha("Potencial genético", _pct(pot), yy), 0, 0)); y += _s(27)
        # 05/12 (usuário: "nas fichas dos animais, coloque também o tipo de pelagem")
        elementos.append((lambda yy=y, p=pel_l: linha("Pelagem", p, yy, BLAZE if pel != "Comum" else TINTA), 0, 0)); y += _s(27)
        if a.get("peso_faixa"):
            elementos.append((lambda yy=y: linha("Peso estimado", _kg(a["peso_faixa"]), yy), 0, 0)); y += _s(27)
            hist = a.get("peso_hist") or []
            if hist:
                h = hist[-1]
                dif = a["peso_faixa"][0] - h["faixa"][0]
                txt = f"{'Cresceu' if dif >= 0 else 'Perdeu peso'}: antes {_kg(h['faixa'])}" + (f" (dia {dia_reserva.dia(h['dia'])})" if h.get("dia") is not None else "")
                w = d.textlength(txt, font=corpo(11.5))
                elementos.append((lambda yy=y, t=txt, w=w: d.text((x1 - w, yy), t, font=corpo(11.5), fill=LIQUEN), 0, 0)); y += _s(18)
        taxi = a.get("taxidermia")
        if taxi:        # 02/12: o que era o card de troféu pós-abate virou aviso aqui, antes do tiro
            sub_t = taxi.get("motivo") or ""
            if taxi.get("preco"):
                sub_t += f" · empalhar ${taxi['preco']:,.0f}".replace(",", ".")
            linhas_t = _quebrar(d, sub_t, corpo(12), larg - _s(22))
            h_t = _s(12) + _s(20) + _s(17.4) * len(linhas_t) + _s(4)
            y += _s(4)

            def bloco_t(yy=y, h=h_t, linhas_t=linhas_t):
                caixa(yy, h, (176, 128, 22), (250, 236, 196))
                d.text((x0 + _s(11), yy + _s(6)), "Possível taxidermia", font=cond(13.5), fill=(122, 82, 8))
                zz = yy + _s(6) + _s(21)
                for l in linhas_t:
                    d.text((x0 + _s(11), zz), l, font=corpo(12), fill=(92, 62, 6)); zz += _s(17.4)
            elementos.append((bloco_t, 0, 0)); y += h_t + _s(6)
        cr = a.get("crescimento") or {}
        if cr.get("antes") is not None:
            # 02/12: a fonte do card não tem a seta "→" (saía um quadrado); fica "de X (dia N) para Y"
            txt_c = f"de {_pct(cr['antes'])}" + (f" (dia {dia_reserva.dia(cr['dia'])})" if cr.get("dia") is not None else "") + f" para {_pct(cr['agora'])}"
            elementos.append((lambda yy=y, t=txt_c: linha("Genética antes", t, yy), 0, 0)); y += _s(27)
        if cr.get("auge"):
            txt_a = "No auge: a genética já chegou ao potencial"
            w_a = d.textlength(txt_a, font=corpo(11.5))
            elementos.append((lambda yy=y, t=txt_a, w=w_a: d.text((x1 - w, yy), t, font=corpo(11.5), fill=LIQUEN), 0, 0)); y += _s(18)
        cz = a.get("censo") or {}
        if cz:
            pc_ = lambda v: _pct(v) if v is not None else ""
            txt_b = f"{cz.get('n')} · {cz.get('machos')} M, {cz.get('femeas')} F" + (f" · melhor M {pc_(cz['melhor_macho'])}" if cz.get("melhor_macho") is not None else "")
            elementos.append((lambda yy=y, t=txt_b: linha("Bando", t, yy), 0, 0)); y += _s(27)
            if cz.get("mae"):                      # 16/12: só a mãe (o "pai" do save não é confiável)
                m_ = cz["mae"]
                txt_p = ("viva" + (" " + pc_(m_.get("pot")) if m_.get("pot") is not None else "")) if m_.get("vivo") else "morta"
                elementos.append((lambda yy=y, t=txt_p: linha("Mãe", t, yy), 0, 0)); y += _s(27)
            pai_ = (cz.get("familia") or {}).get("pai")     # só vem quando o save aponta um macho adulto do bando
            if pai_:
                txt_f = {"vivo": "vivo" + (" " + pc_(pai_.get("pot")) if pai_.get("pot") is not None else ""),
                         "abatido": "abatido por você", "velhice": "morreu de velho"}.get(pai_.get("estado"), "fora da reserva")
                elementos.append((lambda yy=y, t=txt_f: linha("Pai", t, yy), 0, 0)); y += _s(27)
            if cz.get("visto"):
                txt_v = f"{cz['visto']['vezes']}x (desde o dia {dia_reserva.dia(cz['visto']['primeiro_dia'])})"
                elementos.append((lambda yy=y, t=txt_v: linha("Já marcado", t, yy), 0, 0)); y += _s(27)
        ld = a.get("lider") or {}
        if ld.get("papel"):                             # 13/12: líder do bando (lista dos animais, item 2)
            txt_l = ("Líder" + (f" · guia mais {ld['seguem']}" if ld.get("seguem") else "")) if ld["papel"] == "lider" else \
                "Anda sozinho" if ld["papel"] == "sozinho" else "Segue o líder" + (f" ({ld['lider_sexo']})" if ld.get("lider_sexo") else "")
            elementos.append((lambda yy=y, t=txt_l: linha("No bando", t, yy), 0, 0)); y += _s(27)
        vd = a.get("vida") or {}
        if vd.get("primeiro_dia") is not None:          # 13/12: ficha de vida (lista dos animais, item 1)
            txt_e = f"dia {dia_reserva.dia(vd['primeiro_dia'])}" + (f" · {vd['vezes']} encontros" if vd.get("vezes", 1) > 1 else "")
            elementos.append((lambda yy=y, t=txt_e: linha("1º encontro", t, yy), 0, 0)); y += _s(27)
            if vd.get("area_m") is not None:
                txt_ar = "sempre no mesmo lugar" if vd["area_m"] < 60 else f"área de ~{vd['area_m']} m"
                elementos.append((lambda yy=y, t=txt_ar: linha("Anda por", t, yy), 0, 0)); y += _s(27)
        m = a.get("manejo") or {}
        if m.get("papel") in MANEJO:
            borda, fundo, cor, titulo = MANEJO[m["papel"]]
            linhas_m = _quebrar(d, m.get("motivo") or "", corpo(12), larg - _s(22)) if m.get("motivo") else []
            h = _s(12) + _s(20) + _s(17.4) * len(linhas_m) + _s(4)
            y += _s(6)

            def bloco_m(yy=y, h=h, borda=borda, fundo=fundo, cor=cor, titulo=titulo, linhas_m=linhas_m):
                caixa(yy, h, borda, fundo)
                d.text((x0 + _s(11), yy + _s(6)), titulo, font=cond(13.5), fill=cor)
                zz = yy + _s(6) + _s(21)
                for l in linhas_m:
                    d.text((x0 + _s(11), zz), l, font=corpo(12), fill=cor); zz += _s(17.4)
            elementos.append((bloco_m, 0, 0)); y += h + _s(6)
        al = a.get("alvejado")
        if not al:
            elementos.append((lambda yy=y: linha("Alvejado", "Não", yy), 0, 0)); y += _s(27)
        else:
            estado = al.get("estado") or "incerto"
            titulo = "Tiro fatal" if estado == "fatal" else "Ferido, ainda vivo" if estado == "ferido" else ("Atingido em órgão vital" if al.get("vital") else "Atingido")
            tiros = "1 tiro" if al.get("tiros") == 1 else f"{al.get('tiros') or 0} tiros"
            sub = tiros + (": " + ", ".join(al.get("orgaos") or []) if al.get("orgaos") else "")
            linhas_a = _quebrar(d, sub, corpo(11.5), larg - _s(20))
            h = _s(12) + _s(19) + _s(16.7) * len(linhas_a)
            borda, fundo = ALVO.get(estado, ALVO["incerto"])
            y += _s(6)

            def bloco_a(yy=y, h=h, borda=borda, fundo=fundo, titulo=titulo, linhas_a=linhas_a):
                caixa(yy, h, borda, fundo, esquerda_so=True)
                d.text((x0 + _s(12), yy + _s(6)), titulo, font=_f(pasta_web, "roboto-slab-latin-700-normal", 13), fill=TINTA)
                zz = yy + _s(6) + _s(19)
                for l in linhas_a:
                    d.text((x0 + _s(12), zz), l, font=corpo(11.5), fill=TINTA); zz += _s(16.7)
            elementos.append((bloco_a, 0, 0)); y += h + _s(6)
        elementos.append((lambda yy=y: linha("Distância", _metros(a.get("distancia_m")), yy), 0, 0)); y += _s(27)
        en = a.get("energia")
        if en:      # 68 (02/12): verde = boa, amarelo = fraca, vermelho = não serve
            cor_e = {"boa": (47, 120, 40), "fraca": (176, 128, 10), "ineficaz": (190, 40, 24)}.get(en.get("nivel"), TINTA)
            txt_e = (en.get("texto") or "") + ({"boa": " · boa", "fraca": " · fraca", "ineficaz": " · não mata"}.get(en.get("nivel"), "")
                                               if en.get("energia") is not None else "")
            elementos.append((lambda yy=y, t=txt_e, c_=cor_e: linha("Energia", t, yy, c_), 0, 0)); y += _s(27)
            sub_e = (en.get("arma") or "") + (f" · melhor: {en['outra']}" if en.get("outra") else "")
            if sub_e:
                w_e = d.textlength(sub_e, font=corpo(11.5))
                elementos.append((lambda yy=y, t=sub_e, w=w_e: d.text((x1 - w, yy - _s(2)), t, font=corpo(11.5), fill=LIQUEN), 0, 0)); y += _s(16)
        lic = a.get("licenca")
        if lic and not lic.get("ilimitada"):     # 86: licenças que restam; vermelho quando acabou
            if not lic.get("tem") or lic.get("restam") == 0:
                txt_l, cor_l = ("Sem licença · compre no app" + (f" ${lic['preco']}" if lic.get("preco") else "")), (190, 40, 24)
            else:
                txt_l, cor_l = f"{lic['restam']} de {lic['max']}", (176, 128, 10) if lic["restam"] == 1 else TINTA
            elementos.append((lambda yy=y, t=txt_l, c_=cor_l: linha("Licença", t, yy, c_), 0, 0)); y += _s(27)
        zb = a.get("zonas_bando") or []
        if zb:      # 92: as zonas do bando deste animal
            NOMES_Z = {"Eating": "comer", "Drinking": "beber", "Sleeping": "dormir", "Roaming": "circular"}
            partes = []
            for z in zb[:3]:
                partes.append(f"{NOMES_Z.get(z.get('tipo'), '?')} {_metros(z.get('dist'))}")
            txt_z = " · ".join(partes)
            linhas_z = _quebrar(d, txt_z, corpo(12), larg)
            elementos.append((lambda yy=y: d.text((x0, yy + _s(3)), "Zonas do bando", font=corpo(14), fill=TINTA), 0, 0)); y += _s(22)
            for l in linhas_z:
                elementos.append((lambda yy=y, t=l: d.text((x0, yy), t, font=corpo(12), fill=LIQUEN), 0, 0)); y += _s(18)
            y += _s(6)
        ag = a.get("agenda")
        if ag and (ag.get("comer") or ag.get("dormir")):
            # 06/12 (usuário, sugestão 4): a agenda do dia da espécie (horário do jogo), barra de 24 h com a hora de agora
            elementos.append((lambda yy=y: d.text((x0, yy + _s(3)), "Agenda do dia", font=corpo(14), fill=TINTA), 0, 0)); y += _s(22)

            def barra_ag(yy, ag=ag):
                h_b = _s(9)
                d.rounded_rectangle([x0, yy, x1, yy + h_b], _s(3), fill=(150, 140, 112))
                for ivs, cor in ((ag.get("dormir") or [], (31, 42, 34)), (ag.get("comer") or [], MUSGO)):
                    for a_, b_ in ivs:
                        for p0, p1 in (((a_, b_),) if b_ >= a_ else ((a_, 24), (0, b_))):
                            d.rectangle([x0 + larg * p0 / 24, yy, x0 + larg * p1 / 24, yy + h_b], fill=cor)
                if isinstance(ag.get("hora"), (int, float)):
                    xh = x0 + larg * (ag["hora"] % 24) / 24
                    d.rectangle([xh - _s(1.5), yy - _s(2), xh + _s(1.5), yy + h_b + _s(2)], fill=(255, 205, 80), outline=TINTA)
                for hh in (0, 6, 12, 18, 24):
                    t_ = f"{hh}h"
                    w_ = d.textlength(t_, font=corpo(10))
                    xx = x0 + larg * hh / 24 - (0 if hh == 0 else w_ if hh == 24 else w_ / 2)
                    d.text((xx, yy + h_b + _s(2)), t_, font=corpo(10), fill=LIQUEN)
            elementos.append((lambda yy=y: barra_ag(yy), 0, 0)); y += _s(9) + _s(17)
            linhas_ag = _quebrar(d, "come " + " e ".join(ag.get("comer_txt") or []), corpo(12), larg) if ag.get("comer_txt") else []
            if ag.get("agora_txt"):
                linhas_ag += _quebrar(d, ag["agora_txt"], corpo(12), larg)
            agora_l = set(_quebrar(d, ag["agora_txt"], corpo(12), larg)) if ag.get("agora") == "comendo" and ag.get("agora_txt") else set()
            for l in linhas_ag:
                cor_l = MUSGO if l in agora_l else LIQUEN
                elementos.append((lambda yy=y, t=l, c_=cor_l: d.text((x0, yy), t, font=corpo(12), fill=c_), 0, 0)); y += _s(18)
            y += _s(6)
        elementos.append((lambda yy=y: linha("Direção", _direcao(a.get("direcao")), yy), 0, 0)); y += _s(27)
        vivo = a.get("ao_vivo")

        def posicao(yy):
            linha("Posição", "   " + ("ao vivo" if vivo else "última conhecida"), yy)
            txt = "ao vivo" if vivo else "última conhecida"
            w = d.textlength(txt, font=cond(14))
            r = _s(5)
            cx, cy = x1 - w - _s(9), yy + _s(14)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(76, 175, 80) if vivo else (225, 225, 230), outline=(0, 0, 0, 60))
        elementos.append((lambda yy=y: posicao(yy), 0, 0)); y += _s(27)
        mins = a.get("minutos")
        elementos.append((lambda yy=y: linha("Marcado há", f"{mins if mins is not None else 0} min".replace(".", ","), yy), 0, 0)); y += _s(27)
        y += _s(6)
        elementos.append((lambda yy=y: d.text((x0, yy), f"Nº {a.get('id')}", font=corpo(11.5), fill=LIQUEN), 0, 0)); y += _s(17)
    y += P
    # fundo e borda primeiro, depois o conteúdo
    fundo = ImageDraw.Draw(img)
    fundo.rounded_rectangle([0, 0, W, y], _s(12), fill=FUNDO, outline=BORDA, width=max(1, _s(1)))
    for fn, xx, yy in elementos:
        if xx or yy:
            fn(xx, yy)
        else:
            fn()
    img.alpha_composite(camada)
    ficha = img.crop((0, 0, W + 1, y + 1))
    if RECUO:
        com_recuo = Image.new("RGBA", (ficha.width + RECUO, ficha.height), (0, 0, 0, 0))
        com_recuo.paste(ficha, (0, 0))
        return com_recuo
    return ficha
