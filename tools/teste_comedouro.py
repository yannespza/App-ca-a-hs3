"""Comedouro (mod/HS3Discovery/Scripts/comedouro.lua) num jogo de mentira. uso: python tools/teste_comedouro.py"""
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

tmp = tempfile.mkdtemp(prefix="teste_comedouro_") + os.sep
NV = "Colorado_BlockOut"


def grava(nome, texto):
    with open(tmp + nome, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


grava(f"horarios_{NV}.json", '{"ts":1,"especies":{"Animals.Types.Elk":{"comer":[[4.383,9.683],[14.283,19.6]],"dormir":[[19.6,4.383]]},'
      '"Animals.Types.Deer.MountainMule":{"periodo":"Crepuscular","comer":[[4.383,9.683]]},"Animals.Types.Wolf.Gray":{"comer":[[0.0,23.9]]},'
      '"Animals.Types.Deer.WhiteTail":{"dormir":[[19.6,4.383]],"comer":[[19.0,5.0]]}}}')
LUA = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "comedouro.lua"), encoding="utf-8").read()


def n_pecas(g):
    return len(list(g.ATORES.keys()))


def jogo(chao=0.0, hora=8.0, dist=1000.0, tortura=0.0, quebra=False):
    lua = LuaRuntime()
    g = lua.globals()
    g.DIR, g.CHAO, g.HORA, g.DIST, g.TORTO, g.QUEBRA = tmp, chao, hora, dist, tortura, quebra
    g.NV = NV
    lua.execute(r"""
    LOGS, ATORES, CHAMADAS, N = {}, {}, {}, 0
    -- caixas com o pino em lugares diferentes, de propósito
    local CAIXAS = { SM_Barn_FencePost_a = { {-7,-7,-20}, {7,7,140} }, SM_Pallet_a = { {0,0,0}, {118,100,15} },
        SM_Barrel_a = { {-30,-30,0}, {30,30,90} }, Sphere = { {-50,-50,-50}, {50,50,50} } }
    local function v(t) return { X = t[1], Y = t[2], Z = t[3] } end
    FName = function(s) return setmetatable({}, { __name = s }) end
    NOME = function(n) return getmetatable(n).__name end
    local tipo = type
    type = function(o) local m = getmetatable(o); if tipo(o) == "table" and m and m.__name then return "userdata" end; return tipo(o) end
    ABERTAS = 0
    LG = { ok = function(o) return o ~= nil end, ator = function(n) return n and { arquivo = n } or nil end,
        malha = function(c)
            if c:find("Default__") then return { AnimalGender = 2, MinAgeDays = 0, MaxAgeDays = 99999, MinScore = 0.0, MaxScore = 9999.0 } end
            if QUEBRA and c:find("Barrel") then return nil end
            local b = CAIXAS[c:match("([^%.]+)$")] or { {-20,-10,0}, {20,10,25} }
            return { caminho = c, GetBoundingBox = function() return { Min = v(b[1]), Max = v(b[2]) } end, b = b }
        end,
        criar = function(_, classe, pos, antes)
            N = N + 1
            local a = { nome = "ator" .. N }
            a.StaticMeshComponent = { SetMobility = function() end, SetStaticMesh = function(_, m) a.malha = m end, SetCollisionEnabled = function(_, c) a.colisao = c end,
                CreateDynamicMaterialInstance = function() return { SetTextureParameterValue = function(_, _, t) a.pintura = t.arquivo end, SetScalarParameterValue = function() end } end }
            a.SetActorScale3D = function(_, e) a.escala = e end
            a.K2_SetActorLocationAndRotation = function(_, p, r) a.pos, a.rot = p, r end
            antes(a); ATORES[a.nome] = a
            return a
        end,
        caminho = function(a) return a.nome or a.arquivo end, apagar = function(n) ATORES[n] = nil end,
        terreno = function(_, x) if CHAO == nil then return nil end; return CHAO + TORTO * x / 100 end,
        distancia = function() return DIST end,
        jogador = function() return {}, { K2_GetActorLocation = function() return {} end } end }
    StaticFindObject = function() return { ImportFileAsTexture2D = function(_, _, c) ABERTAS = ABERTAS + 1; return { arquivo = c } end,
        AttractAnimalToLocation = function(_, ...)
        local f = io.open(DIR .. "comedouro_chamando.txt"); TRAVADO = f ~= nil; if f then f:close() end
        CHAMADAS[#CHAMADAS + 1] = { ... } end } end
    FindFirstOf = function() return { CurrentSolarTime = HORA } end
    """)
    m = lua.execute(LUA)

    def passo(n=1, so_apagar=False):
        for _ in range(n):
            m.sincronizar(lua.table_from({"DIR": tmp, "nivel": NV, "LG": g.LG, "so_apagar": so_apagar, "log": lambda t: g.LOGS.__setitem__(len(g.LOGS) + 1, t)}))
    return lua, g, m, passo


grava("comedouros_jogo.txt", f"#versao a {NV}\nab12\t0.0\t0.0\t90.0\t30.0\n")
grava("comedouro.txt", "0")
lua, g, m, passo = jogo()
passo(20)
confere(n_pecas(g) == 0 and len(g.CHAMADAS) == 0, "chave desligada: nada é criado e nada é chamado")

grava("comedouro.txt", "1")
passo(1)
confere(n_pecas(g) == 1, "uma peça por segundo")
passo(len(m.PECAS) - 1)
pecas = {}
for a in g.ATORES.values():
    b, e, r = a.malha.b, a.escala, a.rot
    cantos = []
    for x in (b[1][1], b[2][1]):
        for y in (b[1][2], b[2][2]):
            for z in (b[1][3], b[2][3]):
                o = m.gira(lua.table_from([x * e.X, y * e.Y, z * e.Z]), r.Pitch, r.Yaw, r.Roll)
                cantos.append((a.pos.X + o[0], a.pos.Y + o[1], a.pos.Z + o[2]))
    pecas.setdefault(a.malha.caminho.split(".")[-1], []).append(cantos)
zs = {k: (min(c[2] for c in v[0]), max(c[2] for c in v[0])) for k, v in pecas.items()}
meio = {k: (sum(c[0] for c in v[0]) / 8, sum(c[1] for c in v[0]) / 8) for k, v in pecas.items()}
confere(n_pecas(g) == 13 and len(pecas["SM_Barn_FencePost_a"]) == 4, "13 peças: 4 mourões, estrado, tambor, 3 sacos, balde, monte de grãos e 2 punhados soltos")
confere(all(a.colisao == 0 for a in g.ATORES.values()), "peças sem colisão: o bicho não trava nelas")
confere(abs(zs["SM_Pallet_a"][0] - 130) < 0.1, "estrado a 1,30 m do chão")
confere(abs(zs["SM_Barrel_a"][0] - zs["SM_Pallet_a"][1]) < 0.1 and abs(zs["SM_Barrel_a"][1] - zs["SM_Barrel_a"][0] - 88) < 0.1, "tambor de 88 cm apoiado em cima do estrado")
confere(all(abs(v) < 0.1 for k in ("SM_Pallet_a", "SM_Barrel_a", "Sphere") for v in meio[k]), "estrado, tambor e grãos no centro, com o pino do modelo em qualquer lugar")
confere(abs(zs["Sphere"][1] - 15) < 0.1 and abs(zs["Sphere"][0] + 15) < 0.1, "monte de grãos com 15 cm para fora do chão")
pintadas = sorted(a.malha.caminho.split(".")[-1] for a in g.ATORES.values() if a.pintura and a.pintura.endswith("comedouro_milho.jpg"))
confere(pintadas == ["SM_Pebbles_a", "SM_Pebbles_b", "Sphere"] and g.ABERTAS == 1, "só os grãos levam a textura de milho, aberta uma vez")
confere(os.path.getsize(os.path.join(AQUI, "..", "mod", "HS3Discovery", "icones", "comedouro_milho.jpg")) < 3e6, "a textura vai junto com o mod")
topos = [sorted(c, key=lambda q: -q[2])[:4] for c in pecas["SM_Barn_FencePost_a"]]
confere(all(abs((sum(q[0] for q in t) / 4) ** 2 + (sum(q[1] for q in t) / 4) ** 2 - 46 ** 2 - 38 ** 2) < 5 for t in topos)
        and all(abs(max(q[2] for q in t) - 130) < 2 for t in topos), "os 4 mourões chegam embaixo do estrado, inclinados para dentro")

passo(1)
tags = [g.NOME(t.TagName) for t in g.CHAMADAS[1][5].GameplayTags.values()]
confere(len(g.CHAMADAS) == 1 and tags == ["Animals.Types.Deer.MountainMule", "Animals.Types.Elk"], "às 8h chama só uapiti e veado-mula, nunca lobo")
c = g.CHAMADAS[1]
confere((c[2], c[4], c[6], c[7], c[8]) == (250.0, 0.5, 2, 0, 99999), "250 m, metade da chance do chamador, idade e pontos do próprio chamador")
confere(g.TRAVADO is True and not os.path.exists(tmp + "comedouro_chamando.txt"), "a trava existe durante a chamada e some depois")
passo(30)
confere(len(g.CHAMADAS) == 1, "não chama de novo antes de 2 minutos")
grava("comedouros_jogo.txt", f"#versao b {NV}\n")
passo(1, so_apagar=True)
confere(n_pecas(g) == 0, "desmontado no app: todas as peças somem, mesmo no período calmo")

grava("comedouros_jogo.txt", f"#versao c {NV}\nab12\t0.0\t0.0\t90.0\t30.0\n")
lua, g, m, passo = jogo(hora=12.0)
passo(15)
confere(n_pecas(g) == 13 and len(g.CHAMADAS) == 0, "fora da hora de comer: montado, mas não chama")
confere(list(m.comendo(open(tmp + f"horarios_{NV}.json").read(), 23.0).values()) == ["Animals.Types.Deer.WhiteTail"], "horário que passa da meia-noite")
lua, g, m, passo = jogo(dist=90000.0)
passo(5)
confere(n_pecas(g) == 0 and len(g.CHAMADAS) == 1, "longe: não monta (chão errado), mas o lugar continua atraindo")
lua, g, m, passo = jogo(tortura=80.0)
passo(5)
confere(n_pecas(g) == 0 and any("inclinado" in t for t in g.LOGS.values()), "chão inclinado demais: não monta e anota")
lua, g, m, passo = jogo(quebra=True)
passo(20)
confere(n_pecas(g) == 0 and sum("não carregou" in t for t in g.LOGS.values()) == 1, "peça que não carrega: desmonta tudo e não insiste")
grava("comedouro_chamando.txt", "chamando")
lua, g, m, passo = jogo()
passo(20)
confere(n_pecas(g) == 13 and len(g.CHAMADAS) == 0, "se o jogo fechou durante uma chamada, nunca mais chama")
lua, g, m, passo = jogo()
passo(5, so_apagar=True)
confere(n_pecas(g) == 0, "período calmo depois do carregamento: não cria nada")

print(f"\nFALHAS: {len(falhas)}")
sys.exit(1 if falhas else 0)
