"""Testes das câmeras de trilha (bridge/cameras.py), sem o jogo. uso: python tools/teste_cameras.py"""
import math
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import cameras  # noqa: E402
import simulacao  # noqa: E402
from PIL import Image  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


tmp = tempfile.mkdtemp(prefix="teste_cameras_")
VEADO, URSO = "Animals.Types.Deer.WhiteTail.Texas", "Animals.Types.Bear.Black"


class App(cameras.Cameras):
    PASTA_CARREIRA = os.path.join(tmp, "carreira")

    def __init__(self):
        self.cfg = {"pasta_mod": os.path.join(tmp, "mod")}
        os.makedirs(self.cfg["pasta_mod"], exist_ok=True)
        self.dados = {"dia_jogo": 5, "missoes": [], "marcados": {}, "abates": []}
        self.estado = {"pos": {"x": 0, "y": 0, "z": 0}, "hora": 6.5, "moedas": {"Currency.Credits": 5000}, "chao": True}
        self.cmd, self.avisos, self.cards, self.reserva_ok, self.salvar_pendente = [], [], [], True, False
        animais = {i: {"especie": VEADO, "sexo": 0 if i == 1 else 1, "idade_dias": 1000, "bando": 7, "potencial": 50} for i in range(1, 6)}
        animais[9] = {"especie": URSO, "sexo": 0, "idade_dias": 900, "bando": None, "potencial": 80}
        self.pop = {"animais": animais}

    def nivel(self): return "Colorado_BlockOut"
    def em_reserva(self): return self.reserva_ok
    def caminho(self, n): return os.path.join(self.cfg["pasta_mod"], n)
    def pop_aqui(self, nv=None): return self.pop
    def alvo_de_missao(self, i, pos=None): return {"id": 1} if str(i) == str(getattr(self, "alvo", None)) else None
    def avisar(self, texto, **k): self.avisos.append((texto, k))
    def cards_meio_por(self, cards, **k): self.cards.append(cards); return True

    def enviar_comando(self, l): self.cmd += l; return True


def ciclo(a, s=1.0):
    """Passa `s` segundos no relógio do app."""
    RELOGIO[0] += s
    a.cuidar_cameras()


RELOGIO = [time.time()]
cameras.time.time = lambda: RELOGIO[0]
SIM = {}
simulacao.bichos = lambda c, validade=30: SIM
simulacao.andando = lambda b, agora=None: b.get("mudou") is not None and RELOGIO[0] - b["mudou"] <= 120


def bicho(x, y, rumo=None, mudou=True):
    r = [(x, y)]
    if rumo:
        r += [(x - math.cos(rumo) * 7000 * k, y - math.sin(rumo) * 7000 * k) for k in (1, 2, 3)]
    return {"x": x, "y": y, "mudou": RELOGIO[0] if mudou else None, "visto": RELOGIO[0], "rastro": r, "desde": RELOGIO[0] - 999}


def png(a, ref, claro):
    os.makedirs(a.caminho("cameras"), exist_ok=True)
    Image.new("RGB", (960, 540), (120, 130, 90) if claro else (4, 5, 9)).save(a.caminho(f"cameras/{ref}.png"))
    for q in ("ir", "flash"):
        Image.linear_gradient("L").resize((960, 540)).convert("RGB").save(a.caminho(f"cameras/{ref}_{q}.png"))


def por(a, x=0.0, y=0.0, yaw=0.0, **k):
    r = a._cam_por(k)
    if not r["ok"]:
        return r
    ref = a.cmd[-1].split()[1]
    a.cam_lugar({"ref": ref, "ok": True, "x": x, "y": y, "z": 110.0, "yaw": yaw, "pitch": -3.0, "apoio": "arvore", "chao": 0.0})
    return r


def pedidos(a): return [c for c in a.cmd if c.startswith("camera_foto") and not c.endswith("teste")]


try:
    a = App()
    a.escrever_cameras_jogo()
    confere(not os.path.isfile(a.caminho("cameras_jogo.txt")), "quem nunca usou câmera não ganha arquivo na pasta do mod")
    confere(not a._cam_por({})["ok"], "sem câmera no estoque, F5 não põe nada")
    # compra
    r = a.acao_camera({"acao": "comprar", "tipo": "sinal"})
    confere(r["ok"] and a.cmd[-1] == f"cobrar 700 {r['ref']}" and a.cam_dados()["estoque"]["sinal"] == 0, "compra: cobra $700 e espera o jogo confirmar")
    a.cam_compra({"ref": r["ref"], "ok": True})
    confere(a.cam_dados()["estoque"]["sinal"] == 1, "compra confirmada: entra no estoque")
    a.cam_compra({"ref": r["ref"], "ok": True})
    confere(a.cam_dados()["estoque"]["sinal"] == 1, "a mesma compra não entra duas vezes")
    r = a.acao_camera({"acao": "comprar", "tipo": "simples"})
    a.cam_compra({"ref": r["ref"], "ok": False})
    confere(a.cam_dados()["estoque"]["simples"] == 0, "compra recusada pelo jogo não entra")
    a.estado["moedas"]["Currency.Credits"] = 100
    confere(not a.acao_camera({"acao": "comprar", "tipo": "simples"})["ok"], "sem créditos não compra")
    # pôr
    confere(por(a, yaw=0.0)["ok"], "põe a câmera (usa a que tem no estoque)")
    cam = a.cam_lista()[0]
    confere(cam["tipo"] == "sinal" and cam["nome"] == "Câmera 1" and a.cam_dados()["estoque"]["sinal"] == 0, "saiu do estoque e ganhou nome")
    with open(a.caminho("cameras_jogo.txt"), encoding="utf-8") as f:
        linhas = f.read().split("\n")
    confere(linhas[0].endswith(" Colorado_BlockOut") and len(linhas[1].split("\t")) == 10, "arquivo do mod: cabeçalho com o mapa e 10 campos")
    for _ in range(6):
        ciclo(a)
    confere(any(c.startswith("camera_foto") and c.endswith(" teste") for c in a.cmd), "foto de teste pedida depois de pôr")
    ref = a._cam_trab["ref"]
    png(a, ref, True)
    a.cam_foto_evento({"ref": ref, "ok": True, "arquivo": ref + ".png", "bichos": [], "hora": 6.6})
    confere(len(cam["fotos"]) == 1 and cam["fotos"][0]["teste"] and not cam["fotos"][0]["ir"], "foto de teste guardada, colorida de dia")
    arq = os.path.join(a.cam_pasta(), cam["fotos"][0]["arq"])
    confere(os.path.getsize(arq) < 250000 and Image.open(arq).size == (960, 580) and not os.listdir(a.caminho("cameras")), "JPG leve, com a faixa, e os PNG do jogo apagados")
    # gatilho: parado longe não; vindo na direção sim; indo embora não
    SIM.update({1: bicho(20000, 0, mudou=False)})
    ciclo(a)
    confere(not pedidos(a), "bicho a 180 m não acorda a câmera")
    SIM[1] = bicho(12000, 0, rumo=0.0)
    ciclo(a)
    confere(not pedidos(a), "bicho perto, mas indo embora, não acorda")
    SIM[1], SIM[2] = bicho(12000, 0, rumo=math.pi), bicho(12500, 500, rumo=math.pi)
    ciclo(a)
    confere(len(pedidos(a)) == 1 and set(pedidos(a)[0].split()[-1].split(",")) == {"1", "2"}, "bando vindo para a frente da câmera: uma foto, com os bichos dele")
    ref = a._cam_trab["ref"]
    png(a, ref, False)
    a.cam_foto_evento({"ref": ref, "ok": True, "arquivo": ref + ".png", "bichos": [{"id": "1", "especie": VEADO, "dist": 12}, {"id": "2", "especie": VEADO, "dist": 14}], "hora": 6.7})
    f = cam["fotos"][-1]
    confere(f["ir"] and f["n"] == 2 and f["especie"] == VEADO and f["machos"] == ["1"] and f["motivo"] == "nova", "foto da noite em infravermelho, com espécie, quantos e o macho")
    confere(len(a.avisos) == 2 and "Espécie nova" in a.avisos[-1][0] and not a.avisos[-1][1].get("falar"), "espécie nova: um aviso, sem voz")
    ciclo(a)
    confere(len(pedidos(a)) == 1, "a mesma passagem não pede outra foto")
    SIM.clear()
    SIM[3] = bicho(90000, 90000)
    ciclo(a, 300)
    confere(len(cam["passagens"]) == 1 and cam["passagens"][0]["n"] == 2 and cam["passagens"][0]["foto"], "a passagem fechou e foi para o relatório")
    # foto que não enquadrou: só conta se o bicho chegou mesmo perto
    SIM[1] = bicho(12000, 0, rumo=math.pi)
    ciclo(a)
    a.cam_foto_evento({"ref": a._cam_trab["ref"], "ok": False, "motivo": "quadro", "perto_m": 80})
    SIM.pop(1)
    ciclo(a, 300)
    confere(len(cam["passagens"]) == 1, "bicho que não chegou a passar não entra no relatório")
    SIM[1] = bicho(12000, 0, rumo=math.pi)
    ciclo(a)
    a.cam_foto_evento({"ref": a._cam_trab["ref"], "ok": False, "motivo": "quadro", "perto_m": 20})
    SIM.pop(1)
    ciclo(a, 300)
    confere(len(cam["passagens"]) == 2 and not cam["passagens"][1]["foto"], "passou perto sem dar foto: entra no relatório")
    # limite do dia
    for k in range(3):
        cam["fotos"].append({"arq": f"x{k}_1.jpg", "dia": 5, "ts": 0})
    confere(not a._cam_cabe(cam, None) and a._cam_cabe(cam, "alvo"), "4 fotos comuns no dia; as 2 últimas ficam para o que importa")
    a.cfg["cameras_fotos_dia"] = 12
    confere(a._cam_cabe(cam, None), "o número de fotos por dia muda nos Ajustes")
    a.cfg.pop("cameras_fotos_dia")
    # o que importa
    a.alvo = 3
    confere(a._cam_motivo(cam, ["3"], VEADO) == "alvo", "alvo de missão")
    a.alvo = None
    a.dados["marcados"] = {"4": {}}
    confere(a._cam_motivo(cam, ["4"], VEADO) == "marcado" and a._cam_motivo(cam, ["5"], VEADO) is None, "animal marcado; e bicho comum sem motivo")
    cam["especies"].append(URSO)
    confere(a._cam_motivo(cam, ["9"], URSO) == "predador", "predador comum usa a foto guardada, sem aviso")
    a.dados["missoes"] = [{"status": "ativa", "grupo": "urso", "cond": {}}]
    confere(a._cam_motivo(cam, ["9"], URSO) == "pedido", "predador que um contrato pede: com aviso")
    # dia novo: relatório e validade
    a.dados["dia_jogo"] = 6
    ciclo(a)
    rel = cam["relatorios"][-1]
    confere(rel["dia"] == 5 and "2 passagens (6h30 e 6h30), até 2 juntos" in rel["texto"], "relatório do dia: " + rel["texto"])
    cam["passagens"] += [{"dia": 6, "hora": 6.6, "ts": 1, "especie": VEADO, "n": 1, "machos": ["1"]}]
    confere("2º dia seguido, sempre perto das 6h3" in cameras.texto_relatorio(cam, 6), "relatório reconhece o mesmo macho: " + cameras.texto_relatorio(cam, 6))
    cam["fotos"][1]["fav"] = True
    n = len(cam["fotos"])
    a.dados["dia_jogo"] = 13
    ciclo(a)
    confere(len(cam["fotos"]) == 2 and n > 2 and any(f.get("fav") for f in cam["fotos"]), "depois de 7 dias saem as velhas; ficam a favorita e a de teste")
    confere(not a.acao_camera({"acao": "favorita", "id": cam["id"], "arq": "../config.json"})["ok"], "nome de foto inventado não passa")
    # simples: escondida até recolher
    a.cam_dados()["estoque"]["simples"] = 1
    por(a, x=50000.0)
    s = a.cam_lista()[1]
    s["fotos"].append({"arq": "s_1.jpg", "dia": 13, "ts": 1, "hora": 7, "nova": True, "especie": VEADO, "n": 1})
    s["relatorios"].append({"dia": 12, "texto": "x"})
    ts = next(c for m in a.cameras_tela()["mapas"] for c in m["cameras"] if c["id"] == s["id"])
    confere(not ts["fotos"] and not ts["relatorios"] and next(c for c in a.cameras_resumo()["lista"] if c["id"] == s["id"])["novas"] == 0, "simples: o app não mostra nada antes de ele ir buscar")
    confere(not a.acao_camera({"acao": "recolher", "id": s["id"]})["ok"] and not a.acao_camera({"acao": "tirar", "id": s["id"]})["ok"], "de longe não recolhe nem tira")
    a.cam_tecla({"camera": s["id"], "acao": "fotos"})
    ts = next(c for m in a.cameras_tela()["mapas"] for c in m["cameras"] if c["id"] == s["id"])
    confere(len(ts["fotos"]) == 1 and len(ts["relatorios"]) == 1 and a.cards and a._cam_abrir["id"] == s["id"], "tecla E: recolhe, mostra o card no jogo e abre no app")
    a.cam_tecla({"camera": s["id"], "acao": "tirar"})
    confere(a.cam_dados()["estoque"]["simples"] == 1 and len(a.cam_lista()) == 1 and s["fotos"], "segurar E: volta ao estoque e as fotos ficam")
    # com sinal e só a foto de teste: o card do jogo não fala em "foto nova" (ela não aparece nele)
    cam["fotos"][:] = [{"arq": "t.jpg", "dia": 13, "ts": 2, "hora": 5, "nova": True, "teste": True, "colhida": True}]
    cam["passagens"], cam["relatorios"] = [], []
    a.cards, a._cam_card_em = [], 0
    a.cam_tecla({"camera": cam["id"], "acao": "fotos"})
    confere(a.cards and a.cards[-1][0][1]["linhas"] == ["Ainda não passou ninguém por aqui."], "tecla E só com a foto de teste: o card diz que ninguém passou")
    # limites
    a.cam_dados()["estoque"]["simples"] = 20
    for k in range(12):
        por(a, x=100000.0 + k * 10000)
    confere(len(a.cam_lista()) == 10 and not a._cam_por({})["ok"], "no máximo 10 por mapa")
    a.reserva_ok = False
    confere(not a._cam_por({})["ok"] and a.cameras_resumo()["lista"] == [], "fora da reserva não põe")
    a.reserva_ok = True
    a.cfg["cameras_ligadas"] = False
    a.escrever_cameras_jogo()
    with open(a.caminho("cameras_jogo.txt"), encoding="utf-8") as f:
        confere(len(f.read().strip().split("\n")) == 1, "desligar em Ajustes tira todas do jogo sem perder nada")
    confere(len(a.cam_lista()) == 10, "e elas continuam no app")
    # card do jogo
    im = cameras.desenhar_card({"nome": "Câmera 1", "linhas": ["2 fotos novas.", "Hoje: Veado: 1 passagem (6h30)."], "pe": "NO APP",
                                "fotos": [{"caminho": arq}] * 4}, cameras.WEB_DIR)
    im.save(os.path.join(tempfile.gettempdir(), "card_camera.png"))
    confere(im.width > 600 and im.height > 500, "card com as fotos desenhado")
    # ---- 28/12: nenhuma foto em 5 dias do jogo
    PATO = "Animals.Types.Bird.Duck.Black"

    def nova(yaw=0.0):
        SIM.clear()
        b = App()
        b.cam_dados()["estoque"]["sinal"] = 1
        por(b, yaw=yaw)
        b.__dict__["_cam_fila"] = []
        return b, b.cam_lista()[0]

    def falhou(b, m="quadro", perto=53):
        b.cam_foto_evento({"ref": b._cam_trab["ref"], "ok": False, "motivo": m, "perto_m": perto, "achados": 0})

    # tenta de novo enquanto o bando está ali
    b, c1 = nova()
    SIM[1] = bicho(12000, 0, rumo=math.pi)
    ciclo(b)
    confere(len(pedidos(b)) == 1 and pedidos(b)[0].split()[7] == "90", "bicho ainda chegando: o mod espera 90 s")
    falhou(b)
    SIM[1] = bicho(1500, 0, mudou=False)
    ciclo(b, 5)
    confere(len(pedidos(b)) == 1, "a foto que não saiu não é repetida na hora")
    ciclo(b, 20)
    confere(len(pedidos(b)) == 2 and pedidos(b)[1].split()[7] == "60", "bando parado na frente: tenta de novo")
    for _ in range(12):
        if b._cam_trab:
            falhou(b)
        ciclo(b, 200)
    confere(len(pedidos(b)) == cameras.TENTATIVAS, "no máximo 5 tentativas por passagem")
    b, c1 = nova()
    SIM[1] = bicho(1500, 0, mudou=False)
    ciclo(b)
    for _ in range(8):
        falhou(b, "calmo", None)
        ciclo(b, 20)
    confere(len(pedidos(b)) == 9, "o jogo carregando não gasta tentativa")
    # perto do caçador: posição exata, com aves e pequenos
    import json as js

    class Cache:
        def json(self, arq, padrao):
            try:
                with open(arq, encoding="utf-8") as f_:
                    return js.load(f_)
            except OSError:
                return padrao

    def vivos(b, *l):
        with open(b.caminho("animais.json"), "w", encoding="utf-8") as f_:
            js.dump({"ts": RELOGIO[0], "animais": [dict({"id": i, "x": x, "y": y, "especie": e}, **k) for i, x, y, e, k in l]}, f_)
    b, c1 = nova()
    b.cache = Cache()
    vivos(b, (700, -1500, 0, PATO, {}), (701, 1500, 3000, PATO, {}), (702, 1200, 0, PATO, {"comp": "Flying"}))
    ciclo(b)
    confere(not pedidos(b), "pato atrás, de lado ou voando não dispara")
    vivos(b, (700, 1500, 100, PATO, {}), (701, 1600, -100, PATO, {}))
    ciclo(b)
    confere(len(pedidos(b)) == 1 and set(pedidos(b)[0].split()[-1].split(",")) == {"700", "701"}, "dois patos na frente, perto do caçador: um pedido com os dois")
    ref = b._cam_trab["ref"]
    png(b, ref, True)
    b.cam_foto_evento({"ref": ref, "ok": True, "arquivo": ref + ".png", "bichos": [{"id": "700", "especie": PATO, "dist": 14}], "hora": 9})
    confere(c1["fotos"][-1]["especie"] == PATO and c1["passagens"][-1]["foto"], "a foto do pato entra com a espécie, mesmo fora do censo")
    vivos(b, (1, 4500, 0, VEADO, {}))
    ciclo(b)
    confere(len(pedidos(b)) == 1, "veado parado a 45 m, posição exata: não gasta tentativa")
    vivos(b, (1, 4000, 0, VEADO, {}))
    ciclo(b, 2)
    confere(len(pedidos(b)) == 2, "andando para a câmera, já perto: pede a foto")
    RELOGIO[0] += 60
    confere(b._cam_vivos(RELOGIO[0]) == {}, "lista velha do mod não vale")
    os.remove(b.caminho("animais.json"))
    # relatório sai certo quando o dia vira com o bando ainda ali
    b, c1 = nova()
    SIM.update({i: bicho(1500, 0) for i in (1, 2, 3, 4)})
    ciclo(b)
    b.dados["dia_jogo"] = 6
    ciclo(b)
    confere("até 4 juntos" in c1["relatorios"][-1]["texto"], "dia virou com o bando na frente: " + c1["relatorios"][-1]["texto"])
    SIM.clear()
    SIM[3] = bicho(90000, 90000)
    ciclo(b, 300)
    confere(len(c1["passagens"]) == 1, "e a passagem não entra duas vezes")
    c1["relatorios"][-1]["texto"] = cameras.NINGUEM
    confere("4 juntos" in b.cameras_tela()["mapas"][0]["cameras"][0]["relatorios"][0]["texto"], "relatório antigo errado aparece corrigido")
    # passar o tempo
    b, c1 = nova()
    SIM[3] = bicho(90000, 90000)
    b.estado["hora"] = 18.0
    ciclo(b)
    velho = [(50000.0, 0.0), (57000.0, 0.0)]
    simulacao._estado(b).update(nivel="Colorado_BlockOut", trilhas_hist=[(RELOGIO[0] - 60, {1: velho, 2: [(1000.0, 0.0), (1000.0, 7000.0)]})])
    b.estado["hora"], b.dados["dia_jogo"] = 6.2, 6
    ciclo(b)
    confere(b._cam_pulo and b._cam_pulo["de"] == 18.0, "o relógio pulou: olha os rastros depois")
    novo = {1: [(-9000.0, 0.0), (-2000.0, 100.0), (5000.0, 100.0)] + velho, 2: [(1000.0, 0.0), (1000.0, 7000.0)], 9: [(1000.0, 0.0)] * 2}
    simulacao._estado(b)["trilhas"] = (RELOGIO[0] + 20, novo)
    ciclo(b, 40)
    confere([(p["especie"], p["n"], p["hora"]) for p in c1["passagens"]] == [(VEADO, 1, None)], "só conta quem tem ponto novo passando ali (o 2 já estava antes, o 9 não tem rastro de antes)")
    t = cameras.texto_relatorio(c1, 6)
    confere(t.startswith("Enquanto o tempo passava (18h00 às 6h12): "), "relatório: " + t)
    ciclo(b, 5)
    confere(len(c1["passagens"]) == 1 and b._cam_pulo is None, "e olha uma vez só")
    b.estado["hora"] = 6.25
    ciclo(b, 40)
    confere(b._cam_pulo is None, "o relógio andando normal não é pulo")
    # aviso de zona só de ave
    b, c1 = nova()
    b.zonas_ro = lambda: [{"x": 4000, "y": 0, "especie": PATO}, {"x": -4000, "y": 0, "especie": VEADO}]
    confere(b._cam_so_pequenos(c1) and b.cameras_tela()["mapas"][0]["cameras"][0]["so_pequenos"], "câmera virada só para zona de pato: a tela avisa")
    b.zonas_ro = lambda: [{"x": 4000, "y": 0, "especie": PATO}, {"x": 4000, "y": 500, "especie": VEADO}]
    confere(b._cam_so_pequenos(c1) is None, "com zona de veado na mira, não avisa")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
# ---- 29/12: registro de todos os bichos em volta, de qualquer espécie, com o que faltou para a foto
import shutil  # noqa: E402
import subprocess  # noqa: E402
T_ = "Animals.Types."


def b_(id_, esp, porque, dist, lado, esperado=True):
    return {"id": str(id_), "especie": T_ + esp, "porque": porque, "dist": dist, "lado": lado, "esperado": esperado}


REG = {"motivo": "quadro", "bichos": [b_(1, "Bird.Duck.Black", "fora", 24, -150), b_(2, "Bird.Duck.Black", "fora", 28, 160), b_(3, "Bear.Black", "fora", 26, 90),
                                      b_(4, "Elk", "longe", 41, 5, False), b_(5, "Rabbit.CottonTail.Colorado", "tapado", 9, 3, False)]}
txt = cameras.texto_tentativa(REG)
confere("(2): atrás da câmera, a 24 m" in txt and "de lado da câmera, a 26 m" in txt and "na frente, mas longe: a 41 m" in txt and "a 9 m, com algo tapando" in txt,
        f"registro em palavras, da ave ao uapiti ({txt})")
confere("2 que o app esperava não apareceram" in cameras.texto_tentativa({"motivo": "quadro", "bichos": [], "nao_nasceram": 2})
        and cameras.texto_tentativa({"motivo": "quadro", "bichos": []}) == "Nenhum animal a menos de 60 m.", "registro: quem não nasceu e lugar vazio")
with tempfile.TemporaryDirectory() as PASTA2:
    def responde(app, vistos, **k):
        app.cam_foto_evento(dict({"ref": app._cam_trab["ref"], "ok": False, "motivo": "quadro", "perto_m": 20, "vistos": vistos, "em_volta": len(vistos), "segundos": 90}, **k))
    b, c1 = nova()
    b.cache = Cache()
    vivos(b, (700, -3000, 0, PATO, {}))
    ciclo(b)
    vivos(b, (700, -2700, 0, PATO, {}))
    ciclo(b, 2)
    if not pedidos(b):
        vivos(b, (700, 1500, 0, PATO, {}))
        ciclo(b, 2)
    n0 = len(pedidos(b))
    responde(b, [b_(700, "Bird.Duck.Black", "fora", 20, 170), b_(9, "Bear.Black", "longe", 40, 2, False)])
    ciclo(b, 2)
    confere(n0 == 1 and not c1["passagens"] and len(c1["registros"]) == 1 and len(c1["registros"][0]["bichos"]) == 2,
            "pato atrás da câmera: fica no registro (com o urso que ninguém esperava), mas não vira passagem")
    ciclo(b, 100)
    a_ = next(iter(b._cam_abertas.values()))
    confere(b._cam_so_frente(c1) == [PATO] and b._cam_so_frente(dict(c1, yaw=90.0)) == [], "a câmera aprende que esta espécie só anda atrás dela, até ser virada")
    for x_ in (-3000, -2700, -2400):                # andando rumo à câmera, por trás dela
        vivos(b, (700, x_, 0, PATO, {}))
        ciclo(b, 2)
    confere(len(pedidos(b)) == n0 and a_["so_aqui"] and cameras.situacao_viva(c1, b._cam_viv[700]) == "vem", "ficaram atrás: não gasta tentativa de novo só porque andaram")
    b._cam_abertas.clear()
    for x_ in (-3000, -2700, -2400):
        vivos(b, (700, x_, 0, PATO, {}))
        ciclo(b, 2)
    confere(len(pedidos(b)) == n0, "outra passagem no mesmo dia, ainda por trás: a câmera não perde tempo")
    vivos(b, (700, 1500, 0, PATO, {}))
    ciclo(b, 2)
    confere(len(pedidos(b)) == n0 + 1, "chegou na frente: pede a foto")
    responde(b, [b_(700, "Bird.Duck.Black", "tapado", 15, 2)])
    ciclo(b, 2)
    confere(len(c1["passagens"]) == 1, "esteve na frente, tapado: é passagem, mesmo sem foto")
    tela = next(c for m in b.cameras_tela()["mapas"] for c in m["cameras"] if c["id"] == c1["id"])
    confere(c1["passagens"][0]["n"] == 1, "conta só quem esteve na frente")
    b, c1 = nova()
    b.cache = Cache()
    vivos(b, (700, 1500, 0, PATO, {}), *[(i, -3000 - i, 100, PATO, {}) for i in range(701, 709)])
    ciclo(b)
    vivos(b, (700, 1500, 0, PATO, {}), *[(i, -2700 - i, 100, PATO, {}) for i in range(701, 709)])
    ciclo(b, 2)
    vivos(b, (700, 1500, 0, PATO, {}), *[(i, -2400 - i, 100, PATO, {}) for i in range(701, 709)])
    ciclo(b, 2)
    a_ = next(iter(b._cam_abertas.values()))
    confere(len(a_["ids"]) == 9 and c1["passagens"][0]["n"] == 1, f"um pato na frente e oito vindo por trás: passagem de um ({len(a_['ids'])}, {c1['passagens'][0]['n']})")
    confere(len(tela["registros"]) == 2 and "tapando" in tela["registros"][0]["texto"], "a tela mostra as tentativas, da mais nova para a mais velha")
    b, c1 = nova()
    SIM[1] = bicho(1500, 0, mudou=False)
    ciclo(b)
    responde(b, [])
    confere(c1["registros"][0]["nao_nasceram"] == 1 and "não apareceu" in cameras.texto_tentativa(c1["registros"][0]), "lista vazia do mod: o esperado não nasceu")
    # detalhes da foto: espécie, sexo, idade aproximada, zona e tempo no lugar
    b, c1 = nova()
    b.cache = Cache()
    b.zonas_ro = lambda: [{"x": c1["x"] + 1500, "y": c1["y"], "tipo": "Drinking", "especie": VEADO}, {"x": c1["x"] - 900, "y": c1["y"], "tipo": "Sleeping", "especie": T_ + "Bear.Black"}]
    x0, y0 = c1["x"], c1["y"]
    b.estado["hora"] = 17.5
    PATOS = {"sexo": 1, "idade_dias": 900, "faixa_idade": 3}
    vivos(b, (701, x0 + 30000, y0, PATO, PATOS))
    ciclo(b)
    for _ in range(35):
        vivos(b, (701, x0 + 30000, y0, PATO, PATOS))
        ciclo(b, 2)
    vivos(b, (701, x0 + 1500, y0, PATO, PATOS), (702, x0 + 1700, y0 + 100, PATO, {"sexo": 0, "faixa_idade": 1, "idade_dias": 200}))
    ciclo(b, 2)
    ref = b._cam_trab["ref"]
    png(b, ref, True)
    b.cam_foto_evento({"ref": ref, "ok": True, "arquivo": ref + ".png", "hora": 9, "vistos": [], "em_volta": 0,
                       "bichos": [{"id": "701", "especie": PATO, "dist": 15}, {"id": "702", "especie": PATO, "dist": 17}]})
    for _ in range(300):
        vivos(b, (701, x0 + 1500, y0 + 2500, PATO, PATOS))             # saiu da foto, mas continua na zona
        ciclo(b, 2)

    def det():
        return dict(next(c for m in b.cameras_tela()["mapas"] for c in m["cameras"] if c["id"] == c1["id"])["fotos"][0]["detalhes"])
    d_ = det()
    confere(d_.get("Sexo") == "1 macho e 1 fêmea" and d_.get("Idade aproximada") == "1 adulta e 1 jovem" and "(2)" in d_["Espécie"], f"detalhes: espécie, sexo e idade em faixa ({d_})")
    confere("900" not in str(d_) and " anos" not in str(d_), "detalhes: a idade certa não aparece")
    confere(d_.get("Zona", "").startswith("Descanso de urso-negro, a 9 m"), f"detalhes: sem zona da espécie, vale a mais perto ({d_.get('Zona')})")
    confere(d_.get("Tempo no lugar") == "Cerca de 40 min (chegou às 17h30), e ainda está lá", f"detalhes: tempo do jogo, contando fora da foto ({d_.get('Tempo no lugar')})")
    vivos(b)
    ciclo(b, 250)
    confere(det()["Tempo no lugar"] == "Cerca de 40 min (chegou às 17h30)" and [e["id"] for e in c1["estadias"]] == ["702", "701"] or [e["id"] for e in c1["estadias"]] == ["701"],
            f"foi embora: fecha o tempo e guarda a visita no registro interno ({c1.get('estadias')})")
    confere(cameras.detalhes_foto({"teste": True, "quem": [{"especie": PATO}]}) == [] and cameras.detalhes_foto({"especie": PATO}) == [], "foto de teste e foto antiga: sem detalhes")
    confere(cameras.tempo_no_lugar({"ficou_s": 900, "chegou_h": None, "no_lugar": False}) == "pelo menos 1 h", "já estava lá quando o app abriu: não inventa a hora de chegada")
    confere(cameras.detalhes_foto({"quem": [{"especie": VEADO, "sexo": 0, "idade": "maduro"}], "zona": {"tipo": "Drinking", "especie": VEADO, "dist": 15}})[1:]
            == [["Sexo", "Macho"], ["Idade aproximada", "Maduro"], ["Zona", "Bebida, a 15 m da câmera"]], "detalhes de um veado sozinho na zona dele")
    confere(dict(cameras.detalhes_foto({"quem": [{"especie": VEADO, "sexo": 0, "idade": "jovem"}] * 2 + [{"especie": VEADO, "sexo": 1, "idade": "maduro"}]}))["Idade aproximada"]
            == "2 jovens e 1 madura", "detalhes: plural e feminino certos")
    # onde o bicho está na foto e as sombras em volta dele
    x_, y_, r_f = cameras.lugar_na_foto({"lado": 26, "alto": 0, "dist": 9}, 960, 540)
    confere(round(x_) == 960 and round(y_) == 270 and cameras.lugar_na_foto({"dist": 9}, 960, 540) is None, "lugar na foto: 26° é a borda; mod antigo, sem ângulo, não mexe")
    from PIL import Image as Im
    cena_ = Im.new("RGB", (960, 540), (120, 140, 60))
    cena_.paste((12, 10, 9), (380, 180, 580, 400))
    cl = cameras.clarear_bicho(cena_, cameras.lugar_na_foto({"lado": 0, "alto": 0, "dist": 4}, 960, 540))
    confere(cl.getpixel((480, 290))[0] > 25 and cl.getpixel((20, 20)) == (120, 140, 60) and cameras.clarear_bicho(Im.new("RGB", (960, 540), (120,) * 3), (480, 270, 200)).getpixel((480, 270)) == (120,) * 3,
            "bicho escuro contra a luz: clareia só ele; bem iluminado: não mexe")
    # o script do mod de verdade, com bichos de mentira
    lua = next((c for c in ("lua5.4", "lua") if shutil.which(c)), None)
    if lua and os.name != "nt":
        fonte = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "cameras.lua"), encoding="utf-8").read()
        corte = fonte.rindex("return M")
        arq_l = os.path.join(PASTA2, "t.lua")
        with open(arq_l, "w", encoding="utf-8") as f_:
            f_.write(fonte[:corte] + '''
if _VERSION == "Lua 5.1" then local a1, a2 = math.atan, math.atan2; math.atan = function(y, x) return x and a2(y, x) or a1(y) end end
local parede = {}
LG = { ok = function() return true end, livre = function(_, _, q) return parede[q.X] and 0.3 or 1 end }
local function a(id, esp, x, y, z) return { EcoSimCreatureId = id, SpeciesTag = { TagName = { ToString = function() return esp end } },
    K2_GetActorLocation = function() return { X = x, Y = y, Z = z or 0 } end } end
local cena
function FindAllOf() return cena end
F = { x = 0, y = 0, z = 0, yaw = 0, pitch = 0, fx = 1, fy = 0, fz = 0, ids = { ["1"] = true, ["2"] = true, ["7"] = true } }
parede[901] = true
cena = { a(1, "pato", -2400, 100), a(2, "urso", 0, 2570), a(3, "uapiti", 4000, 0), a(4, "coelho", 901, 0), a(5, "veado", 1500, 100), a(6, "lobo", 7000, 0),
         a(8, "aguia", 500, 0, 900) }
local v = noQuadro({})
cena[1] = a(1, "pato", 3000, 0)          -- veio para a frente, ainda longe: vale o melhor momento
noQuadro({}); cena[1] = a(1, "pato", -500, 0); noQuadro({})
local l, n = registro()
print(#v, v[1].id, n)
for _, b in ipairs(l) do print(b.id, b.especie, b.esperado, b.porque, b.dist, b.lado) end
-- o flash aponta para o bicho: gira o eixo da frente (1,0,0) pela rotação pedida
LG.tf = function() return {} end
function StaticFindObject() end
local giro
local luz = setmetatable({}, { __index = function() return function() end end })
F.bichos = { { dist = 9, lado = 18, alto = -4 } }
ligarFlash({ AddComponentByClass = function(_, _, _, t) giro = t.Rotation; return luz end })
local x, y, z, w = giro.X, giro.Y, giro.Z, giro.W
local fx, fy, fz = 1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)
print("flash", math.floor(math.deg(math.atan(fy, fx)) + 0.5), math.floor(math.deg(math.asin(fz)) + 0.5), math.floor((x*x+y*y+z*z+w*w) * 1000 + 0.5))
print("foto", v[1].lado, v[1].alto)
-- comedouro a 10 m, 6 graus de lado: quem está nele anda até a frente da lente
LG.distancia = function(q, x, y) return math.sqrt((q.X - x) ^ 2 + (q.Y - y) ^ 2) end
LG.apagar = function() end
local passos, quadros, fim_ = 0, 0, nil
CD = { escolher = function(b) return { esp = "pato", d = 1900, chegou = 1, animais = { { nome = "a", x = 2500, y = 1200, d = 1900, certo = b.ids["1"] }, { nome = "b", x = 1000, y = 9000, d = 9000 },
    { nome = "c", x = 0, y = 1500, d = 1800, chegou = true } } } end, passo = function() passos = passos + 1; return fim_ end, quadro = function() quadros = quadros + 1 end }
F.guia = { x = 1000, y = 100, z = -50, ids = F.ids }
local log = 0
guiar({ log = function() log = log + 1 end }); guiar({ log = function() log = log + 1 end })
local as = F.guia.h.animais
guiaEm = -9; M.quadro()
local em_foto = true
for _, p in ipairs(as) do local g = math.abs(math.deg(math.atan(p.alvo.Y, p.alvo.X))); if g > 15 or p.alvo.X < 800 or p.alvo.X > 1200 or p.chegou then em_foto = false end end
print("guia", #as, log, em_foto, passos, quadros, F.guia.h.chegou)
fim_, guiaEm = "susto", -9; M.quadro(); F.guia.em = nil; guiar({ log = function() log = log + 1 end })
print("susto", F.guia.h, F.guia.fim, log)
F.guia = { x = 1000, y = 100, z = -50, ids = {} }; guiar({ log = function() end }); print("outro", F.guia.h)
''')
        r_ = subprocess.run([lua, arq_l], capture_output=True, text=True)
        linhas = [x.split("\t") for x in r_.stdout.strip().split("\n")]
        por_id = {x[0]: x[1:] for x in linhas[1:]}
        confere(por_id.pop("flash", None) == ["18", "3", "1000"], "mod: o flash mira no bicho da borda, um pouco acima dele")
        confere([round(float(q), 1) for q in por_id.pop("foto", [0, 0])] == [3.8, 0.0], "mod: manda onde o bicho está na foto")
        GG = por_id.pop("guia", None)
        confere(GG == ["2", "1", "true", "1", "1", "nil"], f"mod: quem está no comedouro vai para a frente da câmera; quem está longe dele, não ({GG})")
        confere(por_id.pop("susto", None) == ["nil", "susto", "1"] and por_id.pop("outro", None) == ["nil"], "mod: assustou, solta e não insiste; bicho que o app não viu ali não é levado")
        confere(not r_.stderr and linhas[0] == ["1", "5", "6"], f"mod: só o veado está na foto, seis no registro ({r_.stderr[:200] or linhas[0]})")
        confere(por_id.get("1", [0] * 5)[2] == "longe" and por_id["1"][3] in ("30.0", "30") and por_id["2"][2] == "fora" and por_id["2"][4] == "90" and por_id["3"][2] == "longe"
                and por_id["4"][2] == "tapado" and por_id["5"][2] == "na_foto" and por_id["8"][2] == "altura" and "6" not in por_id,
                f"mod: motivo certo para cada um ({por_id})")
        confere([x[0] for x in linhas[1:3]] == ["2", "1"], "mod: os esperados vêm primeiro, do mais perto")

# ---------------------------------------------------------------- 30/12: câmera virada para um comedouro
SIM.clear()
a = App()
a.dados["cameras_trilha"] = {"estoque": {"sinal": 3}}
por(a, 0, 0, 0)
cam = a.cam_lista()[0]
a.comedouro_ligado = lambda: True
isca = {"x": 1500.0, "y": 0.0, "z": -50.0, "resta_h": 40.0}
a.comedouros = lambda: [isca]
SIM[1] = bicho(5800.0, 0.0, mudou=False)              # parado comendo; o último ponto do rastro ficou a 43 m do comedouro
a.cmd.clear()
ciclo(a, 2)
ciclo(a, 2)
confere(len(pedidos(a)) == 1 and pedidos(a)[0].endswith(" 90 1 1500.0 0.0 -50.0"), "comedouro na mira: fotografa quem está parado comendo e diz ao mod onde fica a comida")
isca["resta_h"] = 0.0
RELOGIO[0] += 3600
a.cmd.clear()
a.__dict__.pop("_cam_abertas", None)
ciclo(a, 2)
ciclo(a, 2)
confere(not pedidos(a), "comedouro vazio: a mesma leitura não pede foto")
isca.update(resta_h=40.0, x=-1500.0)
ciclo(a, 2)
ciclo(a, 2)
confere(not pedidos(a), "comedouro atrás da câmera: não pede foto por causa dele")

print("FALHAS:", len(falhas))
sys.exit(1 if falhas else 0)
