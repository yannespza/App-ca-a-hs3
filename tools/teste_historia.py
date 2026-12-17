"""Testes do modo história (17/12/2026): regras de bridge/historia.py, sem jogo e sem servidor.

uso: python tools/teste_historia.py        (sai com código 1 se algo quebrar)
"""
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import historia  # noqa: E402
import historia_roteiro as R  # noqa: E402
from missoes import nao_percebeu  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


CALMO = next(v for v in (1, 2, 4, 128, 256, 512) if nao_percebeu(v))
CO = R.CO
COELHO, VEADO, UAPITI, POMBA = (historia.MISSAO[i]["especie"] for i in ("1.1", "1.2", "1.3", "1.4"))
_seq = [1000]


def abate(esp, **kw):
    _seq[0] += 1
    ev = {"tipo": "abate_confirmado", "id": _seq[0], "especie": esp, "especie_nome": "bicho", "reserva": CO, "ts": time.time() + 5,
          "tiros": 1, "distancia_m": 40.0, "estado_animal": CALMO, "calibre": "Inventory.Ammo.Bullet.22.LR",
          "arma": "ID_Winchester_Wildcat_SA_22LR", "peso_kg": 1.1, "vel_animal": 0.0, "orgaos": ["Animals.Organs.Lungs"],
          "pos": {"x": 0, "y": 0, "z": 0}}
    ev.update(kw)
    return ev


def novo():
    d = {"dia_jogo": 10, "marcados": {}}
    historia.iniciar(d, agora=100.0, dia=10, copia="/tmp/copia")
    return d


# --- dados antigos (sem história) não quebram nada
d0 = {"dia_jogo": 3}
confere(historia.avaliar(d0, abate(COELHO)) is None and "historia" not in d0, "sem história iniciada: evento do jogo é ignorado")
confere(historia.esconde_mapa(d0) is False and historia.linha_hud(d0) is None and historia.pagamentos(d0) == [],
        "sem história: mapa normal, nada na caixa de objetivos, nada a pagar")
p0 = historia.painel(d0)
confere(p0["iniciada"] is False and "missao" not in p0 and len(p0["capitulos"]) == 12 and p0["total"] == 74,
        "capa: 12 capítulos e 74 missões, nenhuma missão aberta")
confere(sum(R.TAMANHOS) == R.TOTAL_MISSOES == 74 and len(R.TAMANHOS) == 12, "roteiro: os 12 capítulos somam 74 missões")

# --- começo, pausa e ajuda
d = novo()
h = d["historia"]
confere(h["ativa"]["id"] == "1.1" and h["copia"] == "/tmp/copia", "INICIAR abre a missão 1.1 e guarda onde ficou a cópia do save")
confere(historia.esconde_mapa(d) is True, "história em andamento: filtros do mapa desligados")
historia.pausar(d, True)
confere(historia.esconde_mapa(d) is False and historia.avaliar(d, abate(COELHO)) is None and historia.linha_hud(d) is None,
        "pausada: filtros voltam e o abate não conta para a história")
historia.pausar(d, False)
historia.ajuda(d, True)
confere(historia.esconde_mapa(d) is False and h["ativa"]["ajuda_usada"], "Ligar ajuda devolve os filtros do mapa")
historia.ajuda(d, False)
confere(historia.esconde_mapa(d) is True and h["ativa"]["ajuda_usada"], "desligar a ajuda esconde de novo, mas a missão fica marcada")

# --- 1.1: espécie certa fora do pedido = quase valeu; outra espécie = pelo caminho
confere(historia.avaliar(d, abate(COELHO, calibre="Inventory.Ammo.Bullet.243.Win")) == "quase" and len(h["quase"]) == 1
        and h["ativa"]["contados"] == [], "1.1: coelho com outro calibre não conta e vai para Quase valeu")
confere("Rifle .22" in h["quase"][-1]["faltou"], "Quase valeu diz o que faltou (a arma)")
confere(historia.avaliar(d, abate(COELHO, tiros=2)) == "quase" and "2 tiros" in h["quase"][-1]["faltou"], "1.1: coelho com 2 tiros não conta")
confere(historia.avaliar(d, abate(VEADO)) == "caminho" and len(h["caminho"]) == 1 and h["ativa"]["id"] == "1.1",
        "caça livre: outra espécie vai para Pelo caminho e a missão continua")
antes = abate(COELHO, ts=50.0)
confere(historia.avaliar(d, antes) is None, "abate de antes de a missão abrir não conta")
longe = abate(COELHO, pos={"x": 9e6, "y": 9e6, "z": 0}, origem={"x": -9e6, "y": -9e6, "z": 0})
confere(historia.avaliar(d, longe) == "contou" and historia.progresso(h["ativa"], historia.MISSAO["1.1"]) == 1,
        "o círculo é só dica: abate longe de tudo vale do mesmo jeito")
confere(historia.avaliar(d, dict(longe)) is None and len(h["ativa"]["contados"]) == 1, "o mesmo abate não conta duas vezes")
confere("História: " in historia.linha_hud(d) and "<Progress>1</> / 2" in historia.linha_hud(d), "caixa de objetivos do jogo: 1 / 2")
confere(historia.avaliar(d, abate(COELHO)) == "prata" and h["ativa"]["id"] == "1.2",
        "1.1 cumprida com a ajuda usada: no máximo prata; abre a 1.2")
f = h["feitas"]["1.1"]
confere(f["medalha"] == "prata" and f["ajuda"] is True and set(f["extras"]) == {"sem_alerta", "dist_30"} and f["tiros"] == 2,
        "registro da 1.1: medalha, extras cumpridos e tiros")
pg = h["pagamentos"][-1]
confere(pg["status"] == "concluida" and pg["creditos"] == 600 and pg["vendedor"] == "NPC.Vendor.Ranger" and pg["id"].startswith("h11"),
        "pagamento da 1.1 no formato dos contratos (missão do Earl: reputação para o guarda-florestal)")
confere(h["confianca"]["earl"] == 32, "confiança do Earl sobe com a medalha")

# --- 1.2: pegadas (a primeira leitura é o zero); atirar na espécie recomeça
confere(historia.avaliar_pegadas(d, 41) == "contou" or h["ativa"]["pegadas"] == 0, "1.2: a primeira leitura das pegadas vira o zero")
confere(h["ativa"]["pegadas"] == 0, "1.2: começa em 0 de 5")
historia.avaliar_pegadas(d, 44)
confere(h["ativa"]["pegadas"] == 3, "1.2: 3 pegadas novas")
confere(historia.avaliar(d, abate(COELHO)) == "caminho" and h["ativa"]["pegadas"] == 3, "1.2: abater outra espécie não zera as pegadas")
confere(historia.avaliar(d, abate(VEADO)) == "recomecou" and h["ativa"]["pegadas"] == 0, "1.2: atirar no veado recomeça a contagem")
historia.avaliar_pegadas(d, 44)
confere(historia.avaliar_pegadas(d, 49) == "prata" and h["ativa"]["id"] == "1.3", "1.2 cumprida com 5 pegadas depois do recomeço (prata: abateu algo, mas no mesmo dia)")

# --- 1.3: um macho e uma fêmea
d["marcados"] = {"1": {"sexo": 0, "reserva": CO}, "2": {"sexo": 0, "reserva": CO}, "3": {"sexo": 1, "reserva": CO}, "4": {"sexo": 1, "reserva": "Texas_a"}}
marc = lambda i, esp=UAPITI: {"tipo": "marcado", "id": i, "especie": esp, "ts": time.time() + 5}
confere(historia.avaliar(d, marc(1)) == "contou" and historia.avaliar(d, marc(2)) is None, "1.3: dois machos contam como um")
confere(historia.avaliar(d, marc(4)) is None, "1.3: animal marcado em outra reserva não conta")
confere(historia.avaliar(d, marc(3, VEADO)) is None, "1.3: outra espécie marcada não conta")
confere(historia.avaliar(d, marc(3)) == "ouro" and h["ativa"]["id"] == "1.4", "1.3 cumprida com macho e fêmea, sem abater nada: ouro")

# --- 1.4: em voo, calibre 20
p20 = dict(calibre="Inventory.Ammo.Shell.20G.Bird", arma="ID_SXP_Field", vel_animal=8.0)
confere(historia.avaliar(d, abate(POMBA, **dict(p20, vel_animal=0.0))) == "quase" and "voo" in h["quase"][-1]["faltou"], "1.4: pomba parada não conta")
confere(historia.avaliar(d, abate(POMBA, **dict(p20, calibre="Inventory.Ammo.Shell.12G.Bird"))) == "quase", "1.4: calibre 12 não conta")
historia.avaliar(d, abate(POMBA, **p20))
confere(historia.avaliar(d, abate(POMBA, **dict(p20, calibre="Inventory.Ammo.Shell.20G.Bird.Medium"))) == "prata",
        "1.4 cumprida (chumbo médio de 20 também vale); sem cão: prata pelo mesmo dia")

# --- 1.5: um tiro, área de alimentação, .243; fim do capítulo
v = dict(calibre="Inventory.Ammo.Bullet.243.Win", arma="ID_Winchester_Model70_ExtremeWeatherSS", peso_kg=91.2, distancia_m=138.0, sexo_nome="Macho")
txt_antes = json.dumps(historia.painel(d), ensure_ascii=False)
confere(R.CAPITULOS[1]["pagina"]["texto"][0] not in txt_antes and R.CAPITULOS[1]["fecho"] not in txt_antes,
        "a página do caderno não vai para a tela antes de o capítulo acabar")
confere(historia.avaliar(d, abate(VEADO, zona_tipo="Drinking", **v)) == "quase" and "alimentação" in h["quase"][-1]["faltou"],
        "1.5: veado fora de área de alimentação não conta")
confere(historia.avaliar(d, abate(VEADO, comer_m=400, **v)) == "quase", "1.5: veado que caiu a 400 m da área de alimentação não conta")
confere(historia.avaliar(d, abate(VEADO, comer_m=180, **v)) == "ouro", "1.5 cumprida (caiu a 180 m da área de alimentação): um tiro, sem ser percebido, no pulmão = ouro")
confere(h["ativa"] is None and h["paginas"] == [1], "fim do capítulo 1: a página 1 aparece e não há missão aberta")
confere(historia.esconde_mapa(d) is False and historia.linha_hud(d) is None, "sem missão aberta: o mapa volta ao normal")
confere(len(h["pagamentos"]) == 5 and len({x["id"] for x in h["pagamentos"]}) == 5, "cinco pagamentos, cada um com a sua referência")

p = historia.painel(d, {"nome_arma": lambda x: "ARMA " + x, "nome_especie": lambda t: "ESP"})
confere(p["fim_parcial"] is True and p["feitas"] == 5 and "missao" not in p, "painel: capítulo 1 completo, aguardando o próximo")
confere(p["capitulos"][0]["completo"] and p["capitulos"][0]["nome"] == "O caderno" and p["capitulos"][1]["nome"] is None,
        "painel: o capítulo 2 continua fechado e sem nome")
confere(p["caderno"]["achadas"] == 1 and p["caderno"]["paginas"][0]["texto"] and p["caderno"]["paginas"][1]["texto"] is None,
        "caderno: só a página 1 tem texto")
confere([x["id"] for x in p["tabelas"]["livro"]] == ["1.1", "1.2", "1.3", "1.4", "1.5"] and p["tabelas"]["livro"][4]["detalhe"] == "macho · 91,2 kg",
        "Livro de missões: as 5, na ordem, com o detalhe do abate")
confere(p["tabelas"]["livro"][1]["distancia_m"] is None and p["tabelas"]["livro"][0]["arma"].startswith("ARMA "),
        "Livro de missões: rastro sem distância; arma com o nome do jogo")
confere(len(p["tabelas"]["caminho"]) == 2 and len(p["tabelas"]["quase"]) >= 5 and len(p["tabelas"]["arsenal"]) == 3,
        "tabelas Pelo caminho, Quase valeu e Arsenal preenchidas")
confere(p["medalhas"]["contagem"] == {"bronze": 0, "prata": 3, "ouro": 2} and p["medalhas"]["trofeus"][0]["tem"] and not p["medalhas"]["trofeus"][1]["tem"],
        "medalhas: contagem e troféu do capítulo 1")
json.dumps(p)       # tudo o que vai para a página precisa virar JSON

# --- o que ainda não abriu não aparece (pedido: não ver a história antes da hora)
dn = novo()
t = json.dumps(historia.painel(dn), ensure_ascii=False)
confere(all(historia.MISSAO[i]["titulo"] not in t for i in ("1.2", "1.3", "1.4", "1.5")), "painel não entrega o nome das missões que ainda não abriram")
confere(historia.painel(dn)["missao"]["abertura"] and historia.painel(dn)["missao"]["de"] == 5, "primeira missão do capítulo traz a abertura")
historia.avaliar(dn, abate(COELHO))
historia.avaliar(dn, abate(COELHO, distancia_m=12.0))
confere(dn["historia"]["feitas"]["1.1"]["medalha"] == "prata", "1.1 sem ajuda, um coelho a 12 m: prata (só um extra)")

# --- roteiro coerente
ids = [m["id"] for m in R.MISSOES]
confere(ids == sorted(ids, key=lambda i: tuple(map(int, i.split(".")))) and len(set(ids)) == len(ids), "roteiro: missões em ordem e sem repetir")
confere(all(m["agente"] in R.AGENTES and all(k in R.EXTRAS for k in m["extras"]) and len(m["extras"]) == 2 for m in R.MISSOES),
        "roteiro: agente conhecido e dois extras em cada missão")
confere(all(m["circulo"]["raio_m"] >= 800 and m["nivel"] and m["lugar"] for m in R.MISSOES), "roteiro: círculo grande (800 m ou mais) em toda missão")
confere(all(not m["fala"].startswith("Rapaz") for m in R.MISSOES), "roteiro: o Earl nunca começa com \"Rapaz\"")
confere(all(sum(1 for m in R.MISSOES if m["cap"] == c) == R.TAMANHOS[c - 1] for c in R.CAPITULOS), "roteiro: capítulo escrito tem o tamanho anunciado")

print("FALHAS:", len(falhas))
sys.exit(1 if falhas else 0)
