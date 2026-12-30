"""Testes do servidor do app (04/12/2026). Roda antes de cada versão (CI).

Sobe o app de verdade (bridge/companion.py) numa pasta temporária, com um jogo de mentira (state.json e
events.jsonl), e confere:
- o cadeado do app: reentrante e com espera limitada (acquire com timeout) em outra linha;
- respostas pedidas com o cadeado na mão só saem pela rede depois de soltá-lo;
- as rotas principais da página respondem (GET e POST);
- o estado guardado por 0,9 s é refeito quando chega evento do jogo;
- os pagamentos que o app manda ao mod têm referência única (a fixa só pagava a 1ª vez na sessão).
Nada aqui fala com o jogo.

uso: python tools/teste_servidor.py        (sai com código 1 se algo quebrar)
"""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


tmp = tempfile.mkdtemp(prefix="teste_servidor_")
app = os.path.join(tmp, "app")
shutil.copytree(os.path.join(RAIZ, "bridge"), app, ignore=shutil.ignore_patterns("__pycache__", "voz", "*.json"))
for nome in os.listdir(os.path.join(RAIZ, "bridge")):
    if nome.endswith(".json") and nome not in ("config.json", "dados_hs3.json", "censo_hs3.json"):
        shutil.copy2(os.path.join(RAIZ, "bridge", nome), os.path.join(app, nome))
shutil.copy2(os.path.join(RAIZ, "bridge", "web", "pinturas", "pinturas.json"), os.path.join(app, "web", "pinturas", "pinturas.json"))   # 22/12
mod = os.path.join(tmp, "mod")
os.makedirs(mod)
with open(os.path.join(app, "config.json"), "w", encoding="utf-8") as f:
    json.dump({"pasta_mod": mod, "abrir_navegador": False}, f)
with open(os.path.join(mod, "mapa_Colorado_BlockOut.json"), "w", encoding="utf-8") as f:
    json.dump({"nivel": "Colorado_BlockOut", "pixels": 8192, "tamanho_mundo": 1224200.0}, f)
with open(os.path.join(mod, "state.json"), "w", encoding="utf-8") as f:
    json.dump({"ok": True, "mapa": "Colorado_BlockOut", "mapa_caminho": "/HS3DefaultMaps/Maps/Colorado/Colorado_BlockOut",
               "pos": {"x": 466129.0, "y": -29151.0, "z": -54563.0}, "yaw": 0, "hora": 10.0, "slot": "SAVESLOT_9"}, f)
sys.path.insert(0, app)
os.chdir(app)
servidor = None
try:
    import companion  # noqa: E402

    k = companion.Companion()
    k.avisar = lambda *a, **kw: None
    companion.APP = k
    k.ler_estado()

    # --- cães (09/12: até 3 cães, ferimento e cansaço)
    _avisos = []
    k.avisar = lambda *a, **kw: _avisos.append(a[0] if a else "")
    _est_antes = k.estado
    _c1 = {"id": "a", "nome": "Bob", "raca": "Companion.Type.Retriever.Labrador", "ferido": 0, "energia": 1.0}
    _c2 = {"id": "b", "nome": "Rex", "raca": "Companion.Type.Bayer.CoonHound", "ferido": 0, "energia": 0.5}
    k.estado = dict(_est_antes or {}, cao=_c1, caes=[_c1, _c2])
    confere([c["nome"] for c in k.caes_em_campo()] == ["Bob", "Rex"], "cães: lista dos cães em campo")
    confere([e["k"] for e in k.cao_especiais()] == ["Retrieve", "Baying"], "cães: um botão especial por tipo de cão")
    k.vigiar_caes()
    confere(not _avisos, "cães: sem ferimento, sem aviso")
    _c2["ferido"] = 2
    k.vigiar_caes()
    confere(len(_avisos) == 1 and "Rex" in _avisos[0] and "direita" in _avisos[0], "cães: avisa quando um cão se machuca")
    k.vigiar_caes()
    confere(len(_avisos) == 1, "cães: o aviso do ferimento sai uma vez só")
    k.estado = dict(_est_antes or {}, cao=dict(_c1, energia=0.1))
    confere(k.caes_em_campo()[0]["nome"] == "Bob", "cães: estado antigo (só 'cao') ainda funciona")
    k.estado = _est_antes
    k.avisar = lambda *a, **kw: None
    # --- jogo atualizado: lê os dados de novo sozinho, uma vez (09/12)
    _env, _cmd = k.enviar_comando, []
    _emr = k.em_reserva
    k.enviar_comando = lambda l: _cmd.extend(l) or True
    k.em_reserva = lambda: True
    _cp_antes = k.dados.get("compat")
    k.dados["compat"] = {"impressao": "x1", "autoteste_impressao": "x1", "precisa_reler": True, "mudou_em": time.time() + 999}
    k._compat_visto = time.time()
    k._reler_desde = time.time() - 60
    k.vigiar_compat()
    confere("exportar_dados" not in _cmd, "jogo atualizado: não relê logo ao entrar na reserva")
    k._reler_desde = time.time() - 200
    k.vigiar_compat()
    confere(_cmd.count("exportar_dados") == 1, "jogo atualizado: relê os dados sozinho 3 min depois de entrar")
    k.vigiar_compat()
    confere(_cmd.count("exportar_dados") == 1, "jogo atualizado: relê uma vez só")
    k._reserva_desde = (k.nivel(), time.time())       # o marcador de "descobrir zonas" (tupla) não atrapalha
    k.dados["compat"]["releitura_pedida"] = None
    k._reler_desde = time.time() - 200
    k.vigiar_compat()
    confere(_cmd.count("exportar_dados") == 2, "jogo atualizado: convive com a opção de descobrir zonas no mapa do jogo")
    k.enviar_comando, k.em_reserva = _env, _emr
    if _cp_antes is None:
        k.dados.pop("compat", None)
    else:
        k.dados["compat"] = _cp_antes
    import mapa as _mapa
    confere(_mapa.descrever_poi("DA_CO_DogHandler_MapIconData") == ("npc", "Adestrador de cães"),
            "mapa: o adestrador de cães (09/12) é agente, com nome em português e viagem rápida")

    # --- cadeado
    with k.lock:
        with k.lock:
            confere(k.lock.meu(), "cadeado reentrante: pegar duas vezes na mesma linha não trava")
    confere(not k.lock.meu(), "cadeado solto depois dos dois 'with'")
    resultado = {}

    def outra_linha():
        resultado["pegou"] = k.lock.acquire(timeout=0.2)
        if resultado["pegou"]:
            k.lock.release()
    with k.lock:
        t = threading.Thread(target=outra_linha)
        t.start()
        t.join()
    confere(resultado.get("pegou") is False, "outra linha espera no máximo o tempo pedido (acquire com timeout)")

    # --- resposta pedida com o cadeado na mão sai só depois
    class Falso(companion.Handler):
        def __init__(self):
            self.enviado = []

        def _enviar(self, *p):
            self.enviado.append((p, k.lock.meu()))
    h = Falso()

    def rota():
        with k.lock:
            return h.responder(200, {"a": 1})
    h._com_adiado(rota)
    confere(len(h.enviado) == 1 and h.enviado[0][1] is False, "resposta com o cadeado na mão sai pela rede depois de soltá-lo")
    h2 = Falso()
    h2._com_adiado(lambda: h2.responder(200, {"a": 1}))
    confere(len(h2.enviado) == 1, "resposta sem cadeado sai direto")

    # --- servidor de verdade
    servidor = companion.Servidor(("127.0.0.1", 0), companion.Handler)
    porta = servidor.server_address[1]
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{porta}"

    def get(caminho):
        with urllib.request.urlopen(base + caminho, timeout=20) as r:
            return r.status, r.read()

    def post(caminho, corpo):
        req = urllib.request.Request(base + caminho, data=json.dumps(corpo).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()

    for caminho in ("/api/ping", "/api/estado", "/api/pois", "/api/cacadas_extra", "/api/carreira", "/api/zonas_ocupadas", "/api/abates", "/api/trofeus", "/api/trofeus_vistos",
                    "/api/zonas", "/api/progresso", "/api/placar", "/album", "/"):
        try:
            st, corpo = get(caminho)
            ok = st == 200 and len(corpo) > 0
            if ok and caminho.startswith("/api/"):
                json.loads(corpo)
        except Exception as e:
            ok = False
            print("   ", caminho, e)
        confere(ok, f"GET {caminho} responde")
    # --- 09/12: contrato aceito e terminado com o modo imersão ligado paga 25% a mais
    _env_ant, _em_ant, _linhas = k.enviar_comando, k.em_reserva, []
    k.enviar_comando = lambda l: _linhas.extend(l) or True
    k.em_reserva = lambda: True
    _mi = {"id": "imr1", "status": "concluida", "creditos": 1000, "reputacao": 10, "imersao": True, "titulo": "t", "contados": []}
    _mn = {"id": "imr2", "status": "concluida", "creditos": 1000, "reputacao": 10, "titulo": "t2", "contados": []}
    k.dados["missoes"] += [_mi, _mn]
    k.cfg["limite_diario_creditos"] = 10 ** 7
    k.dados.setdefault("pagamentos_dia", {})
    try:
        k.pagar_pendentes()
        confere(_mi.get("creditos_pagos") == 1250 and _mi.get("bonus_imersao") == 250 and _mn.get("creditos_pagos") == 1000,
                f"modo imersão: contrato paga 25% a mais ({_mi.get('creditos_pagos')} e {_mn.get('creditos_pagos')})")
    finally:
        k.enviar_comando, k.em_reserva = _env_ant, _em_ant
        k.dados["missoes"] = [m for m in k.dados["missoes"] if m["id"] not in ("imr1", "imr2")]
    # --- 22/12: a sede do jogo (L_Hub) não é reserva na loja de licenças, e o recorde sai com o nome da arma, não o código
    import extras as _ex
    _ll = _ex.licencas_loja(None, {"L_Hub": {"permitidas": ["Animals.Types.Wolf.Gray"]}}, None, lambda t: t, False)
    confere(_ll["reservas"] == [], "licenças: a sede não aparece como reserva")
    confere(k.nome_da_arma("ID_Browning_BAR_Zenith") == "Browning BAR Zenith", "recorde: nome da arma sem o código do jogo")
    # --- 09/12: modo imersão esconde bichos (zonas com bicho, bandos, Espreita) e paga 25% a mais
    k.cfg["imersao"] = True
    try:
        _z = json.loads(get("/api/zonas_ocupadas")[1])
        _e = json.loads(get("/api/espreita_opcoes")[1])
        _b = json.loads(get("/api/bandos")[1])
        confere(_z.get("zonas") == [] and _z.get("imersao") and not _e.get("ok") and "raiz" in (_e.get("erro") or "") and _b == [],
                "modo imersão: sem zonas com bicho, sem bandos e sem Espreita")
        _pl = json.loads(get("/api/placar")[1])
        confere(_pl.get("ativo") is False, "placar: sem aceite a aba pede o aceite (nada vai para a nuvem)")
    finally:
        k.cfg["imersao"] = False
    try:                                   # 07/12: filtro "só missões ativas" da camada Manejo
        st, corpo = get("/api/manejo_mapa")
        confere(st == 200 and isinstance(json.loads(corpo).get("missoes"), list), "GET /api/manejo_mapa traz as espécies das missões")
    except Exception as e:
        confere(False, f"GET /api/manejo_mapa traz as espécies das missões ({e})")
    try:
        st, corpo = post("/api/novidade_vista", {"id": "teste"})
        confere(st == 200, "POST /api/novidade_vista responde")
    except Exception as e:
        confere(False, f"POST /api/novidade_vista responde ({e})")
    # --- 26/12: painel dentro do jogo (opções e o que a página pergunta) e o carro pelo botão do mapa, com a regra do F8
    try:
        _cf = json.loads(get("/api/estado")[1])["config"]
        confere(_cf.get("painel_no_jogo") is True and _cf.get("visual_pc") == "" and not [c for c in _cf if "mini" in c or "mapa_tecla" in c],
                "painel dentro do jogo: ligado de fábrica; mapa e mini-mapa não existem mais")
        confere(not k.configurar("mapa_tecla", "M").get("ok") and not k.configurar("minimapa", True).get("ok"), "mapa e mini-mapa no jogo: opções recusadas")
        confere(k.configurar("visual_pc", "cabana")["ok"] and k.cfg["visual_pc"] == "cabana"
                and not k.configurar("visual_pc", "../x").get("ok") and not k.configurar("visual_pc", 3).get("ok"), "o visual do app do PC fica guardado para o painel do jogo")
        confere(k.configurar("painel_no_jogo", False)["ok"] and k.painel_no_jogo_ligado() is False and k.configurar("painel_no_jogo", True)["ok"] and k.painel_no_jogo_ligado() is True,
                "painel dentro do jogo: liga e desliga em Ajustes")
        confere(k.print_jogo().get("ok") is False, "print da tela: sem o jogo na frente não tira")
        import tempfile as _tf
        with _tf.TemporaryDirectory() as _pasta:
            _alvo, _erros = os.path.join(_pasta, "c.json"), []

            def _grava(i):
                try:
                    for _ in range(40):
                        companion.salvar_json(_alvo, {"n": i, "texto": "x" * 2000})
                except Exception as e:
                    _erros.append(repr(e))
            _linhas_g = [threading.Thread(target=_grava, args=(i,)) for i in range(6)]
            [t.start() for t in _linhas_g]
            [t.join() for t in _linhas_g]
            confere(not _erros and "n" in json.load(open(_alvo, encoding="utf-8")), "gravações ao mesmo tempo do mesmo arquivo não se atropelam")
        import mochila_jogo
        _mj_ant, _salvar_ant, _gravou = getattr(k, "_mj", None), k.salvar_cfg_protecao, []
        k.salvar_cfg_protecao = lambda: _gravou.append(1)
        k._mj = mochila_jogo.Controle(None, lambda: None, lambda: True, lambda: True, lambda t: None)
        k.cfg.pop("painel_aba", None)
        for _aba in ("contratos", "contratos", "mapa", "ajustes", "x');alert('", None):
            k.mochila_jogo_pedido("aba", _aba)
        confere(k.cfg.get("painel_aba") == "contratos" and _gravou == [1], "painel no jogo: o app guarda a aba em que você parou (uma gravação por troca; só as do painel)")
        k.cfg["painel_aba"] = "manejo"
        confere(k._mj_aba() is None, "painel no jogo: aba guardada que saiu do jogo não vale")
        k._mj, k.salvar_cfg_protecao = _mj_ant, _salvar_ant
        k.cfg.pop("painel_aba", None)
        _pa_ant = k.protecao_ativa
        k.protecao_ativa = lambda: True
        confere(k.painel_no_jogo_ligado() is False, "com anti-trapaça no jogo, nada é desenhado dentro dele")
        k.protecao_ativa = _pa_ant
        k.cfg["visual_pc"] = ""
        _env_ant, _em_ant, _pv_ant, _est_ant, _linhas = k.enviar_comando, k.em_reserva, k.ponto_viagem_perto, k.estado, []
        k.enviar_comando = lambda l: _linhas.extend(l) or True
        k.em_reserva = lambda: True
        # 26/12: a mochila pedida ao entrar na reserva é pedida de novo até a leitura chegar (o mod não lê nos 1os 90 s)
        _cj_ant, _lida_falsa = k.cache.json, {"ts": time.time() - 600, "itens": [1]}
        k.cache.json = lambda cam, pad: _lida_falsa if cam.endswith("mochila.json") else _cj_ant(cam, pad)
        k.estado = {"mapa": "Colorado_BlockOut"}
        k._reserva_vista = None
        k.vigiar_entrada_reserva()
        confere(k._reserva_entrou_em > 0 and not _linhas, "mochila ao entrar na reserva: espera o jogo carregar antes de pedir")
        k._mochila_entrada_em = time.time() - 1
        k.vigiar_entrada_reserva()
        confere(_linhas == ["mochila ler", "mochila armas"] and k._mochila_entrada_em, "mochila ao entrar na reserva: pede e marca para pedir de novo")
        del _linhas[:]
        k._mochila_entrada_em = time.time() - 1
        k.vigiar_entrada_reserva()
        confere(_linhas == ["mochila ler"] and k._mochila_entrada_em, "mochila ao entrar na reserva: leitura velha, pede de novo (só a mochila)")
        del _linhas[:]
        _lida_falsa["ts"] = time.time()
        k._mochila_entrada_em = time.time() - 1
        k.vigiar_entrada_reserva()
        confere(not _linhas and k._mochila_entrada_em is None, "mochila ao entrar na reserva: a leitura chegou, para de pedir")
        k._reserva_entrou_em, k._mochila_entrada_em = 0, time.time() - 1
        k.vigiar_entrada_reserva()
        confere("mochila ler" in _linhas and k._mochila_entrada_em is None, "mochila com o app aberto depois do jogo: pede uma vez só")
        k._reserva_entrou_em, k._mochila_entrada_em = time.time() - 400, time.time() - 1
        _lida_falsa["ts"] = time.time() - 900
        k.vigiar_entrada_reserva()
        confere(k._mochila_entrada_em is None, "mochila ao entrar na reserva: desiste depois de 5 min")
        k.cache.json = _cj_ant
        del _linhas[:]
        k.estado = {"pos": {"x": 1000.0, "y": 2000.0}, "yaw": 0}
        try:
            k.ponto_viagem_perto = lambda pos: ("Acampamento", 250.0)
            _r1 = json.loads(post("/api/carro", {"aqui": True})[1])
            k.ponto_viagem_perto = lambda pos: ("Acampamento", 20.0)
            _r2 = json.loads(post("/api/carro", {"aqui": True})[1])
            confere(not _r1["ok"] and "250 m" in _r1["erro"] and _r2["ok"] and _linhas == ["carro 1000 3000"], f"carro pelo mapa: só perto de um ponto de viagem ({_linhas})")
        finally:
            k.enviar_comando, k.em_reserva, k.ponto_viagem_perto, k.estado = _env_ant, _em_ant, _pv_ant, _est_ant
    except Exception as e:
        confere(False, f"painel no jogo e carro pelo mapa ({e})")
    confere(not k.lock.meu(), "cadeado solto depois dos pedidos")

    # 08/12 (revisão): pedido de ação vindo de outro site (o navegador manda Origin) é recusado; do próprio app, não
    def post_de(origem):
        req = urllib.request.Request(base + "/api/novidade_vista", data=b'{"id":"teste"}', method="POST",
                                     headers={"Content-Type": "text/plain", "Origin": origem})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
    confere(post_de("http://site-qualquer.example") == 403, "POST com Origin de outro site: 403")
    confere(post_de(base) == 200, "POST com Origin do próprio app: 200")

    # 08/12 (revisão): dados do jogador gravados compactos; arquivo estragado volta da cópia do dia, e o estragado fica guardado
    pasta_d = os.path.join(tmp, "dados_teste")
    os.makedirs(os.path.join(pasta_d, "backup"))
    arq = os.path.join(pasta_d, "dados_hs3.json")
    dados_antes, companion.DADOS_PATH = companion.DADOS_PATH, arq
    censo_antes, companion.CENSO_PATH = companion.CENSO_PATH, os.path.join(pasta_d, "censo_hs3.json")
    try:
        companion.salvar_json(arq, {"abates": [{"id": 1}], "censo": {"x": 1}, "texto": "ação"})
        cru = open(arq, encoding="utf-8").read()
        confere("\n" not in cru and json.loads(cru) == {"abates": [{"id": 1}], "texto": "ação"}, "dados gravados compactos e sem o censo")
        confere(companion.abrir_dados(arq)["abates"] == [{"id": 1}], "dados bons abrem normalmente")
        with open(os.path.join(pasta_d, "backup", "dados_hs3_2026-12-01.json"), "w", encoding="utf-8") as f:
            json.dump({"abates": [{"id": "velho"}]}, f)
        with open(os.path.join(pasta_d, "backup", "dados_hs3_2026-12-07.json"), "w", encoding="utf-8") as f:
            json.dump({"abates": [{"id": "copia"}]}, f)
        with open(arq, "w", encoding="utf-8") as f:
            f.write('{"abates": [{"id": 1}')                      # cortado no meio
        d = companion.abrir_dados(arq)
        confere(d.get("abates") == [{"id": "copia"}], f"dados estragados: volta a cópia do dia mais nova ({d})")
        confere(any(".estragado_" in n for n in os.listdir(pasta_d)), "dados estragados: o arquivo ruim fica guardado ao lado")
        confere(companion.abrir_dados(os.path.join(pasta_d, "nao_existe.json")) == {}, "sem arquivo (primeira vez): começa vazio")
    finally:
        companion.DADOS_PATH, companion.CENSO_PATH = dados_antes, censo_antes

    # pedidos ao mesmo tempo (PC + celular) com o ciclo do app rodando
    erros = []

    def martelar():
        for _ in range(15):
            try:
                get("/api/estado")
            except Exception as e:
                erros.append(e)
    linhas = [threading.Thread(target=martelar) for _ in range(4)]
    for t in linhas:
        t.start()
    for _ in range(4):
        k.ciclo()
    for t in linhas:
        t.join(60)
    confere(not erros and not any(t.is_alive() for t in linhas), "60 pedidos ao mesmo tempo com o ciclo rodando, sem travar")

    # --- estado guardado é refeito quando chega evento do jogo
    s1 = k.snapshot()
    confere(k.snapshot() is s1, "estado guardado por 0,9 s (PC e celular usam o mesmo)")
    with open(os.path.join(mod, "events.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"tipo": "tecla", "tecla": "nada", "seq": 1, "ts": time.time()}) + "\n")
    k.ciclo()
    confere(k.snapshot() is not s1, "evento novo do jogo refaz o estado na hora")

    # --- referências dos pagamentos (o mod ignora a 2ª vez a mesma referência na sessão)
    fixas = []
    for nome in os.listdir(os.path.join(RAIZ, "bridge")):
        if nome.endswith(".py"):
            with open(os.path.join(RAIZ, "bridge", nome), encoding="utf-8") as f:
                for n, linha in enumerate(f, 1):
                    m = re.search(r'"(add_credits|add_rep|cobrar)\s+[^"]*?\s([A-Za-z_]+)"', linha)
                    if m and m.group(2) not in ("reembolso_cameras",):    # o reembolso só acontece uma vez na vida
                        fixas.append(f"{nome}:{n}")
    confere(not fixas, "pagamentos com referência única " + (str(fixas) if fixas else ""))
    # --- setup sugerido ao aceitar contrato (04/12): mochila com .22 para alce; setup salvo com .300 Win Mag
    import painel  # noqa: E402
    jd = {"itens": [
        {"id": "DA_R22_StoreItem", "item": "Inventory.Weapon:ID_R22", "nome": "Rifle .22", "tipo": "Inventory.Weapon",
         "compat": ["Inventory.Ammo.Bullet.22.LR"]},
        {"id": "DA_R300_StoreItem", "item": "Inventory.Weapon:ID_R300", "nome": "Rifle .300", "tipo": "Inventory.Weapon",
         "compat": ["Inventory.Ammo.Bullet.300.Win"]}]}
    with open(os.path.join(mod, "jogo_dados.json"), "w", encoding="utf-8") as f:
        json.dump(jd, f)
    with open(os.path.join(mod, "equipamento.json"), "w", encoding="utf-8") as f:
        json.dump({"mochila": [{"tipo": "Inventory.Weapon", "idx": 0, "item": "Inventory.Weapon:ID_R22"}]}, f)
    ELK = "Animals.Types.Elk"
    k.tabela_calibres = lambda: [{"animal": ELK, "compativeis": ["Inventory.Ammo.Bullet"], "incompativeis": ["Inventory.Ammo.Bullet.22"]}]
    k.dados["setups"] = [{"nome": "Coelhos", "foto": {"itens": [{"tipo": "Inventory.Weapon", "idx": 0, "item": "Inventory.Weapon:ID_R22"}], "armas": {}}},
                         {"nome": "Alce", "foto": {"itens": [{"tipo": "Inventory.Weapon", "idx": 0, "item": "Inventory.Weapon:ID_R300"}], "armas": {}}}]
    sug = painel.sugerir_setup(k, ELK)
    confere(bool(sug) and sug["idx"] == 1 and sug["nivel"] == "boa", "contrato de alce com .22 na mochila: sugere o setup Alce (%s)" % sug)
    with open(os.path.join(mod, "equipamento.json"), "w", encoding="utf-8") as f:
        json.dump({"mochila": [{"tipo": "Inventory.Weapon", "idx": 0, "item": "Inventory.Weapon:ID_R300"}]}, f)
    k.cache = companion.extras.Cache()
    confere(painel.sugerir_setup(k, ELK) is None, "mochila já com arma boa: não sugere nada")

    # --- aba Cães: função, comando especial e palavras de voz das raças (09/12)
    jd["caes"] = [{"id": "DA_BeagleDefinition", "nome": "Beagle", "raca": "Companion.Type.Beagler.Beagle"},
                  {"id": "DA_Coonhound_b_Definition", "nome": "Bluetick coonhound", "raca": "Companion.Type.Bayer.CoonHound.b"},
                  {"id": "DA_CoonhoundDefinition", "nome": "Bluetick coonhound", "raca": "Companion.Type.Bayer.CoonHound"}]
    with open(os.path.join(mod, "jogo_dados.json"), "w", encoding="utf-8") as f:
        json.dump(jd, f)
    jd["caes"].append({"id": "DA_GermanPointer_PatchedAndTicked_Definition", "nome": "Braco malhado",
                       "raca": "Companion.Type.Pointer.GermanPointer.PatchedAndTicked"})
    jd["itens"].append({"id": "DA_GermanPointerStoreItem", "tipo": "Companion.Type.Pointer", "nome": "Braco malhado",
                        "item": "HS3CompanionDefinitionDataAsset:DA_GermanPointer_PatchedAndTicked_Definition"})
    os.makedirs(os.path.join(mod, "img"), exist_ok=True)
    open(os.path.join(mod, "img", "item_DA_GermanPointerStoreItem.png"), "wb").close()
    with open(os.path.join(mod, "jogo_dados.json"), "w", encoding="utf-8") as f:
        json.dump(jd, f)
    k.cache = companion.extras.Cache()
    _cs = {c["nome"]: c for c in k.cacadas_extra()["caes"]}
    confere(len(_cs) == 3, "aba Cães: cores da mesma raça viram um cartão só")
    confere("Perseguir" in (_cs.get("Beagle") or {}).get("funcao", "") and _cs["Beagle"]["especial"] == "Perseguir"
            and "persegue" in _cs["Beagle"]["voz"], "aba Cães: Beagle com função, comando especial (Perseguir) e palavras de voz")
    confere(_cs.get("Bluetick coonhound", {}).get("especial") == "Acuar", "aba Cães: Coonhound acua")
    confere(_cs.get("Braco malhado", {}).get("imagem") == "item_DA_GermanPointerStoreItem.png",
            "aba Cães: foto pelo item da loja ligado ao cão (Braco malhado)")

    # --- sessão de caça aberta sobrevive ao app reiniciar (04/12)
    lido = k.estado_lido_em
    k.sessao = None
    k.dados.pop("sessao_aberta", None)
    k.cuidar_sessao()
    confere(isinstance(k.sessao, dict) and isinstance(k.dados.get("sessao_aberta"), dict), "sessão: aberta e guardada nos dados")
    k.sessao["visto"] = time.time() - 700
    k.sessao["inicio"] = time.time() - 1700
    k.estado_lido_em = 0
    k.cuidar_sessao()
    confere(k.sessao is None and not k.dados.get("sessao_aberta") and (k.dados.get("sessoes") or [{}])[-1].get("minutos", 0) >= 5,
            "sessão: 10 min sem jogo, o resumo vai para a lista")
    k.estado_lido_em = lido

    # --- vigia do jogo: erros do mod e quedas do jogo viram relato automático (sem internet aqui: envio falso)
    import relatos  # noqa: E402
    enviados = []
    relatos.enviar = lambda inst, tok, ver, tipo, texto, dados=None, ass=None: enviados.append((texto, dados)) or {"ok": True}
    jogo = os.path.join(tmp, "Win64")
    pasta_mod = os.path.join(jogo, "ue4ss", "Mods", "HS3Discovery")
    os.makedirs(pasta_mod)
    local = os.path.join(tmp, "local")
    os.makedirs(os.path.join(local, "HS3", "Saved", "Crashes"))
    os.environ["LOCALAPPDATA"] = local
    with open(os.path.join(pasta_mod, "output.txt"), "w", encoding="utf-8") as f:
        f.write("2026-12-04 10:00:00 erro antigo que não conta\n")
    # --- 05/12: Loja › Licenças (todas as espécies separadas por reserva; compra só na reserva onde você está)
    import extras as _ex
    lic_atual = {"mapa": "Colorado_BlockOut", "permitidas": ["Animals.Types.Elk", "Animals.Types.Wolf.Gray"],
                 "licencas": [{"tag": "Animals.Types.Wolf.Gray", "usados": 6, "ilimitada": False}]}
    lic_tx = {"mapa": "Texas_a", "permitidas": ["Animals.Types.Pig.Feral"], "licencas": [{"tag": "Animals.Types.Pig.Feral", "usados": 7}]}
    r = _ex.licencas_loja(lic_atual, {"Colorado_BlockOut": lic_atual, "Texas_a": lic_tx}, {}, lambda t: t.split(".")[-1], True)
    rs = {x["nome"]: x for x in r["reservas"]}
    confere(list(rs) == ["Colorado", "Texas"] and rs["Colorado"]["aqui"], "licenças: uma lista por reserva, a atual primeiro")
    lobo = next(e for e in rs["Colorado"]["especies"] if e["tag"].endswith("Wolf.Gray"))
    uap = next(e for e in rs["Colorado"]["especies"] if e["tag"].endswith("Elk"))
    porco = rs["Texas"]["especies"][0]
    confere(lobo["situacao"] == "esgotada" and uap["situacao"] == "sem" and porco["situacao"] == "acabando",
            "licenças: situação de cada espécie na sua reserva (%s %s %s)" % (lobo["situacao"], uap["situacao"], porco["situacao"]))
    confere(lobo["comprar_aqui"] and not porco["comprar_aqui"], "licenças: só compra na reserva onde você está")
    confere(rs["Colorado"]["especies"][0]["situacao"] in ("sem", "esgotada"), "licenças: as que precisam comprar vêm primeiro")
    st_, corpo_ = get("/api/licencas_loja")
    confere(st_ == 200 and "reservas" in json.loads(corpo_), "licenças: /api/licencas_loja responde")
    st_, corpo_ = get("/api/bandos")
    confere(st_ == 200 and json.loads(corpo_).get("ok") and "bandos" in json.loads(corpo_), "bandos do mapa: /api/bandos responde")
    st_, corpo_ = get("/api/manejo")
    confere(st_ == 200 and "ao_vivo" in json.loads(corpo_), "manejo: traz a parte ao vivo da simulação (06/12)")
    st_, corpo_ = get("/api/agenda")
    confere(st_ == 200 and json.loads(corpo_).get("ok") and "reservas" in json.loads(corpo_), "agenda dos bichos: /api/agenda responde")
    st_, corpo_ = get("/api/zonas?v=")
    zv_ = json.loads(corpo_)
    st2_, corpo2_ = get("/api/zonas?v=" + str(zv_.get("v")))
    confere(st_ == 200 and "zonas" in zv_ and json.loads(corpo2_).get("igual") is True,
            "app leve: zonas só vêm quando mudam (a página manda a versão que tem)")
    st_, corpo_ = get("/api/estado")
    pv_ = json.loads(corpo_).get("pesado_v")
    st2_, corpo2_ = get("/api/estado?pv=" + str(pv_))
    confere(pv_ and "abates" not in json.loads(corpo2_) and "estado" in json.loads(corpo2_),
            "app leve: abates e estatísticas só vêm no estado quando mudam")
    st_, corpo_ = get("/api/lentidao")
    confere(st_ == 200 and json.loads(corpo_).get("ok") and isinstance(json.loads(corpo_).get("passos"), list),
            "lentidão: /api/lentidao mostra quanto cada parte do ciclo leva (06/12)")
    st_, corpo_ = get("/api/relatorios_tocaia")
    confere(st_ == 200 and json.loads(corpo_).get("ok") and "especies" in json.loads(corpo_), "relatório das tocaias: /api/relatorios_tocaia responde")

    # --- 06/12: mochila pelas regras do usuário (arma/calibre mais fortes; grande no 2, pequeno no 1; predador 1+2)
    def _arma(id_, tipo, slot, muns, atual=None):
        return {"id": id_, "item": "HS3InventoryItemDefinition:" + id_, "nome": id_, "tipo": tipo, "tem": True, "slot": slot,
                "municao_atual": atual, "municoes": [{"id": m, "nome": m, "tem": True, "atual": m == atual, "calibre": c} for m, c in muns]}
    slots_ = [{"n": 1, "tipo": "Inventory.Weapon", "idx": 0, "item": "HS3InventoryItemDefinition:esp", "nome": "esp"},
              {"n": 2, "tipo": "Inventory.Weapon", "idx": 1, "item": "HS3InventoryItemDefinition:r308", "nome": "r308"},
              {"n": 5, "tipo": "Inventory.Objects", "idx": 0, "item": "Caller_Deer", "nome": "Chamador de cervo"},
              {"n": 6, "tipo": "Inventory.Objects", "idx": 1, "item": "ScentKiller", "nome": "Spray"}]
    armas_ = [_arma("esp", "Espingarda", 1, [("buck", "Inventory.Ammo.Shell.12G.Buck"), ("slug", "Inventory.Ammo.Shell.12G.Slug")], "buck"),
              _arma("r308", "Rifle", 2, [("m308", "Inventory.Ammo.Bullet.308.Win")], "m308"),
              _arma("r338", "Rifle", None, [("m338", "Inventory.Ammo.Bullet.338.WM")])]
    kit_ = {"tag": "Animals.Types.Elk", "armas": armas_, "slots": slots_,
            "objetos": [{"item": "Caller_Elk", "papel": "chamador", "tem": True, "slot": None, "nome": "Chamador de uapiti"}]}
    esc_ = _ex.sugestao_regras(kit_, "cervo")
    confere(esc_["classe"] == "grande" and esc_["armas"] == [{"arma": "r338", "espaco": 2, "municao": "m338"}],
            "mochila: grande = a arma mais forte (.338) no espaço 2 (%s)" % esc_["armas"])
    confere(esc_["objetos"] == [{"item": "Caller_Elk", "espaco": 5}], "mochila: chamador da espécie no lugar do de outra (%s)" % esc_["objetos"])
    lin_, _ = _ex.plano_kit(kit_, esc_)
    confere(not any("ScentKiller" in l for l in lin_) and lin_[0].startswith("mochila por HS3InventoryItemDefinition:r338 Inventory.Weapon 1"),
            "mochila: troca só arma, calibre e chamador (%s)" % lin_)
    kit_["tag"] = "Animals.Types.Wolf.Gray"
    esc_ = _ex.sugestao_regras(kit_, "lobo")
    confere(esc_["classe"] == "predador" and esc_["armas"][0]["arma"] == "esp" and esc_["armas"][0]["espaco"] == 1
            and esc_["armas"][1]["espaco"] == 2 and esc_["armas"][1]["arma"].startswith("r"),
            "mochila: predador = espingarda no 1 e rifle no 2 (%s)" % esc_["armas"])
    # 06/12 20h38 (usuário: "montou sem mira no slot 2; só espingarda é sem mira"): a mira sai da espingarda e vai
    # para o rifle
    ESC = "Cosmetics.Weapons.Attachments.Scope"
    mira_ = {"id": "bushnell", "nome": "Bushnell Prime 6-18x50", "comprar": False}
    armas_[0]["acessorios"] = [{"encaixe": ESC, "nome": "Mira", "atual": "bushnell", "atual_nome": "Bushnell", "opcoes": [dict(mira_, atual=True)]}]
    for a_ in armas_[1:]:
        a_["acessorios"] = [{"encaixe": ESC, "nome": "Mira", "atual": None, "atual_nome": None,
                             "opcoes": [dict(mira_), {"id": "barata", "nome": "Mira 2-7x32", "comprar": False}, {"id": "loja", "nome": "Loja 8-32x56", "comprar": True}]}]
    esc_ = _ex.sugestao_regras(kit_, "lobo")
    lin_, _ = _ex.plano_kit(kit_, esc_)
    rifle_ = esc_["armas"][1]["arma"]
    i_tira = next((k for k, l in enumerate(lin_) if l == "mochila tirar_acessorio esp bushnell"), None)
    i_poe = next((k for k, l in enumerate(lin_) if l == f"mochila acessorio {rifle_} bushnell"), None)
    confere(i_tira is not None and i_poe is not None and i_tira < i_poe,
            "mochila: espingarda sem mira e rifle com a melhor mira que você tem (%s)" % lin_)
    # 06/12 22h43 (usuário): o caçador escolhe mira, ponta do cano e bipé no rifle; só o que ele tem
    FB, UB = "Cosmetics.Weapons.Attachments.FrontBarrel", "Cosmetics.Weapons.Attachments.UnderBarrel"
    for a_ in armas_[1:]:
        a_["acessorios"] = [{"encaixe": ESC, "nome": "Mira", "atual": None, "opcoes": [dict(mira_)]},
                            {"encaixe": FB, "nome": "Ponta do cano", "atual": None,
                             "opcoes": [{"id": "sil", "nome": "Silenciador", "tipo": "Silenciador", "comprar": False},
                                        {"id": "freio", "nome": "Freio", "tipo": "Freio de boca", "comprar": True}]},
                            {"encaixe": UB, "nome": "Bipé", "atual": None, "opcoes": [{"id": "bip", "nome": "Bipé", "tipo": "Bipé", "comprar": False}]}]
    esc_ = _ex.sugestao_regras(kit_, "lobo", {"mira": False, "ponta": "silenciador", "bipe": True})
    acs_ = esc_["armas"][1].get("acessorios") or {}
    confere(acs_.get(FB) == "sil" and acs_.get(UB) == "bip" and ESC not in acs_,
            "mochila: rifle com silenciador e bipé e sem mira quando o caçador pede (%s)" % acs_)
    esc_ = _ex.sugestao_regras(kit_, "lobo", {"mira": True, "ponta": "freio", "bipe": False})
    acs_ = esc_["armas"][1].get("acessorios") or {}
    confere(acs_.get(ESC) == "bushnell" and FB not in acs_ and UB not in acs_,
            "mochila: freio que você não tem não entra; mira entra (%s)" % acs_)
    kit_["objetos"] = [{"item": "Caller_Elk", "papel": "chamador", "tem": True, "slot": None, "nome": "Chamador"},
                       {"item": "Decoy_Elk", "papel": "chamariz", "tem": True, "slot": None, "nome": "Chamariz"}]
    slots_.append({"n": 7, "tipo": "Inventory.Objects", "idx": 2, "item": None, "nome": None})
    kit_["tag"] = "Animals.Types.Elk"
    esc_ = _ex.sugestao_regras(kit_, "cervo")
    confere({o["item"] for o in esc_["objetos"]} == {"Caller_Elk", "Decoy_Elk"} and len({o["espaco"] for o in esc_["objetos"]}) == 2,
            "mochila: chamador e chamariz da espécie, cada um no seu espaço (%s)" % esc_["objetos"])
    for a_ in armas_:
        a_.pop("acessorios", None)
    kit_["tag"] = "Animals.Types.Pig.Feral"
    esc_ = _ex.sugestao_regras(kit_, "javali")
    confere(esc_["classe"] == "pequeno" and esc_["armas"][0]["espaco"] == 1, "mochila: médio no espaço 1 (%s)" % esc_["armas"])
    lin_, _ = _ex.plano_kit(kit_, esc_)
    confere(lin_[:1] == ["mochila tirar HS3InventoryItemDefinition:r338"] or any(l.startswith("mochila por") for l in lin_),
            "mochila: monta a troca de espaço (%s)" % lin_)

    # --- 07/12 (usuário): Mochila automática = sugestões (as suas e as de comprar) com espaço; nunca mexe em binóculo
    # nem telêmetro; a de comprar só aparece quando deixa mais forte
    def _arma2(id_, tipo, slot, muns, tem=True, atual=None):
        return {"id": id_, "item": "HS3InventoryItemDefinition:" + id_, "nome": id_, "tipo": tipo, "tem": tem, "slot": slot,
                "municao_atual": atual, "preco": 900, "moeda": "créditos",
                "municoes": [{"id": m, "nome": m, "tem": t, "atual": m == atual, "calibre": c} for m, c, t in muns]}
    sl2 = [{"n": 1, "tipo": "Inventory.Weapon", "idx": 0, "item": "HS3InventoryItemDefinition:esp", "nome": "esp"},
           {"n": 2, "tipo": "Inventory.Weapon", "idx": 1, "item": "HS3InventoryItemDefinition:r308", "nome": "r308"},
           {"n": 3, "tipo": "Inventory.Objects", "idx": 0, "item": "Binocular_8x", "nome": "Binóculo"},
           {"n": 4, "tipo": "Inventory.Objects", "idx": 1, "item": "RangeFinder_1", "nome": "Telêmetro"},
           {"n": 5, "tipo": "Inventory.Objects", "idx": 2, "item": "Caller_Deer", "nome": "Chamador de cervo"},
           {"n": 6, "tipo": "Inventory.Objects", "idx": 3, "item": None, "nome": None}]
    kit2 = {"tag": "Animals.Types.Elk", "nome": "Uapiti", "slots": sl2,
            "armas": [_arma2("esp", "Espingarda", 1, [("slug", "Inventory.Ammo.Shell.12G.Slug", True)], atual="slug"),
                      _arma2("r308", "Rifle", 2, [("m308", "Inventory.Ammo.Bullet.308.Win", True)], atual="m308"),
                      _arma2("r338", "Rifle", None, [("m338", "Inventory.Ammo.Bullet.338.WM", False)], tem=False)],
            "objetos": [{"id": "c_elk", "item": "Caller_Elk", "papel": "chamador", "tem": True, "slot": None, "nome": "Chamador de uapiti"},
                        {"id": "d_elk", "item": "Decoy_Elk", "papel": "chamariz", "tem": False, "slot": None, "nome": "Chamariz de uapiti", "preco": 300}]}
    sg = _ex.sugestoes_mochila(kit2, "cervo")
    confere(not any(x["tipo"] == "arma" for x in sg["minhas"]), "mochila automática: a sua melhor arma já está no espaço: nada a sugerir (%s)" % sg["minhas"])
    obj_ = [x for x in sg["minhas"] if x["tipo"] == "objeto"]
    confere(obj_ and obj_[0]["item"] == "Caller_Elk" and obj_[0]["espaco"] == 5,
            "mochila automática: chamador da espécie no lugar do de outra, nunca no binóculo/telêmetro (%s)" % obj_)
    comp_ = {x["chave"]: x for x in sg["comprar"]}
    confere("c:r338:m338" in comp_ and comp_["c:r338:m338"]["espaco"] == 2 and comp_["c:r338:m338"]["comprar_arma"],
            "mochila automática: aba Comprar sugere a arma mais forte que a sua (.338) no espaço 2 (%s)" % list(comp_))
    confere("c:d_elk" in comp_ and comp_["c:d_elk"]["espaco"] == 6, "mochila automática: chamariz da loja num espaço livre (%s)" % comp_.get("c:d_elk"))
    confere(len(sg["espacos_arma"]) == 2 and len(sg["espacos_obj"]) == 4, "mochila automática: espaços 1-2 armas e 3-8 itens")
    kit2["armas"][2]["tem"] = True
    kit2["armas"][2]["municoes"][0]["tem"] = True
    sg = _ex.sugestoes_mochila(kit2, "cervo")
    confere(any(x["tipo"] == "arma" and x["arma"] == "r338" and x["espaco"] == 2 for x in sg["minhas"]) and not any(x["tipo"] == "arma" for x in sg["comprar"]),
            "mochila automática: com a .338 sua, ela vai para as suas e sai da aba Comprar")

    # --- 05/12: ficha do animal que é alvo de uma tocaia ativa
    try:
        APP_ = companion.APP
        guard = APP_.dados.get("missoes")
        APP_.dados["missoes"] = [{"id": "mt", "status": "ativa", "titulo": "O rei da encosta", "creditos": 2400, "cond": {"alvo_id": 2074205},
                                  "tocaia": {"especie": "Animals.Types.Deer.WhiteTail.Colorado", "zona": {"x": 0, "y": 0}}, "vendedor": "NPC.Vendor.Guide"}]
        am = APP_.alvo_de_missao("2074205", {"x": 9000, "y": 0})
        confere(am and am["tocaia"] and am["titulo"] == "O rei da encosta" and am["dist_zona"] == 90, "ficha: alvo da tocaia reconhecido (%s)" % am)
        confere(APP_.alvo_de_missao("999", None) is None, "ficha: outro animal não é alvo")
        APP_.dados["missoes"][0]["status"] = "concluida"
        confere(APP_.alvo_de_missao("2074205", None) is None, "ficha: missão encerrada não marca mais o alvo")
        APP_.dados["missoes"] = guard or []
        import ficha_png as _fp
        img_ = _fp.desenhar({"especie_nome": "Veado", "grupo_nome": "Cervídeo", "alvo_missao": am}, companion.WEB_DIR)
        confere(img_.size[1] > 100, "ficha: desenha a faixa do alvo")
        import painel as _pn
        ag_ = _pn.agenda_especie({"Animals.Types.Deer.WhiteTail.Colorado": {"comer": [[4.383, 9.683], [14.283, 19.583]],
                                  "dormir": [[19.583, 4.383], [9.683, 14.283]], "periodo": "Crepuscular"}}, "Animals.Types.Deer.WhiteTail", 15.0)
        confere(ag_ and ag_["agora"] == "comendo" and ag_["hora"] == 15.0, "ficha: agenda do dia da espécie (%s)" % ag_)
        sem_ = _fp.desenhar({"especie_nome": "Veado", "grupo_nome": "Cervídeo"}, companion.WEB_DIR)
        com_ = _fp.desenhar({"especie_nome": "Veado", "grupo_nome": "Cervídeo", "agenda": ag_}, companion.WEB_DIR)
        confere(com_.size[1] > sem_.size[1] + 40, "ficha: desenha a agenda do dia")
    except Exception as e_:
        confere(False, "ficha do alvo: %r" % e_)

    est = {}
    v = relatos.VigiaJogo(lambda: True, lambda: ("i", "t"), "teste", lambda: pasta_mod, lambda: est, lambda: None)
    v.passo()
    confere(not enviados, "vigia: na primeira vez não manda nada do que já estava lá")
    with open(os.path.join(pasta_mod, "output.txt"), "a", encoding="utf-8") as f:
        f.write("2026-12-04 10:01:00 HS3 Companion carregado\n2026-12-04 10:02:00 add_credits 80: FALHOU (12 -> 12)\n")
    v.passo()
    confere(len(enviados) == 1 and "FALHOU" in enviados[0][0], "vigia: erro novo do mod vira relato (%s)" % [e[0] for e in enviados])
    with open(os.path.join(pasta_mod, "output.txt"), "a", encoding="utf-8") as f:
        f.write("2026-12-04 10:03:00 add_credits 95: FALHOU (40 -> 40)\n")
    v.passo()
    confere(len(enviados) == 1, "vigia: o mesmo erro com outros números não repete")
    time.sleep(0.05)
    queda = os.path.join(local, "HS3", "Saved", "Crashes", "UECC-Windows-123")
    os.makedirs(queda)
    with open(os.path.join(queda, "CrashContext.runtime-xml"), "w", encoding="utf-8") as f:
        f.write("<FGenericCrashContext><ErrorMessage>EXCEPTION_ACCESS_VIOLATION reading address 0x00000070</ErrorMessage></FGenericCrashContext>")
    v.passo()
    confere(len(enviados) == 2 and "ACCESS_VIOLATION" in enviados[1][0], "vigia: queda do jogo vira relato com o motivo")
    v.passo()
    confere(len(enviados) == 2, "vigia: a mesma queda não é mandada de novo")
    # 07/12 (usuário): lendário = troféu ACIMA de ouro; genética ouro = só potencial troféu; pelagem rara não é lendário
    import censo as _ce, missoes as _mi
    med = (211.0, 251.0, 276.0)               # veado-de-cauda-branca: ouro 211, acima de ouro 251, máximo 276
    confere(_ce.e_lendario({"potencial": 0.93}, med, "adulto") and not _ce.e_lendario({"potencial": 0.87}, med, "adulto")
            and not _ce.e_lendario({"potencial": 0.95}, med, "jovem") and not _ce.e_lendario({"potencial": 0.36, "lendario": True}, med, "adulto"),
            "lendário: só troféu estimado acima de ouro, adulto (ouro e pelagem rara não)")
    ml = {"id": "x", "status": "ativa", "tipo": "combo", "cond": {"especie": "E", "lendario": True, "medalha_min": 4}}
    ev = lambda n, rara=False: {"tipo": "abate_confirmado", "especie": "E", "medalha_nivel": n, "lendario": rara}
    cta = lambda e: _mi.conta(dict(ml), e, lambda *a, **k: True, lambda a: "rifle")
    confere(cta(ev(4)) and not cta(ev(3)) and not cta(ev(2, True)),
            "lendário: o contrato conta troféu acima de ouro; ouro ou pelagem rara não contam")
    # 07/12: munição por reserva: espécie que existe em duas reservas (faisão) aparece nas duas
    import extras as _ex2
    tab = [{"animal": "Animals.Types.Bird.Pheasant", "compativeis": ["Inventory.Ammo.Shell.12G.Bird"], "incompativeis": []},
           {"animal": "Animals.Types.Bird.Goose.Canada", "compativeis": ["Inventory.Ammo.Shell.12G.Bird.Medium"],
            "incompativeis": ["Inventory.Ammo.Shell.12G.Bird"]}]
    bichos = [{"tag": "Animals.Types.Bird.Pheasant", "mapas": ["/HS3DefaultMaps/Maps/Colorado/Colorado_BlockOut"]},
              {"tag": "Animals.Types.Bird.Goose.Canada", "mapas": ["/HS3DefaultMaps/Maps/Colorado/Colorado_BlockOut"]},
              {"tag": "Animals.Types.Bird.Pheasant", "mapas": ["/HS3DefaultMaps/Maps/Texas/Texas_a"]}]
    pm = {g["reserva"]: g["especies"] for g in _ex2.especies_por_mapa("Inventory.Ammo.Shell.12G.Bird", tab, lambda t: t.split(".")[-1], bichos)}
    confere(pm.get("Colorado") == ["Pheasant"] and pm.get("Texas") == ["Pheasant"],
            f"munição: faisão nas duas reservas e ganso fora do chumbo comum ({pm})")
    # 07/12: clima (agora, o próximo e quanto falta), objetivos do diário e contratos de história (carreira.py)
    import carreira as _car
    ini = lambda h: (_car.minutos_jogo([2023, 11, 1], h))
    cl = _car.clima_info({"hora": 12.5, "clima": {"atual": "WeatherCondition_Clear_Calm", "data": [2023, 11, 1], "relogio": 4, "prev": [
        {"c": "WeatherCondition_Clear_Calm", "ini": ini(11), "fim": ini(13.5)},
        {"c": "WeatherCondition_LightClouds", "ini": ini(13.5), "fim": ini(15)}]}})
    confere(cl and cl["data"] == "1º nov" and cl["proximo"] and cl["proximo"]["texto"] == "Poucas nuvens"
            and cl["proximo"]["em_jogo"] == "1h00" and cl["proximo"]["em_real"] == "15 min",
            f"clima: próximo clima em 1 h do jogo = 15 min reais ({cl})")
    velha = _car.clima_info({"hora": 6.4, "clima": {"atual": "WeatherCondition_Clear_Calm", "data": [2023, 11, 1], "relogio": 4, "prev": [
        {"c": "WeatherCondition_Clear_Calm", "ini": ini(16.5), "fim": ini(18.6)}, {"c": "WeatherCondition_Foggy", "ini": ini(18.6), "fim": ini(19.2)}]}})
    confere(velha and velha["proximo"] is None, "clima: previsão velha (hora deu a volta, data do jogo parada) não vira 'próximo'")
    cj = {"nivel": "Colorado_BlockOut", "mapas": {"/M/Colorado_BlockOut": {
        "andou": 1500, "abates": {"Animals.Types.Elk": {"n": 6}}, "pegadas": {}, "tipos_arma": {"Inventory.Weapon.Type.Rifle.Bolt": 3},
        "objetivos_feitos": ["G|Event.Movement|Small"], "historia": ["DA_Contract_Story_Ranger_COL_06_Wolves"]}},
        "objetivos": [{"classe": "FieldJournalObjective_BaggedAnimal", "gerador": "G", "assunto": "Animals.Types.Elk", "tipo": "K1",
                       "especie": "Animals.Types.Elk", "meta": 5},
                      {"classe": "FieldJournalObjective_WeaponTypeKills", "gerador": "G", "assunto": "Inventory.Weapon.Type.Rifle.Bolt",
                       "tipo": "B", "arma": "Inventory.Weapon.Type.Rifle.Bolt", "meta": 10},
                      {"classe": "FieldJournalObjective_PlayerMovement", "gerador": "G", "assunto": "Event.Movement", "tipo": "Small", "metros": 1000}]}
    ob = _car.objetivos(cj)
    por = {o["texto"]: o for o in ob["lista"]}
    confere(ob["feitos"] == 2 and por["Cace 10 animais com rifle de ferrolho"]["progresso"] == 3 and por["Caminhe 1 km"]["feito"],
            f"diário: uapiti 6/5 feito, ferrolho 3/10, caminhada cumprida ({ob['feitos']} feitos)")
    h = _car.historia(cj, "Colorado_BlockOut", "NPC.Vendor.Ranger")
    confere(h and h["feitos"] == 1 and h["total"] == 11, f"história: guarda do Colorado 1 de 11 ({h and (h['feitos'], h['total'])})")
    ci = _car.contrato_info("DA_Contract_Story_Ranger_COL_06_Wolves")
    confere(ci and ci["historia"] and ci["creditos"] == 600, "catálogo de contratos: Lobos é de história e paga 600")
    # 08/12: depois de uma atualização do jogo, leitura de imagens só com o autoteste da versão nova feito
    import compat as _cp
    confere(not _cp.autoteste_pendente({"impressao": "a"}) and not _cp.autoteste_pendente({"impressao": "a", "autoteste_impressao": "a"})
            and _cp.autoteste_pendente({"impressao": "b", "autoteste_impressao": "a"}),
            "compatibilidade: autoteste pendente só quando o jogo mudou desde o último autoteste")
    cc = {"impressao": "b", "autoteste_impressao": "b", "autoteste": {"grupos": {"imagens": {"ok": False}, "barraca3d": {"ok": False}, "pino": {"ok": True}}}}
    confere(_cp.ruins(cc) == {"imagens", "barraca3d"} and _cp.GRUPO_DO_COMANDO["exportar_dados"] == "imagens"
            and _cp.GRUPO_DO_COMANDO["nitido"] == "imagens" and all(g in _cp.NOMES for g in ("imagens", "barraca3d", "feridos", "horarios", "situacoes", "trofeus")),
            "compatibilidade: grupos novos (imagens, barraca 3D...) barram os comandos certos e têm nome")
    # 22/12: pinturas da F-150 (catálogo completo, imagens copiadas para o mod, volta à original)
    import pinturas as _pin
    _cat = _pin.catalogo()
    confere(len(_cat) >= 10 and all(os.path.isfile(os.path.join(_pin.PASTA, p["id"] + s_)) for p in _cat for s_ in (".png", "_lataria.jpg", "_roda.jpg"))
            and all(os.path.isfile(os.path.join(_pin.PASTA, a_)) for a_ in ("original.png", "sem_adesivo.png")), "pinturas: todas as do catálogo têm as imagens")
    _pm = k.cfg.get("pasta_mod")
    k.cfg["pasta_mod"] = _pm or os.path.dirname(k.caminho("x"))
    k.aplicar_pintura()
    confere(not os.path.isfile(k.caminho("carro_pintura.txt")), "pinturas: quem nunca trocou não ganha arquivo nenhum")
    _r = k.escolher_pintura("safari", lambda c: None)
    with open(k.caminho("carro_pintura.txt"), encoding="utf-8") as f:
        _t = f.read().split("\t")
    confere(_r["ok"] and _r["atual"] == "safari" and _t[:3] == ["safari", "safari_lataria.jpg", "safari_roda.jpg"] and len(_t) == 6
            and all(os.path.isfile(os.path.join(k.caminho("pintura"), a_)) for a_ in _t[1:3]), f"pinturas: escolher manda para o mod ({_t})")
    confere(not k.escolher_pintura("../x", lambda c: None)["ok"] and k.pintura_atual() == "safari", "pinturas: nome desconhecido é recusado")
    k.escolher_pintura("original", lambda c: None)
    with open(k.caminho("carro_pintura.txt"), encoding="utf-8") as f:
        confere(f.read() == "original", "pinturas: volta à original")
    k.cfg.pop("pintura_carro", None)
    k.cfg["pasta_mod"] = _pm
    # 30/12: a lona das barracas, uma por reserva
    k.escrever_flag_card()
    with open(k.caminho("barraca3d.txt"), encoding="utf-8") as f:
        _l0 = f.read()
    _r = k.configurar("barraca_lona", "Texas=verde")
    with open(k.caminho("barraca3d.txt"), encoding="utf-8") as f:
        _l1 = f.read()
    confere(_l0[1:] == " Colorado=camuflada Texas=deserto Poland=camuflada" and _r["ok"] and _l1[1:] == " Colorado=camuflada Texas=verde Poland=camuflada"
            and not k.configurar("barraca_lona", "Texas=roxa")["ok"] and not k.configurar("barraca_lona", "Marte=verde")["ok"], f"barracas: a lona de cada reserva vai para o mod ({_l0} / {_l1})")
    k.cfg.pop("barraca_lona", None)
    # 08/12: pouso seguro do teleporte (chave em Ajustes → pouso.txt; resultado do mod no registro)
    k.configurar("pouso_seguro", False)
    with open(k.caminho("pouso.txt"), encoding="utf-8") as f:
        desl = f.read()
    k.configurar("pouso_seguro", True)
    with open(k.caminho("pouso.txt"), encoding="utf-8") as f:
        lig = f.read()
    k.processar({"tipo": "pouso", "motivo": "pousou", "x": 1, "y": 2, "chao": 6990.5, "diferenca_cm": 1070, "espera_s": 1.4})
    confere(desl == "0" and lig == "1" and k.dados["pousos"][-1]["diferenca_cm"] == 1070,
            "pouso seguro: a chave grava pouso.txt e o resultado do pouso fica guardado")
    # 29/12: binóculo sem gancho: o evento chega sem o potencial e o app completa (ave: estimado e fora da calibragem)
    import genetica as _gen
    _pomba = "Animals.Types.Bird.Dove.Mourning"
    _au = _gen.auge(_pomba)
    _n_av = len(k.dados["avistamentos"])
    k.processar({"tipo": "marcado", "id": 918204, "especie": _pomba, "sexo": 1, "lendario": 0, "genetica": 0.5245,
                 "idade_dias": 477, "pos": {"x": 1, "y": 2, "z": 3}, "peso_kg": 0.12})
    _mk = k.dados["marcados"]["918204"]
    confere((not _au and "potencial" not in _mk) or (_mk.get("potencial_estimado") and 0.5245 <= _mk["potencial"] <= 1.0
            and k.dados["avistamentos"][-1].get("potencial_estimado") is True and len(k.dados["avistamentos"]) == _n_av + 1),
            "binóculo sem gancho: ave sem potencial no evento ganha o estimado, marcado como estimado")
    k.processar({"tipo": "marcado", "id": 918205, "especie": _pomba, "sexo": 0, "lendario": 0, "genetica": 0.3, "potencial": 0.41,
                 "idade_dias": 477, "pos": {"x": 1, "y": 2, "z": 3}})
    confere(k.dados["marcados"]["918205"]["potencial"] == 0.41 and not k.dados["marcados"]["918205"].get("potencial_estimado"),
            "binóculo: potencial que veio do jogo não é trocado")
    # 08/12: aviso de versão nova (o que ela traz, se pede reabrir o jogo e reinstalar no celular)
    loc = [{"id": "b", "titulo": "B", "itens": ["x"]}, {"id": "a", "titulo": "A", "itens": ["y"]}]
    nv = [{"id": "d", "titulo": "D", "jogo": False, "celular": False, "itens": ["z"]},
          {"id": "auto-1", "titulo": "C", "itens": ["Precisa fechar e abrir o jogo uma vez (o mod mudou). Não precisa reinstalar o app do celular."]}] + loc
    rv = companion.resumo_versao(nv, loc)
    confere([n["titulo"] for n in rv["novidades"]] == ["D", "C"] and rv["jogo"] is True and rv["celular"] is False,
            "aviso de versão nova: junta o que entrou desde a versão atual; reabrir o jogo sim, celular não")
    rv2 = companion.resumo_versao([{"id": "e", "titulo": "E", "itens": ["Não precisa reinstalar o app do celular nem fechar o jogo."]}] + loc, loc)
    confere(rv2["jogo"] is False and rv2["celular"] is False and len(rv2["novidades"]) == 1, "aviso de versão nova: nada a fazer quando a frase diz que não precisa")
    sys.path.insert(0, os.path.join(RAIZ, "tools"))
    import novidades_auto as _na
    confere(_na.precisa(["mod/HS3Discovery/Scripts/autoteste.lua", "bridge/x.py"]) == (False, False)
            and _na.precisa(["mod/HS3Discovery/Scripts/main.lua"]) == (True, False) and _na.precisa(["android/app/x"]) == (False, True),
            "popup automático: só main.lua e os scripts fixos pedem reabrir o jogo")
    confere(_na.precisa(["mod/HS3Discovery/Scripts/painel_tela.lua"]) == (True, False)
            and _na.precisa(["mod/HS3Discovery/Scripts/municao_tela.lua"]) == (True, False)
            and _na.precisa(["mod/HS3Discovery/Scripts/mochila.lua"]) == (False, False),
            "popup automático: script que fica na memória do jogo (painel, lista de munição) pede reabrir o jogo")
    jt = _na.juntar([{"id": "n"}, {"id": "b"}, {"id": "a"}], [{"id": "auto-2"}, {"id": "auto-1"}, {"id": "b"}, {"id": "a"}])
    confere([x["id"] for x in jt] == ["n", "auto-2", "auto-1", "b", "a"], "popup automático: guarda as entradas automáticas das versões anteriores")
    jt = _na.juntar([{"id": "n", "substitui": ["auto-2"]}, {"id": "b"}, {"id": "a"}], [{"id": "auto-2"}, {"id": "auto-1"}, {"id": "b"}, {"id": "a"}])
    confere([x["id"] for x in jt] == ["n", "auto-1", "b", "a"], "popup automático: uma entrada nova aposenta a automática anterior que ficou errada")

    # 08/12 20h32: canal de teste sem consultas da API do GitHub -> página pública de versões (releases.atom)
    feed_ = ('<feed><entry><id>tag:github.com,2008:Repository/1/v0.1.99</id><link rel="alternate" type="text/html" '
             'href="https://github.com/yannespza/App-ca-a-hs3/releases/tag/v0.1.99"/><title>v0.1.99</title></entry>'
             '<entry><link rel="alternate" href="https://github.com/yannespza/App-ca-a-hs3/releases/tag/v0.1.381"/></entry>'
             '<entry><link href="https://github.com/yannespza/App-ca-a-hs3/releases/tag/v0.1.344"/></entry></feed>')
    confere(companion.Atualizador.versoes_do_feed(feed_) == ["v0.1.381", "v0.1.344", "v0.1.99"], "versão nova: lê as tags da página de versões")
    at_ = companion.Atualizador({"versoes_teste": True})
    def _sem_api():
        raise RuntimeError("HTTP Error 403: rate limit exceeded")
    at_._mais_nova_com_teste = _sem_api
    at_._ultima_pelo_site = lambda: {"versao": "0.1.344"}
    _uo = companion.urllib.request.urlopen
    class _R:
        def __init__(self, t): self.t = t
        def read(self): return self.t.encode()
        def __enter__(self): return self
        def __exit__(self, *a): return False
    companion.urllib.request.urlopen = lambda req, **kw: _R(feed_) if "releases.atom" in getattr(req, "full_url", str(req)) else _uo(req, **kw)
    at_._ler_resumo = lambda: None
    try:
        at_.verificar()
    finally:
        companion.urllib.request.urlopen = _uo
    confere(at_.ultima and at_.ultima["versao"] == "0.1.381" and at_.ultima["teste"] and at_.ultima["asset_url"].endswith("/v0.1.381/HS3Companion.zip")
            and at_.erro is None, f"versão nova: sem a API, o canal de teste acha a de teste pela página ({at_.ultima})")

    # 08/12 21h18: bicho morto sozinho (comp "Dead") não puxa o bando ao vivo para o lado
    import painel as _pn
    vv_ = _pn._sem_abatidos(k, [{"id": 1, "comp": "Walking"}, {"id": 2, "comp": "Dead"}, {"id": 3}])
    confere([a["id"] for a in vv_] == [1, 3], "bando ao vivo: bicho morto de velho não conta")
    _escr_ = os.path.join(os.path.dirname(k.caminho("animais.json")), "animais.json")
    with open(_escr_, "w", encoding="utf-8") as f_:
        json.dump({"ts": time.time(), "animais": [{"id": 91, "especie": "Animals.Types.Wolf.Gray", "x": 1000, "y": 1000, "comp": "Dead"},
                                                  {"id": 92, "especie": "Animals.Types.Wolf.Gray", "x": 1100, "y": 1000, "comp": "Walking"}]}, f_)
    k.__dict__.pop("_vivos_tocaia", None)
    confere([a["id"] for a in _pn._vivos_da(k, "Animals.Types.Wolf.Gray")] == [92], "zonas com bicho: lobo morto de velho não conta")
    # 08/12 21h23: bando espalhado em grupos: o ícone fica no maior grupo, os outros em "partes"
    pts_ = [(293000, 195000, "a"), (293100, 195600, "b"), (293200, 194400, "c"), (293700, 195100, "d"),
            (309200, 178100, "e"), (344100, 162400, "f"), (344300, 163400, "g"), (345700, 172800, "h")]
    v_ = _pn.vivo_por_grupos(pts_, 313900, 155500)
    confere(v_["n"] == 4 and v_["total"] == 8 and abs(v_["x"] - 293250) < 1 and len(v_["partes"]) == 2
            and [p["n"] for p in v_["partes"]] == [3, 1], f"bando ao vivo: maior grupo e os separados ({v_['n']}, {v_['partes']})")

    # 08/12 20h14: missão urgente do veterano fecha pela taxidermia vista no save (alvo num estande)
    import populacao as _pp
    mv_ = {"id": "tx1", "titulo": "URGENTE: teste", "status": "ativa", "tipo": "combo", "criada": time.time() - 600,
           "cond": {"alvo_id": 777001, "taxidermia": True}, "contados": ["abate_confirmado:777001"], "progresso": 1, "meta": 2,
           "urgente": True}
    k.dados["missoes"].append(mv_)
    _pp.EMPALHADOS_SAVE.clear()
    k.conferir_taxidermia_save()
    confere(mv_["status"] == "ativa", "taxidermia pelo save: sem o alvo no estande, a missão continua")
    _pp.EMPALHADOS_SAVE.add(777001)
    k.conferir_taxidermia_save()
    confere(mv_["status"] == "concluida" and mv_["progresso"] == 2, "taxidermia pelo save: alvo no estande fecha a missão")
    k.dados["missoes"].remove(mv_)
    _pp.EMPALHADOS_SAVE.clear()
    # 08/12 22h08: o botão Taxidermia na tela do abate fecha a missão (o casarão não tem estande para todos)
    mt_ = {"id": "tx2", "titulo": "URGENTE: teste 2", "status": "ativa", "tipo": "combo", "criada": time.time() - 600,
           "cond": {"alvo_id": 777002, "taxidermia": True}, "contados": ["abate_confirmado:777002"], "progresso": 1, "meta": 2,
           "urgente": True, "taxid_base": {"especie": "Animals.Types.Sheep.Bighorn.Colorado", "n": 2}}
    k.dados["missoes"].append(mt_)
    _pp.TAXIDERMIA_SAVE.clear()
    _pp.TAXIDERMIA_SAVE["Animals.Types.Sheep.Bighorn.Colorado"] = 2
    k.conferir_taxidermia_save()
    confere(mt_["status"] == "ativa", "taxidermia: vendeu (contagem igual), a missão continua")
    _pp.TAXIDERMIA_SAVE["Animals.Types.Sheep.Bighorn.Colorado"] = 3
    k.conferir_taxidermia_save()
    confere(mt_["status"] == "concluida", "taxidermia: escolheu Taxidermia na tela do abate, a missão fecha sem estande")
    k.dados["missoes"].remove(mt_)
    _pp.TAXIDERMIA_SAVE.clear()
    # --- 17/12: modo história "A Linhagem" (capítulo 1): cópia de segurança, mapa sem filtros, missão, pagamento
    import historia as _hi
    _lad = os.environ.get("LOCALAPPDATA")
    os.environ["LOCALAPPDATA"] = os.path.join(tmp, "local")
    _sv = os.path.join(tmp, "local", "HS3", "Saved", "SaveGames", "steam1")
    _env_h, _em_h, _nv_h, _lin_h = k.enviar_comando, k.em_reserva, k.nivel, []
    try:
        _h0 = json.loads(get("/api/historia")[1])
        confere(_h0["iniciada"] is False and len(_h0["capitulos"]) == 12 and "missao" not in _h0 and k.imersao() is False,
                "história: antes de iniciar, só a capa (12 capítulos fechados) e o mapa normal")
        _r = json.loads(post("/api/historia", {"acao": "iniciar"})[1])
        confere(_r.get("ok") is False and "save" in _r.get("erro", "") and not k.dados["historia"]["iniciada"],
                "história: sem save do jogo para copiar, não começa")
        os.makedirs(_sv)
        _orig = {"saveslot_0.sav": os.urandom(5000), "saveslotinfo.sav": b"info" * 50}
        for _n, _b in _orig.items():
            with open(os.path.join(_sv, _n), "wb") as f:
                f.write(_b)
        _r = json.loads(post("/api/historia", {"acao": "iniciar"})[1])
        confere(_r.get("ok") is False and "gravando" in _r.get("erro", "") and not k.dados["historia"]["iniciada"],
                "história: save gravado agora mesmo (jogo salvando) faz esperar, não copia pela metade")
        _velho = time.time() - 120
        for _n in _orig:
            os.utime(os.path.join(_sv, _n), (_velho, _velho))
        _r = json.loads(post("/api/historia", {"acao": "iniciar", "_copia": {"ok": True, "pasta": "x", "arquivos": 0}})[1])
        _pc = k.dados["historia"].get("copia") or ""
        confere(_r.get("ok") is True and _r.get("arquivos") == 2 and os.path.isdir(_pc) and _pc.startswith(k.pasta_carreira()),
                "história: INICIAR guarda a cópia de segurança na pasta da carreira (pedido forjado não pula a cópia)")
        confere(all(open(os.path.join(_pc, "steam1", _n), "rb").read() == _b for _n, _b in _orig.items())
                and os.path.isfile(os.path.join(_pc, "dados_hs3.json")) and os.path.isfile(os.path.join(_pc, "LEIA.txt")),
                "história: a cópia tem os saves iguais aos do jogo e os dados do app")
        confere(all(open(os.path.join(_sv, _n), "rb").read() == _b and abs(os.path.getmtime(os.path.join(_sv, _n)) - _velho) < 2
                    for _n, _b in _orig.items()) and sorted(os.listdir(_sv)) == sorted(_orig),
                "história: o save do jogo fica como estava (o app só lê)")
        # 17/12 13h08: telas de texto pela página (prólogo e abertura antes da missão)
        _pt = json.loads(get("/api/historia")[1])
        _rl0 = json.loads(post("/api/historia", {"acao": "lido", "chave": "abre1"})[1])
        _rl1 = json.loads(post("/api/historia", {"acao": "lido", "chave": "prologo"})[1])
        _pt2 = json.loads(get("/api/historia")[1])
        _rl2 = json.loads(post("/api/historia", {"acao": "lido", "chave": "abre1"})[1])
        _pt3 = json.loads(get("/api/historia")[1])
        confere(_pt.get("tela", {}).get("tipo") == "prologo" and _rl0.get("ok") is False and _rl1.get("ok") and _pt2.get("tela", {}).get("chave") == "abre1"
                and _rl2.get("ok") and "tela" not in _pt3 and _pt3.get("missao", {}).get("id") == "1.1" and _pt3.get("prologo", {}).get("texto"),
                "história: prólogo e abertura do capítulo aparecem na página antes da missão, na ordem, e ficam para reler")
        _r2 = json.loads(post("/api/historia", {"acao": "iniciar"})[1])
        confere(_r2.get("ok") and k.dados["historia"]["copia"] == _pc and k.dados["historia"]["ativa"]["id"] == "1.1",
                "história: iniciar de novo não refaz nada")
        # mapa sem filtros enquanto a missão está em andamento (sem ligar o modo raiz dos Ajustes)
        _z = json.loads(get("/api/zonas_ocupadas")[1])
        confere(k.imersao() is True and k.cfg.get("imersao") is not True and _z.get("zonas") == [] and _z.get("imersao"),
                "história: missão em andamento esconde animais e zonas do mapa")
        post("/api/historia", {"acao": "ajuda", "ligar": True})
        confere(k.imersao() is False and k.dados["historia"]["ativa"]["ajuda_usada"], "história: Ligar ajuda devolve os filtros do mapa")
        post("/api/historia", {"acao": "ajuda", "ligar": False})
        post("/api/historia", {"acao": "pausar"})
        confere(k.imersao() is False and json.loads(get("/api/historia")[1])["pausada"], "história: pausada, os filtros voltam")
        post("/api/historia", {"acao": "retomar"})
        confere(k.imersao() is True, "história: retomada, os filtros saem de novo")
        # abates chegam pelo mesmo caminho dos contratos do Earl
        _calmo = next(v for v in (1, 2, 4, 128, 256, 512) if _hi.nao_percebeu(v))
        _ab = lambda i, **kw: dict({"tipo": "abate_confirmado", "id": i, "especie": "Animals.Types.Rabbit.CottonTail.Colorado", "especie_nome": "Coelho",
                                    "grupo": "coelho", "reserva": "Colorado_BlockOut", "ts": time.time() + 3, "tiros": 1, "distancia_m": 41.0,
                                    "estado_animal": _calmo, "calibre": "Inventory.Ammo.Bullet.22.LR", "arma": "ID_Wildcat", "peso_kg": 1.0,
                                    "pos": {"x": 9e5, "y": 9e5, "z": 0}}, **kw)
        companion.avaliar_missoes(k.dados, _ab(7001), "Colorado")
        k.escrever_hud()
        with open(os.path.join(mod, "hud.txt"), encoding="utf-8") as f:
            _hud = f.read()
        confere("História: Abata 2 coelhos" in _hud and "<Progress>1</> / 2" in _hud, "história: a missão aparece na caixa de objetivos do jogo (1 / 2)")
        _pm = json.loads(get("/api/historia")[1])["missao"]
        confere(_pm["id"] == "1.1" and _pm["progresso"] == 1 and _pm["circulo"]["raio_m"] >= 800 and _pm["aqui"] is True and _pm["kit"],
                "história: painel da missão com progresso, círculo de dica e kit")
        companion.avaliar_missoes(k.dados, _ab(7002), "Colorado")
        _hh = k.dados["historia"]
        confere(_hh["feitas"].get("1.1", {}).get("medalha") == "prata" and _hh["ativa"]["id"] == "1.2",
                "história: abate longe do círculo vale; 1.1 cumprida (prata: a ajuda foi usada) e abre a 1.2")
        # pagamento pelo mesmo caminho dos contratos (referência própria, confirmação do jogo)
        k.enviar_comando = lambda l: _lin_h.extend(l) or True
        k.em_reserva = lambda: True
        k.cfg["limite_diario_creditos"] = 10 ** 7
        k.pagar_pendentes()
        _pg = _hh["pagamentos"][-1]
        confere(f"add_credits 600 {_pg['id']}" in _lin_h and f"add_rep 20 {_pg['id']} NPC.Vendor.Ranger" in _lin_h,
                f"história: missão cumprida paga créditos e reputação ({_lin_h})")
        k.processar({"tipo": "recompensa", "ref": _pg["id"], "recurso": "creditos", "ok": True})
        k.processar({"tipo": "recompensa", "ref": _pg["id"], "recurso": "reputacao", "ok": True})
        _n_antes = len(_lin_h)
        k.pagar_pendentes()
        confere(_pg["status"] == "paga" and len(_lin_h) == _n_antes, "história: pagamento confirmado pelo jogo não é mandado de novo")
        # 1.2: pegadas lidas do jogo (carreira.json do mod)
        _car = lambda n: json.dump({"nivel": 1, "ts": time.time(), "mapas": {"/HS3DefaultMaps/Maps/Colorado/Colorado_BlockOut":
                                    {"pegadas": {"Animals.Types.Deer.WhiteTail.Colorado": n, "Animals.Types.Elk": 99}}}},
                                   open(os.path.join(mod, "carreira.json"), "w", encoding="utf-8"))
        _car(30)
        k.cuidar_historia()
        confere(_hh["ativa"]["id"] == "1.2" and _hh["ativa"]["pegadas"] == 0, "história: pegadas de antes da missão não contam")
        time.sleep(1.1)
        _car(35)
        os.utime(os.path.join(mod, "carreira.json"), (time.time() + 5, time.time() + 5))
        k.cuidar_historia()
        confere("1.2" in _hh["feitas"] and _hh["ativa"]["id"] == "1.3", "história: 5 pegadas novas cumprem a 1.2")
        _t = get("/api/historia")[1].decode("utf-8")
        confere(_hi.MISSAO["1.4"]["titulo"] not in _t and _hi.R.CAPITULOS[1]["pagina"]["texto"][1] not in _t,
                "história: a página não recebe o que ainda não aconteceu (missões seguintes, página do caderno)")
        try:
            _st = get("/api/mapa.jpg?nivel=..%2F..%2Fconfig")[0]
        except urllib.error.HTTPError as e:
            _st = e.code
        confere(_st in (200, 404), "mapa da missão: nome de reserva estranho no pedido não abre outro arquivo")
        # botão de roupa: manda vestir as duas peças do conjunto (comando novo do mod), sem tocar na mochila
        _hh["ativa"] = _hi._nova_ativa("6.6", time.time(), k.dados.get("dia_jogo", 0))
        _cat = [{"id": "D_Top_Jacket_Browning_XPO_Pro_StoreItem", "nome": "XPO Pro – Camo Max 5", "parte": "Cosmetics.Character.Clothing.Top",
                 "item": "HS3ClothingDataAsset:D_Top_Jacket_Browning_XPO_Pro", "preco": 450},
                {"id": "D_Pants_Browning_XPO_Pro_StoreItem", "nome": "Bib XPO Pro RF Pants – Camo MAX 5", "parte": "Cosmetics.Character.Clothing.Bottom",
                 "item": "HS3ClothingDataAsset:D_Pants_Browning_XPO_Pro", "preco": 382}]
        _cat_ant, _eq_ant = k.catalogo, k.equipamento
        k.catalogo = lambda: _cat
        k.equipamento = lambda: {"comprados": [{"id": c["id"]} for c in _cat], "roupa": [], "mochila": []}
        k.estado = dict(k.estado, moedas={"Currency.Credits": 50000})
        k._hist_kit = None
        del _lin_h[:]
        _rr = k.historia_acao({"acao": "roupa"})
        confere(_rr.get("ok") and len(_lin_h) == 1 and _lin_h[0].startswith("vestir Cosmetics.Character.Clothing.Top=HS3ClothingDataAsset:D_Top_Jacket_Browning_XPO_Pro "
                "Cosmetics.Character.Clothing.Bottom=HS3ClothingDataAsset:D_Pants_Browning_XPO_Pro ") and not any("mochila" in l for l in _lin_h),
                f"história: botão de roupa manda vestir a parte de cima e a calça, sem mexer na mochila ({_lin_h})")
        k.equipamento = lambda: {"comprados": [], "roupa": [], "mochila": []}
        k._hist_kit = None
        del _lin_h[:]
        _rr = k.historia_acao({"acao": "roupa"})
        confere(_rr.get("comprou") == 2 and len(_lin_h) == 2 and all(l.startswith("comprar D_") for l in _lin_h), "história: roupa que falta é comprada antes de vestir")
        k.estado = dict(k.estado, moedas={"Currency.Credits": 100})
        k._hist_kit = None
        del _lin_h[:]
        _rr = k.historia_acao({"acao": "roupa"})
        confere(_rr.get("adiantamento") == 732 and _hh["divida"] == 732 and len(_lin_h) == 1 and _lin_h[0].startswith("add_credits 732 adi"),
                f"história: sem dinheiro para um item da missão, o Earl adianta a diferença ({_rr}, {_lin_h})")
        k.catalogo, k.equipamento = _cat_ant, _eq_ant
        # --- 19/12 (pegada lida na hora): com missão de pegadas ativa, o app pede ao mod a leitura rápida do contador
        _peg = os.path.join(mod, "pegadas_missao.txt")
        _ant_peg = _hh.get("ativa")
        _hh["ativa"] = _hi._nova_ativa("1.2", time.time(), 3)
        k._hist_peg = None
        k.cuidar_historia()
        _lig = open(_peg, encoding="utf-8").read()
        _hh["pausada"] = True
        k.cuidar_historia()
        _pau = open(_peg, encoding="utf-8").read()
        _hh["pausada"] = False
        _hh["ativa"] = _hi._nova_ativa("1.3", time.time(), 3)
        k.cuidar_historia()
        confere(_lig == "1" and _pau == "0" and open(_peg, encoding="utf-8").read() == "0",
                "história: missão de pegadas liga a leitura rápida do contador no mod; pausada ou outra missão, desliga")
        # --- 19/12 22h55: distância do abate = a da bala no save (a da ficha), não a do corpo depois do cão buscar
        import populacao as _pop
        _ab_ant, _ts_ant = list(k.dados["abates"]), dict(_pop.TIROS_SAVE)
        k.dados["abates"] = [{"id": 991, "distancia_m": 3.2, "especie": "x"}, {"id": 992, "distancia_m": 50, "especie": "y"}]
        _pop.TIROS_SAVE.clear()
        _pop.TIROS_SAVE.update({991: {"tiros": [{"distancia_m": 133.4}]}, 992: {"tiros": [{"distancia_m": 0}]}})
        _n = k.corrigir_distancias()
        confere(_n == 1 and k.dados["abates"][0]["distancia_m"] == 133.4 and k.dados["abates"][0]["distancia_mod_m"] == 3.2
                and k.dados["abates"][1]["distancia_m"] == 50 and k.corrigir_distancias() == 0,
                "abate: distância corrigida pela bala do save (pato 3 m → 133 m); sem dado no save fica como estava")
        k.dados["abates"] = _ab_ant
        _pop.TIROS_SAVE.clear()
        _pop.TIROS_SAVE.update(_ts_ant)
        k._dist_assin = None
        # --- 19/12 (melhoria 4): chamador que já estava na mão (arma_mao.json antigo) vale com o jogo numa reserva
        _hh["ativa"] = _hi._nova_ativa("1.3", time.time(), 3)
        with open(os.path.join(mod, "arma_mao.json"), "w", encoding="utf-8") as _f:
            json.dump({"ts": time.time() - 600, "item": "ID_Caller_Elk", "classe": "B_CallerInstance_Elk_C"}, _f)
        k.cache = type(k.cache)()
        _er = k.em_reserva
        k.em_reserva = lambda: False
        k.cuidar_historia()
        _fora = list(_hh["ativa"].get("chamadores") or [])
        k.em_reserva = lambda: True
        k.cuidar_historia()
        k.em_reserva = _er
        confere(_fora == [] and _hh["ativa"].get("chamadores") == ["B_CallerInstance_Elk_C"],
                f"história: chamador já na mão conta com o jogo numa reserva; sem jogo, arquivo velho não conta ({_fora})")
        _hh["ativa"] = _ant_peg
        # --- 17/12 15h18 (versão 3 da história): o grande do lago e o herdeiro saem do censo do save
        import historia_app as _ha
        import painel as _pn
        import populacao as _po
        import simulacao as _si
        _g_ant = (_pn.centros_bandos, _si.bandos_vivos, getattr(k, "populacao", None), k.nivel, _hh.get("ativa"), _hh.get("lago"))
        _regua = _po._REGUA.pop("Animals.Types.Elk", None)
        _elk = lambda i, sexo, idade, pot, bando: {"id": i, "especie": "Animals.Types.Elk", "sexo": sexo, "idade_dias": idade, "potencial": pot, "bando": bando}
        _pop = {"animais": {a["id"]: a for a in (_elk(501, 0, 2400, 0.90, 5), _elk(502, 0, 2300, 0.70, 5), _elk(503, 0, 500, 0.80, 5),
                                                 _elk(504, 1, 2000, 0.95, 5), _elk(601, 0, 2500, 0.99, 6))}, "bandos": {}}
        _zs = lambda x, y: [{"x": x - 30000, "y": y}, {"x": x + 30000, "y": y}]
        _cen = {"g1": {"x": _ha.LAGO["x"] + 20000, "y": _ha.LAGO["y"], "especie": "Animals.Types.Elk", "zonas": _zs(_ha.LAGO["x"] + 20000, _ha.LAGO["y"])},
                "g2": {"x": _ha.LAGO["x"] + 900000, "y": _ha.LAGO["y"], "especie": "Animals.Types.Elk", "zonas": _zs(_ha.LAGO["x"] + 900000, _ha.LAGO["y"])}}
        try:
            k.populacao = {"Colorado_BlockOut": _pop}
            k.nivel = lambda: "Colorado_BlockOut"
            _pn.centros_bandos = lambda c: _cen
            _si.bandos_vivos = lambda c, pop=None, centros=None: {"g1": {"chave": "Animals.Types.Elk|5"}, "g2": {"chave": "Animals.Types.Elk|6"}}
            _hh["lago"] = None
            _hh["ativa"] = _hi._nova_ativa("10.6", time.time(), 3)
            _m106 = _hi.missao_atual(_hh)
            k.em_reserva = lambda: False
            _si_vazio, _si_cheio = (lambda c, pop=None, centros=None: {}), _si.bandos_vivos
            k.historia_lago(_hh, _m106, _hh["ativa"])
            confere(not _hh.get("lago"), "história: fora da reserva, o app espera para escolher o grande do lago (não sabe onde os bandos vivem)")
            k.em_reserva = lambda: True
            k.historia_lago(_hh, _m106, _hh["ativa"])
            _lg = _hh["lago"]
            confere(_lg["grande"] == 501 and _lg["herdeiro"] == 503 and _lg["chave"] == "Animals.Types.Elk|5" and abs(_lg["circulo"]["x"] - _cen["g1"]["x"]) < 100
                    and _lg["circulo"]["raio_m"] >= 1200 and _lg["grande_info"]["classe"] and _lg["herdeiro_info"]["classe"] == "Jovem",
                    f"história: o grande é o melhor macho adulto do bando mais perto do lago, e o herdeiro o melhor macho novo do mesmo bando ({_lg})")
            _pl = json.loads(get("/api/historia")[1])["missao"]
            confere(_pl["alvo_lago"]["qual"] == "herdeiro" and _pl["alvo_lago"]["escolhido"] and abs(_pl["circulo"]["x"] - _cen["g1"]["x"]) < 100
                    and "herdeiro" in _pl["objetivos"][0]["txt"], "história: o cartão da 10.6 mostra o herdeiro escolhido e o círculo do bando dele")
            _antes = dict(_lg)
            _en = json.loads(get("/api/historia_ensaio")[1])
            confere(_en["lago"]["grande"] == 501 and _en["lago"]["herdeiro"] == 503 and _en["censo"] == 5 and _hh["lago"] == _antes,
                    "história: a conferência (ensaio) diz quem seria escolhido sem tocar na história em andamento")
            k.historia_lago(_hh, _m106, _hh["ativa"])
            confere(_hh["lago"] == _antes, "história: com os dois vivos no save, a escolha não muda")
            k.dados["abates"].append({"id": 501, "especie": "Animals.Types.Elk"})      # o grande foi abatido fora da missão
            k.historia_lago(_hh, _m106, _hh["ativa"])
            confere(_hh["lago"]["grande"] == 502 and _hh["lago"]["herdeiro"] == 503 and _hh["lago"].get("grande_trocou"),
                    "história: o grande sumiu (abatido): o maior macho que ficou no mesmo bando passa a ser o grande")
            del _pop["animais"][503]                                                   # o herdeiro morreu no save
            _pop.pop("_bandos", None)
            k.historia_lago(_hh, _m106, _hh["ativa"])
            confere(_hh["lago"]["herdeiro"] is None and "o_herdeiro" in _hh["ativa"]["solto"] and _hi.alvo_lago(_hh, _hi.cond_de(_m106, _hh["ativa"])) == (None, None),
                    "história: bando sem outro macho: a 10.6 aceita qualquer macho (nunca fica sem saída)")
            # 12.7: marcado de longe, vale ao chegar a menos de 80 m (posição ao vivo do animal)
            _hh["ativa"] = _hi._nova_ativa("12.7", time.time(), 3)
            k.dados["marcados"]["502"] = {"sexo": 0, "reserva": "Colorado_BlockOut"}
            _hi.avaliar(k.dados, {"tipo": "marcado", "id": 502, "especie": "Animals.Types.Elk", "ts": time.time() + 3, "hora": 10.0, "distancia_m": 300.0})
            _eu = k.estado["pos"]
            _viz = lambda dx: json.dump({"ts": time.time(), "animais": [{"id": 502, "especie": "Animals.Types.Elk", "x": _eu["x"] + dx, "y": _eu["y"]}]},
                                        open(os.path.join(mod, "animais.json"), "w", encoding="utf-8"))
            _viz(20000)
            k.historia_perto(_hh["ativa"])
            _longe_ok = _hh["ativa"]["id"] == "12.7" and bool(_hh["ativa"].get("longe"))
            time.sleep(1.1)
            _viz(6000)
            os.utime(os.path.join(mod, "animais.json"), (time.time() + 9, time.time() + 9))
            k.historia_perto(_hh["ativa"])
            confere(_longe_ok and "12.7" in _hh["feitas"] and _hh["ativa"]["id"] == "12.8",
                    "história: 12.7 marcada de longe fecha quando o caçador chega a menos de 80 m do grande")
            # sem leitura dos bandos: espera um pouco e escolhe o melhor macho adulto da reserva
            _si.bandos_vivos = _si_vazio
            _hh["lago"] = None
            _hh["ativa"] = _hi._nova_ativa("12.7", time.time(), 3)
            _m127 = _hi.missao_atual(_hh)
            k.historia_lago(_hh, _m127, _hh["ativa"])
            _esperou = not _hh.get("lago")
            _hh["ativa"]["lago_desde"] = time.time() - _ha.LAGO_ESPERA_S - 1
            k.historia_lago(_hh, _m127, _hh["ativa"])
            confere(_esperou and _hh["lago"]["grande"] == 601 and not _hh["lago"].get("circulo"),
                    "história: sem saber onde os bandos vivem, espera e depois escolhe o melhor macho adulto da reserva (círculo do roteiro)")
        finally:
            _pn.centros_bandos, _si.bandos_vivos, k.populacao, k.nivel = _g_ant[:4]
            _hh["ativa"], _hh["lago"] = _g_ant[4], _g_ant[5]
            _hh["feitas"].pop("12.7", None)
            if _regua is not None:
                _po._REGUA["Animals.Types.Elk"] = _regua
            k.dados["abates"] = [x for x in k.dados["abates"] if x.get("id") != 501]
            k._hist_kit = None
        # decisão pela página e recomeçar
        _hh["ativa"], _hh["decisao_pendente"] = None, 1
        _pd = json.loads(get("/api/historia")[1])
        confere(_pd.get("decisao", {}).get("n") == 1 and "missao" not in _pd, "história: decisão esperando aparece na página no lugar da missão")
        _hh["paginas"] = sorted(set(_hh.get("paginas") or []) | {3})        # fim do capítulo 3 ainda não lido: decide depois
        _hh["lidos"] = [x for x in _hi._ja_passou(_hh) if x != "fecha3"]   # o que já passou neste teste conta como lido
        _rd0 = json.loads(post("/api/historia", {"acao": "decidir", "n": 1, "opcao": "B"})[1])
        _pf = json.loads(get("/api/historia")[1])
        _rf = json.loads(post("/api/historia", {"acao": "lido", "chave": _pf.get("tela", {}).get("chave")})[1])
        confere(_rd0.get("ok") is False and _pf.get("tela", {}).get("tipo") == "fechamento" and _pf["tela"]["botao"] == "Continuar"
                and _pf.get("decisao", {}).get("n") == 1 and _rf.get("ok"),
                "história: o fim do capítulo aparece antes da decisão, e só depois de lido dá para decidir")
        _rd = json.loads(post("/api/historia", {"acao": "decidir", "n": 1, "opcao": "B"})[1])
        confere(_rd.get("ok") and _hi.opcao(k.dados["historia"], 1) == "B" and k.dados["historia"]["ativa"], "história: decisão escolhida pela página abre a missão seguinte")
        # voltar para a cópia: jogo fechado, guarda o save em uso e devolve o save e os dados do app ao ponto da cópia
        _cs = json.loads(get("/api/historia_copias")[1])
        confere(len(_cs["copias"]) == 1 and _cs["copias"][0]["arquivos"] == 2 and _cs["jogo_aberto"] is False, "história: a cópia de segurança aparece na lista de Ajustes")
        with open(os.path.join(_sv, "saveslot_0.sav"), "wb") as f:
            f.write(b"save depois de jogar a historia")
        os.utime(os.path.join(_sv, "saveslot_0.sav"), (_velho, _velho))
        _rv0 = json.loads(post("/api/historia_voltar", {"id": "../../etc"})[1])
        _jr = companion.compat.jogo_rodando
        companion.compat.jogo_rodando = lambda: True
        _rv1 = json.loads(post("/api/historia_voltar", {"id": _cs["copias"][0]["id"]})[1])
        companion.compat.jogo_rodando = _jr
        confere(_rv0.get("ok") is False and _rv1.get("ok") is False and "Feche o jogo" in _rv1.get("erro", "")
                and open(os.path.join(_sv, "saveslot_0.sav"), "rb").read() == b"save depois de jogar a historia",
                "voltar para a cópia: nome estranho ou jogo aberto não mexem em nada")
        with open(k.caminho("events.jsonl"), "ab") as f:      # abate da linha do tempo que vai ficar para trás
            f.write(json.dumps({"tipo": "abate", "id": 778899, "especie_jogo": "Animals.Types.Rabbit.CottonTail.Colorado", "tiros": 1, "estado_animal": 2097408,
                                "calibre": "Inventory.Ammo.Bullet.22.LR", "arma": "ID_Winchester_Wildcat_SA_22LR"}).encode() + b"\n")
        _antes_voltar = time.time()
        _rv = json.loads(post("/api/historia_voltar", {"id": _cs["copias"][0]["id"]})[1])
        confere(_rv.get("ok") and all(open(os.path.join(_sv, _n), "rb").read() == _b for _n, _b in _orig.items()),
                f"voltar para a cópia: o save do jogo volta igual ao da cópia ({_rv})")
        confere(all(os.path.getmtime(os.path.join(_sv, _n)) >= _antes_voltar - 2 for _n in _orig),
                "voltar para a cópia: o save devolvido fica com a data de agora (a nuvem da Steam não grava por cima)")
        k.ciclo()
        confere(k.dados["eventos_offset"] == os.path.getsize(k.caminho("events.jsonl")) and not any(str(a.get("id")) == "778899" for a in k.dados["abates"]),
                "voltar para a cópia: os abates feitos depois da cópia não voltam para o histórico do app")
        confere(open(os.path.join(_rv.get("guardado", "x"), "steam1", "saveslot_0.sav"), "rb").read() == b"save depois de jogar a historia"
                if _rv.get("ok") else False, "voltar para a cópia: o save que estava em uso fica guardado antes da troca")
        confere(not (k.dados.get("historia") or {}).get("iniciada") and json.loads(get("/api/historia")[1])["iniciada"] is False,
                "voltar para a cópia: os dados do app voltam ao ponto de antes da história")
        for _n in _orig:                                       # o save devolvido tem a data de agora: "parado há 20 s"
            os.utime(os.path.join(_sv, _n), (_velho, _velho))
        _rn = json.loads(post("/api/historia", {"acao": "iniciar"})[1])
        confere(_rn.get("ok") and len(json.loads(get("/api/historia_copias")[1])["copias"]) == 2, "depois de voltar dá para iniciar de novo, com cópia nova")
        _rc = json.loads(post("/api/historia", {"acao": "recomecar"})[1])
        confere(_rc.get("ok") and not k.dados["historia"]["iniciada"], "história: recomeçar volta à capa")
        # o UE4SS falhou ao iniciar: aviso sem esperar os 5 min do "mod mudo"
        _ue = os.path.join(tmp, "Win64_historia", "ue4ss")
        _pm_ = os.path.join(_ue, "Mods", "HS3Discovery")
        os.makedirs(_pm_)
        with open(os.path.join(_ue, "UE4SS.log"), "w", encoding="utf-8") as f:
            f.write("[info] UE4SS\n[error] Fatal Error: Post-initialization: Was unable to find 'Engine.Default__GameModeBase'\n")
        _agora = time.time()
        confere(companion.compat.ue4ss_falhou(_pm_, _agora - 600, _agora + 60) is True, "mod: Fatal Error no fim do UE4SS.log = o jogo abriu sem mod")
        confere(companion.compat.ue4ss_falhou(_pm_, _agora + 30, _agora + 60) is False, "mod: se o mod respondeu depois, não é falha")
        confere(companion.compat.ue4ss_falhou(_pm_, _agora - 600, _agora) is False, "mod: registro ainda sendo escrito espera")
        with open(os.path.join(_ue, "UE4SS.log"), "w", encoding="utf-8") as f:
            f.write("[info] UE4SS\n[info] Mod HS3Discovery started\n")
        confere(companion.compat.ue4ss_falhou(_pm_, _agora - 600, _agora + 60) is False and companion.compat.ue4ss_falhou(None, 0) is False,
                "mod: registro sem erro (ou sem pasta do mod) não avisa")
    finally:
        k.enviar_comando, k.em_reserva, k.nivel = _env_h, _em_h, _nv_h
        k.dados.pop("historia", None)
        if _lad is None:
            os.environ.pop("LOCALAPPDATA", None)
        else:
            os.environ["LOCALAPPDATA"] = _lad
    # 20/12: card da missão cumprida no meio da tela do jogo
    import historia_png as _hp
    from caminhos import WEB_DIR as _WD
    _hh2 = k.dados.setdefault("historia", {})
    _fe_ant = dict(_hh2.get("feitas") or {})
    _hh2.setdefault("feitas", {})["1.2"] = {"id": "1.2", "em": time.time(), "medalha": "ouro", "extras": ["sem_abate", "mesmo_dia"]}
    _hh2.setdefault("feitas", {})
    _hh2["iniciada"] = _hh2.get("iniciada") or time.time()
    _cds = k.historia_cards_jogo("1.2")
    _imgs = [{"descoberta": _hp.desenhar_descoberta, "missao": _hp.desenhar_missao, "decisao": _hp.desenhar_decisao}[t](dd, _WD) for t, dd in _cds]
    confere([t for t, _ in _cds][:1] == ["descoberta"] and _cds[0][1]["titulo"] == "Ler o chão" and all(i.size[0] > 900 for i in _imgs),
            f"história: cards do fim da missão para o jogo ({[t for t, _ in _cds]}, {[i.size for i in _imgs]})")
    # 20/12: arma da missão exata, do tipo certo, variando e guardada na missão aberta
    import historia_app as _ha
    import historia
    confere(_ha._tipo_ok("Rifle semiautomático .308 Win", "Rifle semiautomático") and not _ha._tipo_ok("Rifle semiautomático .308 Win", "Rifle de ferrolho")
            and _ha._tipo_ok("Espingarda calibre 12", "Espingarda de bomba") and _ha._tipo_ok("Rifle .22 LR", "Rifle semiautomático")
            and not _ha._tipo_ok("Arco recurvo", "Arco composto"), "história: arma do kit do tipo que a missão pede")
    _sv = [({"id": f"A{i}", "item": f"ID_A{i}", "nome": f"Arma {i}"}, [{"id": f"M{i}a", "nome": "m a", "calibre": "X"}, {"id": f"M{i}b", "nome": "m b", "calibre": "X"}]) for i in range(4)]
    _hh2 = k.dados["historia"]
    _hh2["ativa"] = {"id": "2.5"}
    _e1 = k._historia_arma_escolhida(historia.MISSAO["2.5"], _sv, "X")
    _e2 = k._historia_arma_escolhida(historia.MISSAO["2.5"], list(reversed(_sv)), "X")
    _hh2.setdefault("feitas", {})["2.4"] = {"arma": _e1[0]["item"]}
    _e3 = k._historia_arma_escolhida(historia.MISSAO["2.6"], _sv, "X")
    confere(_e1 == _e2 and _hh2["ativa"]["kit_escolha"]["arma"] == _e1[0]["id"] and _e3[0]["item"] != _e1[0]["item"],
            "história: arma exata guardada na missão aberta; a já usada fica para depois")
    _hh2["ativa"] = None
    # 20/12 22h30: card do rastro segue o sangramento do jogo, não só o órgão (loba no pulmão com 20 de 100 seguia viva)
    _lb = {"id": 1, "orgaos": ["Animals.Organs.Ribs", "Animals.Organs.Lungs"], "vivo": True, "sangue": 20, "tiros": 1, "hora": 5}
    _alv_ant = k.alvejados
    k.alvejados = lambda: {"1": _lb}
    _r1 = dict(k.tiro_do_rastro({"CreatureId": 1}))["Fatal"]
    _lb["sangue"] = 300
    _r2 = dict(k.tiro_do_rastro({"CreatureId": 1}))["Fatal"]
    k.alvejados = _alv_ant
    confere(_r1.startswith("não") and _r2.startswith("sim"), f"card do rastro pelo sangramento ({_r1} / {_r2})")
    # 21/12: Pergunte ao Earl (Gemini). Sem rede: a chamada é simulada.
    import earl_ia
    import io as _io
    import urllib.error as _ue
    _ctx = k.earl_contexto()
    confere(isinstance(json.loads(_ctx), dict), "Earl: o contexto vira JSON")
    _pedidos = []

    class _Resp:
        def __init__(self, d):
            self.d = d

        def read(self):
            return json.dumps(self.d).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def _abre(seq):
        def abrir(req, timeout=None):
            _pedidos.append(json.loads(req.data))
            x = seq.pop(0)
            if isinstance(x, int):
                raise _ue.HTTPError(req.full_url, x, "erro", {}, _io.BytesIO(_ERRO.get(x, b"")))
            return _Resp(x)
        return abrir
    _ERRO = {400: b'{"error":{"message":"Unknown name thinkingConfig.thinkingLevel"}}',
             429: b'{"error":{"message":"Quota exceeded for GenerateRequestsPerDayPerProjectPerModel-FreeTier quota"}}',
             403: b'{"error":{"message":"API key not valid. Please pass a valid API key.","status":"PERMISSION_DENIED"}}'}
    _ok = {"candidates": [{"content": {"parts": [{"text": "pensando", "thought": True},
                                                 {"text": json.dumps({"pergunta": "onde tem uapiti?", "resposta": "Ao norte, a 800 m."})}]}}]}
    _r, _e = earl_ia.chamar_gemini("CHAVE", _ctx, audio_wav=b"RIFF", abrir=_abre([400, _ok]))
    confere(_e is None and _r["resposta"] == "Ao norte, a 800 m." and _r["pergunta"] == "onde tem uapiti?"
            and "thinkingConfig" not in _pedidos[-1]["generationConfig"]
            and _pedidos[-1]["contents"][0]["parts"][-1]["inline_data"]["mime_type"] == "audio/wav",
            "Earl: áudio vai junto, resposta lida e sem o ajuste que o modelo recusou")
    _r, _e = earl_ia.chamar_gemini("CHAVE", _ctx, pergunta="oi", abrir=_abre([429] * len(earl_ia.MODELOS)))
    confere(_r is None and "cota" in _e, f"Earl: cota do dia acabou ({_e})")
    _r, _e = earl_ia.chamar_gemini("CHAVE", _ctx, pergunta="oi", abrir=_abre([503, 429, _ok]))
    confere(_e is None and _r["modelo"] == earl_ia.MODELOS[2], "Earl: modelo fora do ar ou sem cota, tenta o seguinte")
    def _mudo(req, timeout=None):
        raise TimeoutError("The read operation timed out")
    _seq_mudo = [_mudo, _ok]

    def _abre_mudo(req, timeout=None):
        x = _seq_mudo.pop(0)
        return x(req, timeout) if callable(x) else _Resp(x)
    _r, _e = earl_ia.chamar_gemini("CHAVE", _ctx, pergunta="oi", abrir=_abre_mudo)
    confere(_e is None and _r["modelo"] == earl_ia.MODELOS[1], "Earl: modelo mudo, tenta o seguinte")
    _r, _e = earl_ia.chamar_gemini("CHAVE", _ctx, pergunta="oi", abrir=_abre([403]))
    confere(_r is None and "chave" in _e.lower(), "Earl: chave recusada")
    confere(earl_ia.chamar_gemini("", _ctx, pergunta="oi")[1].startswith("Falta a chave"), "Earl: sem chave")
    _wav, _seg = earl_ia.wav_de([earl_ia.array.array("h", [0] * 16000)])
    confere(_wav[:4] == b"RIFF" and abs(_seg - 1.0) < 0.01, "Earl: o áudio do microfone vira WAV")
    # 21/12: contador do uso do Gemini (dia da cota no calendário do Pacífico; zera 5h de Brasília em dezembro)
    import gemini_uso
    import datetime as _dt
    _t_brt = lambda a, m, d, h, mi=0: _dt.datetime(a, m, d, h + 3, mi, tzinfo=_dt.timezone.utc).timestamp()
    confere(gemini_uso.dia_da_cota(_t_brt(2026, 12, 21, 4, 59)) == "2026-12-20" and gemini_uso.dia_da_cota(_t_brt(2026, 12, 21, 5, 0)) == "2026-12-21",
            "uso do Gemini: o dia da cota vira às 5h de Brasília (dezembro)")
    confere(gemini_uso.dia_da_cota(_t_brt(2026, 7, 10, 3, 59)) == "2026-07-09" and gemini_uso.dia_da_cota(_t_brt(2026, 7, 10, 4, 0)) == "2026-07-10",
            "uso do Gemini: no verão de lá vira às 4h de Brasília")
    confere(abs(gemini_uso.proxima_virada(_t_brt(2026, 12, 21, 12, 39)) - _t_brt(2026, 12, 22, 5, 0)) < 1, "uso do Gemini: hora em que zera")
    _uso_antes = gemini_uso.resumo()["total"]
    # 21/12 (só o que é falado usa a chave; sem chave, como antes): ordem ao cão que o Windows não entendeu
    _okc = {"candidates": [{"content": {"parts": [{"text": json.dumps({"frase": "pega pega"})}]}}]}
    _fr, _e = earl_ia.entender_cao("CHAVE", _wav, ["pega", "pega pega", "vem"], abrir=_abre([503, _okc]))
    _esq = _pedidos[-1]["generationConfig"]["responseSchema"]["properties"]["frase"]["enum"]
    confere(_fr == "pega pega" and _e is None and "nenhuma" in _esq and "vem" in _esq, f"cão pelo Gemini: escolhe da lista ({_fr}, {_e})")
    _nen = {"candidates": [{"content": {"parts": [{"text": json.dumps({"frase": "nenhuma"})}]}}]}
    confere(earl_ia.entender_cao("CHAVE", _wav, ["vem"], abrir=_abre([_nen]))[0] is None, "cão pelo Gemini: barulho não vira ordem")
    confere(earl_ia.entender_cao("", _wav, ["vem"])[0] is None, "cão pelo Gemini: sem chave, nada sai do PC")
    k.cfg["gemini_chave"] = "CHAVE"
    _ec = earl_ia.entender_cao
    earl_ia.entender_cao = lambda *a, **kw: ("vai lá", None)
    try:
        _vg = k._voz_gemini([earl_ia.array.array("h", [0] * 16000)], "", None)
        confere(_vg[0] is None, "cão pelo Gemini: mandar o cão longe continua só pelo Windows")
        earl_ia.entender_cao = lambda *a, **kw: ("fica", None)
        _vg = k._voz_gemini([earl_ia.array.array("h", [0] * 16000)], "", None)
        confere(_vg[0] == "Stay" and "Gemini" in _vg[1], f"cão pelo Gemini: entendeu e manda o comando ({_vg[:2]})")
        k.cfg["gemini_voz_cao"] = False
        confere(k._voz_gemini([earl_ia.array.array("h", [0] * 16000)], "", None)[2] is None, "cão pelo Gemini: desligado em Ajustes")
    finally:
        earl_ia.entender_cao = _ec
        k.cfg.pop("gemini_voz_cao", None)
        k.cfg.pop("gemini_chave", None)
    _u = gemini_uso.resumo()
    _uc = {x["uso"]: x for x in _u["usos"]}
    _mc = {x["modelo"]: x for x in _u["modelos"]}
    confere(_u["total"] == _uso_antes + 2 and _uc["cao"]["pedidos"] == 2 and _mc[earl_ia.MODELOS[0]]["falhas"] >= 1,
            f"uso do Gemini: conta os pedidos do cão e o modelo cheio ({_u['total']}, {_uc.get('cao')})")
    gemini_uso.registrar("pergunta", "modelo-x", "cota_dia")
    _u = gemini_uso.resumo()
    confere("modelo-x" in _u["esgotados"] and os.path.exists(gemini_uso.ARQUIVO) and k.earl_status()["uso"]["dia"] == _u["dia"],
            "uso do Gemini: marca a cota do dia que acabou, grava e aparece nos Ajustes")
    # aviso falado sem chave nem conexão: sai como sempre saiu
    import cards_jogo as _cj
    _avisar = lambda *a, **kw: _cj.CardsJogo.avisar(k, *a, **kw)
    _avisar("Chegou à espreita. Vento a favor.", titulo="Chegou à espreita", falar=True, card=False)
    confere(k.aviso_tecla["falar"] is True and k.aviso_tecla["silencio"] is False, "aviso falado sem chave: como antes")
    # 21/12 9h: Earl ao vivo (WebSocket próprio): quadros e a resposta montada
    import earl_live
    import struct as _st

    class _Sock:
        def __init__(self, entrada):
            self.entrada, self.saida = bytearray(entrada), bytearray()

        def recv(self, n):
            p = bytes(self.entrada[:n])
            del self.entrada[:n]
            return p

        def sendall(self, b):
            self.saida += b
    _ws = earl_live.WS.__new__(earl_live.WS)
    _ws.sobra, _ws.trava = b"", threading.Lock()
    _grande = json.dumps({"x": "a" * 70000}).encode()
    _quadros = (bytes([0x89, 2]) + b"oi"                                   # ping (responde pong)
                + bytes([0x01, 3]) + b'{"a' + bytes([0x80, 4]) + b'":1}'  # texto em dois pedaços
                + bytes([0x82, 127]) + _st.pack(">Q", len(_grande)) + _grande)
    _ws.s = _Sock(_quadros)
    _m1, _m2 = json.loads(_ws.receber()), json.loads(_ws.receber())
    _pong = bytes(_ws.s.saida)
    confere(_m1 == {"a": 1} and len(_m2["x"]) == 70000 and _pong[0] == 0x8A, "Earl ao vivo: lê quadros (pedaços, grande, ping)")
    _ws.s.saida = bytearray()
    _ws.enviar('{"ola": 1}')
    _q = bytes(_ws.s.saida)
    _mk = _q[2:6]
    confere(_q[0] == 0x81 and _q[1] & 0x80 and bytes(c ^ _mk[i % 4] for i, c in enumerate(_q[6:])) == b'{"ola": 1}',
            "Earl ao vivo: envia texto mascarado")
    _resp = []
    _lv = earl_live.EarlLive.__new__(earl_live.EarlLive)
    _lv.tocar_voz, _lv.alto, _lv.log, _lv.trocar = False, None, lambda *a: None, False
    _lv.ao_responder = lambda p, r, o: _resp.append((p, r, o))
    _lv._novo_turno("tecla")
    _lv._conteudo({"turnComplete": True})          # aviso atrasado da resposta anterior: não fecha a pergunta nova
    confere(_lv._turno["origem"] == "tecla" and not _resp, "Earl ao vivo: aviso atrasado não fecha a pergunta nova")
    _lv._conteudo({"inputTranscription": {"text": "onde tem "}})
    _lv._conteudo({"inputTranscription": {"text": "pato?"}, "modelTurn": {"parts": [{"inlineData": {"mimeType": "audio/pcm;rate=24000", "data": "AAAA"}}]}})
    _lv._conteudo({"outputTranscription": {"text": "No lago, a 300 m ao sul."}})
    _lv._conteudo({"turnComplete": True})
    confere(_resp == [("onde tem pato?", "No lago, a 300 m ao sul.", "tecla")], f"Earl ao vivo: monta pergunta e resposta ({_resp})")
    class _WSf:
        def __init__(self):
            self.saida = []

        def enviar(self, d, op=1):
            self.saida.append(d)
    _lv.ws, _lv._trava, _lv._pronto = _WSf(), threading.Lock(), threading.Event()
    _lv._pronto.set()
    _ta = _lv.aviso("Alvo abatido.")
    confere(_ta is not None and earl_live.MARCA_RECADO in _lv.ws.saida[-1] and _lv.aviso("outro") is None,
            "Earl ao vivo: aviso falado vai como turno próprio e não atropela outro")
    _lv._conteudo({"outputTranscription": {"text": "Pronto, o bicho caiu."}, "turnComplete": True})
    confere(_resp[-1] == ("Alvo abatido.", "Pronto, o bicho caiu.", "aviso"), "Earl ao vivo: aviso fecha o turno")
    _conv_n = len(k.dados.get("earl_conversa") or [])
    k._earl_live_respondeu("Alvo abatido.", "Pronto, o bicho caiu.", "aviso")
    confere(len(k.dados.get("earl_conversa") or []) == _conv_n, "Earl ao vivo: aviso não entra na conversa")
    k.cfg["earl_ia"] = True
    k._earl_live = _lv
    _lv.tocar_voz = True
    _lv.pronto = lambda: True
    _fp = earl_ia.falar_pc
    earl_ia.falar_pc = lambda t: None
    try:
        _avisar("Chegou à espreita.", titulo="Chegou à espreita", falar=True, card=False)
        confere(k.aviso_tecla["falar"] is False and k.aviso_tecla["silencio"] is False,
                "aviso falado com o Earl ao vivo: fala no PC e o app não repete")
        k.cfg["earl_avisos_voz"] = False
        _avisar("Chegou à espreita.", titulo="Chegou à espreita", falar=True, card=False)
        confere(k.aviso_tecla["falar"] is True, "aviso falado: opção desligada volta ao de antes")
    finally:
        time.sleep(0.3)
        earl_ia.falar_pc = _fp
        k._earl_live = None
        k.cfg["earl_ia"] = False
        k.cfg.pop("earl_avisos_voz", None)
    # 21/12 14h42 (teste no jogo): pergunta sem fala e o Earl leu "AVISO DO APP PARA FALAR: ..." inventando um urso
    _cortes = []
    _lv.ao_cortar = lambda o: _cortes.append(o)
    _resp.clear()
    _lv._novo_turno("tecla")
    _lv._conteudo({"outputTranscription": {"text": "AVISO DO APP PARA "}})
    _lv._conteudo({"outputTranscription": {"text": "FALAR: Yannes, tem um urso-negro a 2245 metros."}})
    confere(_lv._turno["cortada"] is True, "Earl ao vivo: fala que lê a etiqueta do app é cortada")
    _lv._conteudo({"turnComplete": True})
    confere(_cortes == ["tecla"] and not _resp, "Earl ao vivo: resposta cortada não é guardada e o caçador é avisado")
    confere(earl_live.fala_proibida("[Recado do app] cuidado") and earl_live.fala_proibida("Dados do app: x")
            and not earl_live.fala_proibida("Yannes, tem aviso de urso a leste."), "Earl ao vivo: só corta quando a fala COMEÇA pela etiqueta")
    confere("[RECADO DO APP]" in earl_ia.SISTEMA_LIVE and "AVISO DO APP PARA FALAR" not in earl_ia.SISTEMA_LIVE
            and "peça para repetir" in earl_ia.SISTEMA_LIVE, "Earl ao vivo: regra do recado e do áudio vazio")
    _dd = _lv._dados("{}", "PERGUNTA DO JOGADOR: oi")["clientContent"]
    confere(_dd["turnComplete"] is True and len(_dd["turns"]) == 2 and _lv._dados("{}")["clientContent"]["turnComplete"] is False,
            "Earl ao vivo: dados antes da pergunta não pedem resposta")
    # 21/12 17h: narração da história (voz do Gemini, guardada no PC)
    import base64 as _b64
    import narrador
    _tela_n = {"tipo": "fechamento", "cap": 1, "titulo": "O caderno", "texto": ["Primeiro parágrafo", "Segundo."],
               "pagina": {"titulo": "Página 1", "texto": ["Regra do primeiro tiro."]}}
    _fl = narrador.roteiro_tela(_tela_n)
    confere([q for q, _ in _fl] == ["narrador", "narrador", "walter"] and _fl[0][1] == "Fim do capítulo 1. O caderno. Primeiro parágrafo. Segundo."
            and _fl[2][1] == "Regra do primeiro tiro.", f"narração: tela → narrador e, na página do caderno, a voz do dono dele ({_fl})")
    _fm = narrador.roteiro_missao({"cap": 2, "n": 3, "titulo": "Prato pequeno", "motivo": "Encomenda antiga", "fala": "Duas codornas.", "agente": "acougueiro"})
    confere(_fm == [("narrador", "Capítulo 2, missão 3. Prato pequeno. Encomenda antiga."), ("acougueiro", "Duas codornas.")],
            f"narração: missão → narrador conta o motivo e o personagem faz o pedido ({_fm})")
    confere(len(narrador._blocos([("narrador", "a"), ("earl", "b"), ("narrador", "c"), ("guarda", "d")])) == 2,
            "narração: no máximo 2 vozes por pedido")
    _c2 = narrador.corpo_pedido(_fm, "gemini-3.8-flash-tts")
    _sv = _c2["generationConfig"]["speechConfig"]["multiSpeakerVoiceConfig"]["speakerVoiceConfigs"]
    confere([x["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] for x in _sv] == [narrador.VOZES["narrador"], narrador.VOZES["acougueiro"]]
            and _c2["contents"][0]["parts"][1]["speech_metadata"]["speaker"] == "Açougueiro"
            and _c2["generationConfig"]["responseModalities"] == ["AUDIO"], "narração: pedido com duas vozes e quem fala cada parte")
    _c1 = narrador.corpo_pedido([("narrador", "Oi.")], "gemini-3.1-flash-tts-preview")
    confere("voiceConfig" in _c1["generationConfig"]["speechConfig"] and "speech_metadata" not in _c1["contents"][0]["parts"][0],
            "narração: modelo anterior recebe o texto simples")
    confere(narrador.chave_cache(_fm) == narrador.chave_cache(list(_fm)) and narrador.chave_cache(_fm) != narrador.chave_cache(_fm[:1]),
            "narração: o mesmo texto tem sempre o mesmo arquivo guardado")
    _pcm = (b"\x10\x20" * 24000)
    _pedidos_n = []

    class _RespN:
        def __init__(self, corpo):
            self.corpo = corpo

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps(self.corpo).encode("utf-8")

    def _abrir_n(req, timeout=None):
        _pedidos_n.append(req.full_url)
        if "3.8-flash-tts" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 429, "cota", {}, _io.BytesIO(b'{"error":{"message":"PerDay"}}'))
        return _RespN({"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000",
                                                                         "data": _b64.b64encode(_pcm).decode()}}]}}]})
    _wav_n, _mod_n, _erro_n = narrador.sintetizar("k", _fm, abrir=_abrir_n)
    confere(_wav_n and _mod_n == "gemini-3.8-flash-lite-tts" and abs(narrador.duracao_wav(_wav_n) - 1.0) < 0.01 and len(_pedidos_n) == 2,
            f"narração: sem cota num modelo, passa para o seguinte e devolve o WAV ({_mod_n}, {_erro_n}, {len(_pedidos_n)} pedidos)")
    _sint_ant = narrador.sintetizar
    _chamadas_n = []
    narrador.sintetizar = lambda chave, falas, **kw: (_chamadas_n.append(falas) or (_wav_n, "m", None))
    _pasta_n = tempfile.mkdtemp()
    k.narracao_pasta = lambda: _pasta_n
    k.cfg["gemini_chave"] = "chave-de-teste"
    _w1, _e1 = k.narracao_wav(_fm)
    _w2, _e2 = k.narracao_wav(_fm)
    confere(_w1 == _wav_n and _w2 == _wav_n and len(_chamadas_n) == 1 and k.narracao_guardada(_fm) == _wav_n,
            "narração: cada texto gasta a chave uma vez só (o segundo pedido usa o áudio guardado)")
    _wv, _tp = k.narracao_dos_cards([("missao", {"cap": 2, "n": 3, "titulo": "Prato pequeno", "motivo": "Encomenda antiga", "fala": "Duas codornas.", "agente": "acougueiro"}),
                                     ("decisao", None)])
    confere(_wv == [_wav_n, None] and _tp == [15, 15], f"narração: card do jogo usa só o áudio já guardado e fica pelo menos 15 s ({_tp})")
    k.cfg["narracao_historia"] = False
    confere(k.narracao_dos_cards([("missao", {"titulo": "x", "fala": "y"})]) == (None, None) and not k.narracao_ligada(),
            "narração: desligada nos Ajustes, o card sai sem voz")
    k.cfg.pop("narracao_historia")
    narrador.sintetizar = lambda chave, falas, **kw: (None, None, "A cota de voz do dia acabou")
    _w3, _e3 = k.narracao_wav([("narrador", "Outro texto.")])
    confere(_w3 is None and "cota" in _e3, "narração: sem cota, devolve o motivo e nada quebra")
    # 21/12 19h27: a voz começa quando o card entra na tela do jogo (o mod avisa) e o card sai depois do fim da voz
    import earl_live as _el
    _pasta_c = tempfile.mkdtemp()
    os.makedirs(os.path.join(_pasta_c, "cards"))
    _cam_ant, _alto_ant, _nome_ant = k.caminho, _el.AltoFalante, narrador.os.name
    _tocou = []

    class _AltoN:
        def __init__(self, taxa=24000):
            self.fmt = type("F", (), {"nSamplesPerSec": taxa})()

        def tocar(self, pcm):
            _tocou.append(time.time())

        def tocando(self):
            return time.time() - _tocou[-1] < 0.3

        def parar(self):
            pass

        fechar = parar

    def _na_tela(txt):
        with open(os.path.join(_pasta_c, "cards", "historia_na_tela.txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(txt + "\n")

    def _tempo_c():
        with open(os.path.join(_pasta_c, "cards", "historia_tempo.txt"), encoding="utf-8") as fh:
            return fh.read().strip().split("\t")
    try:
        k.caminho = lambda nome: os.path.join(_pasta_c, nome)
        _el.AltoFalante = _AltoN
        confere(not k.narracao_mod_avisa(), "narração: mod antigo (sem aviso) é reconhecido")
        _na_tela("0\t0")
        confere(k.narracao_mod_avisa(), "narração: mod novo diz que avisa quando o card aparece")
        narrador.os.name = "nt"
        try:
            k.narracao_tocar([_wav_n, _wav_n], [15, 15], card=77)
        finally:
            narrador.os.name = _nome_ant
        time.sleep(0.6)
        confere(not _tocou, "narração: a voz espera o card entrar na tela")
        _t_c = time.time()
        _na_tela("77\t0")
        while not _tocou and time.time() - _t_c < 2:           # 26/12: a máquina do CI às vezes passa de 0,4 s
            time.sleep(0.05)
        time.sleep(0.2)
        confere(len(_tocou) == 1 and _tocou[0] - _t_c < 2 and _tempo_c() in (["77", "0", "3"], ["77", "0", "4"]),
                f"narração: a voz começa junto com o card, que fica até o fim dela ({_tempo_c()})")
        time.sleep(0.6)
        confere(len(_tocou) == 1, "narração: a voz do 2º card espera o 2º card")
        _na_tela("77\t1")
        time.sleep(0.45)
        confere(len(_tocou) == 2 and _tempo_c()[:2] == ["77", "1"], "narração: 2º card com a voz dele")
    finally:
        k.narracao_parar()
        k.caminho, _el.AltoFalante, narrador.os.name = _cam_ant, _alto_ant, _nome_ant
    # 21/12 19h37: volume da voz nos Ajustes
    import array as _arr
    _pv = _arr.array("h", [10000, -10000, 32767, -32768]).tobytes()
    _meio = _arr.array("h")
    _meio.frombytes(_el.com_volume(_pv, 50))
    confere(list(_meio) == [2500, -2500, 8191, -8192] and _el.com_volume(_pv, 100) == _pv and not any(_el.com_volume(_pv, 0))
            and len(_el.com_volume(_pv + b"x", 50)) == len(_pv) + 1, "volume: 100 não muda, 50 baixa para um quarto da onda, 0 cala")
    confere(_el.volume_pct(None) == _el.VOLUME_PADRAO and _el.volume_pct(500) == 100 and _el.volume_pct(-3) == 0, "volume: padrão e limites")
    confere(k.configurar("volume_earl", 35)["ok"] and k.voz_volume("earl") == 35 and k.voz_volume("narracao") == _el.VOLUME_PADRAO
            and k.earl_status()["volume"] == 35 and not k.configurar("volume_earl", "alto")["ok"],
            "volume: Earl e narração têm controles separados, guardados na configuração")
    _toc = []
    _nt_ant = k.narracao_tocar
    k.narracao_tocar = lambda wavs, **kw: _toc.append((wavs, kw)) or True
    k.voz_ouvir_volume("narracao")
    confere(_toc and narrador.duracao_wav(_toc[0][0][0]) <= 5.1 and _toc[0][1] == {"qual": "narracao"}, "volume: Ouvir toca um áudio já guardado, até 5 s")
    del k.narracao_tocar
    k.cfg.pop("volume_earl", None)
    _fontes = [open(os.path.join(RAIZ, "bridge", f), encoding="utf-8").read() for f in ("earl_live.py", "voz_cao.py")]
    confere(all("windll.winmm" not in f for f in _fontes), "som: cada alto-falante e microfone tem a sua ligação com o winmm")
    narrador.sintetizar = _sint_ant
    k.cfg.pop("gemini_chave")
    del k.narracao_pasta

    # 21/12 17h36 (usuário: "Pode tirar cópia, copiado, etc")
    confere(earl_ia.sem_radio("Tem uapiti a 501 metros ao norte. Cópia?") == "Tem uapiti a 501 metros ao norte."
            and earl_ia.sem_radio("Veado a leste. Copiado. Mantenha o foco.") == "Veado a leste."
            and earl_ia.sem_radio("Vá pelo vale, câmbio") == "Vá pelo vale."
            and earl_ia.sem_radio("Guardei uma cópia do mapa para você.") == "Guardei uma cópia do mapa para você."
            and earl_ia.sem_radio("Copiado.") == "Copiado.",
            "Earl: fecho de rádio (cópia, copiado, câmbio) sai do fim da resposta; no meio da frase nada muda")
    confere("copiado" in earl_ia.SISTEMA and "copiado" in earl_ia.SISTEMA_LIVE and "falando no rádio" not in earl_ia.SISTEMA_LIVE,
            "Earl: as regras proíbem o jeito de rádio, por escrito e ao vivo")

    # 21/12 17h40: pedidos de moradores nos contratos (texto do Gemini; a regra é sempre a do app)
    import avulsas
    _lista_m = avulsas.moradores_de("Colorado")
    _ids_m = {"a1", "b2"}
    confere(avulsas.conferir({"id": "a1", "morador": "Hank", "motivo": "Os coelhos roeram as caixas das colmeias e ele quer o bando longe da cerca"}, _ids_m, _lista_m)
            == {"quem": "Hank, apicultor do vale", "motivo": "Os coelhos roeram as caixas das colmeias e ele quer o bando longe da cerca."},
            "moradores: texto bom vira quem pediu e por quê")
    confere(all(avulsas.conferir(x, _ids_m, _lista_m) is None for x in (
        {"id": "a1", "morador": "Walter", "motivo": "Quer carne para o inverno que vem chegando no vale"},
        {"id": "a1", "morador": "Hank", "motivo": "Precisa de 3 coelhos para a festa da escola do vale"},
        {"id": "a1", "morador": "Hank", "motivo": "O velho Penway deixou a cerca aberta e os bichos entraram"},
        {"id": "zz", "morador": "Hank", "motivo": "Os coelhos roeram as caixas das colmeias dele de novo"},
        {"id": "a1", "morador": "Hank", "motivo": "Curto"})),
            "moradores: nome de fora da lista, número, nome da história, contrato desconhecido ou texto curto são descartados")
    confere(avulsas.conferir({"id": "b2", "morador": "Ruth", "motivo": "As crianças da escola querem ver de perto a coleira do cão de caça"}, _ids_m, _lista_m) is not None,
            "moradores: palavra comum que contém nome da história (escola, coleira) não é barrada")

    def _abrir_m(req, timeout=None):
        _corpo_m = json.loads(req.data.decode("utf-8"))
        confere("Hank" in _corpo_m["contents"][0]["parts"][0]["text"] and "Marque 10 animais" in _corpo_m["contents"][0]["parts"][0]["text"],
                "moradores: o pedido leva a lista de moradores e o objetivo do contrato")
        return _RespN({"candidates": [{"content": {"parts": [{"text": json.dumps([
            {"id": "a1", "morador": "Ruth", "motivo": "Ela quer mostrar aos alunos quais bichos andam perto da escola nesta época"},
            {"id": "b2", "morador": "Fulano", "motivo": "Texto de um morador que não existe na lista da reserva"}])}]}}]})
    _ach_m, _err_m = avulsas.pedir_motivos("k", [{"id": "a1", "titulo": "Relatório", "objetivo": "Marque 10 animais diferentes com o binóculo.", "fala": "x", "contratante": "Earl"},
                                                 {"id": "b2", "titulo": "Outro", "objetivo": "y", "fala": "z", "contratante": "Earl"}], "Colorado", abrir=_abrir_m)
    confere(_err_m is None and list(_ach_m) == ["a1"] and _ach_m["a1"]["quem"] == "Ruth, professora da escola",
            f"moradores: um pedido para várias ofertas; só fica o que passou na conferência ({_ach_m}, {_err_m})")
    confere(k.avulsa_serve({"status": "oferta", "origem": "local"}) and not k.avulsa_serve({"status": "oferta", "origem": "local", "prazo_min": 45})
            and not k.avulsa_serve({"status": "oferta", "origem": "local", "pedido": {"quem": "x"}}) and not k.avulsa_serve({"status": "paga", "origem": "local"})
            , "moradores: só contrato comum em oferta ou ativo ganha pedido")
    _ch_m = k.cfg.get("gemini_chave")
    k.cfg["gemini_chave"] = ""
    _sem_m = k.avulsas_ligado()
    k.cfg["gemini_chave"] = "x"
    k.cfg["gemini_contratos"] = False
    confere(not _sem_m and not k.avulsas_ligado(), "moradores: sem chave ou desligado nos Ajustes, nada é pedido")
    k.cfg.pop("gemini_contratos")
    if _ch_m is None:
        k.cfg.pop("gemini_chave")
    else:
        k.cfg["gemini_chave"] = _ch_m

    # 21/12 16h35: toque curto na tecla = o Earl comenta o último tiro (abate ou ferido vivo, o mais recente)
    _ab_ant, _alv_ant2 = k.dados.get("abates"), k.alvejados
    k.dados["abates"] = []
    # 22/12: ficha do app na tela de abate do jogo (dados e desenho; a parte do mod depende do jogo)
    _pa = k.painel_abate_dados({"id": 7, "especie": "Animals.Types.Bison.American.Plains", "especie_nome": "Bisão das planícies", "sexo_nome": "Fêmea",
                                "idade_dias": 1058, "peso_kg": 240.52, "orgaos": ["Animals.Organs.Flesh", "Animals.Organs.Ribs", "Animals.Organs.Lungs.Right"],
                                "distancia_m": 271.64, "vento_ms": 12.0, "calibre": "Inventory.Ammo.Bullet.338.WM", "arma": "ID_X", "genetica": 0.62, "potencial": 0.71,
                                "censo_info": {"n": 14, "machos": 3, "femeas": 11}, "segundos_ate_morte": 72, "correu_m": 120.4, "lendario": 1})
    confere(_pa["fatal"] == "Pulmão direito" and _pa["numeros"][0] == ("Distância", "272", "m") and _pa["numeros"][1] == ("Vento", "43", "km/h")
            and _pa["depois"] == "120 m" and _pa["depois_sub"] == "em 18 s" and _pa["bando_sub"] == "3 machos, 11 fêmeas" and "vale empalhar" in _pa["dica"],
            f"ficha da tela de abate: dados na hora do abate ({_pa})")
    confere(not any("pontos" in str(x) or "medalha" in str(x) for x in _pa), "ficha da tela de abate: não adianta a nota nem a medalha")
    _cl_ant, _pl_ant = k.classe_idade, k.painel_abate_ligado
    k.classe_idade = lambda x: "Adulto maduro"
    confere(k.painel_abate_dados({"id": 1, "sexo_nome": "Fêmea"})["classe"] == "Adulta madura" and k.painel_abate_dados({"id": 1, "sexo_nome": "Macho"})["classe"] == "Adulto maduro",
            "ficha da tela de abate: idade concorda com o sexo")
    k.classe_idade = _cl_ant
    _flags = []
    for _l in (True, False):
        k.painel_abate_ligado = lambda _l=_l: _l
        k.escrever_flag_card()
        with open(k.caminho("card_jogo.txt"), encoding="utf-8") as f:
            _flags.append("p" in f.read())
    k.painel_abate_ligado = _pl_ant
    k.escrever_flag_card()
    confere(_flags == [True, False], "ficha da tela de abate: a chave de Ajustes chega ao mod")
    import painel_abate_png
    confere(painel_abate_png.desenhar(_pa, companion.WEB_DIR).size == (821, 1043), "ficha da tela de abate: desenha no tamanho do painel do jogo")
    confere(painel_abate_png.desenhar(k.painel_abate_dados({"id": 1}), companion.WEB_DIR).size == (821, 1043), "ficha da tela de abate: abate sem dados não quebra")
    k.alvejados = lambda: {}
    _ditos = []
    _mostrar_ant = k._earl_mostrar
    k._earl_mostrar = lambda p, r, erro=False: _ditos.append((p, r))
    confere(k.earl_tiro_para_comentar() is None and k.earl_comentar_tiro().get("sem_tiro") and "nenhum tiro" in _ditos[-1][1],
            "Earl comenta o tiro: sem tiro, responde sozinho (não gasta a chave)")
    k.dados["abates"] = [{"ts": 100, "especie_nome": "Uapiti", "sexo_nome": "Macho", "peso_kg": 312.4, "distancia_m": 143.2, "tiros": 1,
                          "orgaos_nome": ["Costelas", "Pulmão"], "vital": True, "segundos_ate_morte": 9.0, "calibre_compativel": True,
                          "medalha_nivel": 3, "nota_manejo": {"motivos": ["+1 abate limpo"]}, "hora_jogo": 6.5}]
    _tc = k.earl_tiro_para_comentar()
    confere(_tc["resultado"] == "abatido" and _tc["especie"] == "Uapiti" and _tc["medalha"] == "ouro" and _tc["peso_kg"] == 312
            and _tc["onde_pegou"] == ["Costelas", "Pulmão"] and _tc["hora_do_jogo"] == "06:30", f"Earl comenta o tiro: dados do abate ({_tc})")
    k.alvejados = lambda: {"7": {"id": 7, "hora": 200, "vivo": True, "especie": "Animals.Types.Predator.Wolf", "sexo": 1, "tiros": 1,
                                 "orgaos": ["Animals.Organs.Flesh", "Animals.Organs.Lungs"], "sangue": 20}}
    _tf = k.earl_tiro_para_comentar()
    confere(_tf["resultado"].startswith("ferido") and _tf["morre_do_ferimento"] is False and _tf["sangramento_pct_do_que_mata"] == 20
            and _tf["sexo"] == "fêmea", f"Earl comenta o tiro: o ferido mais recente vem antes do abate ({_tf})")
    confere((k._earl_tiros() or {}).get("ultimo_tiro_em_detalhe", {}).get("resultado", "").startswith("ferido"),
            "Earl: a pergunta normal já leva os dados completos do último tiro (uma tecla só)")
    # 21/12 19h13: carneiro caído e ainda não recolhido (formato real do alvejados.json: "hora", sem "ts" e sem espécie)
    k.dados["abates"][0].update({"id": 1, "tiro_ticks": 638352000000000000})
    _lobo = {"id": 7, "hora": 638350594360000000, "vivo": True, "especie": "Animals.Types.Wolf.Gray", "tiros": 1, "sangue": 9,
             "orgaos": ["Animals.Organs.Lungs"]}
    _carn = {"id": 697781, "hora": 638352815490000000, "vivo": False, "especie": "Animals.Types.Sheep.Bighorn.Colorado", "tiros": 1,
             "sangue": 180, "na_hora": False, "orgaos": ["Animals.Organs.Flesh", "Animals.Organs.Ribs", "Animals.Organs.Lungs"],
             "origem": {"x": 276060.0, "y": -123163.0}, "pos": {"x": 266578.0, "y": -109487.0}}
    k.alvejados = lambda: {"7": _lobo}
    confere(k.earl_tiro_para_comentar()["especie"] == "Uapiti", "Earl: ferido antigo não passa na frente do abate mais novo")
    _marca_l = k._earl_marca_tiro()
    k.alvejados = lambda: {"7": _lobo, "697781": _carn}
    _tm = k.earl_tiro_para_comentar()
    confere(_tm["resultado"].startswith("caiu morto") and _tm["especie"] == "Carneiro-selvagem" and _tm["pegou_orgao_vital"]
            and 150 <= _tm["distancia_aproximada_do_tiro_m"] <= 170, f"Earl: animal caído e não recolhido já é o último tiro ({_tm})")
    confere(k._earl_marca_tiro() != _marca_l, "Earl: tiro novo refaz os dados na hora, sem esperar os 20 s")
    k.alvejados = lambda: {"697781": {x: y for x, y in _carn.items() if x not in ("vivo", "especie", "pos")}}
    confere(k.earl_tiro_para_comentar()["resultado"].startswith("acertou"), "Earl: sem saber se caiu, diz que acertou")
    k.dados["abates"].append(dict(k.dados["abates"][0], id=697781, especie_nome="Carneiro-selvagem", tiro_ticks=638352815490000000))
    k.alvejados = lambda: {"7": _lobo, "697781": _carn}
    confere(k.earl_tiro_para_comentar()["resultado"] == "abatido", "Earl: depois de recolher, valem os dados completos do abate")
    k.dados["abates"].pop()
    _lobo2 = dict(_lobo, hora=638352900000000000, sangue=20)
    k.alvejados = lambda: {"7": _lobo2}
    _perg = []
    _ep_ant = k.earl_perguntar
    k.earl_perguntar = lambda **kw: _perg.append(kw) or {"ok": True}
    k.earl_comentar_tiro(origem="tecla")
    confere(_perg and _perg[0]["mostrar"] == earl_ia.PERGUNTA_TIRO and "DADOS DESTE TIRO" in _perg[0]["texto"] and '"sangramento_pct_do_que_mata":20' in _perg[0]["texto"]
            and _perg[0]["origem"] == "tecla", "Earl comenta o tiro: manda os dados do tiro e guarda só a pergunta curta")
    k.earl_perguntar, k._earl_mostrar, k.alvejados = _ep_ant, _mostrar_ant, _alv_ant2
    k.dados["abates"] = _ab_ant
    _cg = earl_ia.chamar_gemini
    earl_ia.chamar_gemini = lambda *a, **kw: ({"pergunta": "e o tiro?", "resposta": "Foi bom.", "modelo": "m"}, None)
    try:
        confere(not k.earl_perguntar(texto="oi").get("ok"), "Earl: desligado não pergunta")
        k.cfg["earl_ia"] = True
        _rp = k.earl_perguntar(texto="e o tiro?")
        confere(_rp.get("ok") and k.dados["earl_conversa"][-1]["resposta"] == "Foi bom." and k.aviso_tecla["texto"] == "Earl: Foi bom."
                and k.earl_status()["conversa"][0]["resposta"] == "Foi bom.", "Earl: responde, guarda a conversa e avisa o celular")
    finally:
        earl_ia.chamar_gemini = _cg
        k.cfg["earl_ia"] = False
    _hh2["feitas"] = _fe_ant
finally:
    if servidor:
        servidor.shutdown()
    os.chdir(RAIZ)
    shutil.rmtree(tmp, ignore_errors=True)

print()
# 09/12: mods de exemplo do UE4SS de uma instalação antiga faziam o jogo atualizado fechar ao entrar na reserva
import instalador as _inst  # noqa: E402
_d = tempfile.mkdtemp()
_m = os.path.join(_d, "ue4ss", "Mods")
os.makedirs(_m)
_antigo = ("KismetDebuggerMod : 1\r\nCheatManagerEnablerMod : 1\r\nActorDumperMod : 0\r\nConsoleEnablerMod : 1\r\n"
           "HS3Discovery : 1\r\n\r\n; Built-in keybinds, do not move up!\r\nKeybinds : 1\r\n")
with open(os.path.join(_m, "mods.txt"), "wb") as _f:
    _f.write(_antigo.encode("utf-8"))
_fora = _inst.desligar_mods_exemplo(_d)
_novo = open(os.path.join(_m, "mods.txt"), "rb").read().decode("utf-8")
confere(sorted(_fora) == ["CheatManagerEnablerMod", "ConsoleEnablerMod", "Keybinds", "KismetDebuggerMod"],
        "mods.txt: os mods de exemplo ligados são desligados")
confere("HS3Discovery : 1" in _novo and "CheatManagerEnablerMod : 0" in _novo and "\r\n" in _novo,
        "mods.txt: o HS3Discovery continua, o resto vai a 0 e as quebras de linha do Windows ficam")
confere(open(os.path.join(_m, "mods.txt.antes_app"), "rb").read().decode("utf-8") == _antigo,
        "mods.txt: cópia do original guardada")
confere(_inst.desligar_mods_exemplo(_d) == [], "mods.txt: na segunda vez não mexe em nada")
confere(_inst.desligar_mods_exemplo(tempfile.mkdtemp()) == [], "mods.txt: sem UE4SS não faz nada")

# 14/12: caça pequena não fica no save; entradas e saídas dela não são nascimento nem morte natural no censo
import censo as _censo          # noqa: E402
import populacao as _pop        # noqa: E402
_r = {"eventos": [{"tipo": "novo", "especie": "Animals.Types.Rabbit.CottonTail.Colorado", "id": 1},
                  {"tipo": "morte", "especie": "Animals.Types.Elk", "id": 2, "causa": "natural"},
                  {"tipo": "morte", "especie": "Animals.Types.Bird.Dove.Mourning", "id": 3, "causa": "natural"}],
      "fotos": [{"dia": 1, "especies": {"Animals.Types.Elk": [3], "Animals.Types.Hare.JackRabbit": [2]}}],
      "ultimo": {"5": ["Animals.Types.Bird.Goose.Canada"], "6": ["Animals.Types.Elk"]}}
confere(_censo.limpar_pequenos(_r) == 2 and [e["id"] for e in _r["eventos"]] == [2], "censo: tira eventos de caça pequena")
# 20/12: munição que não entrou depois de pôr a arma é pedida de novo
_env = []
class _Tm:
    def __init__(self, t, f): self.f = f
    def start(self): self.f()
_tm_ant, _env_ant, _er_ant = threading.Timer, k.enviar_comando, k.em_reserva
threading.Timer = _Tm
k.enviar_comando = lambda l: _env.append(list(l)) or True
k.em_reserva = lambda: True
os.makedirs(os.path.dirname(k.caminho("armas.json")), exist_ok=True)
with open(k.caminho("armas.json"), "w", encoding="utf-8") as _f:
    json.dump({"ts": time.time(), "municao": {"DA_SXPBlackShadow_StoreItem": ["D_Ammo_Buckshot_20G_StoreItem"]}}, _f)
k._conferir_municao([("DA_SXPBlackShadow_StoreItem", "D_Ammo_Birdshot_20G_StoreItem")], 1)
_repet = [x for x in _env if x and x[0].startswith("mochila municao")]
with open(k.caminho("armas.json"), "w", encoding="utf-8") as _f:
    json.dump({"ts": time.time(), "municao": {"DA_SXPBlackShadow_StoreItem": ["D_Ammo_Birdshot_20G_StoreItem"]}}, _f)
_env.clear()
k._conferir_municao([("DA_SXPBlackShadow_StoreItem", "D_Ammo_Birdshot_20G_StoreItem")], 1)
threading.Timer, k.enviar_comando, k.em_reserva = _tm_ant, _env_ant, _er_ant
confere(len(_repet) == 2 and _repet[0] == ["mochila municao DA_SXPBlackShadow_StoreItem D_Ammo_Birdshot_20G_StoreItem"]
        and not [x for x in _env if x and x[0].startswith("mochila municao")],
        f"mochila: munição que não entrou é pedida de novo (até 2 vezes); a que entrou não ({_repet})")

# 20/12: a loja diz quais espécies cada chamador atrai, por reserva
import extras as _ex
_ex.ESPECIE_RESERVA.clear()
_ex.mapear_especies({"animais": [
    {"tag": "Animals.Types.Elk", "titulo": "Uapiti", "mapas": ["/HS3DefaultMaps/Maps/DefaultEditor/L_DefaultLobby_DEV", "/X/Colorado_BlockOut"]},
    {"tag": "Animals.Types.Deer.WhiteTail.Texas", "titulo": "Veado-de-cauda-branca", "mapas": ["/X/Texas_a"]},
    {"tag": "Animals.Types.Deer.Roe.Poland", "titulo": "Corça", "mapas": ["/HS3MapDLC_Poland/Maps/Poland/Poland"]}]})
_d1 = _ex._descricao_atrai({"id": "DA_Caller_Deer_StoreItem", "descricao": "Atrai as seguintes espécies animais para sua localização atual"})
_d2 = _ex._descricao_atrai({"id": "DA_Caller_Elk_Terminator", "descricao": ""})
confere(_d1 == "Atrai as seguintes espécies animais: Texas: Veado-de-cauda-branca; Polônia (DLC): Corça." and _d2 == "Atrai: Colorado: Uapiti."
        and _ex._descricao_atrai({"id": "DA_Binoculars", "descricao": "Binóculo."}) == "Binóculo.",
        f"loja: chamador lista as espécies por reserva ({_d1} | {_d2})")
_ex.ESPECIE_RESERVA.clear()
# 19/12 23h14: vida no jogo (diário) e idade ao morrer de velho (jornal)
confere(_censo.idade_morte({"idade": 4800, "vida_max": 5040}) == 13.8 and _censo.idade_morte({"idade": 5100}) == 14.0
        and _censo.idade_morte({}) is None, "censo: idade ao morrer de velho = a maior entre a última idade lida e a idade máxima")
_vp = _censo.vida_por_especie({"Colorado_BlockOut": {"animais": {
    1: {"especie": "Animals.Types.Elk", "vida_max": 5000}, 2: {"especie": "Animals.Types.Elk", "vida_max": 5200},
    3: {"especie": "Animals.Types.Rabbit.CottonTail.Colorado", "vida_max": 900}, 4: {"especie": "Animals.Types.Elk", "vida_max": 0}}}})
confere(list(_vp) == ["Animals.Types.Elk"] and _vp["Animals.Types.Elk"]["n"] == 2 and _vp["Animals.Types.Elk"]["media"] == 14.0,
        f"censo: vida por espécie em anos, sem os pequenos ({_vp})")
_rv = {}
_censo.registrar(_rv, "R", {"mtime": 1, "animais": {7: {"id": 7, "especie": "Animals.Types.Elk", "sexo": 0, "potencial": 0.5, "bando": 1, "idade_dias": 5000, "vida_max": 5040}}}, 1, set())
_ev = _censo.registrar(_rv, "R", {"mtime": 2, "animais": {}}, 2, set())
confere(_ev and _ev[0]["vida_max"] == 5040 and _ev[0]["idade"] == 5000, "censo: a morte guarda a idade máxima")
confere(list(_r["fotos"][0]["especies"]) == ["Animals.Types.Elk"] and list(_r["ultimo"]) == ["6"],
        "censo: tira caça pequena das fotos e do último save")
confere(_pop.pequeno_fora_do_save("Animals.Types.PrairieDog.BlackTail") and not _pop.pequeno_fora_do_save("Animals.Types.Elk"),
        "censo: cão-da-pradaria é caça pequena, alce não")

# 14/12: o mesmo bicho pequeno volta com número novo (impressão digital)
import pequenos as _peq         # noqa: E402
_reg = {}
_pato = dict(id=41974, especie="Animals.Types.Bird.Duck.Black", sexo=0, genetica=0.2843, escala=0.971, idade_dias=1132, x=100, y=100)
_peq.anotar(_reg, "Texas_a", [_pato, dict(_pato, id=5, genetica=0.61)], 5, 1000)
confere(_peq.anotar(_reg, "Texas_a", [dict(_pato, id=74738, x=3000)], 6, 2000) == 1
        and _peq.info(_reg, "Texas_a", 74738)["visitas"] == 2, "caça pequena: reconhece o pato que voltou com outro número")
confere(_peq.anotar(_reg, "Texas_a", [dict(_pato, id=77, x=900000)], 7, 3000) == 0,
        "caça pequena: igual mas longe do grupo é outro bicho")
# 14/12 (conferência): genética quase igual (0,0005) ou idade que subiu mais que os dias passados = outro bicho
confere(_peq.anotar(_reg, "Texas_a", [dict(_pato, id=78, genetica=0.2848)], 7, 3100) == 0
        and _peq.anotar(_reg, "Texas_a", [dict(_pato, id=79, idade_dias=1190)], 7, 3200) == 0
        and _peq.anotar(_reg, "Texas_a", [dict(_pato, id=80, idade_dias=1134)], 8, 3300) == 1,
        "caça pequena: só reconhece com genética igual e idade coerente com os dias passados")
_dd = {"pequenos_vistos": {"Texas_a": [{"visitas": 3, "ids": [1, 2, 3]}, {"visitas": 1, "ids": [9]}]}}
confere(_peq.migrar(_dd) == 1 and _dd["pequenos_vistos"]["Texas_a"][0] == {"visitas": 1, "ids": [3]} and _peq.migrar(_dd) == 0,
        "caça pequena: os 'já visto' da regra antiga voltam a 1, uma vez só")

# 14/12: contratos do Earl só de caça pequena (colônias diferentes, lagoa nova, bicho conhecido)
import missoes as _mi           # noqa: E402
_col = [{"chave": f"PD:{i}", "grupo_ic": "roedor", "tipo": "toca", "x": i * 50000, "y": 0, "especie_nome": "Cão-da-pradaria",
         "lugar": None} for i in range(3)]
_lag = [{"chave": "lagoa:1:1", "x": 0, "y": 0}, {"chave": "lagoa:9:9", "x": 900000, "y": 0}]
_ng = lambda g: {"roedor": "cão-da-pradaria", "pato": "pato"}.get(g, g)
_m = _mi.contrato_pequeno(_col, _lag, ["roedor", "pato"], _ng, 0, "colonias")
_ok = lambda m, ev: _mi.conta(m, dict(ev), lambda *a: True, lambda a: "rifle")
_ev = {"tipo": "abate_confirmado", "grupo": "roedor", "id": 1, "colonia": "PD:0"}
confere(_m and _ok(_m, _ev) and not _ok(_m, dict(_ev, id=2)) and _ok(_m, dict(_ev, id=3, colonia="PD:1")),
        "caça pequena: contrato de colônias diferentes não conta duas vezes a mesma colônia")
_m = _mi.contrato_pequeno(_col, _lag, ["roedor", "pato"], _ng, 0, "lagoa_nova")
_ev = {"tipo": "abate_confirmado", "grupo": "pato", "id": 5, "lagoa": "lagoa:1:1", "lagoa_xy": [0, 0], "lagoa_nova": True}
confere(_m and _ok(_m, _ev) and _ok(_m, dict(_ev, id=6, lagoa_nova=False, lagoa="lagoa:1:2", lagoa_xy=[9000, 0]))
        and not _ok(_m, dict(_ev, id=7, lagoa="lagoa:9:9", lagoa_xy=[900000, 0], lagoa_nova=False)),
        "caça pequena: lagoa nova vale para a lagoa que era nova e não para uma já usada")
_m = _mi.contrato_pequeno(_col, _lag, ["roedor", "pato"], _ng, 0, "conhecido")
confere(_m and not _ok(_m, {"tipo": "abate_confirmado", "grupo": "roedor", "id": 8, "visitas": 1})
        and _ok(_m, {"tipo": "abate_confirmado", "grupo": "roedor", "id": 9, "visitas": 3})
        and not _ok(_m, {"tipo": "abate_confirmado", "grupo": "cervo", "id": 10, "visitas": 3}),
        "caça pequena: bicho conhecido = pequeno já visto 2 vezes ou mais")

# 14/12 (conferência): ronda pelas colônias vale chegando a 100 m no mapa, mesmo sem saber a altura do chão
_col2 = [dict(c, grupo=i) for i, c in enumerate(_col)] + [{"chave": "PD:9", "grupo_ic": "roedor", "tipo": "toca", "x": 9000000, "y": 0,
                                                              "especie_nome": "Cão-da-pradaria", "lugar": None, "grupo": 9}]
_m = _mi.contrato_pequeno(_col2, _lag, ["roedor", "pato"], _ng, 0, "ronda")
_l0 = _m["locais"][0]
_fora = lambda *a: False            # a medida com altura diria "longe"
confere(_mi.conta(_m, {"tipo": "posicao", "pos": {"x": _l0["x"] + 5000, "y": _l0["y"], "z": 99999}}, _fora, None)
        and not _mi.conta(_m, {"tipo": "posicao", "pos": {"x": _l0["x"] + 5000, "y": _l0["y"], "z": 0}}, _fora, None),
        "caça pequena: ronda conta a colônia a 50 m no mapa (uma vez só)")
_esc = {l["hash"] for l in _m["locais"]}
_dist = lambda c: abs(c["x"] - _l0["x"])
confere(max(_dist(c) for c in _col2 if c["chave"] in _esc) <= min([_dist(c) for c in _col2 if c["chave"] not in _esc] or [9e12]),
        "caça pequena: ronda escolhe colônias vizinhas")

import math                     # noqa: E402
import rotas as _rotas          # noqa: E402

# 14/12 18h30 (conferência): viagem com altura conhecida também não pode parar dentro da água (o jogo manda o caçador
# para a cabana). O ponto do lago do Texas vira o seco mais perto; ponto seco fica como está.
_env_v, _niv_v, _est_v, _cmd_v = k.enviar_comando, k.nivel, k.estado, []
k.enviar_comando = lambda l: _cmd_v.extend(l) or True
k.nivel = lambda: "Texas_a"
k.estado = {"pos": {"x": -360940, "y": -156059, "z": -10557}}
try:
    k.viajar(-454047, -196008, -10300)
    _p = [float(v) for v in _cmd_v[-1].split()[1:3]]
    confere(_rotas.seco("Texas_a", _p[0], _p[1], folga=0) and math.hypot(_p[0] + 454047, _p[1] + 196008) < 40000,
            "viagem: ponto com altura conhecida dentro da lagoa vai para a margem seca mais perto")
    k.viajar(-360940, -156059, -10557)
    confere(_cmd_v[-1] == "teleport -360940 -156059 -10557", "viagem: ponto seco com altura conhecida não muda")
finally:
    k.enviar_comando, k.nivel, k.estado = _env_v, _niv_v, _est_v
    k._ponte = None

# 14/12 22h40 (usuário: fêmea de veado-mula de 69 pts deu prata no jogo e o app dizia "sem medalha"): a medalha do
# animal sai pela tabela do sexo dele; sem a tabela da fêmea (dados antigos) vale a do macho, como antes.
_esp_m = {"tag": "Animals.Types.Deer.DesertMule", "medalha_max": 228.0, "medalha_max_femea": 100.0,
          "medalhas": {"Animals.Scoring.Medal.Bronze": 92.0, "Animals.Scoring.Medal.Silver": 147.0,
                       "Animals.Scoring.Medal.Gold": 189.0, "Animals.Scoring.Medal.Platinum": 207.0},
          "medalhas_femea": {"Animals.Scoring.Medal.Bronze": 0.0, "Animals.Scoring.Medal.Silver": 50.0,
                             "Animals.Scoring.Medal.Gold": 75.0, "Animals.Scoring.Medal.Platinum": 90.0}}
_velho = {k: v for k, v in _esp_m.items() if "femea" not in k}
confere(_censo.nivel_medalha(_censo.medalhas_do_sexo(_esp_m, 1)[0], 69) == 2
        and _censo.nivel_medalha(_censo.medalhas_do_sexo(_esp_m, 0)[0], 69) == 0
        and _censo.medalhas_do_sexo(_esp_m, 1)[1] == 100.0 and _censo.medalhas_do_sexo(_esp_m, 0)[1] == 228.0,
        "medalha do animal: fêmea usa a tabela da fêmea e macho a do macho")
confere(_censo.medalhas_do_sexo(_velho, 1) == (_velho["medalhas"], 228.0) and _censo.medalhas_do_sexo(None, 1) == ({}, None),
        "medalha do animal: sem a tabela da fêmea vale a do macho")
_jd_ant, _ab_ant, _rev_ant = k.cache.json, k.dados.get("abates"), k.dados.pop("medalhas_femeas_revistas", None)
_femea = {"especie": "Animals.Types.Deer.DesertMule", "sexo": 1, "pontos_trofeu": 69, "medalha_nivel": 0}
_macho = {"especie": "Animals.Types.Deer.DesertMule", "sexo": 0, "pontos_trofeu": 150, "medalha_nivel": 2}
k.dados["abates"] = [_femea, _macho]
try:
    k.cache.json = lambda caminho, padrao=None: {"especies": [_velho]} if str(caminho).endswith("jogo_dados.json") else _jd_ant(caminho, padrao)
    k.revisar_medalhas_femeas()
    confere(_femea["medalha_nivel"] == 0 and not k.dados.get("medalhas_femeas_revistas"),
            "medalha do animal: com dados antigos do jogo nada muda e a revisão fica esperando")
    k.cache.json = lambda caminho, padrao=None: {"especies": [_esp_m]} if str(caminho).endswith("jogo_dados.json") else _jd_ant(caminho, padrao)
    k.revisar_medalhas_femeas()
    confere(_femea["medalha_nivel"] == 2 and _macho["medalha_nivel"] == 2 and k.dados.get("medalhas_femeas_revistas") is True,
            "medalha do animal: fêmeas já abatidas são refeitas uma vez quando chega a tabela da fêmea")
finally:
    k.cache.json = _jd_ant
    k.dados["abates"] = _ab_ant if _ab_ant is not None else []
    k.dados.pop("medalhas_femeas_revistas", None)
    if _rev_ant is not None:
        k.dados["medalhas_femeas_revistas"] = _rev_ant

# 14/12 22h42 (usuário: "jogo reaberto e não me levou pro último local"): sem o mod dizer se o caçador está no chão
# (segundos depois de passar o tempo), o local confirmado não pode ser trocado por um não confirmado.
_niv2, _emr2, _est2, _up2 = k.nivel, k.em_reserva, k.estado, k.dados.get("ultima_pos")
_alt2, _pausa2, _em2 = getattr(k, "_alturas", []), getattr(k, "pausa_pos_ate", 0), k.estava_em
k.nivel, k.em_reserva = (lambda: "Texas_a"), (lambda: True)
k.estava_em, k.pausa_pos_ate, k.teleporte = "Texas_a", 0, None
k._volta = k._vigia = k._ponte = None
try:
    k.dados["ultima_pos"] = {"Texas_a": {"x": -240000.0, "y": -332000.0, "z": -10650.0, "ts": time.time() - 20, "chao": True, "solo": True}}
    k.estado = {"pos": {"x": -240100.0, "y": -332000.0, "z": -10650.0}}          # sem "chao": o mod ainda não disse
    for _ in range(5):
        k.cuidar_posicao()
    _u = k.dados["ultima_pos"]["Texas_a"]
    confere(_u["solo"] is True and _u["x"] == -240000.0, "último local: sem saber do chão, o local confirmado fica guardado")
    k.estado = {"pos": {"x": -240100.0, "y": -332000.0, "z": -10650.0}, "chao": True}
    for _ in range(5):
        k.cuidar_posicao()
    _u = k.dados["ultima_pos"]["Texas_a"]
    confere(_u["solo"] is True and _u["x"] == -240100.0, "último local: com o caçador no chão, o local novo é guardado")
    k.dados["ultima_pos"]["Texas_a"]["ts"] = time.time() - 600
    k.estado = {"pos": {"x": -250000.0, "y": -332000.0, "z": -10650.0}}
    k._alturas = []
    for _ in range(5):
        k.cuidar_posicao()
    confere(k.dados["ultima_pos"]["Texas_a"]["x"] == -250000.0, "último local: mod que nunca informa o chão continua gravando como antes")
finally:
    k.nivel, k.em_reserva, k.estado, k.estava_em = _niv2, _emr2, _est2, _em2
    k._alturas, k.pausa_pos_ate = _alt2, _pausa2
    if _up2 is not None:
        k.dados["ultima_pos"] = _up2

# 15/12 (usuário: no lugar das dicas do Earl, "DICAS PARA INICIANTES": armas iniciais, espécies, tiro, cães)
import iniciantes as _ini      # noqa: E402
_g = _ini.montar(k)
_ids = [s_["id"] for s_ in _g.get("secoes") or []]
confere(all(x in _ids for x in ("comeco", "armas", "tiro", "perto", "caes", "app"))
        and all(isinstance(t, str) and t for s_ in _g["secoes"] for t in s_.get("itens") or []),
        "dicas para iniciantes: todas as seções montam, mesmo sem dados do jogo")
_d = {"itens": [{"id": "A", "nome": "Rifle", "tipo": "Inventory.Weapon.Type.Rifle.Bolt", "padrao": True, "preco": 1299,
                 "compat": ["Inventory.Ammo.Bullet.243.Win"]},
                {"id": "B", "nome": "Espingarda", "tipo": "Inventory.Weapon.Type.Shotgun.PumpAction", "preco": 749,
                 "compat": ["Inventory.Ammo.Shell.12G"]},
                {"id": "M", "nome": ".243 Win", "tipo": "Cosmetics.Weapons.Attachments.Ammo", "compat": ["Inventory.Ammo.Bullet.243.Win"]}],
      "animais": [{"tag": "Animals.Types.Deer.WhiteTail.Texas", "titulo": "Veado-de-cauda-branca", "mapas": ["/Game/Texas_a"]},
                  {"tag": "Animals.Types.Bird.Pheasant", "titulo": "Faisão-comum", "mapas": ["/Game/Texas_a"]}]}
_cal = [{"animal": "Animals.Types.Deer.WhiteTail.Texas", "compativeis": ["Inventory.Ammo.Bullet.243.Win"], "incompativeis": []},
        {"animal": "Animals.Types.Bird.Pheasant", "compativeis": ["Inventory.Ammo.Shell.12G.Bird"], "incompativeis": []}]
_j_ant, _c_ant, _e_ant, _n_ant, _r_ant = k.cache.json, k.tabela_calibres, k.equipamento, k.nivel, k.em_reserva
try:
    k.cache.json = lambda caminho, padrao=None: _d if str(caminho).endswith("jogo_dados.json") else _j_ant(caminho, padrao)
    k.tabela_calibres, k.equipamento = (lambda: _cal), (lambda: {"comprados": [], "mochila": []})
    k.nivel, k.em_reserva = (lambda: "Texas_a"), (lambda: True)
    _g = _ini.montar(k)
    _s = {s_["id"]: s_ for s_ in _g["secoes"]}
    _a = _s["armas"]["armas"]
    confere(_g["reserva"] == "Texas" and len(_a) == 1 and _a[0]["arma"] == "Rifle" and _a[0]["inicial"]
            and _a[0]["especies"] == [{"nome": "Veado-de-cauda-branca", "municao": ".243 Win"}],
            "dicas para iniciantes: arma que veio com o jogo e a espécie que ela caça, com a munição")
    confere("Espingarda" in _s["compra"]["itens"][0] and "Faisão-comum" in _s["compra"]["itens"][0],
            "dicas para iniciantes: próxima compra é a arma que abre espécie nova")
finally:
    k.cache.json, k.tabela_calibres, k.equipamento, k.nivel, k.em_reserva = _j_ant, _c_ant, _e_ant, _n_ant, _r_ant

# 17/12: regras do modo história (arquivo próprio, sem servidor), rodadas daqui para entrarem na conferência de cada versão
import subprocess  # noqa: E402
_rh = subprocess.run([sys.executable, os.path.join(AQUI, "teste_historia.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rh.returncode != 0:
    print(_rh.stdout[-3000:], _rh.stderr[-2000:])
confere(_rh.returncode == 0, "história: regras do capítulo 1 (tools/teste_historia.py)")
_re = subprocess.run([sys.executable, os.path.join(AQUI, "teste_earl_acoes.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _re.returncode != 0:
    print(_re.stdout[-3000:], _re.stderr[-2000:])
confere(_re.returncode == 0, "Earl: ações por voz (tools/teste_earl_acoes.py)")

_rk = subprocess.run([sys.executable, os.path.join(AQUI, "teste_contratos.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rk.returncode != 0:
    print(_rk.stdout[-3000:], _rk.stderr[-2000:])
confere(_rk.returncode == 0, "contratos: área da ameaça e card de missão cumprida (tools/teste_contratos.py)")

_rc = subprocess.run([sys.executable, os.path.join(AQUI, "teste_cameras.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rc.returncode != 0:
    print(_rc.stdout[-3000:], _rc.stderr[-2000:])
confere(_rc.returncode == 0, "câmeras de trilha: compra, disparo, relatório e limites (tools/teste_cameras.py)")
_rc = subprocess.run([sys.executable, os.path.join(AQUI, "teste_comedouro.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rc.returncode != 0:
    print(_rc.stdout[-3000:], _rc.stderr[-2000:])
confere(_rc.returncode == 0, "comedouro: montagem, chamada a cada 30 s, milho e limites (tools/teste_comedouro.py)")
for _t in ("teste_conduzir.py", "teste_guiados.py"):
    _rc = subprocess.run([sys.executable, os.path.join(AQUI, _t)], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if _rc.returncode != 0:
        print(_rc.stdout[-3000:], _rc.stderr[-2000:])
    confere(_rc.returncode == 0, f"animais guiados (tools/{_t})")

_rv = subprocess.run([sys.executable, os.path.join(AQUI, "teste_carro.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rv.returncode != 0:
    print(_rv.stdout[-3000:], _rv.stderr[-2000:])
confere(_rv.returncode == 0, "trazer o carro (F8): mod e avisos (tools/teste_carro.py)")

_rm = subprocess.run([sys.executable, os.path.join(AQUI, "teste_municao.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rm.returncode != 0:
    print(_rm.stdout[-3000:], _rm.stderr[-2000:])
confere(_rm.returncode == 0, "munição na tela do jogo: teclas, lista e mod (tools/teste_municao.py)")

_rp = subprocess.run([sys.executable, os.path.join(AQUI, "teste_protecao.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _rp.returncode != 0:
    print(_rp.stdout[-3000:], _rp.stderr[-2000:])
confere(_rp.returncode == 0, "proteção contra anti-trapaça: achar, desligar e não deixar ligar (tools/teste_protecao.py)")

# 28/12 (regra do dono): no menu principal o mod não liga gancho nem lê nada; ganchos só dentro da reserva
_ml = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mod", "HS3Discovery", "Scripts", "main.lua"), encoding="utf-8").read()
_cl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mod", "HS3Discovery", "Scripts", "card.lua"), encoding="utf-8").read()
import re as _re
_soltos = [m.start() for m in _re.finditer(r"^pcall\(function\(\)\n    RegisterHook\(", _ml, _re.M)]
confere(not _soltos, "mod: nenhum gancho é ligado ao carregar o mod (só dentro da reserva)")
_c = _ml[_ml.index("local function tryHookAbate"):]
confere("naReserva()" in _c[:_c.index("RegisterHook")], "mod: tryHookAbate só liga o gancho dentro da reserva")
_c = _ml[_ml.index("local function tryCard"):]
confere("naReserva()" in _c[:_c.index("card.lua")], "mod: a ficha no jogo só é ligada dentro da reserva")
# 29/12 (3ª queda no gancho de funções de Blueprint do UE4SS): binóculo, chamado e segure E sem gancho; UE4SS sem os ganchos sem uso
_ra = subprocess.run([sys.executable, os.path.join(AQUI, "teste_avisos.py")], capture_output=True, text=True, encoding="utf-8",
                     env=dict(os.environ, PYTHONIOENCODING="utf-8"))
if _ra.returncode != 0:
    print(_ra.stdout[-3000:], _ra.stderr[-2000:])
confere(_ra.returncode == 0, "binóculo e chamado sem gancho, ganchos sem uso do UE4SS desligados (tools/teste_avisos.py)")
confere('if not ehReserva(s.mapa) and (not valid(store) or menuNaTela(pc)) then return s end' in _ml, "mod: no menu principal o estado só leva o mapa")
# 28/12 14h12 (medido): voltando de uma reserva o menu continua com o save aberto; o que o distingue do casarão é a câmera e a janela do menu
_mn = _ml[_ml.index("local function menuNaTela(pc)"):_ml.index("local function readState()")]
confere("pc:GetViewTarget()" in _mn and 'FindFirstOf("W_HS3MainMenu_C")' in _mn and "w:IsActivated()" in _mn and _mn.index("local menu = true") < _mn.index("pcall("),
        "mod: menu depois de voltar da reserva é reconhecido pela câmera e pela janela do menu; na dúvida é menu")

print("FALHAS:", len(falhas))
sys.exit(1 if falhas else 0)
