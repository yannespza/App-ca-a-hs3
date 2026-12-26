"""Lista de munição e Mochila na tela do jogo (bridge/municao_tela.py, Scripts/municao_tela.lua e bridge/mochila_jogo.py, 26/12).
A parte do mod roda num jogo de mentira quando o pacote lupa está instalado (pip install lupa); no CI ela é pulada.
python tools/teste_municao.py"""
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import mochila_jogo as mj  # noqa: E402
import municao_tela as mt  # noqa: E402
import voz_cao  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


# ---- teclas
def segurar(passos, k=None):
    k = k or mt.Teclas()
    return [k.fechado(t, ap) for t, ap in passos]


confere(segurar([(0, True), (0.2, True), (0.9, True), (1.0, True), (1.5, True)]) == [None, "mao", None, "abrir", None],
        "segurar 1 s abre uma vez só")
confere("abrir" not in segurar([(0, True), (0.6, True), (0.7, False), (0.8, True), (1.6, True)]), "toque curto não abre, e o tempo recomeça")


def lista(*passos):
    k = mt.Teclas()
    segurar([(0, True), (1, True)], k)
    k.lista_aberta()
    return [k.aberto(*p) for p in passos]


S, N = True, False
confere(lista((S, N, N, N), (N, N, N, N), (N, S, N, N), (N, N, N, N)) == [None, None, None, "clique"], "clique vale ao soltar o botão")
confere(lista((S, S, N, N), (N, S, N, N), (N, N, N, N))[-1] is None, "botão que já estava apertado (atirando) não é clique")
confere(lista((S, N, N, N), (S, S, N, N), (S, N, N, N))[-1] == "clique", "dá para clicar ainda segurando a tecla")
confere(lista((S, N, N, N), (N, N, N, N), (S, N, N, N))[-1] == "fechar", "a mesma tecla de novo fecha")
confere(lista((S, N, S, N), (N, N, S, N), (N, N, N, N), (N, N, S, N)) == [None, None, None, "fechar"], "botão direito fecha; o que já mirava não")
confere(lista((N, N, N, N), (N, N, N, S))[-1] == "fechar", "Esc fecha")
k = mt.Teclas()
segurar([(0, True), (1, True)], k)
k.lista_aberta()
k.aberto(N, N, N, N)
k.aberto(S, N, N, N)
confere(segurar([(5, True), (9, True)], k) == [None, None], "a tecla que fechou não abre outra lista enquanto não for solta")

# ---- opções
tag = "Inventory.Ammo.Bullet."
itens = [{"id": "A308", "nome": ".308 Win", "tipo": "Cosmetics.Weapons.Attachments.Ammo", "compat": [tag + "308.Win"]},
         {"id": "A3006", "nome": ".30-06 Spr", "tipo": "Cosmetics.Weapons.Attachments.Ammo", "compat": [tag + "30-06"]},
         {"id": "A243", "nome": ".243 Win", "tipo": "Cosmetics.Weapons.Attachments.Ammo", "compat": [tag + "243.Win"]},
         {"id": "A12", "nome": "Bala única", "tipo": "Cosmetics.Weapons.Attachments.Ammo", "compat": ["Inventory.Ammo.Shell.12G.Slug"]},
         {"id": "MIRA", "nome": "Mira", "tipo": "Cosmetics.Weapons.Attachments.Scope", "compat": [tag + "308.Win"]}]


class Posse:
    tem = staticmethod(lambda c: c["id"] != "A243")


ops = mt.opcoes({"calibres": [tag + "308.Win", tag + "30-06", tag + "243.Win"]}, itens, Posse, ["A308", "MIRA"], [], set())
confere([(o["id"], o["atual"]) for o in ops] == [("A3006", False), ("A308", True)], "só munição sua que serve na arma, com a atual marcada")
ops = mt.opcoes({"calibres": ["Inventory.Ammo.Shell.12G"]}, itens, Posse, [], [], set())
confere([o["id"] for o in ops] == ["A12"], "espingarda: qualquer carga do calibre")

# ---- teclas do app não se repetem
cfg = {"luneta_tecla": "H", "earl_tecla": "N", "municao_tecla": "T", "voz_cao": True, "voz_cao_tecla": "Mouse5"}
o = voz_cao.ocupadas_com_app(cfg, {}, "municao_tecla")
confere({"H", "N", "Mouse5"} <= set(o) and "T" not in o, "Ajustes: as teclas das outras opções aparecem ocupadas")


class App(mt.MunicaoTela):
    def __init__(self, cfg, pasta="."):
        self.cfg, self.pasta = cfg, pasta

    def caminho(self, n):
        return os.path.join(self.pasta, n)


confere(App(cfg)._munt_tecla_vale() == "T" and App(dict(cfg, earl_tecla="T"))._munt_tecla_vale() is None
        and App(dict(cfg, municao_tecla=""))._munt_tecla_vale() is None, "tecla repetida ou desligada: a lista não abre")

# ---- desenho
WEB = os.path.join(AQUI, "..", "bridge", "web")
oito = [{"id": f"M{i}", "nome": f"Chumbo para aves médio cal. {i}", "atual": i == 2, "especies": ["Faisão", "Codorna"] * i} for i in range(8)]
im, faixa = mt.desenhar("Uma arma com um nome bem comprido que não cabe inteiro nesta linha da lista", oito, WEB)
confere(im.size == (mt.LARG, mt.altura(8)) and faixa.size == (mt.LARG, mt.LINHA) and im.height < 1300, "8 munições cabem em 60% da altura da tela")

# ---- o mod, num jogo de mentira
try:
    from lupa.lua54 import LuaRuntime
except ImportError:
    LuaRuntime = None
if LuaRuntime:
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "cards"))
        lua = LuaRuntime()
        fonte = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "municao_tela.lua"), encoding="utf-8").read()
        fonte = fonte.replace("cards\\\\", "cards/")
        lua.execute(r"""
        ACOES, FNS, REG = {}, {}, {}
        local function a(t) ACOES[#ACOES + 1] = t end
        local function obj(t) t.IsValid = function() return true end; return t end
        local filhos = {}
        MOUSE = { X = 1920, Y = 1080 }
        PC = obj({ Pawn = obj({}), bShowMouseCursor = false })
        local raiz = obj({ GetChildrenCount = function() return #filhos end, GetChildAt = function(_, i) return filhos[i + 1] end,
            AddChildToOverlay = function(_, w) filhos[#filhos + 1] = w; w.Slot = obj({ SetHorizontalAlignment = function() end,
                SetVerticalAlignment = function() end, SetPadding = function(_, p) w.pad = p.Top - p.Bottom end }); return w.Slot end })
        local hud = obj({ WidgetTree = obj({ RootWidget = raiz }) })
        JANELAS = 1
        function FindFirstOf(c) if c == "HS3PlayerController" then return PC end return hud end
        function FindAllOf() local t = {} for i = 1, JANELAS do t[i] = obj({ IsActivated = function() return true end }) end return t end
        function FName(s) return s end
        function StaticConstructObject(_, _, nome) local w = obj({ vis = 1 }); w.GetFName = function() return { ToString = function() return nome end } end
            w.SetVisibility = function(_, v) w.vis = v end; w.SetBrushFromTexture = function() end; REG[nome] = w; return w end
        function StaticFindObject() return obj({ ImportFileAsTexture2D = function() return obj({}) end,
            GetViewportScale = function() return ESCALA end, GetViewportSize = function() return { X = 3840 * ESCALA, Y = 2160 * ESCALA } end,
            GetMousePositionOnViewport = function() return MOUSE end,
            SetInputMode_UIOnlyEx = function() a("solto") end, SetInputMode_GameOnly = function() a("preso") end,
            SetInputMode_GameAndUIEx = function() a("menu") end }) end
        ESCALA = 0.5
        HS3_LOOP = function(_, f) FNS[1] = f; return 1 end
        HS3_PARAR = function() FNS[1] = nil end
        MAO = "ID_X"
        """)
        M = lua.execute(fonte)
        g = lua.globals()
        ctx = lua.eval('{ log = function(t) ACOES[#ACOES + 1] = "log " .. t end, mao = function() return MAO end,'
                       ' reler = function() ACOES[#ACOES + 1] = "reler" end, trocar = function(a, m) ACOES[#ACOES + 1] = "trocar " .. a .. " " .. m end }')
        ctx.DIR = tmp + "/"
        app = App(cfg, tmp)
        n = 3
        X0, Y0 = (3840 - mt.LARG) / 2, (2160 - mt.altura(n)) / 2

        def abrir(seq):
            app._munt_mandar("abrir", seq, "DA_X", "ID_X", "a.png", "b.png", mt.LARG, mt.altura(n), mt.TOPO, mt.LINHA, 2, "m1,m2,m3")
            M.passo(ctx)
            return app._munt_estado(seq)

        def mexer(linha, x=1920):
            g.MOUSE = lua.table(X=x, Y=Y0 + mt.TOPO + (linha - 0.5) * mt.LINHA)
            if g.FNS[1]:
                g.FNS[1]()

        def acoes():
            r = list(g.ACOES.values())
            g.ACOES = lua.table()
            return r

        def pedir(*c):
            app._munt_mandar(*c)
            M.passo(ctx)

        confere(abrir(1) == "aberta" and g.PC.bShowMouseCursor and acoes() == ["solto"], "mod: a lista abre e o mouse fica solto")
        mexer(3)
        centro = 1080 + g.REG["HS3MuntDestaque"].pad
        confere(g.REG["HS3MuntDestaque"].vis == 3 and abs(centro - g.MOUSE.Y) < 1, "mod: o destaque fica na linha debaixo do mouse")
        pedir("clique", 1)
        confere(acoes() == ["preso", "trocar DA_X m3"] and app._munt_estado(1) == "fechada" and not g.PC.bShowMouseCursor
                and g.REG["HS3MuntLista"].vis == 1, "mod: clicar troca a munição e devolve o mouse ao jogo antes")
        abrir(2)
        mexer(2)
        pedir("clique", 2)
        confere(acoes() == ["solto", "preso"], "mod: clicar na munição que já está na arma só fecha")
        abrir(3)
        mexer(1, x=X0 - 50)
        pedir("clique", 3)
        confere(acoes() == ["solto", "preso"], "mod: clicar fora só fecha")
        abrir(4)
        pedir("clique", 3)
        confere(app._munt_estado(4) == "aberta", "mod: clique de uma lista antiga não vale")
        g.JANELAS = 2
        pedir("fechar", 4)
        confere(acoes() == ["solto", "menu"], "mod: com o menu do jogo aberto por cima, o mouse continua solto")
        g.JANELAS = 1
        g.PC.bShowMouseCursor = False
        g.MAO = "ID_OUTRA"
        confere(abrir(5) == "recusada arma" and acoes() == [], "mod: outra coisa na mão, a lista não abre")
        g.MAO = "ID_X"
        g.PC.bShowMouseCursor = True
        confere(abrir(6) == "recusada menu" and acoes() == [], "mod: com uma janela do jogo aberta, não abre")
        g.PC.bShowMouseCursor = False
        abrir(7)
        lua.execute("local t = os.time; os.time = function() return t() + 60 end")
        g.FNS[1]()
        confere(acoes() == ["solto", "preso"] and app._munt_estado(7) == "fechada" and not g.FNS[1], "mod: sem resposta do app, fecha sozinha")
        pedir("mao")
        confere(acoes() == ["reler"], "mod: relê a arma da mão quando o app pede")
        app._munt_mandar("abrir", 8, "so", "isto")
        M.passo(ctx)
        confere(acoes() == [] and not os.path.exists(os.path.join(tmp, "cards", "munt_cmd.txt")), "mod: pedido estragado é descartado")
else:
    print("(sem o pacote lupa: a parte do mod não rodou)")

# ---- Mochila por cima do jogo (bridge/mochila_jogo.py): quando mostra e quando esconde
JOGO, BAG, OUTRA = 10, 20, 30


class Jan:
    """Windows de mentira: quem está na frente, quais janelas existem, o que foi pedido."""
    def __init__(self):
        self.na_frente, self.vivas, self.feito, self.cheia, self.pega = JOGO, {JOGO, OUTRA}, [], False, True

    def frente(self):
        return self.na_frente

    def existe(self, h):
        return h in self.vivas

    def achar(self):
        return BAG if BAG in self.vivas else None

    def retangulo(self, h):
        return (0, 0, 3840, 2160)

    def tela_cheia(self):
        return self.cheia

    def mostrar(self, h, *lugar):
        self.feito.append(("mostrar", lugar))
        if self.pega:
            self.na_frente = h

    def esconder(self, h):
        self.feito.append("esconder")

    def apertar(self, vk):
        self.feito.append(("apertar", vk))

    def trazer(self, h):
        self.feito.append(("trazer", h))
        self.na_frente = h


def nova(**k):
    j, avisos = Jan(), []
    for n, v in k.items():
        setattr(j, n, v)

    def abrir():
        j.feito.append("abrir")
        j.vivas.add(BAG)
        return BAG
    c = mj.Controle(j, abrir, lambda: True, lambda: j.na_frente == JOGO, avisos.append)
    c.passo(0, False)
    return c, j, avisos


def feitos(j):
    r = [f if isinstance(f, str) else f[0] for f in j.feito]
    j.feito.clear()
    return r


confere(mj.lugar((0, 0, 3840, 2160)) == (576, 108, 2688, 1944), "mochila: no meio do jogo em 4K")
confere(mj.lugar((-1920, 0, 0, 1080)) == (-1632, 54, 1344, 972), "mochila: vale com o jogo no outro monitor")
confere(mj.lugar((0, 0, 1280, 720)) == (140, 10, 1000, 700), "mochila: jogo pequeno ainda deixa ler")
c, j, av = nova()
c.passo(1, True)
confere(feitos(j) == ["abrir", "mostrar"] and c.aberta, "mochila: a tecla abre a janela")
for i in range(5):
    c.passo(1.1 + i, i < 2)
confere(feitos(j) == [] and c.aberta, "mochila: segurar a tecla não fecha, e ela fica aberta")
c.escrevendo = True
c.passo(8, True)
confere(feitos(j) == [] and c.aberta, "mochila: escrevendo o nome do setup, a tecla é só uma letra")
c.pedido = "fechar"
c.passo(8.1, True)
confere(feitos(j) == ["esconder", "trazer"] and j.na_frente == JOGO and not c.aberta, "mochila: a página pede e o jogo volta para a frente")
c.passo(8.2, True)
confere(not c.aberta, "mochila: a tecla que fechou, ainda apertada, não abre de novo")
c.passo(9, False)
c.passo(9.1, True)
confere(feitos(j) == ["mostrar"], "mochila: a segunda vez usa a janela guardada")
c.passo(9.12, False)
c.ultima.clear()                  # como se tivesse passado meio segundo
c.passo(9.13, True)
confere(feitos(j) == ["esconder", "trazer"] and not c.aberta, "mochila: a tecla fecha com ela na frente")
c.passo(9.14, False)
c.passo(9.15, True)
confere(not c.aberta, "mochila: reabrir no mesmo instante em que fechou não vale (é o mesmo toque)")
c.passo(9.3, False)
c.passo(9.6, True)
feitos(j)
j.na_frente = JOGO
c.passo(9.7, False)
c.passo(9.8, False)
confere(c.aberta, "mochila: piscada de foco não fecha")
c.passo(10.1, False)
confere(feitos(j) == ["esconder"] and not c.aberta, "mochila: clicar no jogo esconde")
c.passo(11, True)
j.vivas.discard(BAG)
j.na_frente = OUTRA
j.feito.clear()
c.passo(11.1, False)
confere(feitos(j) == ["trazer"] and c.h is None, "mochila: fechada no X, o jogo volta")
c.passo(11.2, False)
c.passo(12, True)
confere(feitos(j) == ["abrir", "mostrar"], "mochila: depois do X, abre uma janela nova")
c, j, av = nova(pega=False)
c.passo(1, True)
c.passo(1.1, False)
c.passo(3, False)
confere(c.aberta, "mochila: se o Windows não passar a frente, ela continua na tela")
c.passo(4, True)
confere(not c.aberta, "mochila: e a tecla fecha")
c, j, av = nova()
c.passo(1, True)
c.passo(1.5, False)
confere(c.tecla("painel", 2) == {"fechou": True}, "painel: a página atende a tecla antes do app e fecha")
c.passo(2.01, True)
confere(not c.aberta and feitos(j) == ["abrir", "mostrar", "esconder", "trazer"], "painel: o app vê o mesmo toque depois e não reabre")
c.passo(2.2, False)
c.passo(3, True)
confere(c.aberta, "painel: no toque seguinte abre normalmente")
c, j, av = nova()
j.vivas.add(BAG)
c.recolher()
confere(feitos(j) == ["esconder"] and c.h == BAG, "painel: a janela que sobrou de antes de o app reiniciar é escondida")
c.passo(1, True)
confere(feitos(j) == ["mostrar"], "painel: e serve para a próxima vez")
# duas teclas, a mesma janela (26/12: o mapa do app no lugar do mapa do jogo)
confere(mj.lugar((0, 0, 3840, 2160), "mapa") == (77, 54, 3686, 2052), "mapa: quase do tamanho do jogo")
c, j, av = nova()
c.passo(1, False, True)
confere(feitos(j) == ["abrir", "mostrar"] and c.aba == "mapa", "mapa: a tecla abre na aba Mapa")
confere(c.tecla("mapa", 1.1) == {"aba": "mapa"} and c.aberta, "mapa: o toque que abriu, visto também pela página, não fecha")
c.passo(1.2, False, False)
c.passo(2, True, False)
confere(c.aberta and c.aba == "painel" and feitos(j) == [], "mapa: a tecla do painel troca de aba")
confere(c.tecla("painel", 2.1) == {"aba": "painel"} and c.aberta, "mapa: a página, no mesmo toque, recebe a aba nova")
c.passo(2.2, False, False)
confere(c.tecla("mapa", 3) == {"aba": "mapa"}, "mapa: a página viu a tecla antes do app: troca")
c.passo(3.05, False, True)
confere(c.aberta and c.aba == "mapa", "mapa: e o app não fecha pelo mesmo toque")
c.passo(3.2, False, False)
c.passo(4, False, True)
confere(not c.aberta and j.na_frente == JOGO and c.tecla("mapa", 4.1) == {"fechou": True}, "mapa: a mesma tecla fecha, e a página fica sabendo")
c.passo(4.2, False, False)
c.passo(5, False, True)
feitos(j)
c.pedido = "mapa_jogo"
c.passo(5.1, False, False, 77)
confere(not c.aberta and feitos(j) == ["esconder", "trazer"], "mapa do jogo: a janela sai")
c.passo(5.45, False, False, 77)
confere(feitos(j) == ["apertar"], "mapa do jogo: a tecla dele é apertada com o jogo na frente")
c.passo(5.5, False, True, 77)
c.passo(5.6, False, False, 77)
confere(not c.aberta, "mapa do jogo: esse toque não abre o do app")
c.passo(6, False, True, 77, False)
c.passo(6.1, False, True, 77, True)
c.passo(6.2, False, False, 77, True)
confere(not c.aberta, "mapa do jogo: o toque que fecha o dele não abre o do app")
c.passo(7, False, True, 77)
confere(c.aberta and c.aba == "mapa", "mapa do jogo: depois a tecla volta a ser do app")
c, j, av = nova(cheia=True)
c.passo(1, True)
confere(feitos(j) == [] and av == [mj.TELA_CHEIA], "mochila: jogo em tela cheia, avisa e não abre")
c, j, av = nova(na_frente=OUTRA)
c.passo(1, True)
confere(feitos(j) == [], "mochila: fora do jogo a tecla não faz nada")
confere(voz_cao.tecla_que_vale({"municao_tecla": "Y"}, "mochila_tecla", "Y") is None
        and voz_cao.tecla_que_vale({}, "mochila_tecla", "Y") == "Y", "mochila: tecla repetida com outra opção não vale")

# ---- mini-mapa no canto do jogo (mochila_jogo.Mini): quando aparece, onde, e o que faz se a janela não ajuda
MINI = 40
confere(mj.lugar_mini((0, 0, 2560, 1440)) == (2212, 32, 317, 317), "mini-mapa: em cima, à direita, com margem")
confere(mj.lugar_mini((0, 0, 2560, 1440), "ie", "p") == (31, 1163, 245, 245), "mini-mapa: embaixo, à esquerda, pequeno")
confere(mj.lugar_mini((-1920, 0, 0, 1080), "se", "g") == (-1897, 24, 302, 302), "mini-mapa: vale com o jogo no outro monitor")
confere(mj.lugar_mini((0, 0, 2560, 1440), "xx", "zz") == mj.lugar_mini((0, 0, 2560, 1440)), "mini-mapa: canto ou tamanho estranho vira o de fábrica")


class JanMini(Jan):
    def __init__(self):
        super().__init__()
        self.aceita_vidro, self.mede, self.de_vidro, self.recortada, self.titulo_em = True, (1.0, 1.0), set(), set(), None

    def achar(self, *titulos):
        return MINI if MINI in self.vivas else None

    def retangulo(self, h):
        return (0, 0, 2560, 1440)

    def vidro(self, h):
        self.feito.append("vidro")
        if self.aceita_vidro:
            self.de_vidro.add(h)
        return self.aceita_vidro

    def e_vidro(self, h):
        return h in self.de_vidro

    def tem_recorte(self, h):
        return h in self.recortada

    def mostrar_mini(self, h, x, y, lado):
        self.feito.append(("mini", (x, y, lado)))
        if self.mede:
            self.recortada.add(h)
        return self.mede

    def fechar(self, h):
        self.feito.append("fechar")
        self.vivas.discard(h)


def mini_nova(abre=True, **k):
    j, avisos = JanMini(), []
    for n, v in k.items():
        setattr(j, n, v)

    def abrir():
        j.feito.append("abrir")
        if abre:
            j.vivas.add(MINI)
            j.na_frente = MINI                # ao nascer, a janela pega o teclado
        return abre
    return mj.Mini(j, abrir, avisos.append), j, avisos


m, j, avisos = mini_nova()
m.passo(0, True, JOGO)
confere(feitos(j) == [], "mini-mapa: espera o jogo ficar um instante andando")
m.passo(0.5, True, JOGO)
confere(feitos(j) == ["abrir"], "mini-mapa: pede a janela uma vez")
m.passo(0.52, True, None)
confere(feitos(j) == ["vidro", "trazer"] and j.na_frente == JOGO, "mini-mapa: a janela nasce, vira vidro e o teclado volta para o jogo")
m.passo(0.7, True, JOGO)
confere(feitos(j) == [], "mini-mapa: espera a página carregar")
m.passo(2.5, True, JOGO)
confere(j.feito == [("mini", (2212, 32, 317))] and m.visivel, "mini-mapa: aparece no canto")
feitos(j)
m.passo(2.7, True, JOGO)
confere(feitos(j) == [], "mini-mapa: no lugar, não mexe mais")
m.passo(2.9, True, JOGO, "ie", "g")
confere(j.feito == [("mini", (31, 1005, 403))], "mini-mapa: muda de canto e de tamanho na hora")
feitos(j)
m.passo(3.1, False, JOGO)
confere(feitos(j) == ["esconder"] and not m.visivel, "mini-mapa: some com o painel, um menu ou outra janela na frente")
m.passo(3.3, False, None)
confere(feitos(j) == [], "mini-mapa: escondido, não mexe")
m.passo(3.5, True, JOGO)
m.passo(3.7, True, JOGO)
confere(feitos(j) == [], "mini-mapa: volta só depois de um instante")
m.passo(4.0, True, JOGO)
confere(feitos(j) == ["mini"], "mini-mapa: volta sem abrir outra janela")
j.recortada.clear()
m.passo(4.2, True, JOGO)
confere(feitos(j) == ["mini"], "mini-mapa: se o Edge tirar o recorte, ele é refeito")
confere(m.fracao == (1.0, 1.0), "mini-mapa: a fração à vista fica guardada para a página")

m, j, avisos = mini_nova(aceita_vidro=False)
m.passo(0, True, JOGO); m.passo(0.5, True, JOGO); m.passo(0.52, True, JOGO)
confere(m.desistiu and "fechar" in feitos(j) and len(avisos) == 1 and MINI not in j.vivas, "mini-mapa: janela que pegaria o mouse é fechada, com aviso")
m.passo(9, True, JOGO)
confere(feitos(j) == [], "mini-mapa: depois de desistir, não tenta mais")

# a medida da página só vale se couber na janela como uma página do Edge cabe (se não, nada é recortado)
J = (100, 100, 1892, 1396)
confere(mj.pagina_dentro(J, (107, 137, 1885, 1389)), "recorte: página com a barra de título em cima vale")
confere(mj.pagina_dentro(J, J), "recorte: página do tamanho da janela vale")
confere(not mj.pagina_dentro(J, (107, 137, 800, 1389)) and not mj.pagina_dentro(J, (107, 700, 1885, 1389))
        and not mj.pagina_dentro(J, (0, 0, 1778, 1252)) and not mj.pagina_dentro(J, (107, 137, 137, 167)),
        "recorte: medida estranha (estreita, baixa demais, fora da janela ou minúscula) não recorta")


class JanErro(JanMini):
    def vidro(self, h):
        raise OSError("user32")


j, avisos = JanErro(), []
def _abrir_erro():
    j.vivas.add(MINI)
    j.na_frente = MINI
    return True
m = mj.Mini(j, _abrir_erro, avisos.append)
m.passo(0, True, JOGO); m.passo(0.5, True, JOGO); m.passo(0.52, True, None)
confere(m.desistiu and MINI not in j.vivas and j.na_frente == JOGO and len(avisos) == 1, "mini-mapa: erro ao preparar a janela fecha ela e devolve o jogo")

m, j, avisos = mini_nova(abre=False)
m.passo(0, True, JOGO); m.passo(0.5, True, JOGO)
confere(m.desistiu and len(avisos) == 1 and feitos(j) == ["abrir"], "mini-mapa: sem Edge nem Chrome, avisa e desiste (nunca abre aba)")

m, j, avisos = mini_nova(mede=None)
for t in (0, 0.5, 0.52, 2.5, 8, 20, 40, 70):
    m.passo(t, True, JOGO)
confere(m.desistiu and not m.visivel and j.feito.count("esconder") == 4 and j.feito[-1] == "fechar" and len(avisos) == 1, "mini-mapa: sem conseguir tirar a barra de título, não fica na tela")

m, j, avisos = mini_nova()
j.vivas.add(MINI)                             # sobrou de antes de o app reiniciar
m.recolher()
m.passo(0, True, JOGO); m.passo(0.5, True, JOGO)
confere(feitos(j) == ["esconder", "vidro", "mini"], "mini-mapa: a janela que sobrou é reaproveitada")

# ---- arma na mão que divide o objeto com as variantes (26/12, no jogo: BRX 1 Carbon)
import types

import painel


def na_mao(item, espaco, mochila, classe="B_GunInstance_X_C"):
    eq = {"mochila": [{"item": "HS3InventoryItemDefinition:" + i, "tipo": "Inventory.Weapon", "idx": n} for n, i in enumerate(mochila)]}
    arq = {"arma_mao.json": {"item": item, "espaco": espaco, "classe": classe}}
    c = types.SimpleNamespace(conectado=lambda: True, caminho=lambda n: n, equipamento=lambda: eq,
                              cache=types.SimpleNamespace(json=lambda n, p=None: arq.get(n, p)))
    return painel.arma_na_mao(c)


import companion


def equip(leituras):
    """O que equipamento() devolve a cada leitura (carreira, conteúdo do arquivo)."""
    c, r = types.SimpleNamespace(cfg={}, caminho=lambda n: n), []
    for carreira, arq in leituras:
        c.cfg["carreira_atual"], c.cache = carreira, types.SimpleNamespace(json=lambda n, p=None, a=arq: a)
        r.append(companion.Companion.equipamento(c))
    return r


CHEIA, VAZIA = {"mochila": [{"item": "x"}], "comprados": []}, {"mochila": [], "comprados": []}
confere(equip([("A", CHEIA), ("A", VAZIA)])[1] is CHEIA, "mochila vazia do menu: vale a última leitura boa")
confere(equip([("A", CHEIA), ("B", VAZIA)])[1] is VAZIA and equip([("A", VAZIA)])[0] is VAZIA and equip([("A", [])])[0] == {},
        "outra carreira ou primeira leitura: não inventa mochila")

HELIX = "ID_Merkel_Helix_Speedster"
confere(na_mao("ID_Beretta_BRX1", 4, [HELIX, "ID_Beretta_BRX1_C"]) == "ID_Beretta_BRX1_C", "mão: a variante é reconhecida")
confere(na_mao("ID_Beretta_BRX1", 4, ["ID_Beretta_BRX1_B", "ID_Beretta_BRX1_C"]) == "ID_Beretta_BRX1_C"
        and na_mao("ID_Beretta_BRX1", 0, ["ID_Beretta_BRX1_B", "ID_Beretta_BRX1_C"]) == "ID_Beretta_BRX1_B", "mão: duas variantes, vale o espaço")
confere(na_mao("ID_Bushnell_R5", 1, [HELIX, "ID_Beretta_BRX1_C"], "B_BinocularInstance_X_C") is None
        and na_mao("ID_Outra", 4, [HELIX, "ID_Beretta_BRX1_C"]) is None, "mão: binóculo ou arma de fora não vira arma da mochila")

# ---- a tecla do mapa nos Ajustes: a do mapa do jogo não conta como ocupada
class Aj(mj.MochilaJogo):
    cfg = {}
    caminho = staticmethod(lambda n: n)
    tecla_info = __import__("luneta").Luneta.tecla_info


i = Aj().mapa_teclas_info()
confere(i["tecla"] == "M" and not i["ocupada"] and i["livres"][0] == "M" and "M" not in i["livres"][1:]
        and next(k for k in i["teclas"] if k["k"] == "J")["ocupada"], "mapa: M é a de fábrica e vale, as outras do jogo avisam")
confere(Aj()._mj_teclas() == ("Y", "M"), "mapa: as duas teclas de fábrica valem juntas")

print("FALHAS:", falhas)
if __name__ == "__main__":
    sys.exit(1 if falhas else 0)
