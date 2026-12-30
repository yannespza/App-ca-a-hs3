"""Versões leves das imagens do jogo (mapa em JPEG, ícones recortados e menores), guardadas numa pasta de cache.
O mapa exportado pelo jogo tem ~22 MB (PNG 4096x4096): no celular isso demorava muito para abrir."""
import os
import threading

try:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
except Exception:          # sem Pillow: o app usa as imagens originais
    Image = None

_trava = threading.Lock()
# 14/12: o app põe aqui uma função (grupo, especie) -> caminho da silhueta tirada do ícone do jogo (ver silhueta_jogo).
# Os cards desenhados para dentro do jogo (ficha_png, situacao_png) usam ela antes das silhuetas próprias do app.
SIL_JOGO = None


def disponivel():
    return Image is not None


def _destino(cache_dir, origem, sufixo):
    os.makedirs(cache_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(origem))[0]
    marca = int(os.path.getmtime(origem))
    return os.path.join(cache_dir, f"{base}_{marca}_{sufixo}")


def mapa_jpeg(origem, cache_dir, lado=2048, qualidade=82):
    """PNG do mapa -> JPEG do tamanho pedido (feito uma vez e guardado)."""
    if Image is None or not os.path.isfile(origem):
        return None
    lado = max(512, min(4096, int(lado)))
    dest = _destino(cache_dir, origem, f"{lado}.jpg")
    if os.path.isfile(dest):
        return dest
    with _trava:
        if os.path.isfile(dest):
            return dest
        with Image.open(origem) as im:
            im = im.convert("RGB")
            if im.width != lado:
                im = im.resize((lado, lado), Image.LANCZOS)
            tmp = dest + ".tmp"
            im.save(tmp, "JPEG", quality=qualidade, optimize=True, progressive=True)
            os.replace(tmp, dest)
        _limpar_antigos(cache_dir, os.path.splitext(os.path.basename(origem))[0], dest)
    return dest


def icone(origem, cache_dir, lado=220):
    """Ícone do jogo sem a borda transparente (armas ocupam só uma faixa do quadrado) e menor."""
    if Image is None or not os.path.isfile(origem):
        return None
    dest = _destino(cache_dir, origem, f"p{lado}.png")
    if os.path.isfile(dest):
        return dest
    with Image.open(origem) as im:
        im = im.convert("RGBA")
        caixa = im.getchannel("A").point(lambda a: 255 if a > 12 else 0).getbbox()
        if caixa:
            im = im.crop(caixa)
        im.thumbnail((lado, lado), Image.LANCZOS)
        tmp = dest + ".tmp"
        im.save(tmp, "PNG", optimize=True)
        os.replace(tmp, dest)
    return dest


def silhueta_jogo(origem, cache_dir):
    """14/12 (usuário: "silhuetas do próprio jogo"): o ícone de espécie do jogo é um escudo preto com borda branca e o
    bicho em branco. Tira a borda (o escudo encolhido 6 px de cada lado; 30/12: eram 9 e cortavam a orelha e o focinho do coiote) e deixa só o bicho, em branco sobre
    transparente, para o app pintar na cor que quiser (máscara CSS e os cards dentro do jogo). Só Pillow."""
    if Image is None or not os.path.isfile(origem):
        return None
    dest = _destino(cache_dir, origem, "sil2.png")
    if os.path.isfile(dest):
        return dest
    from PIL import ImageChops, ImageFilter
    with Image.open(origem) as im:
        im = im.convert("RGBA")
        escudo = im.getchannel("A").point(lambda a: 255 if a > 128 else 0)
        dentro = escudo.filter(ImageFilter.MinFilter(13))           # ~6 px para dentro: some a borda branca
        luz = Image.composite(im.convert("RGB"), Image.new("RGB", im.size), im.getchannel("A")).convert("L")
        alfa = ImageChops.multiply(luz.point(lambda v: max(0, min(255, (v - 60) * 255 // 140))), dentro)
        caixa = alfa.point(lambda a: 255 if a > 20 else 0).getbbox()
        out = Image.new("RGBA", im.size, (255, 255, 255, 0))
        out.putalpha(alfa)
        if caixa:
            out = out.crop(caixa)
        tmp = dest + ".tmp"
        out.save(tmp, "PNG")
        os.replace(tmp, dest)
    return dest


def rosto_cao(origem, cache_dir, lado=220):
    """02/12 (pedido do usuário): foto do cão recortada no rosto. As fotos do jogo têm o cão inteiro, pequeno, num
    quadro transparente (de lado). A cabeça é a parte mais alta do corpo: o recorte quadrado fica centrado no
    topo do que não é transparente, um pouco abaixo dele, e pega cabeça, pescoço e peito."""
    if Image is None or not os.path.isfile(origem):
        return None
    dest = _destino(cache_dir, origem, f"rosto{lado}.png")
    if os.path.isfile(dest):
        return dest
    with Image.open(origem) as im:
        im = im.convert("RGBA")
        a = im.getchannel("A").point(lambda v: 255 if v > 40 else 0)
        caixa = a.getbbox()
        if not caixa:
            return None
        x0, y0, x1, y1 = caixa
        alt = y1 - y0
        faixa = a.crop((x0, y0, x1, y0 + max(1, int(alt * 0.3))))      # o terço de cima: cabeça e orelhas
        px = faixa.load()
        soma = n = 0
        for yy in range(faixa.height):
            for xx in range(faixa.width):
                if px[xx, yy]:
                    soma += xx
                    n += 1
        cx = x0 + (soma / n if n else (x1 - x0) / 2)
        lado_q = max(16, int(min(alt * 0.85, (x1 - x0))))
        cy = y0 + lado_q * 0.42
        l, t = int(cx - lado_q / 2), int(cy - lado_q * 0.42)
        l = max(0, min(l, im.width - lado_q))
        t = max(0, min(t, im.height - lado_q))
        im = im.crop((l, t, l + lado_q, t + lado_q))
        im = im.resize((lado, lado), Image.LANCZOS)
        tmp = dest + ".tmp"
        im.save(tmp, "PNG", optimize=True)
        os.replace(tmp, dest)
    return dest


def _limpar_antigos(cache_dir, base, manter):
    """Apaga versões velhas do mesmo mapa (o jogo exporta de novo quando muda)."""
    for n in os.listdir(cache_dir):
        p = os.path.join(cache_dir, n)
        if n.startswith(base + "_") and p != manter and not n.endswith((".jpg.tmp",)) and n.split("_")[-1] == os.path.basename(manter).split("_")[-1]:
            try:
                os.remove(p)
            except OSError:
                pass
