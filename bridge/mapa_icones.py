"""Pontos do app como ícones de verdade no mapa do jogo (mapa grande e GPS).

O app escreve na pasta do mod:
  * mapa_app.txt  – uma linha por ponto, separada por TAB:
        chave  tipo  icone  x  y  z  nome
    "tipo" = barraca (ponto de viagem do jogo, chega a 2 m da barraca) ou info (só mostra: animais avistados);
    "nome" é o texto que o jogo mostra ao passar o mouse (uma linha; " · " separa as partes).
    A 1ª linha é "#versao <n> <reserva>".
  * icones\\<icone>.png – o desenho de cada tipo de ponto (o mod troca o desenho do ícone do jogo por este).
O mod (Scripts\\mapa_app.lua) cria/atualiza/remove os ícones conforme a lista.
"""
import os

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    Image = None

FUNDO, BORDA, CLARO = (58, 35, 22, 255), (245, 176, 0, 255), (240, 232, 210, 255)
COR_ZONA = {"Eating": (79, 125, 42), "Drinking": (47, 111, 154), "Sleeping": (122, 90, 154)}
LETRA = {"Eating": "C", "Drinking": "B", "Sleeping": "D"}
NOME_TIPO = {"Eating": "comer", "Drinking": "beber", "Sleeping": "descansar"}


def _fonte(tam):
    for nome in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(nome, tam)
        except Exception:
            continue
    return ImageFont.load_default()


def _barraca(S=256):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 8, S - 8, S - 8], radius=48, fill=FUNDO, outline=BORDA, width=14)
    cx, base, top = S // 2, 190, 62
    d.polygon([(cx, top), (cx - 82, base), (cx + 82, base)], fill=CLARO)
    d.polygon([(cx, top + 36), (cx - 30, base), (cx + 30, base)], fill=FUNDO)
    d.line([(cx, top - 14), (cx, top + 6)], fill=CLARO, width=8)
    d.line([(cx - 96, base + 4), (cx + 96, base + 4)], fill=BORDA, width=8)
    return im


def _zona(tipo, S=256):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([10, 10, S - 10, S - 10], fill=COR_ZONA[tipo] + (255,), outline=(255, 255, 255, 235), width=14)
    d.text((S / 2, S / 2 + 6), LETRA[tipo], fill=(255, 255, 255, 255), font=_fonte(150), anchor="mm")
    return im


def _avist(cor, S=256, antigo=False):
    """Agora: bolinha cheia. Posição antiga (última vista): só o anel, meio apagado, com um tracinho de relógio."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if not antigo:
        d.ellipse([40, 40, S - 40, S - 40], fill=cor + (255,), outline=(40, 26, 10, 255), width=16)
        d.ellipse([S / 2 - 22, S / 2 - 22, S / 2 + 22, S / 2 + 22], fill=(255, 255, 255, 235))
    else:
        d.ellipse([44, 44, S - 44, S - 44], fill=(30, 22, 12, 120), outline=cor + (200,), width=22)
        c = S / 2
        d.line([(c, c), (c, c - 46)], fill=(255, 255, 255, 210), width=12)
        d.line([(c, c), (c + 34, c + 20)], fill=(255, 255, 255, 210), width=12)
    return im


def gerar_icones(pasta):
    """Desenha os PNGs dos ícones (uma vez; refaz se faltar algum)."""
    if Image is None:
        return False
    os.makedirs(pasta, exist_ok=True)
    desenhos = {"barraca": _barraca, "zona_comer": lambda: _zona("Eating"), "zona_beber": lambda: _zona("Drinking"),
                "zona_descansar": lambda: _zona("Sleeping"), "avist_macho": lambda: _avist((70, 120, 200)),
                "avist_femea": lambda: _avist((214, 96, 140)), "avist": lambda: _avist((224, 138, 42)),
                "avist_macho_antigo": lambda: _avist((70, 120, 200), antigo=True),
                "avist_femea_antigo": lambda: _avist((214, 96, 140), antigo=True),
                "avist_antigo": lambda: _avist((224, 138, 42), antigo=True)}
    for nome, f in desenhos.items():
        arq = os.path.join(pasta, nome + ".png")
        if not os.path.exists(arq):
            f().save(arq)
    return True


def _limpo(txt):
    return " ".join(str(txt or "").replace("\t", " ").split())


def _horas(hs):
    if not hs:
        return ""
    return f"{min(hs)}h–{max(hs) + 1}h" if len(hs) > 1 else f"por volta das {hs[0]}h"


def _ha(seg):
    seg = max(0, int(seg))
    if seg < 90:
        return "há 1 min"
    if seg < 3600:
        return f"há {seg // 60} min"
    h = seg // 3600
    return f"há {h} h" if h < 48 else f"há {h // 24} dias"


def itens(barracas, avistamentos, nome_especie, dia_atual, posicoes=None, agora=0):
    """Barracas (viagem) e animais marcados recentemente.
    Animal com posição de agora (o mod está vendo, < 20 s): ícone cheio, na posição atual.
    Senão: ícone de "última posição" (anel com relógio), onde foi visto pela última vez, e há quanto tempo."""
    posicoes = posicoes or {}
    out = []
    for b in barracas:
        if b.get("falhou") or b.get("pendente"):
            continue
        out.append({"chave": "b:" + str(b["id"]), "tipo": "barraca", "icone": "barraca", "x": b["x"], "y": b["y"],
                    "z": b.get("z") or 0, "nome": f"{_limpo(b.get('nome') or 'Barraca')} (app) · segure para viajar"})
    por_id = {}
    for a in avistamentos:
        por_id[a.get("id")] = a
    recentes = sorted(por_id.values(), key=lambda a: a.get("ts") or 0)[-40:]
    for a in recentes:
        p, ts = a.get("pos") or {}, a.get("ts") or 0
        viva = posicoes.get(str(a.get("id")))
        if viva and (viva.get("ts") or 0) > ts:
            p, ts = viva, viva["ts"]
        agora_mesmo = agora and agora - ts < 20
        sexo = a.get("sexo")
        partes = [f"{_limpo(nome_especie(a.get('especie')) or 'Animal')} {'macho' if sexo == 0 else 'fêmea' if sexo == 1 else ''}".strip()]
        if isinstance(a.get("genetica"), (int, float)):
            partes.append(f"genética {round(a['genetica'] * 100)}%")
        if a.get("lendario"):
            partes.append("LENDÁRIO")
        if agora_mesmo:
            partes.append("está aqui agora")
        else:
            partes.append(f"última posição vista {_ha(agora - ts)}" if agora else "última posição vista")
        icone = "avist_macho" if sexo == 0 else "avist_femea" if sexo == 1 else "avist"
        out.append({"chave": f"a:{a.get('id')}", "tipo": "info", "icone": icone if agora_mesmo else icone + "_antigo",
                    "x": p.get("x", 0), "y": p.get("y", 0), "z": p.get("z", 0), "nome": " · ".join(partes)})
    return out


def escrever(caminho, versao, nivel, lista):
    linhas = [f"#versao {versao} {nivel}"]
    for i in lista:
        linhas.append("\t".join([i["chave"], i["tipo"], i["icone"], f"{i['x']:.0f}", f"{i['y']:.0f}", f"{i['z']:.0f}", _limpo(i["nome"])]))
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    os.replace(tmp, caminho)
