"""Testes da conta da genética (29/12/2026): bridge/genetica.py, onde ela entra (Espreita, troféu, Earl) e o card da pegada.
Sem jogo: leituras de verdade do dono (abates e binóculo de 28/12) e um censo pequeno inventado.

uso: python tools/teste_genetica.py        (sai com código 1 se algo quebrar)
"""
import math
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import censo  # noqa: E402
import cards_jogo  # noqa: E402
import espreita  # noqa: E402
import genetica  # noqa: E402
import painel  # noqa: E402
import populacao  # noqa: E402
import situacao_png  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


T = "Animals.Types."
VEADO, NILGAI, BISAO = T + "Deer.WhiteTail.Colorado", T + "Antelope.Nilgai", T + "Bison.American.Plains"
# (espécie, idade em dias, genética, potencial) lidos no jogo
REAIS = [(VEADO, 797, 0.5067, 0.8297), (VEADO, 797, 0.2458, 0.4025), (VEADO, 1460, 0.8894, 0.953), (VEADO, 1892, 0.6889, 0.689),
         (VEADO, 401, 0.1131, 0.3486), (VEADO, 2140, 0.7853, 0.8002), (NILGAI, 2143, 0.4194, 0.4955), (NILGAI, 1727, 0.3926, 0.5404),
         (T + "Bear.Black", 4892, 0.4439, 0.4439), (T + "Fox.Red", 1216, 0.497, 0.511)]
genetica.calibrar([])
confere(all(abs(genetica.na_idade(e, p, d) - g) < 0.001 for e, d, g, p in REAIS), "a conta dá a genética que o jogo mostrou (10 leituras reais)")
confere(genetica.na_idade("Animals.Types.Inventado", 0.8, 500) is None and genetica.na_idade(VEADO, None, 500) is None, "sem auge ou sem potencial: não inventa")
confere(genetica.de({"genetica": 0.33, "potencial": 0.9, "especie": VEADO, "idade_dias": 1906}) == 0.33, "o que o jogo deu vale mais que a conta")
e_ = genetica.espera({"especie": VEADO, "idade_dias": 1541, "vida_max": 2100})
confere(e_ == {"dias_jogo": 3.0, "morre_antes": False}, f"um ano do animal até o auge = 3 dias do jogo ({e_})")
confere(genetica.espera({"especie": VEADO, "idade_dias": 1541, "vida_max": 1800})["morre_antes"] and genetica.espera({"especie": VEADO, "idade_dias": 2000}) is None,
        "avisa quem morre antes do auge; depois do auge não há o que esperar")
# espécie nova: mede sozinho; leituras que não concordam não valem
novo = T + "Teste.Novo"
genetica.calibrar([{"especie": novo, "idade_dias": d, "genetica": 0.7 * math.sin(math.pi / 2 * d / 2500), "potencial": 0.7} for d in (500, 900, 1300, 1700, 2100)])
confere(abs(genetica.auge(novo) - 2500) < 2, f"espécie que não está na tabela: o app mede o auge ({genetica.auge(novo)})")
genetica.calibrar([{"especie": novo, "idade_dias": d, "genetica": g, "potencial": 0.7} for d, g in ((500, 0.2), (900, 0.6), (1300, 0.3), (1700, 0.5), (2100, 0.21))])
confere(genetica.auge(novo) is None, "leituras que se contradizem não viram auge")
confere(genetica.auge(VEADO) == 1906, "a tabela continua valendo para quem não foi medido")
# troféu: reta dos abates
AB = [{"especie": VEADO, "sexo": 0, "faixa_idade": 5, "idade_dias": 1900, "genetica": g, "potencial": g, "pontos_trofeu": p}
      for g, p in ((0.4193, 145.75), (0.8465, 229.75), (0.8725, 240.0), (0.9604, 253.875), (0.498, 159.1))]
genetica.calibrar(AB)
pt = genetica.pontos(VEADO, 0, 0.6, 276)
confere(178 < pt < 190 and abs(genetica.pontos(VEADO, 0, 0.94, 276) - 262) < 12, f"pontos pela reta dos abates ({pt:.0f}; a conta antiga daria {0.6 * 276:.0f})")
genetica.calibrar([dict(a, sexo=1, genetica=g, pontos_trofeu=200 * g) for a, g in zip(AB, (0.185, 0.288, 0.3, 0.417, 0.35))])
confere(genetica.pontos(VEADO, 1, 0.4, 121) == 80 and genetica.pontos(VEADO, 1, 0.6, 121) < 95 and genetica.pontos(VEADO, 1, 0.95, 121) > 114,
        "muito acima do que já foi abatido: a reta não chuta")
genetica.calibrar(AB)
confere(genetica.pontos(BISAO, 0, 0.5, 131) == 65.5 and genetica.pontos(VEADO, 0, 1.0, 250) <= 250, "sem abates: genética × máximo; nunca passa do máximo")
genetica.calibrar(AB + [{"especie": VEADO, "sexo": 0, "faixa_idade": 1, "genetica": 0.11, "potencial": 0.35, "idade_dias": 401, "pontos_trofeu": 26.5}])
confere(abs(genetica.pontos(VEADO, 0, 0.6, 276) - pt) < 0.01, "abate de jovem não entra na reta")
confere(censo.trofeu_estimado({"especie": VEADO, "sexo": 0, "potencial": 0.9, "idade_dias": 780}, (211, 251, 276)) < 200
        < censo.trofeu_estimado({"especie": VEADO, "sexo": 0, "potencial": 0.9, "idade_dias": 1900}, (211, 251, 276)), "troféu estimado é o de hoje, não o do auge")
# peso
am = [(0.4527, 56.112), (0.3936, 53.789), (0.2458, 47.983)]
f1 = genetica.peso(am, 0.35)
confere(f1[0] < 52.08 < f1[1] and f1[1] - f1[0] < 6, f"peso pela genética: faixa estreita em volta do certo, 52,1 kg ({f1[0]:.1f} a {f1[1]:.1f})")
f2 = genetica.peso([(0.3168, 112.0), (0.2917, 74.0), (0.4184, 83.1), (0.2838, 73.5)], 0.35)
confere(f2[0] < 80 and f2[1] > 112, "dois portes na mesma faixa de idade: a faixa sai larga, não erra calada")
confere(genetica.peso([], 0.5) is None and genetica.peso([(None, 50.0)], 0.5) == (40.0, 60.0), "sem amostra: não sabe; uma sem genética: 20% de folga")


# ---------------------------------------------------------------- dentro do app
class App(cards_jogo.CardsJogo):
    ZONAS = []

    def __init__(self):
        self.cfg, self.estado = {}, {"pos": {"x": 0, "y": 0}}
        self.dados = {"abates": [], "marcados": {"7": {"id": 7, "especie": VEADO, "genetica": 0.5}}, "peso_visto": {f"{VEADO}|1|2": [list(x) for x in am]}}
        c = lambda i, s, d, p, esp=VEADO: {"id": i, "especie": esp, "sexo": s, "idade_dias": d, "potencial": p, "vida_max": 2100}      # noqa: E731
        self.pop = {"animais": {a["id"]: a for a in [c(7, 1, 850, 0.6), c(8, 0, 700, 0.9), c(9, 0, 1900, 0.62), c(10, 0, 1900, 0.9), c(11, 1, 900, 0.5, BISAO)]}}
        self.lista = []
        self.cache = type("C", (), {"json": lambda s, n, p=None: {"animais": self.lista} if n == "animais.json" else p})()

    def caminho(self, n):
        return n

    def pop_aqui(self, nivel=None):
        return self.pop

    def calibrar_regua(self):
        pass

    def zonas(self):
        return []

    def dados_especie_jogo(self, esp):
        return {}

    def faixa_peso(self, id_, real):
        return [round(real * 0.95), round(real * 1.09)]


painel._vivos_tocaia = lambda c: []
populacao.calibrar([{"especie": VEADO, "faixa_idade": k, "idade_dias": d} for k, d in ((1, 401), (1, 667), (2, 767), (2, 1062), (3, 1128), (3, 1460), (5, 1829), (5, 2219))])
k = App()
d1 = k.dono_da_pegada("7", VEADO)
confere(d1["sexo"] == "fêmea" and d1["idade"] == "adulto jovem" and d1["peso"].endswith(" kg") and "a" in d1["peso"], f"pegada: sexo, idade e peso de quem deixou ({d1})")
confere(k.dono_da_pegada("7", BISAO) == {} and k.dono_da_pegada("999", VEADO) == {} and k.dono_da_pegada(None) == {}, "número de outra espécie ou desconhecido: nada")
k.lista = [{"id": 7, "especie": VEADO, "sexo": 1, "faixa_idade": 2, "idade_dias": 850, "peso_kg": 60.0, "genetica": 0.4, "x": 1, "y": 1}]
confere(k.dono_da_pegada("7", VEADO)["peso"] == "57 a 65 kg", "perto: a faixa sai do peso que o jogo deu")
k.especie_por_nome = lambda n: VEADO
s = k.dados_situacao("rastro", "Pegada", "Veado-de-cauda-branca", "", "AnimalSex=Fêmea;TrackAge=Recente;Heading=Norte;CreatureId=7")
rot = [x[0] for x in s["linhas"]]
confere(rot == ["Animal", "Peso", "Rastro", "Rumo", "Rastrear"] and "já marcado" in s["linhas"][1][1], f"card da pegada: animal, peso, rastro e rumo ({s['linhas']})")
confere(" anos" not in str(s["linhas"]), "card da pegada: idade só em faixa, sem os anos")
confere("enética" not in str(s["linhas"]) and "%" not in str(s["linhas"]), "card da pegada não mostra a genética")
s2 = k.dados_situacao("rastro", "Pegada", "Veado-de-cauda-branca", "", "AnimalSex=Macho;AnimalAge=Adulto;TrackAge=Recente;Heading=Norte;CreatureId=999")
confere([x[0] for x in s2["linhas"]] == ["Animal", "Rastro", "Rumo", "Rastrear"] and s2["linhas"][0][1] == "Macho · Adulto", "animal que o app não conhece: só o que o jogo mostra, como antes")
im = situacao_png.desenhar(s, os.path.join(os.path.dirname(AQUI), "bridge", "web"))
im2 = situacao_png.desenhar(s2, os.path.join(os.path.dirname(AQUI), "bridge", "web"))
confere(im.size[0] == im2.size[0] and im.size[1] > im2.size[1], "o card cresce para caber a linha do peso")
# Espreita: missão de genética mínima olha a genética de hoje, não o potencial
an, _, pop = espreita._censo_bichos(k)
bate = lambda i, r: espreita._bate(an[i], r, populacao, pop, i, k)      # noqa: E731
confere(not bate(8, {"pot_min": 0.6}) and bate(10, {"pot_min": 0.6}) and bate(9, {"pot_min": 0.6}), "missão com genética mínima: o jovem de potencial alto ainda não serve")
confere(bate(7, {"peso_min": 50}) and not bate(7, {"peso_min": 75}), "missão com peso mínimo: conta com a genética dele")

# 29/12: "acima de ouro" da fêmea pela régua da fêmea (órix fêmea de 48% passava por platina na régua do macho)
import censo_app  # noqa: E402
ORIX = T + "Antelope.ScimitarOryx"
M_ = "Animals.Scoring.Medal."
k.dados_especie_jogo = lambda esp: {"medalhas": {M_ + "Gold": 133.0, M_ + "Platinum": 140.0}, "medalha_max": 144.0,
                                    "medalhas_femea": {M_ + "Gold": 157.0, M_ + "Platinum": 164.0}, "medalha_max_femea": 169.0}
med_ = lambda esp, sexo=0: censo_app.CensoManejo.medalhas_especie(k, esp, sexo)      # noqa: E731
confere(med_(ORIX) == (133.0, 140.0, 144.0) and med_(ORIX, 1) == (157.0, 164.0, 169.0), "medalhas: macho e fêmea têm réguas próprias")
genetica._retas[(ORIX, 1)] = (50.5, 119.5, 1.0)
f_ = {"id": 1, "especie": ORIX, "sexo": 1, "idade_dias": 2915, "potencial": 0.476, "bando": 1}
confere(censo.e_lendario(f_, med_(ORIX, 0)) and not censo.e_lendario(f_, med_(ORIX, 1))
        and not censo.trofeus({"animais": {1: f_}}, lambda t: "órix", med_)["lendarios"], "fêmea mediana de órix não é lendária")

print("FALHAS:", len(falhas), falhas or "")
sys.exit(1 if falhas else 0)
