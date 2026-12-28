"""Trazer o carro (F8): Scripts/carro.lua num jogo de mentira e o que o app diz com cada resposta (27/12).
python tools/teste_carro.py"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


try:
    from lupa.lua54 import LuaRuntime
except ImportError:
    LuaRuntime = None
if LuaRuntime:
    lua = LuaRuntime()
    M = lua.execute(open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "carro.lua"), encoding="utf-8").read())
    lua.execute(r"""
    function pedir(M, caso, z)
        local avisos, movido, laco, parou = {}, 0, nil, false
        local function obj(t) t = t or {}; t.IsValid = function() return true end; return t end
        local lugar = { X = 0, Y = 0, Z = 0 }
        local carro = obj({ K2_GetActorLocation = function() return lugar end })
        local comp = obj({ SpawnedActors = caso ~= "sem_carro" and { carro } or {},
            Server_TeleportSpawnedVehicle = function(_, t)
                if caso == "erro" then error("quebrou") end
                movido = movido + 1
                if caso ~= "preso" then lugar = { X = t.Translation.X + 300, Y = t.Translation.Y, Z = t.Translation.Z } end
            end })
        if caso == "lista_mudou" then comp.SpawnedActors = nil end
        FindFirstOf = function() return caso ~= "sem_jogador" and comp or nil end
        HS3_LOOP = function(_, fn) laco = fn; return 1 end
        HS3_PARAR = function() parou = true; laco = nil end
        local ctx = { log = function() end, emit = function(tipo, d) avisos[#avisos + 1] = tipo .. ":" .. d.motivo end }
        local perto_da_sede = caso == "sem_carro_sede" or caso == "chega_depois"
        if caso == "sem_carro_sede" or caso == "chega_depois" then comp.SpawnedActors = {} end
        M.trazer(ctx, 90000, 50000, z, perto_da_sede)
        if perto_da_sede then                                           -- lista vazia perto da sede: espera o jogo criar o carro
            M.trazer(ctx, 90000, 50000, z, true)                        -- F8 de novo durante a espera não repete nada
            local espera = laco
            for i = 1, 5 do
                if i == 3 and caso == "chega_depois" then comp.SpawnedActors = { carro } end
                if laco == espera then espera() end
            end
        end
        if laco then laco() end
        return table.concat(avisos, ","), movido, laco == nil or parou
    end""")

    def pedir(caso, z=100):
        return tuple(lua.globals().pedir(M, caso, z))
    confere(pedir("tem") == ("carro:veio", 1, True), "mod: com um carro chamado, move e confere que ele chegou")
    confere(pedir("sem_carro") == ("carro:sem_carro", 0, True), "mod: sem carro e longe da sede, avisa na hora e não pede nada ao jogo")
    confere(pedir("sem_carro_sede") == ("carro:procurando,carro:sem_carro", 0, True), "mod: sem carro perto da sede, espera 10 s e avisa uma vez")
    confere(pedir("chega_depois") == ("carro:procurando,carro:veio", 1, True), "mod: o jogo cria o carro durante a espera: traz sozinho")
    confere(lua.globals().HS3_CARRO_ESPERA is None, "mod: a espera termina (um novo F8 volta a valer)")
    confere(pedir("preso") == ("carro:nao_saiu", 1, True), "mod: o carro não saiu do lugar: avisa (antes dizia OK)")
    confere(pedir("tem", None) == ("carro:sem_chao", 0, True), "mod: sem a altura do chão, não move")
    confere(pedir("erro")[0] == "carro:erro" and pedir("sem_jogador")[0] == "carro:sem_jogador", "mod: erro e jogo sem jogador avisam uma vez")
    confere(pedir("lista_mudou") == ("carro:pedido", 1, True), "mod: lista ilegível (jogo atualizado): pede assim mesmo, sem afirmar que veio")
else:
    print("(sem o pacote lupa: a parte do mod não rodou)")

import companion  # noqa: E402

k = companion.Companion.__new__(companion.Companion)
cards = []
k.desenhar_abate = lambda id_, a, s: cards.append((s["titulo"], s["especie_nome"]))
for motivo, texto, n_cards, sede in (("veio", "perto de você", 0, None), ("pedido", "pedido ao jogo", 0, None), ("sem_carro", "Passe por lá", 1, ("Sede de caça", 6400.0)),
                                     ("sem_carro", "Passe por lá", 1, None), ("sem_carro", "Pegue um na garagem; depois", 1, ("Sede de caça", 45.0)),
                                     ("procurando", "10 segundos", 1, ("Sede de caça", 45.0)), ("nao_saiu", "não trouxe", 1, None), ("sem_chao", "não trouxe", 1, None)):
    del cards[:]
    k._carro_sede = sede
    r = k._carro_resposta(motivo)
    confere(r is None and texto in k.aviso_tecla["texto"] and len(cards) == n_cards, f"app: {motivo}: {k.aviso_tecla['texto']}")

# o pedido leva "espera" só perto da sede
k.estado = {"pos": {"x": 0, "y": 0}, "yaw": 0}
k.em_reserva = lambda: True
k.ponto_viagem_perto = lambda pos: ("Acampamento", 20.0)
mandados = []
k.enviar_comando = lambda linhas: mandados.extend(linhas) or True
for longe_cm, quer in ((640000, False), (30000, True)):
    del mandados[:]
    k.pois = lambda d=longe_cm: [{"categoria": "sede", "nome": "Sede de caça", "x": d, "y": 0}]
    r = k.carro_aqui()
    confere(r == {"ok": True} and mandados[0].endswith(" espera") == quer, f"app: sede a {longe_cm / 100:.0f} m: {mandados[0]}")

# ---- passar pela sede ao entrar na reserva (28/12)
import math  # noqa: E402


def novo(pos, cfg=None, pois=None):
    c = companion.Companion.__new__(companion.Companion)
    c.cfg = cfg or {}
    c.estado = {"pos": dict(pos)}
    c.pois = lambda: pois if pois is not None else [{"categoria": "sede", "nome": "Sede de caça", "x": 0, "y": 0, "z": 500}]
    c.mandados = []
    c.enviar_comando = lambda linhas: c.mandados.extend(linhas) or True
    c.vigiar_queda = lambda x, y, z: None
    c.teleporte = c.aviso_teleporte = None
    c.pausa_pos_ate = 0
    return c


longe = {"x": 460000, "y": 0, "z": 100}
ultimo = {"x": 300000, "y": 300000, "z": 70}
c = novo(longe)
confere(c.agendar_sede("Colorado", 1000, ultimo) and "sede" in c.aviso_teleporte, "sede: longe da sede, agenda a passagem ao entrar")
c.cuidar_sede("Colorado", 1010)
confere(not c.mandados, "sede: espera 20 s o mapa carregar antes de viajar")
c.cuidar_sede("Colorado", 1021)
confere(c.mandados == ["teleport 2000 0 500"], f"sede: viaja para 20 m da sede, do lado de onde vem ({c.mandados})")
c.cuidar_sede(None, 1023)
confere(c._sede is not None, "sede: tela de carregamento no meio não cancela")
c.cuidar_sede("Colorado", 1040)
confere(len(c.mandados) == 1, "sede: ainda longe e há menos de 25 s: não repete o pedido")
c.cuidar_sede("Colorado", 1047)
confere(c.mandados[-1] == "teleport 2000 0 500" and len(c.mandados) == 2, "sede: o pedido caiu no carregamento: repete")
c.estado["pos"] = {"x": 2100, "y": 50, "z": 500}
c.cuidar_sede("Colorado", 1050)
confere(c.mandados[-1] == "carro_tem", "sede: na sede, pergunta ao mod se o carro já existe")
c.cuidar_sede("Colorado", 1051)
confere(c.mandados.count("carro_tem") == 1, "sede: pergunta a cada 2 s, não a cada ciclo")
c._carro_resposta("nao_tem")
c.cuidar_sede("Colorado", 1052.5)
confere(c._sede is not None and c.mandados.count("carro_tem") == 2, "sede: sem carro ainda, continua esperando")
c._carro_tem = (True, 1053)
c.cuidar_sede("Colorado", 1053.5)
confere(c._sede is None and c.teleporte == (ultimo, 1053.5) and "F8" in c.aviso_tecla["texto"], "sede: carro criado: agenda a volta ao último local e avisa")

c = novo(longe)
c.agendar_sede("Colorado", 1000, None)
c.cuidar_sede("Colorado", 1021)
c.estado["pos"] = {"x": 2000, "y": 0, "z": 500}
c.cuidar_sede("Colorado", 1025)
c.cuidar_sede("Colorado", 1056)
confere(c._sede is None and c.teleporte[0] == longe and "garagem" in c.aviso_tecla["texto"], "sede: 30 s sem carro: volta para onde o jogo pôs o caçador e avisa")

c = novo(longe)
c.agendar_sede("Colorado", 1000, ultimo)
for t in (1021, 1047, 1073, 1099):
    c.cuidar_sede("Colorado", t)
confere(c._sede is None and c.teleporte == (ultimo, 1099) and c.mandados.count("teleport 2000 0 500") == 3, "sede: 3 pedidos sem sair do lugar: desiste da sede e só volta ao último local")

c = novo(longe)
c.agendar_sede("Colorado", 1000, ultimo)
c.cuidar_sede("Texas", 1005)
confere(c._sede is None and not c.mandados, "sede: mudou de reserva antes de viajar: cancela")
confere(not novo(longe, {"carro_pela_sede": False}).agendar_sede("Colorado", 1000, ultimo), "sede: chave desligada: não passa pela sede")
confere(not novo({"x": 5000, "y": 0, "z": 500}).agendar_sede("Colorado", 1000, ultimo), "sede: o jogo já pôs o caçador ao lado da sede: não viaja")
confere(not novo(longe, pois=[{"categoria": "sede", "x": 0, "y": 0, "z": 0}]).agendar_sede("Colorado", 1000, ultimo), "sede: sede sem altura conhecida: não viaja")
confere(not novo(longe, pois=[{"categoria": "acampamento", "x": 0, "y": 0, "z": 9}]).agendar_sede("Colorado", 1000, ultimo), "sede: reserva sem sede: não viaja")
_ = math

print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
