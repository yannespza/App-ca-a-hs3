"""Pontos do app como ícones de verdade no mapa do jogo (mapa grande e GPS).

O app escreve na pasta do mod:
  * mapa_app.txt  – uma linha por ponto, separada por TAB:
        chave  tipo  icone  x  y  z  nome
    "tipo" = barraca (ponto de viagem do jogo, chega a 2 m da barraca) ou info (só mostra);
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


def _avist(cor, S=256):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([40, 40, S - 40, S - 40], fill=cor + (255,), outline=(40, 26, 10, 255), width=16)
    d.ellipse([S / 2 - 22, S / 2 - 22, S / 2 + 22, S / 2 + 22], fill=(255, 255, 255, 235))
    return im


def gerar_icones(pasta):
    """Desenha os PNGs dos ícones (uma vez; refaz se faltar algum)."""
    if Image is None:
        return False
    os.makedirs(pasta, exist_ok=True)
    desenhos = {"barraca": _barraca, "zona_comer": lambda: _zona("Eating"), "zona_beber": lambda: _zona("Drinking"),
                "zona_descansar": lambda: _zona("Sleeping"), "avist_macho": lambda: _avist((70, 120, 200)),
                "avist_femea": lambda: _avist((214, 96, 140)), "avist": lambda: _avist((224, 138, 42))}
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


def itens(barracas, zonas, avistamentos, nome_especie, dia_atual):
    """Lista de pontos (dicts) para o mapa do jogo."""
    out = []
    for b in barracas:
        if b.get("falhou") or b.get("pendente"):
            continue
        out.append({"chave": "b:" + str(b["id"]), "tipo": "barraca", "icone": "barraca", "x": b["x"], "y": b["y"],
                    "z": b.get("z") or 0, "nome": f"{_limpo(b.get('nome') or 'Barraca')} (app) · segure para viajar"})
    for z in zonas:
        if not z.get("descoberta") or z.get("tipo") not in NOME_TIPO:
            continue
        partes = [f"{_limpo(z.get('especie_nome') or nome_especie(z.get('especie')) or 'Animal')}: zona de {NOME_TIPO[z['tipo']]}"]
        if z.get("vistos"):
            partes.append(f"{z['vistos']} visto{'s' if z['vistos'] != 1 else ''} ({z.get('machos', 0)}♂ {z.get('femeas', 0)}♀)")
        if z.get("horas"):
            partes.append(_horas(z["horas"]))
        if z.get("ultimo_dia") is not None and z.get("vistos"):
            dd = (dia_atual or 0) - z["ultimo_dia"]
            partes.append("visto hoje" if dd <= 0 else f"último há {dd} dia{'s' if dd != 1 else ''}")
        out.append({"chave": f"z:{z.get('hash')}", "tipo": "info", "icone": "zona_" + NOME_TIPO[z["tipo"]],
                    "x": z["x"], "y": z["y"], "z": 0, "nome": " · ".join(partes)})
    # avistamentos recentes: um ícone por animal (o mais recente), no máximo 40
    por_id = {}
    for a in avistamentos:
        por_id[a.get("id")] = a
    recentes = sorted(por_id.values(), key=lambda a: a.get("ts") or 0)[-40:]
    for a in recentes:
        p = a.get("pos") or {}
        sexo = a.get("sexo")
        partes = [f"{_limpo(nome_especie(a.get('especie')) or 'Animal')} {'macho' if sexo == 0 else 'fêmea' if sexo == 1 else ''}".strip()]
        if isinstance(a.get("genetica"), (int, float)):
            partes.append(f"genética {round(a['genetica'] * 100)}%")
        if a.get("lendario"):
            partes.append("LENDÁRIO")
        if a.get("etiqueta"):
            partes.append(a["etiqueta"])
        dd = (dia_atual or 0) - (a.get("dia") or 0)
        quando = "hoje" if dd <= 0 else f"há {dd} dia{'s' if dd != 1 else ''}"
        if isinstance(a.get("hora"), (int, float)):
            quando += f", {int(a['hora'])}h"
        partes.append(f"visto {quando}")
        out.append({"chave": f"a:{a.get('id')}", "tipo": "info",
                    "icone": "avist_macho" if sexo == 0 else "avist_femea" if sexo == 1 else "avist",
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
