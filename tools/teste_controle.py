"""Manejo › Controle populacional (30/12/2026): cada animal em um lugar só, e nada do que o app manda abater pode dar multa.

uso: python tools/teste_controle.py        (sai com código 1 se algo quebrar)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bridge"))
import censo  # noqa: E402
import controle  # noqa: E402
import populacao  # noqa: E402
from especies import nome_especie  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


T = "Animal.Type.Deer.WhiteTail"
_id = [100]


def bicho(sexo, pot, bando=1, idade=2000, **k):
    _id[0] += 1
    return dict({"id": _id[0], "especie": T, "sexo": sexo, "potencial": pot, "bando": bando, "idade_dias": idade, "vida_max": 5000}, **k)


def rebanho(femeas=30):
    b = [bicho(0, 0.2), bicho(0, 0.5), bicho(0, 0.9), bicho(0, 0.4, bando=2), bicho(0, 0.7, bando=2)]
    b += [bicho(0, 0.3, bando=3, lendario="Albino"), bicho(0, 0.6, bando=4, idade=200), bicho(1, 0.8, bando=5, idade=3000)]
    return b + [bicho(1, 0.1 + i / 100, bando=1 + i % 2) for i in range(femeas)]


def dividir(b, alvo, cota=3, feitos=0, fechada=False):
    pop = {"animais": {a["id"]: a for a in b}, "mtime": 1}
    pl = {e["especie"]: dict(e, _maior=populacao._maiores(pop).get(e["especie"])) for e in censo.plano(pop, nome_especie)}
    e = controle.especie(T, b, pl.get(T), alvo, cota, feitos, fechada, bool(censo.infracao(pop, {"sexo": 1, "especie": T}, None)))
    confere(len(e["deve"]) + len(e["pode"]) + e["preservar"] == len(b) == e["total"], f"soma fecha ({e['situacao']}, cota {cota}, feitos {feitos})")
    sem_multa = all(not censo.infracao(pop, {"id": str(f["id"]), "especie": T, "potencial": f["pot"], "sexo": f["sexo"]},
                                       populacao.etiqueta(pop, str(f["id"]), f["pot"], T)) for f in e["deve"] + e["pode"])
    confere(sem_multa, "nenhum da lista dá multa")
    return e


b = rebanho()
piores, melhores = {b[0]["id"], b[3]["id"]}, {b[2]["id"], b[4]["id"]}
e = dividir(b, len(b))
confere(e["situacao"] == "normal" and {f["id"] for f in e["deve"]} == piores, "normal: deve = o pior macho de cada bando")
confere(len(e["pode"]) == 3, "normal: pode = o que resta da cota")
confere(melhores <= {f["id"] for f in e["melhores"]}, "os melhores machos aparecem em preservar")
fora = {f["id"] for f in e["deve"] + e["pode"]}
confere(b[5]["id"] not in fora and b[6]["id"] not in fora, "pelagem rara e jovem ficam")
e = dividir(b, len(b), feitos=3)
confere(not e["pode"] and len(e["deve"]) == 2, "cota usada: só os que devem sair")
e = dividir(b, len(b) - 10)
confere(e["situacao"] == "acima" and len(e["deve"]) == 10, "acima do normal: o que sobra entra em deve")
e = dividir(b, len(b) + 20)
confere(e["situacao"] == "abaixo" and not e["deve"] and {f["id"] for f in e["pode"]} == piores, "abaixo do normal: nada obrigatório, só os piores machos podem")
e = dividir(b, len(b), fechada=True)
confere(e["situacao"] == "fechada" and e["preservar"] == len(b), "espécie fechada: preserva todos")
p = [bicho(0, 0.3 + i / 10, bando=i) for i in range(5)] + [bicho(1, 0.5, bando=9) for _ in range(3)]
e = dividir(p, None, cota=2)
confere(all(f["sexo"] == 0 for f in e["deve"] + e["pode"]), "poucas fêmeas: nenhuma fêmea sai")
confere(p[4]["id"] in {f["id"] for f in e["melhores"]}, "solitários: o melhor macho da reserva fica")
confere(controle.normal({"fotos": [{"especies": {T: [n]}} for n in (10, 12, 50)]}, T) is None, "poucas contagens: ainda sem normal")
confere(controle.normal({"fotos": [{"especies": {T: [n]}} for n in (10, 12, 11, 12, 50)]}, T) == 12, "normal = o meio das contagens")
confere(controle.do_plano({"nota_manejo": {"motivos": ["+3 era o pior macho do bando"]}}) and not controle.do_plano({}), "abate do plano não gasta a cota")


class App(controle.Controle):                       # só o que o controle usa do app
    def __init__(self, bichos, abates=(), missoes=(), cota=None):
        self.pop = {"animais": {a["id"]: a for a in bichos}, "mtime": 1}
        self.populacao = {"R": self.pop}
        self.cfg = {}
        self.dados = {"dia_jogo": 5, "abates": list(abates), "missoes": list(missoes), "censo": {"R": {"fotos": []}},
                      "ano_manejo": {"R": {"numero": 1, "inicio": 1, "fim": 30, "censo_ini": {T: cota or [38, 10, 20]}}}}

    def nivel(self):
        return "R"

    def pop_aqui(self, nv=None):
        return self.pop

    def calibrar_regua(self):
        pass


def ab(n, **k):
    return [dict({"id": f"m{i}", "reserva": "R", "especie": T, "dia_jogo": 5}, **k) for i in range(n)]


femea = b[-1]["id"]                                 # cota: 15% de 10 machos + 5% de 20 fêmeas = 2
confere(App(b, ab(1)).multa_cota(femea, T) is None, "cota com folga: sem multa")
confere([App(b, ab(n)).multa_cota(femea, T)["valor"] for n in (2, 3, 4, 9)] == [1000, 2000, 3000, 3000], "acima da cota: $1.000, $2.000, $3.000 e fica em $3.000")
confere(App(b, ab(9)).multa_cota(b[0]["id"], T) is None, "pior macho do bando: sem multa da cota")
confere(App(b, ab(9)).multa_cota(b[2]["id"], T)["valor"] == 3000, "melhor macho acima da cota: vale a multa maior")
confere(App(b, ab(9, do_plano=True)).multa_cota(femea, T) is None, "abates do plano não gastam a cota")
ctr = {"status": "ativa", "cond": {"especie": T}}
confere(App(b, ab(9), [ctr]).multa_cota(femea, T) is None, "contrato aceito da espécie: sem multa da cota")
confere(App(b, ab(9), [dict(ctr, status="oferta")]).multa_cota(femea, T) is not None, "contrato só oferecido não livra")
confere(App(b, ab(9), [{"status": "ativa", "cond": {"alvo_id": 1, "especie": T}}]).multa_cota(femea, T) is not None, "contrato de outro animal não livra")
confere(App(b, ab(9), [{"status": "ativa", "cond": {"sem_abate": T, "especie": T}}]).multa_cota(femea, T) is not None, "contrato de não abater não livra")
confere(App(b, ab(9)).multa_cota(1, "Animal.Type.Bird.Duck") is None, "espécie sem censo: sem multa da cota")
x = App(b, ab(9))
x.no_plano(b[0]["id"])
x.pop = {"animais": {a["id"]: a for a in b[1:]}, "mtime": 2}
confere(x.multa_cota(b[0]["id"], T) is None, "o save já tirou o pior macho abatido: continua sem multa")
print("falhas:", falhas or "nenhuma")
sys.exit(1 if falhas else 0)
