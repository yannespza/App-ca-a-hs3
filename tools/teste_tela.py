"""Painel do app e mini-mapa desenhados dentro do jogo (bridge/tela_jogo.py, Scripts/painel_tela.lua e o ControleTela de
bridge/mochila_jogo.py, 26/12). Sem navegador: a página é de mentira. Com o programa lua instalado, o script do mod
roda de verdade num jogo de mentira (tools/jogo_falso_painel.lua) e conversa com o app pelos arquivos de cards.
python tools/teste_tela.py"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import mochila_jogo as mj  # noqa: E402
import tela_jogo as tj  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


def espera(cond, segundos=3.0):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        if cond():
            return True
        time.sleep(0.02)
    return bool(cond())


# ---- tamanhos
confere(tj.lugar_painel(3840, 2160, "painel") == (576, 108, 2688, 1944), "lugar: o painel ocupa 70% x 90% do jogo, no meio")
confere(tj.lugar_painel(3840, 2160, "mapa") == (77, 54, 3686, 2052), "lugar: o mapa ocupa quase o jogo todo")
confere(tj.lugar_painel(1280, 720, "painel") == (140, 10, 1000, 700), "lugar: em jogo pequeno o painel não fica menor que 1000 x 700")
confere(tj.lugar_painel(800, 600, "mapa") == (0, 0, 800, 600), "lugar: nem maior que o jogo")
confere(tj.medida_pagina(2688, 1944) == (2200, 1591) and tj.medida_pagina(1344, 972) == (1344, 972),
        "foto: do tamanho do lugar no jogo, até 2200 de largura")


# ---- uma página de mentira, que "tira foto" quando mandam filmar
def jpeg(larg=64, alt=48, cor=(90, 60, 30)):
    try:
        from PIL import Image
        b = io.BytesIO()
        Image.new("RGB", (larg, alt), cor).save(b, "JPEG")
        return b.getvalue()
    except ImportError:
        return b"\xff\xd8" + bytes(64) + b"\xff\xd9"


class Pag:
    def __init__(self, ao_foto, fotografa=True):
        self.ao_foto, self.fotografa = ao_foto, fotografa
        self.feito, self.botoes, self.filmando, self.medida = [], 0, False, None

    def viva(self):
        return True

    def tamanho(self, larg, alt):
        self.medida = (larg, alt)

    def filmar(self, sim):
        self.filmando = sim
        if sim and self.fotografa:
            self.ao_foto(jpeg())

    def js(self, expr, espera=4.0):
        self.feito.append(("js", expr))

    def mouse(self, tipo, x, y, botao="none", dy=0):
        self.feito.append((tipo, round(x), round(y), botao, dy))
        if tipo == "apertar":
            self.botoes = 1
        if tipo == "soltar":
            self.botoes = 0

    def tecla(self, vk, nome, texto=""):
        self.feito.append(("tecla", vk, nome, texto))

    def fechar(self):
        pass


class Ent:
    def __init__(self):
        self.fila, self.ligada = [], False

    def ligar(self):
        self.ligada = True

    def desligar(self):
        self.ligada, self.fila = False, []

    def colher(self):
        f, self.fila = self.fila, []
        return f


def nova_tela(pasta, com_script=True, fotografa=True):
    """com_script: o jogo aberto está rodando o script do painel (ele deixa a marca em cards\\ptela_mod.txt)."""
    mod = os.path.join(pasta, "HS3Discovery")
    os.makedirs(os.path.join(mod, "cards"), exist_ok=True)
    os.makedirs(os.path.join(mod, "Scripts"), exist_ok=True)
    shutil.copy(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "painel_tela.lua"), os.path.join(mod, "Scripts"))
    if com_script:
        with open(os.path.join(mod, "cards", "ptela_mod.txt"), "w") as f:
            f.write("1")
    ent, avisos = Ent(), []
    t = tj.Tela("http://x", lambda: os.path.join(mod, "cards"), avisos.append, os.path.join(pasta, "perfil"), [], ent, lambda h: (100, 50, 3840, 2160))
    t.pag, t.pag_mini = Pag(t._foto, fotografa), Pag(t._foto_mini)
    t.sem_memoria = True
    return t, mod, ent


def ler(mod, nome):
    try:
        with open(os.path.join(mod, "cards", nome), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def responder(mod, texto):
    with open(os.path.join(mod, "cards", "ptela_estado.txt"), "w", encoding="utf-8") as f:
        f.write(texto)


with tempfile.TemporaryDirectory() as tmp:
    # o jogo aberto ainda está com o mod de antes da atualização (sem a marca do script): nem tenta
    t, mod, ent = nova_tela(os.path.join(tmp, "a"), com_script=False)
    confere(not t.mod_vivo() and not t.disponivel() and t.abrir("painel", 1) is False and ler(mod, "ptela_cmd.txt") is None,
            "jogo com o mod de antes (sem a marca do script): o painel no jogo não é usado")
    t, mod, ent = nova_tela(os.path.join(tmp, "a2"))
    t.relogio = lambda: time.time() + 60
    confere(not t.disponivel(), "marca parada há um minuto (jogo fechado): não vale")

    # o script está rodando, mas o jogo travou um instante e não respondeu
    tj.ESPERA_MOD_S = 0.4
    t, mod, ent = nova_tela(os.path.join(tmp, "b"))
    confere(t.disponivel(), "com a marca do script fresca, o painel no jogo vale")
    pedidos_mod = []
    grava = t._gravar
    t._gravar = lambda nome, dados: (pedidos_mod.append(dados) if nome == "ptela_cmd.txt" else None, grava(nome, dados))[1]
    r = t.abrir("painel", 1)
    confere(r is None and t.disponivel() and not t.aberta and not ent.ligada and not t.pag.filmando,
            "jogo que não responde a tempo: não abre agora, e continua valendo")
    confere(pedidos_mod[0].split("\t")[:2] == ["abrir", "1"] and pedidos_mod[0].split("\t")[3:] == ["2688", "1944"] and pedidos_mod[-1] == "fechar\t1",
            "o pedido ao mod leva a foto e o tamanho na tela do jogo; sem resposta, é desfeito")
    confere(("js", "window.njDormir && njDormir()") in t.pag.feito, "a página volta a dormir quando o painel não abre")

    # página que não manda foto: não pede nada ao mod
    t, mod, ent = nova_tela(os.path.join(tmp, "c"), fotografa=False)
    antes = time.monotonic()
    confere(t.abrir("painel", 1) is False and ler(mod, "ptela_cmd.txt") is None and t.disponivel() and time.monotonic() - antes < 4,
            "página sem foto: por dentro do jogo não dá (quem chamou usa a janela)")
    confere(t.abrir("painel", 1) is False and not t.disponivel(), "página sem foto duas vezes seguidas: desiste do painel dentro do jogo")

    # o mod recusa (menu do jogo aberto, tela de abate)
    t, mod, ent = nova_tela(os.path.join(tmp, "d"))
    import threading

    def mod_de_mentira(resposta, vezes=1):
        def roda():
            for _ in range(vezes):
                if not espera(lambda: (ler(mod, "ptela_cmd.txt") or "").startswith("abrir"), 3):
                    return
                seq = ler(mod, "ptela_cmd.txt").split("\t")[1]
                os.remove(os.path.join(mod, "cards", "ptela_cmd.txt"))
                responder(mod, resposta.replace("N", seq))
        threading.Thread(target=roda, daemon=True).start()
    mod_de_mentira("recusada N menu")
    confere(t.abrir("painel", 1) is None and t.disponivel() and not t.aberta, "mod recusou (menu do jogo): devolve None e continua valendo")

    # abre de verdade
    mod_de_mentira("aberta N")
    confere(t.abrir("painel", 1) is True and t.aberta and ent.ligada and t.viva(), "mod mostrou: painel aberto, mouse e teclas passam a ser lidos")
    feito_abrir = list(t.pag.feito)
    q = (ler(mod, "ptela_quadro.txt") or "").split("\t")
    confere(len(q) == 5 and q[0] == str(t.seq) and q[3:] == ["2688", "1944"] and os.path.isfile(os.path.join(mod, "cards", q[2])),
            "cada foto vai para um arquivo e uma linha diz qual é a mais nova")
    confere(t.pag.medida == (2200, 1591), "a página fica do tamanho da foto")

    # mouse: da tela do computador para a página
    x0, y0 = 100 + 576, 50 + 108                      # canto do painel na tela
    t.pag.feito.clear()
    ent.fila += [("mover", x0 + 1344, y0 + 972, "none", 0), ("apertar", x0 + 1344, y0 + 972, "left", 0), ("soltar", x0 + 1344, y0 + 972, "left", 0),
                 ("roda", x0 + 100, y0 + 100, "left", -120)]
    espera(lambda: len(t.pag.feito) >= 4)
    confere(t.pag.feito[:4] == [("mover", 1100, 796, "none", 0), ("apertar", 1100, 796, "left", 0), ("soltar", 1100, 796, "left", 0), ("roda", 82, 82, "none", 120)],
            "mouse: o meio do painel no jogo é o meio da página; a roda rola para o mesmo lado")
    pedidos = []
    t.fechar_pedido = lambda: pedidos.append(1)
    t.pag.feito.clear()
    ent.fila += [("mover", 10, 10, "none", 0), ("roda", 10, 10, "left", -120), ("apertar", 10, 10, "left", 0)]
    espera(lambda: pedidos)
    confere(pedidos == [1] and t.pag.feito == [], "clique fora do painel pede para fechar, e nada de fora chega à página")
    t.pag.feito.clear()
    ent.fila += [("apertar", x0 + 500, y0 + 500, "left", 0), ("mover", 5, 5, "none", 0), ("soltar", 5, 5, "left", 0)]
    espera(lambda: len(t.pag.feito) >= 3)
    confere([f[0] for f in t.pag.feito] == ["apertar", "mover", "soltar"] and t.pag.feito[1][1:3] == (0, 0), "arrastando, o mouse pode sair do painel (fica na borda)")

    # teclas: Esc sempre; letras só escrevendo; rolar pelo teclado sempre
    t.pag.feito.clear()
    ent.fila += [("tecla", 0x4D, 50, "", 0), ("tecla", 34, 81, "", 0), ("tecla", 27, 1, "", 0)]
    espera(lambda: len(t.pag.feito) >= 2)
    confere(t.pag.feito == [("tecla", 34, "PageDown", ""), ("tecla", 27, "Escape", "")], "teclas: letra não vai para a página; PageDown e Esc vão")
    t.escrevendo = lambda: True
    t.pag.feito.clear()
    ent.fila += [("tecla", 8, 14, "", 0), ("tecla", 13, 28, "", 0)]
    espera(lambda: len(t.pag.feito) >= 2)
    confere(t.pag.feito == [("tecla", 8, "Backspace", ""), ("tecla", 13, "Enter", "\r")], "escrevendo numa caixa: apagar e Enter chegam à página")
    t.escrevendo = lambda: False

    # a aba em que o jogador parou vai junto no pedido de acordar (o navegador visitante não guarda nada)
    confere(any(f == ("js", "window.njAcordar && njAcordar('mapa', true, '')") or f == ("js", "window.njAcordar && njAcordar('painel', true, '')") for f in feito_abrir),
            "acordar: sem aba guardada, a página fica na dela")

    # mapa: outro tamanho no jogo
    t.ir("mapa")
    confere(t.lugar == (77, 54, 3686, 2052) and t.pag.medida == (2200, 1225) and t.pag.feito[-1] == ("js", "window.njAcordar && njAcordar('mapa', true)"),
            "trocar para o mapa: o painel cresce e a página troca de aba")
    t.ir("painel", trocar=False)
    confere(t.lugar[2:] == (2688, 1944) and t.pag.feito[-1] == ("js", "window.njAcordar && njAcordar('painel', false)"), "aba trocada por clique: só o tamanho muda")

    # "vivo" de tempos em tempos; o mod fecha sozinho (tela de abate)
    os.remove(os.path.join(mod, "cards", "ptela_cmd.txt")) if os.path.exists(os.path.join(mod, "cards", "ptela_cmd.txt")) else None
    t.vivo_em = time.monotonic() - 10
    confere(t.viva() and ler(mod, "ptela_cmd.txt") == f"vivo\t{t.seq}", "aberto, o app avisa o mod de que continua aqui")
    responder(mod, f"fechada {t.seq} abate")
    confere(not t.viva(), "o mod fechou (tela de abate): o app fica sabendo")
    t.fechar()
    confere(not t.aberta and not ent.ligada and ler(mod, "ptela_cmd.txt") == f"fechar\t{t.seq}" and not t.pag.filmando, "fechar: pede ao mod, para de filmar e larga o mouse")
    antes = ler(mod, "ptela_quadro.txt")
    t._foto(jpeg())
    confere(ler(mod, "ptela_quadro.txt") == antes, "foto atrasada depois de fechar não vira quadro")

    # mini-mapa
    confere(ler(mod, "ptela_mini.txt") is None, "mini-mapa: nada antes de pedir")
    t.passo_mini(True, "se", 0.22, 1)
    m = (ler(mod, "ptela_mini.txt") or "").split("\t")
    confere(len(m) == 5 and m[1].startswith("pmini_") and m[2:4] == ["se", "475"] and t.pag_mini.medida == (475, 475) and t.pag_mini.filmando,
            "mini-mapa: foto, canto e lado (22% da altura do jogo) vão para o mod")
    t.mini["ult"] = 0
    t.passo_mini(True, "se", 0.22, 1)
    m2 = ler(mod, "ptela_mini.txt").split("\t")
    confere(m2[:4] == m[:4] and m2[4] != m[4], "mini-mapa: de tempos em tempos o app mostra que continua aqui")
    t.passo_mini(True, "id", 0.28, 1)
    confere(ler(mod, "ptela_mini.txt").split("\t")[2:4] == ["id", "605"], "mini-mapa: muda de canto e de tamanho na hora")
    t.passo_mini(False)
    confere(ler(mod, "ptela_mini.txt") == "0" and not t.pag_mini.filmando, "mini-mapa: desligado, some do jogo e a página para de filmar")
    t.relogio = lambda: time.time() + 60
    t.passo_mini(True, "se", 0.22, 1)
    confere(ler(mod, "ptela_mini.txt") == "0", "mini-mapa: sem o script rodando no jogo, não manda nada")

    # a aba guardada pelo app, o navegador que descansa sem jogo e a falha que recomeça do zero
    t, mod, ent = nova_tela(os.path.join(tmp, "g"))
    t.aba_guardada = lambda: "contratos"
    mod_de_mentira("aberta N")
    t.abrir("painel", 1)
    confere(("js", "window.njAcordar && njAcordar('painel', true, 'contratos')") in t.pag.feito, "acordar: a página recebe a aba em que você parou")
    t.aba_guardada = lambda: "x');alert('"
    t.fechar()
    mod_de_mentira("aberta N")
    t.abrir("painel", 1)
    confere(t.pag.feito[-1] != () and not any("alert" in f[1] for f in t.pag.feito if f[0] == "js"), "acordar: aba guardada estranha não entra no pedido")
    t.fechar()

    class Nav:
        porta, desligado = 1, 0

        def desligar(self):
            self.desligado += 1
            self.porta = None
    t.nav = Nav()
    tj.OCIOSO_S = 0.2
    t.poupar(True)
    time.sleep(0.3)
    t.poupar(True)
    confere(t.pag is not None and t.nav.desligado == 0, "com o jogo aberto, o navegador sem janela fica ligado")
    t.poupar(False)
    time.sleep(0.3)
    t.poupar(False)
    confere(t.pag is None and t.pag_mini is None and t.nav.desligado == 1 and ler(mod, "ptela_mini.txt") == "0" and not t.pronta(),
            "sem jogo por um tempo, o navegador sem janela é fechado e o mini-mapa sai")
    t.poupar(False)
    confere(t.nav.desligado == 1, "e não é fechado duas vezes")
    t.pag, t.pag_mini = Pag(t._foto, fotografa=False), Pag(t._foto_mini)
    t.nav.porta = 1
    t.abrir("painel", 1)
    t.abrir("painel", 1)
    confere(t.falhou and t.pag is None and t.nav.desligado == 2, "falha repetida: páginas e navegador são largados para recomeçar do zero")
    tj.DE_NOVO_S, velho = 0, tj.DE_NOVO_S
    t.tentar_em = 0
    confere(t.disponivel() and not t.falhou, "passado o tempo de espera, tenta de novo")
    tj.DE_NOVO_S = velho

    # ---- o script do mod de verdade, num jogo de mentira
    lua = next((c for c in ("lua5.4", "lua", "lua5.3", "lua5.1") if shutil.which(c)), None)
    if lua and os.name != "nt":
        tj.ESPERA_MOD_S = 3
        t, mod, ent = nova_tela(os.path.join(tmp, "e"), com_script=False)
        jogo = subprocess.Popen([lua, os.path.join(AQUI, "jogo_falso_painel.lua"), mod + "/", "25"])

        def log():
            try:
                with open(os.path.join(mod, "falso.log"), encoding="utf-8") as f:
                    return [l.split("\t") for l in f.read().splitlines()]
            except OSError:
                return []

        def tem(*campos):
            return any(l[:len(campos)] == list(campos) for l in log())

        def ctl(texto):
            with open(os.path.join(mod, "falso_ctl.txt"), "w", encoding="utf-8") as f:
                f.write(texto)
        try:
            confere(espera(t.disponivel, 3), "mod: o script deixa a marca de que está rodando")
            confere(t.abrir("painel", 1) is True, "mod: abre o painel quando o app pede")
            confere(tem("foto", "HS3PainelTela") and tem("tamanho", "HS3PainelTela", "2688", "1944") and tem("mouse", "solto") and tem("visivel", "HS3PainelTela", "3"),
                    "mod: mostra a foto no tamanho pedido, sem pegar clique, e solta o mouse")
            n = sum(1 for l in log() if l[:2] == ["foto", "HS3PainelTela"])
            t._foto(jpeg(cor=(10, 90, 10)))
            confere(espera(lambda: sum(1 for l in log() if l[:2] == ["foto", "HS3PainelTela"]) > n, 2), "mod: troca a foto quando chega uma nova")
            t.ir("mapa")
            t._foto(jpeg(cor=(10, 10, 90)))
            confere(espera(lambda: tem("tamanho", "HS3PainelTela", "3686", "2052"), 2), "mod: o painel muda de tamanho com a foto do mapa")
            t.passo_mini(True, "se", 0.22, 1)
            time.sleep(0.5)
            confere(not tem("visivel", "HS3MiniMapa", "3"), "mod: com o painel aberto, o mini-mapa não aparece")
            t.fechar()
            confere(espera(lambda: tem("mouse", "preso") and (ler(mod, "ptela_estado.txt") or "").startswith("fechada"), 2) and tem("visivel", "HS3PainelTela", "1"),
                    "mod: fecha, esconde a imagem e devolve o mouse ao jogo")
            confere(espera(lambda: tem("visivel", "HS3MiniMapa", "3") and tem("tamanho", "HS3MiniMapa", "475", "475") and tem("slot", "HS3MiniMapa", "h", "1")
                           and tem("slot", "HS3MiniMapa", "v", "1"), 2), "mod: mini-mapa aparece no alto, à esquerda, do tamanho pedido")
            t.passo_mini(True, "id", 0.22, 1)
            confere(espera(lambda: tem("slot", "HS3MiniMapa", "h", "3") and tem("slot", "HS3MiniMapa", "v", "3"), 2), "mod: mini-mapa muda de canto")
            n_log = len(log())
            ctl("hud_novo")
            confere(espera(lambda: any(l[:3] == ["visivel", "HS3MiniMapa", "3"] for l in log()[n_log:])
                           and any(l[:2] == ["foto", "HS3MiniMapa"] for l in log()[n_log:]), 3),
                    "mod: HUD refeito pelo jogo (troca de reserva): o mini-mapa é desenhado de novo")
            ctl("menu")
            time.sleep(0.4)
            confere(t.abrir("painel", 1) is None and log()[-1][:3] == ["visivel", "HS3MiniMapa", "1"],
                    "mod: com janela do jogo aberta, recusa o painel e esconde o mini-mapa")
            ctl("")
            time.sleep(0.4)
            confere(t.abrir("mapa", 1) is True, "mod: abre de novo depois")
            ctl("abate")
            confere(espera(lambda: not t.viva(), 2) and (ler(mod, "ptela_estado.txt") or "").endswith("abate"), "mod: na tela de abate fecha sozinho e avisa o app")
            t.fechar()
            ctl("")
            t.passo_mini(False)
            confere(not [l for l in log() if l[0] in ("LOG", "sem_arquivo", "jpeg_ruim", "escala")], "mod: nenhum erro nem foto lida pela metade")
        finally:
            jogo.terminate()
        # um jogo que não aceita o tamanho pedido para a imagem: o script percebe e passa a esticar a foto
        for jeito, nome in (("nada", "a imagem não muda de tamanho"), ("erro", "a função não existe")):
            t, mod, ent = nova_tela(os.path.join(tmp, "f" + jeito), com_script=False)
            jogo = subprocess.Popen([lua, os.path.join(AQUI, "jogo_falso_painel.lua"), mod + "/", "8", jeito])
            try:
                espera(t.disponivel, 3)
                abriu = t.abrir("painel", 1)
                t._foto(jpeg(cor=(1, 2, 3)))
                confere(abriu is True and espera(lambda: tem("escala", "HS3PainelTela", "42.000", "40.500")
                                                   and any(l[:2] == ["foto", "HS3PainelTela"] and l[-1] == "casada" for l in log()), 3),
                        f"mod: jogo em que {nome}: a foto é esticada até o tamanho do painel")
                t.fechar()
            finally:
                jogo.terminate()
    else:
        print("(sem o programa lua: o script do mod não rodou)")


# ---- as duas teclas com o painel dentro do jogo (mochila_jogo.ControleTela)
class TelaFalsa:
    def __init__(self, abre=True):
        self.abre, self.feito, self.esta_viva = abre, [], True
        self.fechar_pedido = self.escrevendo = None

    def abrir(self, aba, jogo):
        self.feito.append(("abrir", aba))
        return self.abre

    def ir(self, aba, trocar=True):
        self.feito.append(("ir", aba, trocar))

    def fechar(self):
        self.feito.append("fechar")

    def viva(self):
        return self.esta_viva


class Jan:
    def __init__(self):
        self.feito = []

    def frente(self):
        return 10

    def apertar(self, vk):
        self.feito.append(("apertar", vk))


def novo(abre=True, na_frente=True, pode=True):
    tela, estado = TelaFalsa(abre), {"frente": na_frente}
    c = mj.ControleTela(Jan(), tela, lambda: pode, lambda: estado["frente"], lambda t: None)
    c.passo(0, False)
    tela.feito.clear()
    return c, tela, estado


def feitos(tela):
    f = list(tela.feito)
    tela.feito.clear()
    return f


c, tela, est = novo()
c.passo(1, True)
confere(feitos(tela) == [("abrir", "painel")] and c.aberta, "tecla do painel: abre dentro do jogo")
c.passo(1.1, True)
c.passo(1.2, False)
confere(feitos(tela) == [] and c.aberta, "tecla segurada não fecha")
c.passo(2, False, True)
confere(feitos(tela) == [("ir", "mapa", True)] and c.aba == "mapa", "a outra tecla troca para o mapa")
c.passo(2.1, False, False)
c.passo(3, False, True)
confere(feitos(tela) == ["fechar"] and not c.aberta, "a tecla da aba à vista fecha")
c.passo(3.1, False, False)
c.passo(4, False, True, None, False)
confere(feitos(tela) == [], "tecla do mapa que ainda é do jogo não abre o do app")
c.passo(4.1, False, False)
c.passo(5, False, True)
confere(feitos(tela) == [("abrir", "mapa")], "tecla do mapa abre direto no mapa")
tela.fechar_pedido()
c.passo(5.2, False, True)
confere(feitos(tela) == ["fechar"] and not c.aberta, "clique fora do painel (ou o botão Voltar) fecha")

c, tela, est = novo()
c.passo(1, True)
c.passo(1.2, False)
c.aba_mudou("mapa")
confere(feitos(tela) == [("abrir", "painel"), ("ir", "mapa", False)] and c.aba == "mapa", "aba Mapa clicada na página: o painel cresce no jogo")
c.aba_mudou("mapa")
confere(feitos(tela) == [], "a mesma aba de novo não mexe em nada")
c.pedido = "mapa_jogo"
c.passo(2, False)
c.passo(2.4, False, False, 0x4D)
confere(feitos(tela) == ["fechar"] and c.jan.feito == [("apertar", 0x4D)], "botão Mapa do jogo: fecha o painel e aperta a tecla do jogo")

c, tela, est = novo()
c.passo(1, True)
c.passo(1.2, False)
tela.esta_viva = False
c.passo(1.4, False)
confere(feitos(tela) == [("abrir", "painel"), "fechar"] and not c.aberta, "o mod fechou o painel (tela de abate): o app acompanha")
c, tela, est = novo()
c.passo(1, True)
est["frente"] = False
c.passo(1.2, False)
confere(feitos(tela) == [("abrir", "painel"), "fechar"], "outra janela na frente (alt-tab): o painel some do jogo")
c.passo(2, True)
confere(feitos(tela) == [], "fora do jogo a tecla não abre")
c, tela, est = novo(pode=False)
c.passo(1, True)
confere(feitos(tela) == [], "fora da reserva a tecla não abre")
c, tela, est = novo(abre=False)
c.passo(1, True)
confere(c.recusou == "painel" and not c.aberta, "o jogo não mostrou (mod de antes): quem chamou fica sabendo para abrir a janela")
c, tela, est = novo(abre=None)
c.passo(1, True)
confere(c.recusou is None and not c.aberta, "o jogo recusou agora (menu aberto): não abre nada")
c, tela, est = novo()
c.passo(1, True)
c.escrevendo = True
c.passo(1.2, False)
c.passo(2, True)
confere(c.aberta, "escrevendo numa caixa, a tecla é só uma letra")
confere(tela.escrevendo() is True, "e a página de dentro do jogo sabe que você está escrevendo")

print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
