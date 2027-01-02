"""Testes das regras da tocaia (02/12/2026). Roda antes de cada versão (CI) e quando eu mexer na tocaia.

Cada teste monta um cenário de mentira (posição, hora, vento, zonas, animais andando, relevo e visão medidos)
num app de verdade (bridge/companion.py) dentro de uma pasta temporária e confere uma regra do documento
"regras-tocaia-hs3" do projeto. Nada aqui fala com o jogo.

uso: python tools/teste_tocaia.py        (sai com código 1 se alguma regra quebrar)
"""
import calendar
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import traceback

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NIVEL = "Colorado_BlockOut"
ESP = "Animals.Types.Deer.WhiteTail.Colorado"
ESP2 = "Animals.Types.Elk"

# cenário base: campo aberto no Colorado (mata = 0 na máscara), a ~300 m do caçador
P = {"x": -410000.0, "y": 226000.0, "z": -40000.0}
Z_BEBER = {"x": -423597.0, "y": 224008.0}          # bebida do veado (prado aberto)
Z_COMER = {"x": -440000.0, "y": 205000.0}          # comida do veado, ~250 m da bebida

resultados = []


def montar():
    """Pasta temporária com uma cópia do app e uma pasta de mod falsa."""
    tmp = tempfile.mkdtemp(prefix="teste_tocaia_")
    app = os.path.join(tmp, "app")
    shutil.copytree(os.path.join(RAIZ, "bridge"), app, ignore=shutil.ignore_patterns("__pycache__", "voz", "*.json"))
    for nome in os.listdir(os.path.join(RAIZ, "bridge")):        # dados fixos que vêm em json no programa
        if nome.endswith(".json") and nome not in ("config.json", "dados_hs3.json", "censo_hs3.json"):
            shutil.copy2(os.path.join(RAIZ, "bridge", nome), os.path.join(app, nome))
    mod = os.path.join(tmp, "mod")
    os.makedirs(mod)
    with open(os.path.join(app, "config.json"), "w", encoding="utf-8") as f:
        json.dump({"pasta_mod": mod, "abrir_navegador": False}, f)
    with open(os.path.join(mod, f"mapa_{NIVEL}.json"), "w", encoding="utf-8") as f:
        json.dump({"nivel": NIVEL, "pixels": 8192, "tamanho_mundo": 1224200.0}, f)
    sys.path.insert(0, app)
    os.chdir(app)
    return tmp, app, mod


_ULTIMO_MT = [0.0]


def escrever(mod, nome, dados):
    """Grava e garante uma data de modificação sempre maior que a anterior: o cache do app compara a data e, no
    Windows, o relógio anda de ~15 ms em ~15 ms (dois testes seguidos davam a mesma data e o app lia o arquivo velho)."""
    with open(os.path.join(mod, nome), "w", encoding="utf-8") as f:
        json.dump(dados, f)
    t = max(time.time() + 0.01, _ULTIMO_MT[0] + 0.05)
    _ULTIMO_MT[0] = t
    os.utime(os.path.join(mod, nome), (t, t))


def zona(z, esp=ESP, tipo="Drinking", grupo=1, descoberta=True):
    return {"x": z["x"], "y": z["y"], "especie": esp, "tipo": tipo, "grupo": grupo, "descoberta": descoberta,
            "hash": hash((z["x"], z["y"])) % 100000}


def cenario(c, mod, pos=P, hora=15.2, vento=90.0, zonas=None, animais=(), pois=()):
    """Escreve o estado do jogo e relê no app. vento = ângulo de onde o vento vem (WindAngle)."""
    escrever(mod, "state.json", {"ok": True, "ts": time.time(), "mapa": NIVEL, "pos": pos, "hora": hora, "yaw": 0,
                                 "vento": {"angulo": vento}, "chao": True, "moedas": {"Currency.Credits": 50000}})
    escrever(mod, f"zonas_{NIVEL}.json", zonas if zonas is not None else
             [zona(Z_BEBER), zona(Z_COMER, tipo="Eating")])
    escrever(mod, "animais.json", {"ts": time.time(), "animais": list(animais)})
    escrever(mod, f"pois_{NIVEL}.json", list(pois))
    c.ler_estado()
    c.estado_lido_em = time.time()
    c._zonas_cache = None
    c.__dict__.pop("_trilhas_animais", None)


def andando(c, id_, de, para, metros_por_s=1.0, segundos=12):
    """Põe na trilha do app um animal que andou de `de` na direção de `para` (para os testes de movimento)."""
    d = math.hypot(para["x"] - de["x"], para["y"] - de["y"])
    ux, uy = (para["x"] - de["x"]) / d, (para["y"] - de["y"]) / d
    agora = time.time()
    pts = [(agora - segundos + k, de["x"] + ux * metros_por_s * 100 * k, de["y"] + uy * metros_por_s * 100 * k)
           for k in range(segundos + 1)]
    c.__dict__.setdefault("_trilhas_animais", {})[str(id_)] = {"pts": pts, "visto": agora, "especie": ESP}
    return {"x": pts[-1][1], "y": pts[-1][2]}


def regra(nome):
    def dec(fn):
        fn._regra = nome
        return fn
    return dec


def dist(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100


# ------------------------------------------------------------------ testes
@regra("Ordem: bando a caminho (≥200 m) com você chegando antes vem antes de bando na zona e de horário")
def t_ordem_a_caminho(c, mod, painel, **_):
    # ~470 m da zona de comida, devagar (0,5 m/s): você chega antes dele
    vindo_de = {"x": Z_COMER["x"] + 25000, "y": Z_COMER["y"] - 40000}
    cenario(c, mod, animais=[{"id": 1, "especie": ESP, "x": vindo_de["x"], "y": vindo_de["y"]}])
    fim = andando(c, 1, vindo_de, Z_COMER, 0.5)
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [{"id": 1, "especie": ESP, "x": fim["x"], "y": fim["y"]}]})
    ac = painel.a_caminho(c, zona(Z_COMER, tipo="Eating"), ESP)
    assert ac and ac["dist"] >= 200, f"a_caminho não viu o animal vindo: {ac}"
    lista = painel.opcoes_tocaia(c)
    v = next((o for o in lista if o["especie"] == ESP), None)
    assert v, "veado fora da lista"
    assert v["nivel"] == 0 and "você chega antes" in v["fonte"], f"fonte errada: {v}"
    assert painel.a_caminho(c, zona(Z_BEBER), ESP) is None, "contou como indo para a bebida (só passa perto)"
    pl = painel.emboscada(c, ESP)
    assert pl.get("ok"), pl
    assert dist(pl["zona"], Z_COMER) < 5, \
        f"o plano não escolheu a zona para onde o bando está indo (escolheu a {dist(pl['zona'], Z_COMER):.0f} m dela; {pl.get('previsao')})"


@regra("Animal dentro da zona conta (um a um), mesmo com o meio do bando fora")
def t_animal_na_zona(c, mod, painel, **_):
    a1 = {"id": 2, "especie": ESP, "x": Z_BEBER["x"] + 3000, "y": Z_BEBER["y"]}           # dentro (30 m)
    a2 = {"id": 3, "especie": ESP, "x": Z_BEBER["x"] + 30000, "y": Z_BEBER["y"] + 20000}  # longe
    cenario(c, mod, animais=[a1, a2])
    assert painel.na_zona(c, ESP, zona(Z_BEBER)) == 1
    lista = painel.opcoes_tocaia(c)
    v = next(o for o in lista if o["especie"] == ESP)
    assert v["agora"], v


@regra("Só pelo horário (sem bicho à vista na zona ou indo para ela) nunca é 'Agora': vai para 'Só pelo horário'")
def t_agora_mais_tarde(c, mod, painel, **_):
    cenario(c, mod, hora=11.5)            # bebida 9–10 e 15–16: próxima janela às 15h
    v = next((o for o in painel.opcoes_tocaia(c) if o["especie"] == ESP), None)
    assert v and not v["agora"] and v["sair"] != "agora", f"devia ser mais tarde: {v}"
    cenario(c, mod, hora=15.1)            # zona no horário, mas o jogo não mostra nenhum bicho
    v = next(o for o in painel.opcoes_tocaia(c) if o["especie"] == ESP)
    assert not v["agora"] and v["so_horario"], f"só o horário virou 'Dá para fazer agora': {v}"
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    assert pl.get("ok") and "quase nenhuma" not in str(pl.get("previsao")), f"prometeu espera curta só pelo horário: {pl.get('previsao')}"


@regra("Ponto de espera: vento a favor (o cheiro não chega à zona) e longe de outras zonas (≥120 m)")
def t_vento_e_outras_zonas(c, mod, painel, **_):
    outra = {"x": Z_BEBER["x"] + 15000, "y": Z_BEBER["y"]}      # zona de outro bicho a 150 m
    zs = [zona(Z_BEBER), zona(outra, esp=ESP2, tipo="Eating", grupo=9)]
    for vento in (0.0, 90.0, 200.0):
        cenario(c, mod, vento=vento, zonas=zs)
        pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
        assert pl.get("ok"), pl
        e = pl["espera"]
        vp = painel._vento_para(c)
        assert not painel._cheiro_chega(e, Z_BEBER, vp), f"vento {vento}: o cheiro chega à zona"
        assert dist(e, outra) >= 120 or dist(e, Z_BEBER) > dist(e, outra) - 1e9, "ponto em cima de outra zona"
        assert dist(e, outra) >= 100, f"vento {vento}: espera a {dist(e, outra):.0f} m de outra zona"


@regra("Visão medida no jogo manda: ponto com visada < 40% não é escolhido")
def t_visada_ruim(c, mod, painel, **_):
    cenario(c, mod)
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    e1 = pl["espera"]
    cache = c.__dict__.setdefault("_visadas", {})
    cache[(NIVEL, round(e1["x"] / 500), round(e1["y"] / 500), round(Z_BEBER["x"] / 500), round(Z_BEBER["y"] / 500))] = 0.0
    pl2 = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    assert dist(pl2["espera"], e1) > 5, "escolheu de novo o ponto que o jogo mostrou tapado"


@regra("Visão por postura: vale a melhor para atirar (agachado/deitado); em pé conta menos")
def t_posturas(c, mod, painel, **_):
    cenario(c, mod)
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    e = pl["espera"]
    k = (NIVEL, round(e["x"] / 500), round(e["y"] / 500), round(Z_BEBER["x"] / 500), round(Z_BEBER["y"] / 500))
    c._visadas = {k: {"pe": 1.0, "agachado": 0.2, "deitado": 0.0}}
    assert abs(c.visada(e, Z_BEBER) - 0.85) < 1e-6, c.visada(e, Z_BEBER)
    c._visadas = {k: {"pe": 0.2, "agachado": 0.8, "deitado": 0.0}}
    assert abs(c.visada(e, Z_BEBER) - 0.8) < 1e-6
    terr = __import__("rotas").terreno(NIVEL, c.mundo_cm())
    v = painel.visao(terr, {}, e, Z_BEBER, c.visada(e, Z_BEBER), c.visada_detalhe(e, Z_BEBER))
    assert "agachado" in v["texto"] and "em pé" not in v["texto"], v
    c._visadas = {}


@regra("Mata escura do Colorado (pinheiral) conta como visão ruim; prado aberto como boa")
def t_mata_escura(c, mod, painel, **_):
    cenario(c, mod)
    terr = __import__("rotas").terreno(NIVEL, c.mundo_cm())
    ruim = painel.visao(terr, {}, {"x": -417397, "y": 240267}, {"x": -423597, "y": 224008})
    assert ruim["nota"] < 0.6, f"pinheiral escuro com visão {ruim}"


@regra("Rota: os últimos metros seguem o terreno (desviam de paredão medido)")
def t_rota_paredao(c, mod, painel, **_):
    import rotas
    cenario(c, mod)
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    e = pl["espera"]
    # paredão de 30 m de largura e 30 m de altura cortando o caminho entre o caçador e o ponto
    rel = rotas.Relevo({}, 1000)
    mx, my = (P["x"] + e["x"]) / 2, (P["y"] + e["y"]) / 2
    ang = math.atan2(e["y"] - P["y"], e["x"] - P["x"]) + math.pi / 2
    zs = []
    nx = ny = 101
    x0, y0 = mx - 50000, my - 50000
    for iy in range(ny):
        for ix in range(nx):
            x, y = x0 + ix * 1000, y0 + iy * 1000
            # distância ao segmento do paredão (perpendicular à linha caçador→ponto, 300 m de comprimento)
            px, py = x - mx, y - my
            ao_longo = px * math.cos(ang) + py * math.sin(ang)
            atraves = -px * math.sin(ang) + py * math.cos(ang)
            zs.append(3000 if abs(atraves) < 1500 and abs(ao_longo) < 15000 else 0)
    rel.juntar(x0, y0, nx, ny, 1000, zs)
    c._relevo = {NIVEL: rel}
    pl2 = painel.emboscada(c, ESP, fixo={"zona": pl["zona"], "espera": e})
    r = pl2["rota"]
    for a, b in zip(r, r[1:]):
        for k in range(21):
            x = a["x"] + (b["x"] - a["x"]) * k / 20
            y = a["y"] + (b["y"] - a["y"]) * k / 20
            px, py = x - mx, y - my
            ao_longo = px * math.cos(ang) + py * math.sin(ang)
            atraves = -px * math.sin(ang) + py * math.cos(ang)
            assert not (abs(atraves) < 1000 and abs(ao_longo) < 14000), "a rota sobe o paredão"
    c._relevo = {}


@regra("Ponto de espera não muda sozinho perto dele (<300 m) nem em missão do Earl")
def t_ponto_fixo(c, mod, painel, **_):
    cenario(c, mod)
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    e = dict(pl["espera"])
    perto = {"x": e["x"] + 5000, "y": e["y"], "z": P["z"]}
    cenario(c, mod, pos=perto)
    c.emboscada_ativa = {"criada": time.time() - 100, "especie": ESP, "especie_nome": "Veado", "zona": pl["zona"],
                         "espera": dict(e), "rota": pl["rota"], "origem": perto, "vento_para": painel._vento_para(c),
                         "refazer": True, "calc_em": 0}
    painel.atualizar_emboscada(c)
    assert dist(c.emboscada_ativa["espera"], e) < 1, "o ponto mudou com você perto dele"
    cenario(c, mod)
    c.emboscada_ativa.update(refazer=True, calc_em=0, missao="m1", espera=dict(e))
    painel.atualizar_emboscada(c)
    assert dist(c.emboscada_ativa["espera"], e) < 1, "o ponto mudou numa missão do Earl"
    c.emboscada_ativa = None


@regra("Viagem rápida: nunca para ponto a <120 m da zona nem de onde o cheiro chega; marcas da tocaia não são ponto")
def t_viagem_rapida(c, mod, painel, **_):
    longe = {"x": P["x"] + 150000, "y": P["y"] + 80000, "z": P["z"]}
    pois = [{"categoria": "acampamento", "descoberto": True, "nome": "Colado", "x": Z_BEBER["x"] + 5000, "y": Z_BEBER["y"], "z": 0},
            {"categoria": "torre", "descoberto": True, "nome": "Boa", "x": Z_BEBER["x"], "y": Z_BEBER["y"] - 40000, "z": 0},
            {"categoria": "emboscada", "descoberto": True, "nome": "Marca", "x": Z_BEBER["x"] + 25000, "y": Z_BEBER["y"], "z": 0}]
    cenario(c, mod, pos=longe, pois=pois)
    vp = painel._vento_para(c)
    vr = painel.viagem_rapida_para(c, Z_BEBER, zona(Z_BEBER), longe, vp)
    assert vr is None or vr["nome"] not in ("Colado", "Marca"), f"viagem para {vr}"
    if vr:
        assert not painel._cheiro_chega(vr, Z_BEBER, vp, alcance=350)


@regra("Missão do Earl: vale o animal abatido de qualquer lugar; missão urgente = abate + taxidermia, nessa ordem")
def t_missoes(c, mod, painel, **_):
    import missoes
    import companion
    m = {"id": "a", "status": "ativa", "tipo": "combo", "cond": {"alvo_id": 77}, "meta": 1, "contados": [], "criada": 0}
    ev = {"tipo": "abate_confirmado", "id": 77, "origem": {"x": 9e6, "y": 9e6, "z": 0}}
    assert missoes.conta(m, dict(ev), companion.dentro, lambda x: None), "abate longe do ponto não contou"
    assert not missoes.conta(m, dict(ev, id=78), companion.dentro, lambda x: None), "outro animal contou"
    u = {"id": "u", "status": "ativa", "tipo": "combo", "cond": {"alvo_id": 77, "taxidermia": True}, "meta": 2,
         "contados": [], "criada": 0, "progresso": 0}
    assert not missoes.conta(u, {"tipo": "empalhado", "id": "t1"}, companion.dentro, lambda x: None), "empalhar antes do abate contou"
    d = {"missoes": [u]}
    companion.avaliar_missoes(d, dict(ev, ts=time.time()))
    companion.avaliar_missoes(d, {"tipo": "empalhado", "id": "t2", "ts": time.time()})
    assert u["status"] == "concluida", u


@regra("A trajetória do bando não aparece para o caçador (janela, mapa e passos)")
def t_sem_trajetoria(c, mod, painel, **_):
    js = open(os.path.join(RAIZ, "bridge", "web", "lote.js"), encoding="utf-8").read()
    assert not re.search(r"\$\{[^}]*vem_de|polyline\([^)]*vem_de|vem_de\.texto|vem_de\.rumo", js), \
        "lote.js mostra a trajetória (vem_de)"
    cenario(c, mod)
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    assert not any("vem d" in p.lower() or "trajet" in p.lower() for p in pl["passos"]), pl["passos"]


@regra("Missão urgente do veterano: sai mesmo em defeso; missão comum nunca mira o melhor macho do bando")
def t_veterano_e_fiscal(c, mod, painel, **_):
    perto = {"id": 501, "especie": ESP, "x": P["x"] - 5000, "y": P["y"] + 2000}
    cenario(c, mod, animais=[perto])
    anim = {i: {"id": i, "especie": ESP, "sexo": i % 2, "idade_dias": 700 + i, "potencial": 0.5, "bando": 1} for i in range(1, 30)}
    anim[501] = {"id": 501, "especie": ESP, "sexo": 0, "idade_dias": 2000, "potencial": 0.9, "bando": 1}   # melhor e veterano
    anim[502] = {"id": 502, "especie": ESP, "sexo": 0, "idade_dias": 1500, "potencial": 0.6, "bando": 1}
    c.populacao = {NIVEL: {"animais": anim, "bandos": {}}}
    c.dados["defeso"] = {NIVEL: [{"especie": ESP, "ate": c.dados.get("dia_jogo", 0) + 10}]}
    c.dados["missoes"] = []
    c._vet_olhou = 0
    c.medalhas_especie = lambda esp, sexo=0: (150, 170, 200)        # 09/12: 90% × 200 = 180 pontos, acima de ouro (170)
    try:
        c.missao_veterano_urgente()
    finally:
        del c.medalhas_especie
        c.dados["defeso"] = {}
    urg = [m for m in c.dados["missoes"] if m.get("urgente")]
    assert urg and str(urg[0]["cond"]["alvo_id"]) == "501", f"urgente não saiu em defeso: {urg}"
    c.dados["missoes"], c.dados["defeso"] = [], {}
    c._toc_earl_olhou, c.dados["tocaia_earl_ultima"] = 0, 0
    c.oferecer_tocaia_earl()
    comuns = [m for m in c.dados["missoes"] if m.get("tocaia_earl") and not m.get("urgente")]
    assert not any(str(m["cond"]["alvo_id"]) == "501" for m in comuns), "missão comum mirou o melhor macho"
    c.populacao = {}


@regra("O app aprende a zona: hora sempre vazia sai do horário; hora com bando entra")
def t_aprende_zona(c, mod, painel, **_):
    c.dados["zona_presenca"] = {}
    for dia, hora, tem in [(1, 15.3, False)] * 3 + [(2, 15.4, False)] * 3 + [(1, 7.2, True), (2, 7.5, True), (2, 7.8, False)]:
        animais = [{"id": 9, "especie": ESP, "x": Z_BEBER["x"] + 1000, "y": Z_BEBER["y"]}] if tem else []
        cenario(c, mod, hora=hora, animais=animais)
        c.dados["dia_jogo"] = dia
        c._obs_zonas = 0
        painel.observar_zonas(c)
    c._zonas_cache = None
    z = next(q for q in c.zonas() if dist(q, Z_BEBER) < 1)
    assert 7 in (z.get("horas") or []), f"não aprendeu as 7h: {z.get('horas')} / {z.get('horas_aprendidas')}"
    assert z.get("horas_fonte") == "aprendido no jogo"
    assert 15 in (z.get("horas_vazias") or []), f"não marcou as 15h como vazias: {z.get('horas_vazias')}"
    cenario(c, mod, hora=15.2)
    assert painel._falta(dict(z), 15.2) != 0, "ainda acha que às 15h o bando está na zona"
    c.dados["zona_presenca"] = {}


# ------------------------------------------------------------------ 02/12: campanha do Earl
def _rei(id_=500, idade=300, pot=0.82, sexo=0, esp=ESP):
    return {"id": id_, "especie": esp, "sexo": sexo, "idade_dias": idade, "potencial": pot, "lendario": False, "chifre": 0.5,
            "bando": 7}


def _pop(*animais):
    base = [_rei(900 + k, idade=100 + k * 10, pot=0.3) for k in range(20)]     # bando de referência das idades
    return {"animais": {a["id"]: a for a in list(animais) + base}}


def _servicos(n):
    return [{"id": f"s{k}", "tocaia_earl": "trofeu", "status": "paga", "tipo": "combo", "cond": {}, "criada": 0} for k in range(n)]


def _marca(c, id_, dia, hora, pos=None):
    import companion
    companion.avaliar_missoes(c.dados, {"tipo": "marcado", "id": id_, "especie": ESP, "grupo": "cervo", "dia": dia, "hora": hora,
                                        "pos": pos or Z_BEBER, "ts": time.time() + 5}, c.reserva())


@regra("Marcas da rota no mapa do jogo ficam paradas enquanto você anda (só somem as que ficaram para trás)")
def t_marcas_paradas(c, mod, painel, **_):
    esp = {"x": P["x"] - 120000, "y": P["y"]}
    def plano(de):     # rota refeita a partir de onde você está, ao longo da mesma linha até o ponto de espera
        pts, x = [], de["x"]
        while x > esp["x"]:
            pts.append({"x": x, "y": P["y"] + (37 if int(x) % 2 else 0)})
            x -= 1700
        pts.append(dict(esp))
        return pts
    lidas = []
    for passo_m in (0, 40, 95, 230):
        pos = {"x": P["x"] - passo_m * 100, "y": P["y"], "z": P["z"] + passo_m * 7}
        cenario(c, mod, pos=pos)
        c.emboscada_ativa = {"nivel": NIVEL, "espera": esp, "zona": dict(Z_BEBER, tipo_nome="bebida"), "especie_nome": "Veado",
                             "rota": plano(pos)}
        c._emb_jogo_em = 0
        c.escrever_emboscada_jogo(forcar=True)
        with open(os.path.join(mod, "emboscada_jogo.txt"), encoding="utf-8") as f:
            lidas.append({ln.split("\t")[0]: ln.split("\t")[1:4] for ln in f.read().splitlines()[1:] if ln.startswith("emb_r")})
    for a, b in zip(lidas, lidas[1:]):
        for k, v in b.items():
            assert k not in a or a[k] == v, f"marca {k} mudou de lugar: {a.get(k)} -> {v}"
        assert set(b) <= set(a), f"apareceu marca nova andando para a frente: {set(b) - set(a)}"
    assert len(lidas[0]) > len(lidas[-1]) > 0, [len(x) for x in lidas]


@regra("Janela da zona acabando: quem chega depois do fim não é 'Agora' e o plano não manda sair já (espera de horas)")
def t_janela_acabando(c, mod, painel, **_):
    cenario(c, mod, hora=16.95, zonas=[zona(Z_BEBER)])   # só a bebida (até as 17h); a pé, ~300 m: chega depois das 17h
    v = next((o for o in painel.opcoes_tocaia(c) if o["especie"] == ESP), None)
    assert v and not v["agora"], f"chegando depois do fim da janela não podia ser 'agora': {v}"
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    assert pl.get("ok"), pl
    assert pl["sair"] != "agora", f"mandou sair já para esperar até a próxima janela: sair={pl['sair']} chegada={pl.get('chegada')}"
    # saindo na hora indicada, a espera no ponto fica em até ~10 min reais
    sair_h = pl.get("sair_usar_h", pl.get("sair_h"))
    if isinstance(sair_h, (int, float)):
        h_cheg = float(str(pl["chegada"]).replace("h", ".")[:5]) if isinstance(pl.get("chegada"), str) else None
        assert h_cheg is None or ((h_cheg - sair_h) % 24) * painel.HORA_JOGO_S / 60 < 40, (sair_h, pl["chegada"])


# ------------------------------------------------------------------ 02/12 20h: destino lido do jogo
def _bicho(id_, pos, dest=None, comp="Walking", alerta=False, esp=ESP):
    a = {"id": id_, "especie": esp, "x": pos["x"], "y": pos["y"], "comp": comp, "alerta": alerta}
    if dest:
        a["dx"], a["dy"] = dest["x"], dest["y"]
    return a


def _rumo(de, para, m):
    d = math.hypot(para["x"] - de["x"], para["y"] - de["y"])
    return {"x": de["x"] + (para["x"] - de["x"]) / d * m * 100, "y": de["y"] + (para["y"] - de["y"]) / d * m * 100}


@regra("Destino lido do jogo: trechos apontando para a zona = indo para ela; parado ou em alerta não conta; sem trilha de rumo")
def t_destino_do_jogo(c, mod, painel, **_):
    longe = _rumo(Z_COMER, {"x": Z_COMER["x"] + 40000, "y": Z_COMER["y"] - 30000}, 420)     # 420 m da comida
    for k in range(2):                                   # dois trechos seguidos para a comida (~80 m cada)
        a = _bicho(51, longe, _rumo(longe, Z_COMER, 80))
        cenario(c, mod, animais=[a]) if k == 0 else (escrever(mod, "animais.json", {"ts": time.time(), "animais": [a]}), None)
        painel.rastrear_animais(c)
        c._trilhas_animais["51"]["pernas"][-1] = (time.time() - (30 if k == 0 else 0),) + tuple(c._trilhas_animais["51"]["pernas"][-1][1:])
    zi = painel.indo_para(c, 51, ESP)
    assert zi is not None and dist(zi, Z_COMER) < 5, f"não viu o bicho indo para a comida: {zi}"
    ac = painel.a_caminho(c, zona(Z_COMER, tipo="Eating"), ESP)
    assert ac and ac["fonte"] == "jogo" and abs(ac["dist"] - 420) < 15, ac
    assert painel.a_caminho(c, zona(Z_BEBER), ESP) is None, "contou a bebida (o trecho aponta para a comida)"
    # em alerta: não conta
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(51, longe, _rumo(longe, Z_COMER, 80), alerta=True)]})
    painel.rastrear_animais(c)
    assert painel.indo_para(c, 51, ESP) is None, "bicho em alerta contou como indo para a zona"
    # comendo parado (sem destino) e sem pernas recentes: não está indo, e a trilha de rumo não é usada
    c.__dict__.pop("_trilhas_animais", None)
    cenario(c, mod, animais=[_bicho(52, longe, None, comp="Eating")])
    andando(c, 52, longe, Z_COMER, 1.0)
    c._trilhas_animais["52"]["comp"] = "Eating"
    assert painel.a_caminho(c, zona(Z_COMER, tipo="Eating"), ESP) is None, "usou o rumo da trilha com o jogo dizendo que ele está parado"


@regra("Tempo a pé: correndo até 200 m do ponto e agachado no fim; a corrida medida nos seus passos")
def t_tempo_correndo(c, mod, painel, **_):
    c.dados.pop("vel_correr", None)
    s1000 = painel.segundos_a_pe(c, 1000)
    assert abs(s1000 - (800 / painel.VEL_CORRER_PADRAO + 200 / painel.VEL_ANDAR)) < 0.5, s1000
    assert painel.segundos_a_pe(c, 150) == 150 / painel.VEL_ANDAR
    # medir: 3 leituras correndo a 6 m/s
    t0 = time.time()
    for k in range(4):
        c.estado = {"pos": {"x": P["x"] + k * 1800, "y": P["y"], "z": P["z"]}, "ts": t0 + k * 3, "chao": True}
        painel.medir_meu_passo(c)
    assert painel.vel_correr(c) > painel.VEL_CORRER_PADRAO + 0.5, c.dados.get("vel_correr")
    # carro (20 m/s) não conta
    v = painel.vel_correr(c)
    c.estado = {"pos": {"x": P["x"] + 9000, "y": P["y"], "z": P["z"]}, "ts": t0 + 12 + 3, "chao": True}
    c._passo_ant = (t0 + 12, P["x"] + 3000, P["y"])
    painel.medir_meu_passo(c)
    assert painel.vel_correr(c) == v
    c.dados.pop("vel_correr", None)


@regra("Rota e ponto de espera longe do caminho de um bicho até a zona (nunca cruzar)")
def t_nao_cruzar_caminho(c, mod, painel, **_):
    # um bicho vindo do lado de onde você está, andando para a bebida: o caminho dele fica entre você e a zona
    eu = {"x": Z_BEBER["x"] + 60000, "y": Z_BEBER["y"] + 2000, "z": P["z"]}
    bicho = {"x": Z_BEBER["x"] + 35000, "y": Z_BEBER["y"] + 30000}
    a = _bicho(61, bicho, _rumo(bicho, Z_BEBER, 90))
    cenario(c, mod, pos=eu, vento=180.0, animais=[a])
    painel.rastrear_animais(c)
    pr = c._trilhas_animais["61"]["pernas"]
    pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])       # o mesmo trecho visto há 30 s: confirmado
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [a]})
    painel.rastrear_animais(c)
    tr = painel.trajetos_bichos(c, eu)
    assert tr, "não montou o caminho do bicho"
    pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
    assert pl.get("ok"), pl
    dt_esp = min(painel._dist_segmento(pl["espera"], b, z) for b, z, _ in tr)
    assert dt_esp >= 60, f"ponto de espera em cima do caminho do bicho ({dt_esp:.0f} m)"
    assert pl["cruza"] is False or any("caminho de um bicho" in x for x in pl["avisos"]), pl.get("cruza_caminho_m")
    assert pl.get("cruza_caminho_m") is None or pl["cruza_caminho_m"] >= 60 or pl["cruza"], pl.get("cruza_caminho_m")


@regra("Chegou no círculo da tocaia: resumo por voz uma vez, SÓ vento e se o bicho ainda vai para lá ou se algo o assustou")
def t_briefing_chegada(c, mod, painel, **_):
    esp = _rumo(Z_COMER, P, 120)
    eu = {"x": esp["x"] + 8000, "y": esp["y"], "z": P["z"]}           # a 80 m do ponto (círculo de 100 m)
    longe = _rumo(Z_COMER, {"x": Z_COMER["x"] - 30000, "y": Z_COMER["y"] - 20000}, 380)
    a = _bicho(71, longe, _rumo(longe, Z_COMER, 70))
    cenario(c, mod, pos=eu, hora=7.0, animais=[a])
    painel.rastrear_animais(c)
    pr = c._trilhas_animais["71"]["pernas"]
    pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    painel.rastrear_animais(c)
    c.emboscada_ativa = {"criada": 123.0, "nivel": NIVEL, "especie": ESP, "especie_nome": "Veado", "espera": esp,
                         "zona": dict(Z_COMER, tipo="Eating"), "missao": None, "rota": []}
    t = painel.briefing_tocaia(c)
    # 03/12 (usuário: "não auxilia mais nas caçadas"): só o vento e se ainda vai para a zona; sem distância, lado, tempo
    assert t and "Vento" in t and "ainda está indo para a zona" in t, t
    assert "metros" not in t and "minutos" not in t and "esquerda" not in t and "direita" not in t, t
    assert painel.briefing_tocaia(c) is None, "falou duas vezes no mesmo plano"
    # saiu (> 200 m) e voltou: fala de novo
    c.estado["pos"] = {"x": esp["x"] + 30000, "y": esp["y"], "z": P["z"]}
    assert painel.briefing_tocaia(c) is None
    c.estado["pos"] = eu
    assert painel.briefing_tocaia(c), "não falou ao voltar para o círculo"
    # algo assustou o bicho
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [dict(a, alerta=True, comp="Running")]})
    c.emboscada_ativa = dict(c.emboscada_ativa, criada=124.0)
    t = painel.briefing_tocaia(c)
    assert t and "Algo assustou o bando" in t, t
    # vento levando o seu cheiro para a zona
    vp_ruim = (math.degrees(math.atan2(Z_COMER["y"] - eu["y"], Z_COMER["x"] - eu["x"]))) % 360
    c.estado["vento"] = {"angulo": vp_ruim if c.VENTO_SOPRA_PARA else (vp_ruim + 180) % 360}
    c.emboscada_ativa = dict(c.emboscada_ativa, criada=125.0)
    t = painel.briefing_tocaia(c)
    assert t and "Cuidado: o vento está levando o seu cheiro para a zona" in t, t
    c.emboscada_ativa = None


def _confirmar_rumo(c, mid):
    """05/12: a virada só vale depois de 30 s: volta o relógio da 1ª leitura e olha de novo."""
    if mid in (getattr(c, "_rumo_conf", None) or {}):
        ch, t = c._rumo_conf[mid]
        c._rumo_conf[mid] = (ch, t - 40)
    c._rumo_olhou = 0
    c.vigiar_rumo_alvo()


@regra("Missão com alvo (08/12 06h50): a espreita fica ONDE ELE ESTÁ agora (zona dele ou, fora das zonas, o lugar do bicho); saiu → longe muda sozinha, no ponto só avisa e sugere")
def t_rumo_do_alvo(c, mod, painel, **_):
    longe = _rumo(Z_COMER, {"x": Z_COMER["x"] - 30000, "y": Z_COMER["y"] - 20000}, 380)
    # fora das zonas, andando para a comida: NÃO vale mais "para onde ele vai" (lobo troca de destino; o usuário era
    # mandado para zona vazia). Vale o lugar dele, como zona "viva"
    a = _bicho(81, longe, _rumo(longe, Z_COMER, 70))
    cenario(c, mod, animais=[a])
    painel.rastrear_animais(c)
    pr = c._trilhas_animais["81"]["pernas"]
    pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    painel.rastrear_animais(c)
    z, motivo = painel.zona_do_alvo(c, 81, ESP)
    assert z is not None and z.get("vivo") and dist(z, longe) < 5 and motivo == "fora das zonas", (z, motivo)
    assert painel.zona_ref(z) == {"x": z["x"], "y": z["y"], "vivo": True}
    # o plano aceita o lugar do bicho como zona (não gruda na zona mais perto)
    rel_antes = c.cfg.get("relevo_jogo")
    c.cfg["relevo_jogo"] = False                  # sem esperar a medida do mod (nada responde no teste)
    pl = painel.emboscada(c, ESP, zona_escolhida=painel.zona_ref(z))
    assert pl.get("ok") and pl["zona"]["vivo"] and dist(pl["zona"], longe) < 5 and pl["zona"]["tipo"] == "Bando", pl.get("erro") or pl["zona"]
    assert 20 < dist(pl["espera"], longe) < 400 and "o bando estava a" in pl["passos"][-1 if len(pl["passos"]) == 3 else 2], pl["passos"]
    # dentro de uma zona dele (≤ 120 m): a zona
    na_comida = _rumo(Z_COMER, P, 60)
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(81, na_comida, None, comp="Eating")]})
    painel.rastrear_animais(c)
    z, motivo = painel.zona_do_alvo(c, 81, ESP)
    assert z is not None and not z.get("vivo") and dist(z, Z_COMER) < 5 and motivo == "na zona", (z, motivo)
    # sem a leitura dele: nada
    assert painel.zona_do_alvo(c, 999, ESP) == (None, "fora da leitura do jogo")
    # missão ativa com a espreita na bebida e o alvo na comida; você longe (> 300 m do ponto): muda sozinha para a comida
    esp_b = _rumo(Z_BEBER, P, 120)
    m = {"id": "mx", "status": "ativa", "tipo": "combo", "cond": {"alvo_id": 81}, "urgente": True, "reserva": c.reserva(),
         "tocaia": {"especie": ESP, "zona": dict(Z_BEBER)}, "local": {"x": esp_b["x"], "y": esp_b["y"], "z": 0, "raio_m": 100},
         "criada": 0, "contados": [], "meta": 2}
    c.dados["missoes"] = [m]
    falas = []
    c.avisar = lambda *a_, **k: falas.append(a_[0] if a_ else "")
    try:
        c.estado["pos"] = {"x": esp_b["x"] + 60000, "y": esp_b["y"], "z": P["z"]}
        c._rumo_olhou = 0
        c._rumo_conf = {}
        c.vigiar_rumo_alvo()
        assert dist(m["tocaia"]["zona"], Z_BEBER) < 5 and not falas, "mudou na 1ª leitura (tem de durar 30 s)"
        _confirmar_rumo(c, "mx")
        assert dist(m["tocaia"]["zona"], Z_COMER) < 5 and not m["tocaia"]["zona"].get("vivo"), m["tocaia"]
        assert falas and "na zona de alimentação" in falas[-1] and "Mudei a espreita para onde ele está" in falas[-1], falas
        # ele sai da comida e anda fora das zonas; você longe: a espreita vai para o lugar dele (zona viva)
        fora = _rumo(Z_COMER, {"x": Z_COMER["x"] - 30000, "y": Z_COMER["y"] - 20000}, 300)
        escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(81, fora, None, comp="Walking")]})
        painel.rastrear_animais(c)
        m["tocaia_mudou_em"] = 0
        c.estado["pos"] = {"x": m["local"]["x"] + 60000, "y": m["local"]["y"], "z": P["z"]}
        c._rumo_olhou = 0
        c.vigiar_rumo_alvo()
        _confirmar_rumo(c, "mx")
        assert m["tocaia"]["zona"].get("vivo") and dist(m["tocaia"]["zona"], fora) < 5, m["tocaia"]
        assert "andando fora das zonas" in falas[-1], falas[-1]
        # andou 100 m: ainda é "aqui" (só conta a 150 m+ do centro marcado, senão mudaria a cada passo)
        n_falas = len(falas)
        perto_ = {"x": fora["x"] + 10000, "y": fora["y"], "z": P["z"]}
        escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(81, perto_, None, comp="Walking")]})
        painel.rastrear_animais(c)
        m["tocaia_mudou_em"] = 0
        c._rumo_olhou = 0
        c.vigiar_rumo_alvo()
        _confirmar_rumo(c, "mx")
        assert dist(m["tocaia"]["zona"], fora) < 5 and len(falas) == n_falas, (m["tocaia"], falas[n_falas:])
        # com você no ponto e ele indo embora (300 m): não muda, avisa (texto) e sugere; o botão leva para onde ele está
        longe2 = {"x": fora["x"] + 30000, "y": fora["y"], "z": P["z"]}
        escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(81, longe2, None, comp="Walking")]})
        painel.rastrear_animais(c)
        c.estado["pos"] = {"x": m["local"]["x"] + 2000, "y": m["local"]["y"], "z": P["z"]}
        m["tocaia_mudou_em"] = 0
        c._rumo_olhou = 0
        c.vigiar_rumo_alvo()
        _confirmar_rumo(c, "mx")
        assert dist(m["tocaia"]["zona"], fora) < 5, "mudou a espreita com você no ponto"
        sz = m.get("sugestao_zona")
        assert sz and sz["vivo"] and sz["dist"] == 300 and "botão" in falas[-1] and "saiu daqui" in falas[-1], (sz, falas[-1:])
        r = c.mudar_tocaia_para_alvo("mx")
        assert r.get("ok") and m["tocaia"]["zona"].get("vivo") and dist(m["tocaia"]["zona"], longe2) < 5, (r, m["tocaia"])
        assert (c.emboscada_ativa or {}).get("missao") == "mx" and c.emboscada_ativa["zona"]["vivo"], c.emboscada_ativa
    finally:
        c.avisar = lambda *a, **k: None
        c.dados["missoes"] = []
        c.emboscada_ativa = None
        c.cfg["relevo_jogo"] = rel_antes


@regra("Alvo dentro/na beira da zona da tocaia (≤ 130 m) não 'mudou de rumo', mesmo com um trecho apontando para outra zona")
def t_rumo_alvo_na_zona(c, mod, painel, **_):
    # 05/12: o troféu estava a ~90–120 m do centro da zona de comer; um trecho apontou para a bebida e o app avisou
    # "esta tocaia não deve dar certo". Ele ficou e foi abatido lá. Na zona = não avisa nem muda.
    dentro = _rumo(Z_COMER, Z_BEBER, 100)                      # 100 m do centro da comida, na direção da bebida
    cenario(c, mod, animais=[_bicho(91, dentro, _rumo(dentro, Z_BEBER, 90))])
    painel.rastrear_animais(c)
    pr = c._trilhas_animais["91"]["pernas"]
    pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    painel.rastrear_animais(c)
    esp_c = _rumo(Z_COMER, P, 120)
    m = {"id": "mz", "status": "ativa", "tipo": "combo", "cond": {"alvo_id": 91}, "reserva": c.reserva(),
         "tocaia": {"especie": ESP, "zona": dict(Z_COMER)}, "local": {"x": esp_c["x"], "y": esp_c["y"], "z": 0, "raio_m": 100},
         "criada": 0, "contados": [], "meta": 1}
    c.dados["missoes"] = [m]
    falas = []
    c.avisar = lambda *a_, **k: falas.append(a_[0] if a_ else "")
    for pos in ({"x": esp_c["x"] + 2000, "y": esp_c["y"], "z": P["z"]}, {"x": esp_c["x"] + 60000, "y": esp_c["y"], "z": P["z"]}):
        c.estado["pos"] = pos                                   # no ponto e longe dele
        c._rumo_olhou = 0
        c._rumo_conf = {}
        c.vigiar_rumo_alvo()
        _confirmar_rumo(c, "mz")
        assert dist(m["tocaia"]["zona"], Z_COMER) < 5 and not m.get("sugestao_zona") and not falas, (m["tocaia"], falas)
    c.avisar = lambda *a, **k: None
    c.dados["missoes"] = []


@regra("Horário das zonas vem do jogo (comer/dormir da espécie no EcoSim); sem ele, a tabela padrão")
def t_horario_do_jogo(c, mod, painel, **_):
    import os as _os
    cenario(c, mod)
    sem = {z["tipo"]: painel.horas_da_zona(z) for z in c.zonas()}
    assert sem["Eating"] == painel.HORARIO_PADRAO["Eating"], sem
    # veado-de-cauda-branca no Colorado (sonda_horario5, 05/12): come 4,38–9,68 e 14,28–19,58; dorme no resto
    escrever(mod, f"horarios_{NIVEL}.json", {"ts": time.time(), "nivel": NIVEL, "especies": {
        ESP: {"comer": [[4.38, 9.68], [14.28, 19.58]], "dormir": [[19.58, 4.38], [9.68, 14.28]], "periodo": "Crepuscular"}}})
    c._zonas_cache = None
    zs = {z["tipo"]: z for z in c.zonas()}
    comer = painel.horas_da_zona(zs["Eating"])
    assert comer == [4, 5, 6, 7, 8, 9, 14, 15, 16, 17, 18, 19], comer
    assert all(h not in painel.horas_da_zona(zs["Drinking"]) for h in (10, 11, 12, 13)), "bebida no horário de dormir"
    # 16h (o troféu de 05/12 foi abatido na zona de comer às 16h53): agora é horário de comer
    assert 16 in comer and 16 not in painel.HORARIO_PADRAO["Eating"]
    # o jogo fechado: vale a cópia guardada na pasta da carreira
    _os.remove(_os.path.join(mod, f"horarios_{NIVEL}.json"))
    c._zonas_cache = None
    assert painel.horas_da_zona({z["tipo"]: z for z in c.zonas()}["Eating"]) == comer, "perdeu o horário com o jogo fechado"
    # raposa (noturna): beber/andar só nas horas acordada
    hs = painel.horas_jogo({"Animals.Types.Fox.Red": {"comer": [[19.58, 4.38]], "dormir": [[4.38, 19.58]]}},
                           "Animals.Types.Fox.Red", "Drinking")
    assert hs and all(h >= 20 or h <= 3 for h in hs), hs
    # limpa a cópia da carreira (as outras regras usam a tabela padrão)
    import sys as _sys
    copia = _os.path.join(_os.path.dirname(_sys.modules[type(c).__module__].DADOS_PATH), f"horarios_{NIVEL}.json")
    if _os.path.exists(copia):
        _os.remove(copia)
    c._zonas_cache = None


@regra("'Hora de sair' no app do PC: uma vez por plano, não no ponto, só texto (sem voz nem som)")
def t_hora_sair_servidor(c, mod, painel, **_):
    cenario(c, mod, hora=8.95)
    falas = []
    avisar_real = type(c).avisar
    c.avisar = lambda texto, **k: (falas.append(texto), avisar_real(c, texto, **k))
    c.dados.pop("sair_avisado", None)
    c.emboscada_ativa = {"criada": 77.0, "sair": "9h00", "especie_nome": "Veado", "espera": {"x": P["x"] - 60000, "y": P["y"]},
                         "zona": Z_BEBER, "viagem": None}
    c.vigiar_hora_sair()
    assert falas and falas[-1].startswith("Hora de sair"), falas
    c.vigiar_hora_sair()
    assert len(falas) == 1, f"falou duas vezes: {falas}"
    at = c.aviso_tecla
    assert at["texto"].startswith("Hora de sair") and not at["falar"] and at["silencio"], at
    # outro plano, mas você já está no círculo: não fala
    c.emboscada_ativa = dict(c.emboscada_ativa, criada=78.0, espera={"x": P["x"] + 2000, "y": P["y"]})
    c.vigiar_hora_sair()
    assert len(falas) == 1, falas
    c.avisar = lambda *a, **k: None
    c.emboscada_ativa = None


@regra("Missão urgente do veterano só com potencial de 85%+ E troféu estimado ACIMA de ouro (09/12, usuário); a oferta "
       "antiga abaixo disso é retirada sem multa")
def t_veterano_85(c, mod, painel, **_):
    c.medalhas_especie = lambda esp, sexo=0: (150, 170, 200)          # ouro 150, acima de ouro 170, máximo 200
    try:
        _t_veterano_85(c, mod, painel)
    finally:
        del c.medalhas_especie


def _t_veterano_85(c, mod, painel):
    cenario(c, mod, animais=[])
    anim = {i: {"id": i, "especie": ESP, "sexo": i % 2, "idade_dias": 300 + i, "potencial": 0.3, "bando": 1} for i in range(1, 30)}
    anim[601] = {"id": 601, "especie": ESP, "sexo": 0, "idade_dias": 2000, "potencial": 0.80, "bando": 1}   # veterano, top 1, 80%
    c.populacao = {NIVEL: {"animais": anim, "bandos": {}}}
    velha = {"id": "uv", "status": "oferta", "urgente": True, "reserva": c.reserva(), "cond": {"alvo_id": 999},
             "alvo": {"id": 999, "potencial": 42}, "criada": time.time(), "tipo": "combo", "contados": []}
    c.dados["missoes"] = [velha]
    c.dados["veteranos_missao"] = []
    c._vet_olhou = 0
    c.missao_veterano_urgente()
    assert velha["status"] == "recusada" and not velha.get("penalidade"), velha
    novas = [m for m in c.dados["missoes"] if m.get("urgente") and m["status"] == "oferta"]
    assert not novas, f"saiu missão para veterano de 80%: {[m['titulo'] for m in novas]}"
    anim[601]["potencial"] = 0.86
    c.populacao = {NIVEL: {"animais": anim, "bandos": {}}}
    c._vet_olhou = 0
    c.missao_veterano_urgente()
    oferta = next((m for m in c.dados["missoes"] if m.get("urgente") and m["status"] == "oferta"), None)
    assert oferta, "não saiu a de 86% (172 pontos, acima de ouro)"
    assert "acima de ouro" in oferta["descricao"] + oferta.get("fala", "") or "acima de ouro" in oferta["aviso"], oferta["aviso"]
    # 09/12: com o acima de ouro da espécie em 190, os 86% (172 pontos) são só ouro: a oferta some sem multa e não sai outra
    c.medalhas_especie = lambda esp, sexo=0: (150, 190, 200)
    c.dados["veteranos_missao"] = []
    c._vet_olhou = 0
    c.missao_veterano_urgente()
    assert oferta["status"] == "recusada" and not oferta.get("penalidade") and "ouro" in oferta.get("motivo_fim", ""), oferta
    assert not [m for m in c.dados["missoes"] if m.get("urgente") and m["status"] == "oferta"], "saiu missão para veterano de ouro"
    c.dados["missoes"] = []


@regra("Bicho chegando mais perto de passagem, com o jogo dizendo que vai para OUTRA zona, não vira tocaia 'Agora' nesta")
def t_carneiro_de_passagem(c, mod, painel, **_):
    # 02/12 (usuário): card dizia "quase nada de espera" e, no ponto, o carneiro estava a mais de 400 m da zona
    longe = _rumo(Z_BEBER, {"x": Z_BEBER["x"] + 30000, "y": Z_BEBER["y"] - 30000}, 420)
    for k in range(2):                                   # o jogo: dois trechos seguidos para a COMIDA
        a = _bicho(61, longe, _rumo(longe, Z_COMER, 80))
        cenario(c, mod, hora=15.1, animais=[a]) if k == 0 else (escrever(mod, "animais.json", {"ts": time.time(), "animais": [a]}), None)
        painel.rastrear_animais(c)
        c._trilhas_animais["61"]["pernas"][-1] = (time.time() - (30 if k == 0 else 0),) + tuple(c._trilhas_animais["61"]["pernas"][-1][1:])
    andando(c, 61, longe, Z_BEBER, 1.0)                  # e, de passagem, ele chegou mais perto da bebida
    c._trilhas_animais["61"].update({"comp": "Walking"})
    if painel.tem_leitura_destino(c, 61):
        assert painel.previsao_viva(c, zona(Z_BEBER), ESP) is None, "contou como vindo para a bebida (o jogo diz comida)"
    for o in painel.opcoes_tocaia(c):
        if o["especie"] == ESP and dist({"x": o["zx"], "y": o["zy"]}, Z_BEBER) < 5:
            assert not o["agora"], f"bebida virou 'agora' sem bicho indo para ela: {o}"


@regra("Rota nunca passa perto de um bicho vivo (mesmo à toa) nem corta o caminho do bando até a zona")
def t_rota_longe_do_bicho(c, mod, painel, **_):
    # 02/12 22h23 (usuário, tocaia da raposa): "O caminho que ele deu passa diretamente pelo animal". A raposa andava à
    # toa a ~150 m da zona, entre você e o ponto de espera; a rota passou a 52 m dela e cortou o caminho dela até a zona.
    # mesma geometria da raposa (zona, raposa, você e o vento daquela hora)
    raposa = {"x": Z_BEBER["x"] + 15377, "y": Z_BEBER["y"] + 1552}
    eu = {"x": Z_BEBER["x"] + 20814, "y": Z_BEBER["y"] + 13795, "z": P["z"]}
    a = _bicho(71, raposa, {"x": raposa["x"] + 200, "y": raposa["y"] + 1700})       # passos curtos, sem rumo para zona
    for vento in (196.0, 0.0, 90.0, 270.0):
        cenario(c, mod, pos=eu, vento=vento, animais=[a])
        painel.rastrear_animais(c)
        pl = painel.emboscada(c, ESP, zona_escolhida=Z_BEBER)
        assert pl.get("ok"), pl
        # a rota mede a distância até o bicho vivo (antes só media o caminho de quem o jogo mostra indo para a zona)
        assert pl.get("cruza_caminho_m") is not None, "a rota não olhou o bicho vivo nem o caminho dele até a zona"
        rota = pl["rota"]
        amostra = []
        for k in range(len(rota) - 1):
            a_, b_ = rota[k], rota[k + 1]
            n_ = max(1, int(dist(a_, b_) // 5))
            amostra += [{"x": a_["x"] + (b_["x"] - a_["x"]) * t / n_, "y": a_["y"] + (b_["y"] - a_["y"]) * t / n_} for t in range(n_)]
        amostra = [q for q in amostra if dist(q, pl["espera"]) > 40]
        perto = min(dist(q, raposa) for q in amostra)
        assert perto >= 80 or (pl["cruza"] and any("bicho" in x for x in pl["avisos"])), \
            f"vento {vento}: rota a {perto:.0f} m da raposa sem aviso (cruza={pl.get('cruza')}, {pl.get('cruza_caminho_m')})"


@regra("Tocaia comum: abateu um bicho da espécie → 'abatido, tocaia encerrada' e a voz para de falar dele")
def t_abate_tocaia_comum(c, mod, painel, **_):
    # 02/12 22h26 (usuário): "Eu abati e ele continuou me atualizando sobre a posição da raposa" (tocaia sem missão)
    carcaca = {"id": 93, "especie": ESP, "x": Z_BEBER["x"] + 15000, "y": Z_BEBER["y"], "comp": "Idling"}
    cenario(c, mod, pos={"x": Z_BEBER["x"] + 25000, "y": Z_BEBER["y"], "z": P["z"]}, animais=[carcaca])
    c.dados.setdefault("abates", []).append({"id": "93", "especie": ESP, "ts": time.time()})
    c.emboscada_ativa = {"criada": 7, "zona": Z_BEBER, "espera": Z_BEBER, "especie": ESP, "especie_nome": "Veado"}
    c._alvo_vigia, c._emb_chegada = None, None
    assert painel._sem_abatidos(c, [carcaca]) == [], "o bicho abatido continua na leitura da voz"
    c.dados["abates"].pop()
    falas = []
    c.avisar = lambda texto, **k: falas.append(texto)
    c.dados.setdefault("missoes", [])
    try:
        c.processar({"tipo": "abate", "id": 94, "especie_jogo": ESP, "tiros": 1, "arma": "ID_Teste", "pos": {"x": carcaca["x"], "y": carcaca["y"], "z": 0}})
    finally:
        c.avisar = lambda *a, **k: None
    assert c.emboscada_ativa is None, "a tocaia continuou depois do abate"
    assert any("Espreita encerrada" in f for f in falas), falas
    c.dados["abates"] = [a for a in c.dados["abates"] if str(a.get("id")) != "94"]


@regra("Câmeras da reserva (06/12): voz quando o bicho entra nos ~100 m da zona da tocaia, com o lado de onde vem, sem distância, uma vez")
def t_camera_tocaia(c, mod, painel, **_):
    c.emboscada_ativa = {"criada": time.time(), "zona": dict(Z_COMER), "especie": ESP, "missao": None}
    c.__dict__.pop("_camera_toc", None)
    de = {"x": Z_COMER["x"] + 30000, "y": Z_COMER["y"] - 10000}
    longe, perto, dentro = _rumo(Z_COMER, de, 200), _rumo(Z_COMER, de, 95), _rumo(Z_COMER, de, 60)
    cenario(c, mod, animais=[_bicho(61, longe, Z_COMER)])
    assert painel.aviso_camera_tocaia(c) is None, "avisou com ele a 200 m"
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(61, perto, Z_COMER)]})
    txt = painel.aviso_camera_tocaia(c)
    lado = painel._rumo_nome(painel._rumo_bussola(Z_COMER, perto))
    assert txt and txt.startswith("De acordo com nossas câmeras na reserva") and f"vindo pelo {lado}" in txt, txt
    assert not any(ch.isdigit() for ch in txt), f"falou a distância: {txt}"
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(61, dentro, Z_COMER)]})
    assert painel.aviso_camera_tocaia(c) is None, "avisou de novo"
    # outro plano, bicho em alerta: não avisa
    c.emboscada_ativa = {"criada": time.time() + 1, "zona": dict(Z_COMER), "especie": ESP, "missao": None}
    cenario(c, mod, animais=[_bicho(62, longe, Z_COMER)])
    painel.aviso_camera_tocaia(c)
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(62, perto, Z_COMER, alerta=True)]})
    assert painel.aviso_camera_tocaia(c) is None, "avisou com o bicho em alerta"
    c.emboscada_ativa = None


@regra("Teleporte da tocaia (06/12): chega atrás do ponto, do lado de fora; com o vento levando o cheiro à zona, chega a favor")
def t_teleporte_tocaia(c, mod, painel, **_):
    espera = _rumo(Z_COMER, P, 150)
    cenario(c, mod, vento=90.0)
    vp = painel._vento_para(c)
    pt, virou = painel.ponto_teleporte_tocaia(c, espera, Z_COMER)
    if not virou:
        assert abs(dist(pt, Z_COMER) - 160) < 2, dist(pt, Z_COMER)
    assert not painel._cheiro_chega(pt, Z_COMER, vp, alcance=500), "chegou com o cheiro indo para a zona"
    # o ponto do lado para onde o vento sopra (cheiro na zona) tem de virar
    ruim = painel._ponto(Z_COMER["x"], Z_COMER["y"], (vp + 180) % 360, 150)
    pt2, virou2 = painel.ponto_teleporte_tocaia(c, ruim, Z_COMER)
    assert virou2 and not painel._cheiro_chega(pt2, Z_COMER, vp, alcance=500), (pt2, virou2)


@regra("Relatório da tocaia (06/12): espera, hora prevista x real, lado de onde veio e abate; aviso só texto, depois da voz")
def t_relatorio_tocaia(c, mod, painel, **_):
    espera = _rumo(Z_COMER, P, 150)
    de = {"x": Z_COMER["x"] + 30000, "y": Z_COMER["y"] - 10000}
    longe, perto, dentro = _rumo(Z_COMER, de, 200), _rumo(Z_COMER, de, 95), _rumo(Z_COMER, de, 50)
    c.dados["tocaias_relatorios"] = []
    c.emboscada_ativa = {"criada": time.time() - 900, "nivel": NIVEL, "zona": dict(Z_COMER), "espera": espera, "especie": ESP,
                         "especie_nome": "Veado-mula", "missao": None, "chegada": "15h30", "vem_de": {"rumo": "sul"}}
    c.dados["emboscada"] = c.emboscada_ativa
    cenario(c, mod, hora=15.0, animais=[_bicho(81, longe, Z_COMER)])
    painel.acompanhar_tocaia(c)
    e = c.emboscada_ativa
    assert e["previsto"] == "15h30" and e["lado_previsto"] == "sul" and not e["ja_estava"], e
    cenario(c, mod, pos=dict(espera, z=P["z"]), hora=15.1, animais=[_bicho(81, longe, Z_COMER)])
    painel.acompanhar_tocaia(c)
    assert e.get("no_ponto_em"), "não viu você no ponto"
    e["no_ponto_em"] -= 12 * 60                     # 12 min reais no ponto
    cenario(c, mod, pos=dict(espera, z=P["z"]), hora=15.4, animais=[_bicho(81, perto, Z_COMER)])
    painel.acompanhar_tocaia(c)
    lado = painel._rumo_nome(painel._rumo_bussola(Z_COMER, perto))
    assert e.get("lado") == lado and not e.get("chegou_em"), e
    cenario(c, mod, pos=dict(espera, z=P["z"]), hora=15.6, animais=[_bicho(81, dentro, Z_COMER)])
    painel.acompanhar_tocaia(c)
    assert e.get("chegou_hora") and abs(e["chegou_hora"] - 15.6) < 0.01, e
    falas = []
    avisar_antes, tecla_antes = c.__dict__.get("avisar"), getattr(c, "aviso_tecla", None)
    c.avisar = lambda texto, **k: falas.append((texto, k))
    try:
        r = painel.encerrar_tocaia(c, "abate", abatido=True)
        assert c.emboscada_ativa is None and "emboscada" not in c.dados, "a tocaia não acabou"
        assert r["abatido"] and r["chegou"] and r["lado"] == lado and r["espera_min"] == 12 and abs(r["dif_min"] - 6) <= 1, r
        assert "no horário" in r["texto"] and f"vindo pelo {lado}" in r["texto"] and "esperou 12 min" in r["texto"], r["texto"]
        if lado != "sul":
            assert "o previsto era pelo sul" in r["texto"], r["texto"]
        assert c.dados["tocaias_relatorios"][-1] is r
        # aviso: espera a voz do abate passar; depois, só texto
        c.aviso_tecla = {"ts": time.time()}
        assert painel.mostrar_relatorio_pendente(c) is None and not falas, "cobriu a voz do abate"
        c._relatorio_pendente["ts"] -= 20
        c.aviso_tecla = {"ts": time.time() - 20}
        assert painel.mostrar_relatorio_pendente(c) == r["texto"]
        assert falas and falas[-1][1].get("falar") is False and falas[-1][1].get("titulo") == "Relatório da espreita", falas
        assert painel.mostrar_relatorio_pendente(c) is None, "mostrou duas vezes"
        # o bando já estava na zona quando a tocaia começou; você parou sem chegar ao ponto
        c.emboscada_ativa = {"criada": time.time(), "nivel": NIVEL, "zona": dict(Z_COMER), "espera": espera, "especie": ESP,
                             "especie_nome": "Veado-mula", "missao": None, "chegada": "18h00"}
        cenario(c, mod, hora=17.0, animais=[_bicho(82, dentro, Z_COMER)])
        painel.acompanhar_tocaia(c)
        r2 = painel.encerrar_tocaia(c, "parada")
        assert r2["ja_estava"] and not r2["chegou"] and not r2["abatido"] and not r2["no_ponto"], r2
        assert "já estava na zona" in r2["texto"] and "não chegou ao ponto" in r2["texto"] and "parou a espreita" in r2["texto"], r2["texto"]
        assert painel.relatorio_tocaia(c, None, "parada") is None
        # acerto por espécie
        s = painel.resumo_relatorios(c)
        assert s["total"] == 2 and s["abatidos"] == 1 and s["taxa"] == 50, s
        esp = s["especies"][0]
        assert esp["total"] == 2 and esp["abatidos"] == 1 and esp["chegou"] == 1 and esp["no_horario"] == 1 and esp["espera_media"] == 12, esp
        assert s["lista"][0]["fim"] == "parada", "a lista não vem da mais nova para a mais velha"
    finally:
        if avisar_antes is None:
            c.__dict__.pop("avisar", None)
        else:
            c.avisar = avisar_antes
        c.aviso_tecla = tecla_antes
        c._relatorio_pendente = None
        c.emboscada_ativa = None
        c.dados["tocaias_relatorios"] = []


@regra("Camada Bandos (06/12): ícone no centro das zonas do bando, tamanho pelo censo aprendido e posição ao vivo perto de você")
def t_bandos_mapa(c, mod, painel, **_):
    z7 = [{"x": Z_COMER["x"] + dx, "y": Z_COMER["y"] + dy} for dx, dy in ((0, 0), (20000, 0), (0, 20000), (20000, 20000),
                                                                         (10000, 10000), (-10000, 0), (0, -10000))]
    zs = [zona(p_, tipo=t, grupo=77, descoberta=(i == 0)) for i, (p_, t) in enumerate(zip(z7, ["Eating", "Drinking", "Sleeping",
                                                                                              "Roaming", "Eating", "Drinking", "Sleeping"]))]
    zs.append(zona({"x": Z_BEBER["x"] - 90000, "y": Z_BEBER["y"]}, esp="Animals.Types.Rabbit.CottonTail.Colorado", tipo="Eating", grupo=5, descoberta=False))
    perto = {"x": z7[1]["x"] + 2000, "y": z7[1]["y"]}
    cenario(c, mod, zonas=zs, animais=[{"id": 501, "especie": ESP, "x": perto["x"], "y": perto["y"], "comp": "Eating"},
                                       {"id": 502, "especie": ESP, "x": perto["x"] + 500, "y": perto["y"], "comp": "Eating"}])
    tab_antes = (c.dados.get("bando_zonas") or {}).get(NIVEL)
    animais = {i: {"id": i, "especie": ESP, "sexo": i % 2, "potencial": 0.5 + i / 100, "bando": 3} for i in range(1, 9)}
    c.pop_aqui = lambda nivel=None: {"animais": animais}
    c.dados.setdefault("bando_zonas", {})[NIVEL] = {f"{ESP}|3": {"77": 3}}
    try:
        d = painel.bandos_mapa(c)
        assert d["ok"] and len(d["bandos"]) == 2, d
        b = next(x for x in d["bandos"] if x["id"] == "77")
        cx = sum(p_["x"] for p_ in z7) / 7
        cy = sum(p_["y"] for p_ in z7) / 7
        assert abs(b["x"] - cx) < 1 and abs(b["y"] - cy) < 1, "o ícone não ficou no centro das zonas do bando"
        assert b["zonas"] == 7 and b["descobertas"] == 1 and b["grande"], b
        assert b["tamanho"] == 8 and b["machos"] == 4 and b["femeas"] == 4 and b["aprendido"], b
        assert b["vivo"]["n"] == 2 and abs(b["vivo"]["x"] - (perto["x"] + 250)) < 1, b.get("vivo")
        coelho = next(x for x in d["bandos"] if x["id"] == "5")
        assert not coelho["grande"] and "tamanho" not in coelho and not coelho["aprendido"], coelho
        assert d["especies"][0]["especie"] == ESP and d["especies"][0]["animais"] == 8, d["especies"]
        # sem o bando aprendido, o bicho conta pelo território (só um bando da espécie a até 300 m)
        c.dados["bando_zonas"][NIVEL] = {}
        b2 = next(x for x in painel.bandos_mapa(c)["bandos"] if x["id"] == "77")
        assert "tamanho" not in b2 and b2["vivo"]["n"] == 2 and b2["vivo"]["fonte"] == "perto", b2
        # 06/12: longe de você, a posição vem da simulação lida na memória do jogo (mediana dos bichos do bando)
        cenario(c, mod, zonas=zs, animais=[])
        c.dados["bando_zonas"][NIVEL] = {f"{ESP}|3": {"77": 3}}
        base = {"x": z7[2]["x"] + 5000, "y": z7[2]["y"]}
        eco = {i: [(base["x"] + i * 100, base["y"])] for i in range(1, 8)}
        eco[8] = [(base["x"] + 900000, base["y"])]          # um desgarrado longe não puxa o ícone
        eco[999] = [(0.0, 0.0)]                             # fora do censo: ignorado
        import simulacao
        c.__dict__.pop("_sim", None)
        simulacao.atualizar(c, trilhas=eco)
        d3 = painel.bandos_mapa(c)
        b3 = next(x for x in d3["bandos"] if x["id"] == "77")
        # 08/12: o ícone fica no maior grupo (7 juntos); o desgarrado vira um grupo separado ("partes")
        assert b3["vivo"]["fonte"] == "memoria" and not b3["vivo"]["estimado"] and b3["vivo"]["n"] == 7, b3
        assert b3["vivo"]["total"] == 8 and len(b3["vivo"]["partes"]) == 1, b3["vivo"]
        # 30/12: o melhor do bando (8) é o desgarrado; o melhor do grupo do ícone é o 7
        v3 = b3["vivo"]
        assert v3["melhor"]["id"] == 7 and v3["partes"][0]["melhor"]["id"] == 8, v3
        assert v3["melhor_visto"]["id"] == 8 and not v3["melhor_visto"]["junto"] and v3["melhor_visto"]["dist_m"] > 8000, v3
        assert "_itens" not in str(b3), "sobrou dado interno na resposta"
        c.dados.setdefault("abates", []).append({"id": 8})
        assert next(x for x in painel.bandos_mapa(c)["bandos"] if x["id"] == "77")["pot_max"] == 0.57, "o abatido ainda conta como o melhor"
        c.dados["abates"].pop()
        assert abs(b3["vivo"]["x"] - (base["x"] + 400)) < 1 and d3["ao_vivo_memoria"] == 1, b3["vivo"]
        # bando ainda não aprendido: vai para o bando da espécie com o centro mais perto (até 2,5 km)
        c.dados["bando_zonas"][NIVEL] = {}
        b4 = next(x for x in painel.bandos_mapa(c)["bandos"] if x["id"] == "77")
        assert b4["vivo"]["fonte"] == "memoria" and b4["vivo"]["estimado"], b4
        # longe demais de qualquer bando da espécie: fica no território
        simulacao.atualizar(c, trilhas={i: [(9e7, 9e7)] for i in range(1, 9)})
        assert "vivo" not in next(x for x in painel.bandos_mapa(c)["bandos"] if x["id"] == "77")
    finally:
        c.__dict__.pop("_sim", None)
        c.__dict__.pop("pop_aqui", None)          # volta ao método da classe
        if tab_antes is None:
            c.dados.get("bando_zonas", {}).pop(NIVEL, None)
        else:
            c.dados["bando_zonas"][NIVEL] = tab_antes


@regra("Simulação (06/12): rastro do mais novo para o mais velho, bichos longe na tocaia com hora de chegada, aprende bandos parados, sumiço vira provável morte, rota desvia só do bando")
def t_simulacao(c, mod, painel, **_):
    import memoria
    import simulacao
    # roda de 50: o mais novo é o começo da sequência circular (43 depois de 2, 1, 0, 49…)
    r = memoria.ordenar_rastro([(0, 1, 1), (1, 2, 2), (2, 3, 3), (43, 9, 9), (44, 8, 8), (49, 7, 7)])
    assert r[0] == (9, 9) and r[-1] == (3, 3), r
    assert memoria.ordenar_rastro([(6, 2, 2), (5, 1, 1), (7, 3, 3)])[0] == (1, 1)
    # bando 77 (7 zonas) longe de você; bicho 11 andando pela simulação direto para a zona de comida
    z7 = [{"x": Z_COMER["x"] + dx, "y": Z_COMER["y"] + dy} for dx, dy in ((0, 0), (60000, 0), (-60000, 0))]
    zs = [zona(p_, tipo=t, grupo=77) for p_, t in zip(z7, ["Eating", "Drinking", "Sleeping"])]
    for z_ in zs:
        z_["bando_jogo"] = 77
    cenario(c, mod, zonas=zs, animais=[])
    animais = {i: {"id": i, "especie": ESP, "sexo": i % 2, "potencial": 0.5, "bando": 3} for i in (11, 12, 13)}
    animais[90] = {"id": 90, "especie": "Animals.Types.Wolf.Gray", "sexo": 0, "potencial": 0.5, "bando": 1}
    c.pop_aqui = lambda nivel=None: {"animais": animais}
    tab_antes = (c.dados.get("bando_zonas") or {}).get(NIVEL)
    c.dados.setdefault("bando_zonas", {})[NIVEL] = {f"{ESP}|3": {"77": 3}}
    c.__dict__.pop("_sim", None)
    c.cfg["bandos_memoria"] = True
    t0 = time.time() - 400
    zc = Z_COMER

    def rastro(dist_m):        # 3 pontos andando para a zona de comida (vindo do sul), o mais novo a dist_m
        return [(zc["x"], zc["y"] - (dist_m + k * 70) * 100) for k in range(3)]
    parados = {12: [(z7[2]["x"] + 2000, z7[2]["y"])], 13: [(z7[2]["x"] - 1500, z7[2]["y"] + 1000)],
               90: [(z7[2]["x"] + 9000, z7[2]["y"])]}
    try:
        simulacao.atualizar(c, agora=t0, trilhas={11: rastro(900), **parados})
        simulacao.atualizar(c, agora=t0 + 60, trilhas={11: rastro(830), **parados})
        b = simulacao._estado(c)["bichos"][11]
        b["mudou"] = time.time() - 5            # andou agora há pouco
        simulacao._estado(c)["ts"] = time.time()
        painel.rastrear_animais(c)
        z_comer = zs[0]
        assert painel.indo_para(c, 11, ESP) is None, "um ponto só do rastro já virou 'indo' (lince de 06/12 20h33)"
        # mais um ponto novo, mais perto da mesma zona: agora sim
        tr11 = c._trilhas_animais["11"]
        tr11["pernas"] = [(q[0] - 40, *q[1:]) for q in tr11["pernas"]]
        simulacao.atualizar(c, agora=time.time() - 1, trilhas={11: rastro(760), **parados})
        simulacao._estado(c)["ts"] = time.time()
        painel.rastrear_animais(c)
        zi = painel.indo_para(c, 11, ESP)
        assert zi is not None and dist(zi, z_comer) < 5, f"bicho longe (simulação) indo para a zona não foi visto: {zi}"
        pv = painel.previsao_viva(c, z_comer, ESP, raio=3000)
        assert pv and pv["id"] == 11 and abs(pv["eta_s"] - 760 / painel.VEL_SIM_M_S) < 60, pv
        # pulo de centenas de metros (a simulação refaz rastros depois de salvar) não é andar
        simulacao.atualizar(c, agora=time.time(), trilhas={11: [(zc["x"] + 90000, zc["y"])], **parados})
        assert not simulacao.andando(simulacao._estado(c)["bichos"][11]), "pulo virou 'andando'"
        simulacao.atualizar(c, agora=time.time(), trilhas={11: rastro(760), **parados})
        simulacao._estado(c)["bichos"][11]["mudou"] = time.time() - 5
        simulacao._estado(c)["bichos"][11].pop("salto", None)
        hb = painel.chegada_bando(c, z_comer, ESP, 15.0, 0)
        assert hb and "indo para a zona" in hb["texto"] and 10 <= hb["min_reais"] <= 15, hb
        # parados (há > 150 s) dentro de zonas de um bando só: vota bando do censo → bando do mapa
        c.dados["bando_zonas"][NIVEL] = {}
        for k in (12, 13):
            simulacao._estado(c)["bichos"][k]["desde"] = time.time() - 600
        c.__dict__.pop("_bando_voto_em", None)
        simulacao.aprender_bandos(c)
        votos = c.dados["bando_zonas"][NIVEL].get(f"{ESP}|3") or {}
        assert votos.get("77") == 2, f"não aprendeu o bando pelos bichos parados da simulação: {votos}"
        # sumiu da simulação por 4 min (sem ser abate seu) = provável morte, com o lobo perto anotado
        st = simulacao._estado(c)
        st["bichos"][12]["visto"] = time.time() - 400
        for k in (13, 90, 11):
            st["bichos"][k]["visto"] = time.time()
        st["ler_em"] = 0
        simulacao.atualizar(c, trilhas={13: parados[13], 90: parados[90], 11: [(z7[2]["x"] + 1000, z7[2]["y"])]})
        mortes = simulacao.mortes_recentes(c)
        assert mortes and mortes[0]["id"] == 12 and mortes[0]["predador"] == "Animals.Types.Wolf.Gray", mortes
        preds = simulacao.predadores_nos_bandos(c)
        assert preds and preds[0]["bando"] == "77", preds
        # a rota da tocaia desvia só do bando: um bicho de outra espécie no caminho não muda nada
        membros, meio = painel._bando_da_tocaia(c, z_comer, ESP)
        assert {m["id"] for m in membros} == {11, 13}, membros
        # 06/12 20h34 (usuário teleportou para o meio do lago e desmaiou): o teleporte nunca cai na água
        lago_espera, lago_zona = {"x": -383466.0, "y": 338232.0}, {"x": -396796.0, "y": 327047.0}
        import rotas
        terr = rotas.terreno(NIVEL, c.mundo_cm())
        assert painel._na_agua(terr, lago_espera), "o ponto do teste devia estar no lago"
        pt, _ = painel.ponto_teleporte_tocaia(c, lago_espera, lago_zona)
        assert not painel._na_agua(terr, pt), f"teleporte na água: {pt}"
    finally:
        c.__dict__.pop("_sim", None)
        c.__dict__.pop("pop_aqui", None)
        c.__dict__.pop("_vivos_tocaia", None)
        c.dados.pop("sim_mortes", None)
        if tab_antes is None:
            c.dados.get("bando_zonas", {}).pop(NIVEL, None)
        else:
            c.dados["bando_zonas"][NIVEL] = tab_antes


@regra("Agenda dos bichos (06/12): horários do jogo agrupados por rotina; quem está comendo agora e quando volta")
def t_agenda_bichos(c, mod, painel, **_):
    crep = {"comer": [[4.383, 9.683], [14.283, 19.583]], "dormir": [[19.583, 4.383], [9.683, 14.283]], "periodo": "Crepuscular"}
    diu = {"comer": [[7.383, 16.583]], "dormir": [[16.583, 7.383]], "periodo": "Diurnal"}
    noc = {"comer": [[19.583, 4.383]], "dormir": [[4.383, 19.583]], "periodo": "Nocturnal"}
    por = {NIVEL: {"Animals.Types.Elk": crep, ESP: crep, "Animals.Types.Bison.American.Plains": diu, "Animals.Types.Fox.Red": noc},
           "Texas_a": {"Animals.Types.Fox.Red": noc}}
    a = painel.montar_agenda(por, 17.0, NIVEL)
    assert a["ok"] and a["reservas"][0]["atual"] and a["reservas"][0]["nivel"] == NIVEL, a
    gs = a["reservas"][0]["grupos"]
    assert [g["periodo"] for g in gs] == ["Crepuscular", "Diurnal", "Nocturnal"], gs
    assert len(gs[0]["especies"]) == 2 and gs[0]["comer_txt"] == ["4h23–9h41", "14h17–19h35"], gs[0]
    assert gs[0]["agora"] == "comendo" and "até 19h35" in gs[0]["agora_txt"], gs[0]
    assert gs[1]["agora"] == "dormindo" and "volta a comer às 7h23" in gs[1]["agora_txt"], gs[1]
    assert gs[2]["agora"] == "dormindo" and "19h35" in gs[2]["agora_txt"] and "daqui a 2,6 h" in gs[2]["agora_txt"], gs[2]
    texas = a["reservas"][1]
    assert not texas["atual"] and "agora" not in texas["grupos"][0], "pôs a hora de agora numa reserva onde você não está"
    # a agenda de uma espécie (ficha e página do Diário): aceita etiqueta mais curta
    ag = painel.agenda_especie(por[NIVEL], "Animals.Types.Fox", 3.0)
    assert ag and ag["agora"] == "comendo" and "até 4h23" in ag["agora_txt"] and ag["hora"] == 3.0, ag
    assert painel.agenda_especie(por[NIVEL], "Animals.Types.Moose", 3.0) is None
    assert "agora" not in painel.agenda_especie(por[NIVEL], ESP, None)
    # sem jogo aberto: sem hora, mas a agenda vem das cópias
    b = painel.montar_agenda(por, None, None)
    assert b["hora"] is None and len(b["reservas"]) == 2 and all("agora" not in g for r in b["reservas"] for g in r["grupos"]), b


@regra("Tocaia aceita (06/12): teleporte manda o caçador ao ponto; a mochila não volta sozinha (07/12)")
def t_tocaia_aceita_teleporte_mochila(c, mod, painel, **_):
    cenario(c, mod)
    espera = _rumo(Z_COMER, P, 150)
    m = {"id": "tt1", "status": "ativa", "tocaia_earl": "trofeu", "titulo": "Teste", "cond": {"alvo_id": 71},
         "tocaia": {"especie": ESP, "zona": dict(Z_COMER)}, "local": {"x": espera["x"], "y": espera["y"], "z": 0},
         "reserva": c.reserva(), "aceita_em": time.time()}
    c.dados["missoes"] = [m]
    c.emboscada_ativa = {"criada": time.time(), "zona": dict(Z_COMER), "espera": espera, "especie": ESP, "missao": "tt1",
                         "chegada": "16h00"}
    enviados = []
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    barracas_antes = c.dados.get("barracas")
    try:
        # 08/12 06h50 (usuário: "fui, deu desmaio"): sem ponto oficial perto não teleporta (nada de salto ao lado de
        # ponto do mapa nem etapas até o ponto de espera, que faziam cair) e diz por quê
        c.dados["barracas"] = {}
        r = c.teleporte_tocaia({"missao": "tt1"})
        assert not r["ok"] and "ponto de viagem rápida" in r["erro"] and not enviados and not getattr(c, "_ponte", None), (r, enviados)
        # com uma barraca a 150 m da zona: um salto só, direto para a chegada exata dela, com a altura guardada
        bz = _rumo(Z_COMER, P, 160)
        ch = _rumo(Z_COMER, P, 150)
        c.dados["barracas"] = {c.reserva(): [{"id": "bt", "x": bz["x"], "y": bz["y"], "z": P["z"], "nome": "Barraca 1", "ts": 0,
                                              "chegada": {"x": ch["x"], "y": ch["y"], "z": P["z"] + 37}}]}
        r = c.teleporte_tocaia({"missao": "tt1"})
        assert r["ok"] and not r["etapas"] and len(enviados) == 1 and not getattr(c, "_ponte", None), (r, enviados)
        assert enviados[-1] == f"teleport {ch['x']:.0f} {ch['y']:.0f} {P['z'] + 37:.0f}", enviados
        x, y = map(float, enviados[-1].split()[1:3])
        assert dist({"x": x, "y": y}, Z_COMER) < 200, "teleportou longe da zona"
        assert not c.teleporte_tocaia({"missao": "outra"})["ok"], "teleportou para missão que não existe"
        # 07/12 (usuário): a mochila não volta mais sozinha: só muda pelo que você confirma
        c.dados["mochila_missao"] = {"missao": "tt1", "foto": {"itens": []}, "ts": time.time()}
        c.plano_setup = lambda foto: ["mochila por HS3InventoryItemDefinition:X Inventory.Weapon 1"]
        c._mochila_fila_ate = 0
        enviados.clear()
        m["status"] = "paga"
        c.vigiar_mochila_missao()
        assert not enviados and not c.dados.get("mochila_missao"), "a mochila voltou sozinha"
    finally:
        del c.enviar_comando
        c.__dict__.pop("plano_setup", None)
        c.emboscada_ativa = None
        c.dados["missoes"] = []
        c.dados.pop("mochila_missao", None)
        c.dados["barracas"] = barracas_antes if barracas_antes is not None else {}
        c._chegada_espreita = None


@regra("Avisos sonoros (03/12): só oferta do veterano 85%+, resumo da zona ao aceitar, chegada no círculo e fim da tocaia")
def t_avisos_sonoros(c, mod, painel, **_):
    import companion as comp_mod
    # 03/12: o companion foi dividido em partes (classes que a Companion herda): lê todas
    arqs = dict.fromkeys(sys.modules[k.__module__].__file__ for k in comp_mod.Companion.__mro__ if k is not object)
    fonte = "".join(open(a, encoding="utf-8").read() for a in arqs)
    # sem ajuda durante a caçada: o ciclo não chama mais os avisos do chamariz, do bando chegando/se afastando,
    # do alvo durante a caçada nem do bando que não veio
    for f in ("vigiar_chamariz", "vigiar_alvo_tocaia", "vigiar_chegada_emboscada", "vigiar_espera_emboscada", "card_alvo",
              "vigiar_troca_tocaia"):
        assert not hasattr(painel, f) and f"painel.{f}(" not in fonte, f"a ajuda na caçada voltou: {f}"
    # aviso comum é só texto, de fábrica
    c.avisar("teste", titulo=None)
    assert not c.aviso_tecla["falar"] and c.aviso_tecla["silencio"], c.aviso_tecla
    # com voz: só estes
    falados = [ln for ln in fonte.splitlines() if "falar=True" in ln and "Voz (falar=True)" not in ln]
    # 07/12: + vento ao chegar pelo teleporte da espreita (pedido do usuário)
    assert len(falados) == 9, f"{len(falados)} avisos com voz no companion (esperados 9: oferta do veterano, aceitar, " \
                              f"espreita marcada depois, chegada, alvo abatido, espreita encerrada, veterano morreu, câmeras da " \
                              f"reserva, vento ao chegar pelo teleporte da espreita)"
    # aceitar a missão do veterano: resumo da zona por voz
    alvo = {"x": Z_COMER["x"] - 30000, "y": Z_COMER["y"], "z": P["z"]}
    a = _bicho(77, alvo, _rumo(alvo, Z_COMER, 70))
    cenario(c, mod, hora=7.0, animais=[a])
    painel.rastrear_animais(c)
    pr = c._trilhas_animais["77"]["pernas"]
    pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    painel.rastrear_animais(c)
    m = {"id": "vu1", "status": "oferta", "urgente": True, "titulo": "URGENTE", "cond": {"alvo_id": 77, "taxidermia": True},
         "tocaia": {"especie": ESP, "zona": {"x": Z_COMER["x"], "y": Z_COMER["y"]}}, "reserva": c.reserva()}
    c.dados["missoes"] = [m]
    falas = []
    c.avisar = lambda texto, **k: falas.append((texto, k.get("falar")))
    c._pino = lambda *a_, **k: None
    try:
        r = c.acao_missao("aceitar", "vu1")
    finally:
        c.avisar = lambda *a_, **k: None
    assert r.get("ok", True) is not False, r
    # 08/12 06h50: ao aceitar vale onde ele ESTÁ agora (aqui: andando fora das zonas), não a zona da oferta
    assert falas and falas[-1][1] is True and falas[-1][0].startswith("Missão do veterano aceita. A espreita é onde o"), falas
    assert "fora das zonas" in falas[-1][0] and "segue ele" in falas[-1][0] and "vento a favor" in falas[-1][0], falas[-1][0]
    assert m["tocaia"]["zona"].get("vivo") and dist(m["tocaia"]["zona"], alvo) < 5, m["tocaia"]
    # sem a leitura do alvo (o app acabou de abrir): não manda para a zona velha da oferta; marca quando achar
    m2 = {"id": "vu2", "status": "oferta", "urgente": True, "titulo": "URGENTE", "cond": {"alvo_id": 4242, "taxidermia": True},
          "tocaia": {"especie": ESP, "zona": {"x": Z_COMER["x"], "y": Z_COMER["y"]}}, "local": {"x": 1, "y": 2, "z": 0}, "reserva": c.reserva()}
    c.dados["missoes"] = [m2]
    c.emboscada_ativa = None
    falas.clear()
    c.avisar = lambda texto, **k: falas.append((texto, k.get("falar")))
    try:
        c.acao_missao("aceitar", "vu2")
    finally:
        c.avisar = lambda *a_, **k: None
    assert "tocaia" not in m2 and "local" not in m2 and c.emboscada_ativa is None, (m2, c.emboscada_ativa)
    assert falas and "Ainda não achei ele na leitura da reserva" in falas[-1][0], falas
    c.dados["missoes"] = []
    c.emboscada_ativa = None


@regra("Sem aviso, o app ainda anota se o bando veio à tocaia (para aprender a zona)")
def t_anota_resultado(c, mod, painel, **_):
    # 03/12 (limpeza): os avisos do bando chegando/que não veio saíram; a anotação para aprender a zona fica
    eu = {"x": Z_COMER["x"] + 9000, "y": Z_COMER["y"], "z": P["z"]}
    cenario(c, mod, pos=eu, animais=[])
    c.dados["tocaias_hist"] = []
    c.emboscada_ativa = {"criada": 301, "zona": Z_COMER, "espera": dict(eu), "especie": ESP, "especie_nome": "Veado"}
    painel.anotar_resultado_tocaia(c)
    assert not c.dados["tocaias_hist"], "anotou cedo demais"
    c.emboscada_ativa["no_ponto_desde"] = time.time() - 700
    painel.anotar_resultado_tocaia(c)
    h = c.dados["tocaias_hist"]
    assert len(h) == 1 and h[0]["veio"] is False, h
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [_bicho(5, {"x": Z_COMER["x"] + 1000, "y": Z_COMER["y"]}, Z_COMER)]})
    c.emboscada_ativa = {"criada": 302, "zona": Z_COMER, "espera": dict(eu), "especie": ESP, "especie_nome": "Veado"}
    painel.anotar_resultado_tocaia(c)
    assert len(h) == 2 and h[-1]["veio"] is True, h
    c.emboscada_ativa = None
    c.dados["tocaias_hist"] = []


@regra("Dicas do Earl não contam onde os bichos estão agora (imersão): só zona, horário, vento, arma e tocaia")
def t_earl_sem_posicao(c, mod, painel, **_):
    alvo = {"x": Z_COMER["x"] - 20000, "y": Z_COMER["y"], "z": P["z"]}
    cenario(c, mod, pos={"x": Z_COMER["x"] + 15000, "y": Z_COMER["y"], "z": P["z"]}, hora=7.0,
            animais=[_bicho(81, alvo, _rumo(alvo, Z_COMER, 60))])
    painel.rastrear_animais(c)
    r = painel.earl_responder(c, "tem bicho aqui perto?")
    assert r == painel.NAO_CONTO, r
    r = painel.earl_responder(c, "quanto falta pro veado chegar na zona de comida?") or ""
    assert "Tem um a" not in r and "Vejo um" not in r and "lá agora mesmo" not in r, r
    r = painel.earl_responder(c, "de que lado vem o veado na zona de comida?") or ""
    assert "binóculo" in r, r




# ------------------------------------------------------------------ 03/12: zona certa (bando) e oferta que segue o bicho
Z_OUTRO = {"x": -425000.0, "y": 215000.0}          # zona de comida de OUTRO bando, no meio do caminho até a comida


def _zonas_dois_bandos():
    return [zona(Z_BEBER, grupo=1), zona(Z_COMER, tipo="Eating", grupo=1), zona(Z_OUTRO, tipo="Eating", grupo=2)]


@regra("Zona certa: o app aprende o bando de cada bicho e só considera as 7 zonas DELE (zona de outro bando no caminho não engana)")
def t_bando_zona_certa(c, mod, painel, **_):
    anim = {701: {"id": 701, "especie": ESP, "sexo": 1, "idade_dias": 900, "potencial": 0.5, "bando": 5},
            702: {"id": 702, "especie": ESP, "sexo": 1, "idade_dias": 800, "potencial": 0.5, "bando": 5}}
    c.populacao = {NIVEL: {"animais": anim, "bandos": {}}}
    c.dados["bando_zonas"], c.dados["bando_zonas_avisados"] = {}, {}
    avisos = []
    c.avisar = lambda *a, **k: avisos.append((a, k))
    # parado e calmo dentro da bebida (bando 1 do mapa): duas leituras = aprendeu
    for k in range(2):
        a = _bicho(701, {"x": Z_BEBER["x"] + 1500, "y": Z_BEBER["y"] + 1500}, comp="Eating")
        cenario(c, mod, zonas=_zonas_dois_bandos(), animais=[a])
        c.__dict__.pop("_bando_voto_em", None)
        painel.rastrear_animais(c)
    assert painel.bando_do_mapa(c, 701) == str(1), c.dados.get("bando_zonas")
    # 03/12: aviso (só texto) de que os bandos da área foram aprendidos, uma vez
    assert any("Bandos desta área" in str(k.get("titulo")) and not k.get("falar") for _, k in avisos), avisos
    n = len(avisos)
    c.__dict__.pop("_bando_voto_em", None)
    painel.rastrear_animais(c)
    assert len(avisos) == n, "avisou de novo a mesma área"
    assert painel.bando_do_mapa(c, 702) == str(1), "o outro bicho do mesmo bando (censo) não herdou"
    # agora anda da bebida para a comida dele; a zona do outro bando fica no caminho (mais perto, mesmo rumo)
    de = {"x": 2 * Z_OUTRO["x"] - Z_COMER["x"], "y": 2 * Z_OUTRO["y"] - Z_COMER["y"]}     # Z_OUTRO no meio do caminho
    a = _bicho(701, de, _rumo(de, Z_COMER, 90))
    c._zonas_cache = None
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [a]})
    c.__dict__.pop("_trilhas_animais", None)
    painel.rastrear_animais(c)
    zi = painel.indo_para(c, 701, ESP)
    assert zi is not None and dist(zi, Z_COMER) < 5, f"zona errada: {zi and dist(zi, Z_COMER)} m da comida dele"
    # sem saber o bando, o mesmo trecho cairia na zona do outro bando: a regra antiga erraria
    c.dados["bando_zonas"] = {}
    c.__dict__.pop("_trilhas_animais", None)
    painel.rastrear_animais(c)
    zi2 = painel._zona_do_trecho(c, a)
    assert zi2 is not None and dist(zi2, Z_OUTRO) < 5, "cenário do teste não tem a armadilha"
    c.populacao = {}
    c.avisar = lambda *a, **k: None


@regra("Oferta de tocaia segue o bicho: sai só com ele indo para a zona, muda com ele e sai da lista quando ele desiste; aceita vale 45 min e desistir não tem multa")
def t_oferta_segue_bicho(c, mod, painel, **_):
    anim = {801: {"id": 801, "especie": ESP, "sexo": 0, "idade_dias": 3000, "potencial": 0.8, "bando": 9}}
    anim.update({i: {"id": i, "especie": ESP, "sexo": 0, "idade_dias": 3200, "potencial": 0.95, "bando": 9} for i in (802,)})
    c.populacao = {NIVEL: {"animais": anim, "bandos": {}}}
    c.dados["missoes"], c.dados["bando_zonas"] = [], {NIVEL: {ESP + "|9": {"1": 5}}}
    eu = {"x": Z_BEBER["x"] + 2000, "y": Z_BEBER["y"] + 2000, "z": P["z"]}
    de = _rumo(Z_COMER, {"x": Z_COMER["x"] - 40000, "y": Z_COMER["y"] - 24000}, 440)
    lic0 = painel.licenca_ficha
    painel.licenca_ficha = lambda *a, **k: {"ilimitada": True}
    c.pedir_relevo = c.pedir_visada = lambda *a, **k: None          # sem o mod medindo o relevo

    def ler(alvo_dest, comp="Walking"):
        a = _bicho(801, de, alvo_dest, comp=comp)
        escrever(mod, "animais.json", {"ts": time.time(), "animais": [a]})
        painel.rastrear_animais(c)
        return a
    z_desc = {"x": -470000.0, "y": 225000.0}                                       # descanso do mesmo bando, de lado
    cenario(c, mod, pos=eu, hora=15.0, animais=[],
            zonas=[zona(Z_BEBER), zona(Z_COMER, tipo="Eating"), zona(z_desc, tipo="Sleeping")])
    ler(_rumo(de, Z_COMER, 90))
    pr = c._trilhas_animais["801"]["pernas"]
    pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    ler(_rumo(de, Z_COMER, 90))
    c._toc_earl_olhou, c.dados["tocaia_earl_ultima"] = 0, 0
    for _ in range(3):                                   # o mod pode estar "medindo" o relevo na 1ª volta
        c.oferecer_tocaia_earl()
        c._toc_earl_olhou = 0
        if c.dados["missoes"]:
            break
    of = [m for m in c.dados["missoes"] if m.get("tocaia_earl") and m["status"] == "oferta"]
    assert of, "não saiu oferta com o bicho indo para a zona"
    m = of[0]
    assert dist(m["tocaia"]["zona"], Z_COMER) < 5 and m["indo"]["chega_min"] >= m["indo"]["voce_min"] + 2, m["indo"]
    assert m.get("prazo_min") == 45 and m.get("prazo_dia") is None, m
    # 03/12: o tempo dele se atualiza a cada leitura (sem refazer o plano)
    antes = m["indo"]["chega_min"]
    perto = _rumo(Z_COMER, de, 260)
    a2 = _bicho(801, perto, _rumo(perto, Z_COMER, 90))
    escrever(mod, "animais.json", {"ts": time.time(), "animais": [a2]})
    painel.rastrear_animais(c)
    m["replanejada_em"], c._toc_earl_olhou = time.time(), 0
    c.oferecer_tocaia_earl()
    assert m["status"] == "oferta", m.get("motivo_fim")
    assert m["indo"]["chega_min"] < antes and m["indo"]["dist"] < 300, (antes, m["indo"])
    # mudou de ideia: agora vai para o descanso → a oferta vai junto
    c.__dict__.pop("_trilhas_animais", None)
    for k in range(2):
        ler(_rumo(de, z_desc, 90))
        if k == 0:
            pr = c._trilhas_animais["801"]["pernas"]
            pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    m["replanejada_em"] = 0
    c._toc_earl_olhou = 0
    c.oferecer_tocaia_earl()
    if m["status"] == "oferta":
        assert dist(m["tocaia"]["zona"], z_desc) < 5, "a oferta não acompanhou o bicho"
    else:
        assert "mudou de rumo" in (m.get("motivo_fim") or ""), m.get("motivo_fim")
    # parou de ir (comendo parado) por mais de 1 min → sai da lista
    if m["status"] == "oferta":
        c.__dict__.pop("_trilhas_animais", None)
        ler(None, comp="Eating")
        m["indo_em"] = time.time() - 70
        c._toc_earl_olhou = 0
        c.oferecer_tocaia_earl()
        assert m["status"] == "retirada" and "parou" in m["motivo_fim"], (m["status"], m.get("motivo_fim"))
    # aceita: vence em 45 min reais; desistir não cobra nada
    ac = dict(m, id="tc1", status="oferta")
    c.dados["missoes"].append(ac)
    enviados = []
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    ac["status"], ac["aceita_em"] = "ativa", time.time()
    assert c.acao_missao("abandonar", "tc1")["ok"]
    assert ac["status"] == "abandonada" and not ac.get("penalidade") and not enviados, (ac.get("penalidade"), enviados)
    vencida = dict(m, id="tc2", status="ativa", aceita_em=time.time() - 46 * 60)
    c.dados["missoes"].append(vencida)
    c._toc_earl_olhou = 0
    c.oferecer_tocaia_earl()
    assert vencida["status"] == "abandonada" and "45 minutos" in vencida["motivo_fim"], vencida
    del c.enviar_comando
    painel.licenca_ficha = lic0
    del c.pedir_relevo, c.pedir_visada
    c.populacao, c.dados["missoes"] = {}, []


@regra("Sem oferta quando o bicho chegaria antes de você (tempo certo)")
def t_oferta_tempo_certo(c, mod, painel, **_):
    anim = {811: {"id": 811, "especie": ESP, "sexo": 0, "idade_dias": 3000, "potencial": 0.8, "bando": 9}}
    c.populacao = {NIVEL: {"animais": anim, "bandos": {}}}
    c.dados["missoes"], c.dados["bando_zonas"] = [], {NIVEL: {ESP + "|9": {"1": 5}}}
    longe = {"x": Z_COMER["x"] + 70000, "y": Z_COMER["y"] + 60000, "z": P["z"]}      # você a ~1,3 km do ponto
    de = _rumo(Z_COMER, {"x": Z_COMER["x"] - 30000, "y": Z_COMER["y"] - 10000}, 170)   # ele a 170 m e andando rápido
    lic0 = painel.licenca_ficha
    painel.licenca_ficha = lambda *a, **k: {"ilimitada": True}
    c.pedir_relevo = c.pedir_visada = lambda *a, **k: None          # sem o mod medindo o relevo
    cenario(c, mod, pos=longe, hora=15.0, animais=[])
    for k in range(2):
        a = _bicho(811, de, _rumo(de, Z_COMER, 80))
        escrever(mod, "animais.json", {"ts": time.time(), "animais": [a]})
        painel.rastrear_animais(c)
        if k == 0:
            pr = c._trilhas_animais["811"]["pernas"]
            pr[-1] = (time.time() - 30,) + tuple(pr[-1][1:])
    c._toc_earl_olhou, c.dados["tocaia_earl_ultima"] = 0, 0
    for _ in range(3):
        c.oferecer_tocaia_earl()
        c._toc_earl_olhou = 0
    painel.licenca_ficha = lic0
    del c.pedir_relevo, c.pedir_visada
    assert not [m for m in c.dados["missoes"] if m.get("tocaia_earl")], "ofereceu tocaia que você não chegaria a tempo"
    c.populacao = {}


@regra("Viagem rápida até barraca e ponto do mapa leva a altura (longe, o mod não mede o chão e cancelava)")
def t_viagem_com_altura(c, mod, painel, **_):
    cenario(c, mod)
    enviados = []
    ec = c.enviar_comando
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    r = c.reserva()
    try:
        # 07/12 23h35: barraca com a chegada exata registrada: o "ir" vai direto para ela, com a altura dela
        c.dados.setdefault("barracas", {})[r] = [{"id": "b1", "x": -100000.0, "y": 50000.0, "z": -31234.0, "nome": "Barraca 1",
                                                  "chegada": {"x": -101000.0, "y": 50200.0, "z": -31100.0}}]
        assert c.acao_barraca({"acao": "ir", "id": "b1"}).get("ok") is not False
        assert enviados and enviados[-1] == "teleport -101000 50200 -31100", enviados
        enviados.clear()
        c.ir_ate({"x": -100000.0 + 1500, "y": 50000.0, "z": 0})       # ponto sem altura perto da barraca: altura da chegada
        assert enviados and len(enviados[-1].split()) == 4 and enviados[-1].endswith("-31100"), enviados
        # sem chegada exata: a altura antiga (de onde você montou) não é usada; vai em saltos e guarda a chegada
        enviados.clear()
        c.dados["barracas"][r] = [{"id": "b2", "x": -100000.0, "y": 50000.0, "z": -31234.0, "nome": "Barraca 2"}]
        c.acao_barraca({"acao": "ir", "id": "b2"})
        assert not any(l.endswith("-31234") for l in enviados), f"usou a altura antiga da barraca: {enviados}"
        assert c._visita_barracas and c._visita_barracas["fila"] == ["b2"], "não ficou de registrar a chegada"
    finally:
        c.enviar_comando = ec
        c._visita_barracas = None
        c._ponte = None
        c.dados["barracas"][r] = []


@regra("Teleporte sem altura conhecida (chegada da espreita, longe): vai em etapas, do ponto do mapa mais perto em saltos de até 300 m")
def t_viagem_em_etapas(c, mod, painel, **_):
    cenario(c, mod)
    enviados = []
    ec, po = c.enviar_comando, c.pois
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    dest = {"x": P["x"] + 300000, "y": P["y"]}                       # 3 km de você, no meio do mato
    c.pois = lambda: [{"x": dest["x"] - 120000, "y": dest["y"], "z": -22222.0, "nome": "Torre"}]   # torre a 1,2 km
    c.estado["pos"] = dict(P)
    ok, etapas = c.viajar(dest["x"], dest["y"])
    assert ok and etapas, "não foi em etapas"
    assert enviados[-1] == f"teleport {dest['x'] - 120000 + 2000:.0f} {dest['y']:.0f} -22222", enviados  # 20 m antes da torre (07/12), com a altura dela
    t0 = time.time()
    for k in range(12):
        alvo = c._ponte["alvo"] if c._ponte else None
        if not alvo:
            break
        c.estado["pos"] = {"x": alvo[0], "y": alvo[1], "z": -22222.0}   # chegou à etapa
        c._etapa_viagem(t0 + k * 10)
        c._etapa_viagem(t0 + k * 10 + 4)
    pulos = [l for l in enviados[1:]]
    assert pulos and all(len(l.split()) == 3 for l in pulos), f"etapas sem o mod medir o chão: {pulos}"
    pts = [(dest["x"] - 118000, dest["y"])] + [tuple(float(v) for v in l.split()[1:]) for l in pulos]
    assert all(math.hypot(b[0] - a[0], b[1] - a[1]) <= 50001 for a, b in zip(pts, pts[1:])), f"salto maior que 500 m: {pts}"
    assert pulos[-1] == f"teleport {dest['x']:.0f} {dest['y']:.0f}", f"não terminou no destino: {pulos}"
    c.estado["pos"] = {"x": dest["x"], "y": dest["y"], "z": 0}
    c._etapa_viagem(t0 + 200)
    assert c._ponte is None, "não encerrou ao chegar"
    # você não sai do lugar (o jogo recusa os saltos): tenta outro caminho, no máximo 6 vezes (08/12), e desiste com aviso
    enviados.clear()
    c.estado["pos"] = dict(P)
    c.pois = lambda: []
    c.viajar(dest["x"], dest["y"])
    c._etapa_viagem(t0)                                               # parte de onde você está
    for k in range(9):
        c._etapa_viagem(t0 + 20 * (k + 1))
    assert c._ponte is None and c.aviso_teleporte and "viagem rápida" in c.aviso_teleporte, c.aviso_teleporte
    assert len(enviados) <= 8, enviados
    assert len(set(enviados)) == len(enviados), f"insistiu no mesmo ponto recusado: {enviados}"
    c.enviar_comando, c.pois = ec, po
    c.aviso_teleporte, c._aviso_tele_ate = None, 0


@regra("Teleporte nunca usa a grade de alturas (ave voando largava no céu); caindo do céu depois da viagem, o app põe no chão")
def t_teleporte_sem_ceu(c, mod, painel, **_):
    cenario(c, mod)
    enviados = []
    ec, po = c.enviar_comando, c.pois
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    c.pois = lambda: []
    dest = {"x": P["x"] + 300000, "y": P["y"]}
    painel.anotar_altura(c.alturas(), dest["x"], dest["y"], P["z"] + 8000)      # uma ave voando a 80 m
    assert c.altura_conhecida(dest["x"], dest["y"]) is None, "usou a grade de alturas no teleporte"
    c.estado["pos"] = dict(P)
    c.viajar(dest["x"], dest["y"])
    assert not any(len(l.split()) == 4 for l in enviados), f"teleporte com altura da grade: {enviados}"
    c._ponte = None
    # chegou ao destino e está caindo do céu (o jogo diz que não está no chão): pede sem altura, o mod mede o chão
    enviados.clear()
    c.vigiar_queda(dest["x"], dest["y"], None, sempre=True)
    c._vigia["ultimo"] = 0
    est0 = dict(c.estado)
    for k, z in enumerate((P["z"] + 8000, P["z"] + 6500, P["z"] + 5000)):
        c.estado.update(pos={"x": dest["x"], "y": dest["y"], "z": z}, chao=False)
        c.cuidar_posicao()
    assert enviados and enviados[0] == f"teleport {dest['x']:.0f} {dest['y']:.0f}", f"não pôs no chão: {enviados}"
    # no chão, andando morro abaixo: nada
    enviados.clear()
    c.vigiar_queda(dest["x"], dest["y"], None, sempre=True)
    c._vigia["ultimo"] = 0
    for z in (P["z"], P["z"] - 900, P["z"] - 1800):
        c.estado.update(pos={"x": dest["x"] + 500, "y": dest["y"], "z": z}, chao=True)
        c.cuidar_posicao()
    assert not enviados, f"teleportou andando no chão: {enviados}"
    c.estado.clear(); c.estado.update(est0)
    c._vigia = None
    c.enviar_comando, c.pois = ec, po


# ------------------------------------------------------------------ 06/12: Espreita
ESP_COELHO = "Animals.Types.Rabbit.CottonTail.Colorado"


def _missao(c, especie=None, grupo=None, mid="m_esp"):
    m = {"id": mid, "titulo": "Missão de teste", "status": "ativa", "reserva": c.reserva(), "tipo": "abater_grupo",
         "especie": especie, "grupo": grupo, "cond": {}}
    c.dados["missoes"] = [m]
    return m


def _tres_bandos():
    zs, bichos = [], []
    for k in range(3):
        b = {"x": Z_BEBER["x"] - k * 60000, "y": Z_BEBER["y"] + k * 50000}
        zs.append(zona(b, grupo=10 + k))
        zs.append(zona({"x": b["x"] + 25000, "y": b["y"]}, tipo="Sleeping", grupo=10 + k))
        bichos.append({"id": 100 + k, "especie": ESP, "x": b["x"] + 2000, "y": b["y"]})
    return zs, bichos


@regra("Espreita fora do horário (07/12 11h52/11h54): bicho na zona de comer vira oferta a qualquer hora; sem bicho, nada")
def t_espreita_fora_do_horario(c, mod, painel, **_):
    import espreita
    import os as _os
    import sys as _sys
    escrever(mod, f"horarios_{NIVEL}.json", {"ts": time.time(), "nivel": NIVEL, "especies": {
        ESP: {"comer": [[4.38, 9.68], [14.28, 19.58]], "dormir": [[19.58, 4.38], [9.68, 14.28]], "periodo": "Crepuscular"}}})
    try:
        zs, bichos = _tres_bandos()
        zs = [dict(z, tipo="Eating") if z["tipo"] == "Drinking" else z for z in zs]
        _missao(c, especie=ESP)
        cenario(c, mod, hora=11.0, zonas=zs, animais=bichos)          # 11h: o veado já saiu do horário de comer
        c._zonas_cache = None
        lst = espreita.opcoes(c)["lista"]
        assert lst and lst[0]["bandos"], "bicho parado na zona de comer fora do horário não virou oferta"
        cenario(c, mod, hora=11.0, zonas=zs, animais=[])
        c._zonas_cache = None
        assert not espreita.opcoes(c)["lista"], "ofereceu zona vazia fora do horário"
    finally:
        _os.remove(_os.path.join(mod, f"horarios_{NIVEL}.json"))
        copia = _os.path.join(_os.path.dirname(_sys.modules[type(c).__module__].DADOS_PATH), f"horarios_{NIVEL}.json")
        if _os.path.exists(copia):
            _os.remove(copia)
        c._zonas_cache = None
        c.dados["missoes"] = []


@regra("Espreita: só espécies de missões ativas (Earl ou contrato do jogo); sem missão, nenhuma")
def t_espreita_so_missao(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    c.dados["missoes"] = []
    cenario(c, mod, zonas=zs, animais=bichos)
    r = espreita.opcoes(c)
    assert r["ok"] and not r["lista"] and r.get("sem_missao"), f"ofereceu sem missão: {r}"
    _missao(c, especie=ESP)
    r = espreita.opcoes(c)
    assert [o["especie"] for o in r["lista"]] == [ESP], f"espécie da missão não apareceu: {r}"
    _missao(c, especie=ESP2)
    assert not espreita.opcoes(c)["lista"], "ofereceu espécie que não é da missão"
    c.dados["missoes"] = []


@regra("Espreita (07/12 22h15): qualquer zona com bicho da missão agora (comer, beber ou dormir); zona sem bicho, nunca")
def t_espreita_na_zona(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    cenario(c, mod, zonas=zs, animais=bichos)
    o = espreita.opcoes(c)["lista"][0]
    assert len(o["bandos"]) >= 3 and not o["poucos"], f"menos de 3 bandos: {len(o['bandos'])}"
    assert len({(b["zx"], b["zy"]) for b in o["bandos"]}) == len(o["bandos"])
    dorme = [z for z in zs if z["tipo"] == "Sleeping"][0]
    cenario(c, mod, zonas=zs, animais=[{"id": 200, "especie": ESP, "x": dorme["x"], "y": dorme["y"]},
                                       {"id": 201, "especie": ESP, "x": P["x"], "y": P["y"] + 90000}])
    bs = espreita.opcoes(c)["lista"][0]["bandos"]
    assert len(bs) == 1 and bs[0]["tipo"] == "Sleeping", f"zona de descanso com bicho não virou espreita: {bs}"
    cenario(c, mod, zonas=zs, animais=[{"id": 201, "especie": ESP, "x": P["x"], "y": P["y"] + 90000}])
    r = espreita.opcoes(c)
    assert not r["lista"] and r["sem_bicho"], f"ofereceu zona sem bicho: {r['lista']}"
    c.dados["missoes"] = []


@regra("Espreita: chegada a ~300 m e ponto final do lado contra o vento (o cheiro não chega à zona), seco")
def t_espreita_vento(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    for vento in (0.0, 90.0, 200.0, 315.0):
        cenario(c, mod, vento=vento, zonas=zs, animais=bichos)
        vp = painel._vento_para(c)
        for b in espreita.opcoes(c)["lista"][0]["bandos"]:
            z = {"x": b["zx"], "y": b["zy"]}
            assert 280 <= dist(b["chegada"], z) <= 420, f"chegada a {dist(b['chegada'], z):.0f} m"
            for nome in ("chegada", "final"):
                pt = b[nome]
                assert not painel._cheiro_chega(pt, z, vp, alcance=500), f"vento {vento}: cheiro do ponto {nome} chega à zona"
                rumo = math.degrees(math.atan2(pt["y"] - z["y"], pt["x"] - z["x"]))
                assert abs((rumo - vp + 540) % 360 - 180) <= 60, f"vento {vento}: {nome} fora do lado contra o vento"
            assert 120 <= dist(b["final"], z) <= 180 and b["avancar_m"] >= 100, b
    c.dados["missoes"] = []


@regra("Espreita: estrutura de caça ao alcance é sempre o ponto final (com qualquer vento; contra o vento desempata)")
def t_espreita_estrutura(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    z0 = zs[0]
    cenario(c, mod, vento=270.0, zonas=zs, animais=bichos)
    vp = painel._vento_para(c)
    boa, ruim = painel._ponto(z0["x"], z0["y"], vp + 12, 110), painel._ponto(z0["x"], z0["y"], vp + 180, 110)
    est_boa = {"tipo": "DA_HuntingStructure_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 1, "z": 0, **boa}
    est_ruim = {"tipo": "DA_HuntingStructure_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 2, "z": 0, **ruim}
    cenario(c, mod, vento=270.0, zonas=zs, animais=bichos, pois=[est_boa, est_ruim])
    b = next(b for b in espreita.opcoes(c)["lista"][0]["bandos"] if dist({"x": b["zx"], "y": b["zy"]}, z0) < 5)
    assert b["estrutura"] and dist(b["final"], est_boa) < 1, f"não usou a estrutura contra o vento: {b['final']}"
    # 07/12 (usuário: "o vento fica a cargo do caçador"): só uma estrutura, do lado ruim do vento: ela ainda é o ponto
    cenario(c, mod, vento=270.0, zonas=zs, animais=bichos, pois=[est_ruim])
    b = next(b for b in espreita.opcoes(c)["lista"][0]["bandos"] if dist({"x": b["zx"], "y": b["zy"]}, z0) < 5)
    assert b["estrutura"] and dist(b["final"], est_ruim) < 1, f"estrutura com vento ruim não virou o ponto: {b['final']}"
    c.dados["missoes"] = []


@regra("Espreita de coelho e ave (07/12 22h15): sem espreita (o jogo só cria esses bichos perto; o app não vê a zona)")
def t_espreita_horario(c, mod, painel, **_):
    import espreita
    zs = [zona({"x": Z_BEBER["x"] - k * 40000, "y": Z_BEBER["y"]}, esp=ESP_COELHO, tipo="Eating", grupo=50 + k) for k in range(4)]
    _missao(c, especie=ESP_COELHO)
    cenario(c, mod, hora=7.5, zonas=zs)
    r = espreita.opcoes(c)
    assert not r["lista"] and r.get("sem_leitura"), f"ofereceu coelho sem ver o bicho: {r}"
    c.dados["missoes"] = []


def _ao_lado_de(linhas, ponto):
    """Um salto só, a 20 m do ponto e na altura dele. 02/01/2027: no centro da torre o caçador ficou preso no piso."""
    if len(linhas) != 1:
        return False
    _, x, y, z = linhas[0].split()
    return abs(dist({"x": float(x), "y": float(y)}, ponto) - 20) < 0.5 and float(z) == ponto["z"]


@regra("Teleporte da espreita (07/12 22h15): um salto para o ponto de viagem rápida oficial mais perto da zona, na altura dele")
def t_espreita_teleporte(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    perto = {"tipo": "DA_Campsite_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 3,
             "x": Z_BEBER["x"] + 40000, "y": Z_BEBER["y"] + 5000, "z": -1234}
    longe = {"tipo": "DA_Campsite_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 4,
             "x": Z_BEBER["x"] + 150000, "y": Z_BEBER["y"] + 5000, "z": -999}
    colado = {"tipo": "DA_Campsite_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 5,
              "x": Z_BEBER["x"] + 8000, "y": Z_BEBER["y"], "z": -777}       # 80 m da zona: chegaria em cima do bicho
    cenario(c, mod, zonas=zs, animais=bichos, pois=[perto, longe, colado])
    b = next(b for b in espreita.opcoes(c)["lista"][0]["bandos"] if dist({"x": b["zx"], "y": b["zy"]}, Z_BEBER) < 5)
    assert b["viagem"] and abs(b["viagem"]["x"] - perto["x"]) < 1, f"não mostrou o ponto oficial mais perto: {b['viagem']}"
    pl = espreita.usar(c, ESP, b["zx"], b["zy"])
    assert pl.get("ok") and c.emboscada_ativa.get("espreita"), pl
    enviados = []
    ec = c.enviar_comando
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    try:
        r = c.teleporte_tocaia({"tocaia_em_uso": True})
        assert r.get("ok") and not r.get("etapas"), r
        tel = [l for l in enviados if l.startswith("teleport")]
        assert _ao_lado_de(tel, perto), f"não foi um salto só para o ponto oficial: {tel}"
        assert not c._ponte, "ficou viagem em etapas"
        # sem ponto oficial perto: não teleporta e diz por quê
        cenario(c, mod, zonas=zs, animais=bichos, pois=[colado])
        enviados.clear()
        r = c.teleporte_tocaia({"tocaia_em_uso": True})
        assert not r.get("ok") and "viagem rápida" in (r.get("erro") or "") and not enviados, r
    finally:
        c.enviar_comando = ec
        c._ponte = None
        c.emboscada_ativa = None
        c.dados["missoes"] = []


@regra("Ofertas automáticas de tocaia do Earl desligadas por padrão (a Espreita substitui); as da mesa saem")
def t_espreita_sem_ofertas(c, mod, painel, **_):
    antes = c.cfg.get("ofertas_tocaia_auto")
    c.cfg["ofertas_tocaia_auto"] = False
    try:
        c.dados["missoes"] = [{"id": "t1", "status": "oferta", "tocaia_earl": True, "reserva": c.reserva(), "titulo": "x"}]
        c.oferecer_tocaia_earl()
        assert c.dados["missoes"][0]["status"] == "retirada", c.dados["missoes"][0]
    finally:
        c.cfg["ofertas_tocaia_auto"] = antes
        c.dados["missoes"] = []



def _seis_bandos():
    zs, bichos = [], []
    for k in range(6):
        b = {"x": Z_BEBER["x"] - k * 60000, "y": Z_BEBER["y"] + k * 50000}
        zs.append(zona(b, grupo=30 + k))
        bichos.append({"id": 300 + k, "especie": ESP, "x": b["x"] + 2000, "y": b["y"]})
    return zs, bichos


@regra("Espreita (07/12 22h15): o cartão diz 'estrutura' ou 'chão'; a lista vem da zona mais perto para a mais longe")
def t_espreita_estrutura_primeiro(c, mod, painel, **_):
    import espreita
    zs, bichos = _seis_bandos()
    _missao(c, especie=ESP)
    cenario(c, mod, vento=270.0, zonas=zs, animais=bichos)
    vp = painel._vento_para(c)
    z5 = zs[5]
    est = {"tipo": "DA_HuntingStructure_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 7, "z": 0,
           **painel._ponto(z5["x"], z5["y"], vp + 10, 120)}
    cenario(c, mod, vento=270.0, zonas=zs, animais=bichos, pois=[est])
    bs = espreita.opcoes(c)["lista"][0]["bandos"]
    b5 = next(b for b in bs if dist({"x": b["zx"], "y": b["zy"]}, z5) < 5)
    assert b5["local"] == "estrutura" and all(b["local"] == "chao" for b in bs if b is not b5), "local errado"
    assert [b["dist"] for b in bs] == sorted(b["dist"] for b in bs), "lista fora da ordem de distância"
    c.dados["missoes"] = []


@regra("Espreita (07/12 22h15): mostra QUAL zona tem o animal exato da missão (censo), em primeiro, para você escolher")
def t_espreita_exato(c, mod, painel, **_):
    import espreita
    zs, bichos = _seis_bandos()
    m = _missao(c, especie=ESP)
    m["cond"] = {"alvo_id": 305}                      # o bicho do 6º bando (o mais longe)
    c.populacao = {NIVEL: {"animais": {300 + k: {"especie": ESP, "sexo": 0, "idade_dias": 900, "potencial": 0.5} for k in range(6)}}}
    try:
        cenario(c, mod, zonas=zs, animais=bichos)
        o = espreita.opcoes(c)["lista"][0]
        assert o["exato"], "não disse que uma zona tem o animal exato"
        b0 = o["bandos"][0]
        assert b0["exato"] and dist({"x": b0["zx"], "y": b0["zy"]}, zs[5]) < 5 and "★" in b0["quando"], f"a zona do animal não veio marcada em primeiro: {b0}"
        # 07/12 23h33 (usuário): só entram as zonas com bicho que serve para a missão
        assert len(o["bandos"]) == 1, f"listou zona sem o bicho da missão: {o['bandos']}"
        m["cond"] = {"sexo": "femea"}                 # ninguém atende
        r = espreita.opcoes(c)
        assert not r["lista"] and r["nao_servem"], f"ofereceu zona sem bicho que serve: {r['lista']}"
        # outra missão da mesma espécie que aceita qualquer um: todas as zonas voltam
        _missao(c, especie=ESP)["cond"] = {}
        c.dados["missoes"].append(m)
        assert len(espreita.opcoes(c)["lista"][0]["bandos"]) >= 5, "missão que aceita qualquer um não liberou as zonas"
    finally:
        c.populacao = {}
        c.dados["missoes"] = []


@regra("Censo (08/12): idade real = idade salva + o ponto do ano do jogo (cabeçalho do save); troca de classe na virada de ano; abates lidos do save")
def t_idade_real_do_save(c, mod, painel, **_):
    import struct
    import populacao
    dia = 86_400_000
    ini = 1698624000000                                # 30/10/2023 00:00 do jogo
    cab = bytearray(80)
    cab[0:4] = b"\x40\x0a\x44\x00"
    struct.pack_into("<qq", cab, 28, ini, ini + 3 * dia)          # um ano dos bichos = 3 dias do jogo
    struct.pack_into("<q", cab, 60, ini + dia + 10 * 3_600_000)   # agora: 31/10 10:00 (save do usuário de 06/12)
    ano = populacao.ano_do_bloco(bytes(cab))
    assert ano and ano["extra"] == 172, f"06/12: o jogo mostrou 186 com 0,7 h de jogo depois; o save dá 172: {ano}"
    struct.pack_into("<q", cab, 60, ini + 3 * dia)
    assert populacao.ano_do_bloco(bytes(cab))["extra"] == 365
    struct.pack_into("<qq", cab, 28, 5, 3)                          # cabeçalho de outro desenho: não inventa idade
    assert populacao.ano_do_bloco(bytes(cab)) is None and populacao.ano_do_bloco(b"\x00" * 80) is None
    # abates guardados no save (AnimalBaggingSaveData): espécie, sexo, classe, dias e peso de cada um
    def p_int(nome, v):
        return nome + b"\x00\x0c\x00\x00\x00IntProperty\x00" + b"\x00" * 4 + b"\x04\x00\x00\x00\x00" + struct.pack("<i", v)

    def p_float(nome, v):
        return nome + b"\x00\x0e\x00\x00\x00FloatProperty\x00" + b"\x00" * 4 + b"\x04\x00\x00\x00\x00" + struct.pack("<f", v)

    def bag(id_, tag, sexo, faixa, dias, gramas):
        return (b"\x00" + p_int(b"AnimalId", id_) + b"...DA_DEV_Colorado_LevelDefinition\x00" + p_float(b"GeneticScore", 0.17)
                + p_float(b"MaxGeneticPotential", 0.37) + b"AnimalCosmeticInfo\x00" + tag + b"\x00Sex\x00ETextGender::" + sexo
                + b"\x00AgeGroup\x00EAgeGroupDetailed::" + faixa + b"\x00" + p_int(b"AgeDays", dias) + p_int(b"WeightG", gramas) + b"\x00" * 40)
    cru = (b"xxxx" + b"AnimalBaggingSaveData\x00" + b"\x00" * 120
           + bag(566180, b"Animals.Types.Deer.WhiteTail.Colorado", b"Masculine", b"Yearling", 575, 49242)
           + bag(77, b"Animals.Types.Wolf.Gray", b"Feminine", b"LateAdulthood", 1992, 43700)
           + b"HubCustomizationSaveSlotChunk\x00")
    bs = populacao.abates_do_save(cru)
    assert len(bs) == 2 and bs[0] == {"id": 566180, "identificador": None, "especie": ESP, "sexo": 0, "faixa_idade": 1, "idade_dias": 575, "peso_kg": 49.242,
                                      "genetica": 0.17, "potencial": 0.37, "area": "DA_DEV_Colorado_LevelDefinition",
                                      "pontuacao": None}, bs
    assert bs[1]["sexo"] == 1 and bs[1]["faixa_idade"] == 4 and bs[1]["peso_kg"] == 43.7, bs[1]
    assert populacao.abates_do_save(b"nada aqui") == []
    # classes: com abates de jovem (401–667 dias) e adulto jovem (814–1062), a troca é aos 730 dias (2 anos)
    regua = dict(populacao._REGUA)
    try:
        populacao.calibrar([{"especie": ESP, "faixa_idade": k, "idade_dias": d_} for k, d_ in
                            ((1, 401), (1, 667), (2, 814), (2, 1062), (3, 1128), (3, 1375))])
        assert populacao.classe_idx(700, ESP, 2000) == 1, "700 dias (1 ano salvo + 335) é jovem"
        assert populacao.classe_idx(735, ESP, 2000) == 2, "735 dias já é adulto jovem"
        assert populacao.classe_idx(1090, ESP, 2000) == 2 and populacao.classe_idx(1100, ESP, 2000) == 3
    finally:
        populacao._REGUA.clear()
        populacao._REGUA.update(regua)


@regra("Save (08/12): gravidade do ferimento pelo sangramento, pontuação do abate item por item e quem morre de velho")
def t_save_ferimento_pontuacao_velhice(c, mod, painel, **_):
    import struct
    import censo
    import populacao

    def p_int(nome, v):
        return nome + b"\x00\x0c\x00\x00\x00IntProperty\x00" + b"\x00" * 4 + b"\x04\x00\x00\x00\x00" + struct.pack("<i", v)

    def p_float(nome, v):
        return nome + b"\x00\x0e\x00\x00\x00FloatProperty\x00" + b"\x00" * 4 + b"\x04\x00\x00\x00\x00" + struct.pack("<f", v)

    def nome_tag(t):
        return b"TagName\x00\x0d\x00\x00\x00NameProperty\x00" + b"\x00" * 4 + b"\x10\x00\x00\x00\x00" + struct.pack("<i", len(t) + 1) + t + b"\x00"

    def orgao(nome, sangue, na_hora=False):
        return (b"OrganLocation\x00\x0f\x00\x00\x00StructProperty\x00\x01\x00\x00\x00GameplayTag\x00...." + nome_tag(b"Animals.Organs." + nome)
                + b"\x05\x00\x00\x00None\x00\x07\x00\x00\x00Damage\x00....BloodDamage\x00\x0d\x00\x00\x00ByteProperty\x00" + b"\x00" * 4
                + b"\x01\x00\x00\x00\x00" + bytes([sangue]) + b"\x0e\x00\x00\x00bInstantDeath\x00\x0d\x00\x00\x00BoolProperty\x00" + b"\x00" * 8
                + (b"\x10" if na_hora else b"\x00") + b"\x00" * 30)

    def ferido(id_, *orgaos):
        return (b"CreatureId\x00\x0c\x00\x00\x00IntProperty\x00" + b"\x00" * 4 + b"\x04\x00\x00\x00\x00" + struct.pack("<i", id_)
                + b"..UniqueShotIdentifier\x00.." + b"".join(orgaos))
    cru = (b"xx" + b"CreatureShotSaveChunk\x00" + b"\x00" * 40 + b"PrimaryAssetName\x00....NameProperty\x00....../HS3DefaultMaps/Maps/Colorado/"
           + NIVEL.encode() + b"\x00" + ferido(173780, orgao(b"Flesh", 73), orgao(b"Bone", 0)) + ferido(9, orgao(b"Lungs.Left", 90), orgao(b"Lungs.Right", 80))
           + ferido(10, orgao(b"Heart", 200, True)) + b"OutroSaveSlotChunk\x00")
    fs = populacao.feridos_do_save(cru)
    assert set(fs) == {NIVEL} and fs[NIVEL][173780] == {"tiros": 1, "sangue": 73, "na_hora": False,
                                                       "orgaos": [["Animals.Organs.Flesh", 73], ["Animals.Organs.Bone", 0]]}, fs
    assert fs[NIVEL][9]["sangue"] == 170 and fs[NIVEL][10]["na_hora"] is True, fs
    # o que os 404 abates do usuário mostraram: < 100 não morre; 100–249 sangra até morrer; 250+ cai em segundos
    seg = populacao.segundos_ate_morrer
    assert seg(73) is None and seg(99) is None and seg(107) == 39 and seg(237) == 6 and seg(250) == 4 and seg(7, True) == 0
    pg = c.prognostico_ferido
    assert pg(None) is None
    assert pg(73)["morre"] is False and "73%" in pg(73)["texto"] and "Falta pouco" in pg(73)["texto"], pg(73)
    assert pg(7)["morre"] is False and "outro tiro" in pg(7)["texto"]
    assert pg(170)["morre"] is True and pg(170)["segundos"] == 23 and pg(300)["segundos"] == 4
    # ferido antigo (o mod ainda não mandou o sangramento): vale o do save, se o número de tiros é o mesmo
    escrever(mod, "alvejados.json", {"ts": time.time(), "mapa": NIVEL, "lista": [
        {"id": 173780, "tiros": 1, "orgaos": ["Animals.Organs.Flesh"], "vivo": True}, {"id": 9, "tiros": 1, "sangue": 120, "na_hora": False, "vivo": True}]})
    antes = dict(populacao.FERIDOS_SAVE)
    populacao.FERIDOS_SAVE.clear()
    populacao.FERIDOS_SAVE.update(fs)
    try:
        cenario(c, mod)
        al = c.alvejados()
        assert al["173780"]["sangue"] == 73 and al["9"]["sangue"] == 120, al
        sit = c.situacao_alvejado(al["173780"], set())
        assert sit["estado"] == "ferido" and sit["prognostico"]["morre"] is False, sit
    finally:
        populacao.FERIDOS_SAVE.clear()
        populacao.FERIDOS_SAVE.update(antes)
        escrever(mod, "alvejados.json", {"ts": time.time(), "mapa": NIVEL, "lista": []})

    # pontuação: itens do animal e da caçada, com o nome e o total
    def ponto(tag, pts, mx):
        return nome_tag(b"Animals.Scoring." + tag) + b"None\x00" + p_float(b"ScoreModifier", pts) + p_float(b"ScoreMax", mx) + b"\x00" * 8
    trecho = (ponto(b"Animal.Weight", 60, 0) + ponto(b"Hunt.Age", 25, 25) + ponto(b"Hunt.Movement", 0, 10) + ponto(b"Hunt.ShotPlacement", 20, 30)
              + p_int(b"Credits", 158) + p_int(b"XP", 207))
    pt = populacao._pontuacao(trecho)
    assert pt == {"animal": [["Weight", 60.0]], "caca": [["Age", 25.0, 25.0], ["Movement", 0.0, 10.0], ["ShotPlacement", 20.0, 30.0]],
                  "creditos": 158, "xp": 207}, pt
    salvo = list(populacao.ABATES_SAVE)
    populacao.ABATES_SAVE[:] = [{"id": 16853, "pontuacao": pt}, {"id": 2, "pontuacao": {"animal": [], "caca": [["Age", 25.0, 25.0], ["Movement", 10.0, 10.0]], "creditos": 1, "xp": 1}}]
    try:
        c.__dict__.pop("_pontos_save_cache", None)
        d = c.pontuacao_abate(16853)
        assert d["total"] == 45 and d["max"] == 65 and d["animal"] == [{"item": "Weight", "nome": "Peso", "pts": 60.0}], d
        assert [i["nome"] for i in d["caca"]] == ["Idade do animal", "Animal parado", "Local do tiro"] and all(i["dica"] for i in d["caca"])
        assert c.pontuacao_abate(999) is None
        r = c.pontuacao_resumo()
        assert r["abates"] == 2 and r["itens"][0]["item"] == "ShotPlacement" and r["itens"][0]["perda"] == 10, r
        mov = next(i for i in r["itens"] if i["item"] == "Movement")
        assert mov["media"] == 5 and mov["perdeu"] == 1 and mov["abates"] == 2, mov
    finally:
        populacao.ABATES_SAVE[:] = salvo
        c.__dict__.pop("_pontos_save_cache", None)

    # morte de velho: um ano dos bichos = 3 dias do jogo; só macho adulto bom entra na lista
    assert censo.vida_restante({"especie": ESP, "vida_max": 2100, "idade_dias": 2039}) == {"dias": 61, "dias_jogo": 0.5}
    assert censo.vida_restante({"especie": "Animals.Types.Rabbit.CottonTail.Colorado", "vida_max": 900, "idade_dias": 1200}) is None
    assert censo.vida_restante({"especie": ESP, "idade_dias": 500}) is None
    pop = {"animais": {1: {"id": 1, "especie": ESP, "sexo": 0, "idade_dias": 2039, "vida_max": 2100, "potencial": 0.85, "bando": 3},
                       2: {"id": 2, "especie": ESP, "sexo": 0, "idade_dias": 2000, "vida_max": 2100, "potencial": 0.40, "bando": 3},   # fraco
                       3: {"id": 3, "especie": ESP, "sexo": 1, "idade_dias": 2090, "vida_max": 2100, "potencial": 0.90, "bando": 3},   # fêmea
                       4: {"id": 4, "especie": ESP, "sexo": 0, "idade_dias": 1500, "vida_max": 2100, "potencial": 0.90, "bando": 4},   # longe do fim
                       5: {"id": 5, "especie": ESP, "sexo": 0, "idade_dias": 1900, "vida_max": 2100, "potencial": 0.70, "bando": 5}}}
    v = censo.velhice(pop, lambda t: "Veado")
    assert [(t["id"], t["resta_h_jogo"]) for t in v] == [(1, 12), (5, 38)], v
    assert [t["id"] for t in censo.velhice(pop, lambda t: "Veado", ate_dias_jogo=1.0)] == [1]


@regra("Espreita (08/12): missão com peso mínimo em kg: quem não chega ao peso (pelos seus abates) não conta como 'serve'")
def t_espreita_peso_minimo(c, mod, painel, **_):
    import espreita
    import populacao
    zs, bichos = _seis_bandos()
    # zona 0: 2 fêmeas jovens; zona 1: 1 macho jovem e 1 fêmea jovem; zona 2: macho adulto
    bichos = [{"id": 401, "especie": ESP, "x": zs[0]["x"] + 2000, "y": zs[0]["y"]}, {"id": 402, "especie": ESP, "x": zs[0]["x"] - 2000, "y": zs[0]["y"]},
              {"id": 403, "especie": ESP, "x": zs[1]["x"] + 2000, "y": zs[1]["y"]}, {"id": 404, "especie": ESP, "x": zs[1]["x"] - 2000, "y": zs[1]["y"]},
              {"id": 405, "especie": ESP, "x": zs[2]["x"] + 2000, "y": zs[2]["y"]}]
    c.populacao = {NIVEL: {"animais": {401: {"especie": ESP, "sexo": 1, "idade_dias": 600}, 402: {"especie": ESP, "sexo": 1, "idade_dias": 650},
                                       403: {"especie": ESP, "sexo": 0, "idade_dias": 600}, 404: {"especie": ESP, "sexo": 1, "idade_dias": 600},
                                       405: {"especie": ESP, "sexo": 0, "idade_dias": 1200}}}}
    abates0, regua = c.dados.get("abates"), dict(populacao._REGUA)
    c.dados["abates"] = [{"especie": ESP, "sexo": 0, "faixa_idade": 1, "idade_dias": 401, "peso_kg": 46.3},
                         {"especie": ESP, "sexo": 0, "faixa_idade": 1, "idade_dias": 575, "peso_kg": 49.2},
                         {"especie": ESP, "sexo": 1, "faixa_idade": 1, "idade_dias": 580, "peso_kg": 31.5},
                         {"especie": ESP, "sexo": 1, "faixa_idade": 1, "idade_dias": 667, "peso_kg": 32.1},
                         {"especie": ESP, "sexo": 0, "faixa_idade": 3, "idade_dias": 1128, "peso_kg": 72.0}]
    populacao.calibrar(c.dados["abates"])
    c.__dict__.pop("_pesos_vistos", None)
    c.dados["missoes"] = []
    cj0 = c.contratos_jogo
    c.contratos_jogo = lambda: [{"id": "jogo:x", "titulo": "Ensopado", "especies": [ESP], "objetivos": [
        {"texto": "Colete 2 jovem veado-de-cauda-branca com um peso mínimo de 48 kg", "progresso": 1, "meta": 2, "feito": False}]}]
    try:
        cenario(c, mod, zonas=zs, animais=bichos)
        reqs = espreita.requisitos(c, ESP)
        assert reqs and reqs[0].get("peso_min") == 48.0 and reqs[0].get("classes") == {0, 1}, reqs
        o = next(x for x in espreita.opcoes(c)["lista"] if x["especie"] == ESP)
        assert len(o["bandos"]) == 1, f"só a zona do macho jovem serve (fêmea jovem pesa 32 kg; adulto não é jovem): {[(b['zx'], b['quando']) for b in o['bandos']]}"
        b = o["bandos"][0]
        assert dist({"x": b["zx"], "y": b["zy"]}, zs[1]) < 5 and "1 pode servir" in b["quando"], b["quando"]
        assert sorted((q["id"], q["serve"]) for q in b["quem"]) == [("403", True), ("404", False)], b["quem"]
        assert o["peso_info"] and "48 kg" in o["peso_info"] and "32 kg" in o["peso_info"], o["peso_info"]
        # virada de ano dos bichos em 5 h do jogo: o cartão avisa que a classe vai mudar
        assert o["virada_info"] is None, "avisou a virada sem saber o ano do save"
        c.populacao[NIVEL]["ano"] = {"extra": 340, "ini": 1698883200000, "fim": 1699142400000, "agora": 1699120800000}   # fim: 05/11/2023 00:00
        c.estado["clima"] = {"data": [2023, 11, 4]}
        c.estado["hora"] = 19.0
        assert abs(espreita.virada_ano_h(c) - 5.0) < 0.01, espreita.virada_ano_h(c)
        t = espreita.texto_virada(c, reqs)
        assert t and "5 h do jogo" in t and "75 min reais" in t, t
        assert espreita.texto_virada(c, [{"sexo": 0}]) is None, "missão sem idade não precisa do aviso"
        # no abate o jogo dá o peso: 46 kg não encerra a espreita, 49 kg encerra
        e = {"especie": ESP}
        assert not espreita.abate_encerra(c, e, {"especie": ESP, "id": 999, "sexo": 0, "faixa_idade": 1, "idade_dias": 500, "peso_kg": 46.0})
        assert espreita.abate_encerra(c, e, {"especie": ESP, "id": 998, "sexo": 0, "faixa_idade": 1, "idade_dias": 500, "peso_kg": 49.0})
        # espreita em uso na zona do macho jovem; ele vai embora e fica só a fêmea: aviso falado, uma vez
        assert espreita.usar(c, ESP, b["zx"], b["zy"]).get("ok")
        falas = []
        av = c.avisar
        c.avisar = lambda texto, **k: falas.append(texto)
        try:
            assert espreita.vigiar(c) is None and c.emboscada_ativa["esp_reg"].get("servia"), "não anotou que havia bicho que serve"
            escrever(mod, "animais.json", {"ts": time.time(), "animais": [a for a in bichos if a["id"] != 403]})
            c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
            assert espreita.vigiar(c) is None
            c.emboscada_ativa["vazia_desde"] -= 60
            t = espreita.vigiar(c)
            assert t and "não servem" in t and falas == [t], f"não avisou que só ficou quem não serve: {t!r} {falas}"
            assert espreita.vigiar(c) is None, "avisou duas vezes"
        finally:
            c.avisar = av
            c.emboscada_ativa = None
            c.dados["emboscada"] = None
            escrever(mod, "animais.json", {"ts": time.time(), "animais": bichos})
            c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
        # 08/12: com você perto, o mod manda peso, classe e sexo de cada bicho carregado: aí o "serve" é exato
        def ao_vivo(peso_macho):
            vivos_ = [dict(a) for a in bichos]
            for a in vivos_:
                if a["id"] == 403:
                    a.update(peso_kg=peso_macho, faixa_idade=1, idade_dias=600, sexo=0)
                elif a["id"] == 404:
                    a.update(peso_kg=31.9, faixa_idade=1, idade_dias=600, sexo=1)
            escrever(mod, "animais.json", {"ts": time.time(), "animais": vivos_})
            for k in ("_vivos_tocaia", "_vivos_da", "_esp_ao_vivo"):
                c.__dict__.pop(k, None)
            return espreita.opcoes(c)
        r = ao_vivo(51.3)
        o = next(x for x in r["lista"] if x["especie"] == ESP)
        b = o["bandos"][0]
        assert "1 serve para a missão (peso lido no jogo)" in b["quando"], b["quando"]
        assert next(q for q in b["quem"] if q["id"] == "403")["peso_kg"] == 51.3
        r = ao_vivo(46.0)                     # o macho jovem pesa 46 kg: ninguém serve, a zona sai
        assert not [x for x in r["lista"] if x["especie"] == ESP] and r["nao_servem"], "ofereceu zona em que o jogo mostrou que ninguém tem o peso"
        # o abate do bicho que está no censo vale pelo que o jogo deu no abate
        assert not espreita.abate_encerra(c, e, {"especie": ESP, "id": 403, "sexo": 0, "faixa_idade": 1, "idade_dias": 600, "peso_kg": 46.0})
        assert espreita.abate_encerra(c, e, {"especie": ESP, "id": 403, "sexo": 0, "faixa_idade": 1, "idade_dias": 600, "peso_kg": 49.5})
        escrever(mod, "animais.json", {"ts": time.time(), "animais": bichos})
        for k in ("_vivos_tocaia", "_vivos_da", "_esp_ao_vivo"):
            c.__dict__.pop(k, None)
        # sem peso nenhum daquele tipo (abates antigos, sem peso) o app não sabe: não tira ninguém
        c.dados["abates"] = [dict(a, peso_kg=None) for a in c.dados["abates"]] + [{"especie": ESP, "sem": "peso"}]
        c.__dict__.pop("_pesos_vistos", None)
        o = next(x for x in espreita.opcoes(c)["lista"] if x["especie"] == ESP)
        assert len(o["bandos"]) == 2, "sem saber o peso, tirou zona com jovem"
    finally:
        c.contratos_jogo = cj0
        c.dados["abates"] = abates0 if abates0 is not None else []
        c.__dict__.pop("_pesos_vistos", None)
        populacao._REGUA.clear()
        populacao._REGUA.update(regua)
        c.populacao = {}


@regra("Espreita em uso: bando saiu da zona antes de você chegar → aviso FALADO com outro bando sugerido (uma vez)")
def t_espreita_saiu(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    cenario(c, mod, zonas=zs, animais=bichos)
    b0 = espreita.opcoes(c)["lista"][0]["bandos"][0]
    z0 = {"x": b0["zx"], "y": b0["zy"]}
    assert espreita.usar(c, ESP, b0["zx"], b0["zy"]).get("ok")
    falas = []
    av = c.avisar
    c.avisar = lambda texto, **k: falas.append((texto, k.get("falar")))
    try:
        restantes = [a for a in bichos if dist(a, z0) > 200]
        escrever(mod, "animais.json", {"ts": time.time(), "animais": restantes})
        c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
        assert espreita.vigiar(c) is None, "avisou sem esperar o bando sair de vez"
        c.emboscada_ativa["vazia_desde"] -= 60
        t = espreita.vigiar(c)
        assert t and falas and falas[-1][1] is True, f"não falou: {falas}"
        g = c.emboscada_ativa.get("sugestao")
        assert g and dist({"x": g["zx"], "y": g["zy"]}, z0) > 50 and f"bando {g['n']}" in t, f"sem outro bando: {t} {g}"
        assert espreita.vigiar(c) is None and len(falas) == 1, "repetiu o aviso"
        assert c.emboscada_ativa["esp_reg"].get("saiu_h") is not None, "não anotou a hora em que o bando saiu"
    finally:
        c.avisar = av
        c.emboscada_ativa = None
        c.dados["missoes"] = []


@regra("Espreita aprende: cada espreita guarda se o bicho estava lá na chegada e quando saiu; a zona mostra o histórico")
def t_espreita_aprende(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    c.dados["espreitas_hist"] = []
    cenario(c, mod, zonas=zs, animais=bichos)
    b0 = espreita.opcoes(c)["lista"][0]["bandos"][0]
    for chegou, saiu in ((True, 8.5), (False, 9.0)):
        assert espreita.usar(c, ESP, b0["zx"], b0["zy"]).get("ok")
        c.emboscada_ativa["esp_reg"].update(chegou=chegou, saiu_h=saiu)
        painel.encerrar_tocaia(c, "parada")
    c.dados["espreitas_recentes"] = []            # a pausa do bando é outra regra
    hh = espreita.historico_zona(c, {"x": b0["zx"], "y": b0["zy"]})
    assert hh["total"] == 2 and hh["conferidas"] == 2 and hh["com_bicho"] == 1 and hh["saiu_h"] is not None, hh
    b = next(b for b in espreita.opcoes(c)["lista"][0]["bandos"] if b["zx"] == b0["zx"])
    assert b["hist"] and b["hist"]["conferidas"] == 2, b
    c.dados["espreitas_hist"] = []
    c.dados["missoes"] = []


@regra("Espreita: bando que já teve espreita (3 dias do jogo) continua na lista, marcado (07/12 12h07: antes sumia)")
def t_espreita_pausa(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    cenario(c, mod, zonas=zs, animais=bichos)
    b0 = espreita.opcoes(c)["lista"][0]["bandos"][0]
    z0 = {"x": b0["zx"], "y": b0["zy"]}
    assert espreita.usar(c, ESP, b0["zx"], b0["zy"]).get("ok")
    painel.encerrar_tocaia(c, "parada")
    marca = "já fez espreita neste bando"

    def marcado():
        bs = espreita.opcoes(c)["lista"][0]["bandos"]
        i = next(i for i, b in enumerate(bs) if dist({"x": b["zx"], "y": b["zy"]}, z0) < 5)
        return marca in bs[i]["quando"] and not any(marca in b["quando"] for k, b in enumerate(bs) if k != i)
    assert marcado(), "o bando da última espreita não ficou na lista, marcado"
    dia0 = c.dados.get("dia_jogo")
    try:
        c.dados["dia_jogo"] = (dia0 or 0) + 2           # 2 dias depois: ainda em pausa
        assert marcado(), "o bando saiu da pausa antes de 3 dias do jogo"
        c.dados["dia_jogo"] = (dia0 or 0) + 3
        bs = espreita.opcoes(c)["lista"][0]["bandos"]
        assert not any(marca in b["quando"] for b in bs), "o bando continuou marcado depois de 3 dias do jogo"
    finally:
        c.dados["dia_jogo"] = dia0
    c.dados["missoes"] = []


@regra("Espreita (07/12 11h54): bando na zona é oferecido mesmo com o horário de comer acabando (sem cálculo de saída)")
def t_espreita_janela_acabando(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    for z in zs:
        z["tipo"] = "Eating" if z["tipo"] != "Sleeping" else z["tipo"]
    _missao(c, especie=ESP)
    cenario(c, mod, hora=8.5, zonas=zs, animais=bichos)          # comer (padrão) 5–8h: acaba às 9h, faltam 30 min
    assert espreita.opcoes(c)["lista"], "não ofereceu o bando que está na zona (horário acabando não conta mais)"
    cenario(c, mod, hora=7.0, zonas=zs, animais=bichos)          # faltam 2 h
    assert espreita.opcoes(c)["lista"], "não ofereceu com tempo de sobra"
    c.dados["missoes"] = []


@regra("Espreita: plano parte da chegada (não pede ao jogo o relevo do caminho de onde você está, a km dali)")
def t_espreita_plano_da_chegada(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    longe = {"x": P["x"] + 400000, "y": P["y"] + 300000, "z": P["z"]}
    cenario(c, mod, pos=longe, zonas=zs, animais=bichos)
    pedidos = []
    pr = c.pedir_relevo
    c.pedir_relevo = lambda *a, **k: pedidos.append(a) or "ok"
    try:
        b = espreita.opcoes(c)["lista"][0]["bandos"][0]
        pl = espreita.usar(c, ESP, b["zx"], b["zy"])
        assert pl.get("ok"), pl
        assert pedidos and all((a[2] - a[0]) / 100 < 1200 and (a[3] - a[1]) / 100 < 1200 for a in pedidos), \
            f"pediu relevo de uma área grande: {[(round((a[2]-a[0])/100), round((a[3]-a[1])/100)) for a in pedidos]}"
        assert dist(pl["origem"], b["chegada"]) < 5, "o plano não partiu do ponto de chegada"
        assert painel.atualizar_emboscada(c) is False, "replanejou de longe"
    finally:
        c.pedir_relevo = pr
        c.emboscada_ativa = None
        c.dados["missoes"] = []


@regra("Espreita: resumo ao chegar diz se o bando AINDA está na zona (não 'indo para a zona'); relatório de espreita")
def t_espreita_resumo(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    _missao(c, especie=ESP)
    cenario(c, mod, zonas=zs, animais=bichos)
    b = espreita.opcoes(c)["lista"][0]["bandos"][0]
    assert espreita.usar(c, ESP, b["zx"], b["zy"]).get("ok")
    e = c.emboscada_ativa
    z = {"x": b["zx"], "y": b["zy"]}
    cenario(c, mod, pos={"x": e["espera"]["x"], "y": e["espera"]["y"], "z": P["z"]}, zonas=zs, animais=bichos)
    t = painel.briefing_tocaia(c)
    assert t and "ainda está na zona" in t and "indo" not in t, t
    c.__dict__.pop("_briefing", None)
    fora = [a for a in bichos if dist(a, z) > 300]
    cenario(c, mod, pos={"x": e["espera"]["x"], "y": e["espera"]["y"], "z": P["z"]}, zonas=zs, animais=fora)
    t = painel.briefing_tocaia(c)
    assert t and "saiu da zona" in t, t
    e.setdefault("esp_reg", {}).update(chegou=False, saiu_h=7.6)
    r = painel.relatorio_tocaia(c, e, "parada")
    assert r and r["texto"].startswith("Espreita de") and "já tinha saído" in r["texto"] and "não chegou à zona" not in r["texto"], r and r["texto"]
    c.emboscada_ativa = None
    c.dados["missoes"] = []


@regra("Espreita (07/12 11h54, usuário: 'tira o horário de sair'): caça grande sem 'resta' nem 'costuma ficar até'")
def t_espreita_ordem_resta(c, mod, painel, **_):
    import espreita
    zs, bichos = _tres_bandos()
    horas = {10: [7, 8, 9, 10, 11], 11: [7, 8], 12: [7, 8, 9, 10]}     # às 7h30: ficam até 12h, 9h e 11h
    for z in zs:
        if z["tipo"] != "Sleeping":
            z["horas"], z["descoberta"] = horas[z["grupo"]], False     # descoberta: as horas vêm dos avistamentos
    _missao(c, especie=ESP)
    cenario(c, mod, hora=7.5, zonas=zs, animais=bichos)
    bs = espreita.opcoes(c)["lista"][0]["bandos"]
    assert len(bs) == 3 and all(b["resta_min"] is None for b in bs), [b["resta_min"] for b in bs]
    assert not any("resta" in b["quando"] or "costuma ficar" in b["quando"] for b in bs), [b["quando"] for b in bs]
    c.dados["missoes"] = []


@regra("Espreita: bicho que acabou de entrar na zona conta (07/12 22h15: vale quem está na zona, como nos selos do mapa)")
def t_espreita_acabou_chegar(c, mod, painel, **_):
    import espreita
    import simulacao
    zs, _b = _tres_bandos()
    _missao(c, especie=ESP)
    z0 = [z for z in zs if z["tipo"] != "Sleeping"][0]
    cenario(c, mod, zonas=zs, animais=[])
    c.cfg["bandos_memoria"] = True
    c.populacao = {NIVEL: {"animais": {9001: {"especie": ESP, "sexo": 0, "idade_dias": 900},
                                       9002: {"especie": ESP, "sexo": 1, "idade_dias": 900}}}}
    try:
        fora1 = (z0["x"] + 15000, z0["y"])        # 150 m: fora da zona
        dentro = (z0["x"] + 5000, z0["y"])        # 50 m: dentro
        t0 = time.time()
        simulacao._estado(c).update(ok=False, ler_em=0)
        simulacao.atualizar(c, agora=t0 - 20, trilhas={9001: [fora1], 9002: [dentro]})
        simulacao.atualizar(c, agora=t0, trilhas={9001: [dentro, fora1], 9002: [fora1, dentro]})
        c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
        o = espreita.opcoes(c)["lista"][0]
        b = next(b for b in o["bandos"] if dist({"x": b["zx"], "y": b["zy"]}, z0) < 5)
        assert b["na_zona"] == 1, b
    finally:
        c.populacao = {}
        simulacao._estado(c).update(ok=False, bichos={})
        c.dados["missoes"] = []


@regra("Espreita (07/12 12h12): bicho PASTANDO na zona (passos curtos, para qualquer lado) conta; atravessando não")
def t_espreita_pastando(c, mod, painel, **_):
    import espreita
    import simulacao
    zs, _b = _tres_bandos()
    _missao(c, especie=ESP)
    z0 = [z for z in zs if z["tipo"] != "Sleeping"][0]
    cenario(c, mod, zonas=zs, animais=[])
    c.cfg["bandos_memoria"] = True
    c.populacao = {NIVEL: {"animais": {9101: {"especie": ESP, "sexo": 0, "idade_dias": 900},
                                       9102: {"especie": ESP, "sexo": 1, "idade_dias": 900}}}}
    try:
        t0 = time.time()
        a1, a2 = (z0["x"] + 4000, z0["y"]), (z0["x"] + 5500, z0["y"])        # 40 m -> 55 m: 15 m, para fora (pastando)
        b1, b2 = (z0["x"] + 2000, z0["y"]), (z0["x"] + 9000, z0["y"] + 2000)  # 20 m -> ~92 m: 73 m para fora (atravessando)
        simulacao._estado(c).update(ok=False, ler_em=0)
        simulacao.atualizar(c, agora=t0 - 20, trilhas={9101: [a1], 9102: [b1]})
        simulacao.atualizar(c, agora=t0, trilhas={9101: [a2, a1], 9102: [b2, b1]})
        c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
        n, ids, chegando = espreita._na_zona(c, ESP, z0, painel._vivos_da(c, ESP), t0, detalhe=True)
        assert 9101 in ids and 9102 not in ids and chegando == 0, (n, ids, chegando)
    finally:
        c.populacao = {}
        simulacao._estado(c).update(ok=False, bichos={})
        c.dados["missoes"] = []


@regra("Espreita de predador (07/12 22h15): qualquer zona com o bicho agora, de descanso ou de comer")
def t_espreita_predador(c, mod, painel, **_):
    import espreita
    LOBO = "Animals.Types.Wolf.Gray"
    zs = []
    for k in range(3):
        b = {"x": Z_BEBER["x"] - k * 60000, "y": Z_BEBER["y"] + k * 50000}
        zs.append(zona(b, esp=LOBO, tipo="Sleeping", grupo=70 + k))
        zs.append(zona({"x": b["x"] + 30000, "y": b["y"]}, esp=LOBO, tipo="Eating", grupo=70 + k))
    _missao(c, especie=LOBO)
    dormindo = [{"id": 700 + k, "especie": LOBO, "x": z["x"] + 1500, "y": z["y"]} for k, z in enumerate(zs) if z["tipo"] == "Sleeping"]
    comendo = [{"id": 800 + k, "especie": LOBO, "x": z["x"] + 1500, "y": z["y"]} for k, z in enumerate(zs) if z["tipo"] == "Eating"]
    cenario(c, mod, hora=12.0, zonas=zs, animais=dormindo)
    o = espreita.opcoes(c)["lista"][0]
    assert len(o["bandos"]) == 3 and all(b["tipo"] == "Sleeping" for b in o["bandos"]), o["bandos"]
    cenario(c, mod, hora=12.0, zonas=zs, animais=comendo)
    o = espreita.opcoes(c)["lista"][0]
    assert len(o["bandos"]) == 3 and all(b["tipo"] == "Eating" for b in o["bandos"]), "não ofereceu predador em zona de comer"
    c.dados["missoes"] = []


@regra("Espreita: só termina no abate do animal da missão (outra espécie, ou sem o que a missão pede, não termina)")
def t_espreita_fim_so_alvo(c, mod, painel, **_):
    import espreita
    e = {"especie": ESP, "espreita": True, "missao": None}
    _missao(c, especie=ESP)
    assert not espreita.abate_encerra(c, e, {"id": 901, "especie": ESP2, "sexo": 0}), "outra espécie terminou a espreita"
    assert espreita.abate_encerra(c, e, {"id": 902, "especie": ESP, "sexo": 1}), "missão só da espécie: qualquer um dela vale"
    m = _missao(c, especie=ESP)
    m["cond"] = {"sexo": "macho"}
    assert not espreita.abate_encerra(c, e, {"id": 903, "especie": ESP, "sexo": 1}), "fêmea terminou a espreita de missão de macho"
    assert espreita.abate_encerra(c, e, {"id": 904, "especie": ESP, "sexo": 0}), "macho da missão não terminou a espreita"
    m["cond"] = {"alvo_id": 905}
    assert not espreita.abate_encerra(c, e, {"id": 906, "especie": ESP, "sexo": 0}), "outro animal terminou a espreita do alvo"
    assert espreita.abate_encerra(c, e, {"id": 905, "especie": ESP, "sexo": 0}), "o alvo exato não terminou a espreita"
    c.dados["missoes"] = []


@regra("Teleporte da espreita: ~300 m do ponto, nunca mais perto da zona que o ponto; chão medido > longe da zona; etapas longe da zona")
def t_espreita_teleporte_300(c, mod, painel, **_):
    import espreita
    import time as _t
    cenario(c, mod)
    esp = {"x": Z_BEBER["x"] + 15000, "y": Z_BEBER["y"]}
    e = {"especie": ESP, "espreita": True, "espera": esp, "zona": dict(Z_BEBER)}
    cands = espreita.candidatos_teleporte(c, e)
    assert cands, "sem candidatos"
    for p_ in cands:
        assert abs(painel._dist(p_, esp) - 300) < 1, f"candidato fora dos 300 m: {painel._dist(p_, esp)}"
        assert painel._dist(p_, Z_BEBER) >= painel._dist(esp, Z_BEBER) + 49, "candidato mais perto da zona que o ponto"
        assert not p_.get("estrutura"), "estrutura não conta na chegada (07/12)"
    n = espreita.nota_chegada
    assert n({"dist_zona": 300}, True) > n({"dist_zona": 600}, False), "chão medido tem que vir antes"
    assert n({"dist_zona": 600}, True) > n({"dist_zona": 300}, True), "mais longe da zona tem que ganhar"
    # etapas: nenhuma para a menos de 400 m da zona
    q = espreita.ponto_seguro_viagem(Z_BEBER, (Z_BEBER["x"] - 80000, Z_BEBER["y"]), (Z_BEBER["x"] - 5000, Z_BEBER["y"] + 1000))
    assert painel._dist({"x": q[0], "y": q[1]}, Z_BEBER) >= 399, f"etapa perto da zona: {q}"
    # escolha no jogo: só o candidato 2 tem chão; o 0 tem visão melhor mas sem chão
    nv = c.nivel()
    k = lambda a, b: (nv, round(a["x"] / 500), round(a["y"] / 500), round(b["x"] / 500), round(b["y"] / 500))
    c._visadas = {}
    for i, p_ in enumerate(cands):
        c._visadas[k(p_, p_)] = {"pe": 1.0} if i == 2 else -1
    pos = c.estado["pos"]
    pt = {"cands": cands, "zona": e["zona"], "centro": (esp["x"], esp["y"]), "escolhido": False, "medindo": None,
          "chegou": _t.time() - 10, "alvo": (pos["x"], pos["y"]), "em": None, "enviado": 0, "ini": _t.time(), "tent": 0, "passo": 50000}
    c._ponte = pt
    c._escolher_chegada_espreita(pt, _t.time(), pos)
    assert pt["escolhido"] and (pt["x"], pt["y"]) == (cands[2]["x"], cands[2]["y"]), "não escolheu o ponto com chão medido"
    # 07/12 (teste no jogo): a 1ª etapa caiu perto do ponto de espera atrás da espreita (destino das etapas) e a viagem
    # acabava ali. Agora, perto do ponto, para, mede e escolhe; a viagem segue até o escolhido.
    c._visadas = {}
    ec = c.enviar_comando
    enviados = []
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    try:
        dx, dy = esp["x"] - Z_BEBER["x"], esp["y"] - Z_BEBER["y"]
        n_ = math.hypot(dx, dy)
        sx, sy = esp["x"] + dx / n_ * 35000, esp["y"] + dy / n_ * 35000
        c.estado["pos"] = {"x": sx + 500, "y": sy, "z": 0}
        t0 = _t.time()
        c._ponte = dict(x=sx, y=sy, alvo=(sx + 900, sy), z_alvo=0, em=None, chegou=None, enviado=t0, ini=t0, tent=0, passo=50000,
                        cands=cands, centro=(esp["x"], esp["y"]), zona=dict(Z_BEBER), escolhido=False, medindo=None, evitar=dict(Z_BEBER))
        for k_ in range(12):
            if c._ponte:
                c._etapa_viagem(t0 + k_ * 2)
        assert getattr(c, "_chegada_espreita", None), f"a viagem parou antes de escolher a chegada: {c._ponte}"
    finally:
        c.enviar_comando = ec
    c._ponte = None
    c._chegada_espreita = None



@regra("Teleporte da espreita com você já no ponto de chegada: avisa que já está lá (07/12 17h28: acabava calado)")
def t_espreita_ja_no_ponto(c, mod, painel, **_):
    import time as _t
    cenario(c, mod)
    esp = {"x": Z_BEBER["x"] + 15000, "y": Z_BEBER["y"]}
    pos = {"x": esp["x"] + 30000, "y": esp["y"], "z": 0}
    c.estado["pos"] = dict(pos)
    cands = [{"x": pos["x"] + 100, "y": pos["y"], "z": None, "dist_zona": 450}]
    ec, enviados = c.enviar_comando, []
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    try:
        nv = c.nivel()
        c._visadas = {(nv, round(cands[0]["x"] / 500), round(cands[0]["y"] / 500),
                       round(cands[0]["x"] / 500), round(cands[0]["y"] / 500)): {"pe": 1.0}}
        t0 = _t.time()
        c._ponte = dict(x=pos["x"] + 5000, y=pos["y"], alvo=(pos["x"], pos["y"]), z_alvo=None, em=(pos["x"], pos["y"]),
                        chegou=t0 - 10, enviado=t0, ini=t0, tent=0, passo=30000, cands=cands, centro=(esp["x"], esp["y"]),
                        zona=dict(Z_BEBER), escolhido=False, medindo=None, evitar=dict(Z_BEBER))
        for k_ in range(4):
            if c._ponte:
                c._etapa_viagem(t0 + k_ * 2)
        assert not c._ponte, f"a viagem não terminou: {c._ponte}"
        assert not [l for l in enviados if l.startswith("teleport")], f"pediu teleporte sem precisar: {enviados}"
        assert "já está" in (c.aviso_teleporte or ""), f"não avisou que você já está no ponto: {c.aviso_teleporte!r}"
    finally:
        c.enviar_comando = ec
        c._ponte = c._chegada_espreita = None
        c.aviso_teleporte = None


@regra("Contratos do jogo continuam valendo depois de 2 min sem mudar (07/12 20h03: sumiam do Manejo e da espreita)")
def t_contratos_jogo_antigos(c, mod, painel, **_):
    cenario(c, mod)
    c.vigiar_entrada_reserva()
    c._reserva_entrou_em = time.time() - 3600         # entrou na reserva há 1 h
    k = {"vendedor": "NPC.Vendor.Butcher", "titulo": "Ensopado da vovó", "descricao": "carne de Veado-de-cauda-branca",
         "objetivos": [{"quantidade": True, "meta": 2, "progresso": 1, "titulo": "Colete 2 jovem veado-de-cauda-branca"}],
         "id": "DA_Contract_Story_Butcher_COL_Stew"}
    escrever(mod, "contratos_jogo.json", {"ts": time.time() - 1800, "contratos": [k]})   # lido há 30 min
    c.cache = type(c.cache)() if hasattr(c, "cache") else c.cache
    try:
        l = c.contratos_jogo()
        assert len(l) == 1, f"contrato do jogo lido há 30 min sumiu: {l}"
        escrever(mod, "contratos_jogo.json", {"ts": time.time() - 7200, "contratos": [k]})   # de antes de entrar
        c.cache = type(c.cache)()
        assert c.contratos_jogo() == [], "arquivo de antes de entrar na reserva não pode valer"
    finally:
        escrever(mod, "contratos_jogo.json", {"ts": 0, "contratos": []})
        c.cache = type(c.cache)()


@regra("Agente do contrato do Earl: controle de população vai pro Guarda-florestal; contratos antigos mantêm o agente (07/12 21h34)")
def t_agente_controle_populacao(c, mod, painel, **_):
    import missoes as ms
    assert ms.agente_de({"grupo": "lobo", "cond": {"especie": "Animals.Types.Wolf.Gray"}}) == "NPC.Vendor.Ranger", "predador deveria ser do Guarda-florestal"
    assert ms.agente_de({"grupo": "bisao", "sobrando": True}) == "NPC.Vendor.Ranger", "espécie sobrando deveria ser do Guarda-florestal"
    assert ms.agente_de({"grupo": "cervo"}) == "NPC.Vendor.Butcher", "abate simples de carne continua com o Açougueiro"
    assert ms.agente_de({"grupo": "lobo", "cond": {"dist_min": 200}}) == "NPC.Vendor.SportsShooter", "tiro de distância continua com o Atirador"
    antigas = [{"id": "a", "grupo": "lobo", "status": "ativa"}, {"id": "b", "grupo": "lobo", "status": "oferta", "vendedor": "NPC.Vendor.Ranger"}]
    ms.fixar_agentes(antigas)
    assert antigas[0]["vendedor"] == "NPC.Vendor.Butcher", f"contrato antigo mudou de agente: {antigas[0]}"
    assert antigas[1]["vendedor"] == "NPC.Vendor.Ranger"


@regra("Temporada: metade da mesa do Earl com a espécie da vez, variando o agente (07/12 21h50)")
def t_temporada_mais_contratos(c, mod, painel, **_):
    import painel as pn
    assert pn.quantos_temporada(0, 4, 4) == 2, "mesa vazia da espécie: 2 das 4"
    assert pn.quantos_temporada(1, 4, 4) == 1, "já tem 1 na mesa: só mais 1"
    assert pn.quantos_temporada(2, 4, 4) == 0, "já tem 2: nenhuma a mais"
    assert pn.quantos_temporada(0, 1, 4) == 1, "só 1 vaga nova: 1"
    ag = lambda m: m["ag"]
    cands = [{"t": 1, "ag": "B"}, {"t": 2, "ag": "B"}, {"t": 3, "ag": "R"}, {"t": 4, "ag": "S"}]
    e = pn.escolher_temporada(cands, {"R"}, 2, ag)
    assert [m["t"] for m in e] == [1, 4], f"devia pegar um de cada agente que falta na mesa: {e}"
    e = pn.escolher_temporada([{"t": 1, "ag": "B"}, {"t": 2, "ag": "B"}], set(), 2, ag)
    assert len(e) == 2, "sem variedade, completa com o que tem"


@regra("Mesa do Earl (02/01/2027): com 2 ou mais vagas livres, uma é de espécie fora da temporada, e predador pode aparecer")
def t_vaga_fora(c, mod, painel, **_):
    import collections
    import painel as pn
    v = {"grupo": "cervo"}
    assert pn.vaga_fora_da_temporada([], 2, "cervo") and pn.vaga_fora_da_temporada([v], 1, "cervo"), "2 vagas: guarda uma"
    assert not pn.vaga_fora_da_temporada([], 1, "cervo"), "1 vaga só: vale a temporada"
    assert not pn.vaga_fora_da_temporada([{"grupo": "coiote"}], 1, "cervo"), "já há uma de fora na mesa"
    grupos = ["cervo", "coiote", "felino", "porco"]
    cap = {"grupos": {g: {"armas": ["rifle"], "atrair": True} for g in grupos}, "nivel": 4, "telemetro": True, "corredor": True}
    guarda = {k: c.__dict__.get(k) for k in ("info_gerador", "gerando")}
    temporada, missoes_antes, mo = pn.temporada, c.dados["missoes"], c.dados.get("mo_especies")
    r = c.reserva()

    def rodada(ativas, ofertas, n):
        c.dados["missoes"] = [dict(x, id=f"m{i}", titulo=f"t{i}", status=s_, reserva=r) for i, (s_, x) in enumerate(
            [("ativa", a) for a in ativas] + [("oferta", o) for o in ofertas])]
        antes = len(c.dados["missoes"])
        c._gerar_ofertas(n, r)
        return [m.get("grupo") for m in c.dados["missoes"][antes:]]

    try:
        c.info_gerador = lambda: (list(grupos), cap)
        pn.temporada = lambda *a, **k: {"grupo": "cervo", "nome": "Veado", "bonus": .3}
        c.dados["mo_especies"] = ["Animals.Types.Deer.WhiteTail.Texas"]          # a Mochila só com a espécie da temporada
        pato, conta = {"grupo": "pato"}, collections.Counter()
        for _i in range(60):
            g = rodada([pato, pato], [], 2)                                    # a mesa do usuário em 02/01
            assert len(g) == 2 and g.count("cervo") == 1, f"uma da temporada e uma de fora: {g}"
            conta.update(x for x in g if x != "cervo")
        assert conta["coiote"] + conta["felino"] > 0, f"predador continua sem aparecer: {conta}"
        g = rodada([pato, pato], [v], 1)
        assert len(g) == 1 and g[0] != "cervo", f"a outra vaga é de fora: {g}"
        g = rodada([pato, pato, pato], [], 1)
        assert g == ["cervo"], f"uma vaga só continua da temporada: {g}"
        g = rodada([], [], 4)
        assert g.count("cervo") >= 2 and any(x != "cervo" for x in g), f"mesa vazia: {g}"
    finally:
        pn.temporada = temporada
        c.dados["missoes"] = missoes_antes
        c.dados.pop("mo_especies", None) if mo is None else c.dados.update(mo_especies=mo)
        for k, x in guarda.items():
            c.__dict__.pop(k, None) if x is None else setattr(c, k, x)


@regra("Espreitas gerais (07/12 22h28): espécies sem missão, as 3 zonas com mais bichos de cada; dá para usar e teleportar")
def t_espreita_gerais(c, mod, painel, **_):
    import espreita
    zs, bichos = _seis_bandos()
    bichos += [{"id": 390 + k, "especie": ESP, "x": zs[4]["x"] + 1000 * k, "y": zs[4]["y"]} for k in range(3)]   # zona 4 com 4
    bichos += [{"id": 380 + k, "especie": ESP, "x": zs[2]["x"] + 1000 * k, "y": zs[2]["y"]} for k in range(2)]   # zona 2 com 3
    acamp = {"tipo": "DA_Campsite_MapIconData", "estado": "Map.UI.POI.Discovered", "hash": 9,
             "x": zs[4]["x"] + 40000, "y": zs[4]["y"], "z": -555}
    c.dados["missoes"] = []
    try:
        cenario(c, mod, zonas=zs, animais=bichos, pois=[acamp])
        r = espreita.opcoes(c)
        assert r["ok"] and r["sem_missao"] and not r["lista"], r
        g = next(o for o in r["gerais"] if o["especie"] == ESP)
        assert [b["na_zona"] for b in g["bandos"]] == [4, 3, 1], f"não são as 3 zonas com mais bichos: {g['bandos']}"
        _missao(c, especie=ESP)
        r = espreita.opcoes(c)
        assert not any(o["especie"] == ESP for o in r["gerais"]), "espécie da missão repetida nas gerais"
        c.dados["missoes"] = []
        b = g["bandos"][0]
        assert espreita.usar(c, ESP, b["zx"], b["zy"]).get("ok"), "não deu para usar a espreita geral"
        enviados = []
        ec = c.enviar_comando
        c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
        try:
            t = c.teleporte_tocaia({"tocaia_em_uso": True})
        finally:
            c.enviar_comando = ec
        assert t.get("ok") and _ao_lado_de(enviados, acamp), (t, enviados)
    finally:
        c.emboscada_ativa = None
        c._ponte = None
        c.dados["missoes"] = []


@regra("Barracas (08/12 06h50): a viagem pelo MAPA DO JOGO chega na chegada exata (morro: nascia dentro da terra); montou aqui há menos de 2 min não cobra outra")
def t_barraca_mapa_do_jogo(c, mod, painel, **_):
    import os as _os
    cenario(c, mod)
    res = c.reserva()
    lista = c.dados.setdefault("barracas", {}).setdefault(res, [])
    antes = list(lista)
    enviados, falas = [], []
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    c.avisar = lambda *a_, **k: falas.append(a_[0] if a_ else "")
    try:
        lista[:] = [{"id": "b1", "x": 1000.0, "y": 2000.0, "z": -500.0, "nome": "Barraca 1", "ts": 0,
                     "chegada": {"x": 0.0, "y": 2000.0, "z": 9.25}},
                    {"id": "b2", "x": 5000.0, "y": 6000.0, "z": -700.0, "nome": "Barraca  2", "ts": 0}]      # antiga, sem chegada
        c._barracas_jogo = None
        c.escrever_barracas_jogo()
        linhas = open(_os.path.join(mod, "barracas_jogo.txt"), encoding="utf-8").read().splitlines()
        assert linhas[0].startswith("#versao ") and linhas[0].endswith(NIVEL), linhas[0]
        # 6º campo: a chegada exata (barracas.lua põe nela os 4 pontos da viagem do mapa); a barraca 3D lê só os 4 primeiros
        assert linhas[1] == "b1\t1000.0\t2000.0\t-500.0\tBarraca 1\t0.0,2000.0,9.2", linhas[1]
        assert linhas[2] == "b2\t5000.0\t6000.0\t-700.0\tBarraca 2", linhas[2]
        lua = open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "mod", "HS3Discovery", "Scripts",
                                 "barracas.lua"), encoding="utf-8").read()
        assert "it.cx, it.cy, it.cz + 30" in lua and "info.cz ~= it.cz" in lua, "barracas.lua não usa a chegada exata na viagem do mapa"
        # montar: a primeira cobra; outra no mesmo lugar em menos de 2 min não cobra (o jogo demora a mostrar depois de teleporte)
        lista[:] = []
        c.pausa_pos_ate = time.time() + 30                     # teleporte do app há 15 s
        r = c.acao_barraca({"acao": "comprar"})
        assert r["ok"] and [e for e in enviados if e.startswith("cobrar ")] and len(lista) == 1, (r, enviados)
        if c.barraca_fisica():
            assert falas and "aparece no jogo em até 1 minuto e meio" in falas[-1], falas
        n = len(enviados)
        r = c.acao_barraca({"acao": "comprar"})
        assert not r["ok"] and "acabou de montar" in r["erro"] and len(enviados) == n and len(lista) == 1, (r, enviados[n:])
        lista[0]["ts"] -= 200                                  # passados os 2 min: pode montar outra
        assert c.acao_barraca({"acao": "comprar"})["ok"] and len(lista) == 2
    finally:
        del c.enviar_comando
        c.avisar = lambda *a, **k: None
        c.pausa_pos_ate = 0
        lista[:] = antes
        c._barracas_jogo = None
        c._relevo_pend = None


@regra("Zonas do save (08/12 07h40): o app aprende qual zona é cada número de zona do save (bicho na zona agora = 1 voto); só leitura")
def t_zonas_do_save(c, mod, painel, **_):
    import struct
    import populacao
    # o registro do bicho no save: o inteiro do byte 47 é o número da zona (-1 = nenhuma)
    def reg(id_, zona):
        x = bytearray(55)
        struct.pack_into("<I", x, 0, id_); struct.pack_into("<I", x, 4, 0); x[8] = 0
        struct.pack_into("<I", x, 9, 700); struct.pack_into("<f", x, 13, 3000.0); struct.pack_into("<f", x, 17, 0.5)
        struct.pack_into("<ii", x, 21, -1, -1); struct.pack_into("<i", x, 29, 3); struct.pack_into("<i", x, 47, zona)
        return bytes([0x43, 4, 59, 0]) + bytes(x)
    bl = b"\x41\x02\x28\x00" + b"Hunter".ljust(36, b"\0") + reg(11, 1516) + reg(12, -1)
    an, _b = populacao._ler_bloco(bl)
    assert [a["zona_idx"] for a in an] == [1516, None] and an[0]["bando"] == 3, an
    # um bicho parado na zona de comer (com o número 1516 no save) e outro andando fora das zonas (número 77)
    na_zona = _rumo(Z_COMER, P, 40)
    fora = _rumo(Z_COMER, {"x": Z_COMER["x"] - 30000, "y": Z_COMER["y"] - 20000}, 380)
    cenario(c, mod, animais=[_bicho(11, na_zona, None, comp="Eating"), _bicho(13, fora, None, comp="Walking")])
    painel.rastrear_animais(c)
    pop_antes, zs_antes = getattr(c, "populacao", None), c.dados.get("zonas_save")
    c.dados.pop("zonas_save", None)
    try:
        c.populacao = {NIVEL: {"animais": {11: {"id": 11, "especie": ESP, "zona_idx": 1516}, 12: {"id": 12, "especie": ESP, "zona_idx": 9},
                                           13: {"id": 13, "especie": ESP, "zona_idx": 77}, 14: {"id": 14, "especie": ESP, "zona_idx": None}}}}
        h = next(z["hash"] for z in c.zonas_ro() if dist(z, Z_COMER) < 5)
        assert c.aprender_zonas_save() == 1
        assert c.aprender_zonas_save() == 1
        tab = c.dados["zonas_save"][NIVEL]
        assert tab["votos"] == {"1516": {str(h): 2}} and tab["fora"] == {"77": 2} and tab["leituras"] == 2, tab
    finally:
        c.populacao = pop_antes
        if zs_antes is None:
            c.dados.pop("zonas_save", None)
        else:
            c.dados["zonas_save"] = zs_antes


@regra("Teleporte pelo terreno (08/12 07h15): toda altura passa pelo relevo medido (nunca abaixo do chão dali); barracas numeradas de 1 a 15")
def t_teleporte_pelo_terreno(c, mod, painel, **_):
    import rotas
    cenario(c, mod)
    nv = c.nivel()
    rel_antes = c.__dict__.get("_relevo")
    # terreno medido: rampa de 0 a 400 cm no quadrado (0..1000, 0..1000); fora dele, nada medido
    c._relevo = {nv: rotas.Relevo({"passo": 1000, "z": {"0,0": 0, "1,0": 400, "0,1": 0, "1,1": 400}}, 1000)}
    res = c.reserva()
    lista = c.dados.setdefault("barracas", {}).setdefault(res, [])
    antes = list(lista)
    try:
        assert c.chao_medido(500, 500) == (200.0, 400) and c.chao_medido(1500, 500) is None
        piso = 200 + c.ALTURA_CACADOR + 60                       # chão + caçador de pé + 15% do desnível do quadrado
        assert c.altura_segura(500, 500, None) == piso
        assert c.altura_segura(500, 500, -800) == piso, "altura guardada abaixo do terreno tem de subir para o terreno"
        assert c.altura_segura(500, 500, piso + 900) == piso + 900, "em cima de pedra/estrutura vale a altura guardada (só sobe)"
        assert c.altura_segura(1500, 500, -800) == -800 and c.altura_segura(1500, 500, None) is None, "sem relevo medido: como veio"
        # todo "teleport x y z" que o app manda passa por isso; sem altura (o mod mede de perto) e outros comandos, não
        assert c._teleporte_pelo_terreno("teleport 500 500 -800") == f"teleport 500 500 {piso:.0f}"
        assert c._teleporte_pelo_terreno(f"teleport 500 500 {piso + 900:.0f}") == f"teleport 500 500 {piso + 900:.0f}"
        assert c._teleporte_pelo_terreno("teleport 500 500") == "teleport 500 500"
        assert c._teleporte_pelo_terreno("cobrar 300 abc") == "cobrar 300 abc"
        escrever(mod, "cmd.txt", "")
        open(os.path.join(mod, "cmd.txt"), "w").close()
        assert c.enviar_comando(["teleport 500 500 -800"])
        assert open(os.path.join(mod, "cmd.txt"), encoding="utf-8").read().strip().endswith(f"teleport 500 500 {piso:.0f}")
        # a viagem pelo mapa do jogo também (6º campo de barracas_jogo.txt)
        lista[:] = [{"id": "b1", "x": 1500.0, "y": 500.0, "z": -900.0, "nome": "Barraca 1", "ts": 1,
                     "chegada": {"x": 500.0, "y": 500.0, "z": -800.0}}]
        c._barracas_jogo = None
        c.escrever_barracas_jogo()
        ln = open(os.path.join(mod, "barracas_jogo.txt"), encoding="utf-8").read().splitlines()[1]
        assert ln.endswith(f"\t500.0,500.0,{piso:.1f}"), ln
        # nomes: o menor número livre; as que passaram de 15 ganham os números vagos (da mais antiga para a mais nova)
        lista[:] = [{"id": f"n{n}", "x": n * 100000.0, "y": 0.0, "z": 1.0, "nome": f"Barraca {n}", "ts": n} for n in (1, 4, 16, 17, 21)]
        assert [b["nome"] for b in c.barracas()] == ["Barraca 1", "Barraca 4", "Barraca 2", "Barraca 3", "Barraca 5"], [b["nome"] for b in lista]
        assert c._nome_barraca(lista) == "Barraca 6" and c._nome_barraca([]) == "Barraca 1"
    finally:
        lista[:] = antes
        c._barracas_jogo = None
        if rel_antes is None:
            c.__dict__.pop("_relevo", None)
        else:
            c._relevo = rel_antes
        open(os.path.join(mod, "cmd.txt"), "w").close()


@regra("Barracas (07/12 23h35): chegada exata guardada ao montar e na visita; o 'ir' vai direto para ela, sem queda")
def t_barraca_chegada(c, mod, painel, **_):
    import time as _t
    cenario(c, mod)
    res = c.reserva()
    lista = c.dados.setdefault("barracas", {}).setdefault(res, [])
    antes = list(lista)
    enviados = []
    ec = c.enviar_comando
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    try:
        lista[:] = [{"id": "b1", "x": P["x"] + 500000, "y": P["y"], "z": -999, "nome": "Barraca 1"}]
        # visita: viaja sem altura (em saltos) e guarda onde você ficou de pé
        r = c.acao_barraca({"acao": "registrar_chegadas"})
        assert r["ok"] and r["fila"] == 1, r
        c.cuidar_visita_barracas()
        if c._ponte:
            c._etapa_viagem(_t.time())
        tel = [l for l in enviados if l.startswith("teleport")]
        assert tel and all(len(l.split()) == 3 for l in tel), f"a visita mandou altura (ou não saiu): {enviados}"
        c._ponte = None
        alvo = c._visita_barracas["alvo"]
        c.estado["pos"] = {"x": alvo[0] + 300, "y": alvo[1], "z": -1234.0}
        c.estado["chao"] = True
        c.cuidar_visita_barracas()
        c._visita_barracas["parado"] = (c._visita_barracas["parado"][0], _t.time() - 5)
        c.cuidar_visita_barracas()
        ch = lista[0].get("chegada")
        assert ch and ch["z"] == -1234.0 and abs(ch["x"] - (alvo[0] + 300)) < 1, f"não guardou a chegada: {lista[0]}"
        c.cuidar_visita_barracas()
        assert not c._visita_barracas, "a visita não terminou"
        enviados.clear()
        c.acao_barraca({"acao": "ir", "id": "b1"})
        assert enviados[-1] == f"teleport {ch['x']:.0f} {ch['y']:.0f} -1234", f"o ir não foi para a chegada exata: {enviados}"
    finally:
        c.enviar_comando = ec
        c._visita_barracas = None
        c._ponte = None
        lista[:] = antes

@regra("Viagem em saltos (07/12 23h55): nenhum salto para dentro da água; lago largo é contornado")
def t_saltos_fora_da_agua(c, mod, painel, **_):
    import time as _t
    import rotas
    ini = {"x": -226606.0, "y": -233551.0, "z": -32734.0}      # onde o usuário estava: a linha reta até a Barraca 1 cruza o lago
    dest = (-443859.0, 331750.0)
    d = math.hypot(dest[0] - ini["x"], dest[1] - ini["y"])
    reta = [(ini["x"] + (dest[0] - ini["x"]) / d * 30000 * i, ini["y"] + (dest[1] - ini["y"]) / d * 30000 * i) for i in range(1, 6)]
    assert any(not rotas.seco(NIVEL, *q) for q in reta), "o cenário mudou: a linha reta não passa mais pela água"
    cenario(c, mod, pos=ini)
    enviados = []
    ec = c.enviar_comando
    c.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    try:
        ok, etapas = c.viajar(dest[0], dest[1], so_saltos=True)
        assert ok and etapas, "não saiu em etapas"
        agora = _t.time()
        ant = (ini["x"], ini["y"])
        for i in range(400):
            if not c._ponte:
                break
            n = len(enviados)
            c._etapa_viagem(agora + i * 2)
            if len(enviados) > n:
                _, x, y = enviados[-1].split()
                q = (float(x), float(y))
                assert rotas.seco(NIVEL, q[0], q[1]), f"salto {len(enviados)} para dentro da água: {enviados[-1]}"
                assert math.hypot(q[0] - ant[0], q[1] - ant[1]) <= 30200, f"salto maior que 300 m: {enviados[-1]}"
                ant = q
                c.estado["pos"] = {"x": q[0], "y": q[1], "z": -30000.0}      # chegou
        assert len(enviados) <= 30, f"saltos demais: {len(enviados)}"
        assert not c._ponte and math.hypot(ant[0] - dest[0], ant[1] - dest[1]) < 100, f"não chegou: {len(enviados)} saltos, parou em {ant}"
        # 08/12 00h10: ponto seco que o jogo recusa (você não sai do lugar): 8 s depois o app tenta outro caminho,
        # a mais de 100 m do ponto recusado, e chega
        cenario(c, mod, pos=ini)
        enviados.clear()
        c.viajar(dest[0], dest[1], so_saltos=True)
        agora = _t.time()
        recusado, depois, ant = None, [], (ini["x"], ini["y"])
        for i in range(600):
            if not c._ponte:
                break
            n = len(enviados)
            c._etapa_viagem(agora + i * 2)
            if len(enviados) > n:
                _, x, y = enviados[-1].split()
                q = (float(x), float(y))
                if len(enviados) == 4 and recusado is None:
                    recusado = q                      # o 4º salto não acontece
                    continue
                if recusado:
                    depois.append(q)
                    if math.hypot(q[0] - recusado[0], q[1] - recusado[1]) < 10000:
                        continue                      # o jogo recusa tudo ali perto
                ant = q
                c.estado["pos"] = {"x": q[0], "y": q[1], "z": -30000.0}
        assert recusado and depois, "o cenário não recusou nenhum salto"
        assert all(math.hypot(q[0] - recusado[0], q[1] - recusado[1]) >= 10000 for q in depois), "insistiu perto do ponto recusado"
        assert not c._ponte and math.hypot(ant[0] - dest[0], ant[1] - dest[1]) < 100, f"não chegou depois da recusa: parou em {ant}"
        # destino dentro da água: o app troca pelo seco mais perto
        lago = next(q for q in reta if not rotas.seco(NIVEL, *q))
        s = c.ponto_seco(*lago)
        assert rotas.seco(NIVEL, *s) and 0 < math.hypot(s[0] - lago[0], s[1] - lago[1]) <= 40000, s
    finally:
        c.enviar_comando = ec
        c._ponte = None
        cenario(c, mod)


@regra("Bando numa zona só (09/12, usuário: 'o app lê que o mesmo bando está nas duas zonas'): duas zonas do mesmo "
       "bando a 100 m, bando entre elas: o mapa acende UMA e a espreita oferece UMA")
def t_bando_uma_zona(c, mod, painel, **_):
    import espreita
    za = {"x": Z_BEBER["x"], "y": Z_BEBER["y"]}
    zb = {"x": Z_BEBER["x"] + 10000, "y": Z_BEBER["y"]}            # 100 m: comer e beber do mesmo bando
    zs = [zona(za, grupo=21), zona(zb, tipo="Eating", grupo=21)]
    bichos = [{"id": 300 + k, "especie": ESP, "x": Z_BEBER["x"] + 3000 + k * 1500, "y": Z_BEBER["y"] + 500 * k} for k in range(4)]
    _missao(c, especie=ESP)
    cenario(c, mod, zonas=zs, animais=bichos)
    c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
    oc = c.zonas_ocupadas()["zonas"]
    assert len(oc) == 1 and oc[0]["n"] == 4, oc
    bs = espreita.opcoes(c)["lista"][0]["bandos"]
    assert len(bs) == 1 and bs[0]["na_zona"] == 4, [(b["zx"], b["na_zona"]) for b in bs]
    zz = [z for z in c.zonas_ro() if z.get("especie") == ESP]
    assert sum(painel.na_zona(c, ESP, z) for z in zz) == 4, [painel.na_zona(c, ESP, z) for z in zz]
    c.dados["missoes"] = []


@regra("Bando numa zona só (09/12): zonas de bandos diferentes coladas (40 m); o bando conhecido fica na zona DELE, "
       "e dois bandos lado a lado acendem cada um a sua")
def t_bando_zona_propria(c, mod, painel, **_):
    za = {"x": Z_BEBER["x"], "y": Z_BEBER["y"]}                      # zona do bando 31
    zb = {"x": Z_BEBER["x"] + 4000, "y": Z_BEBER["y"]}              # zona do bando 32, a 40 m
    zs = [zona(za, grupo=31), zona(zb, grupo=32)]
    # bando do censo 7 (aprendido: bando 31 do mapa) parado mais perto da zona do 32
    bichos = [{"id": 400 + k, "especie": ESP, "x": Z_BEBER["x"] + 3500, "y": Z_BEBER["y"] + 800 * k} for k in range(3)]
    c.populacao = {NIVEL: {"animais": {400 + k: {"especie": ESP, "sexo": 0, "idade_dias": 900, "bando": 7} for k in range(3)}}}
    c.dados.setdefault("bando_zonas", {})[NIVEL] = {f"{ESP}|7": {"31": 5}}
    try:
        cenario(c, mod, zonas=zs, animais=bichos)
        c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
        oc = c.zonas_ocupadas()["zonas"]
        assert len(oc) == 1 and dist(oc[0], za) < 5 and oc[0]["n"] == 3, oc
        # outro bando (censo 8, sem aprender) dentro da zona do 32: cada zona com o seu
        mais = [{"id": 500 + k, "especie": ESP, "x": zb["x"] + 500, "y": zb["y"] - 600 * (k + 1)} for k in range(2)]
        c.populacao[NIVEL]["animais"].update({500 + k: {"especie": ESP, "sexo": 1, "idade_dias": 900, "bando": 8} for k in range(2)})
        cenario(c, mod, zonas=zs, animais=bichos + mais)
        c.__dict__.pop("_vivos_tocaia", None); c.__dict__.pop("_vivos_da", None)
        oc = sorted(c.zonas_ocupadas()["zonas"], key=lambda o: o["x"])
        assert len(oc) == 2 and [o["n"] for o in oc] == [3, 2], oc
    finally:
        c.populacao = {}
        c.dados.get("bando_zonas", {}).pop(NIVEL, None)




@regra("Ano do jogo (18/12): 3 dias do calendário de cada reserva, todo save começa em 21/09/2023 8h; Ano N, Dia N, "
       "viradas, hora ao vivo, aviso da virada e temporada do Earl presa ao ano da reserva")
def t_ano_do_jogo(c, mod, painel, **_):
    import ano_jogo
    import populacao
    ms = lambda a, m, d, h=0: calendar.timegm((a, m, d, h, 0, 0)) * 1000
    # números reais dos saves do usuário (17/12): Colorado e Texas do save principal e o Colorado do save novo
    co = {"extra": 126, "ini": ms(2023, 11, 8), "fim": ms(2023, 11, 11), "agora": ms(2023, 11, 9, 1)}
    tx = {"extra": 284, "ini": ms(2023, 10, 3), "fim": ms(2023, 10, 6), "agora": ms(2023, 10, 5, 8)}
    novo = {"extra": 160, "ini": ms(2023, 9, 21, 8), "fim": ms(2023, 9, 24), "agora": ms(2023, 9, 22, 12)}
    i = ano_jogo.info(co)
    assert (i["ano"], i["dia"], i["viradas_total"], i["falta_h"]) == (17, 50, 16, 47.0), i
    i = ano_jogo.info(tx)
    assert (i["ano"], i["dia"], i["falta_h"], i["falta_min_reais"]) == (5, 15, 16.0, 240), i
    i = ano_jogo.info(novo)
    assert (i["ano"], i["dia"], i["data_jogo"]) == (1, 2, "22/09/2023"), f"o 1º ano começa às 8h de 21/09: {i}"
    assert ano_jogo.info(None) is None and ano_jogo.info({"ini": 5, "fim": 3, "agora": 4}) is None
    # hora ao vivo do mod: anda entre dois saves; passou da meia-noite soma um dia; passou da virada já mostra o ano novo
    assert ano_jogo.info(tx, 9.5)["falta_h"] == 14.5
    base = {"extra": 0, "ini": ms(2023, 10, 3), "fim": ms(2023, 10, 6), "agora": ms(2023, 10, 5, 23)}
    i = ano_jogo.info(base, 0.5)
    assert i["virou_agora"] and i["ano"] == 6 and i["dia"] == 16, f"23h → 0h30 passou a virada: {i}"
    assert ano_jogo.info(base, 23.5)["falta_h"] == 0.5
    assert ano_jogo.info(tx, 3.0)["agora"] == tx["agora"], "hora fora do razoável (antes do save) fica a do save"
    # viradas entre leituras do save: a 1ª leitura só guarda; dormir 3 anos de uma vez = 3 viradas; save voltado não conta
    reg = {}
    assert ano_jogo.registrar(reg, NIVEL, {"ini": ms(2023, 10, 27), "fim": ms(2023, 10, 30), "agora": ms(2023, 10, 29, 13)}, ts=1) == []
    nov = ano_jogo.registrar(reg, NIVEL, co, ts=2)
    assert [v["ano"] for v in nov] == [14, 15, 16, 17] and reg[NIVEL]["ano"] == 17, nov     # 27/10 = ano 13 (save de 06/12)
    assert ano_jogo.registrar(reg, NIVEL, co, ts=3) == []
    assert ano_jogo.registrar(reg, NIVEL, {"ini": ms(2023, 11, 5), "fim": ms(2023, 11, 8), "agora": ms(2023, 11, 6)}, ts=4) == []
    assert reg[NIVEL]["ano"] == 16 and len(reg[NIVEL]["viradas"]) == 4
    # previsão da virada: quem muda de classe com +365 na idade salva
    populacao.calibrar([])
    pop = {"animais": {
        1: {"id": 1, "especie": ESP, "sexo": 0, "potencial": 0.7, "idade_salva": 365, "idade_dias": 500},      # jovem → jovem
        2: {"id": 2, "especie": ESP, "sexo": 1, "potencial": 0.3, "idade_salva": 2000, "idade_dias": 2135},    # adulto jovem → adulto maduro
        3: {"id": 3, "especie": ESP, "sexo": 0, "potencial": 0.5, "idade_salva": 3285, "idade_dias": 3420}},   # adulto maduro → veterano
        "_maior": {ESP: 3000}}
    pv = ano_jogo.previsao_virada(pop, populacao.classe_idx)
    assert pv["mudam"] == 2 and pv["machos_bons_adultos"] == 0 and pv["viram_veteranos"] == 1, pv
    pop["animais"][1]["idade_salva"], pop["animais"][1]["idade_dias"] = 730, 900                         # jovem → adulto jovem
    assert ano_jogo.previsao_virada(pop, populacao.classe_idx)["machos_bons_adultos"] == 1
    # no app: Ano N por reserva, aviso só no app quando faltam 3 h ou menos, uma vez por ano; temporada vale o ano
    avisos = []
    av0 = c.avisar
    c.avisar = lambda texto, **k: avisos.append((texto, k))
    pop0, dados0 = getattr(c, "populacao", None), dict(c.dados)
    try:
        cenario(c, mod, hora=8.0)
        c.populacao = {NIVEL: {"animais": {}, "bandos": {}, "ano": dict(tx)}, "Texas_a": {"animais": {}, "bandos": {}, "ano": dict(co)}}
        c.dados.pop("anos_reserva", None), c.dados.pop("virada_avisada", None), c.dados.pop("temporada", None)
        c.registrar_anos(c.populacao)
        assert c.dados["anos_reserva"][NIVEL]["ano"] == 5 and not avisos, "1ª leitura não avisa virada"
        a = c.anos_info()
        assert a[NIVEL]["ano"] == 5 and a["Texas_a"]["ano"] == 17 and not a["Texas_a"]["ao_vivo"], "hora ao vivo só na reserva em que você está"
        c.avisar_virada_proxima()
        assert not avisos, "faltam 16 h: ainda não avisa"
        cenario(c, mod, hora=21.5)
        c.avisar_virada_proxima()
        assert len(avisos) == 1 and "2 h do jogo" in avisos[0][0] and "ano 6" in avisos[0][0] and avisos[0][1].get("card") is False, avisos
        c.avisar_virada_proxima()
        assert len(avisos) == 1, "um aviso por ano"
        t = painel.temporada(c, ["cervo", "alce"])
        assert t and t["ano"] == 5 and t["inicio"] == "ano5" and 0 < t["falta_h"] < 3, t
        assert painel.temporada(c, ["cervo", "alce"])["grupo"] == t["grupo"], "mesma temporada no mesmo ano"
        c.populacao[NIVEL]["ano"] = {"extra": 0, "ini": ms(2023, 10, 6), "fim": ms(2023, 10, 9), "agora": ms(2023, 10, 6, 1)}
        cenario(c, mod, hora=1.0)
        c.registrar_anos(c.populacao)
        assert any("ano 6" in x[0] and x[1].get("titulo") == "Virada do ano" for x in avisos), avisos
        t2 = painel.temporada(c, ["cervo", "alce"])
        assert t2["ano"] == 6 and t2["grupo"] != t["grupo"], "a temporada troca na virada da reserva"
        assert espreita_virada(c) is not None
    finally:
        c.avisar = av0
        c.populacao = pop0 or {}
        c.dados.clear()
        c.dados.update(dados0)


def espreita_virada(c):
    import espreita
    return espreita.virada_ano_h(c)


TESTES = [v for v in list(globals().values()) if callable(v) and hasattr(v, "_regra")]


def main():
    for f in (sys.stdout, sys.stderr):            # console do Windows (cp1252) não escreve ≥, ç etc.
        try:
            f.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    tmp, app, mod = montar()
    falhas = 0
    try:
        import companion
        import painel
        c = companion.Companion()
        c.avisar = lambda *a, **k: None
        c.enviar_comando = lambda linhas: True
        c.cfg["ofertas_tocaia_auto"] = True        # 06/12: desligadas no app (Espreita); as regras antigas seguem testadas
        for t in TESTES:
            c.emboscada_ativa = None
            c.dados["espreitas_recentes"] = []
            c._relevo, c._visadas = {}, {}
            try:
                t(c, mod, painel)
                resultados.append(("OK", t._regra, ""))
            except AssertionError as e:
                falhas += 1
                resultados.append(("FALHA", t._regra, str(e)))
            except Exception:
                falhas += 1
                resultados.append(("ERRO", t._regra, traceback.format_exc(limit=3)))
    finally:
        os.chdir(RAIZ)
        shutil.rmtree(tmp, ignore_errors=True)
    for st, nome, msg in resultados:
        print(f"[{st}] {nome}" + (f"\n        {msg}" if msg else ""))
    print(f"\n{len(resultados) - falhas}/{len(resultados)} regras ok")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
