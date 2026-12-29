"""Testes do progresso do caçador (bridge/progresso.py e o que ele liga no app), 09/12:
nota de ética, diário, estatísticas por arma, recordes, regras dos desafios, missão com cão, modo imersão e o
aceite do placar (nada vai para a nuvem sem ele). Não fala com o servidor: o envio é trocado por um falso.
python tools/teste_progresso.py"""
import os
import random
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import missoes  # noqa: E402
import progresso  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


ESP = "Animals.Types.Deer.WhiteTail.Colorado"
LIC = {"caca": [{"item": "License", "pts": 25}]}
SEM_LIC = {"caca": [{"item": "License", "pts": 0}]}


def abate(**kw):
    a = {"tipo": "abate", "especie": ESP, "especie_nome": "Veado-de-cauda-branca", "grupo": "cervo", "tiros": 1, "vital": True,
         "segundos_ate_morte": 5, "calibre_compativel": True, "pontuacao": LIC, "distancia_m": 150.0, "pontos_trofeu": 200.0,
         "peso_kg": 80.0, "arma": "ID_R1", "arma_nome": "Rifle 1", "ts": time.time(), "sexo_nome": "Macho", "hora_jogo": 7.2,
         "reserva": "Colorado_BlockOut", "orgaos_nome": ["Coração"], "id": random.randint(1, 10 ** 9)}
    a.update(kw)
    return a


# ---- nota de ética
confere(progresso.etica([]) is None, "ética: sem abate, sem nota")
e = progresso.etica([abate()])
confere(e["nota"] == 100 and e["limpa"], "ética: um tiro no coração, com licença e calibre certo = 100, limpa")
e = progresso.etica([abate(tiros=3, vital=False, pontuacao=SEM_LIC)], feridos_vivos=1)
confere(e["nota"] == 100 - 10 - 10 - 15 - 15 and not e["limpa"], f"ética: 3 tiros, fora do vital, sem licença e 1 ferido = 50 ({e['nota']})")
confere(progresso.etica([abate(multa_fiscal={"valor": 500})])["nota"] == 80, "ética: multa do fiscal tira 20")

# ---- diário
t = progresso.diario({"minutos": 42, "creditos": 1500}, [abate(), abate(pontos_trofeu=230.5, medalha_nivel=4)], "Colorado",
                     {"nota": 100, "limpa": True}, ["maior veado-de-cauda-branca"])
confere("42 minutos no Colorado" in t and "ao amanhecer" in t and "Abati um veado-de-cauda-branca macho a 150 m" in t,
        "diário: duração, reserva, período e o abate")
confere("230,5 pontos (platina)" in t and "Recorde novo" in t and "Caçada limpa" in t and "+$1.500" in t,
        "diário: melhor troféu com a medalha, recorde, caçada limpa e saldo")
confere("voltei sem atirar" in progresso.diario({"minutos": 20}, [], None), "diário: caçada sem tiro")

# ---- estatísticas por arma
ab = [abate(arma="ID_A", arma_nome="A", distancia_m=100 + i, vital=i % 2 == 0) for i in range(6)] + \
     [abate(arma="ID_B", arma_nome="B", distancia_m=300, tiros=2) for _ in range(5)]
ar = {x["arma"]: x for x in progresso.armas(ab)}
confere(ar["A"]["abates"] == 6 and ar["A"]["dist_max"] == 105 and ar["A"]["vital_pct"] == 50, "armas: abates, mais longo e % vital")
confere(ar["B"]["um_tiro_pct"] == 0 and ar["B"].get("confianca") and not ar["A"].get("confianca"),
        "armas: arma de confiança = a que mais acerta órgão vital (5+ abates)")

# ---- desafios: regras do jogo
regra = {"especie": ESP, "metrica": "pontos"}
confere(progresso.valor_desafio(abate(), regra) == 200.0, "desafio: vale o troféu do abate certo")
confere(progresso.valor_desafio(abate(pontuacao=SEM_LIC), regra) is None, "desafio: sem licença não vale")
confere(progresso.valor_desafio(abate(calibre_compativel=False), regra) is None, "desafio: calibre fora do indicado não vale")
confere(progresso.valor_desafio(abate(multa_fiscal={"valor": 1}), regra) is None, "desafio: multa do fiscal não vale")
confere(progresso.valor_desafio(abate(especie="Animals.Types.Elk"), regra) is None, "desafio: outra espécie não vale")
confere(progresso.valor_desafio(abate(sexo_nome="Fêmea"), dict(regra, sexo="macho")) is None, "desafio: sexo pedido")
confere(progresso.valor_desafio(abate(reserva="Texas_a"), dict(regra, reserva="Colorado_BlockOut")) is None, "desafio: reserva pedida")
confere(progresso.valor_desafio(abate(), dict(regra, metrica="distancia")) == 150.0, "desafio: distância do tiro")

# ---- missão com cão (rara, só com o cão do tipo certo)
random.seed(4)
m = missoes.missao_cao(["pato", "cervo"], lambda g: {"pato": "Pato", "cervo": "Veado"}[g], ["Retriever"])
confere(m and m["cond"]["cao_tipo"] == "Retriever" and m["grupo"] == "pato" and "Labrador" in m["descricao"],
        "missão com cão: Labrador só com ave")
confere(missoes.missao_cao(["cervo"], lambda g: "Veado", ["Retriever"]) is None, "missão com cão: sem ave na reserva, sem missão de Labrador")
ev = {"tipo": "abate_confirmado", "grupo": "pato", "cao": {"nome": "Bob", "raca": "Companion.Type.Retriever.Labrador.Black"}}
confere(missoes.conta(m, dict(ev), lambda *a: True, lambda a: None), "missão com cão: conta com o Labrador junto")
confere(not missoes.conta(m, dict(ev, cao=None), lambda *a: True, lambda a: None), "missão com cão: sem o cão não conta")
confere(not missoes.conta(m, dict(ev, cao={"raca": "Companion.Type.Bayer.CoonHound"}), lambda *a: True, lambda a: None),
        "missão com cão: com outro tipo de cão não conta")
n_cao = 0
for i in range(400):
    random.seed(1000 + i)
    for mm in missoes.gerar({"missoes": []}, [], lambda g: g.capitalize(), ["pato", "cervo"],
                            {"grupos": {"pato": {"armas": ["espingarda"], "atrair": True}, "cervo": {"armas": ["rifle"], "atrair": True}},
                             "caes_tipos": ["Retriever"]}):
        n_cao += 1 if mm.get("com_cao") else 0
confere(0 < n_cao < 40, f"missão com cão: rara ({n_cao} em 400 ofertas)")


# ---- recordes e placar (com uma classe falsa no lugar do app)
class Falso(progresso.Progresso):
    nome_da_arma = staticmethod(lambda nome: nome)
    VERSAO_APP = "teste"

    def __init__(self):
        self.cfg, self.dados, self.estado, self.avisos, self.salvar_pendente = {}, {"abates": [], "missoes": []}, {}, [], False

    def avisar(self, texto, **kw):
        self.avisos.append((texto, kw))

    def medalhas_especie(self, esp, sexo=0):
        return (211, 251, 276)

    def caes_em_campo(self):
        return getattr(self, "_caes", [])

    def _salvar_cfg(self):
        pass

    def _pontos_save(self):
        return getattr(self, "_ps", {})


f = Falso()
f.dados_especie_jogo = lambda esp: {"medalhas": {"Bronze": 88, "Silver": 158, "Gold": 211, "Platinum": 251}}
confere([f.nivel_medalha({"especie": ESP, "pontos_trofeu": p_}) for p_ in (50, 100, 170, 220, 260)] == [None, 1, 2, 3, 4],
        "medalha pelos pontos e a tabela da espécie (bronze a platina)")
a1 = abate(pontos_trofeu=200, peso_kg=80, distancia_m=150)
f.dados["abates"].append(a1)
f.progresso_abate(a1)
confere(not f.avisos, "recorde: o primeiro abate da espécie não é recorde")
a2 = abate(pontos_trofeu=255, peso_kg=90, distancia_m=210)
f.dados["abates"].append(a2)
f.progresso_abate(a2)
txt = f.avisos[-1][0] if f.avisos else ""
confere("maior veado-de-cauda-branca no Colorado em troféu" in txt and "mais pesado" in txt and "primeira platina" in txt
        and "tiro mais longo com o Rifle 1" in txt, "recorde: troféu, peso, primeira platina e tiro mais longo")
confere(f.avisos and f.avisos[-1][1].get("card") is False and not f.avisos[-1][1].get("falar"), "recorde: aviso só em texto (sem card, sem voz)")
rp = {r["especie"]: r for r in f.recordes_pessoais()}["Veado-de-cauda-branca"]
confere(rp["pontos"] == 255 and rp["medalha"] == "platina" and rp["peso"] == 90 and rp["platina_ts"], "recordes pessoais da espécie")

# ficha do cão: conta quando ENTRA no estado de trabalho
f._caes = [{"id": "b", "nome": "Bob", "estado": 3, "raca": "Companion.Type.Retriever.Labrador.Black"}]
f.contar_caes()
f._caes[0]["estado"] = 5
f.contar_caes()
f.contar_caes()                       # continua buscando: não conta de novo
f._caes[0]["estado"] = 3
f.contar_caes()
f._caes[0]["estado"] = 5
f.contar_caes()
confere(f.dados["caes_ficha"]["Bob"]["buscas"] == 2, "ficha do cão: 2 buscas (conta ao começar cada uma)")
confere(any("Bob: 1 busca" in t for t, _k in f.avisos), "ficha do cão: conquista da 1ª busca (só texto)")
f.dados["abates"][-1]["cao"] = {"nome": "Bob", "raca": "Companion.Type.Retriever.Labrador.Black"}
fc = f.fichas_caes()[0]
confere(fc["nome"] == "Bob" and fc["contadores"]["buscas"] == 2 and fc["contadores"]["abates"] == 1 and fc["agora"],
        "ficha do cão: contadores e abates junto")

# placar: sem aceite, nada vai para a nuvem
enviados = []
progresso.relatos._post = lambda caminho, corpo, **k: enviados.append(caminho) or "ok"
f.placar_enviar(forcar=True)
confere(not enviados, "placar: sem aceite, nada é enviado")
confere(f.placar()["ativo"] is False, "placar: sem aceite, a aba pede o aceite")
confere(not f.placar_aceitar("Yannes", False)["ok"], "placar: sem marcar o aceite não entra")
confere(not f.placar_aceitar("Y", True)["ok"], "placar: apelido curto demais")
r = f.placar_aceitar("Yannes", True)
time.sleep(0.3)
confere(r["ok"] and f.placar_ativo() and "/rpc/hs3_placar_enviar" in enviados, "placar: com o aceite, os números vão")
mes, geral, mensal = f.numeros_placar()
confere(geral["platinas"] == 1 and geral["pontos"] == 8 + 2 + 2 and geral["maior"]["pontos"] == 255,
        f"placar: pontos = platina 8 + prata 2 + 2 abates limpos ({geral['pontos']})")
f.dados["abates"][-1]["raiz"] = True
_m, _g, _mm = f.numeros_placar()
confere(_g["raiz"] == 1 and _g["pontos_raiz"] == 9 and _g["abates"] == 2, f"placar: abates e pontos no modo raiz ({_g['raiz']}, {_g['pontos_raiz']})")
_d = {"regra": {"especie": ESP, "metrica": "pontos"}, "inicio": 0, "fim": time.time() + 99}
confere(f._melhor_no_desafio(_d)["raiz"] is True, "desafio: a marca diz se foi no modo raiz")
confere("No modo raiz" in progresso.diario({"minutos": 5}, [abate(raiz=True)], None), "diário: caçada no modo raiz")
# abates de antes do app que estão no save (09/12 16h13)
import populacao  # noqa: E402
_sv = {"id": 777, "especie": ESP, "sexo": 0, "faixa_idade": 5, "idade_dias": 3000, "peso_kg": 95.5, "area": "DA_DEV_Colorado_LevelDefinition",
       "pontuacao": {"animal": [["Weight", 20.0], ["Antler.Score", 240.5]], "caca": [["License", 25, 25], ["Caliber", 20, 20],
                                                                                    ["NeededShots", 30, 30], ["ShotPlacement", 30, 30]]}}
_cv = progresso.abate_do_save(_sv, lambda t: "Veado-de-cauda-branca")
confere(_cv["pontos_trofeu"] == 260.5 and _cv["tiros"] == 1 and _cv["vital"] and _cv["calibre_compativel"] and _cv["reserva"] == "Colorado_BlockOut"
        and _cv["sexo_nome"] == "Macho" and _cv["ts"] is None, "save: abate antigo com pontos (soma do animal), tiros, vital e reserva")
confere(progresso.abate_do_save(dict(_sv, pontuacao={"animal": [], "caca": [["NeededShots", 10, 30]]}))["tiros"] == 3, "save: 10 pontos de tiro = 3 tiros")
populacao.ABATES_SAVE[:] = [_sv, {"id": f.dados["abates"][0]["id"], "especie": ESP, "pontuacao": {}}]
f.classe_idade = lambda a: "Veterano"
so = f.abates_so_no_save()
confere(len(so) == 1 and so[0]["id"] == 777, "save: só entra o abate que o app não tem")
_m2, _g2, _mm2 = f.numeros_placar()
confere(_g2["abates"] == 3 and _g2["do_save"] == 1 and _g2["maior"]["pontos"] == 260.5 and _mm2["abates"] == 2,
        "placar: o geral conta o abate de antes do app; a liga do mês não")
_rp = {r["especie"]: r for r in f.recordes_pessoais()}["Veado-de-cauda-branca"]
confere(_rp["pontos"] == 260.5 and _rp["pontos_save"] and _rp["platina"], "recordes: o maior pode ser um de antes do app")
_re = f.recordes_por_especie()[("Veado-de-cauda-branca", "Colorado_BlockOut")]
confere(_re["pontos"] == 260.5 and _re["do_save"] and _re["n"] == 3, "ficha do abate: o recorde conta os abates de antes do app")
# 22/12: abate do começo, sem pontos no app, mas com a pontuação no save (o carneiro de 223,9 que ficava de fora)
f.dados["abates"].append(abate(id=403029, pontos_trofeu=None))
f._ps = {403029: {"animal": [["Horn.Score", 270.04]], "caca": []}}
_re = f.recordes_por_especie()[("Veado-de-cauda-branca", "Colorado_BlockOut")]
confere(_re["pontos"] == 270 and _re["id"] == 403029 and not _re["do_save"], "ficha do abate: o recorde usa os pontos do save quando o app não tem")
confere({r["especie"]: r for r in f.recordes_pessoais()}["Veado-de-cauda-branca"]["pontos"] == 270, "aba Recordes: usa os pontos do save quando o app não tem")
confere(f.dados["abates"][-1]["pontos_trofeu"] is None, "pontos do save: não mexe no abate guardado")
f.dados["abates"].pop()
populacao.ABATES_SAVE[:] = []
f.__dict__.pop("_abates_so_save", None)

# separado por reserva (09/12 17h09)
f.dados["abates"].append(abate(reserva="Texas_a", especie="Animals.Types.Deer.WhiteTail.Texas", pontos_trofeu=180, ts=time.time()))
_m3, _g3, _mm3 = f.numeros_placar()
confere(set(_g3["por_reserva"]) == {"Colorado_BlockOut", "Texas_a"} and _g3["por_reserva"]["Texas_a"]["abates"] == 1
        and _mm3["por_reserva"]["Colorado_BlockOut"]["abates"] == 2, "placar: números separados por reserva (geral e mês)")
_recs = [(r["especie"], r["reserva"]) for r in f.recordes_pessoais()]
confere(("Veado-de-cauda-branca", "Texas_a") in _recs and ("Veado-de-cauda-branca", "Colorado_BlockOut") in _recs,
        "recordes: a mesma espécie tem um recorde em cada reserva")
f.avisos.clear()
_novo = abate(reserva="Texas_a", pontos_trofeu=190, peso_kg=10, distancia_m=10, arma="ID_X", arma_nome="X")
f.dados["abates"].append(_novo)
f.progresso_abate(_novo)
confere(f.avisos and "em troféu" in f.avisos[-1][0], "recorde: compara só com a mesma reserva (190 no Texas bate 180, mesmo abaixo dos 255 do Colorado)")
progresso.relatos._post = lambda caminho, corpo, **k: [
    {"apelido": "A", "eu": True, "geral": {"pontos": 10, "por_reserva": {"Texas_a": {"pontos": 3}, "Colorado_BlockOut": {"pontos": 7}}}, "mensal": {"pontos": 1}},
    {"apelido": "B", "eu": False, "geral": {"pontos": 5, "por_reserva": {"Texas_a": {"pontos": 5}}}, "mensal": None}]
f.cfg["placar_aceite"] = {"ts": 1, "termo": progresso.TERMO_PLACAR}
f.placar_cache = None
f._placar_cache = None
_pl = f.placar()
confere(_pl["reservas"] == ["Colorado_BlockOut", "Texas_a"] and [x["apelido"] for x in _pl["por_reserva"]["Texas_a"]["geral"]] == ["B", "A"]
        and [x["apelido"] for x in _pl["geral"]] == ["A", "B"], "placar: ranking de cada reserva separado (B lidera no Texas, A no geral)")
f.cfg["placar_aceite"] = {"ts": 1, "termo": progresso.TERMO_PLACAR}
progresso.relatos._post = lambda caminho, corpo, **k: enviados.append(caminho) or "ok"
confere(f.placar_sair()["ok"] and not f.placar_ativo() and "/rpc/hs3_placar_sair" in enviados, "placar: sair apaga e desliga")

# ---- 09/12: tabelas com silhueta (a tag da espécie vai junto do recorde e do maior troféu do placar)
confere(rp.get("tag") == ESP and rp.get("grupo") == "cervo", "recorde leva a tag e o grupo da espécie (silhueta)")
import especies  # noqa: E402
especies.TITULOS_JOGO.setdefault("Animals.Types.Elk", "Uapiti das Montanhas Rochosas")
confere(progresso.tag_por_nome("Uapiti das Montanhas Rochosas") == "Animals.Types.Elk", "nome da espécie volta para a tag")
confere(progresso.tag_por_nome("Bicho que não existe") is None, "nome desconhecido fica sem tag")
_lin = [{"geral": {"maior": {"especie": "Uapiti das Montanhas Rochosas", "pontos": 400},
                   "por_reserva": {"Colorado": {"maior": {"especie": "Uapiti das Montanhas Rochosas", "pontos": 400}}}},
         "mensal": {"maior": {"especie": "x", "pontos": 1, "tag": "Animals.Types.Bear.Black"}}}]
progresso._por_tag_maior(_lin)
confere(_lin[0]["geral"]["maior"]["tag"] == "Animals.Types.Elk" and _lin[0]["geral"]["por_reserva"]["Colorado"]["maior"]["tag"] == "Animals.Types.Elk",
        "placar de versão antiga ganha a tag pelo nome (geral e por reserva)")
confere(_lin[0]["mensal"]["maior"]["tag"] == "Animals.Types.Bear.Black", "tag que já veio não é trocada")
confere("tag" in (f._numeros_placar([abate()])["maior"] or {}), "maior troféu enviado ao placar leva a tag")

print()
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
