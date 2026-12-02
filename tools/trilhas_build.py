"""Trilhas a pé (linhas marrom-claras finas do mapa do jogo) para a rota da emboscada (02/12).
uso: python trilhas_build.py mapa_<nivel>.png trilhas_<nivel>.png   (sai 1024x1024, 255 = trilha)
Cor da trilha no mapa: r > g + 18 e g > b + 18 (ex.: 107,78,44), linha fina. Nas encostas marrons do mapa a cor
se confunde: lá só valem pedaços compridos."""
import sys, numpy as np
from PIL import Image
from scipy import ndimage as nd
from skimage.morphology import remove_small_objects
Image.MAX_IMAGE_PIXELS = None
png, out = sys.argv[1:3]
a = np.asarray(Image.open(png).convert('RGB')).astype(np.int16)
n = a.shape[0]
saida = np.zeros((1024, 1024), bool)
passo = n // 8
for by in range(0, n, passo):              # em blocos: a imagem inteira (8192²) não cabe folgada na memória
    for bx in range(0, n, passo):
        y0, x0 = max(0, by - 64), max(0, bx - 64)
        c = a[y0:by + passo + 64, x0:bx + passo + 64]
        r, g, b = c[..., 0], c[..., 1], c[..., 2]
        m = (r - g >= 18) & (g - b >= 18) & (r >= 85) & (r <= 175) & ~((r > 190) & (b < 50))
        blob = nd.binary_opening(m, structure=np.ones((6, 6)))
        m &= ~nd.binary_dilation(blob, iterations=3)
        marrom = nd.uniform_filter(((r > g + 18) & (g > b + 5) & ((r + g + b) < 315)).astype(np.float32), 61) > 0.35
        m = remove_small_objects(m, 120) & ~(marrom & ~remove_small_objects(m, 400))
        m = m[by - y0:by - y0 + passo, bx - x0:bx - x0 + passo]
        k = n // 1024
        s = m.reshape(passo // k, k, passo // k, k).any(axis=(1, 3))
        saida[by // k:by // k + passo // k, bx // k:bx // k + passo // k] |= s
Image.fromarray((saida * 255).astype(np.uint8)).save(out, optimize=True)
print(out, round(float(saida.mean()), 4))
