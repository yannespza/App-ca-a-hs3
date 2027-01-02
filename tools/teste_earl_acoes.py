"""Testes das ações por voz do Earl (22/12/2026): bridge/earl_acoes.py e a parte de funções da conexão ao vivo, sem jogo e sem
internet. Arsenal pequeno inventado, no formato do jogo_dados.json.

uso: python tools/teste_earl_acoes.py        (sai com código 1 se algo quebrar)
"""
import json
import os
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import earl_acoes  # noqa: E402
import earl_live  # noqa: E402
import extras  # noqa: E402
import painel  # noqa: E402
from especies import nome_especie  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


P = extras.PREFIXO_ACESSORIO
BALA, CART = "Inventory.Ammo.Bullet.", "Inventory.Ammo.Shell.12G."
UAPITI, FAISAO, PATO = "Animals.Types.Elk.RockyMountain", "Animals.Types.Bird.Pheasant", "Animals.Types.Bird.Duck.Mallard"


def arma(id_, nome, tipo, cals, preco=1000):
    return {"id": f"DA_{id_}_StoreItem", "item": f"HS3InventoryItemDefinition:ID_{id_}", "nome": nome, "tipo": "Inventory.Weapon." + tipo,
            "compat": cals + [P + "Scope", P + "FrontBarrel"], "preco": preco, "moeda": "Currency.Credits"}


def mun(id_, nome, cal):
    return {"id": f"D_Ammo_{id_}_StoreItem", "nome": nome, "tipo": P + "Ammo", "compat": [cal], "preco": 50, "moeda": "Currency.Credits"}


def obj(id_, nome, tipo, preco=300):
    return {"id": f"D_{id_}_StoreItem", "item": f"HS3InventoryItemDefinition:ID_{id_}", "nome": nome, "tipo": "Inventory.Objects." + tipo,
            "preco": preco, "moeda": "Currency.Credits"}


ITENS = [
    arma("Rifle_A", "Rifle Alfa", "Rifle.Bolt", [BALA + "270.Win", BALA + "300.Win"]), arma("Rifle_B", "Rifle Beta", "Rifle.Lever", [BALA + "30-30"]),
    arma("Rifle_C", "Rifle Gama Longo", "Rifle.Bolt", [BALA + "300.Win"], 4000), arma("Shot_A", "Espingarda Um", "Shotgun.PumpAction", [CART + "Bird", CART + "Slug"]),
    arma("Shot_B", "Espingarda Dois", "Shotgun.DoubleBarrel", [CART + "Bird"]),
    mun("270", ".270 Win", BALA + "270.Win"), mun("300", ".300 Win Mag", BALA + "300.Win"), mun("3030", ".30-30 Win", BALA + "30-30"),
    mun("Bird", "Chumbo para aves", CART + "Bird"), mun("Slug", "Bala única", CART + "Slug"),
    {"id": "D_Luneta_StoreItem", "nome": "Luneta 3-9x40", "tipo": P + "Scope", "compat": ["x"], "preco": 200, "moeda": "Currency.Credits"},
    {"id": "D_Sil_StoreItem", "nome": "Silenciador Z", "tipo": P + "FrontBarrel.Suppressor", "compat": ["x"], "preco": 400, "moeda": "Currency.Credits"},
    obj("Caller_Duck", "Chamador de pato", "Caller.Duck"), obj("Caller_Elk", "Chamador de uapiti", "Caller.Elk"),
    obj("DecoyMagnumFloater", "Chamariz de pato", "Decoy"), obj("Range", "Telêmetro Um", "Opticals.RangeFinder"),
]
ANIMAIS = [{"tag": t, "mapas": ["Colorado_BlockOut"], "grupo": g} for t, g in ((UAPITI, "Animals.Group.BigGame"), (FAISAO, "Animals.Group.UplandGame"),
                                                                             (PATO, "Animals.Group.Waterfowl"))]
CALIBRES = [{"animal": UAPITI, "compativeis": [BALA + "270.Win", BALA + "300.Win", CART + "Slug"], "incompativeis": []},
            {"animal": FAISAO, "compativeis": [CART + "Bird"], "incompativeis": []}, {"animal": PATO, "compativeis": [CART + "Bird"], "incompativeis": []}]
ID = {c["nome"]: c for c in ITENS}


class App(earl_acoes.EarlAcoes):
    def __init__(self, tem=("Rifle Alfa", "Rifle Beta", "Espingarda Um", ".270 Win", ".30-30 Win", "Chumbo para aves", "Bala única", "Luneta 3-9x40", "Chamador de pato",
                            "Telêmetro Um"), armas=("Espingarda Um", "Rifle Beta"), objs=("Telêmetro Um",), creditos=5000):
        self.cfg, self.enviados, self.lock = {}, [], threading.RLock()
        self.dados = {"missoes": [{"id": "m1", "status": "oferta", "titulo": "Controle de lobo", "descricao": "Abata 2 lobos.", "reserva": "Colorado", "creditos": 900},
                                  {"id": "m2", "status": "oferta", "titulo": "Trabalho de confiança", "descricao": "Abata 1 urso.", "reserva": "Colorado", "taxa": 300}]}
        self.estado = {"moedas": {"Currency.Credits": creditos}, "pos": {"x": 0, "y": 0}}
        self.equip = {"comprados": [{"id": ID[n]["id"], "cargas": -1} for n in tem]}
        it = [{"tipo": "Inventory.Weapon", "idx": i, "item": ID[n]["item"]} for i, n in enumerate(armas) if n]
        it += [{"tipo": "Inventory.Objects", "idx": i, "item": ID[n]["item"]} for i, n in enumerate(objs)]
        self.lida = {"itens": it, "slots": {"Inventory.Weapon": 2, "Inventory.Objects": 6}, "ts": time.time(),
                     "municao": {ID["Espingarda Um"]["id"]: [ID["Chumbo para aves"]["id"]], ID["Rifle Beta"]["id"]: [ID[".30-30 Win"]["id"], ID["Luneta 3-9x40"]["id"]]}}
        self.animais = [{"id": 1, "especie": UAPITI, "sexo": 1, "x": 10000, "y": 0}, {"id": 2, "especie": UAPITI, "sexo": 0, "x": 30000, "y": 0}]
        self.aceitos, self.pinos, self.cache, self.vez = [], [], self, 0

    def json(self, nome, padrao=None):
        return {"jogo_dados.json": {"itens": ITENS, "animais": ANIMAIS}, "animais.json": {"animais": self.animais}}.get(nome, padrao)
    caminho = staticmethod(lambda n: n)
    em_reserva = staticmethod(lambda: True)
    nivel = staticmethod(lambda: "Colorado_BlockOut")
    reserva = staticmethod(lambda: "Colorado")
    zonas_ro = staticmethod(lambda: [])

    def equipamento(self):
        return self.equip

    def _lida_mochila(self, pedir=True):
        return self.lida

    def dados_kit(self, tag):
        r = extras.kit_especie({"itens": ITENS, "animais": ANIMAIS}, CALIBRES, self.equip, self.lida, tag, nome_especie)
        return dict(r, pronto=True)

    def foto_setup(self):
        return {"itens": []}

    def enviar_comando(self, linhas):
        self.enviados += linhas
        return True

    def _enviar_fases(self, linhas):
        self.enviados += linhas
        return len(linhas) + 2

    def _ea_conferir(self, muda):
        pass

    def acao_missao(self, acao, id_):
        self.aceitos.append(id_)
        return {"ok": True}

    def _earl_eu(self):
        return self.estado["pos"]

    def pino(self, x, y, rotulo="Meu pino"):
        self.pinos.append((x, y, rotulo))

    def faz(self, nome, **a):
        self.vez += 1
        self.enviados = []
        return self.earl_executar(nome, a, self.vez)


_sem_abatidos_real = painel._sem_abatidos
painel._sem_abatidos = lambda c, vivos: vivos
painel._vivos_tocaia = lambda c: []
it = lambda n: ID[n]["item"]  # noqa: E731
a_ = lambda n: ID[n]["id"]  # noqa: E731

k = App()
r = k.faz("trocar_arma", espaco=2, tipo="rifle", especie="uapiti")
confere(r["ok"] and k.enviados == [f"mochila por {it('Rifle Alfa')} Inventory.Weapon 1", f"mochila municao {a_('Rifle Alfa')} {a_('.270 Win')}"],
        f"troca de arma: só o espaço 2 muda, com arma e munição que servem para o animal ({r['falar']})")
k = App()
r = k.faz("trocar_arma", espaco=1, tipo="espingarda", especie="faisão")
confere(r["ok"] and not k.enviados and "Já está assim" in r["falar"], "troca de arma: se já está certa, não mexe em nada")
k = App()
r = k.faz("trocar_municao", especie="uapiti")
confere(r["ok"] and k.enviados == [f"mochila municao {a_('Espingarda Um')} {a_('Bala única')}"], f"troca de munição: só a munição muda ({r['falar']})")
k = App(tem=("Rifle Alfa", "Rifle Beta", "Espingarda Um", ".270 Win", ".300 Win Mag", ".30-30 Win", "Chumbo para aves"))
r = k.faz("trocar_arma", espaco=2, modelo=".270")
confere(r["ok"] and k.enviados[-1] == f"mochila municao {a_('Rifle Alfa')} {a_('.270 Win')}", f"arma pedida pelo calibre vai com a munição desse calibre ({r['falar']})")
k = App()
r = k.faz("trocar_arma", espaco=1, modelo="Beta")
confere(r["ok"] and k.enviados[:3] == [f"mochila tirar {it('Rifle Beta')}", f"mochila por {it('Rifle Beta')} Inventory.Weapon 0",
                                       f"mochila por {it('Espingarda Um')} Inventory.Weapon 1"], f"arma do outro espaço pedida pelo nome: as duas trocam de lugar ({r['falar']})")
k = App(tem=("Rifle Beta", "Espingarda Um", ".30-30 Win", "Chumbo para aves"))
r = k.faz("trocar_arma", espaco=2, modelo="Gama")
confere(not r["ok"] and r.get("precisa_confirmar") and not k.enviados and "4050" in r["falar"], f"arma que não tem: pergunta o preço e não compra ({r['falar']})")
r2 = k.earl_executar("confirmar", {}, k.vez)
confere(not r2["ok"] and not k.enviados, "compra: o Gemini não confirma sozinho na mesma fala")
r3 = k.faz("confirmar")
time.sleep(3.3)
confere(r3["ok"] and [x.split()[0:2] for x in k.enviados][:2] == [["comprar", a_("Rifle Gama Longo")], ["comprar", a_(".300 Win Mag")]]
        and f"mochila por {it('Rifle Gama Longo')} Inventory.Weapon 1" in k.enviados, "compra: com o sim em outra fala, compra e depois põe na mochila")
confere(not k.faz("confirmar")["ok"] and not k.enviados, "compra: um sim vale uma vez só")
k = App(tem=("Rifle Beta", "Espingarda Um"), creditos=100)
r = k.faz("trocar_arma", espaco=2, modelo="Gama")
confere(not r["ok"] and not r.get("precisa_confirmar") and "créditos" in r["falar"], "compra: sem dinheiro, avisa e não pergunta")
k = App(tem=("Rifle Beta", "Espingarda Um"))
k.faz("trocar_arma", espaco=2, modelo="Gama")
k.faz("cancelar")
confere(not k.faz("confirmar")["ok"] and not k.enviados, "compra: depois do não, nada é comprado")
k = App()
r = k.faz("por_item", item="chamador", especie="pato")
confere(r["ok"] and k.enviados == [f"mochila por {it('Chamador de pato')} Inventory.Objects 1"], f"item: vai para o primeiro espaço livre ({r['falar']})")
r = k.faz("por_item", item="chamador", especie="pato")
confere(r["ok"] and not k.enviados and "já está" in r["falar"], "item: a troca que ainda está entrando já conta")
k = App()
r = k.faz("por_item", item="chamariz", especie="pato", espaco=3)
confere(r.get("precisa_confirmar") and "300" in r["falar"], "item que não tem: pergunta antes de comprar")
k = App(tem=("Rifle Beta", "Espingarda Um", "Chamador de pato", "Telêmetro Um"), objs=("Telêmetro Um",) * 6)
r = k.faz("por_item", item="chamador de pato")
confere(not r["ok"] and not k.enviados and "Diga em qual" in r["falar"], "item: mochila cheia, pergunta qual espaço (não tira nada por conta própria)")
k = App()
r = k.faz("tirar_item", item="telêmetro")
confere(r["ok"] and k.enviados == [f"mochila tirar {it('Telêmetro Um')}"], "tirar item pelo tipo")
k = App()
r = k.faz("trocar_acessorio", acessorio="luneta", tirar=True)
confere(r["ok"] and k.enviados == [f"mochila tirar_acessorio {a_('Rifle Beta')} {a_('Luneta 3-9x40')}"], f"tirar a luneta: acha a arma que tem uma ({r['falar']})")
k = App()
r = k.faz("trocar_acessorio", acessorio="silenciador", espaco=2)
confere(r.get("precisa_confirmar") and "400" in r["falar"], "acessório que não tem: pergunta antes de comprar")
confere(not k.faz("trocar_arma", espaco=4, tipo="rifle")["ok"] and not k.enviados, "arma não entra nos espaços 3 a 8")
confere(not k.faz("trocar_arma", espaco=1, tipo="rifle", especie="dragão")["ok"], "animal que não existe: não faz nada")
r = k.faz("aceitar_contrato", id="m1")
confere(r["ok"] and k.aceitos == ["m1"], "contrato: aceita pelo id")
r = k.faz("aceitar_contrato", id="confiança")
confere(r.get("precisa_confirmar") and k.aceitos == ["m1"], "contrato com taxa: pergunta antes")
confere(k.faz("confirmar")["ok"] and k.aceitos == ["m1", "m2"], "contrato com taxa: aceita com o sim")
r = k.faz("marcar_no_mapa", especie="uapiti")
confere(r["ok"] and k.pinos[-1][0] == 10000 and "100 metros" in r["falar"], f"mapa: pino no mais perto ({r['falar']})")
k.faz("marcar_no_mapa", especie="uapiti", sexo="macho")
confere(k.pinos[-1][0] == 30000, "mapa: pino no macho mais perto")
k = App()
muns = [{"id": n, "nome": n, "calibre": "", "tem": True, "preco": p} for n, p in (("Chumbo para aves médio cal. 20", 1), ("Chumbo para aves cal. 20", 9), ("Chumbo para aves cal. 12", 1))]
esc = lambda t: k._ea_escolher_municao({"id": "x", "nome": "SxS", "municoes": muns}, {"municao": t}, None, None)["nome"]  # noqa: E731
confere(esc("Chumbo para aves cal. 20") == "Chumbo para aves cal. 20" and esc("chumbo para aves médio") == "Chumbo para aves médio cal. 20",
        "munição pedida pelo nome: o nome exato ganha do \"médio\"")
# --- 22/12 9h49, medido no PC do dono: o Gemini chamou a ação certa, mas deixou de fora o animal e o espaço que foram ditos
def dito(fala, nome, sozinha=True, app=None, **a):
    app = app or App()
    app.vez += 1
    app.enviados = []
    return app, app.earl_executar(nome, a, app.vez, fala, sozinha)


k, r = dito("Troca a arma do espaço 2 para rifle com munição para uapiti", "trocar_arma", espaco=2, tipo="Rifle de ferrolho")
confere(r["ok"] and k.enviados[-1] == f"mochila municao {a_('Rifle Alfa')} {a_('.270 Win')}", f"o animal dito e não preenchido vem da fala ({r['falar']})")
k, r = dito("coloca o chamador de pato no espaço quatro", "por_item", item="chamador de pato")
confere(r["ok"] and k.enviados == [f"mochila por {it('Chamador de pato')} Inventory.Objects 1"], f"o espaço dito e não preenchido vem da fala ({r['falar']})")
k, r = dito("coloca o chamador de pato no 6", "por_item", item="chamador de pato")
confere(r["ok"] and k.enviados == [f"mochila por {it('Chamador de pato')} Inventory.Objects 3"], f"\"no 6\" também vale ({r['falar']})")
k, r = dito("põe o chamador de pato no 4 e o telêmetro no 5", "por_item", item="chamador de pato")
confere(k.enviados == [f"mochila por {it('Chamador de pato')} Inventory.Objects 1"], "dois espaços na fala: não adivinha, usa o livre")
k, r = dito("põe o chamador de pato no 6", "por_item", sozinha=False, item="chamador de pato")
confere(k.enviados == [f"mochila por {it('Chamador de pato')} Inventory.Objects 1"], "duas ações na mesma fala: o espaço não é adivinhado")
k, r = dito("troca o espaço 1 por uma espingarda", "trocar_arma", espaco=2, tipo="rifle", especie="uapiti")
confere(k.enviados[:1] == [f"mochila por {it('Rifle Alfa')} Inventory.Weapon 1"], "o que o Gemini preencheu não é trocado pela fala")
k, r = dito("troca a arma do 2 para um rifle", "trocar_arma", tipo="rifle")
confere(not any("Weapon 0" in x for x in k.enviados), f"sem animal na fala: nada é inventado ({r['falar']})")
k, r = dito("põe a isca de pato no espaço 3", "por_item", item="isca de pato")
confere(not k.enviados and "Pato" in r["falar"], f"item com o animal no nome: procura o que serve para ele ({r['falar']})")
k, r = dito("marca o uapiti mais perto", "marcar_no_mapa")
confere(r["ok"] and k.pinos, f"mapa: o animal vem da fala ({r['falar']})")
k = App()
k.cfg["earl_acoes"] = False
confere(not k.faz("tirar_item", espaco=1)["ok"] and not k.enviados, "desligado nos Ajustes: não faz nada")
k = App()
v = k.earl_executar("tirar_item", {"espaco": 3}, 9)
confere(k.earl_executar("tirar_item", {"espaco": 3}, 9) is v and len(k.enviados) == 1, "a mesma ordem repetida na mesma fala é feita uma vez")
e = k.earl_mochila_espacos()
confere(len(e) == 8 and e[1] == {"espaco": 2, "item": "Rifle Beta", "municao": ".30-30 Win", "acessorios": ["Luneta 3-9x40"]} and e[7]["item"] == "vazio",
        f"o Earl vê a mochila por espaço, com munição e acessórios ({e[1:3]}, {len(e)})")
confere(all(hasattr(earl_acoes.EarlAcoes, "_acao_" + f["name"]) for f in earl_acoes.FUNCOES), "toda função oferecida ao Gemini existe no app")

# --- 28/12: achar um animal pelo que o caçador descreve (sexo, faixa de idade, peso, genética) e marcar exatamente ele
VEADO, MULA, COELHO = "Animals.Types.Deer.WhiteTail.Colorado", "Animals.Types.Deer.Mule.RockyMountain", "Animals.Types.Rabbit.Cottontail.Colorado"


def bicho(id_, esp, sexo, k, dias, kg, x, gen=0.5):
    return {"id": id_, "especie": esp, "sexo": sexo, "faixa_idade": k, "idade_dias": dias, "peso_kg": kg, "genetica": gen, "x": x * 100, "y": 0, "comp": "Eating"}


class AppBichos(App):
    """Perto: 5 veados e muito coelho. Longe (simulação): 2 jovens. No censo sem posição: 1 veterano."""
    def __init__(self):
        super().__init__()
        self.animais = [bicho(10, VEADO, 0, 2, 797, 91, 200, 0.9), bicho(11, VEADO, 1, 1, 500, 33, 250), bicho(12, VEADO, 0, 3, 1300, 118, 300, 0.7),
                        bicho(13, VEADO, 0, 2, 900, 80, 350), bicho(14, VEADO, 1, 5, 2000, 75, 400)]
        self.animais += [bicho(100 + i, COELHO, 0, 3, 600, 1.1, 20 + i) for i in range(40)]
        cen = lambda id_, sexo, dias, pot: {"id": id_, "especie": VEADO, "sexo": sexo, "idade_dias": dias, "potencial": pot}      # noqa: E731
        self.pop = {"animais": {a["id"]: a for a in [cen(10, 0, 797, 0.95), cen(20, 0, 500, 0.6), cen(21, 0, 510, 0.8), cen(30, 0, 2100, 0.7), cen(14, 1, 2000, 0.4)]}}
        self.dados["idade_vista"] = {VEADO: {"1": {"dias": [401, 667], "0": [46, 54], "1": [31, 36]}, "2": {"dias": [767, 1062]}, "3": {"dias": [1128, 1460]},
                                             "4": {"dias": [1505, 1781]}, "5": {"dias": [1829, 2219]}}}
        self.salvar_pendente = False

    def json(self, nome, padrao=None):
        if nome == "jogo_dados.json":
            return {"itens": ITENS, "animais": ANIMAIS + [{"tag": t, "mapas": ["Colorado_BlockOut"]} for t in (VEADO, MULA, COELHO)]}
        return super().json(nome, padrao)

    def pop_aqui(self, nivel=None):
        return self.pop

    def calibrar_regua(self):
        earl_acoes.earl_animais.populacao.calibrar(earl_acoes.earl_animais.para_regua(self.dados))


ea = earl_acoes.earl_animais
SIM = {20: {"x": 150000, "y": 0}, 21: {"x": 90000, "y": 0}}
_vivos = painel._vivos_tocaia
painel._vivos_tocaia = lambda c: list(c.animais) + ([{"id": i, "especie": VEADO, "sexo": 0, "fonte": "simulacao", **p} for i, p in SIM.items()]
                                                    if isinstance(c, AppBichos) else [])
k = AppBichos()
k.calibrar_regua()
fx = ea.faixas_texto(k, VEADO, 2000)
confere(list(fx)[-5:] == ["Jovem", "Adulto jovem", "Adulto", "Adulto maduro", "Veterano"] and fx["Jovem"].endswith("a 2 anos; macho 46 a 54 kg; fêmea 31 a 36 kg")
        and fx["Adulto jovem"].startswith("2 a 3 anos") and fx["Veterano"].startswith("5 anos ou mais"), f"faixas de idade da espécie, com anos e peso ({fx})")
confere("ainda não viu" in str(ea.faixas_texto(k, COELHO, None) or "ainda não viu"), "espécie pouco vista: não inventa faixa")
dentro = [(d, [x[0] for x in ea.populacao.faixas(VEADO, 2000) if x[1] <= d][-1]) for d in (500, 767, 1062, 1128, 1460, 1505, 1829)]
confere(all(ea.populacao.classe_idx(d, VEADO, 2000) == q for d, q in dentro), f"a tabela de faixas e a classe do app concordam ({dentro})")
v = AppBichos()
v.dados["idade_vista"] = {}
ea.aprender_idades(v)
iv = v.dados["idade_vista"][VEADO]
confere(iv["2"] == {"dias": [797, 900], "0": [80, 91]} and iv["1"]["1"] == [33, 33] and v.salvar_pendente, f"aprende dias e peso de cada faixa com os animais perto ({iv})")
v.animais = [bicho(50, VEADO, 0, 1, 850, 50, 10)]
v.__dict__["_idade_vista_em"] = 0
ea.aprender_idades(v)
confere(v.dados["idade_vista"][VEADO]["1"]["dias"] == [500, 500], "um dia que contradiz outra faixa não entra")
eu = k.estado["pos"]
p_ = ea.perto(k, eu)
confere(sum(1 for x in p_ if x["especie"] == nome_especie(COELHO)) == 3 and sum(1 for x in p_ if x["especie"] == nome_especie(VEADO)) == 5,
        "dados do Earl: coelho não toma o lugar do veado")
confere(next(x for x in p_ if x["id"] == "10") == {"id": "10", "especie": nome_especie(VEADO), "sexo": "macho", "idade": "Adulto jovem", "anos": 2.2, "peso_kg": 91,
        "genetica_pct": 90, "potencial_genetico_pct": 95, "distancia_m": 200, "direcao": "leste", "fazendo": "comendo", "fonte": "visto agora pelo jogo",
        "auge_da_genetica": "em 9 dias do jogo"},
        "dados do Earl: cada animal vai com id, idade, peso e genética")
k, r = dito("onde posso encontrar veado macho jovem?", "procurar_animal", app=k, especie="veado-de-cauda-branca", sexo="macho")
confere(r["ok"] and r["total"] == 2 and "900 metros" in r["falar"] and "aproximada" in r["falar"] and "46 a 54 quilos" in r["falar"],
        f"jovem é a faixa do jogo: não serve o adulto jovem de 91 kg que está perto ({r['falar']})")
k, r = dito("marca esse", "marcar_no_mapa", app=k)
confere(r["ok"] and k.pinos[-1][0] == 90000 and "jovem" in r["falar"], f"\"marca esse\": o pino vai no animal citado ({r['falar']})")
k, r = dito("marca o veado mais perto", "marcar_no_mapa", app=k, especie="veado-de-cauda-branca")
confere(k.pinos[-1][0] == 20000, "\"o mais perto\" não é o citado")
k = AppBichos()
k, r = dito("marca um veado macho jovem", "marcar_no_mapa", app=k, especie="veado-de-cauda-branca", sexo="macho")
confere(k.pinos[-1][0] == 90000, "28/12 17h21: pediu macho jovem, o pino não vai mais no macho mais perto")
k, r = dito("tem veado macho jovem com 70 quilos?", "procurar_animal", app=k, especie="veado-de-cauda-branca", sexo="macho", peso_min=70)
confere(not r["ok"] and "46 a 54 quilos" in r["falar"] and "animais" not in r, f"ninguém com esse peso: diz isso, não oferece outro ({r['falar']})")
n_ = len(k.pinos)
k, r = dito("marca um veado macho jovem com 70 quilos", "marcar_no_mapa", app=k, especie="veado-de-cauda-branca", sexo="macho", peso_min=70)
confere(not r["ok"] and len(k.pinos) == n_, "e também não põe o pino em outro")
k, r = dito("um veado de 118 quilos", "procurar_animal", app=k, especie="veado-de-cauda-branca", peso=118)
confere(r["ok"] and r["animais"][0]["id"] == "12", f"peso solto: o mais parecido ({r['falar']})")
k, r = dito("e fêmea, tem?", "procurar_animal", app=k, sexo="femea")
confere(r["ok"] and r["total"] == 2 and "250 metros" in r["falar"], f"sem dizer a espécie: vale a da conversa ({r['falar']})")
k, r = dito("onde tem veado?", "procurar_animal", app=k, especie="veado")
confere(r["ok"] and r["total"] == 5, f"\"veado\" numa pergunta vale para todos ({r['falar']})")
k, r = dito("qual o macho de melhor genética?", "procurar_animal", app=k, especie="veado-de-cauda-branca", sexo="macho", ordem="melhor genética")
confere(r["animais"][0]["id"] == "10", "o de melhor genética")
k, r = dito("adulto ou mais velho", "procurar_animal", app=k, especie="veado-de-cauda-branca", idade="adulto", ou_mais_velho=True)
confere({x["id"] for x in r["animais"]} == {"12", "14"}, "faixa pedida e as mais velhas")
k, r = dito("tem veado macho veterano?", "procurar_animal", app=k, especie="veado-de-cauda-branca", sexo="macho")
confere(not r["ok"] and "não sei onde está" in r["falar"], f"vivo no censo e sem posição: diz isso ({r['falar']})")
k.dados["abates"] = [{"id": 12, "especie": VEADO}]
_falso, painel._sem_abatidos = painel._sem_abatidos, _sem_abatidos_real
k, r = dito("veado macho adulto", "procurar_animal", app=k, especie="veado-de-cauda-branca", sexo="macho")
confere(not r["ok"], f"abatido não conta ({r['falar']})")
idf = earl_acoes.idade_da_fala
confere([idf(x) for x in ("machos jovens", "um adulto jovem", "adulto maduro", "veteranos", "jovem ou veterano", "o maior")]
        == ["jovem", "adulto jovem", "adulto maduro", "veterano", None, None], "a faixa de idade é entendida da fala")
painel._vivos_tocaia, painel._sem_abatidos = _vivos, _falso


# --- conexão ao vivo: a ordem vira ação, o resultado volta e o turno só fecha depois da fala
class Ws:
    def __init__(self):
        self.saiu = []

    def enviar(self, t, op=1):
        self.saiu.append(json.loads(t) if op == 1 else t)


def sessao(agir):
    lv = earl_live.EarlLive.__new__(earl_live.EarlLive)
    respostas = []
    lv.__dict__.update(log=lambda *a: None, alto=None, tocar_voz=False, ws=Ws(), vez=0, funcoes=earl_acoes.FUNCOES, ao_agir=agir, trocar=False,
                       ao_responder=lambda p, r, o: respostas.append((p, r, o)), ao_cortar=lambda o: None, _trava=threading.Lock())
    return lv, respostas


def lento(nome, args, vez, fala, sozinha):
    time.sleep(0.2)
    return {"ok": True, "falar": f"{nome} feito", "vez": vez}


lv, resp = sessao(lento)
t = lv._novo_turno("tecla")
t["pergunta"] = "tira o item do 3"
lv._conteudo({"generationComplete": True})
lv._agir({"functionCalls": [{"id": "c1", "name": "tirar_item", "args": {"espaco": 3}}]})
lv._conteudo({"turnComplete": True})
confere(t["origem"] == "tecla", "ao vivo: o turno não fecha enquanto a ação está sendo feita")
time.sleep(0.4)
fr = lv.ws.saiu[-1]["toolResponse"]["functionResponses"][0]
confere(fr["id"] == "c1" and fr["name"] == "tirar_item" and fr["response"]["ok"] is True and fr["response"]["vez"] == 1, "ao vivo: o resultado volta para o Gemini")
lv._conteudo({"outputTranscription": {"text": "Tirei."}, "turnComplete": True})
confere(resp == [("tira o item do 3", "Tirei.", "tecla")] and t["fez"] == ["tirar_item feito"], "ao vivo: depois da ação o Earl fala e o turno fecha")
feitas = []
lv, resp = sessao(lambda *a: feitas.append(a) or {"ok": True})
lv._novo_turno("aviso", "recado")
lv._agir({"functionCalls": [{"id": "c2", "name": "tirar_item", "args": {}}]})
time.sleep(0.2)
confere(not feitas and lv.ws.saiu[-1]["toolResponse"]["functionResponses"][0]["response"]["ok"] is False, "ao vivo: recado do app nunca vira ação")

# ---------------------------------------------------------------- 02/01/2027: conversa guardada vencida
def conversa_vencida():
    lv = earl_live.EarlLive("k", "s", lambda *a: None, log=lambda t: None, tocar=False)
    lv.handle, usados = "velha", []

    def conectar():
        usados.append(lv.handle)
        if lv.handle is None:
            lv.parar_ = True
        raise earl_live.Fechado("fechada pelo servidor (1008: BidiGenerateContent session expired)" if lv.handle else "fim do teste")

    lv._conectar = conectar
    t0 = time.time()
    lv._laco()
    return usados, time.time() - t0


_usados, _durou = conversa_vencida()
confere(_usados == ["velha", None] and _durou < 1, "Earl ao vivo: conversa guardada vencida começa outra na hora, em vez de tentar a mesma para sempre")

print("FALHAS:", len(falhas), falhas if falhas else "")
sys.exit(1 if falhas else 0)
