"""Lista de munição na tela do jogo (bridge/municao_tela.py e Scripts/municao_tela.lua, 26/12).
A parte do mod roda num jogo de mentira quando o pacote lupa está instalado (pip install lupa); no CI ela é pulada.
python tools/teste_municao.py"""
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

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
confere(im.size == (mt.LARG, mt.altura(8)) and faixa.size == (mt.LARG, mt.LINHA) and im.height < 1080, "8 munições cabem na metade da altura da tela")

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

print("FALHAS:", falhas)
if __name__ == "__main__":
    sys.exit(1 if falhas else 0)
