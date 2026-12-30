"""Lista de munição e Mochila na tela do jogo (bridge/municao_tela.py, Scripts/municao_tela.lua e bridge/mochila_jogo.py, 26/12).
A parte do mod roda num jogo de mentira quando o pacote lupa está instalado (pip install lupa); no CI ela é pulada.
python tools/teste_municao.py"""
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import comedouro_tela as ct  # noqa: E402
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
# 30/12 15h57 (dono: "depois de selecionar, quando mexo o mouse pra clicar em colocar, fecha a tela"): um clique vale uma vez só
confere(lista((S, N, N, N), (N, N, N, N), (N, S, N, N), (N, N, N, N), (N, N, N, N), (N, N, N, N), (N, S, N, N), (N, N, N, N))[3:]
        == ["clique", None, None, None, "clique"], "um clique só vale uma vez: mexer o mouse depois não clica de novo")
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
confere(faixa.width == im.width and im.height == mt.altura(8, faixa.height) and im.height < 1700, "8 munições cabem na altura da tela")
curta = [{"id": "A", "nome": ".338 WM", "atual": True, "especies": ["Uapiti"], "outras": []}]
im, faixa = mt.desenhar("Rifle", curta, WEB)
confere(im.size == (mt.LARG, mt.altura(1)) and faixa.size == (mt.LARG, mt.LINHA), "poucas espécies: a lista fica do tamanho de sempre")
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
_d, _f = ImageDraw.Draw(Image.new("RGB", (1, 1))), ImageFont.truetype(os.path.join(WEB, "fontes", "barlow-latin-500-normal.ttf"), 33)
bichos = [f"Veado-de-nome-comprido-{i}" for i in range(16)]
ls = mt.linhas_especies(_d, {"especies": bichos[:8], "outras": bichos[8:]}, _f, 1100)
texto = " ".join(t for t, _ in ls)
confere(all(b in texto for b in bichos) and "+" not in texto and "Em outras reservas: " + bichos[8] in texto, "todas as espécies aparecem, sem \"+ 3\"")
confere(all(_d.textlength(t, font=_f) <= 1100 for t, _ in ls) and [a for _, a in ls] == sorted((a for _, a in ls), reverse=True), "cada linha cabe na janela, com as desta reserva antes")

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
                SetVerticalAlignment = function() end, SetPadding = function(_, p) w.pad = p.Top - p.Bottom; w.lado = p.Left - p.Right end }); return w.Slot end })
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

        # a tela de modelos de comedouro (F3, 30/12) usa o mesmo script
        larg, alt, cart, bot = ct.areas(6)
        ret = lambda r: ",".join(str(int(v)) for v in r)  # noqa: E731
        lua.execute("AGORA = 1000; os.time = function() return AGORA end")

        def modelos(seq, botao=bot, marcado=1):
            app._munt_mandar("modelos", seq, "t.jpg", larg, alt, marcado, ";".join(map(ret, cart)), ret(botao) if botao else "-", "a.png", "m.png", "b.png")
            M.passo(ctx)
            return app._munt_estado(seq)

        def ir(x, y):
            g.MOUSE = lua.table(X=(3840 - larg) / 2 + x, Y=(2160 - alt) / 2 + y)
            if g.FNS[1]:
                g.FNS[1]()

        def em_cima(nome, r):
            w = g.REG[nome]
            return w.vis == 3 and abs(w.lado - (r[0] + r[2] / 2 - larg / 2)) < 1 and abs(w.pad - (r[1] + r[3] / 2 - alt / 2)) < 1
        g.PC.bShowMouseCursor = False
        g.MAO = None
        confere(modelos(20, marcado=2) == "aberta" and em_cima("HS3MuntMarca", cart[1]) and acoes() == ["solto"], "modelos: abre sem arma na mão, com o último escolhido marcado")
        ir(cart[4][0] + 50, cart[4][1] + 50)
        confere(em_cima("HS3MuntDestaque", cart[4]) and em_cima("HS3MuntMarca", cart[1]) and g.REG["HS3MuntBotao"].vis == 1, "modelos: o cartão debaixo do mouse acende, sem marcar")
        pedir("clique", 20)
        confere(em_cima("HS3MuntMarca", cart[4]) and app._munt_estado(20) == "aberta", "modelos: clicar marca e a tela continua aberta")
        ir(10, 10)
        pedir("clique", 20)
        confere(app._munt_estado(20) == "aberta" and g.REG["HS3MuntDestaque"].vis == 1, "modelos: clicar num vão da tela não faz nada")
        g.AGORA += 18
        pedir("vivo", 20)
        g.AGORA += 18
        ir(bot[0] + 5, bot[1] + 5)
        confere(app._munt_estado(20) == "aberta" and em_cima("HS3MuntBotao", bot), "modelos: com o app vivo ela não fecha sozinha; o botão acende")
        pedir("clique", 20)
        confere(app._munt_campos() == ["fechada", "20", "colocar", "5"] and acoes() == ["solto", "preso"][1:]
                and all(g.REG[k].vis == 1 for k in ("HS3MuntLista", "HS3MuntDestaque", "HS3MuntMarca", "HS3MuntBotao")), "modelos: COLOCAR devolve o marcado, some tudo e o mouse volta ao jogo")
        modelos(21, botao=None)
        ir(bot[0] + 5, bot[1] + 5)
        pedir("clique", 21)
        confere(app._munt_estado(21) == "aberta", "modelos: com o COLOCAR apagado, clicar nele não faz nada")
        ir(-30, 100)
        pedir("clique", 21)
        confere(app._munt_campos() == ["fechada", "21", "fora"], "modelos: clicar fora fecha sem escolher")
        g.PC.bShowMouseCursor = False
        g.MAO = "ID_X"
        acoes()
        confere(abrir(22) == "aberta" and g.REG["HS3MuntMarca"].vis == 1, "modelos: a lista de munição continua abrindo igual depois")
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

    def fechar(self, h):
        self.feito.append("fechar")
        self.vivas.discard(h)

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
c.ultima = -9                     # como se tivesse passado meio segundo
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
confere(c.tecla(2) is True, "painel: a página atende a tecla antes do app e fecha")
c.passo(2.01, True)
confere(not c.aberta and feitos(j) == ["abrir", "mostrar", "esconder", "trazer"], "painel: o app vê o mesmo toque depois e não reabre")
c.passo(2.2, False)
c.passo(3, True)
confere(c.aberta, "painel: no toque seguinte abre normalmente")
c, j, av = nova()
j.vivas.add(BAG)
c.recolher()
confere(feitos(j) == ["esconder", "fechar"] and c.h is None and BAG not in j.vivas, "painel: a janela que sobrou de antes de o app reiniciar é fechada")
c.passo(1, True)
confere(feitos(j) == ["abrir", "mostrar"], "painel: a próxima vez abre a página da versão nova")
c, j, av = nova(cheia=True)
c.passo(1, True)
confere(feitos(j) == [] and av == [mj.TELA_CHEIA], "mochila: jogo em tela cheia, avisa e não abre")
c, j, av = nova(na_frente=OUTRA)
c.passo(1, True)
confere(feitos(j) == [], "mochila: fora do jogo a tecla não faz nada")
confere(voz_cao.tecla_que_vale({"municao_tecla": "Y"}, "mochila_tecla", "Y") is None
        and voz_cao.tecla_que_vale({}, "mochila_tecla", "Y") == "Y", "mochila: tecla repetida com outra opção não vale")

# a medida da página só vale se couber na janela como uma página do Edge cabe (se não, nada é recortado)
J = (100, 100, 1892, 1396)
confere(mj.pagina_dentro(J, (107, 137, 1885, 1389)), "recorte: página com a barra de título em cima vale")
confere(mj.pagina_dentro(J, J), "recorte: página do tamanho da janela vale")
confere(not mj.pagina_dentro(J, (107, 137, 800, 1389)) and not mj.pagina_dentro(J, (107, 700, 1885, 1389))
        and not mj.pagina_dentro(J, (0, 0, 1778, 1252)) and not mj.pagina_dentro(J, (107, 137, 137, 167)),
        "recorte: medida estranha (estreita, baixa demais, fora da janela ou minúscula) não recorta")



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

# ---- 28/12: reserva zerada (o jogo tira a etiqueta Spare): o app conta como 0 e o mod enche
ZERADA = {"mochila": [{"item": "x"}], "municao": [{"arma": "ID_Wildcat_C", "Amount": 2, "Chamber": 1, "Size": 10, "max": 20},
                                                   {"arma": "ID_ScentKiller_X15_C", "Amount": 5}]}
_eq = equip([("A", ZERADA)])[0]
confere(_eq["municao"][0]["Spare"] == 0 and "Spare" not in _eq["municao"][1], "reserva zerada vale 0; item sem reserva (tira-cheiro) fica de fora")
_c = types.SimpleNamespace(em_reserva=lambda: True, equipamento=lambda: _eq)
confere([(m["total"], m["max"]) for m in companion.Companion.municao_baixa(_c)] == [(3, 20)], "aviso de munição baixa aparece com a reserva zerada")
try:
    from lupa.lua54 import LuaRuntime as _LR
except ImportError:
    _LR = None
if _LR:
    _l = _LR()
    _m = _l.execute(open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "municao.lua"), encoding="utf-8").read())
    _l.execute(r"""
    function encher(M, recusa)
        local P = "Inventory.Weapon.Properties.Ammo."
        local function tag(n) return { TagName = { ToString = function() return n end } } end
        local function sim() return true end
        local function item(nome, max, conta)
            local pilhas = {}
            for k, v in pairs(conta) do if v > 0 then pilhas[#pilhas + 1] = { Tag = tag(P .. k), StackCount = v } end end
            local frag = { InitialItemStats = { ForEach = function(_, f)
                if max then f({ get = function() return tag(P .. "Spare") end }, { get = function() return max end }) end end } }
            return { IsValid = sim, StatTags = { Stacks = pilhas },
                ItemDef = { IsValid = sim, GetCDO = function() return { Fragments = { frag } } end,
                            GetFName = function() return { ToString = function() return nome end } end },
                AddStatTagStack = function(self, t, n)
                    if recusa then return end
                    for _, p in ipairs(pilhas) do if p.Tag.TagName:ToString() == t.TagName.n then p.StackCount = p.StackCount + n; return end end
                    pilhas[#pilhas + 1] = { Tag = tag(t.TagName.n), StackCount = n }
                end }
        end
        FName = function(n) return { n = n } end
        local A = item("Wildcat", 20, { Spare = 0, Amount = 2, Size = 10, Chamber = 1 })
        local B = item("BRX1", 16, { Spare = 13, Amount = 4, Size = 5 })
        local C = item("ScentKiller", nil, { Amount = 5 })
        local D = item("Desmontado", 20, { Size = 10 }); D.ItemDef = { IsValid = function() return false end }
        FindAllOf = function() return { A, B, C, D } end
        local r
        M.recarregar({ log = function() end, emit = function(_, d) r = d end }, 0, "x")
        local function spare(i) for _, p in ipairs(i.StatTags.Stacks) do if p.Tag.TagName:ToString() == P .. "Spare" then return p.StackCount end end return 0 end
        return r.ok, r.balas, spare(A), spare(B), #C.StatTags.Stacks
    end""")
    confere(tuple(_l.globals().encher(_m, False)) == (True, 23, 20, 16, 1), "mod: enche a arma de reserva zerada e a outra; não mexe no tira-cheiro nem no item desmontado")
    confere(tuple(_l.globals().encher(_m, True))[:2] == (False, 0), "mod: se o jogo não guardar as balas, diz que não aceitou")
else:
    print("(sem o pacote lupa: a parte do mod não rodou)")

print("FALHAS:", falhas)
if __name__ == "__main__":
    sys.exit(1 if falhas else 0)
