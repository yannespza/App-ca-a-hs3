"""Testes dos contratos do app (22/12/2026): área da ameaça dos contratos de predador e card de missão cumprida.
Sem servidor e sem jogo. uso: python tools/teste_contratos.py   (sai com código 1 se algo quebrar)"""
import os
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "bridge"))
import ameaca  # noqa: E402
import avulsas  # noqa: E402
import contrato_card  # noqa: E402
import missoes  # noqa: E402
import narrador  # noqa: E402
import relatos  # noqa: E402
import simulacao  # noqa: E402
from caminhos import WEB_DIR  # noqa: E402
from especies import arma_tipo_de, dentro, nome_grupo  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


LOBO, COIOTE = "Animals.Types.Wolf.Grey", "Animals.Types.Coyote"
KM = 100000                       # 1 km nas medidas do jogo
BICHOS = {}
simulacao.bichos = lambda c, validade=30: BICHOS


class App(ameaca.Ameacas, contrato_card.CardContrato):
    HIST_CARD_S, HIST_CARD_ALT = 15, 760

    def __init__(self):
        self.pasta = tempfile.mkdtemp(prefix="teste_contratos_")
        self.dados = {"missoes": [], "abates": []}
        self.cfg = {"pasta_mod": self.pasta, "gemini_chave": ""}
        self.estado = {"pos": {"x": 0, "y": 0, "z": -54563}}
        self.pop = {"animais": {}}
        self.avisos, self.tocou, self.pinos, self.na_tela, self.guardados = [], [], [], None, {}
        self.salvar_pendente = False

    def pop_aqui(self): return self.pop
    def pois(self): return [{"categoria": "lugar", "nome": "Fazenda", "descoberto": True, "x": 3 * KM, "y": 0},
                            {"categoria": "lugar", "nome": "Mina secreta", "descoberto": False, "x": 3 * KM, "y": 100}]
    def zonas_ro(self): return [{"x": 9 * KM, "y": 0, "grupo": "lobo", "especie": LOBO}]
    def altura_conhecida(self, x, y): return -54000
    def em_reserva(self): return True
    def reserva(self): return "Colorado"
    def avisar(self, texto, **k): self.avisos.append(texto)
    def _pino(self, *a): self.pinos.append(a)
    def caminho(self, n): return os.path.join(self.pasta, n)
    def narracao_guardada(self, falas): return self.guardados.get(falas[0][1])
    def _narra_na_tela(self): return self.na_tela
    def narracao_mod_avisa(self): return True
    def narracao_tocar(self, wavs, tempos, card=None, minimos=None): self.tocou.append((wavs, card, minimos))


def bicho(id_, esp, x, y=0, **info):
    BICHOS[id_] = {"x": x, "y": y}
    app.pop["animais"][id_] = {"especie": esp, "sexo": 0, "potencial": .5, **info}


app = App()
m = missoes.corredor(nome_grupo, 3)
m["reserva"] = "Colorado"
confere(ameaca.serve(m) and m["meta"] == 2, "ameaça: Limpeza de corredor é contrato de predador rondando")

# --- quem entra e quem fica fora
base = dict(m, cond={}, grupo="lobo")
confere(ameaca.serve(base) and not ameaca.serve(dict(base, grupo="cervo")), "ameaça: predador entra, cervo não")
confere(not any(ameaca.serve(x) for x in (dict(base, cond={"alvo_id": 1}), dict(base, estilo="atirador"), dict(base, especial="longe"),
        dict(base, cond={"marcar": True}), dict(base, tocaia_earl="predador"), dict(base, urgente=True))),
        "ameaça: animal marcado, desafio de tiro, censo e espreita ficam como eram")
confere(ameaca.serve(dict(base, cond={"cao_tipo": "Bayer"})), "ameaça: predador com o cão também vale só na área")
cen = [x for x in missoes.contratos_censo({"especies": [{"especie": LOBO, "grupo": "lobo", "especie_nome": "Lobo", "total": 20, "machos": 9, "femeas": 11},
       {"especie": "Animals.Types.Deer.Mule", "grupo": "cervo", "especie_nome": "Veado", "total": 60, "machos": 20, "femeas": 40}]})]
confere(any(ameaca.serve(x) and "Pressão" in x["titulo"] for x in cen), "ameaça: Pressão de predadores (censo) também")

# --- sem leitura ao vivo: zona da espécie; com leitura: onde eles estão, com bichos bastantes para a meta
app.dados["missoes"] = [m]
app.cuidar_ameacas()
confere(m["ameaca"]["estimada"] and m["ameaca"]["x"] == 9 * KM, "ameaça: sem leitura ao vivo usa a zona da espécie")
bicho("l1", LOBO, 1 * KM)                        # sozinho e perto
bicho("l2", LOBO, 3 * KM)
bicho("c1", COIOTE, 3 * KM)
app._ameaca_em = 0
app.cuidar_ameacas()
a = m["ameaca"]
confere(not a["estimada"] and abs(a["x"] - 3 * KM) < 100, "ameaça: com a leitura, vai para onde há predadores bastantes para a meta")
confere(a["lugar"] == "Fazenda" and "Fazenda" in m["local"]["nome"], "ameaça: diz o lugar, só se já descoberto")
confere(m["descricao"].count("área da ameaça") == 1 and m["local"]["raio_m"] == 800, "ameaça: texto e círculo no mapa, sem repetir ao mudar")

# --- a conta do abate
m["status"], m["aceita_em"] = "ativa", time.time() - 60


def abate(id_, x, **k):
    return {"tipo": "abate_confirmado", "id": id_, "grupo": "lobo", "especie": LOBO, "pos": {"x": x, "y": 0, "z": -54563}, **k}


confere(missoes.conta(m, abate("a", 3 * KM + 70000), dentro, arma_tipo_de), "ameaça: abate a 700 m do centro conta (a altitude do Colorado não atrapalha)")
confere(not missoes.conta(m, abate("b", 3 * KM + 95000), dentro, arma_tipo_de) and m["fora_area"]["m"] == 950, "ameaça: a 950 m não conta")
confere(missoes.conta(m, abate("b", 3 * KM + 95000, correu_m=200), dentro, arma_tipo_de), "ameaça: a 950 m conta se correu 200 m depois do tiro")
confere(not missoes.conta(m, dict(abate("c", 3 * KM), grupo="cervo"), dentro, arma_tipo_de), "ameaça: cervo dentro da área não conta")
app.cuidar_ameacas()
confere(len(app.avisos) == 1 and "950 m" in app.avisos[0] and "fora_area" not in m, "ameaça: abate fora da área avisa uma vez")
velho = dict(base, cond={"especie": LOBO})
confere(missoes.conta(velho, abate("d", 40 * KM), dentro, arma_tipo_de), "ameaça: contrato aceito antes desta versão segue a regra antiga")
cb = missoes.censo_bando({"especie": LOBO, "especie_nome": "Lobo", "x": 0, "y": 0})
confere(missoes.conta(cb, {"tipo": "marcado", "especie": LOBO, "pos": {"x": 30000, "y": 0, "z": -54563}}, dentro, arma_tipo_de),
        "censo de bando: marcação a 300 m conta no Colorado (antes a altitude impedia)")

# --- a ameaça foi embora: muda só depois de 10 min vazia, com aviso e pino
for i in ("l2", "c1"):
    BICHOS[i]["x"] = 12 * KM
app.dados["pino_app"] = {"missao": m["id"]}
app._ameaca_em = 0
app.cuidar_ameacas()
confere(m["ameaca"]["x"] == 3 * KM, "ameaça: vazia há pouco fica onde está")
m["ameaca"]["vazia_desde"] -= 700
app._ameaca_em = 0
app.cuidar_ameacas()
confere(m["ameaca"]["x"] == 12 * KM and len(app.pinos) == 1 and "mudou de lugar" in app.avisos[-1], "ameaça: vazia há 10 min muda, com aviso e pino")
BICHOS.clear()
nv = dict(missoes.corredor(nome_grupo, 0), reserva="Colorado")
app.zonas_ro = lambda: []
confere(ameaca.garantir(app, nv) is False, "ameaça: sem nenhuma leitura, o contrato não é aceito sem área")

# --- agradecimento
hank = {"quem": "Hank, apicultor do vale", "motivo": "x"}
lista = avulsas.moradores_de("Colorado")
item = {"id": "a", "morador": "Hank", "motivo": "O urso derrubou as colmeias dele de novo esta semana"}
confere(avulsas.conferir(dict(item, agradecimento="As abelhas estão em paz, obrigado"), {"a"}, lista)["obrigado"] == "As abelhas estão em paz, obrigado.",
        "agradecimento: o do morador vem com o pedido")
confere(all("obrigado" not in avulsas.conferir(dict(item, agradecimento=x), {"a"}, lista) for x in ("", "Te pago 500 amanhã cedo", "O Walter ia gostar disso", "x" * 200)),
        "agradecimento: com número, nome da história ou comprido demais sai, e o pedido fica")
confere(contrato_card.quem_agradece({"id": "1", "pedido": dict(hank, obrigado="Valeu.")})[0::2] == ("m:Hank", "Valeu."), "agradecimento: na voz do morador")
confere(contrato_card.quem_agradece({"id": "1", "pedido": hank})[2] in contrato_card.FRASES["morador"]
        and contrato_card.quem_agradece({"id": "1", "pedido": hank, "ameaca": a})[2] in contrato_card.FRASES["ameaca"], "agradecimento: frase pronta quando falta")
confere(contrato_card.quem_agradece({"id": "1"})[1] == "Velho Earl"
        and contrato_card.quem_agradece({"id": "1", "estilo": "acougueiro", "vendedor": "NPC.Vendor.Butcher"})[0] == "acougueiro", "agradecimento: sem morador, o Earl ou o agente")
moradores = {n for r in avulsas.MORADORES.values() for n, _ in r}
confere(moradores == set(avulsas.VOZ_MORADOR) and all("m:" + n in narrador.VOZES and "m:" + n in narrador.ESTILOS for n in moradores), "voz: todo morador tem a sua")
confere(all(len({avulsas.VOZ_MORADOR[n][0] for n, _ in r}) == len(r) for r in avulsas.MORADORES.values()), "voz: na mesma reserva nenhuma se repete")

# --- card e fila
desenhos = []
app.card_meio_imagens = lambda cards: [desenhos.append(t) or f"c{len(desenhos)}.png" for t, _ in cards]
pronto = os.path.join(app.pasta, "cards", "historia_pronto.txt")
os.makedirs(os.path.dirname(pronto))
app.dados["abates"] = [{"id": "z9", "especie": LOBO, "especie_nome": "Lobo-cinzento", "grupo": "lobo"}]
fim = dict(m, id="f1", status="paga", concluida_em=time.time(), contados=["abate_confirmado:z9"], enviado=1, creditos_pagos=1500, pedido=hank)
antigo = dict(fim, id="f0", concluida_em=time.time() - 9000)
app.dados["missoes"] = [antigo, fim]
app.cards_meio_por([("descoberta", {}), ("missao", {})], None, None)         # a história fechou no mesmo abate
app.cuidar_card_contrato()
app.cuidar_card_contrato()
confere(desenhos == ["descoberta", "missao", "contrato"], f"card: um por contrato, e o antigo não aparece ({desenhos})")
app.cards_meio_cuidar()
campos = open(pronto, encoding="utf-8").read().split("\t")
confere(campos[1::2] == ["c3.png", "c1.png", "c2.png"] and campos[2::2] == ["12", "15", "15"], f"card: contrato e depois a história, no mesmo envio ({campos})")
app.cards_meio_por([("contrato", {})], [b"voz"], [14], ordem=0, minimo=12)
app.cards_meio_cuidar()
confere(open(pronto, encoding="utf-8").read().split("\t") == campos, "card: o seguinte espera os da tela acabarem")
app.na_tela = (int(campos[0]), 2)
app.cards_meio_cuidar()
app._meio_atual["ultimo_em"] -= 20
app.cards_meio_cuidar()
confere("c4.png" in open(pronto, encoding="utf-8").read() and app.tocou and app.tocou[0][1:] == (int(campos[0]) + 1, [12]),
        "card: depois ele entra, com a voz ligada a ele e o mínimo de 12 s na tela")
d = app.contrato_card_dados(fim)
confere(d["especie_nome"] == "Lobo-cinzento" and d["creditos"] == 1500 and d["agente"] == "o guarda-florestal", "card: animal, dinheiro pago e reputação")
img = contrato_card.desenhar(d, WEB_DIR)
confere(img.size[0] > 900 and img.size[1] > 400, f"card: desenho {img.size}")
if len(sys.argv) > 1:
    img.save(sys.argv[1])
app.cfg["contrato_card_jogo"] = False
confere(app.contrato_card(fim) is False, "card: desligado nos Ajustes, não aparece")

# ------------------------------------------------------------------ 22/12 (revisão): falas sem "rapaz" e relatos sem ruído
import ast  # noqa: E402
import re  # noqa: E402

confere(missoes.sem_rapaz("Rapaz, achamos um(a) coelho morto(a).") == "Achamos um(a) coelho morto(a).", "fala: não começa com Rapaz")
confere(missoes.sem_rapaz("Essa é das grandes, rapaz. Tenho clientes.") == "Essa é das grandes. Tenho clientes.", "fala: sem rapaz no meio")
confere(missoes.sem_rapaz("Escuta aqui, garoto. O pessoal apostou.") == "Escuta aqui. O pessoal apostou.", "fala: sem garoto no meio")
confere(missoes.sem_rapaz("O rapaz do posto ligou.") == "O rapaz do posto ligou.", "fala: a palavra dentro da frase, falando de outra pessoa, fica")
confere(missoes._base("t", "Rapaz, tem serviço.", "d", 1, 100)["fala"] == "Tem serviço.", "fala: todo contrato passa pela limpeza")
arv = ast.parse(open(os.path.join(RAIZ, "bridge", "missoes.py"), encoding="utf-8").read())
fora = [n for n in arv.body if not (isinstance(n, ast.FunctionDef) and n.name == "sem_rapaz")]
textos = [c.value for n in fora for c in ast.walk(n) if isinstance(c, ast.Constant) and isinstance(c.value, str)]
confere(not [t for t in textos if re.search(r"(^|[,.!?]\s*)(rapaz|garoto)\s*[,.!?]", t, re.I)], "fala: nenhuma frase pronta chama o jogador de rapaz ou garoto")

linhas = ["2026-12-21 09:25:04 Falha no hook do chamado: ...Scripts\\main.lua:2459: Was unable to register a hook",
          "stack traceback:", "\t[C]: in function 'RegisterHook'", "\t...Scripts\\main.lua:2459: in function <...main.lua:2458>",
          "2026-12-21 10:02:11 script roupa_pintar.lua: ok 3 materiais", "2026-12-21 10:05:00 script sonda.lua: erro attempt to index nil"]
viram = [x for x in linhas if relatos._ERRO_MOD.search(x) and not relatos._SEM_RELATO.search(x)]
confere(viram == [linhas[0], linhas[5]], f"relatos: um por erro, sem as linhas da pilha nem a resposta boa das sondas ({len(viram)})")

# ------------------------------------------------------------------ 22/12 20h21: dois cães em campo (Labrador na frente)
import companion  # noqa: E402
import historia  # noqa: E402


class ComMunicao(companion.Companion):
    def __init__(self): pass                        # sem abrir arquivo nem servidor
    def catalogo(self): return [{"id": "D_Ammo_30_06_StoreItem", "compat": ["Inventory.Ammo.Bullet.30-06.Spr"]}]


def matou(cal, depois, troca=True, arma="ID_Beretta_BRX1_C"):
    c_ = ComMunicao()
    if troca:
        c_.municao_trocada({"arma": "DA_Beretta_BRX1_C_StoreItem", "municao": "D_Ammo_30_06_StoreItem", "ts": 1000})
    a_ = {"arma": arma, "calibre": cal}
    c_.municao_do_abate(a_, 1000 + depois)
    return (a_.get("municao_escolhida") or {}).get("calibre")


confere(matou("Inventory.Ammo.Bullet.300.Win", 52) == "Inventory.Ammo.Bullet.30-06.Spr", "munição: bala antiga logo depois da troca guarda a escolhida")
confere(not matou("Inventory.Ammo.Bullet.30-06.Spr", 52) and not matou("Inventory.Ammo.Bullet.300.Win", 52, troca=False)
        and not matou("Inventory.Ammo.Bullet.300.Win", 4000) and not matou("Inventory.Ammo.Bullet.300.Win", 52, arma="ID_Outra"),
        "munição: bala certa, sem troca, troca antiga ou outra arma não anotam nada")

BOB = {"nome": "Bob", "raca": "Companion.Type.Retriever.Labrador.Black"}
SNOOPY = {"nome": "Snoopy", "raca": "Companion.Type.Bayer.CoonHound.b"}


class ComCaes(companion.Companion):
    def __init__(self, estado, dados):              # sem abrir arquivo nem servidor
        self.estado, self.dados, self.salvar_pendente, self._snap = estado, dados, False, None

    def em_reserva(self): return True
    def reserva(self): return "Colorado"


def urso_com_cao(**k):
    return dict({"id": "u1", "titulo": "Com o cão: urso", "tipo": "combo", "origem": "local", "status": "ativa", "grupo": "urso", "meta": 1,
                 "progresso": 0, "contados": [], "criada": 900, "aceita_em": 1000, "reserva": "Colorado", "cond": {"cao_tipo": "Bayer"},
                 "ameaca": {"x": 0, "y": 0, "raio_m": 800}}, **k)


tiro = {"tipo": "abate_confirmado", "id": 7, "grupo": "urso", "pos": {"x": 50000, "y": 0, "z": 0}, "ts": 5000, "reserva": "Colorado_BlockOut"}
c = ComCaes({"cao": BOB, "caes": [BOB, SNOOPY]}, {})
junto = c.caes_no_abate()
confere([x["nome"] for x in junto["caes"]] == ["Bob", "Snoopy"], "cães: o abate guarda todos os que estão em campo")
c._cao_trabalhou = {"Snoopy": time.time() - 40, "Bob": time.time() - 300}
confere(c.caes_no_abate()["cao"]["nome"] == "Snoopy", "cães: na frente vai quem trabalhou por último")
c._cao_trabalhou = {"Snoopy": time.time() - 4000}
confere(c.caes_no_abate()["cao"]["nome"] == "Bob", "cães: trabalho antigo não muda a ordem")
confere(ComCaes({}, {}).caes_no_abate() == {}, "cães: sem cão em campo, nada é guardado")
confere(missoes.conta(urso_com_cao(), dict(tiro, **junto), companion.dentro, arma_tipo_de), "contrato com cão: vale com o Coonhound em segundo na lista")
so_bob = urso_com_cao()
confere(not missoes.conta(so_bob, dict(tiro, cao=BOB, caes=[BOB]), companion.dentro, arma_tipo_de), "contrato com cão: só o Labrador não vale")
app = App()
app.dados["missoes"] = [so_bob]
app._ameaca_em = time.time()
app.cuidar_ameacas()
confere(len(app.avisos) == 1 and "Coonhound" in app.avisos[0] and "Bob" in app.avisos[0] and "sem_cao" not in so_bob, "contrato com cão: avisa por que não contou")
res = historia._resumo_abate(dict(tiro, **junto))
confere("Bayer" in res["cao_tipos"], "história: o resumo do abate leva todos os tipos de cão")


def recupera(fichas, ab=None, **k):
    m_ = urso_com_cao(ameaca={"x": 90 * KM, "y": 0, "raio_m": 800}, **k)          # a área já mudou de lugar
    a_ = dict(tiro, tipo="abate", cao=BOB, **(ab or {}))
    c_ = ComCaes({"caes": [BOB]}, {"missoes": [m_], "abates": [a_], "caes_ficha": fichas})
    c_.recontar_com_cao()
    return m_, a_


m_, a_ = recupera({"Snoopy": {"raca": SNOOPY["raca"], "desde": 4950}})
confere(m_["status"] == "concluida" and m_["progresso"] == 1 and a_["cao"]["nome"] == "Snoopy" and len(a_["caes"]) == 2, "recuperar: abate de antes da correção fecha o contrato")
confere(recupera({"Snoopy": {"raca": SNOOPY["raca"], "desde": 5100}})[0]["status"] == "ativa", "recuperar: cão que só apareceu depois do tiro não vale")
confere(recupera({"Snoopy": {"raca": SNOOPY["raca"], "desde": 100}})[0]["status"] == "ativa", "recuperar: cão visto muito antes não prova que estava junto")
confere(recupera({"Snoopy": {"raca": SNOOPY["raca"], "desde": 4950}}, {"caes": [BOB]})[0]["status"] == "ativa", "recuperar: abate já lido com todos os cães não é refeito")
confere(recupera({"Snoopy": {"raca": SNOOPY["raca"], "desde": 4950}}, aceita_em=6000)[0]["status"] == "ativa", "recuperar: abate de antes de aceitar não vale")

# ---- 30/12 16h03 (dono: "Crie algumas missões do Earl com comedouros tbm")
import comedouros  # noqa: E402
import random  # noqa: E402
from especies import grupo_de  # noqa: E402

GR = ["cervo", "alce", "porco", "antilope", "antilocapra", "carneiro", "felino", "coiote", "raposa", "urso", "lobo", "pato", "coelho"]
CAPC = {"grupos": {g: {"armas": ["rifle"], "atrair": True} for g in GR}}


def com(tipo, grupos=GR, nv=2):
    m = missoes.contrato_comedouro(grupos, nome_grupo, nv, CAPC, tipo)
    return dict(m, status="ativa") if m else None


def vale(m, **ev):
    return missoes.conta(m, dict({"tipo": "abate_confirmado", "id": random.random(), "tiros": 1, "distancia_m": 200, "estado_animal": 2, "orgaos": [1], "correu_m": 0}, **ev),
                         dentro, arma_tipo_de)


ch = {t: [com(t) for _ in range(40)] for t in missoes.COMEDOURO_TIPOS}
confere(all(m and missoes.COMEDOURO_M == 80 and "80 m" in m["descricao"] and "F3" in m["descricao"] and m["creditos"] >= 500 and len(m["titulo"]) < 50
            for l in ch.values() for m in l), "comedouro: os 8 tipos saem, dizem a distância, a tecla e pagam")
confere(all(not m["fala"].lower().startswith("rapaz") for l in ch.values() for m in l), "comedouro: o Earl não começa com Rapaz")
confere(not any(p in (m["fala"] + m["descricao"]).lower() for l in ch.values() for m in l for p in ("conduz", "controla", "guiad", "trote", "bando mais")), "comedouro: o texto não conta como o app traz os animais")
confere(com("espera", ["pato", "coelho"]) is None, "comedouro: sem bicho que venha a comedouro, não sai contrato")
confere(all(m["grupo"] in missoes.PREDADORES and "17h" in m["descricao"] for m in ch["tarde"]), "comedouro: o do fim da tarde é de predador")
confere(all(set(c.split(".")[-1] for c in [k]) and v for k, v in missoes.COMEDOURO_GRUPOS.items()) and set(missoes.COMEDOURO_GRUPOS) == set(comedouros.Comedouros.MODELOS)
        and all(missoes.COMEDOURO_NOME[k] == v[2] for k, v in comedouros.Comedouros.MODELOS.items()), "comedouro: os modelos e nomes são os mesmos da tela da F3")
lua_ = open(os.path.join(RAIZ, "mod", "HS3Discovery", "Scripts", "comedouro.lua"), encoding="utf-8").read()
for modelo, tags in __import__("re").findall(r"^    (\w+) = \{ (\"Animals\.Types[^}]*) \}", lua_, 8):
    tags = [t.strip().strip('"') for t in tags.split(",")]
    confere({missoes.modelo_do_grupo(grupo_de(t)[0]) for t in tags if grupo_de(t)[0] != "outro"} == {modelo}, f"comedouro: quem o mod chama no modelo {modelo} é quem o contrato pede")

m = dict(com("espera", ["porco"]), meta=1)
P = [{"modelo": "porco", "m": 40}]
confere(vale(m, grupo="porco", comedouros=P), "comedouro: abate a 40 m conta")
confere(not vale(m, grupo="porco", comedouros=[]) and m["sem_comedouro"]["m"] is None, "comedouro: sem comedouro por perto não conta, e o motivo fica anotado")
confere(not vale(m, grupo="porco", comedouros=[{"modelo": "porco", "m": 140}]) and m["sem_comedouro"]["m"] == 140, "comedouro: a 140 m não conta")
confere(vale(m, grupo="porco", comedouros=[{"modelo": "porco", "m": 140}], correu_m=90), "comedouro: ferido que correu 90 m conta")
confere(not vale(m, grupo="porco", comedouros=[{"modelo": "milho", "m": 10}]), "comedouro: do modelo errado não conta")
m.pop("sem_comedouro", None)
confere(not vale(m, grupo="cervo", comedouros=P) and "sem_comedouro" not in m, "comedouro: outra espécie não conta nem gera aviso")
m = com("longe", ["cervo"])
confere(not vale(m, grupo="cervo", comedouros=[{"modelo": "milho", "m": 5}], distancia_m=60) and vale(m, grupo="cervo", comedouros=[{"modelo": "milho", "m": 5}], distancia_m=210), "comedouro: o de longe exige a distância")
m = com("tarde", ["coiote"])
F = [{"modelo": "felino", "m": 12}]
confere(not vale(m, grupo="coiote", comedouros=F, hora_jogo=11) and vale(m, grupo="coiote", comedouros=F, hora_jogo=18.5), "comedouro: o do fim da tarde exige a hora")
m = com("dois")
confere(vale(m, grupo="porco", comedouros=P) and not vale(m, grupo="porco", comedouros=P) and vale(m, grupo="cervo", comedouros=[{"modelo": "milho", "m": 8}]), "comedouro: Dois pratos pede dois modelos diferentes")
m = com("contagem", ["porco"])
confere(missoes.conta(m, {"tipo": "marcado", "id": 1, "grupo": "porco", "comedouros": P}, dentro, arma_tipo_de)
        and not missoes.conta(m, {"tipo": "marcado", "id": 2, "grupo": "porco", "comedouros": []}, dentro, arma_tipo_de)
        and not vale(m, grupo="porco", comedouros=P), "comedouro: a contagem é no binóculo, junto do comedouro, sem abater")
confere(not any(ameaca.serve(dict(x, origem="local")) for l in ch.values() for x in l), "comedouro: contrato não ganha área de ameaça")

c = App()
c.dados["missoes"] = [dict(com("espera", ["porco"]), titulo="Mesa posta: javali", sem_comedouro={"id": 1, "m": 140, "modelo": "porco", "repetido": False})]
c.cuidar_ameacas()
confere(c.avisos and "140 m" in c.avisos[0] and "80 m" in c.avisos[0], "comedouro: o app diz por que o abate não contou")


class Com(comedouros.Comedouros):
    def __init__(self): self.dados = {"comedouros": {"Texas": [{"id": "a", "x": 0, "y": 0, "modelo": "porco"}, {"id": "b", "x": 20000, "y": 0},
                                                              {"id": "c", "x": 100, "y": 0, "pendente": "c"}, {"id": "d", "x": 100, "y": 0, "falhou": True}]}}
    def reserva(self): return "Texas"


confere(Com().comedouros_perto({"x": 3000, "y": 4000}) == [{"modelo": "porco", "m": 50}, {"modelo": "milho", "m": 175}] and Com().comedouros_perto(None) == [],
        "comedouro: distância até cada um montado e pago")

# 30/12 18h36 (dono: felino com luneta a mais de 200 m; sem luneta só para animais maiores)
random.seed(7)
ruins, abertas, felino = [], 0, set()
nome_ = str.capitalize
for n_ in range(4000):
    for g_ in ("felino", "coiote", "raposa", "coelho", "cervo", "antilope"):
        cap_ = {"grupos": {g_: {"armas": ["rifle"]}}, "nivel": n_ % 6}
        for m_ in (missoes.estilo_agente([g_], nome_, cap_, "atirador"), missoes.especial([g_], nome_, cap_)):
            c_ = (m_ or {}).get("cond") or {}
            if c_.get("sem_luneta"):
                abertas += 1
                if g_ not in ("cervo", "antilope"):
                    ruins.append(m_["descricao"])
            if g_ == "felino" and c_.get("dist_min"):
                felino.add(c_["dist_min"])
            if g_ == "coelho" and (c_.get("dist_min") or 0) > 80:
                ruins.append(m_["descricao"])
confere(not ruins and abertas > 0, f"sem luneta: só animais médios e grandes; coelho nunca a mais de 80 m {ruins[:1]}")
confere(felino == {200, 220, 250}, f"felino a distância: de 200 a 250 m {sorted(felino)}")
velha = {"grupo": "felino", "status": "ativa", "progresso": 1, "dist_min": 60, "cond": {"sem_luneta": True, "dist_min": 60},
         "descricao": "Abata e recolha 2 felinos, com rifle de mira aberta (sem luneta), a 60 m ou mais."}
confere(missoes.limitar_sem_luneta(velha) and velha["cond"] == {"dist_min": 200} and velha["dist_min"] == 200 and velha["progresso"] == 1
        and velha["descricao"] == "Abata e recolha 2 felinos, a 200 m ou mais (pode usar luneta)." and not missoes.limitar_sem_luneta(velha),
        "a missão já aceita muda uma vez, sem perder o que já foi feito: " + velha["descricao"])
trad = {"grupo": "coiote", "especial": "mira", "cond": {"sem_luneta": True}, "descricao": "Abata 1 coiote com rifle ou espingarda sem luneta (mira aberta)."}
confere(missoes.limitar_sem_luneta(trad) and trad["descricao"] == "Abata 1 coiote, a 200 m ou mais (pode usar luneta).", "a 'Caça tradicional' de coiote também: " + trad["descricao"])
confere(not missoes.limitar_sem_luneta({"grupo": "cervo", "cond": {"sem_luneta": True, "dist_min": 250}}), "cervo sem luneta fica como está")

print("FALHAS:", len(falhas))
sys.exit(1 if falhas else 0)
