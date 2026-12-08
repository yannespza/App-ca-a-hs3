"""Card de troféu (08/12/2026, pedido do usuário: "pegue as fotos de troféu e recorte o animal com a base do estande e
faça cards comemorativos e compartilháveis").

Três partes:
1. Recorte. Um modelo que acha o animal na foto (isnet-general-use, 178 MB) + o GrabCut do OpenCV, que junta o
   estande. O modelo e as bibliotecas (numpy, onnxruntime, opencv; ~65 MB) NÃO vão dentro do .exe: são baixados uma
   vez só, quando a pessoa pede, para a pasta "recorte" ao lado do programa. As atualizações do app não mexem nela.
   Sem eles, a pessoa contorna o troféu com o dedo/mouse (recorte simples, só com o Pillow).
   Pinceladas "manter" e "tirar" corrigem o recorte automático (o chão de madeira, um quadro na parede...).
2. Dados. O abate escolhido (registro do app) + o que o save guarda dele (pontuação da caçada, populacao.ABATES_SAVE)
   + as faixas de medalha da espécie (jogo_dados.json).
3. Desenho. Três modelos em HTML (web/card/*.html), escolhidos pela pessoa a cada card, fotografados pelo Edge (ou
   Chrome) do próprio Windows em modo invisível (--headless). Fica igual aos cards aprovados em 08/12.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

from caminhos import BASE_DIR, WEB_DIR

PASTA = os.path.join(BASE_DIR, "recorte")
PASTA_PY = os.path.join(PASTA, "py")
MODELO = os.path.join(PASTA, "isnet-general-use.onnx")
MARCA = os.path.join(PASTA, "pronto.json")
LARGURA_TRABALHO = 1920          # o recorte é calculado nesta largura; o card usa a foto original (4K) com a máscara ampliada

# (nome, url, sha256, bytes, tipo). Versões fixas e conferidas: cp312 é o Python do .exe (CI), win_amd64.
PACOTES = [
    ("numpy", "https://files.pythonhosted.org/packages/36/fa/8c9210162ca1b88529ab76b41ba02d433fd54fecaf6feb70ef9f124683f1/"
     "numpy-2.2.6-cp312-cp312-win_amd64.whl",
     "c1f9540be57940698ed329904db803cf7a402f3fc200bfe599334c9bd84a40b2", 12614190, "roda"),
    ("onnxruntime", "https://files.pythonhosted.org/packages/5d/54/7139d463bb0a312890c9a5db87d7815d4a8cce9e6f5f28d04f0b55fcb160/"
     "onnxruntime-1.22.1-cp312-cp312-win_amd64.whl",
     "6a64291d57ea966a245f749eb970f4fa05a64d26672e05a83fdb5db6b7d62f87", 12690910, "roda"),
    ("opencv", "https://files.pythonhosted.org/packages/f2/35/0858e9e71b36948eafbc5e835874b63e515179dc3b742cbe3d76bc683439/"
     "opencv_python_headless-4.12.0.88-cp37-abi3-win_amd64.whl",
     "86b413bdd6c6bf497832e346cd5371995de148e579b9774f8eba686dee3f5528", 38923559, "roda"),
    ("modelo", "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx",
     "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a", 178648008, "modelo"),
]
TOTAL_BYTES = sum(p[3] for p in PACOTES)

_lock = threading.Lock()
BAIXA = {"fase": "nada", "feito": 0, "total": TOTAL_BYTES, "erro": None, "parte": None}


# ------------------------------------------------------------------ download (uma vez só)
def pronto():
    """Modelo e bibliotecas baixados e conferidos."""
    return os.path.isfile(MARCA) and os.path.isfile(MODELO)


def situacao():
    with _lock:
        b = dict(BAIXA)
    b["pronto"] = pronto()
    b["mb_total"] = round(TOTAL_BYTES / 1e6)
    if b["pronto"] and b["fase"] in ("nada", "baixando"):
        b["fase"] = "pronto"
    if b["fase"] == "pronto" and not b["pronto"]:
        b["fase"] = "nada"
    return b


def _baixar_arquivo(url, destino, sha, ctx_ssl, ja):
    """Baixa para destino.part conferindo o sha256; atualiza BAIXA["feito"] = ja + bytes baixados."""
    h = hashlib.sha256()
    tmp = destino + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "HS3Companion"})
    with urllib.request.urlopen(req, timeout=60, context=ctx_ssl) as r, open(tmp, "wb") as f:
        n = 0
        while True:
            bloco = r.read(1 << 20)
            if not bloco:
                break
            f.write(bloco)
            h.update(bloco)
            n += len(bloco)
            with _lock:
                BAIXA["feito"] = ja + n
    if h.hexdigest() != sha:
        os.remove(tmp)
        raise ValueError("o arquivo baixado veio diferente do esperado (download corrompido)")
    os.replace(tmp, destino)


def baixar(ctx_ssl=None):
    """Baixa e instala tudo (roda numa thread). Pode ser chamada de novo: pula o que já está certo."""
    with _lock:
        if BAIXA["fase"] == "baixando":
            return False
        BAIXA.update(fase="baixando", feito=0, erro=None, parte=None)

    def trabalho():
        try:
            os.makedirs(PASTA_PY, exist_ok=True)
            ja = 0
            for nome, url, sha, tam, tipo in PACOTES:
                with _lock:
                    BAIXA["parte"] = nome
                if tipo == "modelo":
                    if not (os.path.isfile(MODELO) and os.path.getsize(MODELO) == tam):
                        _baixar_arquivo(url, MODELO, sha, ctx_ssl, ja)
                else:
                    marca = os.path.join(PASTA_PY, f".{nome}_{sha[:12]}")
                    if not os.path.isfile(marca):
                        roda = os.path.join(PASTA, url.rsplit("/", 1)[1])
                        _baixar_arquivo(url, roda, sha, ctx_ssl, ja)
                        with zipfile.ZipFile(roda) as z:
                            z.extractall(PASTA_PY)
                        os.remove(roda)
                        open(marca, "w").close()
                ja += tam
                with _lock:
                    BAIXA["feito"] = ja
            with open(MARCA, "w", encoding="utf-8") as f:
                json.dump({"ts": time.time(), "pacotes": [p[0] + ":" + p[2][:12] for p in PACOTES]}, f)
            try:
                carregar()
                with _lock:
                    BAIXA.update(fase="pronto", parte=None)
            except Exception as e:
                os.remove(MARCA)
                raise RuntimeError(f"baixou, mas não abriu no Windows: {e}") from e
        except Exception as e:
            print("recorte: download falhou:", repr(e))
            with _lock:
                BAIXA.update(fase="erro", erro=str(e) or repr(e), parte=None)

    threading.Thread(target=trabalho, daemon=True, name="baixar_recorte").start()
    return True


def apagar_download():
    """Tira o modelo e as bibliotecas (libera ~400 MB no disco)."""
    descarregar()
    shutil.rmtree(PASTA, ignore_errors=True)
    with _lock:
        BAIXA.update(fase="nada", feito=0, erro=None, parte=None)


_mods = {}


def carregar():
    """(numpy, cv2, onnxruntime) da pasta baixada. Levanta erro se não der."""
    if _mods:
        return _mods["np"], _mods["cv2"], _mods["ort"]
    if not os.path.isdir(PASTA_PY):
        raise RuntimeError("o recorte automático não foi baixado")
    if PASTA_PY not in sys.path:
        sys.path.insert(0, PASTA_PY)
    if hasattr(os, "add_dll_directory"):
        if getattr(sys, "frozen", False):      # python3.dll do cv2 vai dentro do .exe (build.yml)
            try:
                os.add_dll_directory(sys._MEIPASS)  # type: ignore[attr-defined]
            except (OSError, AttributeError):
                pass
        for sub in ("numpy.libs", "opencv_python_headless.libs", os.path.join("onnxruntime", "capi")):
            p = os.path.join(PASTA_PY, sub)
            if os.path.isdir(p):
                try:
                    os.add_dll_directory(p)
                except OSError:
                    pass
    import numpy as np
    import cv2
    import onnxruntime as ort
    _mods.update(np=np, cv2=cv2, ort=ort)
    return np, cv2, ort


_sessao = {"s": None, "uso": 0}


def _sessao_modelo():
    np, cv2, ort = carregar()
    if _sessao["s"] is None:
        op = ort.SessionOptions()
        op.intra_op_num_threads = 2            # o jogo pode estar aberto: não toma o processador todo
        op.inter_op_num_threads = 1
        _sessao["s"] = ort.InferenceSession(MODELO, op, providers=["CPUExecutionProvider"])
    _sessao["uso"] = time.time()
    return _sessao["s"]


def descarregar(ocioso_s=0):
    """Solta o modelo da memória (~600 MB) depois de um tempo sem uso."""
    if _sessao["s"] is not None and time.time() - _sessao["uso"] >= ocioso_s:
        _sessao["s"] = None


# ------------------------------------------------------------------ recorte
def _pasta_cards(pasta_trofeus):
    p = os.path.join(pasta_trofeus, "cards")
    os.makedirs(p, exist_ok=True)
    return p


def _base(arquivo):
    return os.path.splitext(os.path.basename(arquivo))[0]


def _foto_trabalho(caminho_foto):
    from PIL import Image
    im = Image.open(caminho_foto).convert("RGB")
    if im.width != LARGURA_TRABALHO:
        im = im.resize((LARGURA_TRABALHO, round(im.height * LARGURA_TRABALHO / im.width)), Image.Resampling.LANCZOS)
    return im


def _prob_animal(im, cache_png):
    """Probabilidade (0–255) de cada ponto ser o animal, pelo modelo. Guardada em PNG (a foto não muda)."""
    from PIL import Image
    if os.path.isfile(cache_png):
        m = Image.open(cache_png)
        if m.size == im.size:
            return m
    np, cv2, ort = carregar()
    s = _sessao_modelo()
    x = np.asarray(im.resize((1024, 1024), Image.Resampling.LANCZOS), dtype=np.float32)
    x = x / max(float(x.max()), 1e-6) - 0.5
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    p = s.run(None, {s.get_inputs()[0].name: x})[0][0, 0]
    p = (p - p.min()) / (p.max() - p.min() + 1e-9)
    m = Image.fromarray((p * 255).astype("uint8")).resize(im.size, Image.Resampling.LANCZOS)
    m.save(cache_png)
    return m


def _pincel(np, cv2, mascara, pinceladas, valor_manter, valor_tirar):
    for p in pinceladas or []:
        pts = np.array([[round(x), round(y)] for x, y in (p.get("p") or [])], np.int32)
        if not len(pts):
            continue
        r = max(2, min(200, int(p.get("r") or 20)))
        v = valor_manter if p.get("t") == "manter" else valor_tirar
        if len(pts) == 1:
            cv2.circle(mascara, tuple(int(c) for c in pts[0]), r, v, -1)
        else:
            cv2.polylines(mascara, [pts], False, v, r * 2)
            for q in (pts[0], pts[-1]):
                cv2.circle(mascara, tuple(int(c) for c in q), r, v, -1)


def _alfa_auto(im, prob, pinceladas, contorno):
    """Máscara 0–255 (tamanho de trabalho): animal + estande, pelo GrabCut."""
    np, cv2, _ = carregar()
    rgb = np.asarray(im)
    H, W = rgb.shape[:2]
    m = np.full((H, W), cv2.GC_BGD, np.uint8)
    ani = np.asarray(prob) if prob is not None else None
    if contorno and len(contorno) >= 3:
        pol = np.array([[round(x), round(y)] for x, y in contorno], np.int32)
        cv2.fillPoly(m, [pol], cv2.GC_PR_FGD)
        if ani is not None:
            dentro = np.zeros((H, W), np.uint8)
            cv2.fillPoly(dentro, [pol], 1)
            m[(ani > 200) & (dentro == 1)] = cv2.GC_FGD
        x0, y0, bw, bh = cv2.boundingRect(pol)
        x1, y1 = x0 + bw, y0 + bh
    else:
        ys, xs = np.where(ani > 128)
        if not len(xs):
            ys, xs = np.where(ani > 40)
        if not len(xs):
            raise ValueError("não achei o animal na foto: contorne à mão")
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
        w, h = x1 - x0, y1 - y0
        # caixa provável: o animal e o estande embaixo dele
        bx0, bx1 = max(0, int(x0 - 0.12 * w)), min(W, int(x1 + 0.12 * w))
        by0, by1 = max(0, int(y0 - 0.04 * h)), min(H, int(y1 + 0.6 * h))
        m[by0:by1, bx0:bx1] = cv2.GC_PR_BGD
        m[ani > 40] = cv2.GC_PR_FGD
        cx0, cx1, cy0 = int(x0 + 0.15 * w), int(x1 - 0.15 * w), int(y1 - 0.1 * h)
        faixa = m[cy0:by1, cx0:cx1]
        faixa[faixa == cv2.GC_PR_BGD] = cv2.GC_PR_FGD
        m[ani > 200] = cv2.GC_FGD
        x0, y0, x1, y1 = bx0, by0, bx1, by1
    # pinceladas: viram certeza; "manter" fora da caixa aumenta a área trabalhada
    pinc = np.zeros((H, W), np.uint8)
    _pincel(np, cv2, pinc, pinceladas, 1, 2)
    ys, xs = np.where(pinc == 1)
    if len(xs):
        x0, y0, x1, y1 = min(x0, int(xs.min())), min(y0, int(ys.min())), max(x1, int(xs.max())), max(y1, int(ys.max()))
    m[pinc == 1] = cv2.GC_FGD
    m[pinc == 2] = cv2.GC_BGD
    # o GrabCut só no pedaço que interessa (bem mais rápido)
    mg = 40
    x0, y0, x1, y1 = max(0, x0 - mg), max(0, y0 - mg), min(W, x1 + mg), min(H, y1 + mg)
    sub = np.ascontiguousarray(m[y0:y1, x0:x1])
    if not ((sub == cv2.GC_FGD) | (sub == cv2.GC_PR_FGD)).any():
        raise ValueError("não sobrou nada para recortar")
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    bgr = cv2.cvtColor(np.ascontiguousarray(rgb[y0:y1, x0:x1]), cv2.COLOR_RGB2BGR)
    cv2.grabCut(bgr, sub, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    a = np.zeros((H, W), np.uint8)
    a[y0:y1, x0:x1] = np.where((sub == 1) | (sub == 3), 255, 0)
    n, lab, st, _ = cv2.connectedComponentsWithStats(a)
    if n > 1:
        k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        a = np.where(lab == k, 255, 0).astype(np.uint8)
    a = cv2.morphologyEx(a, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    a = cv2.GaussianBlur(a, (0, 0), 1.0)
    if ani is not None:                         # pelo macio do modelo onde o GrabCut cortou duro
        perto = cv2.dilate((a > 0).astype(np.uint8), np.ones((9, 9), np.uint8))
        a = np.maximum(a, np.where((ani > 60) & (perto > 0), ani, 0)).astype(np.uint8)
    a[pinc == 2] = 0
    a[pinc == 1] = 255
    return a


def _alfa_contorno(im, contorno, pinceladas):
    """Sem o recorte automático: o contorno feito à mão, com a borda suavizada."""
    from PIL import Image, ImageDraw, ImageFilter
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    d.polygon([(float(x), float(y)) for x, y in contorno], fill=255)
    for p in pinceladas or []:
        pts = [(float(x), float(y)) for x, y in (p.get("p") or [])]
        r = max(2, min(200, int(p.get("r") or 20)))
        v = 255 if p.get("t") == "manter" else 0
        if len(pts) > 1:
            d.line(pts, fill=v, width=r * 2, joint="curve")
        for x, y in pts[:1] + pts[-1:]:
            d.ellipse((x - r, y - r, x + r, y + r), fill=v)
    return m.filter(ImageFilter.GaussianBlur(1.6))


def recortar(caminho_foto, pasta_trofeus, pinceladas=None, contorno=None):
    """Faz o recorte e grava: <foto>_recorte.png (o troféu, na resolução da foto original, cortado rente) e
    <foto>_previa.jpg (a foto com o fundo apagado, para a tela de ajuste). Devolve um resumo."""
    from PIL import Image
    np_ok = pronto()
    base = _base(caminho_foto)
    pc = _pasta_cards(pasta_trofeus)
    im = _foto_trabalho(caminho_foto)
    if np_ok:
        prob = None if contorno else _prob_animal(im, os.path.join(pc, base + "_modelo.png"))
        np, cv2, _ = carregar()
        alfa = Image.fromarray(_alfa_auto(im, prob, pinceladas, contorno))
        modo = "contorno" if contorno else "auto"
    else:
        if not contorno or len(contorno) < 3:
            raise ValueError("contorne o troféu na foto (ou baixe o recorte automático)")
        alfa = _alfa_contorno(im, contorno, pinceladas)
        modo = "manual"
    caixa = alfa.point(lambda v: 255 if v > 24 else 0).getbbox()
    if not caixa:
        raise ValueError("o recorte ficou vazio")
    # prévia: o que fica, com o resto escurecido e azulado
    fundo = Image.new("RGB", im.size, (18, 32, 44))
    previa = Image.composite(im, Image.blend(fundo, im, 0.18), alfa)
    previa.save(os.path.join(pc, base + "_previa.jpg"), quality=84)
    alfa.save(os.path.join(pc, base + "_mascara.png"))
    # recorte final na resolução original (a 4K fica bem mais nítida no card)
    orig = Image.open(caminho_foto).convert("RGB")
    k = orig.width / im.width
    mg = 6
    cx = (max(0, caixa[0] - mg), max(0, caixa[1] - mg), min(im.width, caixa[2] + mg), min(im.height, caixa[3] + mg))
    co = tuple(round(v * k) for v in cx)
    a_orig = alfa.crop(cx).resize((co[2] - co[0], co[3] - co[1]), Image.Resampling.LANCZOS)
    out = orig.crop(co).convert("RGBA")
    out.putalpha(a_orig)
    out.save(os.path.join(pc, base + "_recorte.png"), optimize=False, compress_level=3)
    return {"modo": modo, "largura": out.width, "altura": out.height, "ts": time.time()}


def apagar_arquivos(pasta_trofeus, arquivo):
    """Os arquivos de card de uma foto (chamado quando a foto sai da Sala de troféus)."""
    pc = os.path.join(pasta_trofeus, "cards")
    base = _base(arquivo)
    if not os.path.isdir(pc):
        return
    for n in os.listdir(pc):
        if n.startswith(base + "_"):
            try:
                os.remove(os.path.join(pc, n))
            except OSError:
                pass


# ------------------------------------------------------------------ dados do card
MED_NOME = {1: "Bronze", 2: "Prata", 3: "Ouro", 4: "Diamante"}
MED_ORDEM = {"Bronze": 1, "Silver": 2, "Gold": 3, "Platinum": 4, "Diamond": 4}
CLASSE_FAIXA = {1: "Jovem", 2: "Adulto jovem", 3: "Adulto", 4: "Adulto maduro", 5: "Veterano"}
TIPO_PONTOS = {"Horn": "chifres", "Antler": "galhada", "Tusk": "presas", "Weight": "peso"}
RESERVA_DE = {"Colorado": "do Colorado", "Texas": "do Texas", "Polônia": "da Polônia", "Alasca": "do Alasca", "Rancho": "do Rancho"}
CIENTIFICO = [   # pelo começo da tag do jogo (a mais específica primeiro)
    ("Deer.WhiteTail", "Odocoileus virginianus"), ("Deer.Red", "Cervus elaphus"), ("Deer.Roe", "Capreolus capreolus"),
    ("Deer.BlackSitka", "Odocoileus hemionus sitkensis"), ("Deer.DesertMule", "Odocoileus hemionus"),
    ("Deer.MountainMule", "Odocoileus hemionus"), ("Elk", "Cervus canadensis"), ("Moose", "Alces alces"),
    ("Pronghorn", "Antilocapra americana"), ("Antelope.ScimitarOryx", "Oryx dammah"),
    ("Antelope.Nilgai", "Boselaphus tragocamelus"), ("Sheep.Bighorn", "Ovis canadensis"), ("Sheep.Dall", "Ovis dalli"),
    ("Sheep.Mouflon", "Ovis gmelini musimon"), ("Sheep.Aoudad", "Ammotragus lervia"), ("Goat.Mountain", "Oreamnos americanus"),
    ("Bison.Poland", "Bison bonasus"), ("Bison", "Bison bison"), ("Bear.Black", "Ursus americanus"),
    ("Bear.Grizzly", "Ursus arctos horribilis"), ("Bear.Brown", "Ursus arctos"), ("Wolf", "Canis lupus"),
    ("Canine.Coyote", "Canis latrans"), ("Fox.Red", "Vulpes vulpes"), ("Feline.Cougar", "Puma concolor"),
    ("Feline.Bobcat", "Lynx rufus"), ("Feline.Lynx", "Lynx lynx"), ("Boar", "Sus scrofa"), ("Pig.Feral", "Sus scrofa"),
    ("Peccary", "Dicotyles tajacu"), ("RaccoonDog", "Nyctereutes procyonoides"), ("Marten", "Martes martes"),
    ("Hare.Brown", "Lepus europaeus"), ("Hare.Snowshoe", "Lepus americanus"), ("Hare.JackRabbit", "Lepus californicus"),
    ("Rabbit.European", "Oryctolagus cuniculus"), ("Rabbit.CottonTail", "Sylvilagus floridanus"),
    ("PrairieDog", "Cynomys ludovicianus"), ("Bird.Turkey", "Meleagris gallopavo"),
]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
         "dezembro"]


def num(v, casas=1):
    if v is None:
        return "–"
    if abs(v - round(v)) < 0.05 or casas == 0:
        return f"{round(v):,}".replace(",", ".")
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def cientifico(tag):
    t = (tag or "").removeprefix("Animals.Types.")
    for k, v in CIENTIFICO:
        if t == k or t.startswith(k + "."):
            return v
    return None


def especie_jogo(dados_jogo, tag):
    tag = tag or ""
    melhor = None
    for e in (dados_jogo or {}).get("especies") or []:
        t = e.get("tag") or ""
        if t == tag:
            return e
        if t and (tag.startswith(t + ".") or t.startswith(tag + ".")) and melhor is None:
            melhor = e
    return melhor


def medalha(pts, esp):
    if not isinstance(pts, (int, float)) or pts <= 0 or not esp or not esp.get("medalhas"):
        return 0
    return max([MED_ORDEM.get(k.split(".")[-1], 0) for k, v in esp["medalhas"].items() if pts >= v], default=0)


def faixas(esp):
    """Pontos de cada medalha: {2: 196, 3: 219, 4: 237}."""
    out = {}
    for k, v in ((esp or {}).get("medalhas") or {}).items():
        n = MED_ORDEM.get(k.split(".")[-1])
        if n and n >= 2:
            out[n] = v
    return out


def montar_dados(abate, do_save, dados_jogo, nome_arma, nome_calibre, nome_mapa, jogador, classe=None):
    """Tudo o que os três modelos mostram, já em texto."""
    a = dict(do_save or {})
    a.update({k: v for k, v in (abate or {}).items() if v is not None})
    tag = a.get("especie_jogo") or a.get("especie")
    esp = especie_jogo(dados_jogo, tag)
    pont = (do_save or {}).get("pontuacao") or {}
    pts = a.get("pontos_trofeu")
    if not isinstance(pts, (int, float)) or pts <= 0:
        itens = [p for _, p in pont.get("animal") or []]
        pts = sum(itens) if itens else None
    tipo = next((TIPO_PONTOS[n.split(".")[0]] for n, _ in pont.get("animal") or [] if n.split(".")[0] in TIPO_PONTOS
                 and n.split(".")[0] != "Weight"), None) or ("peso" if pont.get("animal") else None)
    caca = pont.get("caca") or []
    nota = (sum(p for _, p, _ in caca), sum(m for _, _, m in caca)) if caca else None
    med = medalha(pts, esp)
    idade = a.get("idade_dias")
    anos = int(idade // 365) if isinstance(idade, (int, float)) and idade > 0 else None
    cl = classe or CLASSE_FAIXA.get(a.get("faixa_idade"))
    pel = a.get("lendario")
    pel_nome = {1: "Albino", 2: "Melânico", 3: "Malhado", 4: "Especial"}.get(pel) if isinstance(pel, int) else None
    ts = a.get("ts")
    lt = time.localtime(ts) if ts else None
    reserva = nome_mapa(a.get("reserva") or "")
    tiros = a.get("tiros")
    dist = a.get("distancia_m")
    return {
        "id": a.get("id"),
        "especie": a.get("especie_nome") or "Troféu",
        "cientifico": cientifico(tag),
        "sexo": a.get("sexo_nome") or {0: "Macho", 1: "Fêmea"}.get(a.get("sexo")),
        "classe": cl,
        "anos": anos,
        "peso": a.get("peso_kg"),
        "pontos": pts,
        "pontos_max": (esp or {}).get("medalha_max"),
        "faixas": faixas(esp),
        "tipo_pontos": tipo,
        "medalha": med,
        "medalha_nome": MED_NOME.get(med),
        "nota": nota,
        "genetica": a.get("genetica"),
        "potencial": a.get("potencial"),
        "pelagem": pel_nome,
        "arma": nome_arma(a.get("arma")) if a.get("arma") else None,
        "calibre": nome_calibre(a.get("calibre")) if a.get("calibre") else None,
        "distancia": dist,
        "tiros": tiros,
        "reserva": reserva,
        "reserva_de": RESERVA_DE.get(reserva, reserva),
        "data": time.strftime("%d/%m/%Y", lt) if lt else None,
        "data_pontos": time.strftime("%d · %m · %Y", lt) if lt else None,
        "data_extenso": f"{lt.tm_mday} de {MESES[lt.tm_mon - 1]} de {lt.tm_year}" if lt else None,
        "jogador": jogador or "Caçador",
    }


# ------------------------------------------------------------------ os três modelos
LAYOUTS = [
    {"id": "classico", "nome": "Clássico", "desc": "Fundo escuro com a sua foto, moldura dourada e roseta da medalha"},
    {"id": "caderno", "nome": "Caderno de campo", "desc": "Papel envelhecido, carimbo, anotação à mão e ficha do espécime"},
    {"id": "noturno", "nome": "Noturno", "desc": "Verde-escuro, título grande e barras de pontos, caçada e genética"},
]
CAIXA = {"classico": (960, 620), "caderno": (900, 600), "noturno": (920, 580)}   # onde o troféu cabe (px do card)
CORES_MED = {   # (claro, meio, escuro, texto)
    1: ("#f3c9a0", "#c07b3c", "#7a4518", "#3a1d08"),
    2: ("#ffffff", "#c9cfd6", "#7f8890", "#262b30"),
    3: ("#fbe6a8", "#e2b45a", "#a8761f", "#3a2208"),
    4: ("#effcff", "#9fdcf0", "#3f8fae", "#0d2f3d"),
}


def _e(v):
    return html.escape("" if v is None else str(v))


def _tiros_txt(n):
    return "um tiro só" if n == 1 else (f"{n} tiros" if isinstance(n, int) and n > 1 else None)


def _pct(v):
    return f"{round(v * 100)}%" if isinstance(v, (int, float)) else None


def preencher(layout, d, url_foto, url_recorte, tam_recorte):
    """O HTML do card, com os dados e o troféu no tamanho certo."""
    with open(os.path.join(WEB_DIR, "card", layout + ".html"), encoding="utf-8") as f:
        modelo = f.read()
    bw, bh = CAIXA[layout]
    w, h = tam_recorte
    k = min(bw / w, bh / h)
    v = dict(d)
    cores = CORES_MED.get(d["medalha"]) or CORES_MED[3]
    v.update(foto=url_foto, recorte=url_recorte, trofeu_w=round(w * k), trofeu_h=round(h * k),
             cor1=cores[0], cor2=cores[1], cor3=cores[2], cor_txt=cores[3])
    sub = [d["sexo"], d["classe"]]
    pts_txt = num(d["pontos"]) if d["pontos"] is not None else None
    if layout == "classico":
        cel = []
        if pts_txt:
            det = " · ".join(x for x in [d["tipo_pontos"], d["medalha_nome"] and "medalha de " + d["medalha_nome"].lower()] if x)
            cel.append(("Pontos do troféu", pts_txt, d["pontos_max"] and f"/ {num(d['pontos_max'], 0)}", det, None))
        if d["nota"]:
            cel.append(("Nota da caçada", num(d["nota"][0], 0), f"/ {num(d['nota'][1], 0)}", None,
                        d["nota"][1] and 100 * d["nota"][0] / d["nota"][1]))
        if d["genetica"] is not None:
            cel.append(("Genética", str(round(d["genetica"] * 100)), "%", d["potencial"] is not None and f"potencial {_pct(d['potencial'])}", None))
        if len(cel) < 3 and d["peso"]:
            cel.append(("Peso", num(d["peso"]), "kg", None, None))
        if len(cel) < 3 and d["distancia"]:
            cel.append(("Distância", num(d["distancia"], 0), "m", _tiros_txt(d["tiros"]), None))
        v["!painel"] = "".join(
            f"<div><div class='rot'>{_e(r)}</div><div class='val'>{_e(val)}<small>{_e(un or '')}</small></div>"
            + (f"<div class='barra'><i style='width:{min(100, barra):.1f}%'></i></div>" if barra is not None else "")
            + (f"<div class='det'>{_e(det)}</div>" if det else "") + "</div>" for r, val, un, det, barra in cel[:3])
        v["!painel_cls"] = f"n{len(cel[:3])}"
        v["!sub"] = " · ".join([_e(x) for x in sub if x] + ([f"<b>{d['anos']} anos</b>"] if d["anos"] else [])
                               + ([f"<b>{num(d['peso'], 0)} kg</b>"] if d["peso"] else []))
        tiro = [f"<b>{_e(d['arma'])}</b>" if d["arma"] else None, _e(d["calibre"]) if d["calibre"] else None,
                f"{num(d['distancia'], 0)} m" if d["distancia"] else None, _e(_tiros_txt(d["tiros"]))]
        v["!tiro"] = "<span class='pt'>◆</span>".join(x for x in tiro if x)
        v["!roseta"] = "" if not d["medalha"] else (
            "<div class='roseta'><svg viewBox='0 0 190 250' width='190' height='250'><defs>"
            f"<linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='{cores[0]}'/>"
            f"<stop offset='.45' stop-color='{cores[1]}'/><stop offset='1' stop-color='{cores[2]}'/></linearGradient>"
            "<linearGradient id='f' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#7b2a17'/><stop offset='1' stop-color='#4c160b'/></linearGradient></defs>"
            "<path d='M58 150 L36 244 L66 226 L84 248 L98 168 Z' fill='url(#f)'/><path d='M132 150 L154 244 L124 226 L106 248 L92 168 Z' fill='url(#f)'/>"
            "<g transform='translate(95 95)'><path d='M0-92 L13-82 29-88 38-74 55-74 58-57 74-50 70-33 84-21 74-7 82 9 68 19 70 36 54 41 48 57 31 56 20 70 4 63-12 73-22 59-39 61-44 45-61 40-58 23-74 14-66-1-78-14-65-24-69-41-52-46-47-62-30-61-21-77-5-71Z' fill='url(#g)' transform='rotate(4)'/>"
            f"<circle r='64' fill='none' stroke='{cores[2]}' stroke-width='2'/><circle r='57' fill='url(#g)' stroke='#fff3c9' stroke-width='1.5' opacity='.95'/></g></svg>"
            f"<div class='txt' style='color:{cores[3]}'><div class='un'>MEDALHA</div><div class='pts'>{_e(d['medalha_nome'].upper())}</div></div></div>")
    elif layout == "caderno":
        v["!cient"] = " · ".join(([f"<b>{_e(d['cientifico'])}</b>"] if d["cientifico"] else [])
                                 + [_e(x.lower()) for x in sub if x])
        if d["pelagem"]:
            car = ("PELAGEM RARA", d["pelagem"])
        elif d["tiros"] == 1:
            car = ("ABATE LIMPO", "Um tiro")
        else:
            car = None
        v["!carimbo"] = f"<div class='carimbo'><div class='a'>{_e(car[0])}</div><div class='b'>{_e(car[1])}</div></div>" if car else ""
        nota = []
        if d["pelagem"]:
            nota.append(f"{d['pelagem'].lower()} de verdade!")
        elif d["medalha"] >= 3:
            nota.append(f"que {d['medalha_nome'].lower()}!")
        t = _tiros_txt(d["tiros"])
        if t:
            nota.append(t + (f", a {num(d['distancia'], 0)} m" if d["distancia"] else ""))
        v["!nota_mao"] = f"<div class='nota-mao'>{_e(' '.join(nota))}</div>" if nota else ""
        v["!selo"] = ("<div class='selo'>" + (f"<div class='t'>MEDALHA</div><div class='v'>{_e(d['medalha_nome'])}</div>"
                                              if d["medalha"] else "<div class='t'>TROFÉU</div><div class='v'>—</div>")
                      + (f"<div class='u'>{_e(pts_txt)} PONTOS</div>" if pts_txt else "") + "</div>")
        v["tit_dir"] = (f"pelagem {d['pelagem'].lower()} · fase rara" if d["pelagem"] else
                        (d["classe"] or "").lower() or "pelagem comum")
        cel = []
        cel.append(("Idade e peso", f"{d['anos']} anos" if d["anos"] else (d["classe"] or "–"), d["peso"] and f"· {num(d['peso'])} kg"))
        cel.append(("Pontos do troféu", pts_txt or "–", " · ".join(x for x in [d["pontos_max"] and f"de {num(d['pontos_max'], 0)}",
                                                                          d["medalha_nome"] and d["medalha_nome"].lower()] if x)))
        cel.append(("Nota da caçada", num(d["nota"][0], 0) if d["nota"] else "–", d["nota"] and f"de {num(d['nota'][1], 0)}"))
        cel.append(("Genética", _pct(d["genetica"]) or "–", d["potencial"] is not None and f"· potencial {_pct(d['potencial'])}"))
        cel.append(("Arma", _arma_curta(d["arma"]) or "–", d["calibre"]))
        cel.append(("Tiro", f"{num(d['distancia'], 0)} m" if d["distancia"] else "–", _tiros_txt(d["tiros"]) and "· " + _tiros_txt(d["tiros"])))
        v["!grade"] = "".join(f"<div><i>{_e(r)}</i><b>{_e(val)} <small>{_e(sm or '')}</small></b></div>" for r, val, sm in cel)
    else:   # noturno
        partes = d["especie"].rsplit("-", 1)
        if len(partes) == 2:
            v["!titulo"] = f"{_e(partes[0])}-<span>{_e(partes[1])}</span>"
        else:
            p2 = d["especie"].rsplit(" ", 1)
            v["!titulo"] = f"{_e(p2[0])} <span>{_e(p2[1])}</span>" if len(p2) == 2 else _e(d["especie"])
        tags = []
        if d["medalha"]:
            tags.append(f"<span class='tag med'>{_e(d['medalha_nome'])}</span>")
        if d["pelagem"]:
            tags.append(f"<span class='tag'>{_e(d['pelagem'])}</span>")
        if d["classe"]:
            tags.append(f"<span class='tag'>{_e(d['classe'])}</span>")
        if d["reserva"]:
            tags.append(f"<span class='tag'>{_e(d['reserva'])}</span>")
        v["!tags"] = "".join(tags[:3])
        v["!sub"] = " · ".join(([_e(d["sexo"])] if d["sexo"] else []) + ([f"<b>{d['anos']} anos</b>"] if d["anos"] else [])
                               + ([f"<b>{num(d['peso'])} kg</b>"] if d["peso"] else []))
        v["!hex"] = (f"<div class='t'>{_e((d['medalha_nome'] or 'TROFÉU').upper())}</div><div class='v'>{_e(pts_txt or '–')}</div>"
                     "<div class='u'>PONTOS</div>")
        linhas = []
        mx = d["pontos_max"]
        if pts_txt and mx:
            marcas = "".join(f"<s style='left:{100 * p / mx:.1f}%' data-r='{MED_NOME[n].upper()}'></s>"
                             for n, p in sorted(d["faixas"].items()) if 0 < p < mx)
            linhas.append(("Pontos do troféu", min(100, 100 * d["pontos"] / mx), marcas, pts_txt, f" /{num(mx, 0)}"))
        if d["nota"] and d["nota"][1]:
            linhas.append(("Nota da caçada", 100 * d["nota"][0] / d["nota"][1], "", num(d["nota"][0], 0), f" /{num(d['nota'][1], 0)}"))
        if d["genetica"] is not None:
            m = (f"<s style='left:{100 * d['potencial']:.1f}%' data-r='POTENCIAL {_pct(d['potencial'])}'></s>"
                 if d["potencial"] is not None else "")
            linhas.append(("Genética", 100 * d["genetica"], m, str(round(d["genetica"] * 100)), " %"))
        v["!stats"] = "".join(f"<div class='linha'><div class='rot'>{_e(r)}</div><div class='barra'><i style='width:{p:.1f}%'></i>{m}</div>"
                              f"<div class='num'>{_e(n)}<small>{_e(u)}</small></div></div>" for r, p, m, n, u in linhas)
        tiro = [("Arma", d["arma"]), ("Calibre", d["calibre"]), ("Distância", d["distancia"] and f"{num(d['distancia'], 0)} m"),
                ("Tiros", d["tiros"])]
        v["!tiro"] = "".join(f"<div><i>{_e(r)}</i><b>{_e(x)}</b></div>" for r, x in tiro if x)

    def troca(m):
        k = m.group(1)
        if k.startswith("!"):
            return str(v.get(k, ""))
        return _e(v.get(k))
    return re.sub(r"\{\{(!?\w+)\}\}", troca, modelo)


def _arma_curta(nome):
    if not nome:
        return None
    return re.sub(r"\s+(Extreme Weather|ExtremeWeather)\b.*$", "", nome)


# ------------------------------------------------------------------ foto do card pelo navegador do Windows
def achar_navegador():
    exe = os.environ.get("HS3_NAVEGADOR")
    if exe and os.path.isfile(exe):
        return exe
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        for p in (("Microsoft", "Edge", "Application", "msedge.exe"), ("Google", "Chrome", "Application", "chrome.exe")):
            c = os.path.join(base, *p)
            if os.path.isfile(c):
                return c
    return None


def fotografar(url, destino_jpg, largura=1080, altura=1350, escala=2):
    """Abre a página do card num Edge invisível, tira a foto e grava em JPEG. Levanta erro se não der."""
    from PIL import Image
    exe = achar_navegador()
    if not exe:
        raise RuntimeError("não achei o Edge nem o Chrome neste PC")
    local = os.environ.get("LOCALAPPDATA")
    perfil = os.path.join(local, "HS3Companion", "perfil_card") if local else os.path.join(PASTA, "perfil_card")
    os.makedirs(perfil, exist_ok=True)
    png = destino_jpg + ".png"
    if os.path.exists(png):
        os.remove(png)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    # a janela invisível ganha 200 px a mais de altura (algumas versões descontam a barra da janela); corta depois
    cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--no-first-run",
           "--no-default-browser-check", "--disable-component-update", "--disable-extensions", "--disable-sync",
           f"--user-data-dir={perfil}", f"--window-size={largura},{altura + 200}", f"--force-device-scale-factor={escala}",
           "--virtual-time-budget=5000", "--run-all-compositor-stages-before-draw", f"--screenshot={png}", url]
    if not sys.platform.startswith("win"):
        cmd.insert(1, "--no-sandbox")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(cmd, timeout=90, env=env, creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.isfile(png):
        raise RuntimeError("o navegador não gerou a imagem")
    im = Image.open(png).convert("RGB")
    w, h = largura * escala, altura * escala
    if im.width < w or im.height < h:
        raise RuntimeError(f"imagem do card veio menor ({im.width}×{im.height})")
    im.crop((0, 0, w, h)).save(destino_jpg, quality=90)
    os.remove(png)
    return destino_jpg
