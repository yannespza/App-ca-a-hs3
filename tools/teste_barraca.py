"""Barraca 3D (mod/HS3Discovery/Scripts/barraca3d.lua) num jogo de mentira. uso: python tools/teste_barraca.py"""
import math
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


try:
    from lupa.lua54 import LuaRuntime
except ImportError:
    print("(sem o pacote lupa: a parte do mod não rodou)")
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="teste_barraca_") + os.sep
CODIGO = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "barraca3d.lua"), encoding="utf-8").read()


def grava(nome, texto):
    with open(tmp + nome, "w", encoding="utf-8", newline="") as f:
        f.write(texto)


def le(nome):
    with open(tmp + nome, encoding="utf-8") as f:
        return f.read()


LUA = LuaRuntime()
g = LUA.globals()
g.PASTA, g.EUX, g.EUY, g.INCL = tmp, 0.0, 0.0, 0.0
LUA.execute(r"""
AGORA = 1000; os.time = function() return AGORA end; os.clock = function() return AGORA end
LOGS, ATORES, N, ABERTAS = {}, {}, 0, {}
local tipo = type
type = function(o) if tipo(o) == "table" and rawget(o, "IsValid") then return "userdata" end; return tipo(o) end
FName = function(s) return s end
local function obj(t) t.IsValid = function() return not t.apagado end; return t end
local function textura(c) ABERTAS[#ABERTAS + 1] = c; return obj({ arquivo = c, GetFullName = function() return "Texture2D tex" .. #ABERTAS end }) end
local TEX = {}
local function componente() local c; c = obj({ SetMobility = function(_, m) c.mob = m end, SetStaticMesh = function(_, m) c.malha = m.caminho end, SetCollisionEnabled = function(_, n) c.colisao = n end,
    CreateDynamicMaterialInstance = function() return { SetTextureParameterValue = function(_, _, t) c.pintura = t.arquivo end, SetScalarParameterValue = function() end } end,
    SetRelativeScale3D = function(_, e) c.escala = e end, SetCastShadows = function() end, SetIntensityUnits = function() end, SetAttenuationRadius = function() end,
    SetIntensity = function(_, i) c.luz = i end, SetLightColor = function() end }); return c end
local function malha(c) return obj({ caminho = c, GetBoundingBox = function() return { Min = { X = -10, Y = -20, Z = -5 }, Max = { X = 30, Y = 20, Z = 60 } } end }) end
local PC = obj({ Pawn = obj({ K2_GetActorLocation = function() return { X = EUX, Y = EUY, Z = 0 } end }) })
FindFirstOf = function() return PC end
LoadAsset = function(c) return malha(c) end
local GS = obj({ BeginDeferredActorSpawnFromClass = function()
    N = N + 1
    local a; a = obj({ nome = "ator" .. N, filhos = {}, StaticMeshComponent = componente(), GetFullName = function() return "StaticMeshActor ator" .. N end,
        K2_SetActorTransform = function(_, t) a.tf = t end, K2_SetActorRotation = function(_, r) a.rot = r end, K2_DestroyActor = function() a.apagado = true; ATORES[a.nome] = nil end,
        K2_SetActorLocationAndRotation = function(_, p, r) a.pos, a.rot = p, r end,
        AddComponentByClass = function(_, _, _, tf) local c = componente(); c.tf = tf; a.filhos[#a.filhos + 1] = c; return c end, FinishAddComponent = function(_, c) c.pronto = true end })
    local n = a.nome; a.GetFullName = function() return "StaticMeshActor " .. n end
    ATORES[n] = a; return a end, FinishSpawningActor = function() end })
StaticFindObject = function(c)
    if ATORES[c] then return ATORES[c] end
    if c:find("^ator") then return nil end
    if c:find("GameplayStatics") then return GS end
    if c:find("^tex") then return TEX[c] end
    if c:find("KismetRendering") then return obj({ ImportFileAsTexture2D = function(_, _, arq) local t = textura(arq); local n = "tex" .. #ABERTAS; t.GetFullName = function() return "Texture2D " .. n end; TEX[n] = t; return t end }) end
    if c:find("Niagara") then return obj({ SpawnSystemAttached = function(_, ns, pai) FOGO = ns.caminho; return componente() end }) end
    if c:find("^/HS3Core") then return malha(c) end
    if c:find("^/Script") then return obj({}) end
end
LUGAR = { jogador = function() return PC, PC.Pawn end, terreno = function(_, x, y) return 100 + INCL * x end, malha = malha, apagar = function() end, acordar = function() return "x" end,
    tf = function(p) return { Translation = p } end }
loadfile = function() return function() return LUGAR end end
""")


def novo():
    m = LUA.execute(CODIGO)

    def passo(n=1, nivel="Texas_a"):
        for _ in range(n):
            g.AGORA += 2
            m.sincronizar(LUA.table_from({"DIR": tmp, "nivel": nivel, "log": lambda t: g.LOGS.__setitem__(len(g.LOGS) + 1, t)}))
    return passo


def ator(k=0):
    v = list(g.ATORES.values())
    return v[k] if len(v) > k else None


grava("barracas_jogo.txt", "#versao a Texas_a\r\nab12\t0.0\t0.0\t90.0\tBarraca 1\t1000.0,0.0,95.0\r\n")
grava("barraca3d_chao.txt", "ab12\t555.0\t1.00\t2.00\n")               # medida da barraca antiga: não vale mais
grava("barraca3d.txt", "0 Colorado=camuflada Texas=deserto")
passo = novo()
passo(3)
confere(ator() is None, "desligada em Ajustes: nada no jogo")
grava("barraca3d.txt", "1 Colorado=camuflada Texas=deserto")
passo()
a = ator()
confere(a.StaticMeshComponent.malha.endswith("SM_CanvasWallTent_c") and abs(a.tf.Scale3D.X - 0.65) < 1e-6, "barraca com varanda, 65% do tamanho")
confere(a.StaticMeshComponent.pintura.endswith("barraca_lona_deserto.jpg"), "Texas: lona deserto")
passo(4)
confere(abs(a.rot.Yaw + 90) < 0.01, "a varanda (+Y) olha para onde você chega")
confere(abs(a.pos.Z - 100) < 1 and le("barraca3d_chao.txt").strip().split("\t")[1] == "100.0", "medida antiga refeita, e guardada com o giro")
passo(20)
f = [c for c in a.filhos.values()]
confere(len(f) == 9 and sum(1 for c in f if c.luz) == 2 and g.FOGO and len(list(g.LOGS.values())) == 2, "7 acessórios, 2 luzes e o fogo, sem erro no registro")
malhas = [c for c in f if c.malha]
confere(all(c.mob == 2 and c.colisao == 0 and c.pronto for c in malhas), "acessórios presos na barraca, sem colisão")
c = malhas[0]                                                          # cadeira em 75, 262, girada 160
r = math.radians(160)
meio = (c.tf.Translation.X * 0.65 + 10 * math.cos(r), c.tf.Translation.Y * 0.65 + 10 * math.sin(r))
confere(abs(meio[0] - 75) < 0.1 and abs(meio[1] - 262) < 0.1 and abs(c.tf.Scale3D.X * 0.65 - 1) < 1e-6 and abs(c.tf.Translation.Z * 0.65 - 5) < 0.1,
        "a cadeira cai no lugar, no tamanho dela e com o pé no chão")
grava("barraca3d.txt", "1 Colorado=camuflada Texas=verde")
passo()
confere(a.StaticMeshComponent.pintura.endswith("barraca_lona_verde.png") and len(a.filhos) == 9, "trocou em Ajustes: pinta na hora")
grava("barracas_jogo.txt", "#versao b Texas_a\r\n")
passo()
confere(ator() is None, "desmontada: some a barraca inteira")

grava("barracas_jogo.txt", "#versao c Colorado_BlockOut\r\nab12\t0.0\t0.0\t90.0\tBarraca 1\t1000.0,0.0,95.0\r\n")
grava("barraca3d.txt", "1")                                             # app antigo: sem a lona
g.EUX = 40000.0
passo = novo()
passo(6, "Colorado_BlockOut")
a = ator()
confere(a.StaticMeshComponent.pintura.endswith("barraca_lona_camuflada.jpg") and len(a.filhos) == 0, "sem escolha: camuflada; de longe, sem acessórios")

print("FALHOU: " + ", ".join(falhas) if falhas else "tudo certo")
sys.exit(1 if falhas else 0)
