"""Máscara de água (rios e lagos) da imagem do mapa, para a rota a pé desviar (02/12).
uso: python agua_build.py mapa_<nivel>.png mapa_<nivel>.json agua_<nivel>.png  (sai 1024x1024, 1 = água)"""
import sys, json, numpy as np
from PIL import Image
from scipy import ndimage as nd
Image.MAX_IMAGE_PIXELS = None
png, meta, out = sys.argv[1:4]
a = np.asarray(Image.open(png).convert('RGB').resize((2048, 2048), Image.BILINEAR)).astype(np.int16)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
agua = (b > r + 30) & (b > g + 20)
agua = nd.binary_opening(agua, iterations=1)          # tira pontinhos soltos
m = agua.reshape(1024, 2, 1024, 2).mean(axis=(1, 3)) >= 0.5
Image.fromarray((m * 255).astype(np.uint8)).convert('1').save(out, optimize=True)
print(out, m.mean())
