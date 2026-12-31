"""Comedouro (mod/HS3Discovery/Scripts/comedouro.lua) num jogo de mentira. uso: python tools/teste_comedouro.py"""
import os
import sys
import tempfile
import time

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


LUA = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "comedouro.lua"), encoding="utf-8").read()


def n_pecas(g):
    return len(list(g.ATORES.keys()))


def jogo(chao=0.0, dist=1000.0, tortura=0.0, quebra=False):
    lua = LuaRuntime()
    g = lua.globals()
    g.DIR, g.CHAO, g.DIST, g.TORTO, g.QUEBRA = tmp, chao, dist, tortura, quebra
    g.NV = NV
    lua.execute(r"""
    LOGS, ATORES, CHAMADAS, N = {}, {}, {}, 0
    -- caixas com o pino em lugares diferentes, de propósito
    local CAIXAS = { SM_Log_c = { {-20,-17,-2}, {304,17,30} }, SM_Pallet_a = { {0,0,0}, {118,100,15} },
        SM_Barrel_h = { {-30,-30,0}, {30,30,90} }, Sphere = { {-50,-50,-50}, {50,50,50} },
        Cone = { {-50,-50,-50}, {50,50,50} }, Cylinder = { {-50,-50,-50}, {50,50,50} } }
    local function v(t) return { X = t[1], Y = t[2], Z = t[3] } end
    FName = function(s) return setmetatable({}, { __name = s }) end
    NOME = function(n) return getmetatable(n).__name end
    local tipo = type
    type = function(o) local m = getmetatable(o); if tipo(o) == "table" and m and m.__name then return "userdata" end; return tipo(o) end
    ABERTAS = 0
    LG = { ok = function(o) return o ~= nil end, ator = function(n) for _, b in ipairs(BICHOS or {}) do if b.nome == n then return b end end; return n and { arquivo = n } or nil end,
        malha = function(c)
            if QUEBRA and c:find("Barrel") then return nil end
            local b = CAIXAS[c:match("([^%.]+)$")] or { {-20,-10,0}, {20,10,25} }
            return { caminho = c, GetBoundingBox = function() return { Min = v(b[1]), Max = v(b[2]) } end, b = b }
        end,
        criar = function(_, classe, pos, antes)
            N = N + 1
            local a = { nome = "ator" .. N }
            a.StaticMeshComponent = { SetMobility = function() end, SetStaticMesh = function(_, m) a.malha = m end, SetCollisionEnabled = function(_, c) a.colisao = c end, SetMaterial = function(_, _, m) a.material = m.caminho end,
                CreateDynamicMaterialInstance = function() return { SetTextureParameterValue = function(_, _, t) a.pintura = t.arquivo end, SetScalarParameterValue = function() end } end }
            a.SetActorScale3D = function(_, e) a.escala = e end
            a.K2_SetActorLocationAndRotation = function(_, p, r) a.pos, a.rot = p, r end
            antes(a); ATORES[a.nome] = a
            return a
        end,
        acordar = function() ACORDOU = (ACORDOU or 0) + 1; ACORDADO = "carregador"; return "carregador" end,
        caminho = function(a) return a.nome or a.arquivo end, apagar = function(n) if n == "carregador" then ACORDADO = nil end; ATORES[n] = nil end,
        terreno = function(_, x) if CHAO == nil then return nil end; return CHAO + TORTO * x / 100 end,
        distancia = function(a, x, y) if a.X then return math.sqrt((a.X - x) ^ 2 + (a.Y - y) ^ 2) end; return DIST end,
        jogador = function() return {}, { K2_GetActorLocation = function() return EU or {} end, GetOuter = function() return { nivel = true } end } end }
    -- item do jogo: só aparece depois de carregada a classe (LoadAsset no Default__ não carrega nada, como no jogo)
    MEMORIA, CARREGOU, COPIAS = {}, {}, 0
    local function listaDe(nome) return setmetatable({ especie = nome, GameplayTags = { ForEach = function(self, f) local g = { TagName = nome }; f(1, { get = function() return setmetatable({}, { __newindex = function(_, _, v) self.dona.especie = NOME(v) end }) end }) end } }, { __name = "tags" }) end
    local function itemDe(c)
        local t = listaDe(c:match("Instance_(%a+)")); t.GameplayTags.dona = t
        return { AnimalGender = 2, MinAgeDays = 0, MaxAgeDays = 99999, MinScore = 0.0, MaxScore = 9999.0, DurationSeconds = 30.0, ProbabilityOfSuccess = 1.0, AnimalTags = t }
    end
    LoadAsset = function(c) CARREGOU[#CARREGOU + 1] = c; if SEM_ISCA or c:find("Default__") then return nil end; MEMORIA[c:match("([^%.]+)$")] = itemDe(c); return {} end
    StaticConstructObject = function(classe, dono) COPIAS = COPIAS + 1; NO_NIVEL = dono.nivel == true; return itemDe(classe.caminho) end
    StaticFindObject = function(c)
        local cdo = c:match("Default__(B_.+)$")
        if cdo then ITEM = MEMORIA[cdo] and c or ITEM; return MEMORIA[cdo] end
        if c:find("B_%a+Instance_") then return { caminho = c } end
        return { ImportFileAsTexture2D = function(_, _, c) ABERTAS = ABERTAS + 1; return { arquivo = c } end,
        AttractAnimalToLocation = function(_, ...)
        local f = io.open(DIR .. "comedouro_chamando.txt"); TRAVADO = f ~= nil; if f then f:close() end
        CHAMADAS[#CHAMADAS + 1] = { ... } end } end
    BICHOS = {}
    function bicho(tag, x, morto)
        BICHOS[#BICHOS + 1] = { nome = 'b' .. #BICHOS, K2_GetActorLocation = function() return { X = x, Y = 0, Z = 0 } end, SpeciesTag = { TagName = { ToString = function() return tag end } }, AnimalBehaviourComp = { bIsDead = morto, bCanExecuteVocalization = true, Vocalization = 1 } }
    end
    FindAllOf = function() return BICHOS end
    AGORA = 1000; os.time = function() return AGORA end; SUB = 0; os.clock = function() return AGORA + SUB end; DEITADO = true
    -- conduzir.lua tem o teste dele (teste_conduzir.py); aqui, um de mentira que escolhe o primeiro bicho que serve
    QUADROS, FIM, ESCOLHAS = 0, nil, 0
    GRITOS = {}; GR = { dar = function(a, esp, d, vez) GRITOS[#GRITOS + 1] = { a.nome, esp, d, vez }; return true end, usar = function() end, limpar = function() LIMPOU = (LIMPOU or 0) + 1 end, sinal = function(a, vez) SINAIS = (SINAIS or 0) + 1; return true end }
    ULTIMO = nil
    PUXOU, PAROU = {}, 0          -- puxar.lua também é testado em teste_conduzir.py
    PX = { usar = function() end, qual = function() return QUAL end, andando = function() return false end, quadro = function() end, parar = function() PAROU = PAROU + 1 end,
        pedir = function(_, id, b, esp, x, y, ids) local n = 0; for _ in pairs(ids) do n = n + 1 end; PUXOU[#PUXOU + 1] = { id, esp, x, y, n, ids["-7"] == true }; return true end }
    CD = { usar = function() end, passo = function() return FIM end, quadro = function() QUADROS = QUADROS + 1 end,
        escolher = function(b, serve, evitar)
            ESCOLHAS = ESCOLHAS + 1
            for _, a in ipairs(BICHOS) do
                local esp, d = a.SpeciesTag.TagName:ToString(), math.abs(a:K2_GetActorLocation().X - b.x)
                if serve(esp) and (evitar[a.nome] or 0) <= AGORA then ULTIMO = { esp = esp, d = d, animais = { { nome = a.nome, d = d, deitado = DEITADO } } }; return ULTIMO end
            end
        end }
    """)
    m = lua.execute(LUA)

    def passo(n=1, so_apagar=False):
        for _ in range(n):
            m.sincronizar(lua.table_from({"DIR": tmp, "nivel": NV, "LG": g.LG, "CD": g.CD, "GR": g.GR, "PX": g.PX, "so_apagar": so_apagar, "log": lambda t: g.LOGS.__setitem__(len(g.LOGS) + 1, t)}))
            for _q in range(2):
                g.SUB, quadros = g.SUB + 0.31, g.QUADROS         # as outras peças do segundo
                m.calar()
                g.QUADROS = quadros
    return lua, g, m, passo


grava("comedouros_jogo.txt", f"#versao a {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\n")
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
confere(n_pecas(g) == 15 and len(pecas["SM_Log_c"]) == 4, "15 peças: 4 mourões, estrado, tambor, funil, cano, 3 sacos, balde, monte de grãos e 2 punhados soltos")
confere(all(a.colisao == 0 for a in g.ATORES.values()), "peças sem colisão: o bicho não trava nelas")
confere(abs(zs["SM_Pallet_a"][0] - 130) < 0.1, "estrado a 1,30 m do chão")
confere(abs(zs["SM_Barrel_h"][0] - zs["SM_Pallet_a"][1]) < 0.1 and abs(zs["SM_Barrel_h"][1] - zs["SM_Barrel_h"][0] - 88) < 0.1, "tambor de 88 cm apoiado em cima do estrado")
confere(all(abs(v) < 0.1 for k in ("SM_Pallet_a", "SM_Barrel_h", "Sphere") for v in meio[k]), "estrado, tambor e grãos no centro, com o pino do modelo em qualquer lugar")
confere(abs(zs["Sphere"][1] - 15) < 0.1 and abs(zs["Sphere"][0] + 15) < 0.1, "monte de grãos com 15 cm para fora do chão")
largura = {k: max(c[0] for c in pecas[k][0]) - min(c[0] for c in pecas[k][0]) for k in ("Cone", "Cylinder")}
confere(abs(zs["Cone"][1] - 130) < 0.1 and abs(zs["Cone"][0] - 110) < 0.1 and 27 < largura["Cone"] < 41 and all(abs(v) < 0.1 for v in meio["Cone"]), "funil de 28 cm encostado embaixo do estrado, no centro")
confere(abs(zs["Cylinder"][0] - 26) < 0.1 and 110 < zs["Cylinder"][1] < 120 and largura["Cylinder"] < 8 and all(abs(v) < 0.1 for v in meio["Cylinder"]), "cano fino: entra no funil e para um palmo acima do milho")
confere(sorted(a.malha.caminho.split(".")[-1] for a in g.ATORES.values() if a.material and "Kitchenset_Metal_a" in a.material) == ["Cone", "Cylinder"], "funil e cano levam o metal escuro")
pintadas = sorted(a.malha.caminho.split(".")[-1] for a in g.ATORES.values() if a.pintura and a.pintura.endswith("comedouro_milho.jpg"))
confere(pintadas == ["SM_Pebbles_a", "SM_Pebbles_b", "Sphere"] and g.ABERTAS == 1, "só os grãos levam a textura de milho, aberta uma vez")
confere(os.path.getsize(os.path.join(AQUI, "..", "mod", "HS3Discovery", "icones", "comedouro_milho.jpg")) < 3e6, "a textura vai junto com o mod")
pes = pecas["SM_Log_c"]
topos = [sorted(c, key=lambda q: -q[2])[:4] for c in pes]
confere(all(abs((sum(q[0] for q in t) / 4) ** 2 + (sum(q[1] for q in t) / 4) ** 2 - 46 ** 2 - 38 ** 2) < 5 for t in topos)
        and all(abs(sum(q[2] for q in t) / 4 - 130) < 0.1 for t in topos) and all(abs(min(q[2] for q in c) + 28) < 7 for c in pes),
        "os 4 pés (toras) vão de baixo da terra até embaixo do estrado, inclinados para dentro")

def tipo(k):
    return g.CHAMADAS[k][5].especie


def espera(seg):
    g.AGORA += seg
    passo(1)
    return len(g.CHAMADAS)


confere(espera(10) == 0 and not g.LOGS[1], "ninguém por perto: não chama")
g.bicho("Animals.Types.Wolf.Gray", 3000.0, False)
confere(espera(10) == 0, "lobo não serve para o comedouro de milho")
g.bicho("Animals.Types.Elk", 25000.0, False)
g.bicho("Animals.Types.Deer.MountainMule", 9000.0, False)
confere(espera(10) == 1 and tipo(1) == "Animals.Types.Elk", "escolhe um bando e chama só a espécie dele")
c = g.CHAMADAS[1]
confere((c[2], c[3], c[4]) == (255.0, 30.0, 1.0) and tuple(c[k] for k in (6, 7, 8, 9, 10)) == (2, 0, 0, 0.0, 0.0), "a chamada só alcança o bando escolhido (250 m)")
confere(g.TRAVADO is True and not os.path.exists(tmp + "comedouro_chamando.txt"), "a trava existe durante a chamada e some depois")
confere(espera(29) == 1 and espera(1) == 2 and espera(30) == 3 and tipo(3) == "Animals.Types.Elk", "isca cheia: chama a cada 30 s, sempre o mesmo bando")
confere("GameplayTags =" not in "\n".join(x.split("--")[0] for x in LUA.splitlines()), "nunca monta a lista de espécies no Lua (fechou o jogo em 29/12)")
lua2, g2, m2, passo2 = jogo()
g2.DEITADO = False
g2.bicho("Animals.Types.Elk", 20000.0)
passo2(80)
confere(len(g2.CHAMADAS) == 0 and any("bando de" in x for x in g2.LOGS.values()), "bando de pé: vem só com a condução, sem a chamada (que pesa)")
g2.EU = lua2.eval("{ X = 0, Y = 0, Z = 0 }")
g2.ULTIMO.grita, g2.ULTIMO.gritou = g2.ULTIMO.animais[1].nome, 1
m2.calar()
m2.calar()
confere(g2.ULTIMO.avisa is True and len(g2.GRITOS) == 1 and g2.GRITOS[1][2] == "Animals.Types.Elk" and any("grito 1" in x for x in g2.LOGS.values()),
        "o grito do bando que aceitou toca uma vez só")
confere(g2.SINAIS == 1 and g2.LIMPOU > 0, "e o símbolo do jogo aparece na direção dele")
confere([m.intervalo(x) for x in (100, 50, 1)] == [30, 45, 59.7], "com a isca acabando, espaça até 1 min")
m.calar()
confere(g.QUADROS == 1, "o bando escolhido é conduzido a cada quadro")
g.FIM = "susto"
g.AGORA += 1
m.calar()
g.FIM = None
n = len(g.CHAMADAS)
confere(g.QUADROS == 1 and espera(1) == n and any("susto" in x for x in g.LOGS.values()), "assustou: solta na hora")
m.calar()
confere(espera(170) == n and g.QUADROS == 1, "depois do susto, 3 minutos sem escolher ninguém")
confere(espera(10) == n + 1 and tipo(n + 1) == "Animals.Types.Deer.MountainMule", "passado o susto escolhe outro; o assustado fica em paz mais tempo")

grava("comedouros_jogo.txt", f"#versao v {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t0\n")
antes = len(g.CHAMADAS)
passo(20)
confere(n_pecas(g) == 12 and espera(300) == antes and not any(a.pintura for a in g.ATORES.values()), "milho acabou: os grãos somem, o tambor fica e nada é chamado")
grava("comedouros_jogo.txt", f"#versao w {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\n")
passo(3)
confere(n_pecas(g) == 15, "abastecido: os grãos voltam")
grava("comedouros_jogo.txt", f"#versao b {NV}\n")
passo(1, so_apagar=True)
confere(n_pecas(g) == 0, "desmontado no app: todas as peças somem, mesmo no período calmo")

grava("comedouros_jogo.txt", f"#versao c {NV}\n" + "".join(f"c{i}\t{i * 9000}.0\t0.0\t90.0\t30.0\t100\n" for i in range(10)))
lua, g, m, passo = jogo()
passo(15 * 10)
confere(n_pecas(g) == 150 and len(g.CHAMADAS) == 0, "10 comedouros: 150 peças, uma por segundo")
grava("comedouros_jogo.txt", f"#versao c {NV}\num\t0.0\t0.0\t90.0\t30.0\t100\ndois\t9000.0\t0.0\t90.0\t30.0\t100\n")
lua, g, m, passo = jogo()
passo(32)
g.bicho("Animals.Types.Elk", 5000.0, False)
for _ in range(30):
    g.AGORA += 1
    passo()
confere(sum("bando de" in x for x in g.LOGS.values()) == 1, "dois comedouros, um bando: só um dos dois fica com ele")
# 30/12 11h53 (dono: "coiotes chegaram a uns 219 m e pararam"): a chamada de um lugar novo renovava o lugar antigo
grava("comedouros_jogo.txt", f"#versao p {NV}\nvelho\t0.0\t0.0\t90.0\t30.0\t100\tfelino\n")
lua, g, m, passo = jogo()
g.bicho("Animals.Types.Fox.Red", 5000.0, False)


def vai(seg):
    antes = len(g.CHAMADAS)
    for _ in range(seg):
        g.AGORA += 1
        passo()
    return [g.CHAMADAS[i + 1][1].X for i in range(antes, len(g.CHAMADAS))]


confere(len(vai(100)) >= 2 and g.CHAMADAS[1][5].especie == "Animals.Types.Fox.Red", "raposa: entrou no comedouro dos coiotes")
grava("comedouros_jogo.txt", f"#versao q {NV}\nnovo\t20000.0\t0.0\t90.0\t30.0\t100\tfelino\n")
g.LOGS = lua.table()
r = vai(250)
confere(r == [] and any("bando de" in x for x in g.LOGS.values()), "desmontou: o novo já pega o mesmo bando, sem a chamada que renovaria o lugar antigo")
lua.execute("BICHOS = {}")
g.bicho("Animals.Types.Fox.Red", 21000.0, False)
lua.execute("BICHOS[1].nome = 'outra'")
r = vai(60)
confere(r == [] and any("bando de" in x for x in g.LOGS.values()), "a chamada de um lugar novo espera 6 min; a condução começa logo")
confere(set(vai(120)) == {20000.0}, "passados os 6 minutos, chama no lugar novo")

grava("comedouros_jogo.txt", f"#versao c {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\n")
lua, g, m, passo = jogo()
g.bicho("Animals.Types.Elk", 9000.0, False)
lua.execute("SEM_ISCA = true")
passo(17)
for _ in range(4):
    g.AGORA += 4
    passo()
confere(len(g.CHAMADAS) == 0 and any("bando de" in t for t in g.LOGS.values()), "item fora da memória: não chama, e o bando vem do mesmo jeito")
lua.execute("SEM_ISCA = false")
g.AGORA += 4
passo()
confere(len(g.CHAMADAS) == 1, "item de volta: chama logo")
lua, g, m, passo = jogo(dist=50000.0)
g.bicho("Animals.Types.Elk", 9000.0, False)
passo(5)
confere(n_pecas(g) == 0 and len(g.CHAMADAS) == 1 and g.ACORDADO == "carregador", "a 500 m: carrega o terreno de lá, não mede antes da hora, e já chama")
g.AGORA += 3
passo(1)
confere(n_pecas(g) == 1, "terreno carregado: começa a montar de longe")
passo(20)
confere(n_pecas(g) == 15 and g.ACORDADO is None and g.ACORDOU == 1, "montado de longe inteiro, e o terreno de lá descansa")
lua, g, m, passo = jogo(dist=50000.0, chao=None)
passo(2)
g.AGORA += 25
passo(3)
confere(n_pecas(g) == 0 and g.ACORDADO is None and g.ACORDOU == 1, "terreno que não carrega: larga e não fica insistindo")
g.AGORA += 301
passo(1)
confere(g.ACORDOU == 2, "5 minutos depois tenta de novo")
lua, g, m, passo = jogo(dist=50000.0)
passo(1)
passo(1, so_apagar=True)
confere(g.ACORDADO is None, "viagem ou carregamento no meio: solta o terreno na hora")

# 30/12 19h22 (dono: "maravilha, pode fazer"): estaca com fita laranja
for modelo_, base_ in (("milho", 15),) + tuple((k, len(list(v.pecas.values()))) for k, v in m.CARNE.items()):
    grava("comedouros_jogo.txt", f"#versao f {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\t{modelo_}\n")
    grava("comedouro.txt", "1 fita")
    lua, g, m, passo = jogo()
    passo(base_ + 12)
    laranjas = [a for a in g.ATORES.values() if a.pintura and a.pintura.endswith("comedouro_fita.jpg")]
    estaca = max(a.pos.Z for a in laranjas) if laranjas else 0
    confere(n_pecas(g) == base_ + 8 and len(laranjas) == 7 and estaca > 280 and not any("fita" in t for t in g.LOGS.values()), f"{modelo_}: estaca com a fita a {estaca / 100:.1f} m de altura")
    grava("comedouro.txt", "1")
    passo(1)
    confere(n_pecas(g) == base_, f"{modelo_}: desligou a fita em Ajustes, só ela sai")
grava("comedouros_jogo.txt", f"#versao c {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\n")
lua, g, m, passo = jogo(dist=90000.0)
g.bicho("Animals.Types.Elk", 9000.0, False)
passo(5)
confere(n_pecas(g) == 0 and g.ESCOLHAS == 0, "a mais de 800 m: não escolhe ninguém")
lua, g, m, passo = jogo(tortura=80.0)
passo(5)
confere(n_pecas(g) == 0 and any("inclinado" in t for t in g.LOGS.values()), "chão inclinado demais: não monta e anota")
lua, g, m, passo = jogo(quebra=True)
passo(20)
confere(n_pecas(g) == 0 and sum("não carregou" in t for t in g.LOGS.values()) == 1, "peça que não carrega: desmonta tudo e não insiste")
grava("comedouro_chamando.txt", "chamando")
lua, g, m, passo = jogo()
g.bicho("Animals.Types.Elk", 9000.0, False)
passo(20)
confere(n_pecas(g) == 15 and len(g.CHAMADAS) == 0 and g.ESCOLHAS == 0, "se o jogo fechou durante uma chamada, nunca mais atrai")
lua, g, m, passo = jogo()
passo(5, so_apagar=True)
confere(n_pecas(g) == 0, "período calmo depois do carregamento: não cria nada")

# urso e lobos (29/12 21h20)
for modelo, especies in (("urso", ["Bear.Black"]), ("lobo", ["Wolf.Gray"]), ("porco", ["Pig.Feral", "Peccary.Collared"]),
                         ("antilope", ["Antelope.Nilgai", "Pronghorn.American", "Sheep.Aoudad"]), ("felino", ["Feline.Cougar", "Canine.Coyote.Plains", "Fox.Red"])):
    grava("comedouro.txt", "1")
    if os.path.exists(tmp + "comedouro_chamando.txt"):
        os.remove(tmp + "comedouro_chamando.txt")
    grava("comedouros_jogo.txt", f"#versao c {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\t{modelo}\n")
    lua, g, m, passo = jogo()
    total, iscas = len(m.CARNE[modelo].pecas), sum(1 for q in m.CARNE[modelo].pecas.values() if q.isca)
    passo(1)
    confere(n_pecas(g) == 3, f"{modelo}: 3 peças por segundo")
    passo(total // 3 + 1)
    confere(n_pecas(g) == total and iscas > 4 and all(a.colisao == 0 for a in g.ATORES.values()), f"{modelo}: {total} peças ({iscas} de isca), sem colisão")
    g.AGORA += 10
    passo(1)
    confere(len(g.CHAMADAS) == 0 and g.COPIAS == 0, f"{modelo}: ninguém por perto, nada é chamado")
    for k, esp in enumerate(especies):
        lua.execute("BICHOS = {}")
        g.bicho("Animals.Types." + esp, 9000.0, False)
        lua.execute(f"BICHOS[1].nome = 'x{k}'; FIM = 'ficou'")
        g.AGORA += 200
        m.calar()
        lua.execute("FIM = nil")
        passo(1)
        g.AGORA += 200
        passo(1)
        confere(g.CHAMADAS[len(g.CHAMADAS)][5].especie == "Animals.Types." + esp, f"{modelo}: serve para {esp}")
    confere(g.NO_NIVEL is True, f"{modelo}: a cópia da isca não fica pendurada no personagem (deixava o braço gigante ao puxar a arma)")
    confere(set(g.CARREGOU.values()) == {"/HS3Weapons/Gear/UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf.B_UrineSprayInstance_Wolf_C"}, f"{modelo}: carrega o item do jogo pela classe, mesmo fora da mochila")
    confere(g.MEMORIA["B_UrineSprayInstance_Wolf_C"].AnimalTags.especie == "Wolf", f"{modelo}: a lista do item do jogo não é alterada")
    if modelo == "antilope":
        sal = [a for a in g.ATORES.values() if a.pintura and a.pintura.endswith("comedouro_sal.jpg")]
        confere(len(sal) == 2 and all(a.malha.caminho.endswith(".Cube") for a in sal) and g.ABERTAS == 2, "antílopes: dois blocos com a textura de sal, e a ração com a de milho")
        confere(os.path.getsize(os.path.join(AQUI, "..", "mod", "HS3Discovery", "icones", "comedouro_sal.jpg")) < 3e6, "a textura do sal vai junto com o mod")
    grava("comedouros_jogo.txt", f"#versao d {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t0\t{modelo}\n")
    passo(5)
    confere(n_pecas(g) == total - iscas, f"{modelo}: a isca acabou, só ela some")
    grava("comedouros_jogo.txt", f"#versao e {NV}\n")
    passo(1)
    confere(n_pecas(g) == 0, f"{modelo}: desmontado, tudo some")

for tortura, chao, nome, quer in ((0.0, 0.0, "plano", (True, None)), (80.0, 0.0, "ladeira", (False, "inclinado")), (0.0, None, "sem chão", (False, "medir"))):
    lua, g, m, passo = jogo(chao=chao, tortura=tortura)
    saiu = []
    m.conferir(lua.table_from({"DIR": tmp, "LG": g.LG, "emit": lambda t, e: saiu.append((t, e.ok, e.ref, e.erro))}), "r1", 0.0, 0.0, 90.0, 30.0)
    confere(len(saiu) == 1 and saiu[0][:3] == ("comedouro_lugar", quer[0], "r1") and (quer[1] is None or quer[1] in saiu[0][3]) and n_pecas(g) == 0,
            f"conferir o chão antes de cobrar: {nome}")

# ------------------------------------------------------------ parte do app
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))
import contextlib  # noqa: E402

import comedouro_tela  # noqa: E402
import comedouros  # noqa: E402
import municao_tela  # noqa: E402
import voz_cao  # noqa: E402


class App(comedouros.Comedouros, comedouro_tela.ComedouroTela, municao_tela.MunicaoTela):
    simular_windows = True
    lock = contextlib.nullcontext()

    def __init__(self):
        self.cfg = {"pasta_mod": tempfile.mkdtemp(prefix="teste_comedouro_app_"), "comedouro_ligado": True}
        self.dados, self.cmd, self.avisos, self.res, self.dentro = {}, [], [], NV, True
        self.estado = {"pos": {"x": 1000.0, "y": 0.0, "z": 50.0}, "yaw": 0.0, "hora": 6.0, "chao": True, "moedas": {"Currency.Credits": 5000}}

    def caminho(self, n): return os.path.join(self.cfg["pasta_mod"], n)
    def reserva(self): return self.res
    def nivel(self): return self.res
    def em_reserva(self): return self.dentro
    def enviar_comando(self, linhas): self.cmd += linhas; return True
    def avisar(self, texto, **_): self.avisos.append(texto)

    def le(self, nome):
        c = os.path.join(self.cfg["pasta_mod"], nome)
        return open(c, encoding="utf-8").read() if os.path.exists(c) else None

    def chao(self, ok=True):
        self.comedouro_lugar({"ref": self.cmd[-1].split()[1], "ok": ok, "erro": None if ok else "O chão à sua frente é inclinado demais."})

    def pagar(self, ok=True):
        self.comedouro_compra({"ref": self.cmd[-1].split()[2], "ok": ok})


a = App()
a.cfg["comedouro_ligado"] = False
a.cuidar_comedouros()
confere(not a.acao_comedouro({"acao": "montar"})["ok"] and a.le("comedouro.txt") is None and not a.cmd, "app: desligado de fábrica, não cobra nem escreve nada para o mod")
a.cfg["comedouro_ligado"] = True
confere(a.acao_comedouro({"acao": "montar"})["ok"] and a.cmd[-1].startswith("comedouro_lugar ali") and a.cmd[-1].endswith(" 2000.0 0.0 50.0 0.0 milho"),
        "app: montar primeiro pergunta ao mod se o chão 10 m à frente serve")
a.chao(False)
confere(not any(c.startswith("cobrar") for c in a.cmd) and not a.comedouros() and "Nada foi cobrado" in a.avisos[-1], "app: chão inclinado: avisa e não cobra")
a.acao_comedouro({"acao": "montar"})
a.chao()
confere(a.cmd[-1].startswith("cobrar 500 "), "app: chão bom, cobra $500")
confere(not a.acao_comedouro({"acao": "montar"})["ok"] and a.cmd[-1].startswith("cobrar 500 "), "app: de novo enquanto paga não cobra outra vez")
a.chao()
confere(sum(c.startswith("cobrar") for c in a.cmd) == 1, "app: resposta repetida do mod não cobra de novo")
a.cuidar_comedouros()
confere(a.le("comedouro.txt") == "1 fita" and a.le("comedouros_jogo.txt").count("\n") == 1, "app: só vai para o jogo depois de pago")
a.pagar()
a.cuidar_comedouros()
cid = a.comedouros()[0]["id"]
confere(a.le("comedouros_jogo.txt").split("\n")[1] == f"{cid}\t2000.0\t0.0\t50.0\t0.0\t100\tmilho", "app: pago, aparece 10 m à frente e com milho")
confere(not a.acao_comedouro({"acao": "montar"})["ok"], "app: não monta outro em cima (menos de 50 m)")
u = App()
confere(u.acao_comedouro({"acao": "modelo", "modelo": "urso"})["ok"] and u.comedouros_resumo()["modelo"] == "urso" and not u.cmd, "app: escolher o modelo não monta nem cobra")
u.acao_comedouro({"acao": "montar"})
confere(u.cmd[-1].endswith(" 0.0 urso"), "app: monta o último modelo escolhido")
u.chao()
u.pagar()
u.cuidar_comedouros()
confere(u.comedouros()[0]["nome"] == "Comedouro de urso 1" and u.le("comedouros_jogo.txt").rstrip().endswith("\t100\turso"), "app: nome e modelo vão para a lista e para o mod")
u.estado["pos"]["x"] = 30000.0
confere(u.acao_comedouro({"acao": "montar", "modelo": "lobo"})["ok"] and u.cmd[-1].endswith(" lobo"), "app: o botão do mapa monta o modelo tocado")
u.chao()
u.pagar()
confere(u.comedouros()[1]["nome"] == "Comedouro de lobos 1", "app: cada modelo tem a sua contagem no nome")
confere(not u.acao_comedouro({"acao": "modelo", "modelo": "peixe"})["ok"], "app: modelo desconhecido é recusado")
confere("50 m" in a.comedouro_impede() and a.comedouro_impede() == a.acao_comedouro({"acao": "montar"})["erro"], "app: o motivo que apaga o COLOCAR é o mesmo que recusa a montagem")

# a tela de escolha da F3 (30/12): o app de verdade com um mod de mentira que responde aos pedidos
JS = open(os.path.join(AQUI, "..", "bridge", "web", "app.js"), encoding="utf-8").read()
confere(all(f'{k}: {{ nome: "{v[2]}", quem: "{v[3]}"' in JS for k, v in comedouros.Comedouros.MODELOS.items()), "tela da F3: mesmos modelos, nomes e bichos do botão do mapa")
confere(all(os.path.exists(os.path.join(AQUI, "..", "bridge", "web", "img", f"comedouro_{k}.jpg")) for k in comedouros.Comedouros.MODELOS), "tela da F3: todo modelo tem foto")


class Tela(App):
    def __init__(self, respostas):
        super().__init__()
        self.respostas, self.pedidos = respostas, []

    def _munt_mandar(self, *c):
        self.pedidos.append(c)
        r = self.respostas.get(c[0])
        if r:
            with open(self.caminho(os.path.join("cards", "munt_estado.txt")), "w") as f:
                f.write(r.replace("SEQ", str(c[1])))
        return True


apertos = {}                                    # tecla -> leituras seguintes (True = apertada)
voz_cao.tecla_foi_apertada = lambda vk: bool(apertos.get(vk) and apertos[vk].pop(0))
voz_cao.jogo_na_frente = lambda: True
comedouro_tela._botoes_trocados = lambda: False
apertos[0x01] = [False, True, False]
t = Tela({"modelos": "aberta SEQ", "clique": "fechada SEQ colocar 5"})
modelo = t.comedouro_escolher()
ped = t.pedidos[0]
confere(modelo == "antilope" and t.cmd[-1].endswith(" antilope") and t.comedouro_modelo() == "antilope", "tela da F3: COLOCAR monta o modelo marcado, e ele fica como o último escolhido")
confere(ped[5] == 1 and ped[6].count(";") == 5 and ped[7] != "-" and os.path.exists(t.caminho(os.path.join("cards", ped[2]))), "tela da F3: seis cartões, o último escolhido marcado e o botão aceso")
apertos.update({0x01: [], 0x72: [True, False, True]})
t = Tela({"modelos": "aberta SEQ"})
confere(t.comedouro_escolher() is None and t.pedidos[-1][0] == "fechar" and not t.cmd, "tela da F3: a F3 de novo fecha sem montar (a que abriu, ainda apertada, não)")
t = Tela({"modelos": "aberta SEQ"})
t.estado["moedas"] = {"Currency.Credits": 10}
apertos.update({0x72: [], 0x1B: [False, True]})
t.comedouro_escolher()
confere(t.pedidos[0][7] == "-" and t.pedidos[-1][0] == "fechar", "tela da F3: sem dinheiro, o COLOCAR fica apagado; Esc fecha")
t = Tela({"modelos": "recusada SEQ menu"})
confere(t.comedouro_escolher() is None and "janela do jogo" in t.avisos[-1], "tela da F3: com uma janela do jogo aberta, diz por que não abriu")
comedouro_tela.RESPOSTA_S = 0.1
t = Tela({})
confere(t.comedouro_escolher() is None and "abra o jogo uma vez" in t.avisos[-1], "tela da F3: jogo aberto com o mod antigo, pede para reabrir")
t.cfg["comedouro_ligado"] = False
t.comedouro_tecla()
confere("Ajustes" in t.avisos[-1], "tela da F3: desligada em Ajustes, avisa no jogo")
a.avisos.clear()
lua, g, m, passo = jogo()
os.replace(os.path.join(a.cfg["pasta_mod"], "comedouros_jogo.txt"), tmp + "comedouros_jogo.txt")
lua, g, m, passo = jogo()
g.bicho("Animals.Types.Elk", 9000.0, False)
passo(16)
confere(n_pecas(g) == 15 and len(g.CHAMADAS) == 1, "app e mod: a lista que o app escreve é a que o mod entende")
a._com_escrito = None
for h in [x % 24 for x in range(7, 6 + 71 + 1)]:
    a.estado["hora"] = float(h)
    a.cuidar_comedouros()
confere(a.comedouros_resumo()["lista"][0]["resta_h"] == 1.0 and not a.avisos, "app: 71 h do jogo depois, resta 1 h de milho")
a.estado["hora"] -= 0.01
a.cuidar_comedouros()
a.estado["hora"] += 0.01
a.cuidar_comedouros()
confere(a.comedouros_resumo()["lista"][0]["resta_h"] == 1.0, "app: a hora que oscila para trás não gasta um dia")
a.res = "Texas_a"
a.estado["hora"] = 20.0
a.cuidar_comedouros()
a.res = NV
a.cuidar_comedouros()
confere(a.comedouros_resumo()["lista"][0]["resta_h"] == 1.0, "app: na outra reserva o milho desta não gasta")
a.estado["hora"] = 22.0
a.cuidar_comedouros()
confere(len(a.avisos) == 1 and a.le("comedouros_jogo.txt").rstrip().endswith("\t0\tmilho") and "O milho do Comedouro de uapiti e veados 1" in a.avisos[0], "app: acabou o milho, avisa uma vez e o mod para")
a.estado["pos"]["x"] = 9000.0
confere("30 m" in a.acao_comedouro({"acao": "abastecer", "id": cid})["erro"], "app: abastecer só de perto")
a.estado["pos"]["x"] = 1000.0
confere(a.acao_comedouro({"acao": "abastecer", "id": cid})["ok"] and a.cmd[-1].startswith("cobrar 100 "), "app: milho custa $100")
a.pagar(False)
confere(a.comedouros()[0]["resta_h"] == 0 and a.aviso_app, "app: pagamento recusado não abastece")
a.acao_comedouro({"acao": "abastecer", "id": cid})
a.pagar()
a.cuidar_comedouros()
confere(a.comedouros()[0]["resta_h"] == 72 and a.le("comedouros_jogo.txt").rstrip().endswith("\t100\tmilho"), "app: abastecido por mais 3 dias")
for i in range(1, 12):
    a.estado["pos"]["x"] = 1000.0 + i * 20000
    r = a.acao_comedouro({"acao": "montar"})
    if r["ok"]:
        a.chao()
        a.pagar()
nomes = [c["nome"] for c in a.comedouros()]
confere(len(nomes) == 10 and len(set(nomes)) == 10 and not r["ok"], "app: no máximo 10 por reserva, com nomes diferentes")
a.acao_comedouro({"acao": "desmontar", "id": cid})
confere(len(a.comedouros()) == 9, "app: desmontar tira da lista")
antes_, a.dentro = a.le("comedouros_jogo.txt"), False
a.cuidar_comedouros()
a.escrever_comedouros_jogo()
confere(a.le("comedouros_jogo.txt") == antes_ and "\tmilho" in antes_, "app: um atraso do app (reserva 'sumiu' por segundos) não desmonta o comedouro no jogo")
a.dentro = True
a.cfg["comedouro_ligado"] = False
a.cuidar_comedouros()
confere(a.le("comedouro.txt") == "0" and len(a.comedouros()) == 9, "app: desligar em Ajustes tira do jogo e guarda os comedouros")

# ---------------------------------------------------------------- 30/12 23h07: chamar com o caçador longe
import simulacao  # noqa: E402
SIM, REL = {}, [time.time() + 10000]
simulacao.bichos = lambda c, validade=30: SIM
comedouros.time.time = lambda: REL[0]
NIL, BIG = "Animals.Types.Antelope.Nilgai", "Animals.Types.Sheep.Bighorn.Texas"
a = App()
a.cfg["comedouro_ligado"] = True
a.pop = {"animais": {i: {"especie": NIL if i < 10 else BIG, "bando": 1 if i < 10 else 2} for i in (1, 2, 3, 10, 11)}}
a.pop_aqui = lambda nivel=None: a.pop
KM = 100000.0


def posto(id_, x, modelo="antilope", resta=50.0):
    return {"id": id_, "x": x, "y": 0.0, "z": 0.0, "giro": 0, "nome": id_, "modelo": modelo, "resta_h": resta}


def em(x):
    return {"x": x, "y": 0.0}


TROTA = {}


def anda(s=6):
    REL[0] += s
    a.chamar_de_longe()
    linhas = (a.le("comedouros_longe.txt") or "").splitlines()[1:]
    TROTA.clear()
    TROTA.update({p[0]: p[3:] for p in (x.split("\t") for x in linhas)})
    return {p[0]: (p[1], int(p[2])) for p in (x.split("\t") for x in linhas)}


a.estado = dict(a.estado or {}, pos={"x": -3 * KM, "y": 0.0, "z": 0.0})
a.dados.setdefault("comedouros", {})[a.reserva()] = [posto("c1", 0.0)]
SIM.update({1: em(20000), 2: em(22000), 3: em(26000), 10: em(40000), 11: em(41000)})
confere(anda() == {"c1": (NIL, 450)}, "longe: chama só o bando mais próximo, com raio até o último dele")
confere(TROTA == {"c1": ["20000", "0", "1,2,3"]}, "longe: diz ao mod quem trazer e onde está")
SIM.update({1: em(1500), 2: em(1500), 3: em(16000)})
confere(anda() == {"c1": (NIL, 350)}, "longe: um chegou, segue chamando os outros")
confere(TROTA["c1"] == ["15000", "0", "3"], "longe: quem já está no comedouro não é trazido de novo")
confere(anda(200).get("c1") and "chegou" not in a._com_ordens["c1"], "longe: faltando um, a visita ainda não conta")
SIM[3] = em(4600)                                       # parado comendo: o rastro acaba antes
anda()
confere(anda(890).get("c1", ("",))[0] == NIL and "c1" not in anda(20), "longe: todos chegaram: 15 minutos comendo e acaba")
confere(anda(60) == {} and anda(70)["c1"][0] == BIG, "longe: descansa 2 min e chama outro bando; quem comeu fica em paz")
a.dados["comedouros"][a.reserva()].append(posto("c2", 30000.0))
confere("c2" not in anda(40), "longe: a mesma espécie não é chamada por dois comedouros")
SIM.update({10: em(60000), 11: em(61000)})
confere(anda()["c1"] == (BIG, 800), "longe: o bando se afastou um pouco: continua chamando, com a chamada até ele")
confere(TROTA["c1"] == ["60000", "0", "10,11"], "longe: o bando se afastou: o mod recebe o lugar novo")
SIM[10] = em(7000)
anda()
confere(TROTA["c1"] == ["60000", "0", "11"], "longe: quem ficou para trás é o que o mod traz")
SIM.update({10: em(90000), 11: em(90000)})
confere("c1" not in anda(), "longe: o bando foi embora: solta")
REL[0] += 1300
SIM.update({1: em(20000), 2: em(20000), 3: em(20000)})
a.estado["pos"]["x"] = -50000.0
SIM.pop(10), SIM.pop(11)
confere(anda() == {}, "a menos de 850 m quem manda é o mod: nada de longe")
a.estado["pos"]["x"] = -3 * KM
a.dados["comedouros"][a.reserva()] = [posto("c1", 0.0, resta=0.0)]
confere(anda(40) == {}, "sem isca não chama")
a.dados["comedouros"][a.reserva()] = [posto("c1", 0.0, modelo="urso")]
confere(anda(40) == {}, "comedouro de urso não chama nilgai")
a.dados["comedouros"][a.reserva()] = [posto("c1", 0.0)]
a.dados["abates"] = [{"id": 1}, {"id": 2}, {"id": 3}]
confere(anda(40) == {}, "animal abatido não é chamado")
a.dados["abates"] = []
confere("c1" in anda(40), "volta a chamar")
a.cfg["comedouro_longe"] = False
confere(anda() == {}, "desligado em Ajustes: para")
a.cfg["comedouro_longe"] = True
anda(200)
SIM.clear()
confere(anda() == {}, "sem a leitura dos animais não chama ninguém")
SIM.update({i: em(20000) for i in (1, 2, 3)})
REL[0] += 1300
anda()
confere("c1" in anda(2710) and "c1" not in anda(700), "não chegou em 45 min mais 10 pelos 200 m: desiste")
REL[0] += 1300
SIM.update({i: em(110000) for i in (1, 2, 3)})
confere(anda() == {"c1": (NIL, 1250)}, "longe: sem limite de 450 m, vem o mais próximo mesmo a 1,1 km")
SIM.update({i: em(20000) for i in (1, 2, 3)})
anda()

# 31/12: a câmera virada para o comedouro monta ele para a foto, com o caçador longe
lua, g, m, passo = jogo(dist=200000.0)
grava("comedouro.txt", "1")
grava("comedouros_jogo.txt", f"#versao z {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\tantilope\n")
if os.path.exists(tmp + "comedouros_longe.txt"):
    os.remove(tmp + "comedouros_longe.txt")
passo(3)
c_ = lua.table_from({"DIR": tmp, "log": lambda t: None})
confere(n_pecas(g) == 0 and m.paraFoto(c_, 5000.0, 0.0) is True and n_pecas(g) == 0, "foto: de longe não há nada montado; comedouro que não é nosso não monta")
voltas = 1
while m.paraFoto(c_, 0.0, 0.0) is not True and voltas < 200:
    voltas += 1
total = n_pecas(g)
confere(3 < total < 200 and voltas <= total + 1, f"foto: monta o comedouro inteiro, uma peça por vez ({total} peças em {voltas} passadas)")
confere(m.paraFoto(c_, 0.0, 0.0) is True and n_pecas(g) == total, "foto: já montado, não repete")
g.CHAO = None
lua, g, m, passo = jogo(chao=None, dist=200000.0)
passo(2)
confere(m.paraFoto(lua.table_from({"DIR": tmp, "log": lambda t: None}), 0.0, 0.0) is False, "foto: terreno ainda carregando: tenta de novo")

# o mod: lê a lista e chama, sem escolher nem conduzir
lua, g, m, passo = jogo(dist=200000.0)
g.DEITADO = False
grava("comedouro.txt", "1")
grava("comedouros_jogo.txt", f"#versao z {NV}\nab12\t0.0\t0.0\t90.0\t30.0\t100\tantilope\n")
grava("comedouros_longe.txt", f"#versao z {NV}\nab12\t{NIL}\t300\n")
passo(5)
confere(len(g.CHAMADAS) == 1 and g.CHAMADAS[1][2] == 300 and g.CHAMADAS[1][3] == 300.0, "mod: chama de longe uma vez, 300 m por 5 min")
confere(g.ESCOLHAS == 0 and not g.ACORDOU and n_pecas(g) == 0 and len(g.PUXOU) == 0, "mod: de longe nada é criado nem conduzido")
grava("comedouros_longe.txt", f"#versao z {NV}\nab12\t{NIL}\t800\t-65000\t5000\t10,-7\n")
g.AGORA += 20
passo(1)
confere([g.PUXOU[1][k] for k in range(1, 7)] == ["ab12", NIL, -65000, 5000, 2, True], "mod: bando além de 300 m vem no trote")
passo(1, so_apagar=True)
confere(g.PAROU > 0, "mod: viagem do caçador para o trote de longe")
g.PAROU, g.QUAL = 0, "ab12"
g.AGORA += 20
passo(1)
confere(g.PAROU == 0, "mod: o app ainda conta a visita: o bando fica")
g.QUAL = "zz99"
g.AGORA += 20
passo(1)
confere(g.PAROU == 1, "mod: o app encerrou a visita: solta")
g.QUAL = None
grava("comedouros_longe.txt", f"#versao z {NV}\nab12\t{NIL}\t300\n")
g.AGORA += 100
passo(3)
confere(len(g.CHAMADAS) == 1, "mod: não repete antes de 4 min")
g.AGORA += 150
passo(3)
confere(len(g.CHAMADAS) == 2, "mod: repete depois de 4 min, antes de a primeira acabar")
grava("comedouros_longe.txt", f"#versao z Texas_a\nab12\t{NIL}\t300\n")
g.AGORA += 300
passo(3)
confere(len(g.CHAMADAS) == 2, "mod: lista de outro mapa não vale")
grava("comedouros_longe.txt", f"#versao z {NV}\nab12\t{NIL}\t300\nzz99\t{BIG}\t300\n")
passo(20)
confere(len(g.CHAMADAS) == 3, "mod: comedouro que não existe mais não chama")
os.remove(tmp + "comedouros_longe.txt")
g.AGORA += 300
passo(3)
confere(len(g.CHAMADAS) == 3, "mod: sem lista, ninguém é chamado")

print(f"\nFALHAS: {len(falhas)}")
sys.exit(1 if falhas else 0)
