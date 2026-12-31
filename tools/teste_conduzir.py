"""Condução do bando ao comedouro (mod/HS3Discovery/Scripts/conduzir.lua) num jogo de mentira. uso: python tools/teste_conduzir.py"""
import os
import sys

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

CODIGO = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "conduzir.lua"), encoding="utf-8").read()


def mundo():
    lua = LuaRuntime()
    lua.execute(r"""
    AGORA = 1000.0; os.time = function() return math.floor(AGORA) end; os.clock = function() return AGORA end
    BICHOS, ROTA, PEDIDOS = {}, nil, 0
    FindAllOf = function() return BICHOS end
    LG = { ok = function(o) return o ~= nil end, caminho = function(a) return a.nome end, jogador = function() return {} end,
        ator = function(n) for _, a in ipairs(BICHOS) do if a.nome == n and not a.sumiu then return a end end end,
        distancia = function(l, x, y) return math.sqrt((l.X - x) ^ 2 + (l.Y - y) ^ 2) end }
    local function lista(t) return { ForEach = function(_, f) for i, v in ipairs(t) do f(i, { get = function() return v end }) end end } end
    StaticFindObject = function() return { FindPathToLocationSynchronously = function(_, _, de, ate)
        PEDIDOS = PEDIDOS + 1
        if not ROTA then return nil end
        local pts = { de }
        for i, p in ipairs(ROTA) do if i == #ROTA or (i == 1 and de.X > 8000 and de.Y < 1300) or (i == 2 and de.X > 800) then pts[#pts + 1] = { X = p[1], Y = p[2], Z = 0 } end end
        return { IsValid = function() return true end, PathPoints = lista(pts) } end } end
    function bicho(nome, esp, x, y, ciclos)
        local a; a = { nome = nome, EcoSimCreatureId = #BICHOS + 1, x = x, y = y, dono = { X = 0, Y = 0 }, CharacterMovement = { MaxWalkSpeed = 60 },
            SpeciesTag = { TagName = { ToString = function() return "Animals.Types." .. esp end } },
            AnimalBehaviourComp = { AnimalState = 2097154, bIsAlerted = false, bIsDead = false, PathFollowingStatus = 0, BehaviourStateValue = 0, Vocalization = 1, bCanExecuteVocalization = true },
            Mesh = { GetAnimInstance = function() return { bIsInLayingState = a.deitado == true, bIsMoving = a.AnimalBehaviourComp.PathFollowingStatus == 3 and a.AnimalBehaviourComp.BehaviourStateValue == 2 and not a.semAnim } end },
            AnimDataComponent = { SpeedAnimData = lista(ciclos or { { CycleSpeed = 32, SpeedLimit = 46, bIsWalk = false }, { CycleSpeed = 59, SpeedLimit = 146, bIsWalk = true },
                { CycleSpeed = 232, SpeedLimit = 446, bIsWalk = false }, { CycleSpeed = 660, SpeedLimit = 804, bIsWalk = false } }) },
            K2_GetActorLocation = function() return { X = a.x, Y = a.y, Z = 0 } end, empurrado = false, soma = 0,
            AddMovementInput = function(_, d) a.empurrado = true; if a.AnimalBehaviourComp.PathFollowingStatus ~= 3 or a.AnimalBehaviourComp.BehaviourStateValue ~= 2 or a.semAnim then a.desliza = (a.desliza or 0) + 1 end; a.vel = a.CharacterMovement.MaxWalkSpeed; if not a.travado then local v = a.CharacterMovement.MaxWalkSpeed * 0.75 * 0.016; a.x = a.x + d.X * v; a.y = a.y + d.Y * v; a.soma = a.soma + v end end,
            GetController = function() return { MoveToLocation = function(_, q) a.pedido = (a.pedido or 0) + 1; a.ponto = q; if not a.surdo then a.AnimalBehaviourComp.PathFollowingStatus = 3 end end, GetImmediateMoveDestination = function() return a.ponto or { X = 0, Y = 0, Z = 0 } end, StopMovement = function() a.ponto = nil; a.parou = (a.parou or 0) + 1; a.AnimalBehaviourComp.PathFollowingStatus = 0 end } end }
        BICHOS[#BICHOS + 1] = a
        return a
    end
    B = { x = 0.0, y = 0.0, z = 0.0 }
    """)
    g = lua.globals()
    c = lua.execute(CODIGO)
    c.usar(g.LG)

    def roda(h, seg):
        """anda o tempo quadro a quadro; devolve (motivo de soltar ou None, segundos)"""
        n = 0
        for n in range(int(seg / 0.016)):
            g.AGORA += 0.016
            if n % 12 == 0:
                fim = c.passo(h, g.B)
                if fim:
                    return fim, n * 0.016
            c.quadro(h, False, g.B)
        return None, seg
    return lua, g, c, roda


def dist(a):
    return (a.x ** 2 + a.y ** 2) ** 0.5 / 100


lua, g, c, roda = mundo()
S = lua.eval("function(e) return e:find('Coyote') ~= nil or e:find('Fox') ~= nil end")
g.bicho("longe1", "Canine.Coyote.Plains", 36000.0, 0.0)
g.bicho("alce", "Elk", 3000.0, 0.0)
perto = [g.bicho(f"p{i}", "Canine.Coyote.Plains", 15000.0 + i * 3000, i * 500.0) for i in range(3)]
g.bicho("raposa", "Fox.Red", 16000.0, 0.0)
h = c.escolher(g.B, S, lua.table())
confere(sorted(p.nome for p in h.animais.values()) == ["p0", "p1", "p2"], "escolhe só o bando mais próximo: nem o de longe, nem outra espécie")
confere(c.escolher(lua.eval("{ x = -60000.0, y = 0.0, z = 0.0 }"), S, lua.table()).animais[1].nome == "p0", "bando a 750 m: escolhe do mesmo jeito, o mais próximo")
confere(c.escolher(g.B, lua.eval("function(e) return e == 'Animals.Types.Bear.Black' end"), lua.table()) is None, "não há a espécie: não escolhe")
p = h.animais[1]
confere(abs(p.trote * 0.75 - 220.4) < 1 and abs(p.passo - 118) < 1, f"trote do próprio bicho: {p.trote * .75:.0f} cm/s, passo {p.passo:.0f}")
fim, seg = roda(h, 700)
confere(fim is None and all(dist(a) < 9 for a in perto), "o bando inteiro chega ao comedouro")
lugares = {(round(a.x / 100), round(a.y / 100)) for a in perto}
confere(len(lugares) == 3, "cada um para num lugar")
confere(all(b.pedido is None and not b.empurrado for b in g.BICHOS.values() if b.nome in ("longe1", "alce", "raposa")), "os outros bichos não são tocados")
perto[0].x, perto[0].y = 2500.0, 0.0
perto[0].CharacterMovement.MaxWalkSpeed = 60
roda(h, 3)
confere(perto[0].CharacterMovement.MaxWalkSpeed < 120, "saiu de perto: volta no passo, não no trote")
fim, _ = roda(h, 120)
confere(fim is None and c.FICA_S == 900, "aos 8 minutos de visita ainda está comendo")
fim, _ = roda(h, 700)
confere(fim == "ficou", "fica 15 minutos e é solto")

DEER = "{ { CycleSpeed = 92, SpeedLimit = 107 }, { CycleSpeed = 123, SpeedLimit = 354, bIsWalk = true }, { CycleSpeed = 586, SpeedLimit = 819 } }"
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("v", "Deer.WhiteTail.Texas", 20000.0, 0.0, lua.eval(DEER))
h = c.escolher(g.B, S, lua.table())
confere(abs(h.animais[1].trote * 0.75 - 407.1) < 1, "cervo trota mais rápido que coiote, sem disparar")
roda(h, 5)
confere(a.vel == 123, "cervo a caminho do comedouro: 1,2 m/s, o passo dele")

# sustos: a percepção é do jogo; aqui, a condução larga na hora
for st, nome in ((8, "fugiu"), (32, "atacou"), (64, "investiu"), (16, "espreitou"), (2048, "acuado"), (8 | 0x204000, "fugiu, com as outras marcas do jogo")):
    lua, g, c, roda = mundo()
    S = lua.eval("function(e) return true end")
    a, b = g.bicho("a", "Elk", 9000.0, 0.0), g.bicho("b", "Elk", 9500.0, 0.0)
    h = c.escolher(g.B, S, lua.table())
    roda(h, 5)
    a.AnimalBehaviourComp.AnimalState = st
    fim, seg = roda(h, 5)
    confere(fim == "susto" and seg < 0.3, f"susto: um {nome}, o bando é solto na hora")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a, b = g.bicho("a", "Elk", 9000.0, 0.0), g.bicho("b", "Elk", 9500.0, 0.0)
h = c.escolher(g.B, S, lua.table())
roda(h, 3)
a.AnimalBehaviourComp.bIsAlerted = True
antes = a.soma
roda(h, 4)
confere(a.soma - antes < 60 and b.soma > 300, "desconfiou: esse para e olha; os outros seguem")
a.AnimalBehaviourComp.bIsAlerted = False
roda(h, 8)
confere(a.parou == 1, "desconfiou: o caminho que pedimos ao jogo também para")
confere(a.soma - antes > 100, "acalmou: volta a andar depois de uns segundos")
a.AnimalBehaviourComp.bIsDead = True
confere(roda(h, 2)[0] == "susto", "um foi abatido: solta os outros")

lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 9000.0, 0.0)
a.deitado = True
h = c.escolher(g.B, S, lua.table())
roda(h, 10)
confere(a.soma == 0, "deitado não é arrastado")
a.deitado = False
a.AnimalBehaviourComp.AnimalState = 512
roda(h, 5)
confere(a.soma == 0, "dormindo também não")
a.AnimalBehaviourComp.AnimalState = 2
roda(h, 5)
confere(a.soma > 200, "levantou: vem")

lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 9000.0, 0.0)
lua.execute("ROTA = { { 9000, 1500 }, { 600, 1500 }, { 600, 0 } }")
h = c.escolher(g.B, S, lua.table())
alto = 0
for _ in range(260):
    roda(h, 1)
    alto = max(alto, a.y)
confere(alto > 1300 and dist(a) < 9, "segue o caminho do jogo em volta do obstáculo")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 9000.0, 0.0)
a.travado = True
h = c.escolher(g.B, S, lua.table())
antes = g.PEDIDOS
fim, seg = roda(h, 60)
confere(fim == "vazio" and seg > 15 and g.PEDIDOS - antes >= 4, "preso num canto: pede outro caminho, tenta de lado e no fim desiste")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 9000.0, 0.0)
h = c.escolher(g.B, S, lua.table())
roda(h, 2)
a.AnimalBehaviourComp.AnimalState, n_ = 4, a.pedido
a.ponto = lua.eval("{ X = 40000, Y = 0, Z = 0 }")
c.quadro(h, False, g.B)
confere(a.pedido == n_ + 1 and a.ponto.X < 9000, "a simulação mandou andar para trás: nosso ponto volta no mesmo quadro, antes de o bicho virar")
c.quadro(h, False, g.B)
confere(a.pedido == n_ + 1, "sem ordem nova da simulação, nada é pedido de novo")
a.AnimalBehaviourComp.Vocalization = 1
c.quadro(h)
confere(a.AnimalBehaviourComp.Vocalization == 255 and a.AnimalBehaviourComp.bCanExecuteVocalization is False, "silêncio: não responde à chamada gritando")
a.AnimalBehaviourComp.Vocalization = 5
c.quadro(h)
confere(a.AnimalBehaviourComp.Vocalization == 5 and a.AnimalBehaviourComp.bCanExecuteVocalization is True, "silêncio: o grito de alarme passa")
a.sumiu = True
confere(roda(h, 1)[0] == "vazio", "saiu do mundo: solta")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
for i in range(16):
    g.bicho(f"m{i}", "Elk", 9000.0 + i * 1000, 0.0)
h = c.escolher(g.B, S, lua.table())
confere(len(h.animais) == 10, "bando grande: no máximo 10 de uma vez")
confere([x.nome for x in c.escolher(g.B, S, lua.table_from({f"m{i}": 5000 for i in range(15)})).animais.values()] == ["m15"], "quem está em paz não é escolhido")

# 30/12 13h10: lugar que segura o bando (Espreita, História)
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
g.bicho("perto", "Elk", 3000.0, 0.0)
g.bicho("longe", "Elk", 30000.0, 0.0)
certo = g.bicho("certo", "Elk", 50000.0, 0.0)
lua.execute("B.dono = 'espreita'; B.roda = 4000; B.volta = 9000; B.segura = true; B.anda = 5900; B.ids = { ['3'] = true }")
h = c.escolher(g.B, S, lua.table())
confere(h.animais[1].nome == "certo" and h.animais[1].certo, "o bicho certo da missão passa na frente dos mais perto")
fim, _ = roda(h, 400)
confere(fim is None and dist(certo) < 60 and h.chegou, f"levado de 500 m até a zona ({dist(certo):.0f} m do meio)")
certo.x, certo.y = 9500.0, 0.0
fim, _ = roda(h, 900)
confere(fim is None and dist(certo) <= 90, "saiu da zona: volta; e passado o tempo do comedouro continua seguro")
lua.execute("B.ids = nil")
g.HS3_GUIADOS = lua.table()
h2 = c.escolher(g.B, S, lua.table())
confere(h2.animais[1].nome == "perto" and h2.animais[1].chegou, "sem bicho certo: o mais perto, e quem já está na zona conta como chegado")
antes = g.BICHOS[1].soma
roda(h2, 20)
confere(g.BICHOS[1].soma == antes, "quem já está na zona não é mexido")
outro = lua.eval("{ x = 0.0, y = 0.0, z = 0.0, dono = 'comedouro 1' }")
h3 = c.escolher(outro, S, lua.table())
confere(h3.animais[1].nome != "perto", "o comedouro não puxa o bicho que outro lugar segura")
outro.ids = lua.eval("{ ['1'] = true }")
h4 = c.escolher(outro, S, lua.table())
c.passo(h2, g.B)
confere(h4.animais[1].nome == "perto" and "perto" not in [p.nome for p in h2.animais.values()], "o lugar que pede o bicho certo fica com ele, e o outro larga")

# 30/12 16h: as pernas andam junto (dono: "vieram sem animação nas pernas, apenas deslizando") e 22h36: do começo ao fim no passo natural
PEC = "{ { CycleSpeed = 27, SpeedLimit = 35 }, { CycleSpeed = 42, SpeedLimit = 146, bIsWalk = true }, { CycleSpeed = 249, SpeedLimit = 523 } }"
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
q = [g.bicho(f"q{i}", "Peccary.Collared", 40000.0 + i * 500, 0.0, lua.eval(PEC)) for i in range(4)]
h = c.escolher(g.B, S, lua.table())
vels = []
for seg_ in range(1300):
    if seg_ % 5 == 0:                     # a simulação do jogo volta a pôr "farejando" no meio do caminho
        for a in q:
            a.AnimalBehaviourComp.BehaviourStateValue = 7
    roda(h, 1)
    for a in q:
        if a.empurrado and dist(a) > 9:
            vels.append(a.vel)
        a.empurrado = False
confere(all(not a.desliza for a in q), "nunca empurra com a animação parada: as pernas não deslizam")
confere(vels and max(vels) < 65 and min(vels) > 50, f"400 m, sempre no passo natural, sem trote ({min(vels or [0]):.0f} a {max(vels or [0]):.0f} cm/s)")
confere(all(dist(a) < 9 for a in q), "caminhando também chegam")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 40000.0, 0.0)
a.semAnim = True
h = c.escolher(g.B, S, lua.table())
roda(h, 3)
confere(a.soma == 0, "a animação ainda não começou: espera")
roda(h, 6)
confere(a.soma > 200, "longe da vista a animação pode nem rodar: depois de 4 s empurra assim mesmo")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 20000.0, 0.0)
lua.execute("B.anda = 5900")
h = c.escolher(g.B, S, lua.table())
roda(h, 2)
confere(a.vel > 250, "Espreita, ameaça e História: o lugar diz até onde trotar")

lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 9000.0, 0.0)
a.travado = True
h = c.escolher(g.B, S, lua.table())
roda(h, 25)
a.travado = False
fim, _ = roda(h, 200)
confere(fim is None and dist(a) < 9 and h.saiu is None, "ficou preso uns segundos e se soltou: continua no bando e chega")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
a = g.bicho("a", "Elk", 9000.0, 0.0)
h = c.escolher(g.B, S, lua.table())
roda(h, 3)
a.AnimalBehaviourComp.AnimalState, a.AnimalBehaviourComp.BehaviourStateValue = 8, 3
a.empurrado = False
c.quadro(h)
confere(a.AnimalBehaviourComp.BehaviourStateValue == 3 and not a.empurrado, "fugindo: a animação de correr do jogo não é trocada, nem no primeiro quadro")

# 30/12 17h11 (dono: "o primeiro chegou e o resto ficou parado lá para trás… só parar de chamar quando todos chegarem")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
g.B.fica_s = 60
um, longe = g.bicho("um", "Elk", 3000.0, 0.0), g.bicho("longe", "Elk", 16000.0, 0.0)
h = c.escolher(g.B, S, lua.table())
confere(len(h.animais) == 2, "quem está a 130 m do primeiro é do mesmo bando")
fim, _ = roda(h, 100)
confere(fim is None and dist(um) < 9 and not h.animais[2].chegou and dist(longe) < 160, "o primeiro chegou há mais de 1 min: segue trazendo o outro")
fim, _ = roda(h, 400)
confere(fim == "ficou" and dist(longe) < 12, "a visita só conta depois que o último chega")

# 30/12 17h31 (dono: "tentam voltar e são forçados a andar pra frente"): quem chegou não é deixado sair para ser trazido de volta
um.ponto = lua.eval("{ X = 40000, Y = 0, Z = 0 }")
um.parou = 0
c.quadro(h, False, g.B)
confere(um.parou == 1, "já no comedouro: o caminho que o levaria embora não começa")
um.ponto = lua.eval("{ X = 900, Y = 0, Z = 0 }")
c.quadro(h, False, g.B)
confere(um.parou == 1, "já no comedouro: passear por perto pode")

# 30/12 17h33 (dono: "um grito quando aceita o comando, e outros a cada 100 m que andar")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
for i in range(2):
    g.bicho(f"g{i}", "Elk", 45000.0, i * 900.0)
h = c.escolher(g.B, S, lua.table())
h.avisa = True
gritos = []
for _ in range(4500):
    if roda(h, 0.3)[0]:
        break
    if h.grita:
        gritos.append(h.d if not gritos else min(p.d for p in h.animais.values()))
        h.grita = None
confere(len(gritos) == 5 and all(7000 < x - y < 14000 for x, y in zip(gritos, gritos[1:])), f"450 m: um grito ao aceitar e um a cada 100 m ({[round(x / 100) for x in gritos]})")

lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
g.B.fica_s, g.B.vem_s = 60, 50
um2, tarde = g.bicho("um", "Elk", 3000.0, 0.0), g.bicho("tarde", "Elk", 16000.0, 0.0)
h = c.escolher(g.B, S, lua.table())
tarde.AnimalBehaviourComp.AnimalState = 512                # deitado: não vem
fim, seg = roda(h, 300)
confere(fim == "ficou" and h.animais[1].chegou and 80 <= seg < 150, f"faltou um: não espera para sempre, mas quem chegou tem a visita inteira ({fim}, {seg:.0f} s)")

# 31/12 11h39 (dono: "volta o trote até 300m e depois caminhada")
lua, g, c, roda = mundo()
S = lua.eval("function(e) return true end")
lua.execute("B.anda = 30000; B.manso = true")
a = g.bicho("a", "Deer.WhiteTail.Texas", 40000.0, 0.0, lua.eval(DEER))
h = c.escolher(g.B, S, lua.table())
roda(h, 5)
v_longe = a.vel
roda(h, 60)
confere(v_longe * 0.75 > 350 and a.vel == 123 and dist(a) < 300, f"comedouro: trote até 300 m ({v_longe * .75:.0f} cm/s) e depois o passo natural ({a.vel} cm/s)")

# com o caçador longe: puxar.lua acorda o lugar, traz o bando no trote até 300 m e deixa o lugar dormir
PUXAR = open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "puxar.lua"), encoding="utf-8").read()


def longe(eu=600000.0, chao=True):
    lua, g, c, _ = mundo()
    g.EU, g.CHAO = eu, chao
    lua.execute(r"""
    ACORDADOS, DORMIU, LOGS, ALTURA = {}, 0, {}, nil
    LG.jogador = function() return {}, { K2_GetActorLocation = function() return { X = EU, Y = 0, Z = 0 } end } end
    LG.acordar = function(_, x, y, z) ACORDADOS[#ACORDADOS + 1] = { x, y, z }; return "isca" end
    LG.chamarBichos = function(_, n) return "ctl" end
    LG.esconder = function() ESCONDEU = true end
    LG.terreno = function() return CHAO and 2000 or nil end
    LG.apagar = function(n) if n then DORMIU = DORMIU + 1 end end
    local ator = LG.ator
    LG.ator = function(n) if n == "isca" then return { K2_SetActorLocationAndRotation = function(_, p) ALTURA = p.Z end } end; return ator(n) end
    CTX = { log = function(t) LOGS[#LOGS + 1] = t end }
    CO = { x = 0.0, y = 0.0, z = 0.0, dono = "comedouro c1" }
    """)
    m = lua.execute(PUXAR)
    m.usar(g.LG, c)

    def anda(seg):
        for _ in range(int(seg / 0.016)):
            g.AGORA += 0.016
            m.quadro()
            if not m.andando():
                return
    return lua, g, m, anda


def pedir(lua, g, m, esp="Animals.Types.Elk", ids="{ ['1'] = true, ['2'] = true }", hx=90000):
    return m.pedir(g.CTX, "c1", g.CO, esp, hx, 0, lua.eval(ids))


lua, g, m, anda = longe()
a, b, o = g.bicho("a", "Elk", 90000.0, 0.0, lua.eval(DEER)), g.bicho("b", "Elk", 91000.0, 500.0, lua.eval(DEER)), g.bicho("o", "Elk", 60000.0, 50000.0)
confere(pedir(lua, g, m) is True and g.HS3_PUXANDO is True and pedir(lua, g, m) is False, "de longe: um bando por vez")
anda(20)
confere(g.ACORDADOS[1][1] == 50000 and g.ALTURA == 17000 and g.ESCONDEU, "acorda um ponto a 400 m do bando, a 150 m do chão, sem ser percebido")
anda(120)
confere(m.andando() and dist(a) > 300 and a.vel > 350, "além de 300 m vem no trote")
anda(500)
confere(m.andando() and dist(a) <= 40 and dist(b) <= 40 and a.vel == 123 and "chegou" in g.LOGS[len(g.LOGS)], f"dali em diante caminha até o comedouro ({list(g.LOGS.values())})")
anda(600)
confere(m.andando() and dist(a) < 25, "15 min de visita: aos 10 o bando ainda está lá")
a.x, a.y = 6000.0, 0.0                                     # a simulação o levou embora
anda(90)
confere(dist(a) < 25, "quem se afasta é trazido de volta")
confere(m.enquadrar(100000.0, 0.0, None) is False and m.enquadrar(0.0, 0.0, lua.eval("function(k) return { X = 500, Y = k * 300, Z = 0 } end")) is True, "a câmera pede o bando deste comedouro")
anda(40)
confere(abs(a.x - 500) < 250 and abs(b.x - 500) < 250 and a.y > 0, "e eles vão para a frente da lente")
anda(900)
confere(not m.andando() and g.HS3_PUXANDO is None and g.DORMIU == 2 and "visita feita" in g.LOGS[len(g.LOGS)], f"acabou a visita: o lugar dorme ({list(g.LOGS.values())})")
confere(o.soma == 0, "o outro bando da mesma espécie não é tocado")
confere(pedir(lua, g, m) is False, "não puxa de novo na hora")
g.AGORA += 610
confere(pedir(lua, g, m) is True, "10 min depois, pode")
confere(g.HS3_PUXANDO is True, "avisa os outros que há um lugar acordado")
m.parar("viagem")
confere(not m.andando() and g.HS3_PUXANDO is None, "viagem: para e apaga o que criou")

lua, g, m, anda = longe()
a = g.bicho("a", "Elk", 90000.0, 0.0)
pedir(lua, g, m)
anda(15)
a.AnimalBehaviourComp.AnimalState = 8
anda(2)
confere(not m.andando() and "susto" in g.LOGS[len(g.LOGS)] and g.DORMIU == 2, "assustou: solta na hora")
g.AGORA += 300
confere(pedir(lua, g, m) is False, "depois do susto espera 10 min")
lua, g, m, anda = longe()
a, b = g.bicho("a", "Elk", 32000.0, 0.0, lua.eval(DEER)), g.bicho("b", "Elk", 33000.0, 500.0, lua.eval(DEER))
pedir(lua, g, m, hx=32000)
anda(60)
b.AnimalBehaviourComp.AnimalState = 512                   # deitou no caminho
anda(900)
confere(m.andando() and dist(a) < 40 and dist(b) > 100 and "chegou" in g.LOGS[len(g.LOGS)], "um deitou no caminho: espera 4 min depois que o primeiro chega e conta a visita")
lua, g, m, anda = longe()
a = g.bicho("a", "Elk", 60000.0, 0.0, lua.eval(DEER))
pedir(lua, g, m, hx=60000)
anda(20)
a.travado = True
anda(120)
confere(not m.andando() and "vazio" in g.LOGS[len(g.LOGS)], "enroscou de vez: desiste em menos de 2 min e deixa a vez para outro comedouro")
g.AGORA += 185
confere(pedir(lua, g, m, hx=60000) is True, "3 min depois tenta de novo")
a.travado = False
anda(20)
a.AnimalBehaviourComp.AnimalState = 512                   # deitou, ou anda de lado sem chegar mais perto
anda(70)
confere(m.andando(), "parado há 1 min: ainda espera")
anda(30)
confere(not m.andando() and "parou no caminho" in g.LOGS[len(g.LOGS)], "sem avançar por 75 s: desiste")
lua, g, m, anda = longe()
g.bicho("a", "Elk", 90000.0, 0.0)
pedir(lua, g, m, ids="{ ['99'] = true }")
anda(100)
confere(not m.andando() and "não apareceu" in g.LOGS[len(g.LOGS)], "o bando pedido não está lá: não leva outro")
lua, g, m, anda = longe(chao=False)
pedir(lua, g, m)
anda(60)
confere(not m.andando() and g.DORMIU == 1, "o terreno não carregou: desiste e apaga")
lua, g, m, anda = longe(eu=50000.0)
confere(pedir(lua, g, m) is False, "com você a menos de 1 km não acorda nada")
lua, g, m, anda = longe()
g.HS3_CAMFOTO = True
confere(pedir(lua, g, m) is False, "câmera fotografando: espera a vez")

print(f"\nFALHAS: {len(falhas)}")
sys.exit(1 if falhas else 0)
