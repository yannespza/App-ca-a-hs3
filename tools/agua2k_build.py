"""Máscara de água FINA (rios estreitos inclusos) para o andar automático (04/12).
A máscara antiga (agua_build.py, 1024 px, ~12 m) apagava rios estreitos: a rota a pé atravessava o rio do lado de
uma ponte. Esta sai em 2048 px (~6 m por célula): a célula é água se ≥ 25% dos pixels do mapa (8192) nela são azuis.
Ponte e passagem (vau) não são azuis no mapa (a estrada/trilha é desenhada por cima): ficam fora da máscara.
uso: python agua2k_build.py mapa_<nivel>.png agua2k_<nivel>.png"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

Image.MAX_IMAGE_PIXELS = None
png, out = sys.argv[1:3]
im = Image.open(png).convert('RGB')
N = im.size[0]
a = np.asarray(im).astype(np.int16)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
agua = (b > r + 30) & (b > g + 20)
agua = nd.binary_opening(agua, structure=np.ones((2, 2)))      # tira pixels soltos (sombra azulada)
k = N // 2048
m = agua.reshape(2048, k, 2048, k).mean(axis=(1, 3)) >= 0.25
Image.fromarray((m * 255).astype(np.uint8)).convert('1').save(out, optimize=True)
print(out, N, round(float(m.mean()), 4))
