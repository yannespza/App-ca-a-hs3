"""Mapa do app no GPS do jogo: desenha o fundo que o mod põe na tela do GPS.

O GPS do jogo usa o mesmo painel do mapa grande: uma imagem de fundo da reserva inteira, com os ícones
do jogo (você, cão, veículo, pegadas, vento) por cima. O app gera essa imagem de fundo no MESMO
enquadramento do mapa exportado do jogo (mapa_<reserva>.png), então tudo alinha 1:1 (testado em 30/11):
    px = (x / MUNDO + 0.5) * LADO,   py = (y / MUNDO + 0.5) * LADO

Camadas (opção B, escolhida pelo usuário): zonas descobertas de comer, beber e descansar
e os avistamentos recentes. Nada de rótulos longos: a tela do GPS é pequena.
"""
import os

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:      # sem Pillow: a função fica indisponível
    Image = None

import imagens

LADO = 4096
COR_ZONA = {"Eating": (79, 125, 42), "Drinking": (47, 111, 154), "Sleeping": (122, 90, 154)}
LETRA = {"Eating": "C", "Drinking": "B", "Sleeping": "D"}
COR_AVIST = (224, 138, 42)


def _fonte(tam):
    for nome in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(nome, tam)
        except Exception:
            continue
    return ImageFont.load_default()


def gerar(mapa_png, cache_dir, mundo, zonas, avistamentos, destino, lado=LADO):
    """Desenha o fundo do GPS e grava em `destino` (JPEG; o jogo importa JPEG e PNG). Devolve True se gravou."""
    if Image is None or not os.path.isfile(mapa_png) or not mundo:
        return False
    base = imagens.mapa_jpeg(mapa_png, cache_dir, lado=lado, qualidade=88)
    if not base:
        return False
    with Image.open(base) as b:
        im = b.convert("RGB")
    if im.width != lado:
        im = im.resize((lado, lado), Image.LANCZOS)

    def px(p):
        return (p["x"] / mundo + 0.5) * lado, (p["y"] / mundo + 0.5) * lado

    camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    m_por_px = mundo / 100.0 / lado
    # avistamentos recentes: pontos laranja (embaixo das zonas)
    for a in avistamentos:
        p = a.get("pos")
        if not p:
            continue
        x, y = px(p)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=COR_AVIST + (235,), outline=(40, 26, 10, 255), width=2)
    # zonas descobertas: área da zona translúcida + disco com a letra (C comer, B beber, D descansar)
    fonte = _fonte(13)
    for z in zonas:
        if not z.get("descoberta") or z.get("tipo") not in COR_ZONA:
            continue
        cor = COR_ZONA[z["tipo"]]
        x, y = px(z)
        r = max(10, (z.get("raio") or 3000) / 100.0 / m_por_px)
        d.ellipse([x - r, y - r, x + r, y + r], fill=cor + (60,), outline=cor + (170,), width=2)
        d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=cor + (255,), outline=(255, 255, 255, 230), width=2)
        d.text((x, y), LETRA[z["tipo"]], fill=(255, 255, 255, 255), font=fonte, anchor="mm")
    im = Image.alpha_composite(im.convert("RGBA"), camada).convert("RGB")
    tmp = destino + ".tmp"
    im.save(tmp, "JPEG", quality=90)
    os.replace(tmp, destino)
    return True
