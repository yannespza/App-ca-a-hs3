"""Custo de terreno para a rota a pé e a visão da emboscada (02/12), tirado da imagem do mapa do jogo.
uso: python relevo_build.py mapa_<nivel>.png relevo_<nivel>.png mata_<nivel>.png
- relevo (1024x1024, 0-255): rocha e neve (cinza claro, sem cor) = 255; encostas na sombra (marrom escuro do
  sombreamento do mapa) até ~130. O app não tem a altura do terreno: é uma estimativa pela imagem.
- mata (1024x1024, 0-255): manchas escuras pequenas (copas das árvores) — atrapalham a visão, não o caminho."""
import sys, numpy as np
from PIL import Image
from scipy import ndimage as nd
Image.MAX_IMAGE_PIXELS = None
png, out_rel, out_mata = sys.argv[1:4]
a = np.asarray(Image.open(png).convert('RGB').resize((2048, 2048), Image.BILINEAR)).astype(np.float32)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
mx, mn = a.max(axis=2), a.min(axis=2)
lum = (r + g + b) / 3
sat = (mx - mn) / np.maximum(mx, 1)
agua = (b > r + 30) & (b > g + 20)
estrada = ((r > 100) & (g < 50) & (b < 45)) | ((r > 190) & (g > 55) & (g < 130) & (b < 50))
cinza = nd.uniform_filter(((sat < 0.22) & (lum > 95) & ~agua).astype(np.float32), 9)
marrom = nd.uniform_filter(((r > g + 18) & (g > b + 5) & (lum < 105) & (lum > 40) & ~agua).astype(np.float32), 31)
relevo = np.clip(np.maximum(cinza * 1.5, (marrom - 0.25) * 1.6), 0, 1)
relevo[agua | estrada] = 0
fundo = nd.gaussian_filter(lum, 6)
mata = ((fundo - lum) > 9) & (sat > 0.25) & ~agua & ~estrada
mata = nd.uniform_filter(mata.astype(np.float32), 7)
for img, nome in ((relevo, out_rel), (mata, out_mata)):
    m = img.reshape(1024, 2, 1024, 2).mean(axis=(1, 3))
    Image.fromarray(np.clip(m * 255, 0, 255).astype(np.uint8)).save(nome, optimize=True)
    print(nome, round(float(m.mean()), 3))
