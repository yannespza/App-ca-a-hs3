"""Testes do modo história (17/12/2026): regras de bridge/historia.py, sem jogo e sem servidor.
Joga a história inteira por todas as combinações de decisões (32 jornadas) e confere cada tipo de exigência.

uso: python tools/teste_historia.py        (sai com código 1 se algo quebrar)
"""
import itertools
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import historia  # noqa: E402
import historia_roteiro as R  # noqa: E402
import historia_textos as T  # noqa: E402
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
confere(sum(R.TAMANHOS) == R.TOTAL_MISSOES == 74 == len(R.MISSOES) and len(R.TAMANHOS) == 12, "roteiro: os 12 capítulos somam 74 missões")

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
confere(historia.avaliar(d, abate(COELHO, ts=50.0)) is None, "abate de antes de a missão abrir não conta")
longe = abate(COELHO, pos={"x": 9e6, "y": 9e6, "z": 0}, origem={"x": -9e6, "y": -9e6, "z": 0})
confere(historia.avaliar(d, longe) == "contou" and historia.progresso(h["ativa"], historia.MISSAO["1.1"]) == 1,
        "o círculo é só dica: abate longe de tudo vale do mesmo jeito")
confere(historia.avaliar(d, dict(longe)) is None and len(h["ativa"]["contados"]) == 1, "o mesmo abate não conta duas vezes")
confere("Quase: " in historia.linha_hud(d), "o último Quase valeu aparece por alguns segundos na linha do jogo")
h["hud"]["ts"] -= historia.HUD_MOTIVO_S + 1
confere("História: " in historia.linha_hud(d) and "<Progress>1</> / 2" in historia.linha_hud(d), "caixa de objetivos do jogo: 1 / 2")
_lh = historia.linha_hud(d).split("\t")[1]
_q = historia._quebrar("História: Marque no binóculo 1 macho e 1 fêmea de uapiti, sem abater nenhum")
confere(len(_q) == 2 and all(len(x) <= historia.HUD_LETRAS for x in _q) and " ".join(_q) == "História: Marque no binóculo 1 macho e 1 fêmea de uapiti, sem abater nenhum",
        f"caixa do jogo: missão comprida quebra em duas linhas, sem cortar palavra nem texto ({_q})")
_d13 = novo()
_d13["historia"]["ativa"] = historia._nova_ativa("1.3", 100.0, 10)
_l13 = historia.linha_hud(_d13).split("\n")
confere(len(_l13) >= 1 and "<Progress>0</> / 2" in _l13[0] and all(x.startswith("O\t") and x.split("\t")[2] == "" for x in _l13[1:])
        and "..." not in historia.linha_hud(_d13),
        f"1.3 na caixa do jogo: a missão inteira aparece, progresso só na primeira linha ({_l13})")
confere(len(_lh) <= historia.HUD_LETRAS and _lh.startswith("História: Abata 2 coelhos")
        and len(historia._caber("História: " + "palavra " * 12)) <= historia.HUD_LETRAS and historia._caber("História: " + "palavra " * 12).startswith("História: palavra")
        and historia._caber("História: curto") == "História: curto",
        "caixa de objetivos do jogo: linha comprida é cortada no fim, e o começo (História: ...) sempre aparece")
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
historia.avaliar_pegadas(d, 41)
confere(h["ativa"]["pegadas"] == 0, "1.2: a primeira leitura das pegadas vira o zero")
historia.avaliar_pegadas(d, 44)
confere(h["ativa"]["pegadas"] == 3, "1.2: 3 pegadas novas")
confere(historia.avaliar(d, abate(COELHO)) == "caminho" and h["ativa"]["pegadas"] == 3, "1.2: abater outra espécie não zera as pegadas")
confere(historia.avaliar(d, abate(VEADO)) == "recomecou" and h["ativa"]["pegadas"] == 0, "1.2: atirar no veado recomeça a contagem")
historia.avaliar_pegadas(d, 44)
h.setdefault("agora", {})["cao"] = True
confere(historia.avaliar_pegadas(d, 49) == "prata" and h["ativa"]["id"] == "1.3", "1.2 cumprida com 5 pegadas depois do recomeço (prata: abateu algo, mas com o cão em campo)")

# --- 1.3: um macho e uma fêmea
d["marcados"] = {"1": {"sexo": 0, "reserva": CO}, "2": {"sexo": 0, "reserva": CO}, "3": {"sexo": 1, "reserva": CO}, "4": {"sexo": 1, "reserva": "Texas_a"}}
marc = lambda i, esp=UAPITI, **kw: dict({"tipo": "marcado", "id": i, "especie": esp, "ts": time.time() + 5, "hora": 10.0, "distancia_m": 150.0}, **kw)
confere(historia.avaliar(d, marc(1)) == "contou" and historia.avaliar(d, marc(2)) == "nao_contou", "1.3: dois machos contam como um")
confere("Já tem um macho; falta a fêmea" in h["aviso"]["texto"] and h["hud"]["texto"] == "Já tem um macho; falta a fêmea"
        and "Já tem um macho" in historia.linha_hud(d) and "<Progress>1</> / 2" in historia.linha_hud(d),
        "1.3: segundo macho avisa no app e mostra o motivo na linha do jogo, com o progresso")
nq = len(h["quase"])
confere(historia.avaliar(d, marc(1)) is None and len(h["quase"]) == nq, "1.3: remarcar o mesmo macho não avisa nem conta")
confere(historia.avaliar(d, marc(4)) == "nao_contou" and "A missão é no Colorado" in h["aviso"]["texto"] and len(h["quase"]) == nq,
        "1.3: animal marcado em outra reserva não conta e avisa (sem entrar no Quase valeu)")
h["hud"]["ts"] -= historia.HUD_MOTIVO_S + 1
confere("Já tem" not in historia.linha_hud(d) and "outra" not in historia.linha_hud(d) and "Colorado" not in historia.linha_hud(d),
        "linha do jogo volta ao objetivo depois de 15 s")
confere(historia.avaliar(d, marc(3, VEADO)) is None, "1.3: outra espécie marcada não conta")
confere(historia.avaliar(d, marc(3)) == "ouro" and h["ativa"]["id"] == "1.4", "1.3 cumprida com macho e fêmea, sem abater nada: ouro")

# --- 1.4: em voo, calibre 20
p20 = dict(calibre="Inventory.Ammo.Shell.20G.Bird", arma="ID_SXP_Field", vel_animal=8.0)
confere(historia.avaliar(d, abate(POMBA, **dict(p20, vel_animal=0.0))) == "quase" and "voo" in h["quase"][-1]["faltou"], "1.4: pomba parada não conta")
confere(historia.avaliar(d, abate(POMBA, **dict(p20, calibre="Inventory.Ammo.Shell.12G.Bird"))) == "quase", "1.4: calibre 12 não conta")
historia.avaliar(d, abate(POMBA, **p20))
confere(historia.avaliar(d, abate(POMBA, **dict(p20, calibre="Inventory.Ammo.Shell.20G.Bird.Medium"))) == "prata",
        "1.4 cumprida (chumbo médio de 20 também vale); sem cão: prata pelo mesmo dia")

# --- 1.5: um tiro, área de alimentação, .243; fim do capítulo abre o capítulo 2
v = dict(calibre="Inventory.Ammo.Bullet.243.Win", arma="ID_Winchester_Model70_ExtremeWeatherSS", peso_kg=91.2, distancia_m=138.0, sexo_nome="Macho")
txt_antes = json.dumps(historia.painel(d), ensure_ascii=False)
confere(R.CAPITULOS[1]["pagina"]["texto"][0] not in txt_antes and R.CAPITULOS[1]["fecho"] not in txt_antes,
        "a página do caderno não vai para a tela antes de o capítulo acabar")
confere(historia.avaliar(d, abate(VEADO, zona_tipo="Drinking", **v)) == "quase" and "alimentação" in h["quase"][-1]["faltou"],
        "1.5: veado fora de área de alimentação não conta")
confere(historia.avaliar(d, abate(VEADO, comer_m=400, **v)) == "quase", "1.5: veado que caiu a 400 m da área de alimentação não conta")
confere(historia.avaliar(d, abate(VEADO, comer_m=180, **v)) == "ouro", "1.5 cumprida (caiu a 180 m da área de alimentação): um tiro, sem ser percebido, no pulmão = ouro")
confere(h["ativa"]["id"] == "2.1" and h["paginas"] == [1], "fim do capítulo 1: a página 1 aparece e o capítulo 2 abre sozinho")
confere(len(h["pagamentos"]) == 5 and len({x["id"] for x in h["pagamentos"]}) == 5, "cinco pagamentos, cada um com a sua referência")

p = historia.painel(d, {"nome_arma": lambda x: "ARMA " + x, "nome_especie": lambda t: "ESP"})
confere(p["feitas"] == 5 and p["missao"]["id"] == "2.1" and p["missao"]["motivo"] == T.MOTIVOS["2.1"] and p["capitulo"] == 2,
        "painel: capítulo 2 aberto, com a abertura na primeira missão")
confere(p["capitulos"][0]["completo"] and p["capitulos"][0]["nome"] == "O caderno" and p["capitulos"][1]["nome"] == R.CAPITULOS[2]["nome"]
        and p["capitulos"][2]["nome"] is None, "painel: o capítulo 3 continua fechado e sem nome")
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


# ------------------------------------------------------------------ a história inteira
def cumprir(d, op4="A"):
    """Cumpre a missão aberta com um evento do jogo que atende a tudo o que ela pede. Devolve o resultado."""
    h = d["historia"]
    a, m = h["ativa"], historia.missao_atual(h)
    c = historia.cond_de(m, a)
    if c.get("roupa"):
        pad = R.ROUPAS[c["roupa"]]["padrao"]
        h["agora"]["roupa"] = {"top": "Casaco – " + pad.title(), "calca": "Calça – " + pad.upper()}
    if c.get("chamariz"):
        a["chamarizes"].append("ID_Decoy" + R.CHAMARIZES[c["chamariz"]][0])
    if c.get("chamador") and m["tipo"] != "abate":
        a["chamadores"].append(f"B_CallerInstance_{c['chamador']}_C")
    if c.get("sem_chamador"):
        h["agora"]["chamador_ts"] = 0
    if m["tipo"] == "rastro":
        historia.avaliar_pegadas(d, 100)
        return historia.avaliar_pegadas(d, 100 + m["meta"])
    # o grande do lago e o herdeiro: o app escolhe no censo do save (aqui, dois números fixos)
    if c.get("o_grande") or c.get("o_herdeiro"):
        h["lago"] = dict({"grande": 9001, "herdeiro": 9002}, **(h.get("lago") or {}))
    certo = h["lago"]["grande"] if c.get("o_grande") else h["lago"]["herdeiro"] if c.get("o_herdeiro") else None
    if m["tipo"] == "marcar" or (m["tipo"] == "escolha" and op4 == "A"):
        r = None
        for i in range(2 if c.get("casal") else m["meta"]):
            _seq[0] += 1
            id_ = certo or _seq[0]
            d["marcados"][str(id_)] = {"sexo": i % 2 if c.get("casal") else 0, "reserva": m["nivel"], "peso_kg": 60}
            r = historia.avaliar(d, {"tipo": "marcado", "id": id_, "especie": m["especie"], "ts": time.time() + 5,
                                     "hora": 22.0 if c.get("noite") else 18.0, "estrutura": bool(c.get("estrutura")), "distancia_m": 60.0})
        if m["tipo"] == "escolha":
            assert r == "marcou", (m["id"], r)
            return "ok" if historia.fechar_campo(d) else None
        return r
    r = None
    for _ in range(m["meta"]):
        dist = (c["dist_min"] + 15) if c.get("dist_min") else min(c.get("dist_max") or 60, 35)
        cao = {"nome": "Bob", "raca": f"Companion.Type.{m.get('cao_tipo') or 'Retriever'}.X"}
        r = historia.avaliar(d, abate(m["especie"], reserva=m["nivel"], calibre=m.get("calibre_kit") or m.get("calibre") or "Inventory.Ammo.Bullet.30-06.Spr",
                                      arma="ID_Winchester_Model94_Sporter" if c.get("arma") else "ID_Rifle", distancia_m=float(dist),
                                      vel_animal=8.0 if c.get("em_movimento") else 0.0, zona_tipo=(c.get("zona_tipo") or [None])[0],
                                      hora_jogo=22.0 if c.get("noite") else 10.0, cao=cao, torre=bool(c.get("torre") or c.get("estrutura")),
                                      estrutura_tipo="torre" if c.get("torre") else "esconderijo" if c.get("estrutura") else None, postura=2,
                                      tem_luneta=False, sexo=0, faixa_idade=3, peso_kg=120.0, atraido=bool(c.get("chamador")), especie_nome="x",
                                      sexo_nome="Macho", **({"id": certo, "pontos_trofeu": 401.0, "medalha_nivel": 4} if certo else {})))
    return r


def jornada(ops):
    """ops = {1..5: "A"|"B"}. Joga do começo ao fim e devolve (dados, lista de (id, variante))."""
    d = novo()
    h = d["historia"]
    feitas = []
    for _ in range(200):
        if h.get("decisao_pendente"):
            n = h["decisao_pendente"]
            assert historia.decidir(d, n, ops[n]), n
            continue
        m = historia.missao_atual(h)
        if not m:
            break
        if m["id"] == "1.5":
            r = historia.avaliar(d, abate(m["especie"], calibre=m["calibre"], zona_tipo="Eating"))
        else:
            r = cumprir(d, ops[4])
        assert r in ("ouro", "prata", "bronze", "ok"), (m["id"], m["variante"], r, h["quase"][-1:] if h["quase"] else None)
        feitas.append((m["id"], m["variante"]))
    return d, feitas


FINAL_ESPERADO = lambda o: 3 if o[5] == "B" else 4 if o[3] == "B" else 1 if o[4] == "A" else 2
erros, finais_vistos, vars_vistas = [], set(), set()
for combo in itertools.product("AB", repeat=5):
    ops = dict(zip(range(1, 6), combo))
    try:
        dj, feitas_j = jornada(ops)
        hj = dj["historia"]
        esperado_b = {i for n, dc in R.DECISOES.items() if ops[n] == "B" for i in dc["missoes"]}
        if len(feitas_j) != 74 or hj["final"] != FINAL_ESPERADO(ops) or {i for i, v in feitas_j if v == "B"} != esperado_b \
                or [e["opcao"] for e in sorted(hj["escolhas"], key=lambda e: e["n"])] != list(combo) or len(hj["paginas"]) != 12:
            erros.append((combo, len(feitas_j), hj.get("final")))
        finais_vistos.add(hj["final"])
        vars_vistas |= {(i, v) for i, v in feitas_j}
    except AssertionError as e:
        erros.append((combo, "parou em", e.args))
confere(not erros, f"as 32 jornadas chegam ao fim com 74 missões, as variantes certas e o final certo {erros[:2]}")
confere(finais_vistos == {1, 2, 3, 4}, "os 4 finais são alcançáveis")
confere(len(vars_vistas) == 95, f"as 95 missões escritas (74 + 21 variantes) são jogáveis ({len(vars_vistas)})")

# --- fim da história: epílogo, caderno, hall, recomeçar
dj, _ = jornada({1: "A", 2: "A", 3: "A", 4: "A", 5: "A"})
hj = dj["historia"]
pj = historia.painel(dj)
confere(pj["final"]["n"] == 1 and len(pj["final"]["texto"]) >= 6 and "missao" not in pj and pj["feitas"] == 74 and pj["caderno"]["achadas"] == 12,
        "final 1: epílogo com os dados da jornada, 12 páginas e nenhuma missão aberta")
confere(historia.esconde_mapa(dj) is False and historia.linha_hud(dj) is None, "história terminada: o mapa volta ao normal")
confere([x["tem"] for x in pj["medalhas"]["finais"]] == [True, False, False, False] and all(t["tem"] for t in pj["medalhas"]["trofeus"])
        and pj["medalhas"]["finais"][1]["titulo"] is None, "medalhas: final visto e 12 troféus; os outros finais continuam sem nome")
confere(pj["medalhas"]["especiais"][0]["tem"] and pj["medalhas"]["especiais"][1]["tem"], "especiais: terminar a história, e sem ligar a ajuda")
confere(sum(x["creditos"] for x in hj["pagamentos"]) > 0 and len({x["id"] for x in hj["pagamentos"]}) == len(hj["pagamentos"]), "pagamentos com referência própria")
historia.recomecar(dj)
pr = historia.painel(dj)
confere(pr["iniciada"] is False and pr["jornadas"] == 1 and pr["medalhas"]["finais"][0]["tem"] and all(t["tem"] for t in pr["medalhas"]["trofeus"])
        and pr["feitas"] == 0, "recomeçar: volta à capa e guarda finais vistos e troféus")
confere(all(x["status"] == "concluida" for x in dj["historia"]["pagamentos"]), "recomeçar: o que ainda não foi pago continua na fila")
dj2 = dict(dj)
historia.iniciar(dj2, dia=50, copia="/tmp/c2")
confere(dj2["historia"]["ativa"]["id"] == "1.1" and dj2["historia"]["hall"]["finais"] == [1], "jornada nova começa na 1.1 com o que já foi ganho guardado")

# --- decisões: sem volta, uma de cada vez, e a do campo
dd, _x = novo(), None
while not dd["historia"].get("decisao_pendente"):
    mm = historia.missao_atual(dd["historia"])
    _x = historia.avaliar(dd, abate(mm["especie"], calibre=mm["calibre"], zona_tipo="Eating")) if mm["id"] == "1.5" else cumprir(dd)
hd = dd["historia"]
pd_ = historia.painel(dd)
confere(hd["decisao_pendente"] == 1 and hd["ativa"] is None and pd_["decisao"]["n"] == 1 and "missao" not in pd_ and len(hd["feitas"]) == 17,
        "fim do capítulo 3: a decisão 1 espera e nenhuma missão abre antes dela")
confere(historia.esconde_mapa(dd) is False, "com decisão esperando, o mapa fica normal")
confere(not historia.decidir(dd, 2, "A") and not historia.decidir(dd, 1, "C") and not historia.decidir(dd, 4, "A"), "decisão errada, opção inválida ou a do campo não passam")
confere(historia.decidir(dd, 1, "B") and hd["ativa"]["id"] == "4.1" and not historia.decidir(dd, 1, "A") and historia.opcao(hd, 1) == "B",
        "decisão 1 escolhida: abre o capítulo 4 e não tem volta")
cumprir(dd)
m42 = historia.missao_atual(hd)
confere(m42["id"] == "4.2" and m42["variante"] == "B" and m42["cond"] == {"cao": True}, "decisão 1 = B: a 4.2 vem na variante B")
t = json.dumps(historia.painel(dd), ensure_ascii=False)
confere(R.DECISOES[2]["texto"] not in t and R.DECISOES[5]["A"] not in t and R.FINAIS[1]["titulo"] not in t and historia.MISSAO["4.4"]["titulo"] not in t,
        "painel não entrega decisões futuras, finais nem missões que ainda não abriram")

# --- cada exigência reprova quando falta (e diz o que faltou)
MX = {"especie": VEADO, "nivel": CO, "meta": 1, "tipo": "abate", "calibre": "Inventory.Ammo.Bullet.30-30", "arma_txt": "Model 94", "id": "x"}
ok_ev = abate(VEADO, calibre="Inventory.Ammo.Bullet.30-30", arma="ID_Winchester_Model94_Sporter", distancia_m=60.0, hora_jogo=22.0, cao={"nome": "Bob"},
              torre=True, postura=2, tem_luneta=False, sexo=0, faixa_idade=3, vel_animal=6.0, zona_tipo="Drinking", peso_kg=90.0, atraido=True)
casos = [("arma", {"arma": "Model94"}, {"arma": "ID_Outro"}, "Model 94"), ("um_tiro", {"um_tiro": True}, {"tiros": 3}, "3 tiros"),
         ("dist_min", {"dist_min": 150}, {}, "150 m ou mais"), ("dist_max", {"dist_max": 40}, {}, "até 40 m"),
         ("em_movimento", {"em_movimento": True}, {"vel_animal": 0}, "movimento"), ("zona", {"zona_tipo": ["Eating"]}, {}, "alimentação"),
         ("noite", {"noite": True}, {"hora_jogo": 12.0}, "noite"), ("cao", {"cao": True}, {"cao": None}, "cão"),
         ("torre", {"torre": True}, {"torre": False}, "torre"), ("deitado", {"deitado": True}, {"postura": 0}, "deitado"),
         ("sem_luneta", {"sem_luneta": True}, {"tem_luneta": True}, "luneta"), ("macho", {"macho": True}, {"sexo": 1}, "fêmea"),
         ("macho_adulto", {"macho_adulto": True}, {"faixa_idade": 0}, "jovem"), ("orgao", {"orgao": ["Animals.Organs.Lungs"]}, {"orgaos": ["Animals.Organs.Leg"]}, "pulmão"),
         ("chamador", {"chamador": "Deer"}, {"atraido": False}, "chamador"), ("chamariz", {"chamariz": "BossBuck"}, {}, "Boss Buck"),
         ("roupa", {"roupa": "Mata"}, {}, "roupa")]
ruins = []
for nome, cond, muda, pedaco in casos:
    mx = dict(MX, cond=cond)
    f1 = historia.faltas(mx, dict(ok_ev, **muda), {}, {})
    if len(f1) != 1 or pedaco.lower() not in f1[0].lower():
        ruins.append((nome, f1))
confere(not ruins, f"cada exigência reprova o abate que não cumpre e diz o que faltou {ruins[:3]}")

# --- 22/12 20h46: bala antiga na arma depois da troca pelo app, e bicho abatido na área de descanso
MU = dict(MX, calibre="Inventory.Ammo.Bullet.30-06.Spr", arma_txt="Rifle .30-06", cond={"zona_tipo": ["Drinking", "Eating"]})
ev_u = dict(ok_ev, calibre="Inventory.Ammo.Bullet.300.Win", zona_tipo="Sleeping", comer_m=489, beber_m=245, correu_m=30.5)
f1 = historia.faltas(MU, ev_u, {}, {})
confere(len(f1) == 2 and ".300 Win" in f1[0] and "Rifle .30-06" in f1[0] and "área de descanso" in f1[1] and "área de bebida" in f1[1],
        f"o motivo diz a bala que saiu e a área em que o bicho estava {f1}")
esc = {"id": "D_Ammo_30_06_StoreItem", "calibre": "Inventory.Ammo.Bullet.30-06.Spr"}
f1 = historia.faltas(MU, dict(ev_u, municao_escolhida=esc), {}, {})
confere(len(f1) == 1 and "descanso" in f1[0], "munição certa escolhida no app vale, mesmo com a bala antiga na arma; a área continua reprovando")
certo = dict(ev_u, municao_escolhida=esc)
confere(historia.faltas(MU, dict(certo, beber_m=100), {}, {}) == [], "caiu na área de descanso, mas a 100 m da água e correu 30 m: vale")
confere(historia.faltas(MU, dict(certo, zona_tipo=None), {}, {}) == [], "fora de qualquer área conhecida: continua a folga de 250 m")
confere(historia.faltas(MU, dict(certo, correu_m=None), {}, {}) == [], "sem saber quanto correu: continua a folga de 250 m")
dq = {"historia": {"quase": [{"missao": "3.6", "ts": 5000.2, "especie": "Animals.Types.Elk", "faltou": "Não foi com Rifle de ferrolho .30-06"}]},
      "abates": [dict(ev_u, especie="Animals.Types.Elk", ts=5000.0)]}
confere(historia.refazer_quase(dq) and "descanso" in dq["historia"]["quase"][0]["faltou"] and not historia.refazer_quase(dq), "o motivo antigo é refeito uma vez só")
confere(historia.faltas(dict(MX, cond={"zona_tipo": ["Eating", "Drinking"], "noite": True, "cao": True, "torre": True, "sem_luneta": True, "macho_adulto": True,
                                       "chamador": "Deer", "dist_max": 80, "arma": "Model94"}), ok_ev, {}, {}) == [], "abate que cumpre tudo passa")
confere(historia.faltas(dict(MX, cond={"chamador": "Deer"}), dict(ok_ev, atraido=False), {"chamadores": ["B_CallerInstance_Deer_C"]}, {}) == []
        and historia.faltas(dict(MX, cond={"chamariz": "BossBuck"}), ok_ev, {"chamarizes": ["ID_DecoyMasterSeriesBossBuck"]}, {}) == []
        and historia.faltas(dict(MX, cond={"roupa": "Água"}), ok_ev, {}, {"agora": {"roupa": {"top": "XPO Pro – Camo Max 5", "calca": "Bib XPO Pro RF Pants – Camo MAX 5"}}}) == [],
        "chamador visto na mão, chamariz levado e roupa do padrão valem")
confere(historia.faltas(dict(MX, cond={"roupa": "Água"}), ok_ev, {}, {"agora": {"roupa": {"top": "XPO Pro – Camo Max 5", "calca": "Grouse Pants – Khaki"}}}) != [],
        "roupa: só a parte de cima do padrão não basta")
confere(historia.faltas(dict(MX, cond={"sem_luneta": True, "deitado": True, "macho_adulto": True, "noite": True}),
                        dict(ok_ev, tem_luneta=None, postura=None, sexo=None, faixa_idade=None, hora_jogo=None), {}, {}) == [],
        "dado que o jogo não informou não reprova o abate")
# o que o app afrouxa ao abrir a missão
confere(historia.cond_de({"cond": {"macho_adulto": True, "dist_min": 200, "peso_regra": True}}, {"solto": ["macho_adulto"], "dist_fator": 0.75, "peso_min": 80.5})
        == {"dist_min": 150, "peso_min": 80.5}, "condições afrouxadas ao abrir: sem macho adulto, distância menor e peso pelos abates do caçador")
confere("peso_min" not in historia.cond_de({"cond": {"peso_regra": True}}, {}), "sem abates bastantes da espécie, a missão não pede peso")

# --- marcações com exigência
dm = novo()
hm = dm["historia"]
hm["ativa"] = historia._nova_ativa("4.6", 100.0, 10)          # marcar 2 coiotes de noite (Texas)
COIOTE = historia.MISSAO["4.6"]["especie"]
dm["marcados"] = {"7": {"sexo": 0, "reserva": "Texas_a"}, "8": {"sexo": 1, "reserva": "Texas_a"}}
confere(historia.avaliar(dm, marc(7, COIOTE, hora=12.0)) == "nao_contou" and historia.avaliar(dm, marc(7, COIOTE, hora=23.0)) == "contou"
        and historia.avaliar(dm, marc(8, COIOTE, hora=2.0)) in historia.MEDALHAS, "4.6: marcar de dia não conta; de noite conta")
hm["ativa"] = historia._nova_ativa("11.4", 100.0, 10)
PUMA = historia.MISSAO["11.4"]["especie"]
dm["marcados"] = {"70": {"sexo": 0, "reserva": CO, "peso_kg": 71.0}, "71": {"sexo": 0, "reserva": CO}}
historia.avaliar(dm, marc(70, PUMA))
confere(hm["alvo"]["id"] == "70" and hm["ativa"]["id"] == "11.5", "11.4: o puma marcado vira o animal da jornada")
confere(historia.avaliar(dm, marc(70, PUMA, estrutura=True)) == "nao_contou", "11.5: sem o chamador de predador, a marcação não conta")
hm["ativa"]["chamadores"].append("B_CallerInstance_Predator_C")
historia.avaliar(dm, marc(70, PUMA, estrutura=True))
confere("mesmo_animal" in hm["feitas"]["11.5"]["extras"], "11.5: marcar o mesmo animal dá o extra")
hm["agora"]["roupa"] = {"top": "Aegis Jacket – Highlander", "calca": "Tactical II Pant – Highlander"}
historia.avaliar(dm, marc(71, PUMA))
confere("11.6" in hm["feitas"] and "mesmo_animal" not in hm["feitas"]["11.6"]["extras"], "11.6: outro puma também cumpre a missão, sem o extra (nunca fica sem saída)")
# escolha no campo: abater = decisão B
hm["ativa"] = historia._nova_ativa("10.6", 100.0, 10)
hm["escolhas"] = [e for e in hm["escolhas"] if e["n"] != 4]
hm["lago"] = {"grande": 9001, "herdeiro": 9002}
confere(historia.avaliar(dm, abate(UAPITI, sexo=1, calibre="Inventory.Ammo.Bullet.30-06.Spr")) == "quase", "10.6: fêmea não é o animal da escolha")
confere(historia.avaliar(dm, abate(UAPITI, sexo=0)) == "quase" and "herdeiro" in hm["quase"][-1]["faltou"] and historia.opcao(hm, 4) is None,
        "10.6: abater outro macho do bando não é a decisão (não era o herdeiro)")
dm["marcados"]["9001"] = dm["marcados"]["9002"] = {"sexo": 0, "reserva": CO}
confere(historia.avaliar(dm, marc(9001, UAPITI)) is None and "não é o herdeiro" in hm["aviso"]["texto"] and not hm["ativa"]["marcados"],
        "10.6: marcar o grande (ou outro macho) não vale, e o app diz que não é ele")
historia.avaliar(dm, abate(UAPITI, id=9002, sexo=0, calibre="Inventory.Ammo.Bullet.308.Win"))
confere(historia.opcao(hm, 4) == "B" and "10.6" in hm["feitas"], "10.6: abater o herdeiro, com qualquer arma, é a decisão feita no campo")
confere(not historia.fechar_campo(dm), "botão de deixar ir não faz nada fora da missão de escolha")
hm["ativa"] = historia._nova_ativa("10.6", 100.0, 10)
hm["escolhas"] = [e for e in hm["escolhas"] if e["n"] != 4]
hm["lago"] = None
dm["marcados"]["55"] = {"sexo": 0, "reserva": CO}
confere(historia.avaliar(dm, marc(55, UAPITI)) == "marcou" and hm["lago"]["herdeiro"] == "55" and historia.fechar_campo(dm) and historia.opcao(hm, 4) == "A",
        "10.6 sem censo do save: o macho marcado passa a ser o herdeiro, e deixar ir é a decisão A")

# 12.7: marcar O grande, a até 80 m (marcou de longe: vale ao chegar perto)
hm["ativa"] = historia._nova_ativa("12.7", 100.0, 10)
hm["lago"] = {"grande": 9001, "herdeiro": 9002}
confere("grande do lago" in historia.objetivo(historia.missao_atual(hm), hm["ativa"]) and "80 m" in historia.objetivo(historia.missao_atual(hm), hm["ativa"]),
        "12.7: o objetivo fala do grande do lago e dos 80 m")
confere(historia.avaliar(dm, marc(9002, UAPITI, distancia_m=30.0)) is None and "não é o grande" in hm["aviso"]["texto"], "12.7: marcar outro macho não vale")
confere(historia.avaliar(dm, marc(9001, UAPITI, distancia_m=210.0)) == "longe" and hm["ativa"]["longe"]["id"] == "9001" and "12.7" not in hm["feitas"]
        and "80 m" in hm["aviso"]["texto"], "12.7: marcar o grande de longe ainda não cumpre; o app pede para chegar perto")
pl = historia.painel(dm)["missao"]
confere([o["ok"] for o in pl["objetivos"]] == [True, False] and pl["alvo_lago"]["marcado_longe"] and pl["alvo_lago"]["qual"] == "grande",
        "12.7 no cartão: marcado, falta chegar perto")
confere(historia.avaliar_perto(dm, 9002, 20.0) is None and historia.avaliar_perto(dm, 9001, 140.0) is None and "12.7" not in hm["feitas"],
        "12.7: chegar perto de outro animal, ou ainda longe do grande, não cumpre")
confere(historia.avaliar_perto(dm, 9001, 74.0) in historia.MEDALHAS and "12.7" in hm["feitas"] and hm["ativa"]["id"] == "12.8",
        "12.7: chegou a menos de 80 m do grande já marcado: cumprida, abre a 12.8")
# 12.8: abater o mesmo animal, com o rifle de Walter, um tiro
m128 = historia.missao_atual(hm)
confere(m128["tipo"] == "abate" and "o mesmo que você marcou" in historia.objetivo(m128, hm["ativa"]), "12.8: a última missão é abater o grande que foi marcado")
g = dict(calibre="Inventory.Ammo.Bullet.30-30", arma="ID_Winchester_Model94_Sporter", sexo=0, peso_kg=388.4, pontos_trofeu=412.0, medalha_nivel=4)
confere(historia.avaliar(dm, abate(UAPITI, **g)) == "quase" and "grande do lago" in hm["quase"][-1]["faltou"], "12.8: outro uapiti não é o grande")
confere(historia.avaliar(dm, abate(UAPITI, id=9001, **dict(g, tiros=2))) == "quase", "12.8: o grande com dois tiros não cumpre o pedido")
hm["lago"]["grande"] = 9003                     # o app escolhe o próximo maior quando o grande some do save
confere(historia.avaliar(dm, abate(UAPITI, id=9003, **g)) in historia.MEDALHAS and hm["final"], "12.8: o grande com o rifle de Walter e um tiro fecha a história")
ep = historia.epilogo(dm, hm)
confere(ep["grande"] == {"peso_kg": 388.4, "pontos": 412.0, "medalha": "platina"} and "388,4 kg" in " ".join(ep["texto"]) and "platina" in " ".join(ep["texto"])
        and "atirou" not in " ".join(ep["texto"]), "epílogo: o peso e a medalha de verdade do grande do lago")

# estrutura de caça: no abate (flag do jogo) e na marcação (onde o caçador está)
MXE = {"especie": VEADO, "nivel": CO, "meta": 1, "tipo": "abate", "calibre": "Inventory.Ammo.Bullet.30-30", "arma_txt": "Model 94", "id": "x"}
ev_e = abate(VEADO, calibre="Inventory.Ammo.Bullet.30-30", torre=True, estrutura_tipo="esconderijo")
confere(historia.faltas(dict(MXE, cond={"estrutura": True}), ev_e, {}, {}) == [] and "estrutura" in historia.faltas(dict(MXE, cond={"estrutura": True}), dict(ev_e, torre=False), {}, {})[0],
        "estrutura: tiro de dentro de qualquer estrutura de caça vale; de fora não")
confere(historia.faltas(dict(MXE, cond={"torre": True}), ev_e, {}, {}) != [] and historia.faltas(dict(MXE, cond={"torre": True}), dict(ev_e, estrutura_tipo="torre"), {}, {}) == []
        and historia.faltas(dict(MXE, cond={"torre": True}), dict(ev_e, estrutura_tipo="estrutura"), {}, {}) == [],
        "torre: esconderijo no chão não vale; torre vale; estrutura que o app não soube classificar também vale")
hm2 = novo()
he = hm2["historia"]
he["ativa"] = historia._nova_ativa("11.5", 100.0, 10)
he["ativa"]["chamadores"].append("B_CallerInstance_Predator_C")
hm2["marcados"] = {"70": {"sexo": 0, "reserva": CO}}
confere(historia.avaliar(hm2, marc(70, PUMA)) is None and "estrutura" in he["aviso"]["texto"] and historia.avaliar(hm2, marc(70, PUMA, estrutura=True)) in historia.MEDALHAS,
        "11.5: marcar de fora da estrutura não vale (o app avisa); de dentro vale, e dá para marcar de novo")

# --- adiantamento do Earl: sai aos poucos dos pagamentos seguintes
da = novo()
da["historia"]["divida"] = 500
historia.avaliar(da, abate(COELHO))
historia.avaliar(da, abate(COELHO))
confere(da["historia"]["pagamentos"][-1]["creditos"] == 300 and da["historia"]["divida"] == 200 and da["historia"]["feitas"]["1.1"]["desconto"] == 300,
        "adiantamento: no máximo metade de cada pagamento é descontada")

# --- o que ainda não abriu não aparece (pedido: não ver a história antes da hora)
dn = novo()
t = json.dumps(historia.painel(dn), ensure_ascii=False)
confere(all(f'"{historia.MISSAO[i]["titulo"]}"' not in t and historia.MISSAO[i]["fala"] not in t for i in historia.ORDEM[1:]),
        "painel da 1.1 não entrega o nome nem a fala de nenhuma das outras 73 missões")
confere(all(R.CAPITULOS[c]["nome"] not in t and R.CAPITULOS[c]["abertura"] not in t for c in range(2, 13)), "nem o nome ou a abertura dos capítulos fechados")
confere("abertura" not in historia.painel(dn)["missao"] and historia.painel(dn)["missao"]["de"] == 5,
        "a abertura do capítulo fica na tela própria, e não repetida no cartão da missão")
historia.avaliar(dn, abate(COELHO))
historia.avaliar(dn, abate(COELHO, distancia_m=12.0))
confere(dn["historia"]["feitas"]["1.1"]["medalha"] == "prata", "1.1 sem ajuda, um coelho a 12 m: prata (só um extra)")

# --- roteiro coerente
ids = [m["id"] for m in R.MISSOES]
confere(ids == sorted(ids, key=lambda i: tuple(map(int, i.split(".")))) and len(set(ids)) == len(ids), "roteiro: missões em ordem e sem repetir")
todas = [historia.resolver(m, {"escolhas": [{"n": m.get("decisao"), "opcao": o}]}) for m in R.MISSOES for o in (("A", "B") if m.get("variantes") else ("A",))]
confere(len(todas) == 95 and all(m["agente"] in R.AGENTES and all(k in R.EXTRAS for k in m["extras"]) and len(m["extras"]) == 2 for m in todas),
        "roteiro: agente conhecido e dois extras em cada uma das 95")
confere(all(m["circulo"]["raio_m"] >= 800 and m["nivel"] == R.CAPITULOS[m["cap"]]["nivel"] and m["lugar"] and m["fala"] and m["motivo"] for m in todas),
        "roteiro: círculo grande (800 m ou mais), lugar, fala e motivo em toda missão; reserva igual à do capítulo")
confere(all(not m["fala"].startswith("Rapaz") for m in todas), "roteiro: nenhuma fala começa com \"Rapaz\"")
confere(all(sum(1 for m in R.MISSOES if m["cap"] == c) == R.TAMANHOS[c - 1] for c in R.CAPITULOS) and sorted(R.CAPITULOS) == list(range(1, 13)),
        "roteiro: os 12 capítulos têm o tamanho anunciado")
confere(all(m["especie"] == historia.MISSAO[m["id"]]["especie"] for m in todas), "roteiro: a variante nunca muda a espécie")
confere(sorted(i for d_ in R.DECISOES.values() for i in d_["missoes"]) == sorted(m["id"] for m in R.MISSOES if m.get("variantes"))
        and sum(1 for m in R.MISSOES if m.get("variantes")) == 21, "roteiro: 21 missões com variante, cada uma ligada a uma decisão")
confere(all((m["cond"].get("dist_min") or 0) <= 200 for m in todas), "roteiro: nenhuma missão escrita exige mais de 200 m")
confere(all(m["tipo"] != "abate" or m.get("calibre") for m in todas) and all(not m["cond"].get("roupa") or m["cond"]["roupa"] in R.ROUPAS for m in todas)
        and all(not m["cond"].get("chamador") or m["cond"]["chamador"] in R.CHAMADORES for m in todas)
        and all(not m["cond"].get("chamariz") or m["cond"]["chamariz"] in R.CHAMARIZES for m in todas),
        "roteiro: toda missão de abate tem calibre; roupas, chamadores e chamarizes existem na tabela")
confere(all(historia.objetivo(m) and "None" not in historia.objetivo(m) and len(historia.objetivo(m)) < 230 for m in todas),
        "toda missão tem uma frase de objetivo para a caixa do jogo")
abatidas = {(m["nivel"], m["especie"]) for m in R.MISSOES if m["tipo"] == "abate"}
confere(len(abatidas) == 37, f"roteiro: as 37 espécies das duas reservas entram com pelo menos um abate ({len(abatidas)})")

# --- 17/12 13h08 (usuário: "Achei que teria uma tela contando a história. Que cada capitulo teria uma história pra ambientar"):
# prólogo, abertura de cada capítulo e fim de capítulo, na ordem da história e sem entregar o que ainda não aconteceu

def _todos(lista):
    """Todos os parágrafos possíveis de uma lista de textos (as duas versões dos que dependem de decisão)."""
    out = []
    for p in lista:
        out += [p["A"], p["B"]] if isinstance(p, dict) else [p]
    return out


confere(set(T.ABERTURAS) == set(range(1, 13)) and set(T.FECHAMENTOS) == set(range(1, 12)) and len(T.PROLOGO["texto"]) >= 4,
        "telas de texto: prólogo, abertura dos 12 capítulos e fim dos capítulos 1 a 11 (o fim do 12 é o final)")
_dec_ok = all(R.DECISOES[p["dec"]]["cap"] < n for n, a in T.ABERTURAS.items() for p in a["texto"] if isinstance(p, dict)) \
    and all(R.DECISOES[p["dec"]]["cap"] <= n for n, f in T.FECHAMENTOS.items() for p in f if isinstance(p, dict))
confere(_dec_ok, "telas de texto: parágrafo que depende de decisão só aparece depois de a decisão ser tomada")
_palavras = [x for x in _todos(T.PROLOGO["texto"]) + [y for a in T.ABERTURAS.values() for y in _todos(a["texto"])]
             + [y for f in T.FECHAMENTOS.values() for y in _todos(f)]]
confere(not any(x.lstrip().lower().startswith("rapaz") for x in _palavras) and all(len(x) < 420 for x in _palavras),
        "telas de texto: parágrafos curtos e sem \"Rapaz\"")


def jornada_lendo(ops):
    """Joga a história inteira lendo cada tela quando ela aparece. Devolve (ordem das telas, textos, vazamentos)."""
    d = novo()
    h = d["historia"]
    ordem, textos, vaz = [], {}, []
    for _ in range(400):
        tp = historia.tela_pendente(h)
        pn = historia.painel(d)
        if tp:
            assert pn.get("tela") and pn["tela"]["chave"] == tp, (tp, pn.get("tela"))
            assert not historia.marcar_lido(d, "fecha99"), "pulou a ordem"
            # nada de capítulo que ainda não abriu nem fim de capítulo que ainda não acabou
            js = json.dumps(pn, ensure_ascii=False)
            cap_aberto = max([historia.MISSAO[i]["cap"] for i in h["feitas"]] + [int(tp[4:]) if tp.startswith("abre") else 1])
            for n in range(cap_aberto + 1, 13):
                vaz += [("abre", n) for x in _todos(T.ABERTURAS[n]["texto"]) if x in js]
            for n in range(1, 12):
                if n not in h["paginas"]:
                    vaz += [("fecha", n) for x in _todos(T.FECHAMENTOS[n]) if x in js]
            for k, v in T.DESCOBERTAS.items():            # o que uma missão revela não aparece antes de ela ser cumprida
                if k.rstrip("B") not in h["feitas"]:
                    vaz += [("desc", k) for x in _todos(v) if len(x) > 40 and x in js]
            ordem.append(tp)
            textos[tp] = pn["tela"]["texto"]
            assert historia.marcar_lido(d, tp)
            continue
        if h.get("decisao_pendente"):
            n = h["decisao_pendente"]
            assert historia.decidir(d, n, ops[n]), n
            continue
        m = historia.missao_atual(h)
        if not m:
            break
        r = historia.avaliar(d, abate(m["especie"], calibre=m["calibre"], zona_tipo="Eating")) if m["id"] == "1.5" else cumprir(d, ops[4])
        assert r in ("ouro", "prata", "bronze", "ok"), (m["id"], r)
    return d, ordem, textos, vaz


_esperada = ["prologo"]
for _c in range(1, 13):
    _esperada += [f"abre{_c}"] + [f"desc{m['id']}" for m in R.MISSOES if m["cap"] == _c and m["id"] in T.DESCOBERTAS] + ([f"fecha{_c}"] if _c < 12 else [])
_erros_t = []
for combo in itertools.product("AB", repeat=5):
    ops = dict(zip(range(1, 6), combo))
    try:
        dl, ordem, textos, vaz = jornada_lendo(ops)
    except AssertionError as e:
        _erros_t.append((combo, "parou", e.args))
        continue
    if ordem != _esperada or vaz or not dl["historia"].get("final") or historia.tela_pendente(dl["historia"]):
        _erros_t.append((combo, ordem[:4], vaz[:3]))
        continue
    for n, a in T.ABERTURAS.items():           # cada parágrafo de decisão saiu na versão da escolha feita
        for p in a["texto"]:
            if isinstance(p, dict) and (p[ops[p["dec"]]] not in textos[f"abre{n}"] or p["B" if ops[p["dec"]] == "A" else "A"] in textos[f"abre{n}"]):
                _erros_t.append((combo, "abre", n))
    sem_walter = ops[5] == "A" and (ops[3] == "B" or ops[4] == "B")
    for m in R.MISSOES:                          # cada missão cumprida mostra o que revelou, na versão jogada
        if m["id"] not in T.DESCOBERTAS:
            continue
        k = m["id"] + ("B" if m.get("decisao") and m.get("variantes") and ops[m["decisao"]] == "B" else "")
        esp = T.DESCOBERTAS_SEM_WALTER[m["id"]] if sem_walter and k in T.DESCOBERTAS_SEM_WALTER else T.DESCOBERTAS[k]
        esp = [p if isinstance(p, str) else p[ops[p["dec"]]] for p in esp]
        if textos.get(f"desc{m['id']}") != esp:
            _erros_t.append((combo, "desc", m["id"]))
    for n, f in T.FECHAMENTOS.items():
        if R.CAPITULOS[n].get("fecho") and textos[f"fecha{n}"][0] != R.CAPITULOS[n]["fecho"]:
            _erros_t.append((combo, "fecho", n))
        for p in f:
            if isinstance(p, dict) and p[ops[p["dec"]]] not in textos[f"fecha{n}"]:
                _erros_t.append((combo, "fecha", n))
confere(not _erros_t, f"telas de texto nas 32 jornadas: prólogo, abertura, o que cada missão revelou, fim de capítulo antes da "
                      f"decisão, na ordem, com o parágrafo da escolha feita e sem entregar o que ainda não aconteceu {_erros_t[:2]}")
_mot = {m["id"] + ("B" if v == "B" else ""): historia.resolver(m, {"escolhas": [{"n": m.get("decisao"), "opcao": v}]})["motivo"]
        for m in R.MISSOES for v in (["A", "B"] if m.get("variantes") else ["A"])}
confere(len(_mot) == 95 and all(_mot[k] == T.MOTIVOS[k] for k in _mot), "as 95 missões escritas têm o motivo contado como parte da história")

# a tela vem antes da missão na página, e a decisão só depois do fim do capítulo
dt = novo()
pt = historia.painel(dt)
confere(pt["tela"]["tipo"] == "prologo" and pt["tela"]["botao"] == "Começar" and pt["prologo"] is None
        and not historia.marcar_lido(dt, "abre1") and historia.marcar_lido(dt, "prologo") and not historia.marcar_lido(dt, "prologo"),
        "iniciar abre o prólogo; só a tela que está esperando pode ser marcada como lida")
pt = historia.painel(dt)
confere(pt["tela"]["chave"] == "abre1" and pt["tela"]["titulo"] == R.CAPITULOS[1]["nome"] and pt["prologo"]["titulo"] == T.PROLOGO["titulo"]
        and pt["capitulos"][0]["abertura"] is None, "depois do prólogo vem a abertura do capítulo 1; o prólogo lido pode ser relido")
historia.marcar_lido(dt, "abre1")
pt = historia.painel(dt)
confere("tela" not in pt and pt["missao"]["id"] == "1.1" and pt["capitulos"][0]["abertura"]["chave"] == "abre1"
        and pt["capitulos"][0]["fechamento"] is None and pt["capitulos"][1]["abertura"] is None,
        "lida a abertura, a missão aparece; na aba Capítulos dá para reler só o que já foi lido")
# história começada antes das telas (sem "lidos"): o que já passou conta como lido
dm = novo()
del dm["historia"]["lidos"]
dm["historia"]["paginas"] = [1]
dm["historia"]["feitas"] = {i: {"medalha": "ouro"} for i in ("1.1", "1.2", "1.3", "1.4", "1.5")}
dm["historia"]["ativa"] = historia._nova_ativa("2.1", 100.0, 10)
historia.estado(dm)
confere(historia.tela_pendente(dm["historia"]) is None and "fecha1" in dm["historia"]["lidos"] and "abre2" in dm["historia"]["lidos"],
        "história começada antes da versão nova não abre de uma vez as telas do que já passou")

# --- 17/12 15h (usuário: "ao fim de cada capítulo, gerar um card que fica guardado no app com um resumo do capítulo...
# com a silhueta do animal mais em evidência"): cards de capítulo
confere(set(T.CARTOES) == set(range(1, 13)) and all(x["animal"].startswith("Animals.Types.") and x["texto"] for x in T.CARTOES.values())
        and all(any(historia._casa(m["especie"], x["animal"]) for m in R.MISSOES if m["cap"] == n) for n, x in T.CARTOES.items()),
        "cards: um por capítulo, com a silhueta de um animal que aparece nas missões daquele capítulo")
confere(all(R.DECISOES[p_["dec"]]["cap"] <= n for n, x in T.CARTOES.items() for p_ in x["texto"] if isinstance(p_, dict)),
        "cards: o resumo só cita decisão tomada até aquele capítulo")
dc = novo()
hc = dc["historia"]
confere(not any(x["tem"] for x in historia.painel(dc)["cartoes"]) and len(historia.painel(dc)["cartoes"]) == 12, "cards: nenhum no começo; 12 lugares")
for _ in range(60):
    tp_ = historia.tela_pendente(hc)
    if tp_ == "fecha1":
        break
    if tp_:
        historia.marcar_lido(dc, tp_)
        continue
    mm = historia.missao_atual(hc)
    historia.avaliar(dc, abate(mm["especie"], calibre=mm["calibre"], zona_tipo="Eating")) if mm["id"] == "1.5" else cumprir(dc)
confere(historia.tela_pendente(hc) == "fecha1" and not historia.painel(dc)["cartoes"][0]["tem"]
        and T.CARTOES[1]["texto"][0] not in json.dumps(historia.painel(dc), ensure_ascii=False),
        "cards: o do capítulo 1 não aparece antes de o fim do capítulo ser lido")
historia.marcar_lido(dc, "fecha1")
c1 = historia.painel(dc, {"grupo": lambda t: "cervo"})["cartoes"][0]
confere(c1["tem"] and c1["nome"] == R.CAPITULOS[1]["nome"] and c1["animal"] == T.CARTOES[1]["animal"] and c1["texto"] == T.CARTOES[1]["texto"]
        and sum(c1["medalhas"].values()) == 5 and c1["dia"] == 10 and c1["grupo"] == "cervo" and not historia.painel(dc)["cartoes"][1]["tem"],
        "cards: lido o fim do capítulo 1, o card aparece com silhueta, resumo, medalhas e dia; o do 2 continua fechado")
dfim, _ = jornada({1: "B", 2: "A", 3: "A", 4: "B", 5: "A"})
hf = dfim["historia"]
hf["lidos"] += [f"fecha{n}" for n in range(1, 12)]
cf = historia.painel(dfim)["cartoes"]
confere(all(x["tem"] for x in cf) and T.CARTOES[3]["texto"][1]["B"] in cf[2]["texto"] and T.CARTOES[3]["texto"][1]["A"] not in cf[2]["texto"]
        and T.CARTOES[10]["texto"][1]["B"] in cf[9]["texto"], "cards: o resumo acompanha as escolhas feitas na jornada")
confere(cf[11]["final"] == R.FINAIS[2]["titulo"] and cf[11]["grande"] == {"peso_kg": 120.0, "pontos": 401.0, "medalha": "platina"},
        "cards: o do capítulo 12 leva o nome do final e a medalha de verdade do grande do lago")
historia.recomecar(dfim)
cr = historia.painel(dfim)["cartoes"]
confere(all(x["tem"] and x["de_antes"] for x in cr) and cr[11]["final"] == R.FINAIS[2]["titulo"], "cards: continuam guardados depois de recomeçar a história")
json.dumps(historia.painel(dfim))

# --- versão 3 da história: jornada da versão antiga volta para a capa; nomes de quem pede
dv = {"dia_jogo": 4, "historia": {"versao": 2, "iniciada": 50.0, "ativa": {"id": "4.2"}, "feitas": {"1.1": {"medalha": "ouro"}}, "lidos": ["prologo"],
                                   "hall": {"finais": [3], "medalhas": {}, "trofeus": [1], "jornadas": 1, "especiais": []}, "divida": 120,
                                   "pagamentos": [{"id": "h1", "status": "concluida", "creditos": 600}, {"id": "h2", "status": "paga", "creditos": 700}]}}
pv = historia.painel(dv)
hv = dv["historia"]
confere(pv["iniciada"] is False and pv["reescrita"] is True and hv["versao"] == historia.VERSAO and hv["feitas"] == {} and hv["hall"]["finais"] == []
        and [x["id"] for x in hv["pagamentos"]] == ["h1"] and hv["divida"] == 120,
        "história reescrita: jornada da versão antiga volta para a capa, e o que o Earl devia continua a pagar")
historia.iniciar(dv, dia=4, copia="/tmp/c")
confere(historia.painel(dv)["reescrita"] is False and dv["historia"]["ativa"]["id"] == "1.1", "história reescrita: o aviso some ao começar de novo")
dv2 = novo()
historia.estado(dv2)
confere(dv2["historia"]["iniciada"] and dv2["historia"]["versao"] == historia.VERSAO, "jornada da versão nova não é mexida")
confere(historia.nome_agente(historia.MISSAO["9.1"]) == "Adestradora" and historia.nome_agente(historia.MISSAO["2.2"]) == "Adestrador"
        if historia.MISSAO["9.1"]["agente"] == historia.MISSAO["2.2"]["agente"] == "adestrador" else False,
        "no Texas quem cuida dos cães é a adestradora")
# o círculo das missões do animal certo acompanha o território do bando dele
dg = novo()
dg["historia"]["lago"] = {"grande": 1, "circulo": {"x": 111.0, "y": 222.0, "raio_m": 1400}}
confere(historia.resolver(historia.MISSAO["12.8"], dg["historia"])["circulo"] == {"x": 111.0, "y": 222.0, "raio_m": 1400}
        and historia.resolver(historia.MISSAO["10.6"], dg["historia"])["circulo"]["raio_m"] == 1400
        and historia.resolver(historia.MISSAO["12.6"], dg["historia"])["circulo"] == historia.MISSAO["12.6"]["circulo"],
        "o grande e o herdeiro: o círculo da missão é o território do bando do animal escolhido")
confere(sorted(i for i, m in historia.MISSAO.items() if m["cond"].get("estrutura") or m["cond"].get("torre")) == ["11.5", "12.5", "3.2", "5.6", "7.1", "7.5"]
        and historia.MISSAO["12.7"]["cond"] == {"o_grande": True, "dist_max": 80} and historia.MISSAO["12.8"]["cond"].get("o_grande")
        and historia.MISSAO["10.6"]["cond"].get("o_herdeiro") and not any(m["tipo"] == "final" for m in R.MISSOES),
        "roteiro: missões de torre e de estrutura, o grande do lago na 12.7 e na 12.8, o herdeiro na 10.6")

# 17/12 12h51 (usuário): "Ajuste o projeto para não ter voz então. Fica só texto"
_js = open(os.path.join(os.path.dirname(AQUI), "bridge", "web", "historia.js"), encoding="utf-8").read()
# 21/12 16h20 (usuário escolheu "narração da história" entre os usos da chave do Gemini): volta o botão Ouvir, mas só com a
# voz do Gemini e só quando a narração está ligada com chave. A voz do aparelho continua fora.
confere(not any(x in _js for x in ("speechSynthesis", "HS3.falar", "hiDizer")),
        "aba História: nada de leitura pela voz do aparelho")
confere("if (!hiNarra || !chave) return \"\";" in _js and "/api/narracao?chave=" in _js,
        "aba História: o botão Ouvir só aparece com a narração ligada e toca o áudio que vem do PC")

# 19/12 (melhoria 3): missão de noite usa a hora da MORTE (ticks do jogo), não a hora em que o app recebeu o abate
DIA_T = 86400 * 10 ** 7
mn = next(m for m in R.MISSOES if m["tipo"] == "abate" and (m.get("cond") or {}).get("noite"))
ev_n = {"especie": mn["especie"], "hora_jogo": 6.6, "morte_ticks": 700 * DIA_T + int(DIA_T * 4.9 / 24)}
confere(abs(historia.hora_abate(ev_n) - 4.9) < 0.01 and "Não foi de noite" not in historia.faltas(mn, ev_n),
        f"{mn['id']}: morreu às 4h54 e o app recebeu às 6h36: vale como noite")
confere("Não foi de noite" in historia.faltas(mn, {"especie": mn["especie"], "hora_jogo": 22.0, "morte_ticks": 700 * DIA_T + int(DIA_T * 12 / 24)}),
        f"{mn['id']}: morreu ao meio-dia: não vale, mesmo recebido de noite")
confere("Não foi de noite" in historia.faltas(mn, {"especie": mn["especie"], "hora_jogo": 12.0}), "sem os ticks: usa a hora de antes")

# 19/12 (melhoria 1): marcação muda virou aviso + Quase valeu
mm = next(m for m in R.MISSOES if m["tipo"] == "marcar" and (m.get("cond") or {}).get("noite") and not (m.get("cond") or {}).get("casal"))
dm = novo()
dm["historia"]["ativa"] = historia._nova_ativa(mm["id"], 100.0, 10)
dm["marcados"] = {"77": {"sexo": 0, "reserva": mm["nivel"]}}
r = historia.avaliar(dm, {"tipo": "marcado", "id": 77, "especie": mm["especie"], "ts": time.time() + 5, "hora": 12.0})
confere(r == "nao_contou" and dm["historia"]["quase"][-1]["faltou"] == "Não foi de noite" and "Não foi de noite" in historia.linha_hud(dm),
        f"{mm['id']}: marcar de dia avisa, entra no Quase valeu e aparece na linha do jogo")

# 19/12 21h53: círculo da missão no mapa principal
_dc = novo()
_dc["historia"]["ativa"] = None
confere(historia.circulo_mapa(_dc) is None, "mapa principal: sem missão, sem círculo")
_dc["historia"]["ativa"] = historia._nova_ativa("1.3", 100.0, 10)
_cc = historia.circulo_mapa(_dc)
confere(_cc == {"id": "1.3", "titulo": historia.MISSAO["1.3"]["titulo"], "nivel": "Colorado_BlockOut", "x": -74500, "y": -37000, "raio_m": 1200},
        f"mapa principal: 1.3 manda o mesmo círculo do minimapa ({_cc})")
_dc["historia"]["pausada"] = True
confere(historia.circulo_mapa(_dc) is None, "mapa principal: história pausada tira o círculo")

# 19/12 22h55: distância corrigida pela bala do save sobe a medalha da 1.1 (coelhos a 33 e 57 m, gravados como 7 m)
_dr = novo()
_dr["historia"]["feitas"]["1.1"] = {"id": "1.1", "dia": 41, "medalha": "prata", "extras": ["sem_alerta"], "ajuda": False,
                                    "itens": [{"id": 1, "distancia_m": 6.6}, {"id": 2, "distancia_m": 7.4}]}
_dr["historia"].setdefault("confianca", {})["earl"] = 32
_mr = historia.revisar_distancias(_dr, {1: 32.7, 2: 56.7})
_f11 = _dr["historia"]["feitas"]["1.1"]
confere(_mr == [("1.1", "prata", "ouro")] and _f11["medalha"] == "ouro" and _f11["extras"] == ["sem_alerta", "dist_30"]
        and _f11["distancia_m"] == 56.7 and _dr["historia"]["confianca"]["earl"] == 36,
        f"1.1: coelhos a mais de 30 m de verdade: prata vira ouro ({_mr})")
confere(historia.revisar_distancias(_dr, {1: 32.7, 2: 56.7}) == [], "revisar de novo não muda nada")
_dr["historia"]["feitas"]["1.1"].update({"medalha": "ouro", "extras": ["sem_alerta", "dist_30"]})
confere(historia.revisar_distancias(_dr, {1: 5, 2: 6}) == [] and _dr["historia"]["feitas"]["1.1"]["medalha"] == "ouro",
        "medalha ganha nunca desce")

# 20/12 (usuário: "tire a condição de no mesmo dia do jogo em que começou"): nenhuma missão nova pede o mesmo dia
confere(not [m["id"] for m in R.MISSOES if "mesmo_dia" in (m.get("extras") or [])]
        and not [m["id"] for m in R.MISSOES for v in (m.get("variantes") or {}).values() if "mesmo_dia" in (v.get("extras") or [])],
        "extras: nenhuma missão pede 'no mesmo dia do jogo'")
confere(all(k in R.EXTRAS for m in R.MISSOES for k in (m.get("extras") or [])), "extras: todos têm texto")
_m13 = historia.MISSAO["1.3"]
confere(historia._extra_ok("marca_100", {"dist_marcas": [140.2, 210.0]}, 1, _m13)
        and not historia._extra_ok("marca_100", {"dist_marcas": [140.2, 60.0]}, 1, _m13)
        and not historia._extra_ok("marca_100", {}, 1, _m13), "extra: marcando de 100 m ou mais")
_m12 = historia.MISSAO["1.2"]
confere(historia._extra_ok("cao", {}, 1, _m12, {"agora": {"cao": True}}) and not historia._extra_ok("cao", {}, 1, _m12, {"agora": {}}),
        "extra: rastro com o cão em campo ao fechar")
confere(historia._extra_ok("dist_100", {"itens": [{"distancia_m": 120}]}, 1) and not historia._extra_ok("dist_100", {"itens": [{"distancia_m": 80}]}, 1),
        "extra: a 100 m ou mais")

# 20/12: extra no singular quando a missão pede um animal só
confere(historia.extra_txt("um_tiro", historia.MISSAO["2.5"]) == "Um tiro só" and historia.extra_txt("um_tiro", historia.MISSAO["1.4"]) == "Um tiro só em cada animal",
        "extra: 'Um tiro só' na missão de 1 animal; 'em cada animal' na de 2")

# 20/12 22h44: mira, ponta do cano e bipé pelo objetivo da missão
import historia_app as _ha
_A = "Cosmetics.Weapons.Attachments."
_acs = [{"id": "m1", "nome": "R3 3-9x40 Riflescope", "tipo": _A + "Scope.Type.Normal", "preco": 899},
        {"id": "m2", "nome": "R5 6-18x50 Riflescope", "tipo": _A + "Scope.Type.Normal", "preco": 1949},
        {"id": "m3", "nome": "Elite 4500 1-4x24 Riflescope", "tipo": _A + "Scope.Type.Normal", "preco": 499},
        {"id": "s1", "nome": "HS Silencer 1", "tipo": _A + "FrontBarrel.Suppressor", "preco": 1000},
        {"id": "s4", "nome": "HS Silencer 4", "tipo": _A + "FrontBarrel.Suppressor", "preco": 3000},
        {"id": "f1", "nome": "HS Muzzle Brake 1", "tipo": _A + "FrontBarrel.MuzzleBrake", "preco": 800},
        {"id": "b1", "nome": "Bipod", "tipo": _A + "UnderBarrel.Bipod", "preco": 1300}]
_rif = [_A + "Scope", _A + "FrontBarrel", _A + "UnderBarrel"]
_pa = lambda m, tem=("m1", "m2", "m3", "s1", "s4", "f1", "b1"), cp=_rif, mont=None: {x["nome_encaixe"]: x["id"] for x in _ha.plano_acessorios(m, cp, _acs, set(tem), mont)}
confere(_pa({"extras": ["dist_100", "sem_alerta"], "meta": 3, "arma_txt": "Rifle de ferrolho .22-250 Rem"}) == {"Mira": "m2", "Ponta do cano": "s4", "Bipé": "b1"},
        "acessórios: tiro longo sem alerta = maior aumento, melhor silenciador e bipé")
confere(_pa({"extras": ["dist_30"], "meta": 1, "arma_txt": "Rifle .22 LR"}) == {"Mira": "m3", "Ponta do cano": "", "Bipé": ""},
        "acessórios: tiro perto = pouco aumento, sem nada no cano e sem bipé")
confere(_pa({"extras": ["um_tiro"], "meta": 1, "arma_txt": "Rifle de ferrolho .300 Win", "calibre": "Inventory.Ammo.Bullet.300.Win"}) == {"Mira": "m1", "Ponta do cano": "f1", "Bipé": ""},
        "acessórios: calibre forte = freio de boca; aumento médio")
confere(_pa({"extras": ["sem_alerta"], "meta": 1, "arma_txt": "Espingarda calibre 12"}, cp=[_A + "Scope", _A + "FrontBarrel"]) == {"Mira": "", "Ponta do cano": "s4"},
        "acessórios: espingarda sem mira")
confere(_pa({"extras": ["sem_alerta"], "meta": 1, "arma_txt": "Rifle de ferrolho .243 Win"}, tem=("m1",)) == {"Mira": "m1", "Ponta do cano": "s4", "Bipé": ""},
        "acessórios: o que você não tem vem da loja (o melhor)")
confere(_pa({"extras": [], "meta": 1, "arma_txt": "Arco recurvo"}, cp=[_A + "Scope"]) == {}, "acessórios: arco fica com a mira de pinos")

# 21/12 10h17: linha comprida da história: a continuação vai marcada com "c" (o mod junta no mesmo objetivo)
_ql = historia._quebrar("História: Abata 2 perdizes-chukar com espingarda calibre 12: em voo")
confere(len(_ql) == 2 and all(len(x) <= historia.HUD_LETRAS for x in _ql), f"linha do jogo quebra em palavra inteira ({_ql})")
_dq = {"historia": {"ativa": {"id": "1.1"}, "hud": {"texto": "x" * 30 + " " + "y" * 40, "ts": time.time()}, "iniciada": 1, "feitas": {}}}
_ma = historia.missao_ativa
historia.missao_ativa = lambda dd: historia.MISSAO["1.1"]
try:
    _lq = historia.linha_hud(_dq).split("\n")
finally:
    historia.missao_ativa = _ma
confere(len(_lq) == 2 and _lq[0].split("\t")[-1] == "0" and _lq[1].split("\t")[-1] == "c" and "<Progress>" in _lq[0] and "<Progress>" not in _lq[1],
        f"linha do jogo: continuação marcada com c ({_lq})")

print("FALHAS:", len(falhas))
sys.exit(1 if falhas else 0)
