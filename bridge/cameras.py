"""Câmeras de trilha (23/12, pedido do usuário: "uma câmera na reserva que registre em imagens mesmo eu estando longe").

O que foi combinado com ele em 23/12:
- até 10 por mapa, de dois tipos: Simples (ele vai até ela buscar as fotos) e Com sinal (as fotos chegam na hora);
- compra na Loja do Earl; o estoque fica no app. No jogo, olhando para uma árvore (até 3 m), F5 põe a câmera no tronco, virada
  para ele (sem árvore, numa estaca); tecla E na câmera abre as fotos e segurar E tira a câmera (volta ao estoque, sem custo);
- até 6 fotos por dia do jogo por câmera (ajustável), 2 delas guardadas para o que importa; 1 foto por passagem do bando;
- fotos leves (~150 KB), apagadas depois de 7 dias do jogo, menos as favoritas; o relatório em texto fica;
- foto comum não avisa; aviso no jogo só do que importa: alvo de missão, animal marcado, predador que um contrato pede e
  espécie nova naquela câmera.

Como a foto sai: a simulação do jogo (simulacao.py) diz onde cada bicho anda, com 40 a 100 m de atraso. Quando um deles
vai passar na frente de uma câmera, o app manda o mod acordar aquele lugar (cameras.lua); o jogo cria ali os bichos de
verdade e o mod só fotografa se um deles entrar no quadro. Quem passou e não foi fotografado entra só no relatório.
28/12 (relato: nenhuma foto em 5 dias do jogo; claude/cameras-sem-foto-28-12-hs3.md):
- enquanto o bando continua ali, a foto que não saiu é tentada de novo (antes era uma tentativa por passagem);
- perto do caçador vale a posição exata que o mod grava (animais.json), que tem também as aves e os pequenos: eles não
  existem na simulação, o jogo só os cria a algumas centenas de metros dele;
- "passar o tempo" não mostra os bichos andando, então não dá foto; quem o rastro mostra que passou vai para o relatório.
Os dados ficam em dados["cameras_trilha"] ("cameras" era das antigas, reembolsadas em novembro).
"""
import hashlib
import math
import os
import re
import time
import uuid

import populacao
import simulacao
import dia_reserva
from caminhos import WEB_DIR
from especies import NOME_ZONA_TIPO, grupo_de, nome_especie

TIPOS = {"simples": {"nome": "Câmera de trilha simples", "curto": "Simples", "preco": 250},
         "sinal": {"nome": "Câmera de trilha com sinal", "curto": "Com sinal", "preco": 700}}
MAX_POR_MAPA = 10
FOTOS_DIA, FOTOS_DIA_LIM = 6, (3, 12)
RESERVADAS = 2                 # das fotos do dia, quantas ficam para o que importa
GUARDA_DIAS = 7
SIMPLES_MAX = 30               # a simples guarda as 30 últimas até ele ir buscar
ALTURAS = {"normal": 110, "baixa": 45}
VISTA_M = 10                   # o ponto que a câmera vigia: 10 m à frente dela (23/12: fotos de perto)
PASSOU_M, CHEGANDO_M, PERTO_M = 25, 130, 25
ISCA_VE_M, ISCA_ANGULO, ISCA_M = 22, 24, 50         # comedouro na foto: até esta distância e ângulo da câmera; quem conta como nele
PASSAGEM_FIM_S = 240           # ninguém do bando por 4 min: a próxima vez é outra passagem
FOTO_DESISTE_S = 150
TENTATIVAS, REPETE_S = 5, (20, 60, 120, 240)       # fotos que não saíram na mesma passagem: quantas vezes e quanto espera
VIVO_CHEGA_M, VIVO_PASSOU_M = 45, 12               # posição exata: bem perto e rumo ao meio da foto
VIVO_ANGULO = 24                                   # a lente tem 52 graus
VIVO_S = 12                                        # animais.json mais velho que isto não vale
REGISTROS = 30                                     # tentativas guardadas por câmera (com quem estava em volta e o que faltou)
ZONA_FOTO_M, ESTADIA_M, ESTADIA_FIM_S = 60, 45, 240  # detalhes da foto: a zona da câmera e quem está nela (4 min sem ninguém = foi embora)
ESTADIAS = 200                                     # visitas guardadas por câmera, de qualquer bicho, com ou sem foto
SEG_POR_MIN_JOGO = 15                              # 1 h do jogo = 15 min de verdade
IDADE_APROX = ("filhote", "jovem", "adulto", "adulto", "maduro", "maduro")        # as 6 classes do jogo em 4: a idade certa o app não entrega
PULO_H = 0.5                                       # o relógio do jogo andou mais que isto de uma vez = passou o tempo
ZONA_VE_M, ZONA_ANGULO = 90, 40                    # zonas na mira da câmera, para o aviso de "só ave e bicho pequeno"
MEXER_M = 10                   # distância para tirar, girar ou recolher pelo botão do app
PREDADORES = ("urso", "lobo", "felino", "coiote")


def _d(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by) / 100


def dist_caminho(px, py, pontos):
    """Menor distância (m) de um ponto ao caminho formado pelos pontos (trechos retos)."""
    melhor = None
    for i, (x, y) in enumerate(pontos):
        d = _d(px, py, x, y)
        if i:
            x0, y0 = pontos[i - 1]
            vx, vy = x - x0, y - y0
            q = vx * vx + vy * vy
            if q > 0:
                t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / q))
                d = min(d, _d(px, py, x0 + vx * t, y0 + vy * t))
        melhor = d if melhor is None else min(melhor, d)
    return melhor


def hora_txt(h):
    if not isinstance(h, (int, float)):
        return "?"
    m = int(round(h * 60)) % 1440
    return f"{m // 60}h{m % 60:02d}"


def _info(animais, i):
    """O bicho no censo: as chaves dele são números; os pedidos e os eventos do mod trazem texto."""
    try:
        return animais.get(int(i)) or animais.get(i) or {}
    except (TypeError, ValueError):
        return animais.get(i) or {}


def vista(cam):
    r = math.radians(cam["yaw"])
    return cam["x"] + math.cos(r) * VISTA_M * 100, cam["y"] + math.sin(r) * VISTA_M * 100


def situacao(cam, b, isca=None):
    """O bicho `b` da simulação em relação à câmera: "aqui" (já no lugar), "vem" (o rumo passa por ali) ou None. isca = (x, y, z) de um
    comedouro na mira: quem está nele fica parado comendo, e o último ponto do rastro para a até uns 50 m de onde ele está."""
    if isca and _d(b["x"], b["y"], *isca[:2]) <= ISCA_M:
        return "aqui"
    vx, vy = vista(cam)
    d = _d(b["x"], b["y"], vx, vy)
    if d <= PERTO_M:
        return "aqui"
    if d > CHEGANDO_M:
        return None
    r = simulacao.rumo(b)
    if not r or not simulacao.andando(b):
        return None
    n = math.hypot(*r)
    fx, fy = b["x"] + r[0] / n * CHEGANDO_M * 100, b["y"] + r[1] / n * CHEGANDO_M * 100
    return "vem" if dist_caminho(vx, vy, [(b["x"], b["y"]), (fx, fy)]) <= PASSOU_M else None


def na_mira(cam, x, y, alcance_m, angulo):
    """O ponto está à frente da câmera, dentro do ângulo e da distância?"""
    if _d(cam["x"], cam["y"], x, y) > alcance_m:
        return False
    g = math.degrees(math.atan2(y - cam["y"], x - cam["x"])) - cam["yaw"]
    return abs((g + 180) % 360 - 180) <= angulo


def nome_lado(g):
    """Onde o bicho estava em relação à câmera, pelo ângulo (0 = no meio da foto)."""
    g = abs(g or 0)
    return "atrás" if g >= 120 else "de lado" if g >= 45 else "quase na borda"


def por_que(b):
    """O que faltou para este bicho sair na foto, em palavras. b = um item do registro do mod."""
    d = b.get("dist")
    m = f"a {round(d)} m" if isinstance(d, (int, float)) else ""
    p = b.get("porque")
    if p == "fora":
        l = nome_lado(b.get("lado"))
        return f"{l}, {m}" if l == "quase na borda" else f"{l} da câmera, {m}"
    return {"altura": f"alto ou baixo demais, {m}", "longe": f"na frente, mas longe: {m}", "tapado": f"na frente, {m}, com algo tapando",
            "na_foto": f"na frente, {m}"}.get(p, m)


def texto_tentativa(r):
    """Uma tentativa em uma frase, juntando os bichos da mesma espécie com o mesmo motivo. Os esperados vêm primeiro."""
    if r.get("motivo") not in (None, "quadro"):
        return {"terreno": "O jogo não carregou o lugar a tempo.", "calmo": "O jogo ainda estava carregando.", "ocupada": "Outra câmera estava fotografando.",
                "jogo": "O jogo não respondeu."}.get(r["motivo"], "O jogo não tirou a foto.")
    grupos = {}
    for b in r.get("bichos") or []:
        k = (b.get("especie"), b.get("porque"), nome_lado(b.get("lado")) if b.get("porque") == "fora" else "")
        grupos.setdefault(k, []).append(b)
    frases = []
    for (esp, _, _), l in list(grupos.items())[:4]:
        perto = min(l, key=lambda b: b.get("dist") or 999)
        frases.append(f"{nome_especie(esp) or 'Animal'}{f' ({len(l)})' if len(l) > 1 else ''}: {por_que(perto)}.")
    falta = r.get("nao_nasceram") or 0
    if falta:
        frases.append(f"{falta} que o app esperava não {'apareceu' if falta == 1 else 'apareceram'} no lugar.")
    return " ".join(frases) or "Nenhum animal a menos de 60 m."


def situacao_viva(cam, b):
    """Como situacao(), para um bicho com a posição exata (perto do caçador): "aqui" = dentro da foto."""
    if na_mira(cam, b["x"], b["y"], PASSOU_M, VIVO_ANGULO):
        return "aqui"
    vx, vy = vista(cam)
    if _d(b["x"], b["y"], vx, vy) > VIVO_CHEGA_M or not b.get("rumo"):
        return None
    rx, ry = b["rumo"]
    n = math.hypot(rx, ry)
    fx, fy = b["x"] + rx / n * VIVO_CHEGA_M * 100, b["y"] + ry / n * VIVO_CHEGA_M * 100
    return "vem" if dist_caminho(vx, vy, [(b["x"], b["y"]), (fx, fy)]) <= VIVO_PASSOU_M else None


# ---------------------------------------------------------------- a foto: do que o jogo exporta ao JPG da câmera
LENTE = 52                                         # graus, igual ao FOV do mod


def lugar_na_foto(b, w, h):
    """(x, y, raio) em pontos da imagem onde está o bicho `b` do mod (lado e alto em graus, dist em m); None sem os ângulos."""
    lado, alto, d = b.get("lado"), b.get("alto"), b.get("dist")
    if not all(isinstance(v, (int, float)) for v in (lado, alto, d)) or abs(lado) > 40 or abs(alto) > 40 or d <= 0:
        return None
    f = w / 2 / math.tan(math.radians(LENTE / 2))
    r = max(40, min(h * 0.45, f * 0.9 / d))
    return w / 2 + f * math.tan(math.radians(lado)), h / 2 - f * math.tan(math.radians(alto)), r


def clarear_bicho(im, alvo, quer=58):
    """Abre as sombras só em volta do bicho quando ele saiu escuro, contra a luz. Só de dia: à noite viraria uma auréola."""
    from PIL import Image, ImageDraw, ImageFilter
    x, y, r = alvo
    cx = tuple(round(v) for v in (max(0, x - r * 0.6), max(0, y - r * 0.6), min(im.width, x + r * 0.6), min(im.height, y + r * 0.6)))
    if cx[2] - cx[0] < 8 or cx[3] - cx[1] < 8:
        return im
    hist = im.crop(cx).convert("L").histogram()           # o terço mais escuro é o bicho; o resto é o capim em volta dele
    conta, m = 0, 4
    for v, n in enumerate(hist):
        conta += n
        if conta >= sum(hist) * 0.35:
            m = max(4, v)
            break
    if m >= quer:
        return im
    g = max(0.6, math.log(quer / 255) / math.log(m / 255))
    claro = im.point([round(255 * (v / 255) ** g) for v in range(256)] * len(im.getbands()))
    masc = Image.new("L", im.size, 0)
    ImageDraw.Draw(masc).ellipse((x - r, y - r, x + r, y + r), fill=255)
    return Image.composite(claro, im, masc.filter(ImageFilter.GaussianBlur(r * 0.45)))


def tratar_foto(cor, destino, faixa_esq, faixa_dir, bicho=None):
    """De dia sai colorida. Escura demais (noite), usa a foto com o flash (<ref>_flash.png) e vira preto e branco, como a
    câmera de verdade com infravermelho; o fundo ganha um fio de detalhe da cor pura (<ref>_ir.png)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageStat
    flash, fraco, pura = (cor[:-4] + q for q in ("_flash.png", "_fraco.png", "_ir.png"))
    im = Image.open(cor).convert("RGB")
    noite = ImageStat.Stat(im.convert("L")).mean[0] < 34 and os.path.isfile(flash)
    w, h = im.size
    if noite:
        g = Image.open(flash).convert("RGB").convert("L", (0.45, 0.35, 0.20, 0)).point([round(255 * (v / 255) ** 0.8) for v in range(256)])
        if os.path.isfile(fraco):                # onde o flash estourou (perto da lente), entra a foto com ele fraco
            estourou = g.point([0 if v < 170 else min(255, (v - 170) * 4) for v in range(256)]).filter(ImageFilter.GaussianBlur(5))
            f = Image.open(fraco).convert("RGB").convert("L", (0.45, 0.35, 0.20, 0)).point([min(255, round(300 * (v / 255) ** 0.7)) for v in range(256)])
            g = Image.composite(f, g, estourou)
        if os.path.isfile(pura):
            queda = Image.linear_gradient("L").resize((w, h)).point([round(20 + 70 * min(1, v / 200)) for v in range(256)])
            g = ImageChops.screen(g, ImageChops.multiply(Image.open(pura).convert("L"), queda))
        im = Image.merge("RGB", [g] * 3)
        ruido = Image.effect_noise((w, h), 20)
    else:
        im = im.point([round(255 * (v / 255) ** 0.86) for v in range(256)] * 3)       # abre um pouco as sombras
        ruido = Image.effect_noise((w, h), 7)
    alvo = lugar_na_foto(bicho, w, h) if isinstance(bicho, dict) else None
    if alvo and not noite:                       # 29/12: a corça contra a luz saiu quase preta
        im = clarear_bicho(im, alvo)
    im = Image.blend(im, ImageChops.overlay(im, Image.merge("RGB", [ruido] * 3)), 0.35)
    vin = Image.radial_gradient("L").resize((w, h)).point([255 - round(max(0, v - 130) * 0.4) for v in range(256)])
    im = ImageChops.multiply(im, Image.merge("RGB", [vin] * 3))
    fx = 40
    out = Image.new("RGB", (w, h + fx), (12, 12, 12))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    try:
        import historia_png
        f = historia_png._f(WEB_DIR, "oswald-latin-500-normal", 20)
    except Exception:
        f = ImageFont.load_default()
    esc = max(1.0, getattr(f, "size", 20) / 22)
    if esc > 1.05:                               # as fontes dos cards vêm no dobro do tamanho
        f = f.font_variant(size=22)
    d.text((18, h + 4), faixa_esq, font=f, fill=(238, 238, 232))
    d.text((w - 18 - d.textlength(faixa_dir, font=f), h + 4), faixa_dir, font=f, fill=(238, 238, 232))
    out.save(destino, quality=82, optimize=True)
    return noite


def desenhar_card(t, pw):
    """O card que aparece no jogo ao apertar E na câmera: as últimas fotos e o que passou por ali."""
    import historia_png as H
    from PIL import Image
    _s = H.S._s
    p = H._Pagina(pw)
    p.texto("CÂMERA DE TRILHA", "oswald-latin-700-normal", 14, H.LIQUEN, "c", antes=4, depois=6)
    p.texto(t["nome"], "rye-latin-400-normal", 30, H.TINTA, "c", passo=42, depois=8, max_linhas=1, titulo=True)
    larg = H.LARG - 2 * H.MARGEM
    fotos = t.get("fotos") or []
    lw = larg if len(fotos) == 1 else (larg - 12) / 2
    lh = lw * 580 / 960
    for i in range(0, len(fotos), 2):
        par = fotos[i:i + 2]

        def linha(d, im, y, par=par):
            for k, f in enumerate(par):
                try:
                    j = Image.open(f["caminho"]).convert("RGBA").resize((_s(lw), _s(lh)), Image.LANCZOS)
                    im.alpha_composite(j, (_s(H.MARGEM + k * (lw + 12)), _s(y)))
                except OSError:
                    continue
        p.bloco(lh + 12, linha)
    for l in t.get("linhas") or []:
        p.texto(l, "roboto-slab-latin-400-normal", 16, H.TINTA, "c", passo=25, antes=2, depois=2, max_linhas=3)
    if t.get("pe"):
        p.linha(8, 10)
        p.texto(t["pe"], "oswald-latin-500-normal", 14, H.TINTA2, "c", depois=0)
    return p.desenhar()


# ---------------------------------------------------------------- relatório do dia
def _sequencia(cam, id_, dia):
    """Quantos dias seguidos (até `dia`) este bicho passou na câmera, e as horas em que passou neles."""
    por_dia = {}
    for p in cam.get("passagens") or []:
        if id_ in (p.get("machos") or []) and isinstance(p.get("dia"), int):
            por_dia.setdefault(p["dia"], []).append(p.get("hora"))
    n, horas = 0, []
    while dia - n in por_dia:
        horas += [h for h in por_dia[dia - n] if isinstance(h, (int, float))]
        n += 1
    return n, horas


NINGUEM = "Ninguém passou por aqui."


def _lista(l):
    return l[0] if len(l) == 1 else ", ".join(l[:-1]) + " e " + l[-1]


def tempo_no_lugar(f):
    """Quanto tempo do jogo o animal da foto ficou no lugar, em palavras (a posição de longe vem com atraso: é "cerca de")."""
    s = f.get("ficou_s")
    if not isinstance(s, (int, float)):
        return None
    m = s / SEG_POR_MIN_JOGO
    sabe = isinstance(f.get("chegou_h"), (int, float))         # False: já estava lá quando o app começou a olhar
    cerca = "cerca de" if sabe else "pelo menos"
    if m < 5 and not sabe:
        t = "já estava lá"
    elif m < 5:
        t = "menos de 5 min"
    elif round(m / 5) * 5 < 60:
        t = f"{cerca} {round(m / 5) * 5} min"
    else:
        q = round(m / 10) * 10
        t = f"{cerca} {q // 60} h" + (f" {q % 60} min" if q % 60 else "")
    chegou = f" (chegou às {hora_txt(f['chegou_h'])})" if sabe else ""
    return t + chegou + (", e ainda está lá" if f.get("no_lugar") else "")


def detalhes_foto(f):
    """[[rótulo, valor]] para a parte DETALHES da foto. 29/12 (usuário: "espécie, sexo, idade aproximada (o app sabe a idade mas
    não entrega pro jogador de forma precisa), tipo de zona e tempo que passou lá")."""
    quem = f.get("quem") or []
    if f.get("teste") or not quem:
        return []
    r, esp = [], {}
    for q in quem:
        esp[q.get("especie")] = esp.get(q.get("especie"), 0) + 1
    r.append(["Espécie", _lista([(nome_especie(e) or "Animal") + (f" ({n})" if len(quem) > 1 else "") for e, n in esp.items()])])
    ma, fe = sum(q.get("sexo") == 0 for q in quem), sum(q.get("sexo") == 1 for q in quem)
    if ma or fe:
        r.append(["Sexo", "Macho" if ma and len(quem) == 1 else "Fêmea" if fe and len(quem) == 1 else
                  _lista([x for x in (f"{ma} macho{'s' if ma > 1 else ''}" if ma else "", f"{fe} fêmea{'s' if fe > 1 else ''}" if fe else "") if x])])
    ids = {}
    for q in quem:
        if q.get("idade"):
            i = {"adulto": "adulta", "maduro": "madura"}.get(q["idade"], q["idade"]) if q.get("sexo") == 1 else q["idade"]
            ids[i] = ids.get(i, 0) + 1
    if ids:
        t = _lista([(f"{n} " if len(quem) > 1 else "") + ({"jovem": "jovens"}.get(k, k + "s") if n > 1 else k) for k, n in ids.items()])
        r.append(["Idade aproximada", t[0].upper() + t[1:]])
    z = f.get("zona")
    if z:
        nome = NOME_ZONA_TIPO.get(z.get("tipo")) or "passagem"
        dona = nome_especie(z.get("especie")) if z.get("especie") and z["especie"] not in esp else None
        r.append(["Zona", nome[0].upper() + nome[1:] + (f" de {dona.lower()}" if dona else "") + f", a {z['dist']} m da câmera"])
    t = tempo_no_lugar(f)
    if t:
        r.append(["Tempo no lugar", t[0].upper() + t[1:]])
    return r


def texto_relatorio(cam, dia):
    ps = [p for p in cam.get("passagens") or [] if p.get("dia") == dia]
    if not ps:
        return NINGUEM
    grupos, pulos = {}, {}
    for p in ps:
        if p.get("pulo"):
            pulos.setdefault(tuple(p["pulo"]), []).append(p)
        else:
            grupos.setdefault(p.get("especie") or "?", []).append(p)
    frases = []
    for esp, l in sorted(grupos.items(), key=lambda x: -len(x[1])):
        horas = [hora_txt(p.get("hora")) for p in sorted(l, key=lambda p: p.get("ts") or 0)]
        quando = horas[0] if len(horas) == 1 else (", ".join(horas[:-1]) + " e " + horas[-1] if len(horas) <= 4 else f"entre {horas[0]} e {horas[-1]}")
        n = max(p.get("n") or 1 for p in l)
        frases.append(f"{nome_especie(esp) or 'Animal'}: {len(l)} {'passagem' if len(l) == 1 else 'passagens'} ({quando})"
                      + (f", até {n} juntos" if n > 1 else "") + ".")
        vistos = set()
        for p in l:
            for id_ in p.get("machos") or []:
                if id_ in vistos:
                    continue
                vistos.add(id_)
                dias, hs = _sequencia(cam, id_, dia)
                if dias >= 2:
                    perto = f", sempre perto das {hora_txt(sum(hs) / len(hs))}" if len(hs) >= 2 and max(hs) - min(hs) <= 1.5 else ""
                    frases.append(f"O mesmo macho maduro voltou: {dias}º dia seguido{perto}.")
    for (de, ate), l in pulos.items():
        nomes = {}
        for p in l:
            k = nome_especie(p.get("especie")) or "Animal"
            nomes[k] = max(nomes.get(k, 0), p.get("n") or 1)
        frases.append(f"Enquanto o tempo passava ({hora_txt(de)} às {hora_txt(ate)}): "
                      + ", ".join(k + (f" ({n})" if n > 1 else "") for k, n in sorted(nomes.items(), key=lambda x: -x[1])) + ".")
    return " ".join(frases[:8])


class Cameras:
    # ------------------------------------------------------------ dados
    def cam_dados(self):
        d = self.dados.setdefault("cameras_trilha", {})
        d.setdefault("estoque", {"simples": 0, "sinal": 0})
        d.setdefault("mapas", {})
        return d

    def cam_lista(self, nivel=None, todas=False):
        l = self.cam_dados()["mapas"].get(nivel or self.nivel() or "") or []
        return l if todas else [c for c in l if not c.get("tirada")]

    def _cam(self, id_, todas=True):
        for nv, l in self.cam_dados()["mapas"].items():
            for c in l:
                if c["id"] == id_ and (todas or not c.get("tirada")):
                    return c, nv
        return None, None

    def cam_pasta(self):
        base = getattr(self, "PASTA_CARREIRA", None) or os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base, "cameras")

    def cam_fotos_dia(self):
        try:
            return max(FOTOS_DIA_LIM[0], min(FOTOS_DIA_LIM[1], int(self.cfg.get("cameras_fotos_dia") or FOTOS_DIA)))
        except (TypeError, ValueError):
            return FOTOS_DIA

    def cam_ligada(self):
        return self.cfg.get("cameras_ligadas", True) is not False

    def _cam_dist(self, cam):
        p = (self.estado or {}).get("pos") or {}
        return _d(p["x"], p["y"], cam["x"], cam["y"]) if self.em_reserva() and p.get("x") is not None else None

    # ------------------------------------------------------------ o que o mod lê
    def escrever_cameras_jogo(self):
        nivel = self.nivel()
        if not self.cfg.get("pasta_mod") or not nivel:
            return
        cams = self.cam_lista() if self.em_reserva() and self.cam_ligada() else []
        if not cams and getattr(self, "_cam_jogo", None) is None and not os.path.isfile(self.caminho("cameras_jogo.txt")):
            return                                         # nunca usou: não cria nada na pasta do mod
        linhas = []
        for c in cams:
            sub = " ".join(str(c.get("nome") or "Câmera").split())
            texto = "Ver as fotos" if c["tipo"] == "sinal" else "Recolher as fotos"
            linhas.append("\t".join([c["id"], f"{c['x']:.1f}", f"{c['y']:.1f}", f"{c['z']:.1f}", f"{c['yaw']:.1f}", f"{c.get('pitch') or 0:.1f}",
                                     c.get("apoio") or "estaca", f"{c.get('chao') if c.get('chao') is not None else c['z'] - 110:.1f}", texto, sub]))
        corpo = "".join(l + "\n" for l in linhas)
        texto = f"#versao {hashlib.md5((nivel + corpo).encode('utf-8')).hexdigest()[:10]} {nivel}\n{corpo}"
        if texto == getattr(self, "_cam_jogo", None):
            return
        arq = self.caminho("cameras_jogo.txt")
        with open(arq + ".tmp", "w", encoding="utf-8", newline="") as f:
            f.write(texto)
        os.replace(arq + ".tmp", arq)
        self._cam_jogo = texto

    # ------------------------------------------------------------ ações (botões do app e teclas)
    def acao_camera(self, corpo):
        a = corpo.get("acao")
        fn = {"comprar": self._cam_comprar, "por": self._cam_por, "tirar": self._cam_tirar, "girar": self._cam_girar,
              "nome": self._cam_nome, "favorita": self._cam_favorita, "apagar_foto": self._cam_apagar_foto,
              "recolher": self._cam_recolher_botao, "vistas": self._cam_vistas, "preferida": self._cam_preferida}.get(a)
        if not fn:
            return {"ok": False, "erro": "Ação inválida."}
        r = fn(corpo)
        if r.get("ok"):
            self.salvar_pendente = True
            r.setdefault("cameras", self.cameras_tela())
        return r

    def _cam_comprar(self, corpo):
        tipo = corpo.get("tipo")
        if tipo not in TIPOS:
            return {"ok": False, "erro": "Câmera desconhecida."}
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        preco = TIPOS[tipo]["preco"]
        if (((self.estado or {}).get("moedas") or {}).get("Currency.Credits") or 0) < preco:
            return {"ok": False, "erro": "Créditos insuficientes."}
        ref = "cam" + uuid.uuid4().hex[:8]
        if not self.enviar_comando([f"cobrar {preco} {ref}"]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        self.cam_dados().setdefault("comprando", []).append({"ref": ref, "tipo": tipo, "ts": time.time()})
        return {"ok": True, "ref": ref}

    def cam_compra(self, ev):
        """O jogo respondeu à cobrança: a câmera entra no estoque."""
        d = self.cam_dados()
        c = next((c for c in d.get("comprando") or [] if c["ref"] == ev.get("ref")), None)
        if not c:
            return
        d["comprando"].remove(c)
        if ev.get("ok"):
            d["estoque"][c["tipo"]] = d["estoque"].get(c["tipo"], 0) + 1
        else:
            self.aviso_app = {"texto": "A câmera não foi comprada: créditos insuficientes.", "ts": time.time()}
        self.salvar_pendente = True

    def _cam_preferida(self, corpo):
        d = self.cam_dados()
        if corpo.get("tipo") in TIPOS:
            d["f5_tipo"] = corpo["tipo"]
        if corpo.get("altura") in ALTURAS:
            d["f5_altura"] = corpo["altura"]
        return {"ok": True}

    def _cam_por(self, corpo):
        """Botão do app ou F5: pede ao mod o lugar (tronco perto ou estaca). Quem cria a câmera é cam_lugar()."""
        d = self.cam_dados()
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        if not self.cam_ligada():
            return {"ok": False, "erro": "As câmeras estão desligadas em Ajustes."}
        est = d["estoque"]
        tipo = corpo.get("tipo") or d.get("f5_tipo") or "simples"
        if not est.get(tipo) and not corpo.get("tipo"):
            tipo = next((t for t in ("simples", "sinal") if est.get(t)), tipo)
        if not est.get(tipo):
            return {"ok": False, "erro": "Você não tem câmera guardada. Compre na Loja do Earl, no app."}
        if len(self.cam_lista()) >= MAX_POR_MAPA:
            return {"ok": False, "erro": f"Já são {MAX_POR_MAPA} câmeras nesta reserva. Tire uma primeiro."}
        return self._cam_pedir_lugar({"tipo": tipo, "altura": corpo.get("altura") or d.get("f5_altura") or "normal"})

    def _cam_girar(self, corpo):
        cam, nv = self._cam(corpo.get("id"), todas=False)
        if not cam or nv != self.nivel():
            return {"ok": False, "erro": "Esta câmera não está nesta reserva."}
        dist = self._cam_dist(cam)
        if dist is None or dist > MEXER_M:
            return {"ok": False, "erro": "No jogo, fique na frente da câmera, onde quer fotografar, olhe para ela e tente de novo."}
        return self._cam_pedir_lugar({"tipo": cam["tipo"], "altura": corpo.get("altura") or cam.get("altura") or "normal", "id": cam["id"]})

    def _cam_pedir_lugar(self, p):
        if (self.estado or {}).get("chao") is False:
            return {"ok": False, "erro": "Fique parado no chão para pôr a câmera."}
        ref = uuid.uuid4().hex[:8]
        if not self.enviar_comando([f"camera_por {ref} {ALTURAS.get(p['altura'], 110)}"]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        self._cam_pondo = dict(p, ref=ref, ts=time.time())
        return {"ok": True}

    def cam_lugar(self, ev):
        """O mod achou (ou não) o lugar."""
        p = getattr(self, "_cam_pondo", None)
        if not p or p["ref"] != ev.get("ref"):
            return
        self._cam_pondo = None
        if not ev.get("ok"):
            return self._cam_diz(ev.get("erro") or "Não deu para pôr a câmera aqui.", erro=True)
        d, nv = self.cam_dados(), self.nivel()
        lista = d["mapas"].setdefault(nv, [])
        cam = next((c for c in lista if c["id"] == p.get("id")), None)
        if cam is None:
            perto = next((c for c in self.cam_lista() if _d(c["x"], c["y"], ev["x"], ev["y"]) < 4), None)
            if perto:
                return self._cam_diz(f"Já existe uma câmera aqui ({perto['nome']}). Escolha outra árvore.", erro=True)
            if not d["estoque"].get(p["tipo"]):
                return self._cam_diz("Você não tem câmera guardada.", erro=True)
            d["estoque"][p["tipo"]] -= 1
            cam = {"id": uuid.uuid4().hex[:6], "tipo": p["tipo"], "nome": self._cam_nome_livre(), "ts": time.time(),
                   "dia": self.dados.get("dia_jogo") or 0, "fotos": [], "passagens": [], "relatorios": [], "vistas": 0}
            lista.append(cam)
        cam.update({k: ev.get(k) for k in ("x", "y", "z", "yaw", "pitch", "apoio", "chao")}, altura=p["altura"])
        self.salvar_pendente = True
        self.escrever_cameras_jogo()
        onde = "no tronco" if cam["apoio"] == "arvore" else "numa estaca"
        so = self._cam_so_pequenos(cam)
        self._cam_diz(f"{cam['nome']} {onde}, virada para você. A foto de teste aparece no app em instantes."
                      + (f" Aqui só há zona de {' e '.join(so[:2])}: eles só saem na foto com você por perto." if so else ""), sub=cam["nome"])
        self.cam_pedir_foto(cam, teste=True, atraso=4)

    def _cam_nome_livre(self):
        nums = {int(m.group(1)) for c in self.cam_lista() for m in [re.fullmatch(r"Câmera (\d+)", str(c.get("nome") or ""))] if m}
        return f"Câmera {next(n for n in range(1, 99) if n not in nums)}"

    def _cam_diz(self, texto, erro=False, sub=None):
        self._cam_aviso = {"ts": time.time(), "texto": texto, "erro": bool(erro)}
        self.avisar(texto, titulo="Câmera de trilha", sub=sub or ("Não deu" if erro else ""), tipo="cameras")

    def _cam_tirar(self, corpo, na_mao=False):
        cam, nv = self._cam(corpo.get("id"), todas=False)
        if not cam or nv != self.nivel():
            return {"ok": False, "erro": "Esta câmera não está nesta reserva."}
        dist = self._cam_dist(cam)
        if not na_mao and (dist is None or dist > MEXER_M):
            return {"ok": False, "erro": "Vá até a câmera no jogo para tirá-la."}
        self._cam_recolher(cam)
        d = self.cam_dados()
        d["estoque"][cam["tipo"]] = d["estoque"].get(cam["tipo"], 0) + 1
        cam["tirada"] = self.dados.get("dia_jogo") or 0
        if not cam.get("fotos") and not cam.get("relatorios"):
            d["mapas"][nv].remove(cam)
        self.salvar_pendente = True
        self.escrever_cameras_jogo()
        self._cam_diz(f"{cam['nome']} guardada. Ela voltou para o estoque" + (" e as fotos ficaram no app." if cam.get("fotos") else "."), sub=cam["nome"])
        return {"ok": True}

    def _cam_nome(self, corpo):
        cam, _ = self._cam(corpo.get("id"))
        nome = " ".join(str(corpo.get("nome") or "").split())[:24]
        if not cam or not nome:
            return {"ok": False, "erro": "Escreva um nome."}
        cam["nome"] = nome
        return {"ok": True}

    def _cam_foto(self, corpo):
        cam, _ = self._cam(corpo.get("id"))
        return cam, next((f for f in (cam or {}).get("fotos") or [] if f["arq"] == corpo.get("arq")), None)

    def _cam_favorita(self, corpo):
        _, f = self._cam_foto(corpo)
        if not f:
            return {"ok": False, "erro": "Foto não encontrada."}
        f["fav"] = not f.get("fav")
        return {"ok": True}

    def _cam_apagar_foto(self, corpo):
        cam, f = self._cam_foto(corpo)
        if not f:
            return {"ok": False, "erro": "Foto não encontrada."}
        cam["fotos"].remove(f)
        self._cam_apaga_arquivo(f["arq"])
        return {"ok": True}

    def _cam_apaga_arquivo(self, arq):
        if arq and re.fullmatch(r"[\w]+\.jpg", arq):
            try:
                os.remove(os.path.join(self.cam_pasta(), arq))
            except OSError:
                pass

    def _cam_vistas(self, corpo):
        """A tela mostrou as fotos: zera o número de novas."""
        for l in self.cam_dados()["mapas"].values():
            for c in l:
                if corpo.get("id") in (None, c["id"]):
                    for f in c.get("fotos") or []:
                        if self._cam_visivel(c, f):
                            f.pop("nova", None)
        return {"ok": True}

    # ------------------------------------------------------------ recolher e a tecla E
    @staticmethod
    def _cam_visivel(cam, f):
        return cam["tipo"] == "sinal" or bool(f.get("colhida"))

    def _cam_recolher(self, cam):
        """Simples: as fotos e os relatórios passam para o app. Devolve quantas fotos vieram."""
        novas = [f for f in cam.get("fotos") or [] if not f.get("colhida")]
        for f in novas:
            f["colhida"] = True
        for r in cam.get("relatorios") or []:
            r["colhido"] = True
        cam["colhida_em"] = {"dia": self.dados.get("dia_jogo") or 0, "hora": (self.estado or {}).get("hora")}
        self.salvar_pendente = True
        return len(novas)

    def _cam_recolher_botao(self, corpo):
        cam, nv = self._cam(corpo.get("id"), todas=False)
        dist = self._cam_dist(cam) if cam and nv == self.nivel() else None
        if dist is None or dist > MEXER_M:
            return {"ok": False, "erro": "Vá até a câmera no jogo para recolher as fotos."}
        return {"ok": True, "novas": self._cam_recolher(cam)}

    def cam_tecla(self, ev):
        """E na câmera (fotos) ou E segurado (tirar)."""
        cam, _ = self._cam(ev.get("camera"), todas=False)
        if not cam:
            return
        if ev.get("acao") == "tirar":
            self._cam_tirar({"id": cam["id"]}, na_mao=True)
            return
        # 23/12 (teste no jogo): a foto de teste não aparece no card, então também não conta como "foto nova" nele
        novas = self._cam_recolher(cam) if cam["tipo"] == "simples" else sum(1 for f in cam["fotos"] if f.get("nova") and not f.get("teste"))
        self._cam_abrir = {"id": cam["id"], "ts": time.time()}         # o app do PC e o celular abrem nesta câmera
        if time.time() - getattr(self, "_cam_card_em", 0) < 10:
            return
        self._cam_card_em = time.time()
        fs = [f for f in cam["fotos"] if not f.get("teste")][-4:][::-1]
        linhas = []
        if novas:
            linhas.append(f"{novas} {'foto nova' if novas == 1 else 'fotos novas'}.")
        rel = [r for r in cam.get("relatorios") or []][-1:]
        hoje = [p for p in cam["passagens"] if p.get("dia") == (self.dados.get("dia_jogo") or 0)]
        if hoje:
            linhas.append("Hoje: " + texto_relatorio(cam, self.dados.get("dia_jogo") or 0))
        elif rel:
            linhas.append(f"Dia {dia_reserva.dia(rel[0]['dia'])}: {rel[0]['texto']}")
        if not fs and not linhas:
            linhas = ["Ainda não passou ninguém por aqui."]
        ok = False
        try:
            ok = self.cards_meio_por([("camera", {"nome": cam["nome"], "linhas": linhas, "pe": "TODAS AS FOTOS ESTÃO NO APP, EM ANIMAIS › CÂMERAS",
                                                  "fotos": [{"caminho": os.path.join(self.cam_pasta(), f["arq"])} for f in fs]})], tempos=[12], ordem=2)
        except Exception as e:
            print("card da câmera:", repr(e))
        if not ok:
            self.avisar(" ".join(linhas), titulo=cam["nome"], sub="Câmera de trilha", tipo="cameras")

    # ------------------------------------------------------------ pedir e receber a foto
    def cam_pedir_foto(self, cam, alvos=(), teste=False, atraso=0, motivo=None, passagem=None, espera=60):
        self.__dict__.setdefault("_cam_fila", []).append({"cam": cam["id"], "alvos": list(alvos), "teste": teste, "motivo": motivo,
                                                         "passagem": passagem, "espera": espera, "em": time.time() + atraso, "criado": time.time()})

    @staticmethod
    def _cam_de_novo(pas, contou=True):
        """A foto desta passagem não saiu: libera outra tentativa. contou=False: nem chegou a tentar."""
        if pas is None or pas.get("foto"):
            return
        if contou:
            pas["tent"] = pas.get("tent", 0) + 1
        pas["pediu"] = False
        pas["nao_antes"] = time.time() + (REPETE_S[min(pas.get("tent", 1), len(REPETE_S)) - 1] if contou else 15)

    def _cam_cuidar_fila(self, agora):
        t = getattr(self, "_cam_trab", None)
        if t and agora - t["enviado"] > FOTO_DESISTE_S:
            self._cam_de_novo(t.get("passagem"))
            self._cam_trab = t = None                  # o jogo fechou no meio
        fila = self.__dict__.setdefault("_cam_fila", [])
        for f in [f for f in fila if agora - f["criado"] >= (120 if f["teste"] else 60)]:      # bicho que passou há mais de 1 min já foi
            fila.remove(f)
            self._cam_de_novo(f["passagem"], contou=False)
        if t or not fila:
            return
        prontos = [f for f in fila if agora >= f["em"]]
        if not prontos:
            return
        f = max(prontos, key=lambda f: (bool(f["teste"]), bool(f["motivo"])))
        fila.remove(f)
        cam, nv = self._cam(f["cam"], todas=False)
        if not cam or nv != self.nivel():
            return
        os.makedirs(self.caminho("cameras"), exist_ok=True)
        ref = f"{cam['id']}_{int(agora)}"
        quem = "teste" if f["teste"] else (",".join(str(i) for i in f["alvos"][:40]) or "todos")
        isca = None if f["teste"] else self._cam_isca(cam)            # 31/12: o mod leva quem está no comedouro para a frente da câmera
        if isca:
            quem += " " + " ".join(f"{v:.1f}" for v in isca)
        if self.enviar_comando([f"camera_foto {ref} {cam['x']:.1f} {cam['y']:.1f} {cam['z']:.1f} {cam['yaw']:.1f} {cam.get('pitch') or 0:.1f} {f['espera']} {quem}"]):
            self._cam_trab = dict(f, ref=ref, enviado=agora)
        else:
            self._cam_de_novo(f["passagem"], contou=False)

    def cam_foto_evento(self, ev):
        t = getattr(self, "_cam_trab", None)
        if not t or t["ref"] != ev.get("ref"):
            return
        self._cam_trab = None
        cam, _ = self._cam(t["cam"])
        pas = t.get("passagem")
        vistos = [b for b in ev["vistos"] if isinstance(b, dict)] if isinstance(ev.get("vistos"), list) else None
        if vistos is None:                 # mod de antes de 29/12: só a distância
            passou = ev.get("perto_m") is not None and ev["perto_m"] <= PERTO_M
        else:                              # 29/12: 17 patos atrás da Câmera 6 viraram "passagem": só conta quem esteve na frente
            passou = any(b.get("esperado") and b.get("porque") in ("altura", "tapado", "na_foto") for b in vistos)
        if pas is not None and (ev.get("ok") or passou):
            pas["passou"] = True
            pas.setdefault("frente", set()).update(str(b.get("id")) for b in (vistos or []) + (ev.get("bichos") if isinstance(ev.get("bichos"), list) else [])
                                                   if isinstance(b, dict) and b.get("porque", "na_foto") in ("altura", "tapado", "na_foto"))
        if pas is not None and vistos is not None and not ev.get("ok"):
            esp = [b for b in vistos if b.get("esperado")]
            if esp and all(b.get("porque") == "fora" for b in esp):
                pas["so_aqui"] = True       # ficaram ao lado ou atrás: tentar de novo só com alguém já na frente
                if cam:                     # e pelo resto do dia, para a espécie (16 patos no lago atrás da Câmera 6: 90 s perdidos a cada vez)
                    cam["so_frente"] = {"yaw": cam["yaw"], "dia": self.dados.get("dia_jogo") or 0,
                                        "especies": sorted({b.get("especie") for b in esp if b.get("especie")} | set(self._cam_so_frente(cam)))}
        if not ev.get("ok"):
            # "calmo" (o jogo carregando) e "ocupada" não chegaram a olhar o lugar
            self._cam_de_novo(pas, contou=ev.get("motivo") not in ("calmo", "ocupada", "jogo"))
        if not cam:
            return
        cam["ultima_tentativa"] = {"ts": time.time(), "ok": bool(ev.get("ok")), "motivo": ev.get("motivo"), "s": ev.get("segundos")}
        reg = None
        if vistos is not None and not t["teste"]:
            alvos = {str(i) for i in t["alvos"]}
            reg = {"ts": time.time(), "dia": self.dados.get("dia_jogo") or 0, "hora": (self.estado or {}).get("hora"), "ok": bool(ev.get("ok")),
                   "motivo": ev.get("motivo"), "s": ev.get("segundos"), "em_volta": ev.get("em_volta"),
                   "nao_nasceram": len(alvos - {str(b.get("id")) for b in vistos}) if ev.get("motivo") == "quadro" and (ev.get("em_volta") or 0) <= len(vistos) else 0,
                   "bichos": [{k: b.get(k) for k in ("id", "especie", "esperado", "porque", "dist", "lado")} for b in vistos]}
            cam.setdefault("registros", []).append(reg)
            del cam["registros"][:-REGISTROS]
            self.salvar_pendente = True
            print(f"câmera {cam['nome']}, registro: {'foto' if reg['ok'] else 'sem foto'}. {texto_tentativa(reg)}")
        if not ev.get("ok"):
            print(f"{time.strftime('%H:%M:%S')} câmera {cam['nome']}: sem foto ({ev.get('motivo')}, bicho a {ev.get('perto_m')} m, "
                  f"{ev.get('achados')} de {len(t['alvos'])} esperados no lugar, {ev.get('segundos')} s, tentativa {(pas or {}).get('tent', 0)})")
            if t["teste"]:
                self._cam_aviso = {"ts": time.time(), "texto": "A foto de teste não saiu. A câmera está no lugar e funciona mesmo assim.", "erro": True}
            return
        origem = os.path.basename(str(ev.get("arquivo") or ""))
        cor = os.path.join(self.caminho("cameras"), origem)
        dia, hora = self.dados.get("dia_jogo") or 0, ev.get("hora") if ev.get("hora") is not None else (self.estado or {}).get("hora")
        arq = f"{cam['id']}_{int(time.time() * 10)}.jpg"
        os.makedirs(self.cam_pasta(), exist_ok=True)
        try:
            ir_usada = tratar_foto(cor, os.path.join(self.cam_pasta(), arq), str(cam["nome"]).upper(), f"DIA {dia_reserva.dia(dia)}   {hora_txt(hora)}",
                                   next((b for b in ev.get("bichos") or [] if isinstance(b, dict)), None) if isinstance(ev.get("bichos"), list) else None)
        except Exception as e:
            print("foto da câmera:", repr(e))
            return
        finally:
            for a in (cor, cor[:-4] + "_flash.png", cor[:-4] + "_fraco.png", cor[:-4] + "_ir.png"):
                try:
                    os.remove(a)
                except OSError:
                    pass
        bichos = ev.get("bichos") if isinstance(ev.get("bichos"), list) else []
        foto = {"arq": arq, "ts": time.time(), "dia": dia, "hora": hora, "ir": ir_usada, "nova": True}
        if t["teste"]:
            foto["teste"] = True
            foto["colhida"] = True                 # a foto de teste ele vê na hora, nas duas câmeras
            for v in [f for f in cam["fotos"] if f.get("teste")]:
                cam["fotos"].remove(v)
                self._cam_apaga_arquivo(v["arq"])
        else:
            foto.update(self._cam_quem([str(b.get("id")) for b in bichos], bichos), motivo=t.get("motivo"))
            z = self._cam_zona(cam, foto.get("especie"))
            foto.update(quem=self._cam_ficha([str(b.get("id")) for b in bichos], bichos),
                        zona={"tipo": z.get("tipo"), "especie": z.get("especie"), "dist": z["dist"]} if z else None)
            if pas is not None:
                pas["foto"] = arq
                self._cam_anotar(cam, pas)
        cam["fotos"].append(foto)
        self._cam_limpar(cam)
        self.salvar_pendente = True
        if not t["teste"] and t.get("motivo") and cam["tipo"] == "sinal" and self.cfg.get("cameras_avisos", True) is not False:
            self._cam_avisar_importante(cam, foto, t["motivo"])

    def _cam_quem(self, ids, bichos=()):
        """Espécie, quantos e o destaque da foto (pelo censo)."""
        animais = (self.pop_aqui() or {}).get("animais") or {}
        por = {}
        for i in ids:
            esp = _info(animais, i).get("especie") or next((b.get("especie") for b in bichos if str(b.get("id")) == i), None)
            if esp:
                por.setdefault(esp, []).append(i)
        if not por:
            return {"especie": None, "n": len(ids), "ids": ids[:12]}
        esp = max(por, key=lambda e: len(por[e]))
        return {"especie": esp, "n": len(ids), "ids": ids[:12], "machos": self._cam_machos(ids)}

    def _cam_ficha(self, ids, bichos=()):
        """[{"id","especie","sexo","idade"}] de cada animal da foto; a idade é uma faixa larga, de propósito."""
        pop = self.pop_aqui() or {}
        animais, r = pop.get("animais") or {}, []
        perto = self.__dict__.get("_cam_viv") or {}
        maior = populacao._maiores(pop) if animais else {}
        for i in ids[:12]:
            c, v = _info(animais, i), _info(perto, i)
            esp = c.get("especie") or v.get("especie") or next((b.get("especie") for b in bichos if str(b.get("id")) == i), None)
            dias, fx = c.get("idade_dias") or v.get("idade_dias"), v.get("faixa_idade")
            k = populacao.classe_idx(dias, esp, maior.get(esp), fx) if dias is not None or fx is not None else None
            sexo = c.get("sexo") if c.get("sexo") is not None else v.get("sexo")
            r.append({"id": i, "especie": esp, "sexo": sexo if sexo in (0, 1) else None, "idade": IDADE_APROX[k] if isinstance(k, int) and 0 <= k < 6 else None})
        return r

    def _cam_zona(self, cam, especie=None):
        """A zona que a câmera vigia: a mais perto dela, de preferência da espécie, a até ZONA_FOTO_M. None se não há."""
        try:
            zonas = self.zonas_ro() or []
        except Exception:
            return None
        guarda = self.__dict__.setdefault("_cam_zonas", {})
        chave = (id(zonas), len(zonas), cam["x"], cam["y"])
        g = guarda.get(cam["id"])
        if not g or g[0] != chave:
            l = sorted(((_d(cam["x"], cam["y"], z["x"], z["y"]), n, z) for n, z in enumerate(zonas)
                        if isinstance(z.get("x"), (int, float)) and abs(z["x"] - cam["x"]) <= ZONA_FOTO_M * 100 and abs(z["y"] - cam["y"]) <= ZONA_FOTO_M * 100))
            g = guarda[cam["id"]] = (chave, [(d, z) for d, _, z in l if d <= ZONA_FOTO_M])
        l = [x for x in g[1] if x[1].get("especie") == especie] or g[1]
        return dict(l[0][1], dist=round(l[0][0])) if l else None

    def _cam_estadias(self, agora, cams, todos, animais):
        """Registro interno: quem está na zona de cada câmera e desde quando, de qualquer espécie e com ou sem foto. As fotos
        recebem daqui o tempo que o animal ficou."""
        est = self.__dict__.setdefault("_cam_est", {})
        if agora - getattr(self, "_cam_est_ult", 0) > 30:       # o app abriu, ou ficou um tempo sem olhar
            self._cam_est_desde = agora
        if todos:
            self._cam_est_ult = agora
        hora = (self.estado or {}).get("hora") if agora - self._cam_est_desde >= 60 else None
        for cam in cams:
            vx, vy = vista(cam)
            for id_, b, vivo in todos:
                if abs(b["x"] - vx) > 11000 or abs(b["y"] - vy) > 11000:
                    continue
                esp = _info(animais, id_).get("especie") or b.get("especie")
                if not esp:
                    continue
                z = self._cam_zona(cam, esp)
                if _d(b["x"], b["y"], vx, vy) > ESTADIA_M and not (z and _d(b["x"], b["y"], z["x"], z["y"]) <= ESTADIA_M):
                    continue
                e = est.setdefault((cam["id"], str(id_)), {"ini": agora, "hora": hora, "dia": self.dados.get("dia_jogo") or 0, "especie": esp})
                e["ult"] = agora
        por_id = {c["id"]: c for c in cams}
        for (cid, id_), e in list(est.items()):
            cam, foi = por_id.get(cid), agora - e["ult"] >= ESTADIA_FIM_S
            if cam is None:
                del est[(cid, id_)]
                continue
            s = round(e["ult"] - e["ini"])
            for f in cam["fotos"][-12:]:
                # a foto é do primeiro da lista (o mais bem enquadrado): o tempo é o dele
                if not f.get("teste") and (f.get("ids") or [None])[0] == id_ and e["ini"] - 90 <= f["ts"] <= e["ult"] + ESTADIA_FIM_S:
                    if foi or s - (f.get("ficou_s") or 0) >= 60 or "ficou_s" not in f:
                        f.update(ficou_s=s, chegou_h=e["hora"], no_lugar=not foi)
                        self.salvar_depois = True
            if foi:
                del est[(cid, id_)]
                if s >= 5:
                    cam.setdefault("estadias", []).append({"ts": e["ini"], "dia": e["dia"], "hora": e["hora"], "id": id_, "especie": e["especie"], "s": s})
                    del cam["estadias"][:-ESTADIAS]
                    self.salvar_depois = True

    def _cam_foto_agora(self, cam, f, aqui):
        """A foto com o tempo de agora, se o animal continua no lugar; app reaberto ou outra reserva: não diz que ele está lá."""
        e = getattr(self, "_cam_est", {}).get((cam["id"], (f.get("ids") or [None])[0])) if aqui and f.get("no_lugar") else None
        return dict(f, no_lugar=bool(e), **({"ficou_s": e["ult"] - e["ini"]} if e else {}))

    def _cam_machos(self, ids):
        pop = self.pop_aqui() or {}
        animais, maior = pop.get("animais") or {}, self.__dict__.setdefault("_cam_maior", {})
        chave = (id(animais), len(animais))
        if maior.get("chave") != chave:
            m = {}
            for a in animais.values():
                m[a.get("especie")] = max(m.get(a.get("especie"), 0), a.get("idade_dias") or 0)
            maior.update(chave=chave, v=m)
        inf = {i: _info(animais, i) for i in ids}
        r = [i for i in ids if inf[i].get("sexo") == 0
             and populacao.faixa(inf[i].get("idade_dias"), maior["v"].get(inf[i].get("especie"))) != "jovem"]
        return sorted(r, key=lambda i: -(inf[i].get("potencial") or 0))[:3]

    MOTIVOS = {"alvo": "O alvo da sua missão passou", "marcado": "O animal que você marcou passou", "pedido": "Um predador que um contrato pede passou",
               "nova": "Espécie nova nesta câmera"}

    def _cam_avisar_importante(self, cam, foto, motivo):
        if motivo not in self.MOTIVOS:
            return
        nome = nome_especie(foto.get("especie")) or "Animal"
        texto = f"{self.MOTIVOS[motivo]}: {nome}, às {hora_txt(foto.get('hora'))}. A foto está no app."
        self.avisar(texto, titulo=cam["nome"], sub=nome, tipo="cameras", falar=self.cfg.get("cameras_voz") is True)

    # ------------------------------------------------------------ quem importa
    def _cam_motivo(self, cam, ids, especie):
        """Por que esta passagem merece as fotos guardadas (None = foto comum)."""
        marcados = self.dados.get("marcados") or {}
        if any(self.alvo_de_missao(i) for i in ids):
            return "alvo"
        if any(i in marcados for i in ids):
            return "marcado"
        g = grupo_de(especie)[0]
        if g in PREDADORES:
            for m in self.dados.get("missoes") or []:
                c = m.get("cond") or {}
                if m.get("status") == "ativa" and (m.get("grupo") == g or c.get("especie") == especie or (c.get("predador") and not m.get("grupo"))):
                    return "pedido"
        if especie not in (cam.get("especies") or []):
            return "nova"
        return "predador" if g in PREDADORES else None

    def _cam_cabe(self, cam, motivo):
        """Ainda há foto para hoje? As 2 últimas do dia ficam para o que importa."""
        dia = self.dados.get("dia_jogo") or 0
        hoje = sum(1 for f in cam["fotos"] if f.get("dia") == dia and not f.get("teste"))
        return hoje < self.cam_fotos_dia() - (0 if motivo else RESERVADAS)

    # ------------------------------------------------------------ o ciclo
    def cuidar_cameras(self):
        agora = time.time()
        if agora - getattr(self, "_cam_visto", 0) < 1:
            return
        self._cam_visto = agora
        d = self.dados.get("cameras_trilha")
        if not d:
            return
        for c in list(d.get("comprando") or []):
            if agora - c["ts"] > 120:                      # o jogo fechou antes de cobrar
                d["comprando"].remove(c)
        p = getattr(self, "_cam_pondo", None)
        if p and agora - p["ts"] > 20:
            self._cam_pondo = None
        pulo = self._cam_ver_pulo(agora)
        self._cam_virar_dia()
        self.escrever_cameras_jogo()
        if not self.em_reserva() or not self.cam_ligada():
            return
        if pulo:
            # quem estava na frente antes do pulo já foi: a próxima vez é outra passagem
            self.__dict__.setdefault("_cam_abertas", {}).clear()
            for f in (f for c in self.cam_lista() for f in c["fotos"][-12:] if f.get("no_lugar")):
                f["no_lugar"] = False
            self.__dict__.setdefault("_cam_est", {}).clear()
            self._cam_est_ult = 0
            self._cam_fila = [f for f in self.__dict__.get("_cam_fila") or [] if f["teste"]]
        self._cam_passagens(agora)
        self._cam_ver_rastros(agora)
        if agora > getattr(self, "pausa_pos_ate", 0):       # logo depois de um teleporte o jogo está carregando
            self._cam_cuidar_fila(agora)

    def _cam_virar_dia(self):
        """Dia novo no jogo: fecha o relatório de ontem de cada câmera e apaga as fotos velhas."""
        d, dia = self.cam_dados(), self.dados.get("dia_jogo") or 0
        if d.get("dia") == dia:
            return
        ontem, d["dia"] = d.get("dia"), dia
        if ontem is None:
            return
        for nv, l in d["mapas"].items():
            for cam in list(l):
                if not cam.get("tirada") and nv == self.nivel() and cam.get("dia", 0) <= ontem:
                    cam["relatorios"].append({"dia": ontem, "texto": texto_relatorio(cam, ontem)})
                    del cam["relatorios"][:-60]
                cam["passagens"] = [p for p in cam["passagens"] if (p.get("dia") or 0) >= dia - 30][-600:]
                self._cam_limpar(cam)
                if cam.get("tirada") and not cam["fotos"] and dia - cam["tirada"] > GUARDA_DIAS:
                    l.remove(cam)
        self.salvar_pendente = True

    def _cam_limpar(self, cam):
        dia = self.dados.get("dia_jogo") or 0
        fora = [f for f in cam["fotos"] if not f.get("fav") and not f.get("teste") and dia - (f.get("dia") or 0) > GUARDA_DIAS]
        if cam["tipo"] == "simples":
            esperando = [f for f in cam["fotos"] if not f.get("colhida") and not f.get("fav") and f not in fora]
            fora += esperando[:max(0, len(esperando) - SIMPLES_MAX)]
        for f in fora:
            cam["fotos"].remove(f)
            self._cam_apaga_arquivo(f["arq"])

    def _cam_ver_pulo(self, agora):
        """O relógio do jogo andou de uma vez (passar o tempo)? Guarda de que hora a que hora, para olhar os rastros."""
        h, nv = (self.estado or {}).get("hora"), self.nivel()
        antes, self._cam_hora = getattr(self, "_cam_hora", None), (h, nv, agora)
        if not isinstance(h, (int, float)) or not self.em_reserva() or not antes or antes[1] != nv or not isinstance(antes[0], (int, float)):
            return False
        andou = (h - antes[0]) % 24
        if andou > 23.5 or andou < PULO_H or andou < (agora - antes[2]) / 900 * 1.5 + PULO_H:       # 1 h do jogo = 15 min
            return False
        p = getattr(self, "_cam_pulo", None)
        if p and agora - p["ts"] < 60:                        # a tela do tempo passando mostra horas do meio do caminho
            p.update(ts=agora, ate=h)
        else:
            self._cam_pulo = {"ts": agora, "de": antes[0], "ate": h, "nivel": nv, "antes": simulacao.rastros_antes(self, agora - 30)}
        return True

    def _cam_ver_rastros(self, agora):
        """Depois de passar o tempo: os pontos novos do rastro dizem quem cruzou a frente de cada câmera (sem hora e sem foto)."""
        p = getattr(self, "_cam_pulo", None)
        if not p or agora - p["ts"] < 30:                     # a simulação leva uns segundos para refazer os rastros
            return
        todos = simulacao.rastros(self, desde=p["ts"] + 10)
        if todos is None and agora - p["ts"] < 600:
            return
        self._cam_pulo = None
        if not todos or not p["antes"] or p["nivel"] != self.nivel():
            return                                             # sem o rastro de antes não dá para saber o que é novo
        animais = (self.pop_aqui() or {}).get("animais") or {}
        mortos = {str(a.get("id")) for a in self.dados.get("abates") or []}
        for cam in self.cam_lista():
            vx, vy = vista(cam)
            quem = {}
            for id_, pts in todos.items():
                info = _info(animais, id_)
                if not info or str(id_) in mortos or id_ not in p["antes"]:
                    continue
                velhos = set(p["antes"][id_])
                novos = []                                     # do mais novo para o mais velho, até encontrar o rastro de antes
                for q in pts:
                    novos.append(q)
                    if q in velhos:
                        break
                if len(novos) > 1 and dist_caminho(vx, vy, novos) <= PASSOU_M:
                    quem.setdefault((info.get("especie"), str(info.get("bando") if info.get("bando") is not None else id_)), []).append(str(id_))
            for (esp, _), ids in quem.items():
                cam["passagens"].append({"ts": p["ts"], "dia": self.dados.get("dia_jogo") or 0, "hora": None, "especie": esp, "n": len(ids),
                                         "machos": self._cam_machos(ids), "foto": None, "pulo": [p["de"], p["ate"]]})
                self.salvar_pendente = True

    def _cam_vivos(self, agora):
        """{id: {"x","y","especie","rumo"}}: os bichos perto do caçador, com a posição exata que o mod grava a cada poucos segundos."""
        cache = getattr(self, "cache", None)
        d = cache.json(self.caminho("animais.json"), None) if cache else None
        if not isinstance(d, dict) or agora - (d.get("ts") or 0) > VIVO_S:
            return {}
        ant, novo = self.__dict__.setdefault("_cam_viv", {}), {}
        for a in d.get("animais") or []:
            try:
                id_, x, y = int(a["id"]), float(a["x"]), float(a["y"])
            except (KeyError, TypeError, ValueError):
                continue
            if (not x and not y) or "Fly" in str(a.get("comp") or ""):
                continue
            v = ant.get(id_) or {"ax": x, "ay": y, "rumo": None, "em": agora}
            if _d(x, y, v["ax"], v["ay"]) >= 2:
                v.update(rumo=(x - v["ax"], y - v["ay"]), ax=x, ay=y, em=agora)
            elif agora - v["em"] > 10:
                v["rumo"] = None                               # parou
            v.update(x=x, y=y, especie=a.get("especie"), sexo=a.get("sexo"), idade_dias=a.get("idade_dias"), faixa_idade=a.get("faixa_idade"))
            novo[id_] = v
        self._cam_viv = novo
        return novo

    def _cam_isca(self, cam):
        """(x, y, z) do comedouro com isca que aparece nesta câmera, ou None."""
        for c in self.comedouros() if hasattr(self, "comedouros") and self.comedouro_ligado() else []:
            if (c.get("resta_h") or 0) > 0 and not c.get("pendente") and na_mira(cam, c["x"], c["y"], ISCA_VE_M, ISCA_ANGULO):
                return c["x"], c["y"], c.get("z") if isinstance(c.get("z"), (int, float)) else cam["z"]
        return None

    def _cam_so_frente(self, cam):
        """Espécies que hoje só andam ao lado ou atrás desta câmera (vale até ela ser virada)."""
        s = cam.get("so_frente") or {}
        return s.get("especies") or [] if s.get("dia") == (self.dados.get("dia_jogo") or 0) and s.get("yaw") == cam["yaw"] else []

    def _cam_anotar(self, cam, a):
        """Quem passou vai para o relatório na hora (28/12: esperava a passagem fechar, e se o dia virasse antes o relatório
        saía "Ninguém passou por aqui")."""
        # 29/12: conta só quem esteve na frente; o resto do bando, vindo ou ao lado, fazia "até 16 juntos" de um pato só
        ids = sorted(a.get("frente") or a["ids"])
        r = a.get("reg")
        if r is None:
            r = a["reg"] = {"ts": a["inicio"], "dia": a["dia"], "hora": a["hora"], "especie": a["especie"]}
            cam["passagens"].append(r)
        if r.get("n") != len(ids) or r.get("foto") != a["foto"]:
            r.update(n=len(ids), machos=self._cam_machos(ids), foto=a["foto"])
            self.salvar_pendente = True

    def _cam_passagens(self, agora):
        """Quem está passando na frente de cada câmera, pela simulação e, perto do caçador, pela posição exata."""
        cams = self.cam_lista()
        sim = simulacao.bichos(self) if cams else {}
        vivos = self._cam_vivos(agora) if cams else {}
        abertas = self.__dict__.setdefault("_cam_abertas", {})
        if sim or vivos:
            animais = (self.pop_aqui() or {}).get("animais") or {}
            mortos = {str(a.get("id")) for a in self.dados.get("abates") or []}
            todos = [(i, b, False) for i, b in sim.items() if i not in vivos and str(i) not in mortos]
            todos += [(i, b, True) for i, b in vivos.items() if str(i) not in mortos]
            self._cam_estadias(agora, cams, todos, animais)
            for cam in cams:
                vx, vy = vista(cam)
                so_frente, isca = self._cam_so_frente(cam), self._cam_isca(cam)
                perto = {}
                for id_, b, vivo in todos:
                    if abs(b["x"] - vx) > 20000 or abs(b["y"] - vy) > 20000:
                        continue
                    info = _info(animais, id_) or (b if vivo else {})
                    if not info.get("especie"):
                        continue
                    s = situacao_viva(cam, b) if vivo else situacao(cam, b, isca)
                    # ave e bicho pequeno não têm bando no censo: os da mesma espécie contam como uma passagem só
                    bando = info.get("bando") if info.get("bando") is not None else "perto" if vivo and not _info(animais, id_) else id_
                    k = (cam["id"], info["especie"], str(bando))
                    a = abertas.get(k)
                    if s == "vem" and vivo and ((a or {}).get("so_aqui") or info["especie"] in so_frente):
                        s = None
                    if not s and not a:
                        continue
                    q = perto.setdefault(k, {"ids": [], "frente": [], "cruzou": False, "aqui": False})
                    if not s:
                        continue
                    q["ids"].append(str(id_))
                    q["aqui"] = q["aqui"] or s == "aqui"
                    desde = (a or {}).get("inicio") or agora
                    if vivo and s == "aqui":
                        q["cruzou"] = True
                        q["frente"].append(str(id_))
                    elif vivo:
                        pass
                    elif b.get("mudou") and b["mudou"] >= desde - 5 and dist_caminho(vx, vy, (b.get("rastro") or [])[:2] or [(b["x"], b["y"])]) <= PASSOU_M:
                        q["cruzou"] = True
                        q["frente"].append(str(id_))
                for k, q in perto.items():
                    if not q["ids"]:
                        continue
                    a = abertas.get(k)
                    if a is None:
                        a = abertas[k] = {"inicio": agora, "ids": set(), "passou": False, "foto": None, "especie": k[1], "pediu": False,
                                          "hora": (self.estado or {}).get("hora"), "dia": self.dados.get("dia_jogo") or 0}
                    a["ult"] = agora
                    a["ids"].update(q["ids"])
                    a.setdefault("frente", set()).update(q["frente"])
                    a["passou"] = a["passou"] or q["cruzou"]
                    if not a["pediu"] and not a["foto"] and a.get("tent", 0) < TENTATIVAS and agora >= a.get("nao_antes", 0):
                        a["pediu"] = True
                        a["motivo"] = a.get("motivo") or self._cam_motivo(cam, q["ids"], k[1])
                        if self._cam_cabe(cam, a["motivo"]):
                            # ainda chegando: até 130 m a ~1,1 m/s são 2 min; o mod aceita esperar no máximo 90 s
                            self.cam_pedir_foto(cam, q["ids"], motivo=a["motivo"], passagem=a, espera=60 if q["aqui"] and not isca else 90)
        elif cams:
            self._cam_estadias(agora, cams, [], {})               # sem leitura: só fecha quem já foi
        for k, a in list(abertas.items()):
            cam, _ = self._cam(k[0])
            if cam and (a["passou"] or a["foto"]):
                self._cam_anotar(cam, a)
            # passagem encerrada
            if agora - a.get("ult", a["inicio"]) < PASSAGEM_FIM_S and any(c["id"] == k[0] for c in cams):
                continue
            t = getattr(self, "_cam_trab", None)
            if t and t.get("passagem") is a:
                continue
            del abertas[k]
            if cam and a.get("reg") and a["especie"] and a["especie"] not in cam.setdefault("especies", []):
                cam["especies"].append(a["especie"])
                self.salvar_pendente = True

    def _cam_so_pequenos(self, cam):
        """Nomes das espécies, quando tudo o que a câmera tem na mira são zonas de ave ou bicho pequeno (o jogo só os cria
        perto do caçador). None = há zona de bicho médio ou grande, ou nenhuma zona."""
        import missoes
        try:
            zonas = self.zonas_ro() or []
        except Exception:
            return None
        esp = {z.get("especie") for z in zonas if isinstance(z.get("x"), (int, float)) and na_mira(cam, z["x"], z["y"], ZONA_VE_M, ZONA_ANGULO)}
        esp.discard(None)
        if not esp or any(grupo_de(e)[0] not in missoes.PEQUENOS for e in esp):
            return None
        return sorted({nome_especie(e) or "animal" for e in esp})

    def cam_cobre(self, x, y, raio_m=250):
        """Há câmera com sinal a até raio_m deste ponto? (o aviso falado "de acordo com nossas câmeras")"""
        return self.cam_ligada() and any(c["tipo"] == "sinal" and _d(c["x"], c["y"], x, y) <= raio_m for c in self.cam_lista())

    # ------------------------------------------------------------ para a página
    def cameras_resumo(self):
        """Vai em todo /api/estado: o mapa e os números."""
        d = self.dados.get("cameras_trilha")
        base = {"max": MAX_POR_MAPA, "ligada": self.cam_ligada(), "estoque": (d or {}).get("estoque") or {"simples": 0, "sinal": 0},
                "aviso": getattr(self, "_cam_aviso", None), "abrir": getattr(self, "_cam_abrir", None), "lista": [], "novas": 0}
        if not d:
            return base
        for c in self.cam_lista() if self.em_reserva() else []:
            novas = sum(1 for f in c["fotos"] if f.get("nova") and self._cam_visivel(c, f))
            base["lista"].append({k: c.get(k) for k in ("id", "nome", "tipo", "x", "y", "yaw", "apoio")} | {"novas": novas})
        base["novas"] = sum(1 for l in d["mapas"].values() for c in l for f in c["fotos"] if f.get("nova") and self._cam_visivel(c, f))
        return base

    def cameras_tela(self):
        import extras
        d, dia = self.cam_dados(), self.dados.get("dia_jogo") or 0
        aqui = self.nivel() if self.em_reserva() else None
        mapas = []
        for nv, l in sorted(d["mapas"].items(), key=lambda x: x[0] != aqui):
            cams = []
            for c in l:
                vis = [f for f in c["fotos"] if self._cam_visivel(c, f)]
                rel = [r for r in c.get("relatorios") or [] if c["tipo"] == "sinal" or r.get("colhido")]
                dist = self._cam_dist(c) if nv == aqui and not c.get("tirada") else None
                hoje = [p for p in c["passagens"] if p.get("dia") == dia]
                so = self._cam_so_pequenos(c) if nv == aqui and not c.get("tirada") else None
                cams.append({k: c.get(k) for k in ("id", "nome", "tipo", "apoio", "altura", "tirada", "colhida_em", "dia")} | {
                    "tipo_nome": TIPOS[c["tipo"]]["curto"], "dist": round(dist) if dist is not None else None,
                    "pode_mexer": dist is not None and dist <= MEXER_M,
                    "so_pequenos": so,
                    "hoje": texto_relatorio(c, dia) if c["tipo"] == "sinal" and hoje else None,
                    "fotos_hoje": sum(1 for f in vis if f.get("dia") == dia and not f.get("teste")),
                    "fotos": [{"arq": f["arq"], "dia": f.get("dia"), "hora": hora_txt(f.get("hora")), "nome": "Foto de teste" if f.get("teste") else (nome_especie(f.get("especie")) or "Animal"),
                               "n": f.get("n"), "nova": bool(f.get("nova")), "fav": bool(f.get("fav")), "teste": bool(f.get("teste")),
                               "motivo": self.MOTIVOS.get(f.get("motivo") or ""), "macho": bool(f.get("machos")), "detalhes": detalhes_foto(self._cam_foto_agora(c, f, aqui == nv))} for f in reversed(vis)],
                    "registros": [{"dia": r["dia"], "hora": hora_txt(r.get("hora")), "ok": r["ok"], "texto": texto_tentativa(r)}
                                  for r in reversed(c.get("registros") or [])][:12] if c["tipo"] == "sinal" else [],
                    "relatorios": [{"dia": r["dia"], "texto": texto_relatorio(c, r["dia"]) if r["texto"] == NINGUEM else r["texto"]} for r in reversed(rel)][:15]})
            if cams:
                mapas.append({"nivel": nv, "nome": extras.nome_mapa(nv), "aqui": nv == aqui, "postas": sum(1 for c in l if not c.get("tirada")),
                              "cameras": sorted(cams, key=lambda c: (c["tirada"] is not None, c["nome"]))})
        return {"ok": True, "tipos": [dict(v, id=k, estoque=d["estoque"].get(k, 0)) for k, v in TIPOS.items()], "max": MAX_POR_MAPA, "dia": dia,
                "em_reserva": bool(aqui), "ligada": self.cam_ligada(), "por_dia": self.cam_fotos_dia(), "guarda": GUARDA_DIAS,
                "f5_tipo": d.get("f5_tipo") or "simples", "f5_altura": d.get("f5_altura") or "normal", "comprando": len(d.get("comprando") or []),
                "avisos": self.cfg.get("cameras_avisos", True) is not False, "voz": self.cfg.get("cameras_voz") is True, "mapas": mapas,
                "simulacao": bool(simulacao.bichos(self)) if aqui else None}
