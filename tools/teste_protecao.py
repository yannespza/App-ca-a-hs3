"""Testes da proteção contra anti-trapaça (bridge/protecao.py), sem o jogo. uso: python tools/teste_protecao.py"""
import io
import json
import os
import shutil
import sys
import tempfile
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import companion  # noqa: E402
import instalador  # noqa: E402
import memoria  # noqa: E402
import protecao  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


tmp = tempfile.mkdtemp(prefix="teste_protecao_")
companion.CONFIG_PATH = os.path.join(tmp, "config.json")
COMUM = os.path.join(tmp, "steamapps", "common")
RAIZ = os.path.join(COMUM, "HS3")
W = os.path.join(RAIZ, "HS3", "Binaries", "Win64")


def criar(*partes, texto="x"):
    c = os.path.join(*partes)
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "w", encoding="utf-8") as f:
        f.write(texto)
    return c


def nomes():
    return [a["nome"] for a in protecao.procurar(W)]


# o jogo como ele é hoje, com o mod instalado; o vizinho na biblioteca da Steam tem anti-trapaça
criar(W, instalador.EXE_JOGO)
for p in ("D3D12", "DML"):
    criar(W, p, "D3D12Core.dll")
criar(RAIZ, "HS3.exe")
criar(RAIZ, "Engine", "Binaries", "ThirdParty", "NVIDIA", "nvngx_dlss.dll")
criar(RAIZ, "Engine", "Extras", "Redist", "en-us", "UEPrereqSetup_x64.exe")
criar(RAIZ, "HS3", "Content", "Paks", "HS3-Windows.pak")
criar(RAIZ, "HS3", "Content", "AntiCheat", "nada.uasset")
criar(COMUM, "OutroJogo", "EasyAntiCheat", "EasyAntiCheat_EOS_Setup.exe")
instalador.instalar(W)
DLL = os.path.join(W, "dwmapi.dll")
confere(os.path.isfile(DLL) and nomes() == [], "jogo de hoje com o mod: nada achado (nem no jogo vizinho, nem nos pacotes)")

# cada anti-trapaça, no lugar em que costuma ficar
for esperado, partes in (
        ("Easy Anti-Cheat", (RAIZ, "EasyAntiCheat", "Settings.json")), ("Easy Anti-Cheat", (RAIZ, "start_protected_game.exe")),
        ("Easy Anti-Cheat", (W, "EasyAntiCheat_EOS", "a.dll")), ("BattlEye", (W, "BattlEye", "BEService_x64.exe")),
        ("BattlEye", (W, "HS3-Win64-Shipping_BE.exe")), ("BattlEye", (W, "BEClient_x64.dll")),
        ("EA AntiCheat", (RAIZ, "EAAntiCheat.GameServiceLauncher.exe")), ("nProtect GameGuard", (W, "GameGuard", "x.des")),
        ("XIGNCODE3", (W, "XIGNCODE", "x3.xem")), ("PunkBuster", (RAIZ, "pbsvc.exe")),
        ("Anti-Cheat Expert", (W, "AntiCheatExpert", "ACE-Base64.dll")), ("um anti-trapaça", (W, "NaconAntiCheat.dll"))):
    criar(*partes)
    achou = nomes()
    alvo = os.path.join(partes[0], partes[1])
    (shutil.rmtree if os.path.isdir(alvo) else os.remove)(alvo)
    confere(achou == [esperado], f"acha {partes[1]}: {achou}")
confere(nomes() == [], "sem eles, volta a não achar nada")
for n in ("steam_api64.dll", "EOSSDK-Win64-Shipping.dll", "beach.dll", "maybe.exe", "acessorios.dll", "tbbmalloc.dll", "UnrealCEFSubProcess.exe",
          "CrashReportClient.exe", "OpenImageDenoise.dll", "sl.interposer.dll", "D3D12Core.dll", "replace-core.dll"):
    confere(protecao.nome_conhecido(n) is None, f"arquivo comum não dá alarme: {n}")

# loja da Steam
ID = str(protecao.APPID)
HOJE = {ID: {"success": True, "data": {"categories": [{"id": 2, "description": "Single-player"}, {"id": 22, "description": "x"}]}}}
COM_VAC = {ID: {"success": True, "data": {"categories": [{"id": 1, "description": "Multi-player"}, {"id": 8, "description": "VAC"}]}}}
confere(protecao.vac_na_loja(HOJE) is False and protecao.vac_na_loja(COM_VAC) is True, "loja: sem VAC hoje, com VAC se aparecer")
confere(all(protecao.vac_na_loja(x) is None for x in ({}, None, [], {ID: {"success": False}}, {ID: {"success": True, "data": []}})),
        "loja: resposta estranha não vale como resposta")


def sem_internet(*_a, **_k):
    raise OSError("sem rede")


confere(protecao.perguntar_loja(abrir=sem_internet) is None, "loja: sem internet, não decide nada")
confere(protecao.perguntar_loja(abrir=lambda *a, **k: io.BytesIO(json.dumps(COM_VAC).encode())) is True, "loja: lê a resposta")


class App(companion.Companion):
    def __init__(self):
        self.cfg = {"pasta_mod": os.path.join(W, "ue4ss", "Mods", "HS3Discovery"), "protecao": {}, "mod_desligado": False}
        self.lock = threading.RLock()
        self.estado_lido_em = 0


app = App()
app.conferir_protecao()
confere(not app.protecao_ativa() and os.path.isfile(DLL) and not app.cfg["mod_desligado"] and not memoria.BLOQUEADO
        and not os.path.exists(companion.CONFIG_PATH), "jogo de hoje: nada muda, nem a configuração é gravada")

# a atualização trouxe um anti-trapaça
criar(RAIZ, "EasyAntiCheat", "EasyAntiCheat_EOS_Setup.exe")
app.conferir_protecao()
desde = app.cfg["protecao"]["desde"]
confere(app.protecao_ativa() and not os.path.exists(DLL) and os.path.isfile(DLL + ".desligado") and app.cfg["mod_desligado"] is True,
        "achou: o mod sai do caminho e fica marcado como desligado")
with open(companion.CONFIG_PATH, encoding="utf-8") as f:
    confere(json.load(f)["protecao"]["achados"][0]["nome"] == "Easy Anti-Cheat", "achou: fica gravado para a próxima abertura")
confere(memoria.BLOQUEADO and memoria.trilhas_reserva() is None and memoria.lideres_perto({1: (0, 0)}) is None, "achou: a leitura da memória para")
try:
    memoria.Leitor()
    confere(False, "achou: ninguém abre o jogo para ler")
except RuntimeError as e:
    confere("anti-trapaça" in str(e), "achou: ninguém abre o jogo para ler")
i = app.protecao_info()
confere(i["ativa"] and i["nomes"] == "Easy Anti-Cheat" and not i["falta_desligar"] and i["desde"] == desde, "achou: a tela recebe o nome e a data")
r = app.ligar_mod(True)
confere(not r["ok"] and "Easy Anti-Cheat" in r["erro"] and not os.path.exists(DLL), "ligar de novo: recusado")
r = app.acao_instalacao({"acao": "instalar", "pasta": RAIZ})
confere(not r["ok"] and not os.path.exists(DLL), "instalar pela tela: recusado")
try:
    instalador.instalar(W)
    confere(False, "instalar por qualquer caminho: recusado")
except RuntimeError:
    confere(not os.path.exists(DLL), "instalar por qualquer caminho: recusado")
criar(DLL)
app.conferir_protecao()
confere(not os.path.exists(DLL) and app.cfg["protecao"]["desde"] == desde, "alguém pôs o arquivo de volta: sai de novo, sem repetir o aviso")

# o Windows não deixou (jogo aberto): avisa e tenta de novo
criar(DLL)
trocar = os.replace


def travado(a, b):
    if str(a).endswith("dwmapi.dll"):
        raise PermissionError("em uso")
    return trocar(a, b)


os.replace = travado
try:
    app.conferir_protecao()
    confere(app.protecao_info()["falta_desligar"] and memoria.BLOQUEADO, "jogo aberto segurando o arquivo: pede para fechar")
finally:
    os.replace = trocar
app.protecao_terminar()
confere(not app.protecao_info()["falta_desligar"] and app.cfg["mod_desligado"] and not os.path.exists(DLL), "jogo fechou: o mod sai sozinho")

# o anti-trapaça saiu
shutil.rmtree(os.path.join(RAIZ, "EasyAntiCheat"))
app.conferir_protecao()
confere(not app.protecao_ativa() and app.protecao_info()["saiu"] and not os.path.exists(DLL) and not memoria.BLOQUEADO,
        "saiu do jogo: o mod continua desligado até o jogador ligar")
r = app.ligar_mod(True)
confere(r["ok"] and os.path.isfile(DLL) and not app.protecao_info()["saiu"], "saiu do jogo: dá para ligar de novo")

# VAC pela loja
app.conferir_protecao(vac=True)
confere(app.protecao_nomes() == protecao.VAC and not os.path.exists(DLL), "VAC na loja: desliga também")
app.conferir_protecao()
confere(app.protecao_ativa(), "VAC: sem resposta nova da loja, vale a última")
confere(not app.acao_instalacao({"acao": "instalar", "pasta": RAIZ})["ok"], "VAC: instalar pela tela é recusado")
app.conferir_protecao(vac=False)
confere(not app.protecao_ativa(), "VAC saiu da loja: libera")

# uma leitura só: a linha da loja pergunta uma vez e termina, sem olhar a pasta se nada mudou
vezes = {"loja": 0, "pasta": 0}
_loja, _pasta = protecao.perguntar_loja, protecao.procurar


def loja_falsa(_c=None):
    vezes["loja"] += 1
    return vezes.get("resposta")


def pasta_contada(w):
    vezes["pasta"] += 1
    return _pasta(w)


protecao.perguntar_loja, protecao.procurar = loja_falsa, pasta_contada
for resposta in (False, None):
    vezes["resposta"] = resposta
    linha = app.iniciar_protecao()
    linha.join(5)
    confere(not linha.is_alive(), f"loja respondeu {resposta}: a linha termina (não fica repetindo)")
confere(vezes["loja"] == 2 and vezes["pasta"] == 0, "uma pergunta à loja por abertura, sem ler a pasta de novo")
vezes["resposta"] = True
app.iniciar_protecao().join(5)
confere(app.protecao_ativa(), "loja com VAC novo: a proteção entra")
app.conferir_protecao(vac=False)
protecao.perguntar_loja, protecao.procurar = _loja, _pasta

memoria.bloquear(False)
shutil.rmtree(tmp, ignore_errors=True)
print("FALHAS:", len(falhas))
sys.exit(1 if falhas else 0)
