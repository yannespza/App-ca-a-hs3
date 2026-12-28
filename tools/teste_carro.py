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
        HS3_PARAR = function() parou = true end
        M.trazer({ log = function() end, emit = function(tipo, d) avisos[#avisos + 1] = tipo .. ":" .. d.motivo end }, 90000, 50000, z)
        if laco then laco() end
        return table.concat(avisos, ","), movido, laco == nil or parou
    end""")

    def pedir(caso, z=100):
        return tuple(lua.globals().pedir(M, caso, z))
    confere(pedir("tem") == ("carro:veio", 1, True), "mod: com um carro chamado, move e confere que ele chegou")
    confere(pedir("sem_carro") == ("carro:sem_carro", 0, True), "mod: sem carro chamado, não pede nada ao jogo e avisa")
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
for motivo, texto, n_cards in (("veio", "perto de você", 0), ("pedido", "pedido ao jogo", 0), ("sem_carro", "garagem", 1), ("nao_saiu", "não trouxe", 1), ("sem_chao", "não trouxe", 1)):
    del cards[:]
    r = k._carro_resposta(motivo)
    confere(r is None and texto in k.aviso_tecla["texto"] and len(cards) == n_cards, f"app: {motivo}: {k.aviso_tecla['texto']}")

print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
