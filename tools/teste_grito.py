"""Grito e sinal do bicho que aceitou o comedouro (mod grito.lua) e o dia de cada reserva (dia_reserva.py).
uso: python tools/teste_grito.py   (sai com código 1 se algo quebrar)"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "bridge"))
import dia_reserva as dr  # noqa: E402
import tiros_save  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


# ---------------------------------------------------------------- dia de cada reserva
g = {}
dr.carregar(g)
confere(dr.dia(60) == 60, "sem tabela nenhuma: mostra o contador, como antes")
abates = [{"id": "7", "reserva": "Texas_a", "dia_jogo": 38}, {"id": "8", "reserva": "Colorado_BlockOut", "dia_jogo": 41}, {"id": "9", "reserva": "Texas_a", "dia_jogo": 39}]
confere(dr.dos_abates(g, abates, {7: {"dia_reserva": 13}, 8: {"dia_reserva": 50}, 9: {"dia_reserva": None}}) == 2, "o passado vem da data da morte de cada abate no save")
dr.anotar(g, "Texas_a", 60, 17)
dr.AQUI[0] = "Texas_a"
confere(dr.dia(60) == 17 and dr.dia(60, "Texas_a") == 17, "Texas: o dia 60 do contador é o dia 17 da reserva")
confere(dr.dia(41, "Colorado_BlockOut") == 50 and dr.dia(43, "Colorado_BlockOut") == 52, "o Colorado segue com o calendário dele")
confere(dr.dia(39) == 14 and dr.dia(50) == 17 and dr.dia(63) == 20 and dr.dia(1) == 1, "dia sem anotação: conta a partir do vizinho e nunca passa do seguinte")
confere(dr.dia(None) is None and not dr.anotar(g, "Texas_a", 60, 17), "sem dia continua sem dia; repetido não grava de novo")
guardado = {k: dict(v) for k, v in g.items()}
dr.carregar(guardado)
confere(dr.dia(60) == 17, "volta igual depois de fechar e abrir o app")
confere(tiros_save._dia(638308844890000000) == 1 and tiros_save._dia(0) is None, "21/09/2023 é o dia 1; abate sem data fica de fora")

# ---------------------------------------------------------------- o sinal na tela
try:
    from lupa.lua54 import LuaRuntime
except ImportError:
    print("(sem o pacote lupa: a parte do mod não rodou)")
    sys.exit(1 if falhas else 0)
lua = LuaRuntime()
lua.execute(r"""
    AGORA = 100; os.clock = function() return AGORA end
    ATORES, TELA, INIT = {}, {}, {}
    LG = { ok = function(o) return o ~= nil end, jogador = function() return { pc = true } end, caminho = function(a) return a.nome end,
        ator = function(n) return ATORES[n] end, apagar = function(n) ATORES[n] = nil end,
        criar = function(_, classe, pos) local a = { nome = "som" .. AGORA, classe = classe, K2_GetRootComponent = function() return { raiz = true } end }
            a.Init = function(s, e, d, t, b) s.Descriptor = d; INIT[#INIT + 1] = { t, b } end; ATORES[a.nome] = a; return a end }
    ESCUTA = { VocalizationWidgetClass = "simbolo" }
    GERENTE = { AddIndicator = function(_, d) TELA[d] = true end, RemoveIndicator = function(_, d) TELA[d] = nil end }
    FindFirstOf = function(k) if k == "VocalizationPingListener" then return ESCUTA end; return GERENTE end
    StaticFindObject = function(c) return c end
    StaticConstructObject = function() return setmetatable({}, { __index = function(_, k) if k:sub(1, 3) == "Set" then return function() end end end }) end
    BICHO = { nome = "lince", K2_GetActorLocation = function() return { X = 1, Y = 2, Z = 3 } end }
    function contar(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end
""")
g = lua.globals()
m = lua.execute(open(os.path.join(RAIZ, "mod", "HS3Discovery", "Scripts", "grito.lua"), encoding="utf-8").read())
m.usar(g.LG)
confere(m.sinal(g.BICHO, 1) is True and g.contar(g.TELA) == 1 and g.INIT[1][1] == 3 and g.INIT[1][2].nome == "lince", "o símbolo aparece, preso ao bicho que gritou")
g.AGORA = 109
m.limpar()
confere(g.contar(g.TELA) == 1, "9 segundos depois ainda está na tela")
g.AGORA = 110.1
m.limpar()
confere(g.contar(g.TELA) == 0 and g.contar(g.ATORES) == 0, "10 segundos depois sai da tela e não deixa nada no jogo")
m.sinal(g.BICHO, 2)
lua.execute("ATORES = {}")
g.AGORA = 200
m.limpar()
confere(m.sinal(g.BICHO, 3) is True, "trocou de mapa com um sinal na tela: não quebra")
lua.execute("ESCUTA = nil")
confere(m.sinal(g.BICHO, 4) == "sem a escuta do jogo", "jogo sem a escuta pronta: só o som")

print(f"\nFALHAS: {len(falhas)}")
sys.exit(1 if falhas else 0)
