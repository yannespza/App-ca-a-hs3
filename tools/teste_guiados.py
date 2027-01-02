"""Animais no lugar certo (bridge/guiados.py e Scripts/guiados.lua), sem jogo. uso: python tools/teste_guiados.py"""
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))
import ameaca  # noqa: E402
import guiados  # noqa: E402
import historia  # noqa: E402
import missoes  # noqa: E402
import simulacao  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


KM = 100000
NV = "Colorado_BlockOut"
VEADO, UAPITI, LOBO = "Animals.Types.Deer.WhiteTail.Colorado", "Animals.Types.Elk", "Animals.Types.Wolf.Gray"
BICHOS = {}
simulacao.bichos = lambda c, validade=30: BICHOS


class App(guiados.Guiados, ameaca.Ameacas):
    simular_windows = True

    def __init__(self, liga=True):
        self.pasta = tempfile.mkdtemp(prefix="teste_guiados_")
        self.cfg = {"pasta_mod": self.pasta, "guiar_animais": liga}
        self.dados = {"missoes": [], "abates": []}
        self.estado = {"pos": {"x": 0.0, "y": 0.0, "z": -500.0}, "hora": 12.0}
        self.emboscada_ativa, self.salvar_pendente, self.pop, self.zs = None, False, {"animais": {}}, []

    def caminho(self, n): return os.path.join(self.pasta, n)
    def nivel(self): return NV
    def reserva(self): return "Colorado"
    def em_reserva(self): return True
    def altura_conhecida(self, x, y): return None
    def zonas_ro(self): return self.zs
    def pop_aqui(self, nivel=None): return self.pop
    def pois(self): return [{"categoria": "npc", "nome": "Açougueiro", "descoberto": True, "x": 0.4 * KM, "y": 0, "z": -300}]
    def avisar(self, *a, **k): pass
    def historia_ctx(self): return {"janela": lambda nv, esp: [[4.4, 9.7], [14.3, 19.6]]}
    def _historia_machos(self, pop, esp): return [{"id": 5, "_classe": 4}, {"id": 6, "_classe": 1}]

    def ordens(self):
        self._guia_em = 0
        self.cuidar_guiados()
        try:
            with open(self.caminho("guiados.txt"), encoding="utf-8") as f:
                linhas = f.read().splitlines()
        except OSError:
            return None
        return {p[0]: p for p in (x.split("\t") for x in linhas[1:])}


def plano(**k):
    return dict({"nivel": NV, "especie": VEADO, "zona": {"x": 0.5 * KM, "y": 0}, "espera": {"x": 0.4 * KM, "y": 0}, "guia_ids": [11, 12]}, **k)


# ---------------------------------------------------------------- Espreita
a = App(liga=False)
a.emboscada_ativa = plano()
confere(a.ordens() is None, "desligado de fábrica: nada é escrito para o jogo")
a.cfg["guiar_animais"] = True
o = a.ordens()["espreita"]
confere(o[1] == "50000.0" and o[6] == "1" and o[7] == VEADO and o[8] == "11,12", "espreita: segura na zona escolhida, com os bichos que servem")
a.em_reserva = lambda: False
confere("espreita" in a.ordens(), "um atraso do app (reserva 'sumiu' por segundos) não solta os animais no meio do caminho")
del a.em_reserva
def mod_diz(a, linha, idade=0):
    with open(a.caminho("guiados_estado.txt"), "w") as f:
        f.write(f"#ts {int(time.time()) - idade}\nespreita\t{linha}\n")


a.estado["pos"] = {"x": 0.38 * KM, "y": 0.0, "z": 0.0}
confere("espreita" in a.ordens(), "já no ponto (a viagem caiu na torre) e o bando ainda não veio: continua buscando")
mod_diz(a, "vindo\t3\t0\t240")
confere("espreita" in a.ordens(), "no ponto, com o bando a caminho: não solta no meio")
mod_diz(a, "na_zona\t3\t1\t90")
confere("espreita" in a.ordens(), "no ponto, um chegou e dois faltam: espera os atrasados")
a.emboscada_ativa["guia_veio"] -= 121
confere(a.ordens() == {} and a.emboscada_ativa["guia_fim"], "atrasado por mais de 2 min: o controle sai")
a.emboscada_ativa = plano()
mod_diz(a, "na_zona\t3\t3\t40")
confere(a.ordens() == {} and a.emboscada_ativa["guia_fim"], "chegou ao ponto com o bando na zona: o controle sai")
a.emboscada_ativa = plano(criada=time.time())
confere("espreita" in a.ordens(), "plano novo: a notícia que sobrou do plano anterior não vale")
a.emboscada_ativa = plano()
mod_diz(a, "susto\t0\t0\t0")
confere(a.ordens() == {} and a.emboscada_ativa["guia_fim"], "no ponto e o bando se assustou: o controle sai")
a.emboscada_ativa = plano(guia_ponto=time.time() - 901)
mod_diz(a, "procura\t0\t0\t0")
confere(a.ordens() == {}, "no ponto há 15 min e nenhum bando: desiste")
a.estado["pos"] = {"x": 0.0, "y": 0.0, "z": 0.0}
confere(a.ordens() == {}, "e não volta a segurar naquele plano")
a.emboscada_ativa = plano(missao="m1")
a.dados["missoes"] = [{"id": "m1", "status": "ativa", "cond": {"alvo_id": 77}}]
confere(a.ordens()["espreita"][8] == "77", "espreita de missão com alvo: é ele que fica na zona")
a.emboscada_ativa = plano(especie="Animals.Types.Rabbit.CottonTail.Colorado")
confere(a.ordens() == {}, "coelho e ave ficam de fora")
a.emboscada_ativa = plano(nivel="Texas_a")
confere(a.ordens() == {}, "plano de outra reserva não vale")
a.emboscada_ativa = plano()
a.ordens()
confere(not a.guiando_espreita(), "sem notícia do mod: os avisos de bando que saiu continuam")
with open(a.caminho("guiados_estado.txt"), "w") as f:
    f.write(f"#ts {int(time.time())}\nespreita\tvindo\t3\t0\t240\n")
a.ordens()
confere(a.guiando_espreita() and a.guiar_estado("espreita")["longe_m"] == 240 and a.emboscada_ativa["guiada"] and VEADO in a._guia_especies,
        "bando a caminho: o app sabe, e não aprende horário com ele")
with open(a.caminho("guiados_estado.txt"), "w") as f:
    f.write(f"#ts {int(time.time()) - 60}\nespreita\tvindo\t3\t0\t240\n")
confere(not a.guiando_espreita(), "notícia velha não vale")
a.cfg["guiar_animais"] = False
confere(a.ordens() == {}, "desligou em Ajustes: as ordens somem na hora")

# ---------------------------------------------------------------- ameaças
a = App()
a.zs = [{"x": 0.6 * KM, "y": 0, "especie": LOBO, "grupo": "lobo", "tipo": "Eating"}]
BICHOS.update({"31": {"x": 0.6 * KM, "y": 0}})
a.pop = {"animais": {"31": {"id": 31, "especie": LOBO, "sexo": 0}}}
m = {"id": "a1", "tipo": "combo", "origem": "local", "status": "ativa", "titulo": "Lobos", "grupo": "lobo", "meta": 1, "descricao": "Abata 1 lobo.", "cond": {}}
ameaca.por(a, m, {"x": 0.6 * KM, "y": 0, "raio_m": 800, "estimada": False, "lugar": "Açougueiro"})
a.dados["missoes"] = [m]
confere(m["ameaca"]["ponto"]["nome"] == "Açougueiro" and "Costuma rondar Açougueiro das 5h às 8h e das 18h às 21h." in m["descricao"], "contrato diz onde e a que horas: " + m["descricao"])
confere(a.ordens() is None or a.ordens() == {}, "fora da hora da ronda: ninguém é levado")
longe = dict(m, cond={}, descricao="Abata 1 lobo.")
longe.pop("desc_base", None)
ameaca.por(a, longe, {"x": 1.6 * KM, "y": 0, "raio_m": 800, "estimada": False, "lugar": "Açougueiro"})
confere(longe["ameaca"]["ponto"]["x"] == round(1.6 * KM) and "rondar o meio do círculo" in longe["descricao"], "lugar conhecido a 1,2 km: a ronda é no meio do círculo")
a.estado["hora"] = 18.5
o = a.ordens()["ameaca"]
confere(o[1] == "40000.0" and o[6] == "0" and o[7] == LOBO and o[8] == "31", "na hora da ronda, o predador vai ao lugar do contrato")
m["cond"]["janela"] = [20, 6]
confere("ameaca" not in a.ordens(), "contrato com hora própria usa a dele")
a.estado["hora"] = 2.0
confere("ameaca" in a.ordens(), "inclusive passando da meia-noite")
fora = {"tipo": "abate_confirmado", "id": 31, "grupo": "lobo", "especie": LOBO, "hora_jogo": 2.0, "dist_m": 100}
m2 = dict(m, ameaca=dict(m["ameaca"], x=1.6 * KM), contados=[], progresso=0)
confere(missoes._na_area({"x": 0.4 * KM, "y": 0}, dict(m2["ameaca"]["ponto"], raio_m=400)) and ameaca.dentro({"x": 0.45 * KM, "y": 0}, m2["ameaca"]),
        "o lugar da ronda também é área da ameaça")
a.cfg["guiar_animais"] = False
a._ameaca_em = 0
a.cuidar_ameacas()
confere("ponto" not in m["ameaca"] and "rondar" not in m["descricao"], "desligou: o contrato volta ao texto de antes")

# ---------------------------------------------------------------- História
a = App()
missao = next(x for x in historia.R.MISSOES if x["tipo"] == "abate" and x["especie"] == VEADO and (x.get("cond") or {}).get("zona_tipo") == "Eating")
atual = {"m": missao}
historia.missao_ativa = lambda dados: atual["m"]
C = missao["circulo"]
a.zs = [{"x": C["x"] + 10000, "y": C["y"], "especie": VEADO, "tipo": "Eating"}, {"x": C["x"], "y": C["y"], "especie": VEADO, "tipo": "Sleeping"},
        {"x": C["x"] + 1000, "y": C["y"], "especie": UAPITI, "tipo": "Eating"}]
a.dados["historia"] = {"iniciada": 1, "ativa": {"id": missao["id"]}}
a.estado = {"pos": {"x": C["x"] - 40000, "y": C["y"], "z": 0.0}, "hora": 12.0}
confere(not a.ordens(), "história: fora da hora da espécie, nada")
a.estado["hora"] = 15.0
o = a.ordens()["historia"]
confere(float(o[1]) == C["x"] + 10000 and o[6] == "1" and o[7] == VEADO, "história: na hora, na área do tipo pedido mais perto do círculo")
a.dados["historia"]["pausada"] = True
confere(a.ordens() == {}, "história pausada: nada")
a.dados["historia"]["pausada"] = False
a.estado["pos"]["x"] = C["x"]
confere(a.ordens() == {} and a.dados["historia"]["ativa"]["guia"]["fim"], "chegou perto da cena: o controle sai")
a.estado["pos"]["x"] = C["x"] - 60000
confere(a.ordens() == {}, "afastou-se há pouco: ainda não volta")
a.dados["historia"]["ativa"]["guia"]["fim"] -= 1300
confere("historia" in a.ordens(), "20 min depois e longe: a cena vale de novo")
a.pop = {"animais": {"5": {"id": 5}}}
atual["m"] = dict(missao, cond={"macho_adulto": True})
confere(a.ordens()["historia"][8] == "5", "missão de macho adulto: vai um macho adulto")
atual["m"] = dict(missao, cond={"noite": True})
confere(a.ordens() == {}, "missão de noite: de dia, nada")
a.estado["hora"] = 23.0
confere("historia" in a.ordens(), "missão de noite: de noite, sim")
for tag in ("Bird.Duck.Black", "PrairieDog.BlackTail", "Hare.JackRabbit"):
    confere(bool(guiados.PEQUENOS.search("Animals.Types." + tag)), "fica de fora: " + tag)

# ---------------------------------------------------------------- o mod
try:
    from lupa.lua54 import LuaRuntime
except ImportError:
    LuaRuntime = None
    print("(sem o pacote lupa: a parte do mod não rodou)")
if LuaRuntime:
    tmp = tempfile.mkdtemp(prefix="teste_guiados_mod_") + os.sep
    lua = LuaRuntime()
    lua.execute(r"""
    AGORA = 1000; os.time = function() return AGORA end; os.clock = function() return AGORA end
    LOGS, ESCOLHAS, PASSOS, QUADROS, CHAMADAS, FIM, TEM = {}, {}, 0, 0, 0, nil, true
    LG = { jogador = function() return {}, { K2_GetActorLocation = function() return { X = 0, Y = 0, Z = 0 } end } end, terreno = function() return 77 end }
    CD = { usar = function() end,
        escolher = function(o, serve) ESCOLHAS[#ESCOLHAS + 1] = o
            if TEM and serve("Animals.Types.Elk") then return { esp = "Animals.Types.Elk", d = 30000, animais = { { nome = "a", d = 30000, certo = true, deitado = DORME } } } end end,
        passo = function(h) PASSOS = PASSOS + 1; return FIM end, quadro = function(_, grita) QUADROS = QUADROS + (grita and 1 or 0) end }
    COM = { chamada = function() CHAMADAS = CHAMADAS + 1; return true end }
    """)
    g = lua.globals()
    mg = lua.execute(open(os.path.join(AQUI, "..", "mod", "HS3Discovery", "Scripts", "guiados.lua"), encoding="utf-8").read())

    def grava(corpo, v=[0]):
        v[0] += 1
        with open(tmp + "guiados.txt", "w", encoding="utf-8", newline="\n") as f:
            f.write(f"#versao {v[0]} {NV}\n{corpo}")

    def passa(n=1, apagar=False):
        ctx = lua.table_from({"DIR": tmp, "nivel": NV, "so_apagar": apagar, "LG": g.LG, "CD": g.CD, "comedouro": g.COM, "log": lua.eval("function(t) LOGS[#LOGS + 1] = t end")})
        for _ in range(n):
            g.AGORA += 1
            mg.sincronizar(ctx)
            mg.quadro()

    def estado():
        return open(tmp + "guiados_estado.txt", encoding="utf-8").read()

    ORDEM = "espreita\t100.0\t-200.5\t-5.0\t40\t90\t1\tAnimals.Types.Elk\t11,12\n"
    grava(ORDEM)
    passa()
    o = g.ESCOLHAS[1]
    confere(o.x == 100 and o.z == 77 and o.roda == 4000 and o.volta == 9000 and o.segura and o.ids["11"] and o.dono == "espreita", "mod: lê a ordem e mede o chão")
    confere("espreita\tvindo\t1\t0\t300" in estado() and g.PASSOS == 1 and g.QUADROS == 1, "mod: conduz e conta ao app, sem calar os bichos")
    lua.execute("FIM = 'susto'")
    passa(2)
    confere("susto" in estado() and len(g.ESCOLHAS) == 1, "susto: solta")
    lua.execute("FIM = nil")
    passa(60)
    confere(len(g.ESCOLHAS) == 1, "e deixa em paz por 90 s")
    passa(40)
    confere(len(g.ESCOLHAS) == 2 and "vindo" in estado(), "depois traz de novo")
    lua.execute("DORME = true; FIM = 'vazio'")
    passa(2)
    lua.execute("FIM = nil")
    passa(10)
    confere(g.CHAMADAS == 1, "dorme longe da zona: a chamada muda acorda, uma a cada 45 s")
    grava("")
    passa()
    n = g.PASSOS
    passa(3)
    confere(g.PASSOS == n and "espreita" not in estado(), "o app tirou a ordem: solto na hora")
    grava(ORDEM.replace("Animals.Types.Elk", "Animals.Types.Bear"))
    passa(3)
    confere("procura" in estado(), "sem o bicho por perto: procura")
    grava(ORDEM)
    passa(8)
    n = g.PASSOS
    passa(2, apagar=True)
    confere(g.PASSOS == n, "carregando ou viajando: não mexe em nada")

print(f"\nFALHAS: {len(falhas)}")
sys.exit(1 if falhas else 0)
