"""Testes do andar automático e do modo rota (bridge/autoandar.py). Roda no CI junto com os da tocaia.
python tools/teste_autoandar.py"""
import json
import math
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import autoandar  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


class Cache:
    def json(self, path, padrao):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return padrao


class Falso(autoandar.AutoAndar):
    """Só o que o AutoAndar usa da Companion."""
    def __init__(self, pasta):
        self.pasta = pasta
        self.dados = {"abates": []}
        self.cfg = {}
        self.cache = Cache()
        self.estado = {"mapa": "Colorado_BlockOut", "pos": {"x": 466129.0, "y": -29151.0, "z": -54563.0}}
        self.comandos = []
        self.salvar_pendente = False
        self.desenhados = []

    def nivel(self):
        return self.estado.get("mapa")

    def em_reserva(self):
        return True

    def conectado(self):
        return True

    def caminho(self, nome):
        return os.path.join(self.pasta, nome)

    def enviar_comando(self, linhas):
        self.comandos += linhas
        return True

    def escrever_emboscada_jogo(self, forcar=False):
        pass

    def desenhar_abate(self, a, b, s):
        self.desenhados.append(s)


pasta = tempfile.mkdtemp()
with open(os.path.join(pasta, "mapa_Colorado_BlockOut.json"), "w") as f:
    json.dump({"tamanho_mundo": 1224200.0}, f)
c = Falso(pasta)

# --- trecho longo vai pela estrada; trecho curto vai direto a pé
t = autoandar.trecho("Colorado_BlockOut", 1224200.0, (466129, -29151), (400495, -431741))
confere(bool(t.get("estrada")) and t["m"] > 4000, "trecho longo usa a estrada (%s m)" % t.get("m"))
t2 = autoandar.trecho("Colorado_BlockOut", 1224200.0, (466129, -29151), (468129, -29151))
confere(bool(t2.get("a_pe")) and t2["m"] == 20, "parada a 20 m vai direto a pé")
pts = autoandar.juntar_trechos([t, t2])
confere(len(pts) > 100 and all(isinstance(p, tuple) for p in pts), "juntar_trechos monta a lista única (%d pontos)" % len(pts))
confere(all(autoandar._d(pts[i], pts[i + 1]) > 50 for i in range(len(pts) - 1)), "sem pontos repetidos seguidos")

# --- água (04/12): máscara fina pega o rio estreito; ligação até a estrada não cruza rio se houver outro jeito
import rotas  # noqa: E402
mf = rotas.agua_fina("Colorado_BlockOut")
confere(mf is not None and mf.cruza((476933, -110659), (480221, -109464)), "máscara fina vê o rio estreito do teste do usuário")
confere(not mf.cruza((479708, -109387), (480449, -109383)), "na estrada vermelha não tem água")
g = rotas.grafo("Colorado_BlockOut")
viz_agua = sum(1 for u in range(len(g.pts)) for v, w in g.viz[u] if mf.cruza(g.pts[u], g.pts[v]))
confere(viz_agua > 0, "trechos do grafo que cruzam água ficam marcados (%d)" % viz_agua)
# passagem aprendida andando: atravessou o rio a pé = ponte/vau
c.estado = {"mapa": "Colorado_BlockOut", "pos": {"x": 476933.0, "y": -110659.0, "z": 0}, "ts": 1}
c.aprender_passagens()
c.estado = {"mapa": "Colorado_BlockOut", "pos": {"x": 479900.0, "y": -109500.0, "z": 0}, "ts": 2}
c.aprender_passagens()
confere(len((c.dados.get("passagens") or {}).get("Colorado_BlockOut") or []) > 0, "atravessar o rio andando vira passagem")
confere(not mf.cruza((476933, -110659), (479900, -109500)), "com a passagem, aquele trecho não conta mais como água")
c.estado = {"mapa": "Colorado_BlockOut", "pos": {"x": 300000.0, "y": -110659.0, "z": 0}, "ts": 3}
antes = len(c.dados["passagens"]["Colorado_BlockOut"])
c.aprender_passagens()
confere(len(c.dados["passagens"]["Colorado_BlockOut"]) == antes, "viagem rápida (pulo grande) não vira passagem")
confere(c.marcar_passagem(478500, -110000)["ok"] in (True, False), "marcar passagem no mapa responde")
c.dados["passagens"] = {}
c.carregar_passagens()
c.estado = {"mapa": "Colorado_BlockOut", "pos": {"x": 466129.0, "y": -29151.0, "z": -54563.0}}

# --- modo rota: pino do jogo vira parada, sem repetir; app acrescenta; limite e ordem
confere(c.acao_rota({"acao": "add", "x": 1, "y": 1})["ok"] is False, "sem modo rota não acrescenta parada")
c.estado["pino_jogo"] = {"x": 470000.0, "y": -30000.0, "z": 0}
r = c.acao_rota({"acao": "add", "x": 480000, "y": -40000, "ligar": True})
confere(r["ok"] and c.modo_rota() and len(c.paradas()) == 2 and c.paradas()[0]["origem"] == "jogo",
        "\"Somar como parada\" sem o modo ligado: liga, o pino vira a 1 e o clique a 2")
c.acao_rota({"acao": "limpar"})
c.acao_rota({"acao": "modo", "ligar": False})
c.estado["pino_jogo"] = {"x": 470000.0, "y": -30000.0, "z": 0}
r = c.acao_rota({"acao": "modo", "ligar": True})
confere(r["ok"] and len(c.paradas()) == 1, "ligar o modo rota com pino já marcado: vira a parada 1")
c.vigiar_paradas()
confere(len(c.paradas()) == 1, "o mesmo pino não entra duas vezes")
c.estado["pino_jogo"] = {"x": 480000.0, "y": -40000.0, "z": 0}
c.vigiar_paradas()
confere(len(c.paradas()) == 2 and c.paradas()[1]["origem"] == "jogo", "pino novo no jogo vira a parada 2")
r = c.acao_rota({"acao": "add", "x": 490000, "y": -50000})
confere(r["ok"] and r["n"] == 3, "parada pelo mapa do app vira a 3")
confere(c.acao_rota({"acao": "add", "x": 490100, "y": -50000})["ok"] is False, "parada a 1 m de outra é recusada")
p3 = c.paradas()[2]["id"]
c.acao_rota({"acao": "subir", "id": p3})
confere([p["n"] for p in c.paradas()] == [1, 2, 3] and c.paradas()[1]["id"] == p3, "subir troca a ordem e renumera")
for i in range(10):
    c.acao_rota({"acao": "add", "x": 300000 + i * 10000, "y": 0})
confere(len(c.paradas()) == autoandar.MAX_PARADAS, "no máximo 9 paradas")
c.acao_rota({"acao": "limpar"})
confere(c.paradas() == [], "limpar tira todas")

# --- andar automático: grava rota_auto.txt e manda o comando
c.acao_rota({"acao": "add", "x": 470000, "y": -30000})
c.acao_rota({"acao": "add", "x": 480000, "y": -40000})
r = c.iniciar_autoandar()
confere(r["ok"] and c.comandos[-1] == "autoandar iniciar", "começar manda 'autoandar iniciar'")
with open(os.path.join(pasta, "rota_auto.txt"), encoding="utf-8") as f:
    linhas = f.read().splitlines()
confere(linhas[0].startswith("#rota ") and linhas[0].endswith(" Colorado_BlockOut") and len(linhas) > 3, "rota_auto.txt com cabeçalho e pontos")
tr = c.tempo_rota()
confere(tr and tr["m"] > 0 and tr["andando_s"] > tr["correndo_s"] > 0 and tr["paradas"] == 2, "tempo andando e correndo pela rota (%s)" % tr)
x, y = map(float, linhas[-1].split("\t"))
confere(abs(x - 480000) < 1 and abs(y + 40000) < 1, "o último ponto é a última parada")

# --- bicho médio/grande perto para; pequeno não; quem estava perto no começo é ignorado
c.autoandar["ativo"] = True
with open(os.path.join(pasta, "animais.json"), "w") as f:
    json.dump({"animais": [{"id": 1, "especie": "Animals.Types.Rabbit.Cottontail", "x": 466200.0, "y": -29151.0},
                           {"id": 2, "especie": "Animals.Types.Deer.MountainMule", "x": 480129.0, "y": -29151.0}]}, f)
c.cuidar_autoandar()
confere(not any("parar" in l for l in c.comandos), "coelho perto e veado a 140 m: não para")
with open(os.path.join(pasta, "animais.json"), "w") as f:
    json.dump({"animais": [{"id": 1, "especie": "Animals.Types.Rabbit.Cottontail", "x": 466200.0, "y": -29151.0},
                           {"id": 3, "especie": "Animals.Types.Elk.Rocky", "x": 470000.0, "y": -29151.0}]}, f)
c.autoandar["animais_em"] = 0
c.cuidar_autoandar()
confere(c.comandos[-1] == "autoandar parar animal", "uapiti novo a 39 m para o andar")
c.evento_autoandar({"tipo": "autoandar", "estado": "fim", "motivo": "animal", "rota": c.autoandar["rota"], "andou_m": 300})
confere(c.autoandar is None and c.desenhados and c.desenhados[-1]["titulo"] == "Bicho por perto", "fim por bicho: card no jogo")

# --- parada alcançada sai da lista; chegou limpa
c.iniciar_autoandar()
c.autoandar["ativo"] = True
c.estado["pos"] = {"x": 470500.0, "y": -30000.0, "z": 0}
c.autoandar["animais_em"] = time.time()
c.cuidar_autoandar()
confere(len(c.paradas()) == 1, "passou pela parada 1: ela sai da lista")
c.evento_autoandar({"estado": "fim", "motivo": "chegou", "rota": c.autoandar["rota"], "andou_m": 1500})
confere(c.paradas() == [] and c.desenhados[-1]["titulo"] == "Chegou", "chegou: paradas limpas e card")
c.evento_autoandar({"estado": "fim", "motivo": "voce", "andou_m": 10})
confere("você assumiu" in c.aviso_tecla["texto"], "S/W: só aviso de texto")

# --- sem destino
c.acao_rota({"acao": "modo", "ligar": False})
c.estado.pop("pino_jogo", None)
confere(c.iniciar_autoandar()["ok"] is False, "sem pino nem paradas: não começa")

# --- com o app de verdade (Companion), numa pasta temporária: tecla F6, eventos do mod, mapa do jogo e /api
import shutil  # noqa: E402
RAIZ = os.path.dirname(AQUI)
tmp = tempfile.mkdtemp(prefix="teste_autoandar_")
app = os.path.join(tmp, "app")
shutil.copytree(os.path.join(RAIZ, "bridge"), app, ignore=shutil.ignore_patterns("__pycache__", "voz", "*.json"))
for nome in os.listdir(os.path.join(RAIZ, "bridge")):
    if nome.endswith(".json") and nome not in ("config.json", "dados_hs3.json", "censo_hs3.json"):
        shutil.copy2(os.path.join(RAIZ, "bridge", nome), os.path.join(app, nome))
mod = os.path.join(tmp, "mod")
os.makedirs(mod)
with open(os.path.join(app, "config.json"), "w", encoding="utf-8") as f:
    json.dump({"pasta_mod": mod, "abrir_navegador": False}, f)
with open(os.path.join(mod, "mapa_Colorado_BlockOut.json"), "w", encoding="utf-8") as f:
    json.dump({"nivel": "Colorado_BlockOut", "pixels": 8192, "tamanho_mundo": 1224200.0}, f)
with open(os.path.join(mod, "state.json"), "w", encoding="utf-8") as f:
    json.dump({"ok": True, "mapa": "Colorado_BlockOut", "mapa_caminho": "/HS3DefaultMaps/Maps/Colorado/Colorado_BlockOut",
               "pos": {"x": 466129.0, "y": -29151.0, "z": -54563.0}, "yaw": 0, "hora": 10.0, "slot": "SAVESLOT_9",
               "pino_jogo": {"x": 400495.0, "y": -431741.0, "z": -55126.0}}, f)
sys.path.insert(0, app)
os.chdir(app)
try:
    import companion  # noqa: E402
    k = companion.Companion()
    k.avisar = lambda *a, **kw: None
    enviados = []
    k.enviar_comando = lambda linhas: enviados.extend(linhas) or True
    k.ler_estado()
    snap = k.snapshot()
    t = (snap.get("rota_auto") or {}).get("tempo")
    confere(t and t["m"] > 4000 and t["andando_s"] > t["correndo_s"], "snapshot traz o tempo até o pino pela rota (%s)" % t)
    with open(os.path.join(mod, "events.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"tipo": "tecla", "tecla": "andar", "seq": 1, "ts": time.time()}) + "\n")
    k.ciclo()
    confere("autoandar iniciar" in enviados and os.path.exists(os.path.join(mod, "rota_auto.txt")), "F6 no jogo começa o andar automático")
    rid = k.autoandar["rota"]
    with open(os.path.join(mod, "events.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"tipo": "autoandar", "estado": "inicio", "rota": rid, "seq": 2, "ts": time.time()}) + "\n")
    k.ciclo()
    confere(k.snapshot()["rota_auto"]["andando"] is True, "evento de início: app mostra andando")
    with open(os.path.join(mod, "events.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"tipo": "autoandar", "estado": "fim", "motivo": "travou", "rota": rid, "andou_m": 80, "falta_m": 4000,
                            "seq": 3, "ts": time.time()}) + "\n")
    k.ciclo()
    confere(k.autoandar is None and "travou" in k.aviso_tecla["texto"], "evento de fim (travou): aviso e card")
    k.acao_rota({"acao": "modo", "ligar": True})
    k.acao_rota({"acao": "add", "x": 470000, "y": -30000})
    k.escrever_emboscada_jogo(forcar=True)
    with open(os.path.join(mod, "emboscada_jogo.txt"), encoding="utf-8") as f:
        emb = f.read()
    confere("\tparada1" in emb and "\tparada2" in emb and "Rota: parada 2" in emb, "paradas numeradas no mapa do jogo")
    r = k.rota_pino()
    confere(r.get("ok") and len(r.get("trechos") or []) == 2, "/api/rota com paradas devolve os trechos")
    # --- rota do andar automático aparece no GPS
    k.acao_rota({"acao": "limpar"})
    k.iniciar_autoandar([(470000.0, -30000.0)])
    r = k.rota_pino()
    confere(r.get("andando") and r.get("trechos"), "andando: /api/rota mostra a rota que ele está fazendo")
    k.autoandar = None
    # --- morro impossível (04/12): rota a pé pelo terreno fino (desvia da rocha do teste do usuário) e lugar onde travou
    t_morro = autoandar.trecho("Colorado_BlockOut", 1224200.0, (381068, -205328), (397207, -234618))
    reto_m = math.hypot(397207 - 381068, -234618 + 205328) / 100
    confere(t_morro["m"] > reto_m * 1.2, "rota a pé não sobe a rocha em linha reta (%s m, reta %.0f m)" % (t_morro["m"], reto_m))
    k.autoandar = {"rota": "y", "ativo": True, "pedido_em": time.time(), "patrulha": False}
    k.evento_autoandar({"estado": "fim", "motivo": "travou", "rota": "y", "x": 382032, "y": -207183})
    confere(k.dados["bloqueios"]["Colorado_BlockOut"][-1][:2] == [382032, -207183], "travou: o lugar fica guardado como bloqueio")
    confere(k._extra_terreno()(382032, -207183) >= 300, "bloqueio pesa na rota a pé")
    # --- voltar ao último local (04/12: o pedido caiu enquanto o jogo abria; agora confere e repete)
    k.cfg["voltar_ao_ultimo_local"] = True
    longe = {"x": -111123.0, "y": -346002.0, "z": -19032.0}
    k.dados["ultima_pos"]["Colorado_BlockOut"] = dict(longe, ts=time.time(), chao=True, solo=True)
    k.estava_em, k.teleporte, k._volta = None, None, None
    k.estado["pos"] = {"x": -221791.0, "y": -231501.0, "z": -33194.0}
    k.cuidar_posicao()
    k.teleporte = (k.teleporte[0], 0)
    enviados.clear()
    k.cuidar_posicao()
    k._volta["enviado"] -= 30
    k.cuidar_posicao()
    confere(len([l for l in enviados if l.startswith("teleport")]) == 2, "voltar ao último local: repete o pedido se não chegou")
    k.estado["pos"] = dict(longe)
    k._volta["enviado"] -= 30
    k.cuidar_posicao()
    confere(k._volta is None, "chegou: para de pedir")
    # --- patrulha: ponto de observação numa estrada
    cand = k._ponto_estrada((470000.0, -110000.0), (479708.0, -109387.0))
    confere(cand is not None and 250 <= math.hypot(cand[0] - 470000, cand[1] + 110000) / 100 <= 650,
            "patrulha: ponto de observação numa estrada a 250–650 m do bando (%s)" % (cand,))
    # --- patrulha de bandos
    k.acao_rota({"acao": "modo", "ligar": False})
    E = "Animals.Types.Deer.MountainMule"
    zonas = []
    for g, (cx, cy) in {111: (466129, -10000), 222: (566129, -29151), 333: (966129, -29151)}.items():
        for i, tipo in enumerate(("Eating", "Drinking", "Resting")):
            zonas.append({"grupo": g, "especie": E, "descoberta": False, "hash": g * 10 + i, "tipo": tipo, "x": cx + i * 2000, "y": cy})
    zonas.append({"grupo": 999, "especie": "Animals.Types.Rabbit.Cottontail", "descoberta": False, "hash": 9990, "tipo": "Eating",
                  "x": 467000, "y": -29151})
    with open(os.path.join(mod, "zonas_Colorado_BlockOut.json"), "w", encoding="utf-8") as f:
        json.dump(zonas, f)
    k._zonas_cache = None
    k.dados.setdefault("bando_zonas", {})["Colorado_BlockOut"] = {E + "|1": {"111": 3}}
    enviados.clear()
    k._reserva_desde = (k.nivel(), time.time() - 999)
    k._descobrir_em = 0
    k.cfg.pop("descobrir_zonas_jogo", None)
    k.descobrir_zonas_jogo()
    confere(not [l for l in enviados if l.startswith("descobrir ")],
            "05/12: marcar zonas no mapa do jogo vem desligado de fábrica (o jogo fechou nessa marcação)")
    k.cfg["descobrir_zonas_jogo"] = True
    k.autoandar = {"ativo": True, "pedido_em": time.time()}
    k.descobrir_zonas_jogo()
    confere(not [l for l in enviados if l.startswith("descobrir ")], "05/12: ligado, mas não marca com a patrulha andando")
    k.autoandar = None
    k.descobrir_zonas_jogo()
    cmd = [l for l in enviados if l.startswith("descobrir ")]
    confere(cmd and sorted(map(int, cmd[0].split()[1:])) == [1110, 1111, 1112],
            "zonas do bando aprendido (e só dele) vão para o mapa do jogo (%s)" % cmd)
    enviados.clear()
    k._descobrir_em = 0
    k.descobrir_zonas_jogo()
    confere(not [l for l in enviados if l.startswith("descobrir ")], "não repete o pedido logo em seguida")
    zm = k.zonas_mapa()
    confere(sum(1 for z in zm if z.get("aprendida")) == 3 and
            not any(z.get("aprendida") for z in zm if str(z.get("bando_jogo")) == "222"),
            "zonas do bando aprendido vão marcadas para o mapa do app")
    enviados.clear()
    r = k.acao_rota({"acao": "patrulha"})
    confere(r.get("ok") and r.get("faltam") == 2, "patrulha: faltam 2 (aprendido e coelho fora) (%s)" % r)
    k.cuidar_patrulha()
    confere(k.patrulha["estado"] == "andando" and "autoandar iniciar" in enviados and k.autoandar.get("patrulha"),
            "patrulha anda até o bando mais perto")
    with open(os.path.join(mod, "rota_auto.txt"), encoding="utf-8") as f:
        ult = f.read().splitlines()[-1].split("\t")
    dist_ult = math.hypot(float(ult[0]) - 568129, float(ult[1]) + 29151) / 100
    confere(300 < dist_ult < 420, "para a ~350 m do bando (%.0f m)" % dist_ult)
    # aprendido no caminho: troca de destino na hora
    votos_222 = k.dados["bando_zonas"]["Colorado_BlockOut"].get(E + "|2")
    k.dados["bando_zonas"]["Colorado_BlockOut"][E + "|2"] = {"222": 2}
    enviados.clear()
    k.cuidar_patrulha()
    confere(k.patrulha["estado"] == "planejar", "bando do destino aprendido no caminho: replaneja na hora")
    k.cuidar_patrulha()
    confere(k.patrulha["estado"] in ("andando", "viajando") and "autoandar iniciar" in enviados, "e já vai para o próximo bando")
    if votos_222 is None:
        k.dados["bando_zonas"]["Colorado_BlockOut"].pop(E + "|2", None)
    else:
        k.dados["bando_zonas"]["Colorado_BlockOut"][E + "|2"] = votos_222
    k.patrulha.update(estado="planejar", recentes={})
    k.cuidar_patrulha()
    k.evento_autoandar({"estado": "fim", "motivo": "chegou", "rota": k.autoandar["rota"]})
    confere(k.patrulha["estado"] == "esperando", "chegou: espera olhando")
    k.dados["bando_zonas"]["Colorado_BlockOut"][E + "|2"] = {"222": 2}
    k.estado["pos"] = {"x": 532000.0, "y": -29151.0, "z": 0}
    k.cuidar_patrulha()
    confere(k.patrulha["aprendeu"] >= 1 and k.patrulha["faltam"] == 1, "aprendeu o bando enquanto esperava")
    k.cuidar_patrulha()
    confere(k.patrulha["estado"] in ("andando", "viajando") and k.patrulha["alvo_nome"], "segue para o próximo bando")
    k.patrulha["estado"], k.patrulha["espera_ini"], k.patrulha["alvos"] = "esperando", time.time() - 999, ["333"]
    k.cuidar_patrulha()
    confere(k._visitas().get("333") == 1, "bando que não apareceu em 3 min conta uma visita")
    k.patrulha["estado"] = "planejar"
    k.cuidar_patrulha()
    confere(k.patrulha is None or k.patrulha.get("alvos") != ["333"],
            "bando olhado agora há pouco não vira alvo de novo em seguida (%s)" % (k.patrulha or {}).get("alvos"))
    if k.patrulha is None:
        k.acao_rota({"acao": "patrulha"})
    k.autoandar = {"rota": "x", "patrulha": True, "ativo": True, "pedido_em": time.time()}
    k.evento_autoandar({"estado": "fim", "motivo": "voce", "rota": "x"})
    confere(k.patrulha is None, "S no jogo para a patrulha")
except Exception:
    import traceback
    traceback.print_exc()
    confere(False, "app de verdade sem erro")
finally:
    os.chdir(RAIZ)
    shutil.rmtree(tmp, ignore_errors=True)

print()
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
