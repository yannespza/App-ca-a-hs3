"""Trilhas a pé FINAS do mapa (04/12, foto do usuário: "linhas bem fininhas marrom claras: são trilhas a pé").
As trilhas_build/estradas_build antigas só pegavam trilhas onde a cor era confiável (o filtro de textura apagava as
trilhas no meio do morro marrom). Aqui: filtro de linha clara fina (Sato, 1–1,5 px) na luminância, cor de terra
(vermelho > verde > azul), sem água, e só pedaços compridos (mancha não passa). Erra para mais em algumas cristas de
morro iluminadas — na rota a pé a trilha só barateia o passo, o relevo continua pesando. Sai em 2048 px (1 = trilha).
uso: python trilhas2k_build.py mapa_<nivel>.png trilhas2k_<nivel>.png"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from skimage.filters import sato
from skimage.morphology import remove_small_objects
from skimage.measure import label, regionprops

Image.MAX_IMAGE_PIXELS = None
png, out = sys.argv[1:3]
im = Image.open(png).convert('RGB')
N = im.size[0]
k = N / 8192
T, B = 1024, 48                       # ladrilho e borda (o filtro precisa dos vizinhos)
mask = np.zeros((N, N), bool)
for ty in range(0, N, T):
    for tx in range(0, N, T):
        x0, y0 = max(0, tx - B), max(0, ty - B)
        x1, y1 = min(N, tx + T + B), min(N, ty + T + B)
        a = np.asarray(im.crop((x0, y0, x1, y1))).astype(np.float32)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        lum = (r + g + b) / 3
        rid = sato(lum, sigmas=[1.0 * max(k, 0.5), 1.5 * max(k, 0.5)], black_ridges=False)
        cor = nd.binary_dilation((r - g >= 8) & (g - b >= 10) & (r > 60), iterations=1)
        agua = (b > r + 30) & (b > g + 20)
        linha = (rid > 9) & cor & ~agua
        linha = remove_small_objects(linha, max_size=int(10 * k * k)) if 'max_size' in remove_small_objects.__code__.co_varnames else remove_small_objects(linha, int(10 * k * k))
        lab = label(nd.binary_dilation(linha, iterations=2))
        manter = np.zeros(linha.shape, bool)
        for reg in regionprops(lab):
            ry0, rx0, ry1, rx1 = reg.bbox
            comp = max(ry1 - ry0, rx1 - rx0)
            if comp >= 30 * k and reg.area / max(comp, 1) < 10:
                manter[lab == reg.label] = True
        manter &= linha
        mask[ty:min(N, ty + T), tx:min(N, tx + T)] = manter[ty - y0:ty - y0 + min(T, N - ty), tx - x0:tx - x0 + min(T, N - tx)]
f = N // 2048
m = mask.reshape(2048, f, 2048, f).any(axis=(1, 3))
Image.fromarray((m * 255).astype(np.uint8)).convert('1').save(out, optimize=True)
print(out, N, round(float(m.mean()), 4))
