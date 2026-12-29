"""Textura do monte de grãos do comedouro (repete sem emenda). uso: python tools/comedouro/milho.py <saida.jpg>"""
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

random.seed(4)
L, A, E = 2048, 1024, 2                 # desenha no dobro e reduz (borda lisa)
im = Image.new("RGB", (L * E, A * E), (92, 52, 12))
d = ImageDraw.Draw(im)
for i in range(52000):
    x, y, g = random.uniform(0, L), random.uniform(0, A), random.uniform(0, math.pi)
    c, l_ = random.uniform(5.0, 6.6), random.uniform(3.6, 4.8)
    k = random.uniform(.72, 1.0)
    cor = tuple(int(v * k) for v in random.choice(((236, 176, 58), (226, 158, 40), (242, 190, 82), (210, 138, 34))))
    for dx in (-L, 0, L):
        for dy in (-A, 0, A):
            cx, cy = x + dx, y + dy
            if -10 < cx < L + 10 and -10 < cy < A + 10:
                def el(f, ox=0, oy=0):
                    return [((cx + ox + f * (c * math.cos(t) * math.cos(g) - l_ * math.sin(t) * math.sin(g))) * E,
                             (cy + oy + f * (c * math.cos(t) * math.sin(g) + l_ * math.sin(t) * math.cos(g))) * E) for t in [j * math.pi / 6 for j in range(12)]]
                d.polygon(el(1.18, .5, .7), fill=tuple(int(v * .42) for v in cor))
                d.polygon(el(1), fill=cor)
                d.polygon(el(.45, -.9, -1.0), fill=tuple(min(255, int(v * 1.16)) for v in cor))
im.resize((L, A), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1, 60)).save(sys.argv[1], quality=84)
