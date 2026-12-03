"""Painel do Caçador HS3 - ponte entre o mod UE4SS do Hunting Simulator 3 e o app.

Lê state.json, events.jsonl e os outros arquivos gravados pelo mod, gera e confere os contratos,
paga recompensas escrevendo comandos em cmd.txt e serve o app (bridge/web) na rede da casa.
Só usa a biblioteca padrão do Python (+ certifi; Pillow só para o print do troféu no Windows).

Mapa deste arquivo (procure pelos títulos "# ---"):
  caminhos, catálogo, persistência, geometria, missões, atualização automática (Atualizador)
  Companion: instalação · arquivos do mod · processamento de eventos (marcado, peso, abate) · missões
             pinos · dicas do Earl · voltar ao último local · armário/loja/enciclopédia · contratos do jogo
             tempo real (estruturas, munição, alvejados) · card da semana · sessão · agenda
             barracas · setups da mochila · ciclo (o laço de 1 s)
  Handler: rotas HTTP (GET /api/..., POST /api/...)
Outros módulos: missoes.py (gerador e regras dos contratos), manejo.py (censo, plano, índice),
extras.py (loja, mochila, patente), mapa.py (pontos do mapa), instalador.py, imagens.py.
"""
import glob
import gzip
import hmac
import hashlib
import socket
import json
import random
import secrets
import re
import urllib.parse
import math
import os
import sys
import threading
import time
import uuid
import webbrowser
import shutil
import ssl
import subprocess
import tempfile
import urllib.request
import zipfile
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import extras
import imagens
import painel
import instalador
import missoes
import manejo
import mapa
import populacao
import rotas
import censo
import relatos
import compat


# ------------------------------------------------------------------ caminhos
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
    WEB_DIR = os.path.join(sys._MEIPASS, "web")  # type: ignore[attr-defined]
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    WEB_DIR = os.path.join(BASE_DIR, "web")

if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
    try:   # registro grande: guarda só o fim
        _p = os.path.join(BASE_DIR, "hs3companion.log")
        if os.path.getsize(_p) > 300_000:
            with open(_p, "rb") as _f:
                _f.seek(-100_000, 2)
                _fim = _f.read()
            with open(_p, "wb") as _f:
                _f.write(_fim[_fim.find(b"\n") + 1:])
    except OSError:
        pass
    _log = open(os.path.join(BASE_DIR, "hs3companion.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log


def _ler_versao():
    try:
        with open(os.path.join(os.path.dirname(WEB_DIR), "versao.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "dev"


VERSAO = _ler_versao()
REPO = "yannespza/App-ca-a-hs3"

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
# Cada save do jogo tem a sua carreira no app (contratos, abates, troféus, censo, barracas...), em carreiras\<save>.
# Estes caminhos apontam para a carreira em uso (usar_carreira troca); antes de saber o save, ficam na pasta do app.
CARREIRAS_DIR = os.path.join(BASE_DIR, "carreiras")
DADOS_PATH = os.path.join(BASE_DIR, "dados_hs3.json")
CENSO_PATH = os.path.join(BASE_DIR, "censo_hs3.json")   # histórico do censo: arquivo próprio, gravado só quando muda


def pasta_carreira(nome):
    return os.path.join(CARREIRAS_DIR, re.sub(r"[^\w.-]", "_", nome))


def usar_carreira(pasta):
    """Aponta os arquivos de dados para a pasta de uma carreira (cria se não existe)."""
    global DADOS_PATH, CENSO_PATH
    os.makedirs(pasta, exist_ok=True)
    DADOS_PATH = os.path.join(pasta, "dados_hs3.json")
    CENSO_PATH = os.path.join(pasta, "censo_hs3.json")
    Companion.PASTA_TROFEUS = os.path.join(pasta, "trofeus")


CENSO_SUJO = [False]

CONFIG_PADRAO = {
    "pasta_mod": "",          # achada sozinha (ou escolhida na tela Instalação do app)
    "porta": 8765,
    "abrir_navegador": True,
    "missoes_ativas": 4,
    "ofertas": 8,
    "voltar_ao_ultimo_local": True,
    "contratos_no_jogo": True,
    "limite_diario_creditos": 20000,
    "github_token": "",
    "celular": True,          # aceita o celular na mesma rede Wi-Fi (com PIN)
    "pin": "",                # criado sozinho na primeira vez
    "versao_config": 3,
    "card_no_jogo": True,     # ficha do app no lugar do card "Animal avistado" (ligada de fábrica desde 30/11)
    "cards_situacao": True,   # cards do app no lugar dos avisos de som dos animais e de indício descoberto (01/12)
    # 02/12 (ideia 90): cada tipo de card liga e desliga; desligado, o aviso normal do jogo aparece
    "card_tipo_som": True, "card_tipo_rastro": True, "card_tipo_zona": True, "card_aviso_correndo": True,
    "zonas_por_animal": True,  # 92: zonas do bando na ficha e no mapa
    "avisos_falados": True,    # 54: avisos falados (cada aparelho escolhe se fala, em Ajustes)
    "emboscada_no_jogo": True,  # 02/12: rota, ponto de espera e zona da tocaia no mapa do jogo (sem viagem rápida)
    "aviso_chegada_emboscada": True,  # 02/12: aviso falado quando o animal se aproxima ou chega à zona da tocaia
    "tocaia_troca_auto": True,        # 02/12: muda a tocaia sozinha para a zona onde o bando está (até 750 m)
    "relevo_jogo": True,              # 02/12: mede no jogo o relevo e a visão do ponto da tocaia (traços no chão, só leitura)
    "missao_tocaia_earl": True,       # 02/12: o Earl oferece missões de tocaia quando vê um alvo bom a até 750 m
    "mod_desligado": False,           # 02/12: UE4SS desligado em Ajustes (emergência depois de atualização do jogo)
    "card_alvo_missao": True,         # 02/12 (em teste): card no jogo com distância/lado/vento do alvo da missão
    "relatos_auto": True,     # erros técnicos vão sozinhos para quem cuida do app
    "barraca_fisica": True,   # barracas do app aparecem no jogo como barraca 3D de lona verde (01/12; Scripts\\barraca3d.lua)
}
CONFIG_OBSOLETAS = {"modelo", "modelo_ia", "gps_app", "gps_so_gps", "gps_fundo", "gps_zoom"}

# ------------------------------------------------------------------ catálogo
GRUPOS = [
    # (chave, nome em português, palavras que identificam no tag/classe)
    ("pato", "Pato / marreca", ["duck", "mallard", "pintail", "bufflehead", "teal", "wigeon", "canvasback"]),
    ("ganso", "Ganso", ["goose"]),
    ("peru", "Peru-selvagem", ["turkey"]),
    ("faisao", "Faisão / perdiz", ["pheasant", "chukar", "partridge", "grouse", "woodcock"]),
    ("codorna", "Codorna", ["quail"]),
    ("pomba", "Pomba", ["dove", "pigeon"]),
    ("antilope", "Antílope", ["antelope", "nilgai", "oryx"]),
    ("felino", "Felino", ["feline", "bobcat", "cougar", "puma", "lion", "lynx"]),
    ("roedor", "Cão-da-pradaria", ["prairiedog"]),
    ("cervo", "Veado", ["deer", "cervidae"]),
    ("alce", "Uapiti / Alce", ["elk", "moose", "wapiti"]),
    ("antilocapra", "Antilocapra", ["pronghorn"]),
    ("porco", "Javali / queixada", ["hog", "boar", "pig", "suidae", "javelina", "peccary"]),
    ("coiote", "Coiote", ["coyote", "raccoondog"]),
    ("lobo", "Lobo", ["wolf"]),
    ("raposa", "Raposa", ["fox", "marten"]),
    ("coelho", "Coelho / lebre", ["rabbit", "hare", "jackrabbit", "cottontail"]),
    ("urso", "Urso", ["bear"]),
    ("carneiro", "Carneiro / cabra", ["sheep", "bighorn", "goat", "ram", "aoudad", "mouflon"]),
    ("bisao", "Bisão", ["bison", "buffalo"]),
]

def grupo_de(texto):
    t = (texto or "").lower().replace("_", "")
    for chave, nome, palavras in GRUPOS:
        if any(p in t for p in palavras):
            return chave, nome
    return "outro", "Outro animal"


# Nomes em português do Brasil, iguais aos do próprio jogo (diário de campo). O app usa primeiro os
# títulos lidos do jogo (TITULOS_JOGO); esta tabela só vale enquanto os dados do jogo não foram lidos.
NOMES_PT = {
    "Antelope.Nilgai": "Nilgai", "Antelope.ScimitarOryx": "Órix-de-cimitarra", "Bear.Black": "Urso-negro",
    "Bear.Brown": "Urso-pardo", "Bird.Chukar": "Perdiz-chukar", "Bird.Dove.Mourning": "Pomba-chorona",
    "Bird.Duck.Black": "Pato-preto-americano", "Bird.Duck.Bufflehead": "Marreca-de-cabeça-bufa",
    "Bird.Duck.NorthernPintail": "Marreca-de-rabo-pintado-do-norte", "Bird.Duck.Mallard": "Pato-real",
    "Bird.Duck.Tufted": "Marreca-de-topete", "Bird.Goose.Canada": "Ganso-canadense-gigante",
    "Bird.Goose.Graylag": "Ganso-patola-cinzento", "Bird.Grouse.Black": "Galo-lira-preto",
    "Bird.MontezumaQuail": "Codorna-de-Montezuma", "Bird.Partridge.Gray": "Perdiz-cinzenta", "Bird.Pheasant": "Faisão-comum",
    "Bird.Quail": "Codorna-escamada", "Bird.Teal.GreenWinged": "Marreca-de-asa-verde",
    "Bird.Turkey.RioGrande": "Peru-selvagem do Rio Grande", "Bird.Woodcock": "Galinhola-eurasiana",
    "Bison.American": "Bisão das planícies", "Bison": "Bisão-europeu", "Boar": "Javali da Europa Central",
    "Canine.Coyote": "Coiote das planícies do Texas", "Deer.DesertMule": "Veado-mula do deserto",
    "Deer.MountainMule": "Veado-mula das Montanhas Rochosas", "Deer.Red": "Veado-vermelho", "Deer.Roe": "Corça-ocidental",
    "Deer.WhiteTail": "Veado-de-cauda-branca", "Elk": "Uapiti das Montanhas Rochosas",
    "Feline.Bobcat": "Lince-pardo", "Feline.Cougar": "Puma", "Feline.Lynx": "Lince-do-norte", "Fox.Red": "Raposa-vermelha",
    "Hare.Brown": "Lebre-comum", "Hare.JackRabbit": "Lebre-de-cauda-preta", "Marten": "Marta-do-pinheiro europeia",
    "Moose": "Alce", "Peccary.Collared": "Queixada-de-coleira", "Pig.Feral": "Javali selvagem",
    "PrairieDog.BlackTail": "Cão-da-pradaria-de-cauda-preta", "Pronghorn.American": "Antilocapra-americano",
    "Rabbit.CottonTail": "Coelho-de-cauda-de-algodão", "RaccoonDog": "Cão-guaxinim-comum",
    "Sheep.Aoudad": "Aoudad", "Sheep.Bighorn": "Carneiro-selvagem", "Sheep.Mouflon": "Muflão", "Wolf.Gray": "Lobo-cinzento",
}
TITULOS_JOGO = {}   # "Animals.Types.Deer.WhiteTail.Texas" -> "Veado-de-cauda-branca" (do diário do jogo, jogo_dados.json)


def nome_especie(tag):
    """Nome em português da espécie a partir da tag do jogo (Animals.Types.Deer.WhiteTail.Texas -> Veado-de-cauda-branca)."""
    if not tag:
        return None
    if tag in TITULOS_JOGO:
        return TITULOS_JOGO[tag]
    pref = [t for t in TITULOS_JOGO if t.startswith(tag + ".") or tag.startswith(t + ".")]
    if pref:
        return TITULOS_JOGO[sorted(pref, key=len)[0]]
    resto = tag.replace("Animals.Types.", "")
    for chave in sorted(NOMES_PT, key=len, reverse=True):
        if resto == chave or resto.startswith(chave + "."):
            return NOMES_PT[chave]

    def espacar(t):
        out = ""
        for i, c in enumerate(t):
            if i and c.isupper() and not t[i - 1].isupper():
                out += " "
            out += c
        return out

    partes = [p for p in tag.split(".")[2:] if p.lower() not in ("texas", "colorado", "a", "b")] or tag.split(".")[-1:]
    if len(partes) == 2:
        if partes[0].lower() in partes[1].lower():
            return espacar(partes[1])
        return f"{espacar(partes[1])} {espacar(partes[0])}"
    return espacar(partes[-1])


SEXO = {0: "Macho", 1: "Fêmea", 2: "Indefinido"}
NOME_ZONA_TIPO = {"Drinking": "bebida", "Eating": "alimentação", "Sleeping": "descanso", "Roaming": "circulação"}
AGENTES = (("NPC.Vendor.SportsShooter", "Atirador esportivo"), ("NPC.Vendor.Ranger", "Guarda-florestal"),
           ("NPC.Vendor.Butcher", "Açougueiro"), ("NPC.Vendor.DogHandler", "Adestrador de cães"))
ACOES = {0: "Descartado", 1: "Vendido (danificado)", 2: "Vendido", 3: "Taxidermia"}


# ------------------------------------------------------------------ persistência
def carregar_json(path, padrao):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def salvar_json(path, dados):
    if path == DADOS_PATH and isinstance(dados, dict):
        # o censo (fotos, eventos, último save) fica em censo_hs3.json: o arquivo principal é regravado
        # a cada animal marcado e ficaria ~1 MB maior; o do censo só muda quando o jogo salva
        cz = dados.get("censo")
        if CENSO_SUJO[0] or not cz:
            salvar_json(CENSO_PATH, cz or {})
            CENSO_SUJO[0] = False
        dados = {k: v for k, v in dados.items() if k != "censo"}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    if path == DADOS_PATH:
        copia_do_dia(path)
    os.replace(tmp, path)


def copia_do_dia(path):
    """Uma cópia por dia dos dados do app (pasta 'backup', guarda as 7 últimas)."""
    try:
        pasta = os.path.join(os.path.dirname(path), "backup")
        nome = os.path.join(pasta, time.strftime("dados_hs3_%Y-%m-%d.json"))
        if os.path.exists(nome) or not os.path.exists(path):
            return
        os.makedirs(pasta, exist_ok=True)
        shutil.copy2(path, nome)
        antigas = sorted(f for f in os.listdir(pasta) if f.startswith("dados_hs3_"))
        for f in antigas[:-7]:
            os.remove(os.path.join(pasta, f))
    except Exception as e:
        print("cópia do dia falhou:", e)


def carregar_config():
    cfg = dict(CONFIG_PADRAO)
    salvo = carregar_json(CONFIG_PATH, {})
    # guarda tudo o que foi salvo (ficha no jogo, fiscal, relatos, carreira...), menos opções que não existem mais.
    # (Antes só ficavam as chaves acima e as outras se perdiam ao abrir o app — corrigido em 30/11.)
    cfg.update({k: v for k, v in salvo.items() if k not in CONFIG_OBSOLETAS and "ollama" not in k.lower()})
    if salvo.get("versao_config", 1) < 3:
        # versões antigas gravaram 3 ofertas / 3 ativos: passa para os limites novos
        cfg["missoes_ativas"], cfg["ofertas"] = CONFIG_PADRAO["missoes_ativas"], CONFIG_PADRAO["ofertas"]
        cfg["versao_config"] = CONFIG_PADRAO["versao_config"]
    if not os.path.isfile(os.path.join(cfg.get("pasta_mod") or "", "Scripts", "main.lua")):
        # primeira vez (ou o jogo mudou de lugar): procura o jogo e usa o mod se já estiver instalado
        try:
            w = instalador.achar_jogo()
            sit = instalador.situacao(w)
            if sit.get("mod"):
                cfg["pasta_mod"] = sit["pasta_mod"]
        except Exception as e:
            print("procura do jogo falhou:", repr(e))
    if not re.fullmatch(r"\d{4,8}", str(cfg.get("pin") or "")):
        cfg["pin"] = f"{secrets.randbelow(10000):04d}"
    if cfg != {k: v for k, v in salvo.items()}:
        salvar_json(CONFIG_PATH, cfg)
    return cfg


def ips_locais():
    """Todos os endereços IPv4 de rede de casa deste PC (cabo, Wi-Fi; sem os virtuais conhecidos)."""
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith(("127.", "169.254.")):
                ips.append(ip)
    except Exception:
        pass
    casa = lambda ip: ip.startswith("192.168.") or ip.startswith("10.") or any(ip.startswith(f"172.{n}.") for n in range(16, 32))
    return sorted(ips, key=lambda ip: (not ip.startswith("192.168."), not casa(ip)))


def ip_local():
    """Endereço deste PC na rede de casa (o celular abre http://<ip>:<porta>)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))     # não envia nada: só descobre por qual placa sairia
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return None


PAGINA_PIN = """<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>HS3 Companion</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#121c19;color:#e3e8dc;font:16px system-ui,sans-serif}
form{display:grid;gap:14px;padding:28px;border-radius:16px;background:#1a2723;border:1px solid #30443c;width:min(320px,86vw);text-align:center}
h1{margin:0;font-size:22px}p{margin:0;color:#9fae9f;font-size:14px}input{font-size:28px;letter-spacing:8px;text-align:center;padding:10px;border-radius:10px;border:1px solid #43594f;background:#101916;color:#e3e8dc}
button{font-size:17px;font-weight:700;padding:12px;border:0;border-radius:10px;background:#ff6b1a;color:#1b0d04}.erro{color:#f0a27a}</style></head>
<body><form method="get" action="/"><h1>HS3 Companion</h1><p>Digite o PIN que aparece no app do PC (botão <b>Celular</b>), ou leia o QR code.</p>
__ERRO__<input name="pin" inputmode="numeric" autocomplete="one-time-code" maxlength="8" autofocus><button>Entrar</button></form></body></html>"""


# ------------------------------------------------------------------ geometria
def distancia_m(a, b):
    if not a or not b:
        return None
    dx, dy, dz = a["x"] - b["x"], a["y"] - b["y"], a.get("z", 0) - b.get("z", 0)
    return math.sqrt(dx * dx + dy * dy + dz * dz) / 100.0


def direcao(jogador, alvo, yaw):
    """Ângulo relativo (graus) do alvo em relação para onde o jogador olha. 0 = frente, 90 = direita."""
    if not jogador or not alvo or yaw is None:
        return None
    ang = math.degrees(math.atan2(alvo["y"] - jogador["y"], alvo["x"] - jogador["x"]))
    rel = (ang - yaw + 540) % 360 - 180
    return rel


# ------------------------------------------------------------------ missões


def nome_grupo(chave):
    return dict((g[0], g[1]) for g in GRUPOS).get(chave, chave)


ARMA_TIPOS = {}   # "ID_Browning_XBolt_EV" -> "rifle" | "espingarda" | "arco" | "curta_arma" (preenchido com jogo_dados.json)


def arma_tipo_de(arma):
    return ARMA_TIPOS.get((arma or "").split(":")[-1])


def dentro(pos, local, raio_m=60):
    d = distancia_m(pos, local)
    return d is not None and d <= raio_m


def avaliar_missoes(dados, evento, reserva=None):
    """Atualiza o progresso das missões ativas com um evento (abate confirmado, marcação ou posição).
    Cada contrato vale só na reserva onde foi oferecido."""
    concluidas = []
    for m in dados["missoes"]:
        if m["status"] != "ativa" or evento.get("ts", 0) < max(m.get("aceita_em", m["criada"]), m.get("etapa_desde", 0)) - 2:
            continue
        if m.get("reserva") and reserva and m["reserva"] != reserva:
            continue
        t = m["tipo"]
        if t == "combo":
            ev = dict(evento)
            if not missoes.conta(m, ev, dentro, arma_tipo_de):
                continue
            chave = f"{ev['tipo']}:{ev.get('id')}"
            if chave in m["contados"]:
                continue
            m["contados"].append(chave)
            m["progresso"] = len(m["contados"])
            if m["progresso"] >= m["meta"]:
                if missoes.proxima_etapa(m):       # campanha: começa a etapa seguinte
                    continue
                m["status"] = "concluida"
                m["concluida_em"] = time.time()
                concluidas.append(m)
            continue
        chave = f"{evento['tipo']}:{evento.get('id')}"
        if chave in m["contados"]:
            continue
        conta = False
        if evento["tipo"] == "abate_confirmado":
            if t == "abater_qualquer":
                conta = True
            elif t == "abater_grupo":
                conta = evento.get("grupo") == m["grupo"]
            elif t == "distancia":
                d = evento.get("distancia_m") or 0
                conta = d >= m.get("dist_min", m.get("distancia", 0))   # só distância mínima
            elif t in ("calibre", "atrair", "nao_detectado") and (not m.get("grupo") or evento.get("grupo") == m["grupo"]):
                if t == "calibre":
                    conta = evento.get("calibre_compativel") is True
                elif t == "atrair":
                    conta = evento.get("atraido") is True
                else:
                    conta = missoes.nao_percebeu(evento.get("estado_animal"))
            elif t == "genetica":
                conta = (evento.get("genetica") or 0) >= m["genetica"]
            elif t == "sem_torre":
                conta = evento.get("torre") is False
        elif evento["tipo"] == "marcado" and t == "marcar":
            conta = True
        elif evento["tipo"] == "posicao" and t == "visitar":
            conta = dentro(evento.get("pos"), m.get("local"))
        if conta:
            m["contados"].append(chave)
            m["progresso"] = len(m["contados"])
            if m["progresso"] >= m["meta"]:
                m["status"] = "concluida"
                m["concluida_em"] = time.time()
                concluidas.append(m)
    return concluidas


# ------------------------------------------------------------------ atualização automática
def _versao_tupla(v):
    try:
        return tuple(int(x) for x in v.lstrip("v").split("."))
    except Exception:
        return (0,)


def _contexto_ssl():
    """Certificados: os do Windows + o pacote certifi embutido no programa.
    No Windows, o Python só enxerga os certificados-raiz que já foram baixados pelo sistema;
    o navegador baixa os que faltam na hora, o Python não. Por isso juntamos os dois."""
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


CTX_SSL = _contexto_ssl()


def _curl_windows(url, destino=None, headers=None, so_cabecalho=False):
    """Plano C: o curl.exe que vem no Windows 10/11 usa a verificação do próprio Windows."""
    curl = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
    if not os.path.isfile(curl):
        raise RuntimeError("curl.exe não encontrado")
    cmd = [curl, "-sS", "--max-time", "120"]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    if so_cabecalho:
        cmd += ["-I"]
    else:
        cmd += ["-L", "--fail"]
    if destino:
        cmd += ["-o", destino]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError("curl: " + r.stderr.decode("utf-8", "ignore").strip()[:200])
    return r.stdout


class Atualizador:
    def __init__(self, cfg):
        self.cfg = cfg
        self.ultima = None          # dados da última release
        self.erro = None
        self.estado = "parado"      # parado | verificando | baixando | reiniciando | erro

    def _req(self, url, accept="application/vnd.github+json"):
        h = {"Accept": accept, "User-Agent": "HS3Companion"}
        if self.cfg.get("github_token"):
            h["Authorization"] = "Bearer " + self.cfg["github_token"]
        return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60, context=CTX_SSL)

    def _ultima_pelo_site(self):
        """Plano B sem a API: github.com/<repo>/releases/latest redireciona para a tag mais nova."""
        class SemRedirecionar(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        abridor = urllib.request.build_opener(SemRedirecionar, urllib.request.HTTPSHandler(context=CTX_SSL))
        try:
            abridor.open(urllib.request.Request(f"https://github.com/{REPO}/releases/latest",
                                                headers={"User-Agent": "HS3Companion"}), timeout=30)
        except urllib.error.HTTPError as e:
            destino = e.headers.get("Location", "")
            tag = destino.rstrip("/").rsplit("/", 1)[-1]
            if tag.startswith("v"):
                url = f"https://github.com/{REPO}/releases/download/{tag}/HS3Companion.zip"
                return {"versao": tag.lstrip("v"), "asset_api": url, "asset_url": url, "notas": ""}
            raise
        raise RuntimeError("resposta inesperada do GitHub")

    def _ultima_pelo_curl(self):
        cab = _curl_windows(f"https://github.com/{REPO}/releases/latest", headers={"User-Agent": "HS3Companion"},
                            so_cabecalho=True).decode("utf-8", "ignore")
        m = re.search(r"(?im)^location:\s*(\S+)", cab)
        tag = m.group(1).rstrip("/").rsplit("/", 1)[-1] if m else ""
        if not tag.startswith("v"):
            raise RuntimeError("resposta inesperada do GitHub (curl)")
        url = f"https://github.com/{REPO}/releases/download/{tag}/HS3Companion.zip"
        return {"versao": tag.lstrip("v"), "asset_api": url, "asset_url": url, "notas": "", "via_curl": True}

    def verificar(self):
        self.estado = "verificando"
        self.erro = None
        try:
            with self._req(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
                rel = json.load(r)
            asset = next(a for a in rel["assets"] if a["name"].endswith(".zip"))
            self.ultima = {"versao": rel["tag_name"].lstrip("v"), "asset_api": asset["url"],
                           "asset_url": asset["browser_download_url"], "notas": rel.get("body", "")}
        except Exception as e1:
            try:
                self.ultima = self._ultima_pelo_site()
            except Exception as e2:
                try:
                    self.ultima = self._ultima_pelo_curl()
                except Exception as e3:
                    motivo = getattr(e2, "reason", None) or getattr(e1, "reason", None) or e3
                    self.erro = f"Sem conexão com o GitHub: {motivo}"
                    print("atualização:", repr(e1), repr(e2), repr(e3))
        self.estado = "parado" if not self.erro else "erro"

    def disponivel(self):
        return bool(self.ultima) and VERSAO != "dev" and _versao_tupla(self.ultima["versao"]) > _versao_tupla(VERSAO)

    def info(self):
        return {"atual": VERSAO, "nova": self.ultima and self.ultima["versao"], "disponivel": self.disponivel(),
                "estado": self.estado, "erro": self.erro}

    def atualizar(self):
        if not self.ultima:
            self.verificar()
        if not self.ultima:
            return False
        threading.Thread(target=self._aplicar, daemon=True).start()
        return True

    def _aplicar(self):
        try:
            self.estado = "baixando"
            tmp = tempfile.mkdtemp(prefix="hs3upd_")
            zip_path = os.path.join(tmp, "pacote.zip")
            url = self.ultima["asset_api"] if self.cfg.get("github_token") else self.ultima["asset_url"]
            try:
                with self._req(url, accept="application/octet-stream") as r, open(zip_path, "wb") as f:
                    shutil.copyfileobj(r, f)
            except Exception as e:
                print("download pelo Python falhou, tentando curl do Windows:", repr(e))
                _curl_windows(self.ultima["asset_url"], destino=zip_path, headers={"User-Agent": "HS3Companion"})
            pasta = os.path.join(tmp, "pacote")
            with zipfile.ZipFile(zip_path) as z:
                z.extractall(pasta)

            # 1) mod: copia para a pasta do jogo (vale na próxima vez que o jogo abrir)
            mod_novo = os.path.join(pasta, "HS3Discovery")
            if os.path.isdir(mod_novo) and os.path.isdir(self.cfg["pasta_mod"]):
                for raiz, _, arquivos in os.walk(mod_novo):
                    destino = os.path.join(self.cfg["pasta_mod"], os.path.relpath(raiz, mod_novo))
                    os.makedirs(destino, exist_ok=True)
                    for a in arquivos:
                        shutil.copy2(os.path.join(raiz, a), os.path.join(destino, a))

            # 2) programa: o Windows deixa renomear um .exe em uso; troca e abre a versão nova
            if not getattr(sys, "frozen", False):
                self.estado = "parado"
                return
            exe_atual = sys.executable
            exe_novo = os.path.join(pasta, "HS3Companion.exe")
            for extra in ("LEIA-ME.txt",):
                if os.path.exists(os.path.join(pasta, extra)):
                    shutil.copy2(os.path.join(pasta, extra), os.path.join(BASE_DIR, extra))
            antigo = exe_atual + ".old"
            if os.path.exists(antigo):
                try:
                    os.remove(antigo)
                except OSError:
                    antigo = exe_atual + f".{int(time.time())}.old"
            os.replace(exe_atual, antigo)
            try:
                shutil.copy2(exe_novo, exe_atual)
            except Exception:
                os.replace(antigo, exe_atual)  # desfaz se não conseguiu copiar
                raise
            self.estado = "reiniciando"
            time.sleep(1.5)  # deixa o app receber o estado "reiniciando"
            iniciar_nova_instancia(exe_atual, ["--sem-navegador", "--aguardar-porta"])
            os._exit(0)
        except Exception as e:
            self.erro = f"Falha ao atualizar: {e}"
            self.estado = "erro"

    def loop(self):
        while True:
            self.verificar()
            time.sleep(1800)


def morte_natural(ab):
    """Animal recolhido sem tiro seu: o jogo manda zero tiros, sem arma e sem ponto de origem do tiro
    (e o tempo até a morte vira um número sem sentido, contado do ano 1)."""
    sem_arma = str(ab.get("arma") or "None") in ("None", "")
    return (ab.get("tiros") or 0) == 0 and sem_arma and not ab.get("orgaos")


# ------------------------------------------------------------------ núcleo
class Companion:
    def __init__(self):
        self.cfg = carregar_config()
        self.lock = threading.Lock()
        self.estado = {}
        self.estado_lido_em = 0
        atual = self.cfg.get("carreira_atual")
        if atual:
            info = (self.cfg.get("carreiras") or {}).get(atual)
            usar_carreira(pasta_carreira(info["pasta"] if info else atual))   # sem registro: versão anterior (pasta = slot)
        self.dados = self._abrir_dados()
        self.gerando = False
        self._pois_cache = (None, 0, [])
        self._nevoa_cache = (None, 0, b"")
        self.salvar_pendente = False
        self.cache = extras.Cache()
        self.estava_em = None            # reserva em que o jogador estava no ciclo anterior
        self.teleporte = None            # (destino, hora) aguardando
        self.aviso_teleporte = None

    def _abrir_dados(self):
        """Lê a carreira em uso (DADOS_PATH/CENSO_PATH) e completa o que faltar."""
        d = carregar_json(DADOS_PATH, {})
        if "censo" in d:              # versão anterior guardava o censo aqui: passa para o arquivo próprio
            CENSO_SUJO[0] = True
        else:
            d["censo"] = carregar_json(CENSO_PATH, {})
        self._completar_dados(d)
        # missões da versão antiga continuam valendo como ativas
        for m in d["missoes"]:
            if m.get("status") == "concluida" and (m.get("pago") or {}).get("creditos"):
                m["status"] = "paga"
            m.setdefault("aceita_em", m.get("criada", 0))
            m.setdefault("fala", "")
        return d

    @staticmethod
    def _completar_dados(d):
        for chave, padrao in (("missoes", []), ("abates", []), ("marcados", {}), ("grupos_vistos", []),
                              ("eventos_offset", 0), ("pagamentos_dia", {}), ("recompensas", []),
                              ("chat", []), ("pino_app", None), ("posicoes", {}), ("ultima_pos", {}),
                              ("especies_vistas", {}), ("compras", []),
                              ("dia_jogo", 0), ("avistamentos", [])):
            d.setdefault(chave, padrao)

    # --- instalação e jogo novo
    def info_instalacao(self, pasta=None):
        w = instalador.win64_de(pasta) if pasta else instalador.win64_de(self.cfg.get("pasta_mod"))
        achado = None
        if not w:
            achado = w = instalador.achar_jogo()
        sit = instalador.situacao(w)
        sit["achado_sozinho"] = bool(achado)
        sit["atualizado"] = bool(sit.get("mod")) and instalador.arquivos_mod_iguais(w)
        sit["em_uso"] = bool(sit.get("pasta_mod")) and os.path.normcase(sit["pasta_mod"]) == os.path.normcase(self.cfg.get("pasta_mod") or "")
        sit["pronto"] = bool(sit.get("mod")) and sit["em_uso"]
        sit["jogo_aberto"] = self.conectado()
        return sit

    def acao_instalacao(self, corpo):
        acao = corpo.get("acao")
        if acao == "procurar":
            p = instalador.escolher_pasta()
            if not p:
                return {"ok": False, "erro": "Nenhuma pasta escolhida."}
            if not instalador.win64_de(p):
                return {"ok": False, "erro": f"Não achei o jogo em {p}. Escolha a pasta HS3 dentro de steamapps\\common."}
            return {"ok": True, "pasta": p, "situacao": self.info_instalacao(p)}
        if acao in ("instalar", "usar"):
            w = instalador.win64_de(corpo.get("pasta") or self.cfg.get("pasta_mod"))
            if not w:
                return {"ok": False, "erro": "Não achei o jogo nesta pasta (falta o HS3-Win64-Shipping.exe)."}
            if acao == "instalar":
                if self.conectado():
                    return {"ok": False, "erro": "Feche o jogo antes de instalar (o jogo trava os arquivos do UE4SS)."}
                try:
                    instalador.instalar(w)
                except Exception as e:
                    return {"ok": False, "erro": f"Não consegui instalar: {e}"}
            sit = instalador.situacao(w)
            if not sit.get("mod"):
                return {"ok": False, "erro": "O mod ainda não está instalado nesta pasta. Clique em Instalar."}
            self.cfg["pasta_mod"] = sit["pasta_mod"]
            salvar_json(CONFIG_PATH, self.cfg)
            self.cache = extras.Cache()
            return {"ok": True, "situacao": self.info_instalacao()}
        if acao == "zerar":
            return self.comecar_do_zero()
        return {"ok": False, "erro": "Ação inválida."}

    def comecar_do_zero(self):
        """Jogo novo: guarda o histórico do app numa cópia e recomeça (contratos, abates, patente, pinos)."""
        with self.lock:
            copia = os.path.join(os.path.dirname(DADOS_PATH), f"dados_hs3_ate_{time.strftime('%Y-%m-%d_%H%M')}.json")
            salvar_json(copia, self.dados)
            offset = self.dados.get("eventos_offset", 0)
            self.dados.clear()
            self._completar_dados(self.dados)
            self.dados["eventos_offset"] = offset      # não reprocessa eventos antigos do mod
            for nome in ("licencas_todas.json",):
                try:
                    os.remove(os.path.join(os.path.dirname(DADOS_PATH), nome))
                except OSError:
                    pass
            if hasattr(self, "_licencas_todas"):
                self._licencas_todas = {}
            salvar_json(DADOS_PATH, self.dados)
            # o que vinha do save antigo: névoa do mapa e pontos descobertos (o mod refaz) e o censo (relido já)
            nivel_atual = self.nivel()
            for arq in os.listdir(self.cfg.get("pasta_mod") or BASE_DIR):
                if re.fullmatch(r"(nevoa_.+\.bin|pois_.+\.json)", arq):
                    try:
                        os.remove(self.caminho(arq))
                    except OSError:
                        pass
            self._pop_chave = None
            self._pop_visto = 0
        if nivel_atual and self.em_reserva():
            self.enviar_comando(["nevoa"])
        self.manter_ofertas()
        return {"ok": True, "copia": os.path.basename(copia)}

    # --- uma carreira por jogo (save) do Hunting Simulator 3
    # Identidade do jogo = slot (o mod informa, ex.: SAVESLOT_0) + data de criação do save (lida do arquivo).
    # Assim um jogo novo no MESMO slot, ou uma cópia de outra pasta de save, vira outra carreira (Save 2, 3...).
    def _carreiras(self):
        return self.cfg.setdefault("carreiras", {})

    def nome_carreira(self):
        info = self._carreiras().get(self.cfg.get("carreira_atual") or "")
        return (info or {}).get("nome")

    @staticmethod
    def _mesmo_jogo(pasta, arq):
        """O censo guardado na carreira bate com o save? True/False; None se não dá para saber."""
        reg = carregar_json(os.path.join(pasta, "censo_hs3.json"), {})
        if not reg:
            return None
        try:
            pop = populacao.ler(arq)
        except Exception:
            return False
        comuns = [r for r in pop if (reg.get(r) or {}).get("ultimo")]
        if not comuns:
            return False        # a carreira conhece reservas que este save nem tem: é outro jogo (ex.: um do tutorial)
        for r in comuns:
            velho, novo = set(reg[r]["ultimo"]), {str(i) for i in pop[r]["animais"]}
            if len(velho & novo) < 0.3 * min(len(velho), len(novo)):
                return False
        return True

    def vigiar_carreira(self):
        """Trocou de jogo: guarda a carreira atual e abre a daquele jogo (ou cria uma nova). Dentro do lock do ciclo."""
        slot = self.estado.get("slot")
        if not slot or not isinstance(slot, str):
            return
        arq = populacao.achar_save(slot)
        data = populacao.criacao(arq) if arq else None
        if not data:
            return                     # ainda não deu para ler o save: decide na próxima volta
        chave = f"{slot}|{data}"
        atual = self.cfg.get("carreira_atual")
        if chave == atual:
            return
        reg = self._carreiras()
        info = reg.get(chave)
        if not info:
            # carreira sem jogo conhecido (a de antes desta versão, ou do app antigo): adota se o censo bate
            orfas = [k for k, v in reg.items() if v.get("orfa")]
            if not reg:
                if atual and os.path.isdir(pasta_carreira(atual)):
                    reg["orfa|" + atual] = {"pasta": atual, "nome": "Save 1", "orfa": True}
                elif os.path.exists(os.path.join(BASE_DIR, "dados_hs3.json")):
                    reg["orfa|app"] = {"pasta": "", "nome": "Save 1", "orfa": True}
                orfas = list(reg)
            for k in orfas:
                v = reg[k]
                pasta = pasta_carreira(v["pasta"]) if v["pasta"] else BASE_DIR
                if self._mesmo_jogo(pasta, arq) is not False:
                    info = dict(v, orfa=False)
                    del reg[k]
                    break
            if not info:
                n = len(reg) + 1
                while any(v.get("nome") == f"Save {n}" for v in reg.values()):
                    n += 1
                info = {"pasta": f"save_{n}", "nome": f"Save {n}"}
            reg[chave] = info
            if not info["pasta"]:
                # o app de antes guardava tudo na pasta dele: muda para a pasta da carreira
                info["pasta"] = "save_1"
                destino = pasta_carreira("save_1")
                os.makedirs(destino, exist_ok=True)
                for nome in ("dados_hs3.json", "censo_hs3.json", "licencas_todas.json", "trofeus") + tuple(
                        n for n in os.listdir(BASE_DIR) if re.fullmatch(r"(dados_hs3_ate_.+|zonas_.+)\.json", n)):
                    if os.path.exists(os.path.join(BASE_DIR, nome)):
                        try:
                            shutil.move(os.path.join(BASE_DIR, nome), os.path.join(destino, nome))
                        except OSError as e:
                            print("carreira:", e)
        salvar_json(DADOS_PATH, self.dados)
        usar_carreira(pasta_carreira(info["pasta"]))
        existia = os.path.exists(DADOS_PATH)
        self.dados = self._abrir_dados()
        # eventos do mod que chegaram com outro jogo não entram nesta carreira
        try:
            self.dados["eventos_offset"] = os.path.getsize(self.caminho("events.jsonl"))
        except OSError:
            pass
        for k in ("populacao", "_pop_chave", "_mb_cache", "_licencas_todas", "_zonas_cache", "_zonas_salvas",
                  "_pedido_card", "_hud_txt", "_hud_mj"):
            if hasattr(self, k):
                delattr(self, k)
        self._pop_visto = 0
        # névoa, pontos e zonas descobertas que estão na pasta do mod são do jogo anterior: apaga (o mod refaz;
        # até lá o app usa a cópia guardada na carreira) e pede a névoa de novo
        for nome_arq in os.listdir(self.cfg.get("pasta_mod") or BASE_DIR):
            if re.fullmatch(r"(nevoa_.+\.bin|pois_.+\.json|zonas_.+\.json)", nome_arq):
                try:
                    os.remove(self.caminho(nome_arq))
                except OSError:
                    pass
        self._nevoa_pedir_em = time.time() + 120      # o mod lê a névoa com a reserva já carregada
        self.cfg["carreira_atual"], self.cfg["slot_atual"] = chave, slot
        salvar_json(CONFIG_PATH, self.cfg)
        salvar_json(DADOS_PATH, self.dados)
        if atual:
            self.aviso_app = {"texto": f"Jogo trocado: o app abriu a carreira {info['nome']}"
                                       + ("." if existia else " (nova, do zero)."), "ts": time.time()}
        print(f"carreira: {info['nome']} ({'existente' if existia else 'nova'}) — {slot}, criado em {data}")
        self.manter_ofertas()

    # --- arquivos do mod
    def caminho(self, nome):
        return os.path.join(self.cfg["pasta_mod"] or os.path.join(BASE_DIR, "_mod_nao_instalado_"), nome)

    def nivel(self):
        return self.estado.get("mapa")

    def ler_estado(self):
        try:
            with open(self.caminho("state.json"), "r", encoding="utf-8") as f:
                self.estado = json.load(f)
            pj = self.estado.get("pino_jogo")
            if isinstance(pj, dict) and time.time() - getattr(self, "_pino_tirado_em", 0) < 10:
                pj = None   # acabou de pedir para tirar: o jogo leva 1–2 s para confirmar
            # sem pino o jogo deixa a posição zerada (versões antigas do mod mandavam assim mesmo)
            if not isinstance(pj, dict) or (abs(pj.get("x") or 0) < 1 and abs(pj.get("y") or 0) < 1):
                self.estado.pop("pino_jogo", None)
            self.estado_lido_em = os.path.getmtime(self.caminho("state.json"))
        except Exception:
            pass

    def conectado(self):
        return time.time() - self.estado_lido_em < 6

    def em_reserva(self):
        return self.conectado() and self.estado.get("ok") and self.estado.get("pos") is not None

    def ler_eventos(self):
        path = self.caminho("events.jsonl")
        if not os.path.exists(path):
            return []
        tam = os.path.getsize(path)
        off = self.dados["eventos_offset"]
        if tam < off:
            off = 0
        if tam == off:
            return []
        with open(path, "rb") as f:
            f.seek(off)
            bruto = f.read()
        ultimo = bruto.rfind(b"\n")
        if ultimo < 0:
            return []
        self.dados["eventos_offset"] = off + ultimo + 1
        eventos = []
        for linha in bruto[: ultimo + 1].splitlines():
            try:
                eventos.append(json.loads(linha.decode("utf-8")))
            except Exception:
                pass
        return eventos

    def mundo_cm(self):
        nivel = self.nivel()
        c = getattr(self, "_mundo_cache", None)
        if c and c[0] == nivel:
            return c[1]
        m = (carregar_json(self.caminho(f"mapa_{nivel}.json"), {}) or {}).get("tamanho_mundo") or 1224000 if nivel else None
        self._mundo_cache = (nivel, m)
        return m

    # alturas do terreno (02/12): o app anota a altura por onde você e os animais passam (células de 50 m), para a
    # tocaia saber quando um ponto é mais alto que a zona (visão melhor). Arquivo alturas_<nivel>.json (vale para toda carreira).
    def alturas(self, nivel=None):
        nv = nivel or self.nivel()
        if not nv:
            return {}
        # (não é self._alturas: esse nome já é a lista das últimas alturas do caçador em cuidar_posicao; a mistura
        # dos dois travou o ciclo do app em 02/12 com "unsupported operand type(s) for +: 'dict' and 'list'")
        cache = self.__dict__.setdefault("_grade_alturas", {})
        if nv not in cache:
            cache[nv] = carregar_json(os.path.join(BASE_DIR, f"alturas_{nv}.json"), {}) or {}
            try:      # estruturas e lugares do mapa, animais marcados e abates já trazem a altura
                for p in self.pois():
                    if isinstance(p.get("z"), (int, float)):
                        painel.anotar_altura(cache[nv], p["x"], p["y"], p["z"])
                for a in (self.dados.get("avistamentos") or []) + (self.dados.get("abates") or []):
                    q = a.get("pos")
                    if a.get("reserva") == nv and isinstance(q, dict) and isinstance(q.get("z"), (int, float)):
                        painel.anotar_altura(cache[nv], q["x"], q["y"], q["z"])
            except Exception as e:
                print("alturas iniciais:", e)
        return cache[nv]

    # ------------------------------------------------------------ 02/12: relevo e visada medidos no jogo (tocaia)
    RELEVO_PASSO = 1000           # grade de 10 m

    def relevo_obj(self):
        nv = self.nivel()
        if not nv or "Hub" in nv:
            return None
        cache = self.__dict__.setdefault("_relevo", {})
        if nv not in cache:
            cache[nv] = rotas.Relevo(carregar_json(os.path.join(BASE_DIR, f"relevo_{nv}.json"), {}) or {}, self.RELEVO_PASSO)
        return cache[nv]

    def _mod_ocupado(self):
        """Pedido de relevo/visada esperando resposta do mod (um de cada vez). Depois de 2 sem resposta (mod antigo,
        jogo não reiniciado depois de atualizar) para de pedir por 10 min."""
        pend = getattr(self, "_relevo_pend", None)
        if pend and time.time() - pend["ts"] > 45:
            self._relevo_pend = None
            self._relevo_falhas = getattr(self, "_relevo_falhas", 0) + 1
            self._relevo_falhou_em = time.time()
            print("relevo/visada: o mod não respondeu", pend.get("tipo"))
            pend = None
        if getattr(self, "_relevo_falhas", 0) >= 2 and time.time() - getattr(self, "_relevo_falhou_em", 0) < 600:
            return True
        return pend is not None

    def pedir_relevo(self, xmin, ymin, xmax, ymax, passo=None):
        """Pede ao mod as alturas do chão na caixa (cm). Devolve "ok" (já medido), "lendo" ou None (sem como medir)."""
        if self.cfg.get("relevo_jogo", True) is False or not self.em_reserva():
            return None
        rel = self.relevo_obj()
        if rel is None:
            return None
        passo = passo or self.RELEVO_PASSO
        if rel.cobertura(xmin, ymin, xmax, ymax, passo) >= 0.92:
            return "ok"
        if self._mod_ocupado():
            return "lendo" if getattr(self, "_relevo_pend", None) else None
        x0, y0 = math.floor(xmin / passo) * passo, math.floor(ymin / passo) * passo
        nx, ny = int((xmax - x0) // passo) + 2, int((ymax - y0) // passo) + 2
        while nx * ny > 30000:
            passo *= 2
            x0, y0 = math.floor(xmin / passo) * passo, math.floor(ymin / passo) * passo
            nx, ny = int((xmax - x0) // passo) + 2, int((ymax - y0) // passo) + 2
        id_ = str(int(time.time() * 1000) % 1000000000)
        if not self.enviar_comando([f"relevo {id_} {x0:.0f} {y0:.0f} {nx} {ny} {passo:.0f}"]):
            return None
        self._relevo_pend = {"tipo": "relevo", "id": id_, "ts": time.time(), "nivel": self.nivel()}
        return "lendo"

    def relevo_fundo(self):
        """02/12: mede o relevo aos poucos em volta de você (600 × 600 m) enquanto anda, para a rota da tocaia já
        sair boa. Só quando o mod está livre (pedido da tocaia vem antes), a cada 45 s, e até ~400 mil pontos
        guardados por reserva."""
        if self.cfg.get("relevo_jogo", True) is False or not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        agora = time.time()
        if agora - getattr(self, "_relevo_fundo_em", 0) < 45 or getattr(self, "_relevo_pend", None):
            return
        self._relevo_fundo_em = agora
        rel, pos = self.relevo_obj(), (self.estado or {}).get("pos")
        if rel is None or not isinstance(pos, dict) or len(rel.z) > 400000:
            return
        m = 30000
        self.pedir_relevo(pos["x"] - m, pos["y"] - m, pos["x"] + m, pos["y"] + m)

    def visada(self, p, z):
        """Fração (0 a 1) das linhas de visada livres do ponto p até a zona z, medida no jogo; None se não mediu."""
        d = self.visada_detalhe(p, z)
        if not d:
            return None
        # 02/12: vale a melhor postura para atirar: agachado ou deitado; em pé conta um pouco menos (o bicho vê você)
        return max(d.get("agachado", d["pe"]), d.get("deitado", 0.0), d["pe"] * 0.85)

    def visada_detalhe(self, p, z):
        """{"pe", "agachado", "deitado"} (0 a 1) medidos no jogo, ou None."""
        cache = self.__dict__.setdefault("_visadas", {})
        v = cache.get((self.nivel(), round(p["x"] / 500), round(p["y"] / 500), round(z["x"] / 500), round(z["y"] / 500)))
        if v is None or v == -1:
            return None
        return v if isinstance(v, dict) else {"pe": v}

    def pedir_visada(self, pares):
        """Pede ao mod as linhas de visada de cada ponto candidato até a sua zona (traços do olho até 5 pontos da
        zona). Só pontos a até 800 m de você (o jogo só tem o chão carregado por perto)."""
        if self.cfg.get("relevo_jogo", True) is False or not self.em_reserva() or not pares:
            return None
        pos = (self.estado or {}).get("pos") or {}
        vistos, lista = set(), []
        cache = self.__dict__.setdefault("_visadas", {})
        for p, z in pares:
            if (self.nivel(), round(p["x"] / 500), round(p["y"] / 500), round(z["x"] / 500), round(z["y"] / 500)) in cache:
                continue
            if math.hypot(p["x"] - pos.get("x", 0), p["y"] - pos.get("y", 0)) > 80000:
                continue
            k = (round(p["x"] / 500), round(p["y"] / 500), round(z["x"] / 500), round(z["y"] / 500))
            if k not in vistos:
                vistos.add(k)
                lista.append((p, z))
        if not lista:
            return "ok"
        if self._mod_ocupado():
            return "lendo" if getattr(self, "_relevo_pend", None) else None
        lista = lista[:400]
        id_ = str(int(time.time() * 1000) % 1000000000)
        linhas = [id_]
        for p, z in lista:
            linhas.append(f"{p['x']:.0f} {p['y']:.0f} {z['x']:.0f} {z['y']:.0f}")
        try:
            with open(self.caminho("visada_pedido.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(linhas) + "\n")
        except OSError:
            return None
        if not self.enviar_comando([f"visada {id_}"]):
            return None
        self._relevo_pend = {"tipo": "visada", "id": id_, "ts": time.time(), "nivel": self.nivel()}
        return "lendo"

    def ler_relevo(self):
        """Lê a resposta do mod (relevo.txt / visada.txt) do pedido em andamento."""
        pend = getattr(self, "_relevo_pend", None)
        if not pend:
            return
        nome = "relevo.txt" if pend["tipo"] == "relevo" else "visada.txt"
        path = self.caminho(nome)
        try:
            if os.path.getmtime(path) < pend["ts"] - 1:
                return
            with open(path, encoding="utf-8") as f:
                linhas = f.read().split("\n")
        except OSError:
            return
        cab = linhas[0].split()
        if not cab or cab[0] != pend["id"]:
            return
        self._relevo_pend = None
        self._relevo_falhas = 0
        if pend["tipo"] == "relevo":
            _, x0, y0, nx, ny, passo = cab[:6]
            zs = [None if v == "n" else int(v) for v in (linhas[1].split() if len(linhas) > 1 else [])]
            rel = self.relevo_obj()
            if rel is None or len(zs) != int(nx) * int(ny):
                return
            n = rel.juntar(float(x0), float(y0), int(nx), int(ny), float(passo), zs)
            print(f"relevo: {n} pontos medidos")
            try:
                salvar_json(os.path.join(BASE_DIR, f"relevo_{pend['nivel']}.json"), rel.dados())
            except Exception as e:
                print("relevo (gravar):", e)
        else:
            cache = self.__dict__.setdefault("_visadas", {})
            n = 0
            for ln in linhas[1:]:
                v = ln.split()
                if len(v) < 6:
                    continue
                px, py, zx, zy, livres, total = (float(t) for t in v[:6])
                # total 0: sem chão carregado ali; guarda -1 (não pede de novo, conta como "não mediu")
                if total <= 0:
                    val = -1
                elif len(v) >= 8:          # 02/12: em pé, agachado e deitado
                    val = {"pe": livres / total, "agachado": float(v[6]) / total, "deitado": float(v[7]) / total}
                else:
                    val = {"pe": livres / total}
                cache[(pend["nivel"], round(px / 500), round(py / 500), round(zx / 500), round(zy / 500))] = val
                n += 1
            print(f"visada: {n} pontos medidos")
        e = getattr(self, "emboscada_ativa", None)
        if e:
            e["refazer"] = True              # a tocaia em uso se ajusta ao que o jogo mostrou

    def anotar_alturas(self, vivos=None):
        if not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        nv, agora = self.nivel(), time.time()
        alt = self.alturas(nv)
        mudou = False
        st = self.estado or {}
        p = st.get("pos")
        if isinstance(p, dict) and st.get("chao") and agora - getattr(self, "_alt_eu", 0) > 2:
            self._alt_eu = agora
            mudou |= painel.anotar_altura(alt, p["x"], p["y"], p.get("z") or 0)
        if vivos and agora - getattr(self, "_alt_bichos", 0) > 10:
            self._alt_bichos = agora
            for a in vivos:
                if isinstance(a.get("z"), (int, float)):
                    mudou |= painel.anotar_altura(alt, a["x"], a["y"], a["z"])
        if mudou:
            self._alt_mudou = True
        if getattr(self, "_alt_mudou", False) and agora - getattr(self, "_alt_salvo", 0) > 60:
            self._alt_salvo, self._alt_mudou = agora, False
            salvar_json(os.path.join(BASE_DIR, f"alturas_{nv}.json"), alt)

    def ler_animais(self):
        try:
            with open(self.caminho("animais.json"), encoding="utf-8") as f:
                vivos = json.load(f)
        except Exception:
            return
        try:
            self.anotar_alturas(vivos.get("animais") or [])
        except Exception as e:
            print("alturas:", e)
        marcados = self.dados["marcados"]
        for a in vivos.get("animais", []):
            id_ = str(a.get("id"))
            if id_ in marcados:
                self.dados["posicoes"][id_] = {"x": a["x"], "y": a["y"], "z": a["z"], "yaw": a.get("yaw"),
                                               "ts": vivos.get("ts", time.time())}

    def zonas(self):
        """Zonas de necessidade da reserva atual (com cache curto: várias partes do app pedem a mesma lista)."""
        nivel = self.nivel()
        if not nivel:
            return []
        try:
            mt = os.path.getmtime(self.caminho(f"zonas_{nivel}.json"))
        except OSError:
            mt = 0
        chave = (nivel, mt, len(self.dados.get("avistamentos") or []))
        c = getattr(self, "_zonas_cache", None)
        if c and c[0] == chave and time.time() - c[1] < 10:
            return [dict(z) for z in c[2]]
        lista = self._zonas_calc(nivel)
        self._zonas_cache = (chave, time.time(), lista)
        return [dict(z) for z in lista]

    def _zonas_calc(self, nivel):
        lista = carregar_json(self.caminho(f"zonas_{nivel}.json"), []) or []
        if not isinstance(lista, list):
            lista = []
        # guarda a última lista boa: uma exportação vazia (mapa carregando) não apaga as zonas do app
        copia = os.path.join(os.path.dirname(DADOS_PATH), f"zonas_{nivel}.json")
        if lista:
            # as mesmas zonas existem em todo jogo; o que muda é quais você já descobriu
            marca = (len(lista), sum(1 for z in lista if z.get("descoberta")))
            if not hasattr(self, "_zonas_salvas") or self._zonas_salvas.get(nivel) != marca:
                salvar_json(copia, lista)
                self._zonas_salvas = dict(getattr(self, "_zonas_salvas", {}), **{nivel: marca})
        else:
            lista = carregar_json(copia, []) or []
        # o que você já viu em cada zona descoberta (avistamentos da mesma espécie dentro da zona)
        avs = {}
        for a in self.dados.get("avistamentos") or []:
            if a.get("reserva") == nivel and a.get("pos") and a.get("especie"):
                avs.setdefault(a["especie"], []).append(a)
        tipos_do_bando = {}
        for z in lista:
            if z.get("descoberta"):
                tipos_do_bando.setdefault((z.get("especie"), z.get("grupo")), set()).add(z.get("tipo"))
        obs = (self.dados.get("zona_presenca") or {}).get(nivel) or {}
        for z in lista:
            z["especie_nome"] = nome_especie(z.get("especie")) or z.get("especie")
            # 02/12: horário aprendido olhando a zona no jogo (vale para toda zona, descoberta ou não)
            try:
                com, vazias = painel.horas_aprendidas(obs.get(f"{round(z['x'])},{round(z['y'])}"))
            except Exception:
                com, vazias = None, None
            if com:
                z["horas_aprendidas"] = com
            if vazias:
                z["horas_vazias"] = vazias
            bando = z.get("grupo")
            z["bando_jogo"] = bando          # 02/12: o bando do jogo de toda zona (descoberta ou não): zonas de cada animal
            z["grupo"] = grupo_de(z.get("especie"))[0]
            if not z.get("descoberta"):
                continue
            z["bando"] = bando
            z["bando_tipos"] = sorted(tipos_do_bando.get((z.get("especie"), bando), set()))
            raio = (z.get("raio") or 3000) + 3000          # cm: a zona + 30 m de folga
            vistos = [a for a in avs.get(z.get("especie"), [])
                      if (a["pos"]["x"] - z["x"]) ** 2 + (a["pos"]["y"] - z["y"]) ** 2 <= raio * raio]
            ids = {}
            for a in vistos:
                ids[a.get("id")] = a
            z["vistos"] = len(ids)
            z["machos"] = sum(1 for a in ids.values() if a.get("sexo") == 0)
            z["femeas"] = sum(1 for a in ids.values() if a.get("sexo") == 1)
            z["horas"] = sorted({int(a["hora"]) for a in vistos if isinstance(a.get("hora"), (int, float))})
            z["ultimo_dia"] = max((a.get("dia") or 0 for a in vistos), default=None)
        for z in lista:                    # o aprendido olhando a zona manda mais que as marcações do binóculo
            if z.get("horas_aprendidas"):
                # horas do padrão que o app ainda não olhou o bastante continuam valendo (não some horário sem prova)
                r = obs.get(f"{round(z['x'])},{round(z['y'])}") or {}
                pouco = {h for h in range(24) if (r.get("sim") or [0] * 24)[h] + (r.get("nao") or [0] * 24)[h] < 3}
                extra = {h for h in painel.HORARIO_PADRAO.get(z.get("tipo"), []) if h in pouco and h not in set(z.get("horas_vazias") or [])}
                z["horas"] = sorted(set(z["horas_aprendidas"]) | extra)
                z["horas_fonte"] = "aprendido no jogo"
        return lista

    def pois(self):
        nivel = self.nivel()
        if not nivel:
            return []
        path = self.caminho(f"pois_{nivel}.json")
        try:
            mt = os.path.getmtime(path)
        except OSError:
            return []
        if self._pois_cache[0] != path or self._pois_cache[1] != mt:
            self._pois_cache = (path, mt, mapa.carregar_pois(path))
        vistos = set((self.dados.get("vistos_app") or {}).get(nivel) or [])
        if not vistos:
            return self._pois_cache[2]
        # estruturas por onde você já passou contam como descobertas (o jogo só exporta a cada 5 min)
        return [dict(p, descoberto=True) if not p.get("descoberto") and p.get("hash") in vistos else p
                for p in self._pois_cache[2]]

    TITULOS_PERTO_ANTIGOS = {"Tiro de perto", "Cara a cara", "Nariz com nariz", "Coragem no capim", "Encostado no bicho"}

    def revisar_contratos(self):
        """Uma vez por versão: distância só mínima, plurais certos e recontagem dos abates que a regra antiga
        de "sem ser percebido" (e o limite máximo de distância) deixaram de contar."""
        d = self.dados
        if d.get("versao_contratos", 0) >= 2 or not self.em_reserva() or not self.reserva():
            return
        for m in d["missoes"]:
            c = m.get("cond") or {}
            for alvo in (m, c):
                alvo.pop("dist_max", None)
            desc = m.get("descricao") or ""
            if c.get("dist_min") is not None:
                teto = 35 if m.get("grupo") in missoes.AVES or c.get("arma") == "espingarda" else 350
                if c["dist_min"] > teto:
                    desc = re.sub(r"a \d+–\d+ m", f"a {teto}–0 m", desc)
                    c["dist_min"] = m["dist_min"] = teto
            if c.get("dist_min") is not None and c["dist_min"] < 20:
                c.pop("dist_min", None)
                m.pop("dist_min", None)
                desc = re.sub(r",? a \d+–\d+ m", "", desc)
                if m.get("titulo") in self.TITULOS_PERTO_ANTIGOS:
                    m["titulo"] = "Caçada no capricho"
            else:
                desc = re.sub(r"a (\d+)–\d+ m", r"a \1 m ou mais", desc)
                if m.get("titulo") in self.TITULOS_PERTO_ANTIGOS:
                    m["titulo"] = "Distância segura"
            m["descricao"] = re.sub(r"(\w[\w-]*)\(s\)", lambda x: missoes.plural(x.group(1)), desc)
        r = self.reserva()
        # visitas: nomes de lugar em português; ofertas para "Estrutura de caça" (nome repetido) saem da mesa
        nomes = {p.get("hash"): p.get("nome") for p in self.pois()}
        d["missoes"] = [m for m in d["missoes"] if not (m["status"] == "oferta" and m.get("reserva") == r and any(
            (l or {}).get("nome") == "Estrutura de caça" for l in (m.get("locais") or [])))]
        for m in d["missoes"]:
            if m.get("reserva") == r and m.get("locais") and m["status"] in ("oferta", "ativa"):
                for l in m["locais"]:
                    if nomes.get(l.get("hash")):
                        l["nome"] = nomes[l["hash"]]
                if isinstance(m.get("local"), dict) and nomes.get(m["local"].get("hash")):
                    m["local"]["nome"] = nomes[m["local"]["hash"]]
                lista = ", ".join(l["nome"] for l in m["locais"])
                m["descricao"] = f"Vá até: {lista}." if len(m["locais"]) == 1 else f"Passe por estes {len(m['locais'])} lugares: {lista}."
        ativas = [m for m in d["missoes"] if m["status"] == "ativa" and m.get("reserva") == r]
        if ativas:
            desde = min(m.get("aceita_em", m["criada"]) for m in ativas) - 2
            for ab in list(d["abates"]):
                if (ab.get("ts") or 0) >= desde and extras.nome_mapa(ab.get("reserva") or "") == r:
                    avaliar_missoes(d, dict(ab, tipo="abate_confirmado"), r)
        d["versao_contratos"] = 2
        self.salvar_pendente = True
        print("contratos revisados (distância mínima, plurais, recontagem)")

    def marcar_estruturas_perto(self):
        """Marca como descoberta a estrutura de caça a menos de 35 m de você (sem perguntar nada ao jogo)."""
        if not self.em_reserva():
            return
        nivel, pos = self.nivel(), self.estado.get("pos") or {}
        if not nivel or pos.get("x") is None:
            return
        vistos = self.dados.setdefault("vistos_app", {}).setdefault(nivel, [])
        for p in self.pois():
            if p.get("categoria") == "estrutura" and not p.get("descoberto") and p.get("hash") is not None \
                    and (p["x"] - pos["x"]) ** 2 + (p["y"] - pos["y"]) ** 2 < 3500 ** 2:
                vistos.append(p["hash"])
                self.salvar_pendente = True

    def nevoa_png(self, nivel):
        path = self.caminho(f"nevoa_{nivel}.bin")
        mt = os.path.getmtime(path)
        if self._nevoa_cache[0] != path or self._nevoa_cache[1] != mt:
            self._nevoa_cache = (path, mt, mapa.nevoa_png(path))
        return self._nevoa_cache[2]

    def info_mapa(self):
        nivel = self.nivel()
        info = carregar_json(self.caminho(f"mapa_{nivel}.json"), {}) if nivel else {}
        info.setdefault("tamanho_mundo", 1224000)
        info["imagem"] = bool(nivel) and os.path.exists(self.caminho(f"mapa_{nivel}.png"))
        info["nevoa"] = bool(nivel) and os.path.exists(self.caminho(f"nevoa_{nivel}.bin"))
        try:
            info["nevoa_versao"] = int(os.path.getmtime(self.caminho(f"nevoa_{nivel}.bin")))
        except OSError:
            info["nevoa_versao"] = 0
        info["nivel"] = nivel
        return info

    def enviar_comando(self, linhas):
        """Escreve comandos para o mod. Com o jogo fechado não escreve nada (o mod descarta comandos antigos ao abrir).
        Depois de uma atualização do jogo, comandos de funções que falharam no autoteste não são enviados."""
        if not self.conectado():
            return False
        ruins = compat.ruins(self.dados.get("compat"))
        if ruins:
            barrados = [l for l in linhas if compat.GRUPO_DO_COMANDO.get((l.split() or [""])[0]) in ruins]
            if barrados:
                print("comando barrado (autoteste):", "; ".join(barrados))
                linhas = [l for l in linhas if l not in barrados]
                if not linhas:
                    return False
        with open(self.caminho("cmd.txt"), "a", encoding="utf-8") as f:
            for l in linhas:
                f.write(l + "\n")
        return True

    # --- processamento de eventos
    @staticmethod
    def faixa_peso(id_, real):
        """Peso só como faixa estimada (~15%): o mesmo desvio para o mesmo animal; o peso exato não fica guardado."""
        r = random.Random(f"peso{id_}")
        lo = real * (1 - r.uniform(0.02, 0.13))
        casas = 1 if real < 5 else 0
        return [round(lo, casas), round(lo * 1.15, casas)]

    def aplicar_peso(self, m, real, ant):
        """Atualiza a faixa de peso. Os animais crescem: se o peso mudou desde a última leitura, a faixa
        anterior vai para peso_hist (dia do jogo e idade), e o card mostra quanto mudou."""
        if not isinstance(real, (int, float)) or real <= 0:
            return False
        nova = self.faixa_peso(m.get("id"), real)
        velha = (ant or {}).get("peso_faixa")
        hist = list((ant or {}).get("peso_hist") or [])
        if velha and abs(nova[0] - velha[0]) / max(0.1, velha[0]) >= 0.02:
            hist.append({"faixa": velha, "dia": (ant or {}).get("peso_dia"), "idade_dias": (ant or {}).get("idade_dias")})
            m["peso_hist"] = hist[-4:]
        m["peso_faixa"] = nova
        m["peso_dia"] = self.dados.get("dia_jogo", 0)
        return nova != velha

    def registrar_grupo(self, chave):
        if chave and chave not in self.dados["grupos_vistos"]:
            self.dados["grupos_vistos"].append(chave)

    def processar(self, ev):
        d = self.dados
        tipo = ev.get("tipo")
        if tipo == "peso_marcado":
            # o peso chegou depois (o binóculo marcou durante o período calmo do mod)
            m = d["marcados"].get(str(ev.get("id")))
            if m and self.aplicar_peso(m, ev.get("peso_kg"), m):
                self.salvar_pendente = True
            return []
        if tipo == "marcado":
            real = ev.pop("peso_kg", None)
            chave, nome = grupo_de(ev.get("especie"))
            ev.update({"grupo": chave, "grupo_nome": nome, "especie_nome": nome_especie(ev.get("especie")),
                       "sexo_nome": SEXO.get(ev.get("sexo"), "?"), "visto_em": time.time(), "reserva": self.nivel()})
            ant = d["marcados"].get(str(ev.get("id"))) or {}
            for k in ("peso_faixa", "peso_hist", "peso_dia"):        # remarcado sem peso: mantém o que já tinha
                if ant.get(k):
                    ev[k] = ant[k]
            self.aplicar_peso(ev, real, ant)
            novo = str(ev.get("id")) not in d["marcados"]
            if novo and ev.get("especie"):
                d["especies_vistas"][ev["especie"]] = d["especies_vistas"].get(ev["especie"], 0) + 1
            d["marcados"][str(ev.get("id"))] = ev
            self.ultimo_marcado = {"id": str(ev.get("id")), "ts": time.time()}
            self.pedir_card(ev.get("id"))
            # histórico de avistamentos (base do censo e do manejo); o mesmo animal só entra de novo após 10 min
            av = d["avistamentos"]
            ult = next((x for x in reversed(av[-200:]) if x.get("id") == ev.get("id")), None)
            if not ult or time.time() - ult.get("ts", 0) > 600:
                av.append({k: ev.get(k) for k in ("id", "especie", "sexo", "potencial", "genetica", "idade_dias", "lendario", "pos")}
                          | {"ts": time.time(), "dia": d.get("dia_jogo", 0), "hora": (self.estado or {}).get("hora"), "reserva": self.nivel()})
                del av[:-4000]
            self.registrar_grupo(chave)
            # conta para "marque N ... diferentes" mesmo se o animal já tinha sido marcado antes (o contrato não repete o mesmo id)
            return avaliar_missoes(d, {"tipo": "marcado", "id": ev.get("id"), "grupo": chave, "especie": ev.get("especie"),
                                       "pos": ev.get("pos"), "ts": time.time(), "dia": d.get("dia_jogo"),
                                       "hora": (self.estado or {}).get("hora")}, self.reserva())
        elif tipo in ("abate", "abate_final"):
            id_ = str(ev.get("id"))
            if any(str(a.get("id")) == id_ for a in d["abates"]):
                return []
            ab = dict(ev)
            # arma com ou sem luneta no tiro (para o contrato "Caça tradicional"): o mod lê do tiro;
            # sem isso, olha os acessórios da arma na mochila (o tiro traz ID_X; a lista usa DA_X_StoreItem/StoreAsset)
            if ab.get("tem_luneta") is None:
                ab["tem_luneta"] = self.arma_tem_luneta(ab.get("arma"))
            marc = d["marcados"].get(id_)
            especie = (marc or {}).get("especie") or ab.get("especie_jogo")
            chave, nome = grupo_de(especie or ab.get("classe"))
            ab.update({"grupo": chave, "grupo_nome": nome, "especie": especie,
                       "especie_nome": nome_especie(especie) or nome, "sexo_nome": (marc or {}).get("sexo_nome") or SEXO.get(ab.get("sexo")),
                       "dia_jogo": d.get("dia_jogo", 0), "hora_jogo": (self.estado or {}).get("hora"),
                       "acao_nome": ACOES.get(ab.get("acao"), "Recolhido"), "ts": time.time(), "reserva": self.nivel()})
            cao = (self.estado or {}).get("cao") or {}
            if cao.get("nome"):
                ab["cao"] = {"nome": cao.get("nome"), "raca": cao.get("raca")}
            if chave in missoes.PREDADORES and isinstance(ab.get("pos"), dict):
                try:
                    zs = [z for z in self.zonas() if z.get("descoberta") and z.get("grupo") not in missoes.PREDADORES]
                    dz = min((distancia_m(ab["pos"], {"x": z["x"], "y": z["y"], "z": 0}) or 1e9 for z in zs), default=None)
                    ab["perto_presa_m"] = round(dz) if dz is not None and dz < 1e8 else None
                except Exception:
                    pass
            self.conferir_calibre(ab)
            ab["estrutura_tipo"] = self.estrutura_do_tiro(ab)
            if isinstance(ab.get("pos"), dict):
                try:
                    cz = self.zonas_cansadas()
                    ab["longe_cansada"] = all((distancia_m(ab["pos"], {"x": z["x"], "y": z["y"], "z": ab["pos"].get("z", 0)}) or 0) > 500 for z in cz)
                except Exception:
                    pass
            if isinstance(ab.get("orgaos"), list):
                ab["orgaos_nome"] = list(dict.fromkeys(missoes.nome_orgao(o) for o in ab["orgaos"]))
                ab["vital"] = missoes.acertou_vital(ab["orgaos"])
            d["marcados"].pop(id_, None)
            d["posicoes"].pop(id_, None)
            if id_ in d.get("carcacas", {}) or morte_natural(ab):
                # carcaça de morte natural recolhida: não é abate seu (fica numa lista à parte)
                if id_ in d.get("carcacas", {}):
                    d["carcacas"][id_]["fim"] = time.time()
                ab["natural"] = True
                d["carcacas_recolhidas"] = (d.get("carcacas_recolhidas") or [])[-49:] + [ab]
                # limpeza sanitária: carcaça natural recolhida paga um pouco e conta no relatório do ano
                if id_ not in d.get("carcacas", {}) and self.enviar_comando(["add_credits 80 limpeza_sanitaria"]):
                    ab["pago_sanitaria"] = 80
                return avaliar_missoes(d, {"tipo": "carcaca_recolhida", "id": id_, "ts": time.time()}, self.reserva())
            try:
                mb = self.manejo_bandos()
                pop = self.pop_aqui()
                # o censo é de antes do tiro: sabe se era o pior/melhor macho do bando de verdade
                et_c = populacao.etiqueta(pop, id_, ab.get("potencial"), ab.get("especie")) if pop else None
                et = et_c or mb["etiquetas"].get(id_)
                membros = populacao.bando_de(pop, id_, ab.get("especie")) if pop else None
                tam = len(membros) if membros else next((len(b["animais"]) for b in mb["bandos"].values() if any(str(a.get("id")) == id_ for a in b["animais"])), None)
                ab["nota_manejo"] = manejo.nota_abate(ab, et, tam)
                if pop:
                    dq = censo.destaque(pop, id_, ab.get("especie"))
                    if dq and dq.get("posicao"):
                        ab["rank_reserva"] = dq
                    inf_a = censo.info_animal(pop, id_, ab.get("especie"))
                    if inf_a:
                        ab["censo_info"] = inf_a
                # fiscal do manejo: multa por abater o melhor macho do bando ou fêmea de espécie com poucas fêmeas
                # 02/12 (usuário): o veterano da missão urgente é exceção (troféu): sem multa de defeso nem de "melhor macho"
                urgente = any(m.get("urgente") and m.get("status") == "ativa"
                              and str((m.get("cond") or {}).get("alvo_id")) == id_ for m in d["missoes"])
                # 02/12: o rei da campanha do Earl também (serviço autorizado por ele, mesmo se virar defeso no meio)
                urgente = urgente or any(m.get("campanha_earl") and m.get("status") == "ativa"
                                         and str((m.get("cond") or {}).get("campanha_alvo")) == id_ for m in d["missoes"])
                if pop and self.cfg.get("fiscal_manejo", True) and not urgente:
                    inf = censo.infracao(pop, ab, et_c)
                    dfz = censo.defeso_ativo((self.dados.get("defeso") or {}).get(self.nivel()), ab.get("especie"), self.dados.get("dia_jogo", 0))
                    if dfz and not inf:
                        inf = {"valor": 250, "motivo": f"abate em defeso (espécie fechada até o dia {dfz['ate']})"}
                    cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
                    if inf and cred >= inf["valor"] and self.enviar_comando([f"cobrar {inf['valor']} fiscal{id_}"]):
                        ab["multa_fiscal"] = inf
            except Exception as e:
                print("nota de manejo:", e)
            try:
                self.enriquecer_para_contratos(ab)
            except Exception as e:
                print("dados do abate para contratos:", e)
            self.registrar_grupo(chave)
            d["abates"].append(ab)
            # 02/12 (usuário: "a voz tem que entender que eu abati"): abateu o alvo da tocaia de missão → a tocaia
            # acaba (sem mais avisos do alvo) e o app diz o que falta.
            # 02/12 22h26 (usuário: "Eu abati e ele continuou me atualizando sobre a posição da raposa"): na tocaia
            # comum (sem missão) também: abateu um bicho da espécie da tocaia → a tocaia acaba e a voz para.
            try:
                e_ = getattr(self, "emboscada_ativa", None)
                mm = next((m for m in d["missoes"] if e_ and m.get("id") == e_.get("missao")), None)
                if mm and str((mm.get("cond") or {}).get("alvo_id")) == id_:
                    self.emboscada_ativa = None
                    d.pop("emboscada", None)
                    self._emb_jogo_em = 0
                    falta = " Leve para empalhar para fechar a missão." if (mm.get("cond") or {}).get("taxidermia") else ""
                    self.avisar(f"Alvo abatido.{falta}", titulo="Alvo abatido", sub=nome_especie(ab.get("especie")), icone="trilha", falar=True)
                elif e_ and not e_.get("missao") and painel._mesma(ab.get("especie"), e_.get("especie")):
                    self.emboscada_ativa = None
                    d.pop("emboscada", None)
                    self._emb_jogo_em = 0
                    nome_ = nome_especie(ab.get("especie")) or "Animal"
                    self.avisar(f"{nome_} abatido. Tocaia encerrada.", titulo="Abatido na tocaia", sub=nome_, icone="trilha", falar=True)
            except Exception as e:
                print("fim da tocaia no abate:", e)
            return avaliar_missoes(d, dict(ab, tipo="abate_confirmado"), self.reserva())
        elif tipo == "empalhado":
            # sem foto automática: as fotos da Sala de troféus vêm só do F9. Conta para a missão urgente do veterano
            return avaliar_missoes(d, {"tipo": "empalhado", "id": f"t{int(time.time())}", "ts": time.time()}, self.reserva())
        elif tipo == "cao_comando":
            nome = self.CAO_COMANDOS.get(ev.get("comando")) or {"GotoLocation": "Lá (ponto do mapa)", "Mira": "Lá (onde você mira)",
                                                                "Teleporte": "não saiu do lugar, trouxe para o seu lado"}.get(ev.get("comando"), ev.get("comando"))
            self.aviso_tecla = {"ts": time.time(), "texto": f"Cão: {nome}" + ("" if ev.get("ok") else f" não foi ({ev.get('erro') or 'o jogo recusou'})")}
            return []
        elif tipo == "tecla":
            pos = (self.estado or {}).get("pos") or {}
            if not pos or not self.em_reserva():
                return []
            if ev.get("tecla") == "carro":       # F8: carro a ~10 m, do lado direito de onde você olha
                # regra (02/12): só perto de um ponto de viagem (agente, acampamento, torre ou barraca do app)
                perto = self.ponto_viagem_perto(pos)
                if not perto or perto[1] > self.CARRO_RAIO_M:
                    onde = f"{perto[0]} a {perto[1]:.0f} m" if perto else "nenhum descoberto nesta reserva"
                    self.aviso_tecla = {"ts": time.time(), "texto": f"F8: o carro só vem até {self.CARRO_RAIO_M} m de um agente, acampamento, torre ou barraca. Mais perto: {onde}."}
                    try:      # no jogo, pelo mesmo caminho do card de abate
                        self.desenhar_abate(None, None, {
                            "categoria": "abate", "tipo": "abate", "icone": "trilha", "cor": (150, 110, 60),
                            "titulo": "O carro não veio", "especie_nome": "Chame perto de um ponto de viagem",
                            "silhueta": (None, None),
                            "linhas": [("Onde vale", f"até {self.CARRO_RAIO_M} m de agente, acampamento, torre ou barraca"),
                                       ("Mais perto", onde)]})
                    except Exception as e:
                        print("card do carro:", e)
                    return []
                yaw = math.radians(((self.estado or {}).get("yaw") or 0) + 90)
                x, y = pos["x"] + math.cos(yaw) * 1000, pos["y"] + math.sin(yaw) * 1000
                self.enviar_comando([f"carro {x:.0f} {y:.0f}"])
                self.aviso_tecla = {"ts": time.time(), "texto": "F8: trazendo o carro para perto de você."}
            elif ev.get("tecla") == "marca":     # F7: marca este lugar no mapa do app
                nv = self.nivel()
                lista = d.setdefault("marcas", {}).setdefault(nv, [])
                lista.append({"id": uuid.uuid4().hex[:6], "x": pos["x"], "y": pos["y"], "z": pos.get("z"), "ts": time.time(),
                              "dia": d.get("dia_jogo"), "hora": (self.estado or {}).get("hora")})
                del lista[:-40]
                self.aviso_tecla = {"ts": time.time(), "texto": "F7: lugar marcado no mapa do app."}
            return []
        elif tipo == "foto_trofeu":
            # F9 no jogo: print rápido, vira uma foto nova na Sala de troféus
            alvo = {"ts": time.time(), "dia": d.get("dia_jogo"), "reserva": self.nivel(), "origem": "f9",
                    "sem_hud": bool(ev.get("sem_hud"))}
            d.setdefault("trofeus", []).append(alvo)
            # na hora (antes esperava ~3 s para tirar os contratos do app da tela; ficava lento demais)
            threading.Thread(target=self.print_trofeu, args=(alvo,), daemon=True).start()
            return []
        elif tipo == "compra":
            d["compras"] = (d["compras"] + [ev])[-50:]
            for lista in list((d.get("barracas") or {}).values()):
                for b in lista:
                    if b.get("pendente") and b["pendente"] == ev.get("ref"):
                        b.pop("pendente")
                        if not ev.get("ok"):
                            b["falhou"] = True
        elif tipo == "recompensa":
            d["recompensas"] = (d["recompensas"] + [ev])[-100:]
            for m in d["missoes"]:
                if m["id"] == ev.get("ref"):
                    m.setdefault("pago", {})[ev.get("recurso")] = bool(ev.get("ok"))
                    # o dinheiro é a recompensa principal; a reputação é registrada mas não trava o contrato
                    if m["pago"].get("creditos") and "reputacao" in m["pago"]:
                        m["status"], m["pago_em"] = "paga", time.time()
        return []

    def pagar_pendentes(self):
        if not self.em_reserva():
            return
        hoje = date.today().isoformat()
        dia = self.dados["pagamentos_dia"]
        agora = time.time()
        for m in self.dados["missoes"]:
            if m["status"] != "concluida":
                continue
            if m.get("enviado"):
                # sem confirmação do jogo (ex.: o jogo fechou antes de ler o comando): manda de novo
                pago = m.get("pago") or {}
                if agora - m["enviado"] > 60 and not pago.get("creditos"):
                    if m.get("tentativas", 1) >= 3:
                        m["status"], m["pago_em"], m["sem_confirmacao"] = "paga", agora, True
                        continue
                    m["tentativas"] = m.get("tentativas", 1) + 1
                    linhas = [f"add_credits {m.get('creditos_pagos', 0)} {m['id']}"] if m.get("creditos_pagos") else []
                    if "reputacao" not in pago:
                        linhas.append(f"add_rep {m['reputacao']} {m['id']} {missoes.agente_de(m)}")
                    if linhas and self.enviar_comando(linhas):
                        m["enviado"] = agora
                continue
            pago_hoje = dia.get(hoje, 0)
            cred = min(m["creditos"], max(0, self.cfg["limite_diario_creditos"] - pago_hoje))
            linhas = [f"add_credits {cred} {m['id']}"] if cred > 0 else []
            if cred <= 0:
                m.setdefault("pago", {})["creditos"] = True
            linhas.append(f"add_rep {m['reputacao']} {m['id']} {missoes.agente_de(m)}")
            self.enviar_comando(linhas)
            dia[hoje] = pago_hoje + cred
            m["enviado"] = time.time()
            m["creditos_pagos"] = cred
            if self.dados.get("pino_app") and self.dados["pino_app"].get("missao") == m["id"]:
                self.remover_pino()

    # --- missões
    def reserva(self):
        """Nome da reserva atual (Texas, Colorado...) ou None no rancho/menu."""
        n = self.nivel()
        if not n:
            return None
        r = extras.nome_mapa(n)
        return None if r == "Rancho" else r

    def por_status(self, *status, todas=False):
        """Contratos com esse status na reserva atual (todas=True: de todas as reservas)."""
        r = self.reserva()
        return [m for m in self.dados["missoes"] if m["status"] in status and (todas or (r and m.get("reserva") == r))]

    def separar_por_reserva(self):
        """Contratos antigos (sem reserva): ofertas são refeitas; ativos ficam com a reserva atual."""
        r = self.reserva()
        if not r or not self.em_reserva():
            return
        antes = len(self.dados["missoes"])
        self.dados["missoes"] = [m for m in self.dados["missoes"] if not (m["status"] == "oferta" and not m.get("reserva"))]
        mudou = len(self.dados["missoes"]) != antes
        sem = [m for m in self.dados["missoes"] if not m.get("reserva")]
        if not sem:
            return
        # em que reservas vive cada grupo de animal (para mandar contratos antigos para a reserva certa)
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        onde = {}
        for a in dados.get("animais", []):
            g = grupo_de(a.get("tag"))[0]
            for mp in a.get("mapas", []):
                nome = extras.nome_mapa(mp)
                if nome not in ("Rancho", mp):
                    onde.setdefault(g, set()).add(nome)
        visitadas = {extras.nome_mapa(x.get("mapa")) for x in self.estado.get("reputacao") or [] if isinstance(x, dict)}
        visitadas |= {extras.nome_mapa(k) for k in (self.estado.get("pontos_campo") or {})}
        for m in sem:
            lugares = onde.get(m.get("grupo") or "", set())
            if len(lugares) > 1 and r not in lugares and len(lugares & visitadas) == 1:
                lugares = lugares & visitadas
            m["reserva"] = r if (not lugares or r in lugares or len(lugares) > 1) else next(iter(lugares))
            mudou = True
        if mudou:
            self.salvar_pendente = True

    def outras_reservas(self):
        r = self.reserva()
        cont = {}
        for m in self.dados["missoes"]:
            if m["status"] in ("ativa", "oferta") and m.get("reserva") and m["reserva"] != r:
                c = cont.setdefault(m["reserva"], {"reserva": m["reserva"], "ativas": 0, "ofertas": 0})
                c["ativas" if m["status"] == "ativa" else "ofertas"] += 1
        return sorted(cont.values(), key=lambda c: c["reserva"])

    def manter_ofertas(self):
        if self.gerando or not self.reserva() or not self.em_reserva():
            return
        faltam = self.cfg["ofertas"] - len(self.por_status("oferta"))
        if faltam <= 0:
            return
        self.gerando = True
        threading.Thread(target=self._gerar_ofertas, args=(faltam, self.reserva()), daemon=True).start()

    def info_gerador(self):
        """Espécies que vivem na reserva atual e tipos de arma que você tem (para o gerador de contratos)."""
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        for a in dados.get("animais", []):
            t, titulo = a.get("tag"), (a.get("titulo") or "").strip()
            if t and titulo and not t.endswith(".Hub"):
                TITULOS_JOGO[t] = titulo
        nivel = (self.nivel() or "").lower().split("_")[0]
        grupos = []
        for a in dados.get("animais", []):
            if nivel and any(nivel in (mp or "").lower() for mp in a.get("mapas", [])):
                g = grupo_de(a.get("tag"))[0]
                if g != "outro" and g not in grupos:
                    grupos.append(g)
        for i in dados.get("itens", []):
            if (i.get("tipo") or "").startswith("Inventory.Weapon"):
                ARMA_TIPOS[(i.get("item") or "").split(":")[-1]] = missoes._arma_tipo(i["tipo"])
        # só o que dá para caçar com as armas e a munição que você tem (jogo novo = poucas opções)
        cap = extras.capacidade(dados, self.tabela_calibres(), self.equipamento(), self.nivel(), grupo_de, missoes._arma_tipo)
        grupos = [g for g in grupos if g in cap["grupos"]]
        # nível de progresso = maior nível entre os agentes desta reserva (200 pontos por nível)
        reps = [int(r.get("valor") or 0) for r in (self.estado or {}).get("reputacao") or []
                if self.nivel() and self.nivel() in (r.get("mapa") or "")]
        cap["nivel"] = min(5, max(reps, default=0) // 200)
        # nível com cada agente (os contratos do Earl no estilo de um agente seguem esse nível)
        cap["agentes_nivel"] = {r.get("vendedor"): min(5, int(r.get("valor") or 0) // 200)
                                for r in (self.estado or {}).get("reputacao") or []
                                if r.get("vendedor") and self.nivel() and self.nivel() in (r.get("mapa") or "")}
        # avistamentos desta reserva (para o "troféu fugitivo")
        cap["avistamentos"] = [dict(a, especie_nome=nome_especie(a.get("especie")))
                               for a in (self.dados.get("avistamentos") or [])[-600:]
                               if a.get("pos") and a.get("reserva") == self.nivel()]
        # zonas ainda não descobertas por grupo (contrato de reconhecimento) e se há predador para "limpeza de corredor"
        try:
            zs = self.zonas()
            falt = {}
            for z in zs:
                if not z.get("descoberta"):
                    falt[z.get("grupo")] = falt.get(z.get("grupo"), 0) + 1
            cap["zonas_faltando"] = falt
            cap["corredor"] = any(g in missoes.PREDADORES for g in grupos) and any(z.get("descoberta") for z in zs)
            cap["orgaos"] = any(isinstance(a.get("orgaos"), list) for a in (self.dados.get("abates") or [])[-30:])
        except Exception:
            pass
        return grupos, cap

    def _gerar_ofertas(self, n, reserva):
        try:
            grupos, cap = self.info_gerador()
            with self.lock:
                if self.reserva() != reserva:
                    return  # trocou de reserva no meio: gera de novo na próxima volta
                novas = missoes.gerar(self.dados, self.pois(), nome_grupo, grupos, cap, n)
                # do painel Manejo: plano de abate da semana e rodízio de área viram contrato de vez em quando
                try:
                    ativos = {m["titulo"] for m in self.dados["missoes"] if m.get("status") in ("oferta", "ativa")}
                    pm = manejo.painel(self.dados, self.nivel(), nome_especie, grupo_de)
                    extra = []
                    itens = [i for i in pm["plano"] if i["restam"] > 0 and i["grupo"] in grupos]
                    if itens and random.random() < 0.35:
                        extra.append(missoes.plano_abate(random.choice(itens[:3]), nome_grupo, cap.get("nivel") or 0))
                    if random.random() < 0.3:
                        extra.append(missoes.rodizio(self.zonas_cansadas(), cap.get("nivel") or 0))
                    # censo de bando pouco conhecido e controle de predadores perto de bando fraco
                    sd = self.manejo_bandos()["saude"]
                    poucos = [b for b in sd if b["n"] <= 2]
                    if poucos and random.random() < 0.3:
                        extra.append(missoes.censo_bando(random.choice(poucos), cap.get("nivel") or 0))
                    fracos = [b for b in sd if b["cor"] == "vermelho" and b.get("grupo") not in missoes.PREDADORES]
                    if fracos and any(g in missoes.PREDADORES for g in grupos) and random.random() < 0.3:
                        extra.append(missoes.controle_predadores(fracos[0], cap.get("nivel") or 0))
                    # censo do save: excesso de machos, genética fraca, pressão de predadores
                    cs = [x for x in missoes.contratos_censo(self.censo(), cap.get("nivel") or 0)
                          if x["grupo"] in grupos and x["titulo"] not in ativos]
                    if cs and random.random() < 0.35:
                        extra.append(random.choice(cs))
                    for m in extra:
                        if m and m["titulo"] not in ativos and novas:
                            novas[random.randrange(len(novas))] = m
                except Exception as e:
                    print("plano/rodízio:", e)
                espera = self.dados.get("espera_agente") or {}
                dia = self.dados.get("dia_jogo", 0)
                novas = [m for m in novas if espera.get(missoes.agente_de(m), -1) <= dia]
                # Bolsa de carne (painel Manejo): contrato do Açougueiro paga mais pela espécie que está em falta
                try:
                    dem = {}
                    for l in manejo.painel(self.dados, self.nivel(), nome_especie, grupo_de)["especies"]:
                        dem[l["grupo"]] = max(dem.get(l["grupo"], 0), l["demanda"])
                except Exception:
                    dem = {}
                # 57 e 99 (02/12): temporada do Earl (+30% na espécie da vez) e preço pelo censo
                try:
                    temp = painel.temporada(self, list(grupos))
                    fe = painel.fatores_earl(self)
                    if temp and temp["grupo"] in grupos and not any(
                            m.get("temporada") and m.get("status") in ("oferta", "ativa") for m in self.dados["missoes"]) \
                            and not any(m.get("grupo") == temp["grupo"] for m in novas) and novas:
                        extra_t = missoes.gerar(self.dados, self.pois(), nome_grupo, [temp["grupo"]], cap, 1)
                        if extra_t:
                            novas[random.randrange(len(novas))] = extra_t[0]
                    for m in novas:
                        painel.ajustar_oferta(self, m, temp, fe)
                except Exception as e:
                    print("temporada/censo no Earl:", e)
                for m in novas:
                    m["reserva"] = reserva
                    f = dem.get(m.get("grupo"))
                    fc = (getattr(self, "fator_carne", {}) or {}).get(m.get("grupo"))
                    if fc and missoes.agente_de(m) == "NPC.Vendor.Butcher":
                        f = round((f or 1.0) * fc[0], 2)
                    if f and missoes.agente_de(m) == "NPC.Vendor.Butcher" and m.get("creditos") and abs(f - 1) >= 0.05:
                        m["creditos"] = int(round(m["creditos"] * f / 10) * 10)
                        m["demanda"] = f
                self.dados["missoes"].extend(novas[:n])
                self.salvar_pendente = True
        except Exception as e:
            print("erro ao gerar contratos:", e)
        finally:
            self.gerando = False

    def enriquecer_para_contratos(self, ab):
        """Medalha (pelos pontos de troféu e as faixas da espécie), altura do tiro e zona onde o animal caiu."""
        pts = ab.get("pontos_trofeu")
        if isinstance(pts, (int, float)) and pts > 0:
            dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
            esp = ab.get("especie") or ""
            for e in dados.get("especies", []):
                t = e.get("tag") or ""
                if e.get("medalhas") and (t == esp or esp.startswith(t + ".") or t.startswith(esp + ".")):
                    ordem = {"Bronze": 1, "Silver": 2, "Gold": 3, "Diamond": 4, "Platinum": 4}
                    ab["medalha_nivel"] = max([ordem.get(k.split(".")[-1], 0) for k, v in e["medalhas"].items() if pts >= v], default=0)
                    break
        o, p = ab.get("origem") or {}, ab.get("pos") or {}
        if isinstance(o.get("z"), (int, float)) and isinstance(p.get("z"), (int, float)):
            ab["de_cima_m"] = round((o["z"] - p["z"]) / 100, 1)
        if p.get("x") is not None:
            perto = [z for z in self.zonas() if z.get("especie") == ab.get("especie") and z.get("tipo") in ("Eating", "Drinking", "Sleeping")
                     and (distancia_m(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}) or 1e9) <= 80]
            if perto:
                ab["zona_tipo"] = min(perto, key=lambda z: distancia_m(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}))["tipo"]

    def usar_tocaia(self, tag, ze=None, missao=None):
        """Põe um plano de tocaia em uso (janela da Tocaia ou missão de tocaia do Earl)."""
        pl = painel.emboscada(self, tag, zona_escolhida=ze)
        if not pl.get("ok"):
            return pl
        self.emboscada_ativa = {"criada": time.time(), "nivel": self.nivel(), "especie": tag, "especie_nome": pl["especie_nome"],
                                "zona": pl["zona"], "espera": pl["espera"], "sair": pl.get("sair_usar") or pl["sair"], "chegada": pl["chegada"],
                                "viagem": (pl.get("viagem_rapida") or {}).get("nome"),
                                "rota": pl["rota"], "origem": pl["origem"], "vento_para": pl["vento_para"],
                                "metros": pl["metros"], "passos": pl["passos"], "calc_em": time.time(), "vem_de": pl.get("vem_de"),
                                "missao": missao}
        self.dados["emboscada"] = self.emboscada_ativa     # guardada: o plano continua depois de atualizar o app
        self.salvar_pendente = True
        self._emb_jogo_em = 0
        return pl

    # ------------------------------------------------------------ 02/12: missões de tocaia do Earl (opção 2)
    def oferecer_tocaia_earl(self):
        """O Earl oferece sozinho uma missão de tocaia quando o jogo mostra (até 750 m) um animal que vale o serviço.
        Lê o alvo antes (censo do save: sexo, idade, potencial; manejo; defeso; licença) e monta o local pelo
        planejador da tocaia, com todas as regras. Uma por vez por reserva; nova no mínimo 10 min depois."""
        d, agora = self.dados, time.time()
        if self.cfg.get("missao_tocaia_earl", True) is False or not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        if agora - getattr(self, "_toc_earl_olhou", 0) < 45:
            return
        self._toc_earl_olhou = agora
        r = self.reserva()
        abatidos = {str(a.get("id")) for a in (d.get("abates") or [])[-400:]}
        abertas = []
        for m in d["missoes"]:
            if not m.get("tocaia_earl") or m.get("urgente") or m["status"] not in ("oferta", "ativa"):
                continue
            alvo = str((m.get("cond") or {}).get("alvo_id"))
            vencida = m["status"] == "oferta" and agora - m.get("criada", agora) > 1200
            if alvo in abatidos or vencida or self.dia_jogo_passou(m):
                m["status"], m["expirou"] = "abandonada", True
                if alvo in abatidos:
                    m["motivo_fim"] = "o alvo foi abatido por outro motivo antes da missão"
                self.salvar_pendente = True
                continue
            if m.get("reserva") == r:
                abertas.append(m)
        if abertas or agora - d.get("tocaia_earl_ultima", 0) < 600:
            return
        pop = self.pop_aqui()
        pos = (self.estado or {}).get("pos")
        if not pop or not isinstance(pos, dict):
            return
        try:
            vivos = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
        except Exception:
            return
        maiores = populacao._maiores(pop)
        defeso = (d.get("defeso") or {}).get(self.nivel())
        reservados = self._alvos_reservados()
        cands = []
        for a in vivos:
            if not isinstance(a.get("x"), (int, float)) or str(a.get("id")) in abatidos or str(a.get("id")) in reservados:
                continue
            if (distancia_m(pos, {"x": a["x"], "y": a["y"], "z": pos.get("z", 0)}) or 1e9) > 750:
                continue
            esp = a.get("especie") or ""
            info = pop["animais"].get(int(a["id"])) if str(a.get("id")).isdigit() else None
            if not info or info["especie"] != esp:
                continue                                   # sem o alvo no censo, não há missão (lê o alvo antes)
            chave, _ = grupo_de(esp)
            if chave in missoes.PEQUENOS:
                continue
            fx = populacao.faixa(info["idade_dias"], maiores.get(esp))
            if fx == "jovem":
                continue
            et = populacao.etiqueta(pop, a["id"], None, esp)
            if (et or {}).get("papel") == "proteger":
                continue                                   # o melhor macho do bando fica (fiscal do manejo)
            sexo_nome = "macho" if info["sexo"] == 0 else "fêmea"
            if censo.infracao(pop, {"sexo": info["sexo"], "sexo_nome": sexo_nome, "especie": esp}, et):
                continue
            if censo.defeso_ativo(defeso, esp, d.get("dia_jogo", 0)):
                continue
            lic = painel.licenca_ficha(self, esp) or {}
            sem_lic = lic and not lic.get("ilimitada") and (not lic.get("tem") or lic.get("restam") == 0)
            if sem_lic and not lic.get("comprar_aqui"):
                continue                                   # sem licença e sem como comprar aqui
            pot = info.get("potencial") or 0
            if chave in missoes.PREDADORES:
                tipo, nota = "predador", 2.0 + pot
            elif info["sexo"] == 0 and fx == "velho" and pot >= 0.7:
                tipo, nota = "trofeu", 3.0 + pot + (info.get("chifre") or 0) * 0.5
            elif (et or {}).get("papel") == "abater":
                tipo, nota = "descarte", 2.0
            else:
                continue
            cands.append((nota, a, info, tipo, chave, fx))
        if not cands:
            return
        cands.sort(key=lambda t: -t[0])
        for nota, a, info, tipo, chave, fx in cands[:3]:
            esp = a["especie"]
            zs = [z for z in self.zonas() if z.get("especie") == esp]
            if not zs:
                continue
            # 02/12 (usuário): o jogo diz para onde o bicho anda (trechos até a zona). A missão só sai com ele INDO
            # para uma zona, a 150 m ou mais dela; o aviso diz a distância. Sem a leitura do jogo (mod antigo), o rumo.
            z, dzz = None, None
            if painel.tem_leitura_destino(self, a["id"]):
                zi = painel.indo_para(self, a["id"], esp)
                if zi is not None:
                    dzz = math.hypot(zi["x"] - a["x"], zi["y"] - a["y"]) / 100
                    if 150 <= dzz <= 900:
                        z = zi
            else:
                indo = []
                for zz in zs:
                    d_ = math.hypot(zz["x"] - a["x"], zz["y"] - a["y"]) / 100
                    mv = painel._movimento(self, a["id"], zz)
                    if 200 <= d_ <= 900 and mv and mv[1] >= 0.3:
                        indo.append((d_ / mv[1], zz, d_))
                if indo:
                    _, z, dzz = min(indo, key=lambda t: t[0])
            if z is None:
                continue                                   # não está indo para nenhuma zona: sem missão
            pl = painel.emboscada(self, esp, zona_escolhida={"x": z["x"], "y": z["y"]})
            if pl.get("ok") and pl.get("medindo"):
                self._toc_earl_olhou = agora - 30          # o mod está medindo relevo/visão: tenta de novo em ~15 s
                return
            if not pl.get("ok") or (pl["espera"].get("visao") or {}).get("nota", 0) < 0.55:
                continue                                   # regra da tocaia: só ponto com boa visão
            if pl.get("cruza"):
                continue                                   # 02/12: a rota cruzaria o caminho de um bicho: espantaria
            m = missoes.tocaia_earl(tipo, info, a, pl, nome_especie(esp) or esp, chave, fx,
                                    populacao.classe(info["idade_dias"], esp, maiores.get(esp)), self.dados.get("dia_jogo", 0))
            m["reserva"] = r
            conf = missoes.confianca_earl(d["missoes"])
            if conf["mult"] > 1:                       # 02/12: quanto mais o Earl confia, melhor ele paga
                m["creditos"] = round(m["creditos"] * conf["mult"] / 10) * 10
                m["bonus_confianca"] = conf["nome"]
            zn = (pl.get("zona") or {}).get("tipo_nome") or NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo") or "")
            m["indo"] = {"dist": round(dzz), "zona": zn.lower()}
            al_ = m.get("alvo") or {}
            quem = " ".join(x for x in ((nome_especie(esp) or esp).lower(), al_.get("sexo"), al_.get("idade")) if x)
            m["aviso"] = (f"O Earl tem uma tocaia: {quem} a {round(dzz)} m da zona de "
                          f"{zn.lower()} e indo para ela. Veja o plano antes de aceitar.")
            d["missoes"].append(m)
            d["tocaia_earl_ultima"] = agora
            self.salvar_pendente = True
            # 02/12 (usuário): oferta de tocaia comum sem voz nem som; ele lê o plano e decide
            self.avisar(m["aviso"], titulo="Missão de tocaia do Earl", sub=pl["especie_nome"], icone="trilha", falar=False)
            return

    def corrigir_missoes_tocaia(self):
        """02/12: missão de tocaia que não contou porque o ponto mudou na hora do tiro (regra antiga do "tiro do
        ponto de espera", tirada a pedido do usuário). Se o alvo foi abatido depois de aceitar, a missão conta e paga."""
        if getattr(self, "_toc_corrigidas", False):
            return
        self._toc_corrigidas = True
        for m in self.dados.get("missoes") or []:      # 02/12: círculo da tocaia maior (40 → 100 m)
            loc = m.get("local") or {}
            if m.get("status") in ("oferta", "ativa") and loc.get("nome") == "Ponto sugerido da tocaia" and loc.get("raio_m", 0) < missoes.RAIO_TOCAIA_M:
                loc["raio_m"] = missoes.RAIO_TOCAIA_M
                self.salvar_pendente = True
        abates = {str(a.get("id")): a for a in self.dados.get("abates") or []}
        for m in self.dados.get("missoes") or []:
            if not m.get("tocaia_earl") or m.get("status") != "abandonada" or "fora do ponto" not in str(m.get("motivo_fim") or ""):
                continue
            ab = abates.get(str((m.get("cond") or {}).get("alvo_id")))
            if ab and (ab.get("ts") or 0) >= (m.get("aceita_em") or 1e18):
                m["status"], m["progresso"], m["concluida_em"] = "concluida", m.get("meta", 1), time.time()
                m["contados"] = [f"abate_confirmado:{ab.get('id')}"]
                m.pop("expirou", None)
                m["corrigida"] = "o ponto da tocaia mudou na hora do tiro"
                (m.get("cond") or {}).pop("de_onde", None)
                self.salvar_pendente = True
                print("missão de tocaia corrigida:", m.get("titulo"))

    # ------------------------------------------------------------ 02/12: missão URGENTE do veterano (taxidermia)
    def _onde_esta(self, pop, info, abatidos):
        """Onde procurar o animal: (pos, texto). Ao vivo (até 750 m) > último lugar visto pelo app > último lugar
        onde o bando dele foi visto > avistamento no binóculo. None se ninguém sabe."""
        id_ = str(info["id"])
        try:
            vivos = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
        except Exception:
            vivos = []
        a = next((x for x in vivos if str(x.get("id")) == id_ and isinstance(x.get("x"), (int, float))), None)
        if a:
            return {"x": a["x"], "y": a["y"]}, "onde ele está agora", True
        dia = self.dados.get("dia_jogo", 0)
        uv = (self.dados.get("ultimo_visto") or {}).get(self.nivel()) or {}
        if id_ in uv:
            x, y, d0 = uv[id_]
            return {"x": x, "y": y}, ("onde ele foi visto hoje" if d0 == dia else f"onde ele foi visto no dia {d0}"), False
        avs = [x for x in self.dados.get("avistamentos") or [] if str(x.get("id")) == id_ and isinstance(x.get("pos"), dict)
               and x.get("reserva") == self.nivel()]
        if avs:
            u = avs[-1]
            return u["pos"], f"onde você marcou ele no dia {u.get('dia')}", False
        membros = [str(b["id"]) for b in (populacao.bando_de(pop, info["id"], info["especie"]) or []) if b["id"] != info["id"]]
        vistos = [(uv[k][2], uv[k]) for k in membros if k in uv]
        if vistos:
            d0, (x, y, _) = max(vistos, key=lambda t: t[0])
            return {"x": x, "y": y}, f"onde o bando dele foi visto no dia {d0}", False
        return None, None, False

    def missao_veterano_urgente(self):
        """Troféu (potencial ≥ 85%, regra de 02/12 21h48) que já é veterano no censo do save: o Earl manda
        uma missão urgente para abater e empalhar, onde quer que ele esteja. Uma por vez por reserva. Acompanha:
        vence se ele morrer de velhice (some do censo) e marca a tocaia quando ele aparece perto de você."""
        d, agora = self.dados, time.time()
        if self.cfg.get("missao_tocaia_earl", True) is False or not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        if agora - getattr(self, "_vet_olhou", 0) < 60:
            return
        self._vet_olhou = agora
        pop, r = self.pop_aqui(), self.reserva()
        if not pop:
            return
        abatidos = {str(a.get("id")) for a in d.get("abates") or []}
        aberta = None
        for m in d["missoes"]:
            if not m.get("urgente") or m.get("reserva") != r or m["status"] not in ("oferta", "ativa"):
                continue
            if ((m.get("alvo") or {}).get("potencial") or 0) < missoes.VETERANO_MIN * 100:
                # regra nova (85%+): o Earl retira a missão que saiu pela regra antiga, sem multa nem perda de confiança
                m["status"] = "recusada" if m["status"] == "oferta" else "abandonada"
                m["expirou"], m["motivo_fim"] = True, "abaixo de 85% de potencial (regra nova)"
                self.salvar_pendente = True
                continue
            alvo = (m.get("cond") or {}).get("alvo_id")
            if str(alvo) not in abatidos and int(alvo) not in pop["animais"]:
                m["status"], m["expirou"], m["motivo_fim"] = "abandonada", True, "o veterano morreu de velhice antes"
                self.salvar_pendente = True
                self.avisar(f"Tarde demais: o {nome_especie((m.get('alvo') or {}).get('especie')) or 'animal'} veterano "
                            "da missão urgente morreu de velhice. A tocaia acabou.", titulo="Missão urgente perdida", icone="trilha", falar=True)
                continue
            if self.dia_jogo_passou(m):
                m["status"], m["expirou"] = "abandonada", True
                self.salvar_pendente = True
                continue
            aberta = m
        if aberta:
            # sem tocaia ainda (ninguém sabia onde ele estava): quando ele aparece perto, marca a tocaia
            if not aberta.get("tocaia") and str(aberta["cond"]["alvo_id"]) not in abatidos:
                info = pop["animais"].get(int(aberta["cond"]["alvo_id"]))
                pos, onde, ao_vivo = self._onde_esta(pop, info, abatidos) if info else (None, None, False)
                z = painel.zona_do_alvo(self, info["id"], info["especie"])[0] if (info and ao_vivo) else None
                if z is not None:
                    pl = painel.emboscada(self, info["especie"], zona_escolhida={"x": z["x"], "y": z["y"]})
                    if pl.get("ok"):
                        aberta["tocaia"] = {"especie": info["especie"], "zona": {"x": z["x"], "y": z["y"]}}
                        aberta["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0,
                                           "nome": "Ponto sugerido da tocaia", "raio_m": missoes.RAIO_TOCAIA_M}
                        self.salvar_pendente = True
                        if aberta["status"] == "ativa":
                            # 03/12 (usuário): missão do veterano aceita sem zona ainda: marcou a tocaia → resumo da zona por voz
                            self.usar_tocaia(info["especie"], aberta["tocaia"]["zona"], missao=aberta["id"])
                            txt = painel.resumo_zona_veterano(self, aberta)
                            if txt:
                                self.avisar("Tocaia do veterano marcada. " + txt, titulo="Tocaia do veterano", icone="trilha", falar=True)
            return
        maiores = populacao._maiores(pop)
        feitos = set(str(x) for x in d.get("veteranos_missao") or []) | self._alvos_reservados(so_campanha=True)
        cands = []
        for a in pop["animais"].values():
            id_ = str(a["id"])
            if id_ in abatidos or id_ in feitos:
                continue
            chave, _ = grupo_de(a["especie"])
            if chave in missoes.PEQUENOS:
                continue
            if populacao.classe_idx(a["idade_dias"], a["especie"], maiores.get(a["especie"])) != 5:
                continue                                   # só Veterano
            # 02/12 21h48 (usuário): só potencial de 85% para cima (saiu um bisão de 42% por ser top 3 da espécie)
            if (a.get("potencial") or 0) < missoes.VETERANO_MIN:
                continue
            # 02/12 (usuário): sai mesmo em defeso: troféu veterano é exceção à regra
            cands.append(((a.get("lendario") and 1 or 0), a.get("potencial") or 0, a))
        if not cands:
            return
        cands.sort(key=lambda t: (t[0], t[1]), reverse=True)
        a = cands[0][2]
        pos, onde, _ = self._onde_esta(pop, a, abatidos)
        pl = None
        # 02/12 (usuário): a tocaia só é marcada na zona para onde o jogo mostra ele indo (ou onde ele está parado);
        # sem isso, a missão sai sem tocaia e o app marca quando ele começar a andar para uma zona
        z, _motivo = painel.zona_do_alvo(self, a["id"], a["especie"])
        if z is not None:
            pl_ = painel.emboscada(self, a["especie"], zona_escolhida={"x": z["x"], "y": z["y"]})
            pl = pl_ if pl_.get("ok") else None
        preco = (self.dados_especie_jogo(a["especie"]) or {}).get("preco_taxidermia")
        m = missoes.veterano_urgente(a, nome_especie(a["especie"]) or a["especie"], grupo_de(a["especie"])[0], onde or "", pl,
                                     d.get("dia_jogo", 0), preco if isinstance(preco, (int, float)) and preco > 0 else None)
        m["reserva"] = r
        d["missoes"].append(m)
        d.setdefault("veteranos_missao", []).append(a["id"])
        self.salvar_pendente = True
        self.avisar(m["aviso"], titulo="Missão urgente do Earl", sub=nome_especie(a["especie"]), icone="trilha", falar=True)

    # ------------------------------------------------------------ 02/12: campanha do Earl (item 11 da lista)
    def _alvos_reservados(self, so_campanha=False):
        """ids que já são alvo de campanha (e, se não só_campanha, de missão urgente) em aberto."""
        out = set()
        for m in self.dados.get("missoes") or []:
            if m.get("status") not in ("oferta", "ativa"):
                continue
            c = m.get("cond") or {}
            if m.get("campanha_earl") and c.get("campanha_alvo") is not None:
                out.add(str(c["campanha_alvo"]))
            elif not so_campanha and m.get("urgente") and c.get("alvo_id") is not None:
                out.add(str(c["alvo_id"]))
        return out

    def _rei_candidatos(self, pop, abatidos, conf, especie=None):
        """Machos adultos/maduros (ainda não veteranos: há tempo para as 4 etapas) que valem uma campanha."""
        d = self.dados
        maiores = populacao._maiores(pop)
        defeso = (d.get("defeso") or {}).get(self.nivel())
        feitos = set(str(x) for x in d.get("campanha_feitos") or []) | self._alvos_reservados() \
            | set(str(x) for x in d.get("veteranos_missao") or [])
        esp_zonas = {z.get("especie") for z in self.zonas()}
        cands = []
        for a in pop["animais"].values():
            id_ = str(a["id"])
            if id_ in abatidos or id_ in feitos or a.get("sexo") != 0:
                continue
            if especie and a["especie"] != especie:
                continue
            chave, _ = grupo_de(a["especie"])
            if chave in missoes.PEQUENOS:
                continue
            ci = populacao.classe_idx(a["idade_dias"], a["especie"], maiores.get(a["especie"]))
            if ci not in (3, 4):
                continue
            pot = a.get("potencial") or 0
            top3 = False
            try:
                dq = censo.destaque(pop, a["id"], a["especie"])
                top3 = bool(dq and dq.get("posicao") and dq["posicao"] <= 3)
            except Exception:
                pass
            # Parceiro em diante: só os melhores (lendário, 80%+ ou top 3); antes, 70%+. Top 3 de reserva pequena
            # pode ser bicho fraco: precisa de 60% no mínimo
            ok = a.get("lendario") or pot >= (0.8 if conf["nivel"] >= 2 else 0.7) or (top3 and pot >= 0.6)
            if not ok or censo.defeso_ativo(defeso, a["especie"], d.get("dia_jogo", 0)):
                continue
            # a licença não barra a campanha (dura dias: dá tempo de comprar); a etapa da tocaia lembra se faltar
            nota = (2 if a.get("lendario") else 0) + (1 if top3 else 0) + pot + (a.get("chifre") or 0) * 0.3 \
                + (0.5 if a["especie"] in esp_zonas else 0)
            cands.append((nota, a, ci))
        cands.sort(key=lambda t: -t[0])
        return cands

    def _zona_do_rei(self, m, pop, abatidos):
        """Zona da tocaia da campanha: 02/12 primeiro para onde o jogo mostra ele indo (ou onde está parado);
        senão a zona da espécie mais perto de onde ele foi visto no estudo (a que mais se repete); sem estudo, a mais
        perto de onde ele está ou foi visto. Devolve (zona, horas_vistas)."""
        esp = (m.get("alvo") or {}).get("especie")
        zj = painel.zona_do_alvo(self, (m.get("alvo") or {}).get("id"), esp)[0]
        if zj is not None:
            return zj, sorted({int(v["hora"]) for v in m.get("estudo_vistos") or [] if isinstance(v.get("hora"), (int, float))})
        zs = [z for z in self.zonas() if z.get("especie") == esp]
        if not zs:
            return None, []
        votos, horas = {}, []
        for v in m.get("estudo_vistos") or []:
            p = v.get("pos")
            if isinstance(p, dict) and isinstance(p.get("x"), (int, float)):
                z = min(zs, key=lambda z: math.hypot(z["x"] - p["x"], z["y"] - p["y"]))
                if math.hypot(z["x"] - p["x"], z["y"] - p["y"]) / 100 <= 400:
                    k = (z["x"], z["y"])
                    votos[k] = votos.get(k, 0) + 1
                    if isinstance(v.get("hora"), (int, float)):
                        horas.append(int(v["hora"]))
        if votos:
            k = max(votos, key=votos.get)
            return next(z for z in zs if (z["x"], z["y"]) == k), sorted(set(horas))
        info = pop["animais"].get(int(m["alvo"]["id"])) if pop and str(m["alvo"]["id"]).isdigit() else None
        try:
            pos = self._onde_esta(pop, info, abatidos)[0] if info else None
        except Exception as e:
            print("onde está o rei:", e)
            pos = None
        if not pos:
            return None, []
        return min(zs, key=lambda z: math.hypot(z["x"] - pos["x"], z["y"] - pos["y"])), []

    def campanha_earl(self):
        """Uma campanha por reserva (precisa da confiança do Earl: 3 serviços de tocaia). Vigia as falhas:
        - o rei some do censo (morreu, o jogo trocou o bando): depois de 5 min sumido, troca pelo sucessor da mesma
          espécie (recomeça no rastro, +10%); sem sucessor, fecha pagando o que já foi feito, sem perder confiança;
        - o rei fica veterano no meio: pula o estudo e vai direto para a tocaia (e a missão urgente não duplica);
        - abatido antes da hora: conta e pula para o troféu (missoes.conta_campanha);
        - não empalhou em 2 dias do jogo depois do abate: fecha sem o troféu (paga sem a taxidermia);
        - perto de você (até 750 m) no rastro ou no estudo: avisa por voz, no máximo a cada 10 min;
        - entrou na tocaia: marca a zona que ele frequenta (aprendida no estudo) e os horários em que foi visto."""
        d, agora = self.dados, time.time()
        if self.cfg.get("missao_tocaia_earl", True) is False or not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        if agora - getattr(self, "_camp_olhou", 0) < 60:
            return
        self._camp_olhou = agora
        pop, r = self.pop_aqui(), self.reserva()
        if not pop:
            return
        abatidos = {str(a.get("id")) for a in d.get("abates") or []}
        conf = missoes.confianca_earl(d["missoes"])
        dia = d.get("dia_jogo", 0)
        maiores = populacao._maiores(pop)
        aberta = None
        for m in d["missoes"]:
            if not m.get("campanha_earl") or m.get("reserva") != r or m["status"] not in ("oferta", "ativa"):
                continue
            aberta = m
            alvo = str(m["alvo"]["id"])
            nome = (nome_especie(m["alvo"]["especie"]) or "animal").lower()
            et = m.get("etapas") or []
            et_nome = et[m.get("etapa", 0)]["nome"] if et else ""
            # oferta: o rei já não está disponível (abatido fora da campanha ou sumiu) → o Earl retira a oferta
            if m["status"] == "oferta":
                if alvo in abatidos or (alvo.isdigit() and int(alvo) not in pop["animais"]):
                    m["status"], m["expirou"], m["motivo_fim"] = "recusada", True, "o alvo não está mais disponível"
                    self.salvar_pendente = True
                    aberta = None
                continue
            vivo_censo = alvo.isdigit() and int(alvo) in pop["animais"]
            # 1) sumiu do censo antes de ser abatido
            if not vivo_censo and alvo not in abatidos and et_nome != "Troféu":
                if not m.get("sumiu_desde"):
                    m["sumiu_desde"] = agora
                    continue
                if agora - m["sumiu_desde"] < 300:
                    continue
                d.setdefault("campanha_feitos", []).append(m["alvo"]["id"])
                cs = self._rei_candidatos(pop, abatidos, conf, especie=m["alvo"]["especie"])
                if cs and m.get("sucessores", 0) < 2:
                    _, a, ci = cs[0]
                    preco = (self.dados_especie_jogo(a["especie"]) or {}).get("preco_taxidermia")
                    novo = missoes.campanha_earl(a, nome_especie(a["especie"]) or a["especie"], grupo_de(a["especie"])[0],
                                                 populacao.CLASSES[ci], dia, preco if isinstance(preco, (int, float)) and preco > 0 else None,
                                                 conf["mult"] * 1.1, sucessor_de=alvo)
                    for k in ("cond", "etapas", "etapa", "alvo", "fala", "descricao", "meta", "creditos", "estudo_vistos"):
                        m[k] = novo[k]
                    m.update({"progresso": 0, "contados": [], "etapa_desde": agora, "sucessores": m.get("sucessores", 0) + 1})
                    for k in ("sumiu_desde", "tocaia", "local", "pulou", "veterano"):
                        m.pop(k, None)
                    self.avisar(f"O {nome} da campanha sumiu da reserva. O Earl achou outro: {novo['alvo']['sexo']}, "
                                f"potencial {novo['alvo']['potencial']}%. A campanha recomeça do rastro.",
                                titulo="Campanha: novo alvo", sub=nome_especie(a["especie"]), icone="trilha")
                else:
                    feitas = m.get("etapa", 0)
                    m["parcial"] = True
                    m["creditos"] = round((m.get("creditos") or 0) * 0.25 * feitas / 10) * 10
                    m["reputacao"] = 20 * feitas
                    m["motivo_fim"] = f"o {nome} sumiu da reserva (o Earl pagou as etapas feitas)"
                    if feitas:
                        m["status"], m["concluida_em"] = "concluida", agora
                    else:
                        m["status"], m["expirou"] = "abandonada", True
                    self.avisar(f"O {nome} da campanha sumiu da reserva. "
                                + (f"O Earl pagou as {feitas} etapas feitas, sem perder a confiança." if feitas else "Sem culpa sua: a campanha foi cancelada."),
                                titulo="Campanha encerrada", icone="trilha")
                self.salvar_pendente = True
                continue
            m.pop("sumiu_desde", None)
            info = pop["animais"].get(int(alvo)) if vivo_censo else None
            # 2) ficou veterano: pode morrer de velhice → vai direto para a tocaia
            if info and not m.get("veterano") and populacao.classe_idx(info["idade_dias"], info["especie"], maiores.get(info["especie"])) == 5:
                m["veterano"] = True
                d.setdefault("veteranos_missao", []).append(info["id"])
                idx = next((k for k, e in enumerate(et) if e["cond"].get("alvo_id")), None)
                if idx is not None and m.get("etapa", 0) < idx:
                    missoes.ir_para_etapa(m, idx)
                    m.pop("tocaia", None)
                self.avisar(f"O {nome} da campanha ficou veterano e pode morrer de velhice. O Earl mandou pular o estudo: "
                            "agora é a tocaia.", titulo="Campanha: urgente", sub=nome_especie(info["especie"]), icone="trilha")
                self.salvar_pendente = True
            et_nome = et[m.get("etapa", 0)]["nome"] if et else ""
            # 3) troféu: 2 dias do jogo sem empalhar → fecha sem o troféu
            if et_nome == "Troféu":
                m.setdefault("trofeu_desde_dia", dia)
                if dia - m["trofeu_desde_dia"] >= 2:
                    m["sem_trofeu"] = True
                    m["creditos"] = max(0, (m.get("creditos") or 0) - int(m.get("taxidermia_paga") or 0))
                    m["status"], m["concluida_em"] = "concluida", agora
                    m["motivo_fim"] = "fechada sem o troféu (não empalhou em 2 dias do jogo)"
                    d.setdefault("campanha_feitos", []).append(m["alvo"]["id"])
                    self.avisar(f"Campanha do {nome} fechada sem o troféu: passaram 2 dias sem empalhar. O Earl pagou o abate.",
                                titulo="Campanha encerrada", icone="trilha")
                    self.salvar_pendente = True
                continue
            # 4) tocaia: lembra da licença (uma vez) e marca a zona que ele frequenta
            if et_nome == "Tocaia" and not m.get("aviso_licenca"):
                lic = painel.licenca_ficha(self, m["alvo"]["especie"]) or {}
                if lic and not lic.get("ilimitada") and (not lic.get("tem") or lic.get("restam") == 0):
                    m["aviso_licenca"] = agora
                    self.avisar(f"Antes da tocaia do {nome}: você está sem licença dessa espécie. Compre no agente para não levar multa.",
                                titulo="Campanha: licença", sub=nome_especie(m["alvo"]["especie"]), icone="trilha")
            if et_nome == "Tocaia" and not m.get("tocaia"):
                z, horas = self._zona_do_rei(m, pop, abatidos)
                if z:
                    pl = painel.emboscada(self, m["alvo"]["especie"], zona_escolhida={"x": z["x"], "y": z["y"]})
                    if pl.get("ok") and pl.get("medindo"):
                        self._camp_olhou = agora - 45
                        continue
                    if pl.get("ok"):
                        m["tocaia"] = {"especie": m["alvo"]["especie"], "zona": {"x": z["x"], "y": z["y"]}}
                        m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da tocaia", "raio_m": missoes.RAIO_TOCAIA_M}
                        m["horas_vistas"] = horas
                        if not getattr(self, "emboscada_ativa", None):
                            self.usar_tocaia(m["alvo"]["especie"], m["tocaia"]["zona"], missao=m["id"])
                        hs = ", ".join(f"{h}h" for h in horas)
                        self.avisar(f"Estudo do {nome} feito: ele frequenta a zona de {(z.get('tipo_nome') or NOME_ZONA_TIPO.get(z.get('tipo')) or 'necessidade').lower()}"
                                    + (f" (visto às {hs})" if hs else "") + ". O Earl marcou a tocaia.",
                                    titulo="Campanha: tocaia", sub=nome_especie(m["alvo"]["especie"]), icone="trilha")
                        self.salvar_pendente = True
            # 5) rastro/estudo: o rei está perto de você
            if et_nome in ("Rastro", "Estudo") and agora - m.get("aviso_perto", 0) > 600:
                pos = (self.estado or {}).get("pos")
                try:
                    vivos = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
                except Exception:
                    vivos = []
                a = next((x for x in vivos if str(x.get("id")) == alvo and isinstance(x.get("x"), (int, float))), None)
                if a and isinstance(pos, dict):
                    dm = math.hypot(a["x"] - pos["x"], a["y"] - pos["y"]) / 100
                    if dm <= 750:
                        m["aviso_perto"] = agora
                        lado = painel._rumo_nome(painel._rumo_bussola(pos, a))
                        self.avisar(f"O {nome} da campanha está a {round(dm / 10) * 10} metros, para o {lado}. Marque ele no binóculo.",
                                    titulo=f"Campanha: {et_nome.lower()}", sub=nome_especie(m["alvo"]["especie"]), icone="trilha", card=False)
        if aberta or not conf["campanha"] or agora - d.get("campanha_ultima", 0) < 1800:
            return
        cs = self._rei_candidatos(pop, abatidos, conf)
        if not cs:
            return
        _, a, ci = cs[0]
        preco = (self.dados_especie_jogo(a["especie"]) or {}).get("preco_taxidermia")
        m = missoes.campanha_earl(a, nome_especie(a["especie"]) or a["especie"], grupo_de(a["especie"])[0], populacao.CLASSES[ci],
                                  dia, preco if isinstance(preco, (int, float)) and preco > 0 else None, conf["mult"])
        m["reserva"] = r
        d["missoes"].append(m)
        d["campanha_ultima"] = agora
        self.salvar_pendente = True
        self.avisar(m["aviso"], titulo="Campanha do Earl", sub=nome_especie(a["especie"]), icone="trilha", falar=False)

    def vigiar_rumo_alvo(self):
        """02/12 (usuário: a tocaia ficou numa zona e o veterano foi para outra): missão ativa com alvo e tocaia.
        Se o jogo mostra o alvo indo para OUTRA zona da espécie:
        - você longe do ponto (> 300 m): a tocaia vai sozinha para a zona nova, com aviso por voz;
        - você no ponto ou perto (≤ 300 m): não mexe (regra: o ponto não muda com você chegando), avisa por voz e
          deixa o botão "Mudar a tocaia para onde ele vai" na janela da Tocaia.
        Um aviso por zona nova; no máximo uma troca a cada 3 min."""
        agora = time.time()
        if agora - getattr(self, "_rumo_olhou", 0) < 10 or not self.em_reserva():
            return
        self._rumo_olhou = agora
        pos = (self.estado or {}).get("pos")
        if not isinstance(pos, dict):
            return
        for m in self.dados.get("missoes") or []:
            if m.get("status") != "ativa" or not m.get("tocaia") or m.get("reserva") not in (None, self.reserva()):
                continue
            c_ = m.get("cond") or {}
            alvo = c_.get("alvo_id") if c_.get("alvo_id") is not None else None
            if alvo is None or str(alvo) in {str(x.get("id")) for x in (self.dados.get("abates") or [])[-60:]}:
                continue
            esp = m["tocaia"].get("especie")
            z, motivo = painel.zona_do_alvo(self, alvo, esp)
            if z is None or motivo != "indo":
                continue
            atual = m["tocaia"]["zona"]
            if math.hypot(z["x"] - atual["x"], z["y"] - atual["y"]) / 100 < 50:
                m.pop("sugestao_zona", None)
                continue
            nome = (nome_especie(esp) or "o alvo").lower()
            quem = "o veterano" if m.get("urgente") else f"o {nome} da missão"
            zn = NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo") or "")
            d_alvo = None
            try:
                vivos = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
                a = next((x for x in vivos if str(x.get("id")) == str(alvo)), None)
                d_alvo = round(math.hypot(a["x"] - z["x"], a["y"] - z["y"]) / 100) if a else None
            except Exception:
                pass
            esp_pt = (m.get("local") or {})
            perto = bool(esp_pt) and math.hypot(pos["x"] - esp_pt["x"], pos["y"] - esp_pt["y"]) / 100 <= 300
            chave = (round(z["x"]), round(z["y"]))
            if perto:
                if m.get("sugestao_zona", {}).get("chave") != list(chave):
                    m["sugestao_zona"] = {"chave": list(chave), "x": z["x"], "y": z["y"], "tipo_nome": zn, "dist": d_alvo}
                    self.salvar_pendente = True
                    self.avisar(f"Atenção: {quem} está indo para outra zona, a de {zn}" + (f", a {d_alvo} metros dela" if d_alvo else "")
                                + ". Esta tocaia não deve dar certo. Na janela da Tocaia tem o botão para mudar para lá.",
                                titulo="Alvo mudou de rumo", sub=nome_especie(esp), icone="trilha", card=False)
                continue
            if agora - m.get("tocaia_mudou_em", 0) < 180:
                continue
            pl = painel.emboscada(self, esp, zona_escolhida={"x": z["x"], "y": z["y"]})
            if not pl.get("ok") or pl.get("medindo"):
                continue
            m["tocaia"] = {"especie": esp, "zona": {"x": z["x"], "y": z["y"]}}
            m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da tocaia",
                          "raio_m": missoes.RAIO_TOCAIA_M}
            m["tocaia_mudou_em"] = agora
            m.pop("sugestao_zona", None)
            if (getattr(self, "emboscada_ativa", None) or {}).get("missao") == m["id"]:
                self.usar_tocaia(esp, m["tocaia"]["zona"], missao=m["id"])
            self.salvar_pendente = True
            self.avisar(f"{quem[0].upper() + quem[1:]} está indo para a zona de {zn}" + (f", a {d_alvo} metros dela" if d_alvo else "")
                        + ". Mudei a tocaia para lá.", titulo="Tocaia mudou", sub=nome_especie(esp), icone="trilha", card=False)

    def mudar_tocaia_para_alvo(self, id_):
        """Botão "Mudar a tocaia para onde ele vai" (com você no ponto, o app não muda sozinho)."""
        with self.lock:
            m = next((x for x in self.dados.get("missoes") or [] if x.get("id") == id_), None)
            if not m or not m.get("sugestao_zona") or not m.get("tocaia"):
                return {"ok": False, "erro": "Não há outra zona sugerida para esta missão."}
            sz, esp = m["sugestao_zona"], m["tocaia"]["especie"]
            pl = self.usar_tocaia(esp, {"x": sz["x"], "y": sz["y"]}, missao=m["id"])
            if not pl.get("ok"):
                return pl
            m["tocaia"] = {"especie": esp, "zona": {"x": sz["x"], "y": sz["y"]}}
            m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da tocaia",
                          "raio_m": missoes.RAIO_TOCAIA_M}
            m["tocaia_mudou_em"] = time.time()
            m.pop("sugestao_zona", None)
            self.salvar_pendente = True
            return {"ok": True}

    def dia_jogo_passou(self, m):
        return m.get("prazo_dia") is not None and self.dados.get("dia_jogo", 0) > m["prazo_dia"]

    def acao_missao(self, acao, id_):
        with self.lock:
            m = next((x for x in self.dados["missoes"] if x["id"] == id_), None)
            if not m:
                return {"ok": False, "erro": "missão não encontrada"}
            if m.get("reserva") and m["reserva"] != self.reserva() and acao in ("aceitar", "focar"):
                return {"ok": False, "erro": f"Este contrato é da reserva {m['reserva']}. Vá até lá para usar."}
            if acao == "aceitar" and m["status"] == "oferta":
                if len(self.por_status("ativa")) >= self.cfg["missoes_ativas"]:
                    return {"ok": False, "erro": f"Você já tem {self.cfg['missoes_ativas']} contratos ativos. Abandone um antes."}
                taxa = int(m.get("taxa") or 0)
                if taxa and not m.get("taxa_paga"):
                    # como os agentes do jogo: contrato com taxa só começa depois de pagar
                    cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
                    if not self.conectado():
                        return {"ok": False, "erro": "Abra o jogo para pagar a taxa deste contrato."}
                    if cred < taxa:
                        return {"ok": False, "erro": f"A taxa deste contrato é ${taxa} e você tem ${cred}."}
                    if not self.enviar_comando([f"cobrar {taxa} tx{m['id']}"]):
                        return {"ok": False, "erro": "Não consegui cobrar a taxa agora. Tente de novo."}
                    m["taxa_paga"] = taxa
                m["status"], m["aceita_em"] = "ativa", time.time()
                if m.get("tocaia"):              # missão de tocaia do Earl: o plano entra em uso com a zona da missão
                    t_ = m["tocaia"]
                    pl_ = self.usar_tocaia(t_["especie"], t_["zona"], missao=m["id"])
                    if pl_.get("ok"):
                        m["local"] = {"x": pl_["espera"]["x"], "y": pl_["espera"]["y"], "z": 0, "nome": "Ponto sugerido da tocaia",
                                      "raio_m": missoes.RAIO_TOCAIA_M}
                if m.get("urgente"):             # 03/12 (usuário): ao aceitar a missão do veterano, resumo da zona por voz
                    txt = painel.resumo_zona_veterano(self, m) if m.get("tocaia") else None
                    self.avisar("Missão do veterano aceita. " + (txt or "Ainda não sei para qual zona ele vai: quando o jogo "
                                "mostrar, eu marco a tocaia e faço o resumo."), titulo="Missão aceita", icone="trilha", falar=True)
                if m.get("censo") and not m.get("local"):
                    loc = self.zona_provavel(m)
                    if loc:
                        m["local"] = loc
                if m.get("local"):
                    self._pino(m["local"], m["titulo"], m["id"])
            elif acao == "recusar" and m["status"] == "oferta":
                m["status"] = "recusada"
                if m.get("campanha_earl"):        # o Earl não insiste no mesmo animal
                    self.dados.setdefault("campanha_feitos", []).append((m.get("alvo") or {}).get("id"))
            elif acao == "abandonar" and m["status"] == "ativa":
                # rescisão: perde metade da reputação do contrato no agente, multa de 10% do valor
                # e o Earl não oferece contratos desse agente até o próximo dia do jogo
                agente = missoes.agente_de(m)
                perda = max(3, int(m.get("reputacao") or 0) // 2)
                multa = max(20, int(round((m.get("creditos") or 0) * 0.10)))
                cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
                linhas = [f"add_rep -{perda} ab{m['id']} {agente}"]
                if cred >= multa:
                    linhas.append(f"cobrar {multa} mu{m['id']}")
                self.enviar_comando(linhas)
                m["status"] = "abandonada"
                m["penalidade"] = {"reputacao": perda, "multa": multa if cred >= multa else 0, "agente": agente}
                if m.get("campanha_earl"):
                    self.dados.setdefault("campanha_feitos", []).append((m.get("alvo") or {}).get("id"))
                self.dados.setdefault("espera_agente", {})[agente] = self.dados.get("dia_jogo", 0) + 1
                if (self.dados.get("pino_app") or {}).get("missao") == id_:
                    self.remover_pino()
            elif acao == "focar" and m["status"] == "ativa":
                if not m.get("local"):
                    return {"ok": False, "erro": "Esta missão não tem local no mapa."}
                self._pino(m["local"], m["titulo"], m["id"])
            else:
                return {"ok": False, "erro": "ação inválida"}
            self.salvar_pendente = True
        return {"ok": True}

    # --- pinos
    def _pino(self, pos, rotulo="Pino", missao=None):
        self._pino_tirado_em = 0
        self.dados["pino_app"] = {"x": pos["x"], "y": pos["y"], "z": pos.get("z", 0), "rotulo": rotulo,
                                  "missao": missao, "ts": time.time()}
        self.enviar_comando([f"pin {pos['x']:.0f} {pos['y']:.0f} {pos.get('z', 0):.0f}"])
        self.salvar_pendente = True

    def pino(self, x, y, rotulo="Meu pino"):
        with self.lock:
            z = (self.estado.get("pos") or {}).get("z", 0)
            self._pino({"x": float(x), "y": float(y), "z": z}, rotulo)
        return {"ok": True}

    def rota_pino(self):
        """GPS: rota de carro da sua posição até o pino, pelas estradas da reserva (bridge/rotas.py)."""
        nivel = self.nivel()
        pos = self.estado.get("pos") or {}
        pj = self.estado.get("pino_jogo")
        pino = pj if isinstance(pj, dict) and pj.get("x") else self.dados.get("pino_app")
        if not (nivel and pino and pos.get("x") is not None):
            return {"ok": False}
        chave = (nivel, round(pos["x"] / 3000), round(pos["y"] / 3000), round(pino["x"] / 500), round(pino["y"] / 500))
        if getattr(self, "_rota_cache", (None,))[0] == chave:
            return self._rota_cache[1]
        try:
            mundo = (carregar_json(self.caminho(f"mapa_{nivel}.json"), {}) or {}).get("tamanho_mundo") or 1224000
            r = rotas.rota(nivel, (pos["x"], pos["y"]), (pino["x"], pino["y"]), mundo)
        except Exception as e:
            print("rota:", e)
            r = None
        res = dict(r, ok=True) if r else {"ok": False, "sem_estradas": rotas.grafo(nivel) is None}
        self._rota_cache = (chave, res)
        return res

    def vigiar_pino(self):
        """Se o pino sumiu do jogo (tirado lá dentro), tira também do app."""
        if not self.em_reserva():
            return
        tem = bool(self.estado.get("pino_jogo"))
        pa = self.dados.get("pino_app")
        if tem:
            self._pino_visto = True
        elif pa and getattr(self, "_pino_visto", False) and time.time() - (pa.get("ts") or 0) > 8:
            self.dados["pino_app"] = None
            self.salvar_pendente = True
            self._pino_visto = False

    def passar_tempo(self, horas=None, ate=None):
        if not self.em_reserva() or not self.reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        agora = self.estado.get("hora")
        if ate is not None:
            if agora is None:
                return {"ok": False, "erro": "Ainda não li o relógio do jogo. Tente de novo em alguns segundos."}
            horas = (float(ate) - float(agora)) % 24
        try:
            horas = float(horas)
        except (TypeError, ValueError):
            return {"ok": False, "erro": "Quantidade de horas inválida."}
        if horas < 0.25:
            return {"ok": False, "erro": "Já está nesse horário."}
        horas = min(horas, 23.5)
        self.enviar_comando([f"dormir {horas:.2f}"])
        return {"ok": True, "horas": round(horas, 2)}

    def remover_pino(self):
        self._pino_visto = False
        self._pino_tirado_em = time.time()   # até o jogo confirmar, o app já mostra sem pino
        self.dados["pino_app"] = None
        self.enviar_comando(["unpin"])
        self.salvar_pendente = True
        return {"ok": True}

    # --- dicas do Earl (respostas prontas, sem IA)
    def conversar(self, texto):
        texto = (texto or "").strip()[:300]
        if not texto:
            return {"ok": False}
        resposta = None
        try:      # 02/12: o Earl olha o jogo (onde você está, a zona, o bicho indo para lá, o horário) antes da dica pronta
            with self.lock:
                resposta = painel.earl_responder(self, texto)
        except Exception as e:
            print("Earl com dados do jogo:", e)
        resposta = painel.personalizar(self, resposta or missoes.dica(texto))
        with self.lock:
            agora = time.time()
            self.dados["chat"] = (self.dados["chat"] + [{"role": "user", "content": texto, "ts": agora},
                                                        {"role": "assistant", "content": resposta, "ts": agora}])[-40:]
            self.salvar_pendente = True
        return {"ok": True, "resposta": resposta}

    # --- 02/12: a conversa por voz com o Earl saiu (pedido do usuário). Limpa o que ela instalou no PC, uma vez:
    # fecha o HS3Voz e apaga %LOCALAPPDATA%\HS3Companion\voz (programa e modelo de fala, ~630 MB).
    def voz_remover(self):
        if getattr(self, "_voz_removida", False):
            return
        self._voz_removida = True
        if self.cfg.pop("voz_earl", None) is not None:
            salvar_json(CONFIG_PATH, self.cfg)
        if os.name != "nt":
            return
        pasta = os.path.join(os.environ.get("LOCALAPPDATA") or BASE_DIR, "HS3Companion", "voz")
        if not os.path.isdir(pasta):
            return

        def limpar():
            try:
                subprocess.run(["taskkill", "/IM", "HS3Voz.exe", "/F"], capture_output=True, timeout=10,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except Exception:
                pass
            time.sleep(2)
            shutil.rmtree(pasta, ignore_errors=True)
            print("voz do Earl: removida" if not os.path.isdir(pasta) else "voz do Earl: sobrou algo na pasta")
        threading.Thread(target=limpar, daemon=True).start()

    # --- voltar ao último local
    def vigiar_mortos(self):
        """Animal morto de causa natural (o jogo marca no mapa e ninguém atirou nele) vira contrato de recolher a carcaça."""
        if not self.em_reserva() or time.time() - getattr(self, "_mortos_visto", 0) < 5:
            return
        self._mortos_visto = time.time()
        arq = self.cache.json(self.caminho("mortos.json"), None)
        if not isinstance(arq, dict) or not isinstance(arq.get("mortos"), list):
            return
        d = self.dados
        carc = d.setdefault("carcacas", {})
        atuais = {str(m.get("id")): m for m in arq["mortos"] if isinstance(m, dict)}
        pos = (self.estado or {}).get("pos")
        reserva = self.reserva()
        for id_, m in atuais.items():
            if m.get("tiro") or id_ in carc:
                continue
            r = random.Random(f"carcaca{id_}")
            ang, dist = r.uniform(0, 6.283), r.uniform(5, 35) * 100     # centro da área a até 35 m do animal
            centro = (m["x"] + dist * math.cos(ang), m["y"] + dist * math.sin(ang), m.get("z", 0))
            missao = missoes.carcaca(id_, nome_especie(m.get("especie")) if m.get("especie") else None, centro)
            missao["reserva"] = reserva
            d["missoes"].append(missao)
            carc[id_] = {"x": m["x"], "y": m["y"], "missao": missao["id"], "ts": time.time()}
            self.carcaca_nova = {"id": missao["id"], "ts": time.time(), "especie": missao.get("titulo")}
            self.salvar_pendente = True
        # sumiu da lista com você perto = recolhida
        for id_, c in list(carc.items()):
            if id_ in atuais or c.get("fim"):
                continue
            if pos and distancia_m(pos, {"x": c["x"], "y": c["y"], "z": pos.get("z", 0)}) is not None \
                    and distancia_m(pos, {"x": c["x"], "y": c["y"], "z": pos.get("z", 0)}) < 60:
                c["fim"] = time.time()
                avaliar_missoes(d, {"tipo": "carcaca_recolhida", "id": id_, "ts": time.time()}, reserva)
                self.salvar_pendente = True

    def arma_tem_luneta(self, arma):
        try:
            mun = (self.cache.json(self.caminho("armas.json"), None) or {}).get("municao") or {}
            nome = (arma or "").split("ID_", 1)[-1]
            anexos = mun.get(arma) or mun.get(f"DA_{nome}_StoreItem") or mun.get(f"DA_{nome}_StoreAsset")
            if anexos is None:
                return None
            tipos = {c.get("id"): c.get("tipo") or "" for c in self.catalogo()}
            return any("Scope" in tipos.get(x, "") or "Scope" in x for x in anexos)
        except Exception:
            return None

    def recontar_marcacoes(self):
        """Uma vez ao abrir: marcações feitas depois de aceitar um contrato de censo e que não contaram (erro até a v0.1.58)."""
        if getattr(self, "_recontou", False) or not self.em_reserva():
            return
        self._recontou = True
        d = self.dados
        # contratos de "linhagem" por nível (v0.1.60) saíram: genética nova é só dos agentes do jogo
        d["missoes"] = [m for m in d["missoes"] if not (m.get("genetica_nivel") and m["status"] in ("oferta", "ativa"))]
        for m in d["missoes"]:
            if m["status"] == "ativa" and (m.get("cond") or {}).get("sem_luneta"):
                for ab in d["abates"]:
                    if ab.get("ts", 0) >= m.get("aceita_em", m["criada"]) and ab.get("tem_luneta") is None:
                        ab["tem_luneta"] = self.arma_tem_luneta(ab.get("arma"))
                        avaliar_missoes(d, dict(ab, tipo="abate_confirmado"), self.reserva())
        for m in d["missoes"]:
            if m["status"] != "ativa" or not (m.get("cond") or {}).get("marcar"):
                continue
            for a in d.get("avistamentos") or []:
                if a.get("ts", 0) >= m.get("aceita_em", m["criada"]) and a.get("reserva") == self.nivel():
                    chave = grupo_de(a.get("especie"))[0]
                    avaliar_missoes(d, {"tipo": "marcado", "id": a.get("id"), "grupo": chave, "especie": a.get("especie"),
                                        "ts": a["ts"]}, self.reserva())
        self.salvar_pendente = True

    def contar_dias(self):
        """Dia do jogo contado pelo app: a hora volta de ~24 para ~0 (noite passando ou "dormir")."""
        h = (self.estado or {}).get("hora")
        if not isinstance(h, (int, float)) or not self.em_reserva():
            return
        antes = getattr(self, "_hora_antes", None)
        self._hora_antes = h
        if antes is not None and h < antes - 6:
            self.dados["dia_jogo"] = self.dados.get("dia_jogo", 0) + 1
            self.registrar_boletim()
            avaliar_missoes(self.dados, {"tipo": "dia", "id": self.dados["dia_jogo"], "ts": time.time()}, self.reserva())
            self.atualizar_fatores()
            salvar_json(DADOS_PATH, self.dados)

    def registrar_boletim(self):
        """Boletim da manhã: o resumo do dia que acabou de passar nesta reserva."""
        try:
            nv = self.nivel()
            p = manejo.painel(dict(self.dados, dia_jogo=self.dados.get("dia_jogo", 1) - 1), nv, nome_especie, grupo_de)
            b = dict(p["hoje"], reserva=nv, ts=time.time())
            if not b["abates"] and not b["avistados"]:
                return
            self.dados.setdefault("boletins", []).append(b)
            del self.dados["boletins"][:-60]
            self.boletim_novo = {"ts": b["ts"], "dia": b["dia"]}
        except Exception as e:
            print("boletim:", e)

    def mapa_manejo(self):
        """Pontos para a camada Manejo do mapa: avistamentos (calor por sexo) e abates desta reserva, últimos 7 dias."""
        with self.lock:
            nv = self.nivel()
            dia = self.dados.get("dia_jogo", 0)
            ini = dia - manejo.JANELA_DIAS + 1

            def recente(a, chave):
                d = a.get(chave)
                return d is None or d >= ini
            av = [{"x": a["pos"]["x"], "y": a["pos"]["y"], "sexo": a.get("sexo"), "especie": a.get("especie"),
                   "grupo": grupo_de(a.get("especie"))[0], "nome": nome_especie(a.get("especie")), "dia": a.get("dia")}
                  for a in (self.dados.get("avistamentos") or [])
                  if nv and a.get("reserva") == nv and a.get("pos") and a.get("especie") and recente(a, "dia")][-1500:]
            ab = [{"x": a["pos"]["x"], "y": a["pos"]["y"], "especie": a.get("especie"), "nome": a.get("especie_nome") or nome_especie(a.get("especie")),
                   "sexo": a.get("sexo_nome"), "dia": a.get("dia_jogo")}
                  for a in (self.dados.get("abates") or [])
                  if nv and a.get("reserva") == nv and isinstance(a.get("pos"), dict) and a["pos"].get("x") is not None
                  and a.get("especie") and recente(a, "dia_jogo")][-500:]
            return {"avistamentos": av, "abates": ab, "dia": dia}

    # ------------------------------------------------------------ censo do save (todos os animais da reserva)
    def pop_aqui(self, nivel=None):
        """O censo da reserva atual (ou de `nivel`), lido do save do jogo. None se ainda não leu."""
        nv = nivel or self.nivel()
        return (getattr(self, "populacao", None) or {}).get(nv) if nv else None

    def com_destaque(self, tag, id_, esp):
        """Junta à etiqueta a posição do macho na reserva (censo): TROFÉU para os 3 melhores, promessa para jovens fortes."""
        try:
            dq = censo.destaque(self.pop_aqui(), id_, esp)
        except Exception:
            dq = None
        if not dq:
            return tag
        nome = (nome_especie(esp) or "").lower()
        if dq.get("promessa"):
            return tag or {"papel": "jovem", "motivo": "promessa: jovem de potencial alto, deixe crescer", "fonte": "censo"}
        txt = f"{dq['posicao']}º melhor macho de {nome} da reserva (de {dq['de']})"
        if tag:
            if dq["posicao"] <= 10:
                return dict(tag, motivo=f"{tag.get('motivo') or ''} · {txt}".strip(" ·"))
            return tag
        if dq["posicao"] <= 3:
            return {"papel": "trofeu", "motivo": txt, "fonte": "censo"}
        return tag

    def copia_antes_atualizacao(self, ver=None):
        """02/12 (antes do Advanced Dogs de 9/12): o jogo atualizou → guarda uma cópia do save do jogo e dos dados
        do app numa pasta própria, que não é apagada com as cópias automáticas."""
        try:
            pasta = os.path.join(BASE_DIR, "copias_do_save", "antes_da_atualizacao_" + time.strftime("%Y-%m-%d_%H%M"))
            os.makedirs(pasta, exist_ok=True)
            base = os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "SaveGames")
            n = 0
            if os.path.isdir(base):
                for conta in os.listdir(base):
                    d = os.path.join(base, conta)
                    if not os.path.isdir(d):
                        continue
                    for nome in os.listdir(d):
                        if nome.lower().endswith(".sav"):
                            os.makedirs(os.path.join(pasta, conta), exist_ok=True)
                            shutil.copy2(os.path.join(d, nome), os.path.join(pasta, conta, nome))
                            n += 1
            for arq in (DADOS_PATH, CENSO_PATH, CONFIG_PATH):
                if os.path.isfile(arq):
                    shutil.copy2(arq, os.path.join(pasta, os.path.basename(arq)))
            with open(os.path.join(pasta, "LEIA.txt"), "w", encoding="utf-8") as f:
                f.write(f"Cópia feita quando o app percebeu a atualização do jogo (versão {ver or '?'}).\n"
                        "Para voltar: feche o jogo e copie os .sav para %LOCALAPPDATA%\\HS3\\Saved\\SaveGames\\<pasta>.\n")
            print(f"cópia antes da atualização: {n} saves em {pasta}")
        except Exception as e:
            print("cópia antes da atualização:", e)

    # ------------------------------------------------------------ 02/12: desligar o mod (emergência)
    def ligar_mod(self, ligar):
        """Desliga/liga o UE4SS (renomeia o dwmapi.dll da pasta do jogo). Para quando uma atualização do jogo faz o
        mod fechar o jogo: joga sem mod até a versão nova do app. Só com o jogo fechado."""
        w = instalador.win64_de(self.cfg.get("pasta_mod"))
        if not w:
            return {"ok": False, "erro": "Não achei a pasta do jogo."}
        if compat.jogo_rodando():
            return {"ok": False, "erro": "Feche o jogo primeiro (ele trava os arquivos do mod)."}
        dll, off = os.path.join(w, "dwmapi.dll"), os.path.join(w, "dwmapi.dll.desligado")
        try:
            if ligar:
                if os.path.exists(off) and not os.path.exists(dll):
                    os.replace(off, dll)
                elif not os.path.exists(dll):
                    instalador.instalar(w)
            elif os.path.exists(dll):
                os.replace(dll, off)
        except OSError as e:
            return {"ok": False, "erro": f"Não consegui: {e}"}
        self.cfg["mod_desligado"] = not ligar
        salvar_json(CONFIG_PATH, self.cfg)
        return {"ok": True, "desligado": not ligar}

    # ------------------------------------------------------------ compatibilidade com atualizações do jogo
    def vigiar_compat(self):
        """Percebe atualização do jogo (impressão do executável e dos pacotes), pede o autoteste ao mod
        dentro da reserva, lê o resultado e desliga só as funções que falharam. Também percebe o mod mudo."""
        try:
            agora = time.time()
            c = self.dados.setdefault("compat", {})
            if agora - getattr(self, "_compat_visto", 0) > 60:
                self._compat_visto = agora
                imp, ver = compat.impressao(self.cfg.get("pasta_mod"))
                if imp and imp != c.get("impressao"):
                    primeira = c.get("impressao") is None
                    c.update(impressao=imp, versao_jogo=ver, mudou_em=agora)
                    if not primeira:
                        self.copia_antes_atualizacao(ver)
                        c["precisa_reler"] = True
                        c.setdefault("historico", []).append({"ts": agora, "versao": ver})
                        del c["historico"][:-20]
                        self.aviso_app = {"texto": "O jogo foi atualizado. O app vai conferir a compatibilidade quando você entrar numa reserva "
                                                   "(Ajustes → Compatibilidade com o jogo).", "ts": agora}
                    self.salvar_pendente = True
                # mod mudo: o jogo leva minutos para carregar (intro, shaders, menu) antes de o UE4SS ligar o mod.
                # Só reclama com o jogo aberto há mais de 5 min (contados pelo app) e o mod sem escrever há 3 min.
                rodando = bool(self.cfg.get("pasta_mod")) and compat.jogo_rodando()
                if not rodando:
                    self._jogo_visto_em = None
                elif not getattr(self, "_jogo_visto_em", None):
                    self._jogo_visto_em = agora
                sem_mod = agora - (self.estado_lido_em or 0) > 180
                self.mod_mudo = rodando and sem_mod and agora - (self._jogo_visto_em or agora) > 300 and not self.cfg.get("mod_desligado")
                if self.mod_mudo and not getattr(self, "_mod_mudo_avisado", False):
                    self._mod_mudo_avisado = True
                    self.aviso_app = {"texto": "O jogo está aberto há alguns minutos, mas o mod não respondeu. Feche e abra o jogo; "
                                               "se continuar, reinstale o mod em Ajustes e use Enviar relatório.", "ts": agora, "tipo": "mod_mudo"}
                    print("compat: mod mudo com o jogo aberto")
                if not self.mod_mudo:
                    self._mod_mudo_avisado = False
                    if (getattr(self, "aviso_app", None) or {}).get("tipo") == "mod_mudo":
                        self.aviso_app = None
                # dados do jogo (diário, catálogo) lidos de novo depois da atualização
                if c.get("precisa_reler"):
                    try:
                        if os.path.getmtime(self.caminho("jogo_dados.json")) > (c.get("mudou_em") or 0):
                            c["precisa_reler"] = False
                    except OSError:
                        pass
            imp = c.get("impressao")
            if imp and self.em_reserva() and c.get("autoteste_impressao") != imp and agora - getattr(self, "_at_pedido", 0) > 120:
                if self.enviar_comando(["autoteste"]):
                    self._at_pedido = agora
            at, mt = compat.ler_autoteste(self.caminho("autoteste.json"))
            if at and mt and mt > (c.get("autoteste_mt") or 0) and mt > getattr(self, "_at_pedido", 0) - 5:
                c["autoteste_mt"] = mt
                if at.get("em_reserva"):
                    c["autoteste"], c["autoteste_impressao"] = at, imp
                    ruins = compat.ruins(c)
                    print("autoteste:", "tudo certo" if not ruins else "falhou " + ", ".join(sorted(ruins)))
                    if ruins:
                        self.aviso_app = {"texto": "Depois da atualização do jogo, algumas funções do app ficaram desligadas para não "
                                                   "dar problema: " + ", ".join(compat.NOMES.get(g, g) for g in sorted(ruins)) + ".", "ts": agora}
                        if self.cfg.get("relatos_auto", True) is True:
                            self.relatar_compat()
                    self.escrever_flag_card()
                    self._hud_txt = None
                    self.salvar_pendente = True
        except Exception as e:
            print("compat:", e)

    # restos que não são mais usados (apaga uma vez): a experiência "mapa do app no GPS e no mapa grande"
    # (cancelada em 30/11) e os arquivos de teste (dev) na pasta do mod, e os perfis do Edge da ficha antiga
    def limpar_restos(self):
        pasta = self.cfg.get("pasta_mod")
        if pasta and not self.cfg.get("restos_barraca_limpos"):
            # a tela de camuflagem como barraca (01/12, trocada pelo plano B: barraca 3D do botão do app)
            for arq in ("barracas_fisicas.txt", "barracas_recolhidas.txt", os.path.join("img", "item_barraca_viagem.png")):
                try:
                    os.remove(os.path.join(pasta, arq))
                except OSError:
                    pass
            # (já roda dentro do self.lock do ciclo: pegar o lock de novo aqui travou o app em 01/12 21:24)
            self.dados.pop("barracas_fis", None)
            self.dados.pop("barracas_recolhidas_ts", None)
            self.cfg["restos_barraca_limpos"] = True
            salvar_json(CONFIG_PATH, self.cfg)
        if not pasta or self.cfg.get("restos_dev_limpos"):
            return
        for arq in ["gps.txt", "mapa_app.txt", os.path.join("Scripts", "gps.lua"), os.path.join("Scripts", "mapa_app.lua")] + \
                [os.path.basename(x) for x in glob.glob(os.path.join(pasta, "gps_*.jpg"))]:
            try:
                os.remove(os.path.join(pasta, arq))
            except OSError:
                pass
        # (a pasta icones\\ voltou a ser usada em 01/12: barraca.png e a lona da barraca 3D; não apagar)
        # perfis do Edge do jeito antigo da ficha no jogo (foto da página /cartao; hoje a ficha é desenhada com Pillow)
        for velho in ("perfil_card", "perfil_card_b"):
            shutil.rmtree(os.path.join(BASE_DIR, velho), ignore_errors=True)
        # arquivos de teste da pasta dev do mod (sondas e leituras feitas durante o desenvolvimento, ~30 MB)
        shutil.rmtree(os.path.join(pasta, "dev"), ignore_errors=True)
        for k in ("gps_app", "gps_so_gps", "gps_fundo", "gps_zoom"):
            self.cfg.pop(k, None)
        self.cfg["restos_mapa_limpos"] = self.cfg["restos_dev_limpos"] = True
        salvar_json(CONFIG_PATH, self.cfg)

    def relatar_compat(self):
        """Manda o resultado do autoteste para quem cuida do app (relato "auto", um por versão do jogo)."""
        c = self.dados.get("compat") or {}
        inst, tok = relatos.identidade(self.cfg, lambda: salvar_json(CONFIG_PATH, self.cfg))
        r = compat.resumo(c, getattr(self, "mod_mudo", False))
        r["censo_suspeito"] = list(populacao.SUSPEITOS)
        txt = f"Compatibilidade: jogo {r.get('versao_jogo') or '?'}; " + (("falhou " + ", ".join(r["ruins"])) if r["ruins"] else "tudo certo") \
            + ("; mod mudo" if r["mod_mudo"] else "") + (("; censo estranho em " + ", ".join(r["censo_suspeito"])) if r["censo_suspeito"] else "")
        ass = "compat" + hashlib.sha1(str(c.get("impressao")).encode("utf-8")).hexdigest()[:16]
        return relatos.enviar(inst, tok, VERSAO, "auto", txt, {"compat": r, **relatos.sistema()}, ass)

    def vigiar_populacao(self):
        """Relê o save quando o jogo grava (só leitura, fora do jogo). Roda numa thread: leva ~1 s."""
        if getattr(self, "_pop_lendo", False) or time.time() - getattr(self, "_pop_visto", 0) < 20:
            return
        self._pop_visto = time.time()
        slot = self.cfg.get("slot_atual")
        try:
            arq = populacao.achar_save(slot)
            mt = os.path.getmtime(arq) if arq else None
        except Exception:
            return
        if not arq or (arq, mt) == getattr(self, "_pop_chave", None):
            return
        self._pop_lendo = True

        def ler():
            try:
                t = time.time()
                r = populacao.ler(arq)
                with self.lock:
                    if self.cfg.get("slot_atual") != slot:
                        return             # trocou de save enquanto lia: a próxima leitura é da carreira nova
                    self.populacao = r
                    self._pop_chave = (arq, mt)
                    self._mb_cache = None
                    self.registrar_censo(r)
                partes = ", ".join(f"{k} {len(v['animais'])}" for k, v in r.items())
                print(f"censo: {partes} ({time.time() - t:.1f} s)")
            except Exception as e:
                print("censo:", e)
                self._pop_chave = (arq, mt)     # não tenta de novo o mesmo arquivo
            finally:
                self._pop_lendo = False
        threading.Thread(target=ler, daemon=True).start()

    def registrar_censo(self, r):
        """Compara o save novo com o anterior: mortes (abate ou natural), animais novos e a foto do dia."""
        reg = self.dados.setdefault("censo", {})
        dia = self.dados.get("dia_jogo", 0)
        # save novo (outro jogo): quase nenhum animal em comum com o censo anterior. Não registra nada
        # (viraria uma "mortandade" com alertas, defesos e multas) e avisa para começar do zero no app.
        for res, pop in r.items():
            velho = set((reg.get(res) or {}).get("ultimo") or {})
            novo = {str(i) for i in pop["animais"]}
            if len(velho) > 50 and len(novo) > 50 and len(velho & novo) < 0.3 * min(len(velho), len(novo)):
                # não deveria acontecer (cada jogo tem a sua carreira, pela data de criação do save); por segurança não registra
                print(f"censo {res}: save com outros animais (só {len(velho & novo)} em comum); censo desta leitura ignorado")
                return
        for res, pop in r.items():
            ids = {a.get("id") for a in self.dados.get("abates") or [] if a.get("reserva") in (None, res)}
            ev = censo.registrar(reg, res, pop, dia, ids)
            censo.reclassificar(reg.get(res), ids)
            if ev:
                mortes = sum(1 for e in ev if e["tipo"] == "morte")
                print(f"censo {res}: {mortes} mortes, {len(ev) - mortes} novos")
            # o ano de manejo começa com a população do censo (base das cotas)
            ano = (self.dados.get("ano_manejo") or {}).get(res)
            if ano and not ano.get("censo_ini"):
                ano["censo_ini"] = censo.base_cotas(pop)
            try:
                rs = self._resumo_censo(res, pop)
                df = self.dados.setdefault("defeso", {}).setdefault(res, {})
                for t in censo.novos_defesos(rs.get("alertas"), df, dia):
                    print("defeso:", nome_especie(t), "até o dia", df[t]["ate"])
                # selo Reserva Modelo: paga uma vez por ano de manejo quando as 4 metas do censo batem
                sl = censo.selo(rs, missoes.PREDADORES)
                if ano and sl and sl["ok"] and not ano.get("selo_censo") and self.nivel() == res and self.em_reserva():
                    if self.enviar_comando(["add_credits 1500 selo_reserva_modelo"]):
                        ano["selo_censo"] = {"dia": dia, "ts": time.time()}
            except Exception as e:
                print("censo defeso/selo:", e)
        self.atualizar_fatores()
        CENSO_SUJO[0] = True
        self.salvar_pendente = True

    def _resumo_censo(self, res, pop):
        r = populacao.resumo(pop, nome_especie, lambda t: grupo_de(t)[0])
        r["alertas"] = censo.alertas((self.dados.get("censo") or {}).get(res), nome_especie, lambda t: grupo_de(t)[0], missoes.PREDADORES)
        return r

    def atualizar_fatores(self):
        """Preço da licença e da carne pela população da reserva atual."""
        try:
            nv = self.nivel()
            pop = self.pop_aqui(nv)
            if not pop:
                extras.FATOR_LICENCA.clear()
                self.fator_carne = {}
                return
            fs = censo.fatores(self._resumo_censo(nv, pop), (self.dados.get("defeso") or {}).get(nv),
                               self.dados.get("dia_jogo", 0), missoes.PREDADORES)
            extras.FATOR_LICENCA.clear()
            extras.FATOR_LICENCA.update({t: (v[0], v[2]) for t, v in fs.items()})
            carne = {}
            for t, v in fs.items():
                g = grupo_de(t)[0]
                carne[g] = (v[1], v[2]) if g not in carne or abs(v[1] - 1) > abs(carne[g][0] - 1) else carne[g]
            self.fator_carne = carne
            self.fatores_censo = {t: {"licenca": v[0], "carne": v[1], "motivo": v[2], "especie_nome": nome_especie(t)} for t, v in fs.items()}
        except Exception as e:
            print("fatores censo:", e)

    def zona_provavel(self, m):
        """Onde procurar o alvo de um contrato do censo: a última marcação de alguém do mesmo bando;
        se ninguém do bando foi marcado, a zona da espécie mais perto de você."""
        c = m.get("cond") or {}
        esp = c.get("especie") or c.get("sem_abate")
        if not esp or c.get("sem_abate"):
            return None
        nv = self.nivel()
        pop = self.pop_aqui(nv)
        ids = set()
        if pop and c.get("alvo_id") is not None:
            ids = {b["id"] for b in (populacao.bando_de(pop, c["alvo_id"], esp) or [])}
        elif pop and c.get("lendario"):
            for a in pop["animais"].values():
                if a["especie"] == esp and a.get("lendario"):
                    ids |= {b["id"] for b in (populacao.bando_de(pop, a["id"], esp) or [])}
        vistos = [x for x in self.dados.get("avistamentos") or []
                  if x.get("reserva") == nv and x.get("pos") and x.get("id") in ids]
        if vistos:
            p = max(vistos, key=lambda x: x.get("ts") or 0)["pos"]
            return {"x": p["x"], "y": p["y"], "z": p.get("z", 0), "rotulo": "onde o bando foi visto"}
        eu = (self.estado or {}).get("pos")
        zs = [z for z in self.zonas() if z.get("especie") == esp]
        if not zs:
            return None
        z = min(zs, key=lambda z: (distancia_m(eu, {"x": z["x"], "y": z["y"], "z": (eu or {}).get("z", 0)}) or 0) if eu else 0)
        return {"x": z["x"], "y": z["y"], "z": (eu or {}).get("z", 0), "rotulo": "zona da espécie mais perto"}

    def avist_do(self, id_, nv=None):
        """Avistamentos de um animal na reserva (índice por id, refeito só quando a lista muda:
        a tela pede a ficha de ~40 animais por segundo e a lista tem até 4.000 avistamentos)."""
        av = self.dados.get("avistamentos") or []
        nv = nv or self.nivel()
        chave = (id(av), len(av), av[-1].get("ts") if av else None, nv)
        if getattr(self, "_idx_av", (None,))[0] != chave:
            idx = {}
            for x in av:
                if x.get("reserva") == nv:
                    idx.setdefault(str(x.get("id")), []).append(x)
            self._idx_av = (chave, idx)
        return self._idx_av[1].get(str(id_), [])

    def crescimento(self, a, id_):
        """Genética do mesmo animal em marcações de dias diferentes: quanto cresceu e se já chegou ao potencial."""
        try:
            nv = self.nivel()
            vs = [x for x in self.avist_do(id_, nv) if isinstance(x.get("genetica"), (int, float))]
            g, pot = a.get("genetica"), a.get("potencial")
            if not isinstance(g, (int, float)):
                return a
            r = {}
            if vs:
                v0 = min(vs, key=lambda x: (x.get("dia") or 0, x.get("ts") or 0))
                if (self.dados.get("dia_jogo", 0) - (v0.get("dia") or 0)) >= 1 and g - v0["genetica"] >= 0.005:
                    r.update(antes=v0["genetica"], dia=v0.get("dia"), agora=g)
            if isinstance(pot, (int, float)) and pot > 0 and g >= pot - 0.01:
                r["auge"] = True
            if r:
                a["crescimento"] = r
        except Exception as e:
            print("crescimento:", e)
        return a

    def dilema_contrato(self, a, id_):
        """Animal marcado PROTEGER que é alvo de um contrato ativo: a ficha mostra os dois lados (pagamento x multa)."""
        tag = a.get("manejo") or {}
        if tag.get("papel") != "proteger" or not str(id_).isdigit():
            return
        m = next((m for m in self.dados.get("missoes") or [] if m.get("status") == "ativa"
                  and str((m.get("cond") or {}).get("alvo_id")) == str(id_)), None)
        if not m:
            return
        quem = m.get("agente_nome") or "o cliente"
        extra = (f'Alvo do contrato "{m.get("titulo") or "Contrato"}" ({quem}): paga ${m.get("creditos") or 0:,} e +{m.get("reputacao") or 0} de reputação. '
                 f"Abater custa multa de $300 do fiscal e -3 na nota de manejo. Você decide.").replace(",", ".")
        a["manejo"] = dict(tag, motivo=(((tag.get("motivo") or "").rstrip(".") + ". ") if tag.get("motivo") else "") + extra, contrato=m.get("id"))

    def enriquecer_censo(self, a, id_, esp):
        """Ficha: bando, linhagem, "já visto", PROCURADO e DEFESO (pelo censo)."""
        pop = self.pop_aqui()
        if not pop:
            return a
        try:
            info = censo.info_animal(pop, id_, esp, self.avist_do(id_))
            if info:
                a["censo"] = info
            df = censo.defeso_ativo((self.dados.get("defeso") or {}).get(self.nivel()), esp, self.dados.get("dia_jogo", 0))
            if df:
                a["manejo"] = {"papel": "defeso", "motivo": f"espécie fechada até o dia {df['ate']}: {df['motivo']}", "fonte": "censo"}
            elif str(id_).isdigit() and int(id_) in censo.procurados(pop) and (a.get("manejo") or {}).get("papel") == "abater":
                a["manejo"] = dict(a["manejo"], papel="procurado")
        except Exception as e:
            print("ficha censo:", e)
        return a

    def censo(self, nivel=None):
        pop = self.pop_aqui(nivel)
        if not pop:
            return None
        nv = nivel or self.nivel()
        r = populacao.resumo(pop, nome_especie, lambda t: grupo_de(t)[0])
        r["reserva"] = nv
        reg = (self.dados.get("censo") or {}).get(nv)
        try:
            r["alertas"] = censo.alertas(reg, nome_especie, lambda t: grupo_de(t)[0], missoes.PREDADORES)
            ef = {e["especie"]: e["delta"] for e in censo.efeito(reg, nome_especie)}
            for e in r["especies"]:
                e["delta_pot"] = ef.get(e["especie"])
            r["lendarios_vivos"] = [a for a in (censo.trofeus(pop, nome_especie) or {}).get("lendarios", [])]
            pl = censo.plano(pop, nome_especie)
            r["procurados"] = sorted(({"id": t["id"], "pot": t["pot"], "bando": t["bando"], "especie": e["especie"],
                                       "especie_nome": e["especie_nome"]} for e in pl for t in e["abater"]), key=lambda x: x["pot"])[:6]
        except Exception as e:
            print("censo alertas:", e)
            r.setdefault("alertas", [])
        return r

    def cotas_mistas(self, pop, censo_ini, abates_ano, avist, abates, inicio, fim):
        """Cota pelo censo para as espécies que o save conta; pelos avistamentos para as outras (aves, bichos pequenos)."""
        fb = manejo.cotas(avist, abates, inicio, fim, nome_especie)
        if not (pop or censo_ini):
            return fb
        cc = [x for x in censo.cotas(pop, censo_ini, abates_ano, nome_especie) if x["contados"] > 0]
        tem = {x["tag"] for x in cc}
        tudo = cc + [x for x in fb if x["tag"] not in tem]
        tudo.sort(key=lambda x: (x["situacao"] != "estourou", -x["feitos"], -x["cota"], x["nome"] or ""))
        return tudo

    def manejo_censo(self, nv):
        """Tudo do manejo que sai do censo: histórico, movimento, efeito, plano por bando, troféus, reservas."""
        pop = self.pop_aqui(nv)
        reg = (self.dados.get("censo") or {}).get(nv)
        ano = (self.dados.get("ano_manejo") or {}).get(nv) or {}
        dia = self.dados.get("dia_jogo", 0)
        out = {"historico": censo.historico(reg, nome_especie),
               "movimento_7": censo.movimento(reg, nome_especie, dia - 7),
               "movimento_ano": censo.movimento(reg, nome_especie, ano.get("inicio")),
               "efeito": censo.efeito(reg, nome_especie),
               "efeito_ano": censo.efeito(reg, nome_especie, ano.get("inicio")),
               "plano": censo.plano(pop, nome_especie) if pop else [],
               "trofeus": censo.trofeus(pop, nome_especie) if pop else None,
               "fotos": len((reg or {}).get("fotos", []))}
        dia_ = self.dados.get("dia_jogo", 0)
        out["defesos"] = [{"especie_nome": nome_especie(t), **v} for t, v in ((self.dados.get("defeso") or {}).get(nv) or {}).items() if v["ate"] >= dia_]
        out["precos"] = list((getattr(self, "fatores_censo", {}) or {}).values()) if nv == self.nivel() else []
        try:
            rs = self._resumo_censo(nv, pop) if pop else None
            out["selo"] = censo.selo(rs, missoes.PREDADORES)
            if out["selo"]:
                out["selo"]["pago"] = bool(ano.get("selo_censo"))
        except Exception as e:
            print("selo:", e)
        res = []
        for k, p in (getattr(self, "populacao", None) or {}).items():
            s = populacao.resumo(p)
            n = s["total"] or 1
            res.append({"reserva": k, "nome": extras.nome_mapa(k), "total": s["total"],
                        "bandos": s["bandos"], "especies": len(s["especies"]),
                        "pot_medio": round(sum((e["pot_medio"] or 0) * e["total"] for e in s["especies"]) / n, 3),
                        "machos": sum(e["machos"] for e in s["especies"]), "femeas": sum(e["femeas"] for e in s["especies"]),
                        "lendarios": sum(e["lendarios"] for e in s["especies"]),
                        "predadores": sum(e["total"] for e in s["especies"] if grupo_de(e["especie"])[0] in missoes.PREDADORES)})
        out["reservas"] = res
        return out

    def manejo_bandos(self):
        """Bandos desta reserva (pelos animais marcados), etiquetas abater/proteger e saúde. Cache de 5 s."""
        c = getattr(self, "_mb_cache", None)
        chave = (self.nivel(), len(self.dados.get("marcados") or {}), len(self.dados.get("abates") or []))
        if c and c[0] == chave and time.time() - c[1] < 5:
            return c[2]
        abatidos = {str(a.get("id")) for a in (self.dados.get("abates") or [])[-500:]}
        try:
            # animais: o último avistamento de cada um nos últimos 10 dias do jogo (tem posição, genética e sexo)
            dia = self.dados.get("dia_jogo", 0)
            vistos = {}
            for a in self.dados.get("avistamentos") or []:
                if a.get("reserva") == self.nivel() and a.get("id") is not None and dia - (a.get("dia") or 0) <= 10:
                    vistos[str(a["id"])] = dict(a, especie_nome=nome_especie(a.get("especie")))
            for k, m in (self.dados.get("marcados") or {}).items():
                if k in vistos and m.get("pos"):
                    vistos[k]["pos"] = m["pos"]
            bs = manejo.bandos(vistos, self.zonas(), self.nivel(), distancia_m, abatidos)
        except Exception as e:
            print("bandos:", e)
            bs = {}
        tags = manejo.etiquetas(bs)
        sd = manejo.saude(bs, (self.dados.get("saude_bandos") or {}).get(self.nivel() or "", {}), self.dados.get("dia_jogo", 0))
        r = {"bandos": bs, "etiquetas": tags, "saude": sd}
        self._mb_cache = (chave, time.time(), r)
        return r

    def cuidar_ano_manejo(self):
        """Foto diária da saúde dos bandos e, na virada do ano de manejo (30 dias do jogo), o relatório com bônus."""
        nv = self.nivel() if self.em_reserva() else None
        if not nv:
            return
        d, dia = self.dados, self.dados.get("dia_jogo", 0)
        sd = self.manejo_bandos()["saude"]
        hist = d.setdefault("saude_bandos", {}).setdefault(nv, {})
        manejo.anotar_saude(hist, sd, dia)
        anos = d.setdefault("ano_manejo", {})
        reg = anos.get(nv)
        if not reg:
            # o primeiro ano de manejo começa hoje (o que foi caçado antes não entra na cota nem na nota)
            anos[nv] = {"numero": 1, "inicio": dia, "fim": dia + manejo.ANO_DIAS - 1, "saude_ini": sd,
                        "censo_ini": censo.base_cotas(self.pop_aqui(nv))}
            self.salvar_pendente = True
            return
        if dia <= reg["fim"]:
            return
        # fechou o ano: relatório do ano que passou
        avist = [a for a in d.get("avistamentos") or [] if a.get("reserva") == nv]
        abates = [a for a in d.get("abates") or [] if a.get("reserva") == nv and reg["inicio"] <= (a.get("dia_jogo") or 0) <= reg["fim"]]
        pop = self.pop_aqui(nv)
        cot = self.cotas_mistas(pop, reg.get("censo_ini"), abates, avist, abates, reg["inicio"], reg["fim"])
        carc = sum(1 for c in d.get("carcacas_recolhidas") or [] if c.get("reserva") == nv and reg["inicio"] <= (c.get("dia_jogo") or 0) <= reg["fim"])
        rel = manejo.relatorio(reg, nv, cot, abates, carc, reg.get("saude_ini"), sd)
        rel["ts"] = time.time()
        try:
            creg = (d.get("censo") or {}).get(nv)
            rel["censo"] = censo.resumo_ano(creg, reg["inicio"], reg["fim"], nome_especie)
            if rel["censo"]:
                dp = rel["censo"]["pot_fim"] - rel["censo"]["pot_ini"]
                extra = int(max(-500, min(1000, dp * 20000)) // 10 * 10)   # +$200 por ponto de potencial médio ganho
                rel["bonus_genetica"] = extra
                rel["bonus"] = int(max(0, min(4000, rel["bonus"] + extra)))
        except Exception as e:
            print("relatório censo:", e)
        if rel["bonus"] > 0 and self.enviar_comando([f"add_credits {rel['bonus']} relatorio_manejo"]):
            rel["pago"] = True
        d.setdefault("relatorios_manejo", []).append(rel)
        del d["relatorios_manejo"][:-12]
        prox = {"numero": reg["numero"] + 1, "inicio": reg["fim"] + 1, "fim": reg["fim"] + manejo.ANO_DIAS, "saude_ini": sd,
                "censo_ini": censo.base_cotas(self.pop_aqui(nv))}
        while dia > prox["fim"]:
            prox.update(numero=prox["numero"] + 1, inicio=prox["fim"] + 1, fim=prox["fim"] + manejo.ANO_DIAS)
        anos[nv] = prox
        self.salvar_pendente = True

    def dados_manejo(self):
        with self.lock:
            nv = self.nivel() if self.em_reserva() else None
            if not nv:
                nv = next((a.get("reserva") for a in reversed(self.dados.get("avistamentos") or []) if a.get("reserva")), None)
            p = manejo.painel(self.dados, nv, nome_especie, grupo_de)
            p["cansadas"] = self.zonas_cansadas() if nv == self.nivel() else []
            p["cacar_hoje"] = manejo.o_que_cacar(p["especies"], p["plano"], getattr(self, "licencas_alerta", []))
            tags = {c["tag"] for c in p["cacar_hoje"]} or None
            p["agora"] = self.proximos_movimentos(tags) or self.proximos_movimentos()
            p["saude"] = self.manejo_bandos()["saude"] if nv == self.nivel() else []
            try:
                p["censo"] = self.censo(nv)
            except Exception as e:
                print("censo painel:", e)
                p["censo"] = None
            dj = self.dados.get("dia_jogo", 0)
            ano = (self.dados.get("ano_manejo") or {}).get(nv) or {"numero": 1, "inicio": dj, "fim": dj + manejo.ANO_DIAS - 1}
            avist = [a for a in self.dados.get("avistamentos") or [] if a.get("reserva") == nv]
            abs_ = [a for a in self.dados.get("abates") or [] if a.get("reserva") == nv]
            p["ano"] = {"numero": ano["numero"], "inicio": ano["inicio"], "fim": ano["fim"], "dia": self.dados.get("dia_jogo", 0),
                        "nota": sum(((a.get("nota_manejo") or {}).get("pontos") or 0) for a in abs_ if ano["inicio"] <= (a.get("dia_jogo") or 0) <= ano["fim"]),
                        "carcacas": sum(1 for c in self.dados.get("carcacas_recolhidas") or [] if c.get("reserva") == nv and ano["inicio"] <= (c.get("dia_jogo") or 0) <= ano["fim"])}
            abs_ano = [a for a in abs_ if ano["inicio"] <= (a.get("dia_jogo") or 0) <= ano["fim"]]
            pop = self.pop_aqui(nv)
            p["cotas"] = self.cotas_mistas(pop, ano.get("censo_ini"), abs_ano, avist, abs_, ano["inicio"], ano["fim"])
            try:
                p["censo_extra"] = self.manejo_censo(nv)
            except Exception as e:
                print("manejo censo:", e)
                p["censo_extra"] = None
            p["fiscal"] = self.cfg.get("fiscal_manejo", True)
            p["multas"] = [{"especie_nome": nome_especie(a.get("especie")), "ts": a.get("ts"), **a["multa_fiscal"]}
                           for a in reversed(abs_[-60:]) if a.get("multa_fiscal")][:6]
            p["relatorios"] = [r for r in reversed(self.dados.get("relatorios_manejo") or []) if r.get("reserva") == nv][:5]
            p["notas"] = [{"especie_nome": a.get("especie_nome"), "ts": a.get("ts"), **a["nota_manejo"]}
                          for a in reversed(abs_[-40:]) if a.get("nota_manejo")][:8]
            return p

    def vigiar_queda(self, x, y, z):
        if z is not None:
            self._vigia = {"x": x, "y": y, "z": z, "ate": time.time() + 40, "n": 0, "ultimo": time.time()}

    def cuidar_posicao(self):
        nivel = self.nivel() if self.em_reserva() else None
        agora = time.time()
        if nivel and nivel != self.estava_em and "Hub" not in nivel:
            destino = self.dados["ultima_pos"].get(nivel)
            if destino and not destino.get("solo"):
                destino = None   # posição gravada antes da v0.1.39 (podia ser no meio de uma queda)
            self.anterior = destino if destino and (distancia_m(self.estado["pos"], destino) or 0) > 150 else None
            if self.cfg.get("voltar_ao_ultimo_local") and destino and (distancia_m(self.estado["pos"], destino) or 0) > 150:
                self.teleporte = (destino, agora + 12)     # espera o mapa carregar um pouco
                self.aviso_teleporte = "Voltando ao último local em instantes…"
        self.estava_em = nivel
        if self.teleporte:
            destino, hora = self.teleporte
            if agora >= hora:
                self.enviar_comando([f"teleport {destino['x']:.0f} {destino['y']:.0f} {destino['z']:.0f}"])
                self.vigiar_queda(destino["x"], destino["y"], destino["z"])
                self.teleporte = None
                self.aviso_teleporte = None
                self.pausa_pos_ate = agora + 45
            return
        # depois de uma viagem: se o chão ainda não tinha carregado e o caçador está caindo, manda de novo para o ponto
        v = getattr(self, "_vigia", None)
        if v and nivel:
            p = self.estado.get("pos") or {}
            # só é queda se o caçador continua em cima do ponto (andou mais de 40 m para o lado: está andando, ex. descendo um morro)
            longe = p.get("x") is not None and ((p["x"] - v["x"]) ** 2 + (p["y"] - v["y"]) ** 2) ** 0.5 > 4000
            if agora > v["ate"] or longe:
                self._vigia = None
            elif p.get("z") is not None and p["z"] < v["z"] - 1500 and agora - v["ultimo"] > 4:
                if v["n"] >= 4:
                    self._vigia = None
                else:
                    v["n"] += 1
                    v["ultimo"] = agora
                    self.enviar_comando([f"teleport {v['x']:.0f} {v['y']:.0f} {v['z']:.0f}"])
                    print("viagem: caindo abaixo do chão, repetindo o teleporte", v["n"])
        if nivel and "Hub" not in nivel and agora >= getattr(self, "pausa_pos_ate", 0):
            p = self.estado["pos"]
            # só guarda com o caçador no chão: altura quase igual nas últimas leituras (nada de queda ou pulo)
            alturas = (getattr(self, "_alturas", []) + [p["z"]])[-4:]
            self._alturas = alturas
            no_chao = self.estado.get("chao")
            if len(alturas) == 4 and max(alturas) - min(alturas) < 40 and no_chao is not False:
                self.dados["ultima_pos"][nivel] = {"x": p["x"], "y": p["y"], "z": p["z"], "ts": agora, "chao": True,
                                                   "solo": no_chao is True}

    def voltar_agora(self):
        with self.lock:
            destino = getattr(self, "anterior", None)
            if not destino:
                return {"ok": False, "erro": "Nenhum local anterior salvo para esta reserva."}
            self.enviar_comando([f"teleport {destino['x']:.0f} {destino['y']:.0f} {destino['z']:.0f}"])
        return {"ok": True}

    def enviar_relato(self, tipo, texto, anexar):
        """Erro ou sugestão escrito pelo jogador (com dados técnicos se ele marcar)."""
        if tipo not in ("erro", "sugestao"):
            return {"ok": False, "erro": "Escolha erro ou sugestão."}
        inst, tok = relatos.identidade(self.cfg, lambda: salvar_json(CONFIG_PATH, self.cfg))
        dados = {}
        if anexar:
            with self.lock:
                st = self.estado or {}
                dados = {**relatos.sistema(), "jogo_aberto": bool(self.conectado()), "em_reserva": bool(self.em_reserva()),
                         "reserva": self.nivel(), "mod": bool(self.cfg.get("pasta_mod")),
                         "card_no_jogo": self.cfg.get("card_no_jogo", True), "censo": bool(getattr(self, "populacao", None)),
                         "estado_ts": st.get("ts")}
            dados["log"] = relatos.fim_do_log(os.path.join(BASE_DIR, "hs3companion.log"))
        return relatos.enviar(inst, tok, VERSAO, tipo, texto, dados)

    def configurar(self, chave, valor):
        if chave in ("voltar_ao_ultimo_local", "contratos_no_jogo", "mostrar_abatidos", "card_no_jogo", "fiscal_manejo", "manejo_no_jogo", "relatos_auto",
                     "cards_situacao", "barraca_fisica", "card_tipo_som", "card_tipo_rastro", "card_tipo_zona",
                     "card_aviso_correndo", "zonas_por_animal", "avisos_falados", "emboscada_no_jogo", "aviso_chegada_emboscada", "tocaia_troca_auto", "relevo_jogo", "missao_tocaia_earl", "card_alvo_missao"):
            self.cfg[chave] = bool(valor)
            salvar_json(CONFIG_PATH, self.cfg)
            if chave in ("card_no_jogo", "cards_situacao", "barraca_fisica", "card_tipo_som", "card_tipo_rastro", "card_tipo_zona"):
                self.escrever_flag_card()
            return {"ok": True}
        return {"ok": False}

    # --- armário, loja, enciclopédia
    TELA_LOJA = "DA_DeployableBlind_Store"     # Esconderijos portáteis: sai da loja com a barraca 3D ligada

    def catalogo(self):
        cat = self.cache.json(self.caminho("catalogo_v2.json"), [])
        if not self.barraca_fisica() or not isinstance(cat, list):
            return cat
        if getattr(self, "_cat_fonte", None) is not cat:
            self._cat_fonte = cat
            self._cat_sem_tela = [c for c in cat if c.get("id") != self.TELA_LOJA]
        return self._cat_sem_tela

    def equipamento(self):
        e = self.cache.json(self.caminho("equipamento.json"), {})
        return e if isinstance(e, dict) else {}       # arquivo pela metade (o mod gravando) vira lista/None

    def tabela_calibres(self):
        """Tabela espécie × calibre do jogo. Cada reserva exporta só o que carregou, então o app junta tudo
        o que já viu (calibres_todos.json) para o Diário mostrar a balística de todas as espécies."""
        atual = self.cache.json(self.caminho("calibres.json"), []) or []
        if not hasattr(self, "_calibres_todos"):
            self._calibres_todos = {l.get("animal"): l for l in carregar_json(os.path.join(BASE_DIR, "calibres_todos.json"), [])
                                    if isinstance(l, dict) and l.get("animal")}
        mudou = False
        for l in atual:
            if isinstance(l, dict) and l.get("animal") and self._calibres_todos.get(l["animal"]) != l:
                self._calibres_todos[l["animal"]] = l
                mudou = True
        if mudou:
            salvar_json(os.path.join(BASE_DIR, "calibres_todos.json"), list(self._calibres_todos.values()))
        return list(self._calibres_todos.values())

    @staticmethod
    def calibre_da_municao(municao):
        """O mod não acha o calibre dos cartuchos de chumbo (B_Pellet_20G_Bird_Medium vem como "None"):
        monta a tag pelo nome do projétil. Ex.: B_Pellet_20G_Bird_Medium -> Inventory.Ammo.Shell.20G.Bird.Medium."""
        m = re.match(r"^B_(?:Pellet|Slug|Buck|Shell)_(\d+G)_?(.*)$", str(municao or ""))
        if not m:
            return None
        resto = m.group(2) or ""
        if "Slug" in str(municao):
            return f"Inventory.Ammo.Shell.{m.group(1)}.Slug"
        return f"Inventory.Ammo.Shell.{m.group(1)}" + ("." + resto.replace("_", ".") if resto else "")

    def conferir_calibre(self, ab):
        """Calibre certo pela tabela do jogo (mesma regra da função do jogo, conferida em 28/11/2026).
        Completa o calibre dos cartuchos e o 'calibre certo' quando o mod não conseguiu dizer (animal não marcado)."""
        cal = ab.get("calibre")
        if not cal or cal == "None":
            cal = self.calibre_da_municao(ab.get("municao"))
            conhecidas = {t for l in self.tabela_calibres() for t in (l.get("compativeis") or []) + (l.get("incompativeis") or [])}
            if cal in conhecidas:          # só aceita uma tag que existe na tabela do jogo
                ab["calibre"] = cal
            else:
                cal = None
        esp = ab.get("especie") or ab.get("especie_jogo")
        if cal and cal != "None" and esp:
            linha = next((l for l in self.tabela_calibres() if l.get("animal") == esp), None)
            if linha:
                ab["calibre_compativel"] = extras.carga_serve(linha, cal)
        return ab

    def classe_idade(self, a):
        """Classe de idade do jogo para um animal: a que o jogo deu no abate ou a estimada pelos dias."""
        abates = self.dados.get("abates") or []
        chave = (id(self.dados), len(abates))
        if getattr(self, "_regua_chave", None) != chave:
            populacao.calibrar(abates)
            self._regua_chave = chave
        esp = a.get("especie")
        pop = self.pop_aqui(a.get("reserva"))
        maior = populacao._maiores(pop).get(esp) if pop else None
        return populacao.classe(a.get("idade_dias"), esp, maior, a.get("faixa_idade"))

    def abates_detalhados(self):
        """Todos os abates (mais novo primeiro) com nome de arma, munição e calibre legíveis, para o Histórico."""
        itens = (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []
        nome_item = {}
        for c in itens:
            chave = (c.get("item") or "").split(":")[-1]
            if chave and c.get("nome"):
                nome_item[chave] = c["nome"]
        saida = []
        for a in reversed(self.dados.get("abates") or []):
            a = dict(a)
            arma = str(a.get("arma") or "")
            a["arma_nome"] = nome_item.get(arma) or re.sub(r"^ID_|_C$", "", arma).replace("_", " ") or None
            cal = a.get("calibre")
            a["calibre_nome"] = extras.nome_calibre(cal) if cal and cal != "None" else None
            a["idade_classe"] = self.classe_idade(a)
            saida.append(a)
        return saida

    # --- card do app dentro do jogo (o mod troca a arte do card "Animal avistado" por esta imagem)
    def card_no_jogo_ligado(self):
        ruins = compat.ruins(self.dados.get("compat"))
        return (os.name == "nt" and self.cfg.get("card_no_jogo", True) is True and bool(self.cfg.get("pasta_mod"))
                and not ({"card", "binoculo"} & ruins))

    def escrever_barracas_jogo(self):
        """Barracas do app no mapa do jogo, com a viagem rápida do jogo (Scripts\\barracas.lua lê barracas_jogo.txt)."""
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        bs = [b for b in self.barracas() if not b.get("pendente")] if self.em_reserva() else []
        corpo = "".join(f"{b['id']}\t{b['x']:.1f}\t{b['y']:.1f}\t{b.get('z') or 0:.1f}\t{' '.join(str(b.get('nome') or 'Barraca').split())}\n"
                        for b in bs)
        versao = hashlib.md5((nivel + corpo).encode("utf-8")).hexdigest()[:10]
        texto = f"#versao {versao} {nivel}\n{corpo}"
        if texto == getattr(self, "_barracas_jogo", None):
            return
        with open(os.path.join(pasta, "barracas_jogo.txt"), "w", encoding="utf-8") as f:
            f.write(texto)
        self._barracas_jogo = texto

    def escrever_emboscada_jogo(self, forcar=False):
        """02/12: a tocaia do app no mapa do jogo (Scripts\\barracas.lua lê emboscada_jogo.txt): o ponto de espera,
        a zona e pontos da rota que ainda falta andar. Sem viagem rápida. Os pontos da rota ficam em distâncias fixas
        ao longo do caminho (não andam com você); os que ficaram para trás somem."""
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        e = getattr(self, "emboscada_ativa", None)
        pos = (self.estado or {}).get("pos")
        # 02/12 (monitoramento, indo de carro): longe do ponto (> 400 m) a rota muda a cada desvio da estrada; o mapa
        # do jogo só é regravado a cada 45 s (perto, a cada 8 s)
        intervalo = 8
        if e and isinstance(pos, dict) and isinstance(e.get("espera"), dict):
            if math.hypot(pos["x"] - e["espera"]["x"], pos["y"] - e["espera"]["y"]) / 100 > 400:
                intervalo = 45
        if not forcar and time.time() - getattr(self, "_emb_jogo_em", 0) < intervalo:
            return
        self._emb_jogo_em = time.time()
        linhas = []
        if (e and self.cfg.get("emboscada_no_jogo", True) is not False and self.em_reserva()
                and e.get("nivel") in (None, nivel) and isinstance(pos, dict)):
            # altura fixa enquanto há tocaia (no mapa ela não importa; mudar com o seu passo regravava tudo)
            zm = getattr(self, "_emb_z_mapa", None)
            if not zm or zm[0] != (nivel, e.get("criada")):
                zm = self._emb_z_mapa = ((nivel, e.get("criada")), round((pos.get("z") or 0) / 1000) * 1000)
            z = zm[1]
            esp, zona = e["espera"], e["zona"]
            linhas.append(("emb_alvo", esp["x"], esp["y"], z, "Tocaia: espere aqui", "alvo"))
            linhas.append(("emb_zona", zona["x"], zona["y"], z, f"Zona de {zona.get('tipo_nome') or 'animais'} ({e.get('especie_nome') or ''})".replace(" ()", ""), "zona"))
            rota = [p for p in e.get("rota") or [] if isinstance(p, dict) and "x" in p]
            d = lambda a, b: math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100
            if len(rota) >= 2:
                # onde você está na rota (em metros desde o começo dela): o que ficou para trás não aparece
                ja, acum = 0.0, 0.0
                melhor = math.inf
                for i in range(1, len(rota)):
                    a_, b_ = rota[i - 1], rota[i]
                    L = d(a_, b_)
                    if L > 0:
                        t = max(0.0, min(1.0, ((pos["x"] - a_["x"]) * (b_["x"] - a_["x"]) + (pos["y"] - a_["y"]) * (b_["y"] - a_["y"])) / (L * 100) ** 2))
                        q = {"x": a_["x"] + (b_["x"] - a_["x"]) * t, "y": a_["y"] + (b_["y"] - a_["y"]) * t}
                        if d(q, pos) < melhor:
                            melhor, ja = d(q, pos), acum + L * t
                    acum += L
                # 02/12 (monitoramento): a rota é refeita a partir de onde você está, e as marcas contadas do começo
                # mudavam todas de lugar a cada 8 s (o mod regravava 20 itens no mapa do jogo sem parar). Agora as
                # marcas são contadas do ponto de espera para trás (a ponta da rota não muda) e a posição vai em passos
                # de 5 m; o nome da marca é a distância até o ponto de espera.
                total = acum
                marcas = []
                k = 1
                while total - 110.0 * k > ja + 30 and len(marcas) < 20:
                    marcas.append(total - 110.0 * k)
                    k += 1
                marcas.sort()
                acum, mi = 0.0, 0
                for i in range(1, len(rota)):
                    a_, b_ = rota[i - 1], rota[i]
                    L = d(a_, b_)
                    while L > 0 and mi < len(marcas) and marcas[mi] <= acum + L:
                        t = (marcas[mi] - acum) / L
                        q = {"x": a_["x"] + (b_["x"] - a_["x"]) * t, "y": a_["y"] + (b_["y"] - a_["y"]) * t}
                        if d(q, esp) > 50:
                            falta_m = int(round((total - marcas[mi]) / 110.0)) * 110
                            linhas.append((f"emb_r{falta_m}", round(q["x"] / 500) * 500, round(q["y"] / 500) * 500,
                                           round(z / 1000) * 1000, "Rota da tocaia", "rota"))
                        mi += 1
                    acum += L
        corpo = "".join(f"{i}\t{x:.1f}\t{y:.1f}\t{zz:.1f}\t{' '.join(str(nm).split())}\t{t}\n" for i, x, y, zz, nm, t in linhas)
        versao = hashlib.md5((nivel + corpo).encode("utf-8")).hexdigest()[:10]
        texto = f"#versao {versao} {nivel}\n{corpo}"
        if texto == getattr(self, "_emboscada_jogo", None):
            return
        with open(os.path.join(pasta, "emboscada_jogo.txt"), "w", encoding="utf-8") as f:
            f.write(texto)
        self._emboscada_jogo = texto

    def situacoes_ligadas(self):
        ruins = compat.ruins(self.dados.get("compat"))
        return (os.name == "nt" and self.cfg.get("cards_situacao", True) is True and bool(self.cfg.get("pasta_mod"))
                and not ({"card", "situacoes"} & ruins))

    def abate_card_ligado(self):
        """Canal de aviso no jogo (antigo card de abate; hoje o aviso do carro): ligado junto com os cards de situação."""
        return self.situacoes_ligadas()

    MEDALHAS = {1: ("Bronze", (150, 98, 52)), 2: ("Prata", (140, 150, 160)), 3: ("Ouro", (196, 150, 30)), 4: ("Diamante", (90, 170, 200))}

    def dados_especie_jogo(self, esp):
        """Entrada da espécie no jogo_dados.json (faixas de medalha, pontos máximos, preço da taxidermia)."""
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        esp = esp or ""
        for e in dados.get("especies", []):
            t = e.get("tag") or ""
            if t and (t == esp or esp.startswith(t + ".") or t.startswith(esp + ".")):
                return e
        return None

    def taxidermia_possivel(self, a, id_, esp):
        """Ficha do avistamento (02/12): "Possível taxidermia" para o animal que pode dar troféu de ouro.
        Estimativa: nos seus abates, os pontos de troféu batem com genética × pontos máximos da espécie em aves,
        lobo e urso; em cervos e carneiros machos a idade soma mais (sai acima disso). Por isso vale também quem
        está entre os 3 melhores machos adultos da espécie na reserva pelo censo. É estimativa, não a medalha."""
        e = self.dados_especie_jogo(esp) or {}
        med, mx = e.get("medalhas") or {}, e.get("medalha_max")
        ouro = next((v for k, v in med.items() if k.split(".")[-1] == "Gold"), None)
        gen = a.get("genetica")
        motivo = None
        if isinstance(gen, (int, float)) and isinstance(mx, (int, float)) and isinstance(ouro, (int, float)) and ouro > 0:
            est = gen * mx
            if est >= ouro:
                diam = next((v for k, v in med.items() if k.split(".")[-1] in ("Platinum", "Diamond")), None)
                motivo = f"pode dar {'diamante' if isinstance(diam, (int, float)) and est >= diam else 'ouro'} (cerca de {est:.0f} pts; ouro a partir de {ouro:.0f})"
        if not motivo:
            try:
                dq = censo.destaque(self.pop_aqui(), id_, esp)
                if dq and dq.get("posicao") and dq["posicao"] <= 3 and (dq.get("de") or 0) >= 3:
                    motivo = f"um dos 3 melhores machos da reserva ({dq['posicao']}º de {dq['de']})"
            except Exception:
                pass
        if not motivo:
            return None
        preco = e.get("preco_taxidermia")
        return {"motivo": motivo, "preco": preco if isinstance(preco, (int, float)) and preco > 0 else None}

    # Card de aviso no jogo pelo canal do antigo card de abate (cards\\abate_pronto.txt): hoje só o aviso do carro (F8).
    def avisar(self, texto, titulo=None, sub=None, icone="trilha", linhas=None, falar=False, card=True):
        """Aviso do app: toast no app e card de aviso no jogo (card=False: sem o card no jogo).
        03/12 (regras do usuário para os avisos sonoros): de fábrica é SÓ TEXTO, sem voz nem som. Voz (falar=True) só
        em: oferta da missão urgente do veterano (85%+), resumo da zona ao aceitar essa missão, resumo ao chegar no
        círculo da tocaia (vento e se o bicho ainda vai para lá ou se algo o assustou) e fim da tocaia."""
        self.aviso_tecla = {"ts": time.time(), "texto": texto, "falar": bool(falar), "silencio": not falar}
        self._aviso_card_em = time.time()
        if titulo and card and self.situacoes_ligadas():
            try:
                self.desenhar_abate(None, None, {
                    "categoria": "abate", "tipo": "abate", "icone": icone, "cor": (150, 110, 60), "titulo": titulo,
                    "especie_nome": sub or "", "silhueta": (None, None), "linhas": linhas or [("Aviso", texto)]})
            except Exception as e:
                print("card de aviso:", e)

    # Os cards de abate e de troféu saíram em 02/12 (pedido do usuário); "vale empalhar" foi para a ficha do avistamento.
    def desenhar_abate(self, id_, a, s):
        import situacao_png
        img = situacao_png.desenhar(s, WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        self._abc_seq = getattr(self, "_abc_seq", int(time.time()) % 100000) + 1
        nome = f"abate_{self._abc_seq}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "abate_pronto.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{self._abc_seq}\t{nome}")
        os.replace(tmp, os.path.join(pasta, "abate_pronto.txt"))
        for velho in glob.glob(os.path.join(pasta, "abate_*.png")):
            if os.path.basename(velho) != nome and time.time() - os.path.getmtime(velho) > 120:
                try:
                    os.remove(velho)
                except OSError:
                    pass
        print("card de aviso pronto")

    def escrever_flag_card(self):
        try:
            with open(self.caminho("card_jogo.txt"), "w", encoding="utf-8") as f:
                # tipos desligados vão como "-som", "-rastro", "-zona": o mod deixa o aviso do jogo aparecer (02/12)
                off = "".join(f" -{t}" for t in ("som", "rastro", "zona") if self.cfg.get(f"card_tipo_{t}", True) is False)
                f.write(("1" if self.card_no_jogo_ligado() else "0") + ("s" if self.situacoes_ligadas() else "-")
                        + ("a" if self.abate_card_ligado() else "-") + off)
        except OSError:
            pass
        try:
            with open(self.caminho("barraca3d.txt"), "w", encoding="utf-8") as f:
                f.write("1" if self.barraca_fisica() else "0")
        except OSError:
            pass

    # --- Barraca 3D (01/12, plano B): as barracas do botão do app aparecem no jogo (Scripts\\barraca3d.lua)
    def barraca_fisica(self):
        return os.name == "nt" and self.cfg.get("barraca_fisica", True) is True and bool(self.cfg.get("pasta_mod"))

    # O mod pede a ficha em cards\\pedido.txt na hora em que o animal é marcado (com os números do binóculo);
    # o app desenha com Pillow (ficha_png.py, ~0,05 s) e responde em cards\\pronto.txt.
    def vigiar_pedidos_card(self):
        visto = None
        while True:
            time.sleep(0.06)
            try:
                if not self.card_no_jogo_ligado():
                    time.sleep(1)
                    continue
                arq = os.path.join(self.caminho("cards"), "pedido.txt")
                try:
                    mt = os.path.getmtime(arq)
                except OSError:
                    continue
                if mt == visto:
                    continue
                visto = mt
                with open(arq, encoding="utf-8", errors="replace") as f:
                    c = f.read().split("\t")
                if len(c) < 10 or not re.fullmatch(r"-?\d+", c[0]):
                    continue
                num = lambda v: float(v) if re.fullmatch(r"-?[\d.]+(e-?\d+)?", v or "") else None
                ped = {"id": c[0], "especie": c[1] or None, "sexo": int(num(c[2])) if num(c[2]) is not None else None,
                       "genetica": num(c[3]), "potencial": num(c[4]), "idade_dias": int(num(c[5])) if num(c[5]) is not None else None,
                       "lendario": int(num(c[6]) or 0), "pos": {"x": num(c[7]), "y": num(c[8]), "z": num(c[9])} if num(c[7]) is not None else None}
                self._pedido_card = (c[0], time.time())
                self.desenhar_ficha(c[0], ped)
            except Exception as e:
                print("pedido da ficha:", e)

    # Cards de situação (01/12): o mod acha no jogo o aviso de som ("Alarme leve") ou de indício ("Área de bebida"),
    # esconde só aquele aviso e pede em cards\\sit_pedido.txt: seq, categoria (som|zona), tipo (texto do jogo),
    # espécie (nome do jogo) e distância (texto do jogo). O app desenha (situacao_png.py) e responde em sit_pronto.txt.
    def vigiar_pedidos_situacao(self):
        visto = None
        while True:
            time.sleep(0.06)
            try:
                if not self.situacoes_ligadas():
                    time.sleep(1)
                    continue
                arq = os.path.join(self.caminho("cards"), "sit_pedido.txt")
                try:
                    mt = os.path.getmtime(arq)
                except OSError:
                    continue
                if mt == visto:
                    continue
                visto = mt
                with open(arq, encoding="utf-8", errors="replace") as f:
                    c = (f.read().split("\t") + [""] * 6)[:6]
                if not re.fullmatch(r"\d+", c[0]) or c[1] not in ("som", "zona", "rastro"):
                    continue
                self.desenhar_situacao(c[0], c[1], c[2].strip(), c[3].strip(), c[4].strip(), c[5].strip())
            except Exception as e:
                print("pedido de situação:", e)

    ZONA_TIPO = {"bebida": "Drinking", "alimenta": "Eating", "descanso": "Sleeping", "repouso": "Sleeping",
                 "dormi": "Sleeping", "circula": "Roaming", "passagem": "Roaming"}
    ZONA_NOME = {"Drinking": ("bebida", "Espere por perto, contra o vento: eles voltam para beber."),
                 "Eating": ("alimentação", "Bom lugar para esperar escondido no fim da tarde."),
                 "Sleeping": ("descanso", "Chegue devagar: animal deitado ouve longe."),
                 "Roaming": ("circulação", "Caminho de passagem: fique de lado, não no meio dele.")}
    SOM = [("social", ("comunica", "social", "contato"), "animais tranquilos, se comunicando", "aproxime-se devagar"),
           ("alarme", ("chamado de alarme", "fuga", "pânico"), "te notaram e vão fugir", "pare e espere uns minutos"),
           ("leve", ("alarme leve", "alerta", "alarme"), "algo chamou a atenção deles", "fique parado e abaixado"),
           ("acasalamento", ("acasala", "cio", "berro", "brama"), "macho chamando no cio", "chegue pelo lado do vento")]

    def especie_por_nome(self, nome):
        """Nome do jogo ("Urso-negro") -> tag da espécie, de preferência uma que vive na reserva atual."""
        if not nome:
            return None
        n = nome.strip().lower()
        if not TITULOS_JOGO:
            for a in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("animais", []):
                t, titulo = a.get("tag"), (a.get("titulo") or "").strip()
                if t and titulo and not t.endswith(".Hub"):
                    TITULOS_JOGO[t] = titulo
        da_reserva = {z.get("especie") for z in self.zonas()}
        animais = (self.pop_aqui() or {}).get("animais") or []
        for x in (animais.values() if isinstance(animais, dict) else animais):
            if isinstance(x, dict):
                da_reserva.add(x.get("especie"))
        cand = [t for t in da_reserva if t and (nome_especie(t) or "").lower() == n]
        if not cand:
            cand = [t for t, v in TITULOS_JOGO.items() if (v or "").lower() == n]
        return sorted(cand, key=len)[0] if cand else None

    RASTRO_IDADE = {"agora": ("fresco", (62, 130, 60)), "recente": ("fresco", (62, 130, 60)),
                    "envelhec": ("velho", (190, 140, 30)), "antigo": ("antigo", (130, 120, 105))}

    RUMOS = {"norte": 0, "nordeste": 45, "leste": 90, "sudeste": 135, "sul": 180, "sudoeste": 225, "oeste": 270, "noroeste": 315,
             "north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180, "southwest": 225, "west": 270, "northwest": 315}

    def dados_situacao(self, categoria, tipo_txt, especie_txt, dist_txt, extra=""):
        t = tipo_txt.lower()
        if especie_txt == "?":
            especie_txt = ""
        esp = self.especie_por_nome(especie_txt)
        grupo, _ = grupo_de(esp or especie_txt)
        s = {"categoria": categoria, "titulo": tipo_txt or ("Som de animal" if categoria == "som" else "Indício"),
             "especie_nome": especie_txt or nome_especie(esp) or "", "silhueta": (grupo, esp), "linhas": []}
        if categoria == "zona":
            chave = next((v for k, v in self.ZONA_TIPO.items() if k in t), None)
            s["tipo"] = chave or "zona"
            if chave and esp:
                zs = [z for z in self.zonas() if z.get("tipo") == chave and z.get("especie") == esp]
                if zs:
                    achadas = sum(1 for z in zs if z.get("descoberta"))
                    s["linhas"].append((f"Zonas de {self.ZONA_NOME[chave][0]} da espécie", f"{achadas} de {len(zs)} achadas"))
            if esp:
                pos = (self.estado or {}).get("pos")
                perto = [m for m in (self.dados.get("marcados") or {}).values()
                         if m.get("especie") == esp and (distancia_m(pos, m.get("pos")) or 1e9) <= 600]
                s["linhas"].append(("Marcados da espécie por perto", f"{len(perto)} até 600 m" if perto else "nenhum ainda"))
            if chave:
                s["linhas"].append(("Dica", self.ZONA_NOME[chave][1]))
        elif categoria == "rastro":
            ex = dict(p.split("=", 1) for p in extra.split(";") if "=" in p)
            idade = (ex.get("TrackAge") or "").lower()
            fresco = next((v for k, v in self.RASTRO_IDADE.items() if k in idade), ("", (150, 110, 60)))
            s["tipo"] = "rastro"
            s["cor"] = fresco[1]
            s["icone"] = "sangue" if "sangue" in t else "trilha"
            if "sangue" in t:
                s["cor"] = (150, 30, 30)
            animal = " · ".join(v for v in (ex.get("AnimalSex"), ex.get("AnimalAge")) if v)
            if animal:
                s["linhas"].append(("Animal", animal))
            # rumo do rastro: a seta gira no jogo conforme você vira (02/12), então o texto fica só com a direção
            rumo = self.RUMOS.get((ex.get("Heading") or "").strip().lower().replace("-", ""))
            if ex.get("TrackAge"):
                s["linhas"].append(("Rastro", ex["TrackAge"]))
            if ex.get("Heading"):
                s["linhas"].append(("Rumo", ex["Heading"].lower()) + (({"rumo": rumo},) if rumo is not None else ()))
            if ex.get("Organ_Value"):
                s["linhas"].append(("Órgão atingido", ex["Organ_Value"]))
            if ex.get("TrackAmount_Value") or ex.get("TrackSize_Value"):
                s["linhas"].append(("Sangue", " · ".join(v for v in (ex.get("TrackAmount_Value"), ex.get("TrackSize_Value")) if v)))
            m = (self.dados.get("marcados") or {}).get(ex.get("CreatureId") or "")
            if m:
                gen = m.get("genetica")
                s["linhas"].insert(0, ("Animal que você marcou", f"genética {round(gen * 100)}%" if isinstance(gen, (int, float)) else "sim"))
            elif fresco[0] == "fresco":
                s["linhas"].append(("Dica", "rastro fresco: siga devagar, ele está perto"))
            if "sangue" in t:      # 02/12: trilha de sangue diz onde o tiro pegou e se é fatal (vem na frente)
                tiro = self.tiro_do_rastro(ex)
                if tiro:
                    s["linhas"] = tiro + [l for l in s["linhas"] if l[0] == "Rumo"]
            s["linhas"] = s["linhas"][:3] + [("Rastrear", "segure E", {"anel_e": True})]   # o aviso do jogo (com a tecla) fica escondido
        else:
            som = next((x for x in self.SOM if any(p in t for p in x[1])), None)
            s["tipo"] = som[0] if som else "som"
            if dist_txt:
                s["linhas"].append(("Distância", dist_txt))
            # você está fazendo barulho? (correndo nos últimos segundos)
            if self.cfg.get("card_aviso_correndo", True) is not False and self.velocidade_recente() > 3.5:
                s["linhas"].append(("Atenção", "você está correndo: ele pode ouvir"))
            # o vento leva o seu cheiro até ele? (o animal da espécie que está àquela distância)
            v = self.vento_para_animal(esp, dist_txt)
            if v:
                s["linhas"].append(("Vento", v) + ((self.seta_vento(),) if self.seta_vento() else ()))
            if som:
                s["linhas"].append(("Faça", som[3]))
                s["linhas"].append(("O que é", som[2]))
        return s

    LENTOS = ("liver", "stomach", "guts", "intestin", "bowel", "kidney")

    def tiro_do_rastro(self, ex):
        """Trilha de sangue: onde o seu tiro pegou (carne, osso, órgãos) e se é fatal, pelo animal alvejado
        (alvejados.json, gravado pelo mod). Sem o id do animal, usa o seu último tiro neste mapa."""
        alv = self.alvejados()
        a = alv.get(str(ex.get("CreatureId") or "")) if ex.get("CreatureId") else None
        ultimo = False
        if not a and alv:
            a = max(alv.values(), key=lambda v: v.get("hora") or 0)
            ultimo = True
        orgaos = [str(o) for o in (a or {}).get("orgaos") or []]
        if not orgaos:
            return [("Tiro", ex["Organ_Value"])] if ex.get("Organ_Value") else None
        low = [o.lower() for o in orgaos]
        nomes = []
        for o in orgaos:
            n = missoes.nome_orgao(o)
            if n not in nomes:
                nomes.append(n)
        internos = [n for n in nomes if n not in ("Carne", "Músculo", "Osso", "Costelas")]
        if internos:
            onde = "órgão: " + ", ".join(internos[:3]).lower()
        elif any("bone" in o or "rib" in o for o in low):
            onde = "osso" + (" (costelas)" if any("rib" in o for o in low) else "") + " e carne"
        else:
            onde = "só na carne"
        sit = self.situacao_alvejado(a, {str(x.get("id")) for x in (self.dados.get("abates") or [])[-400:]})
        if sit["estado"] == "fatal":
            fatal = "sim: ele já morreu, siga o sangue"
        elif missoes.acertou_vital(orgaos):
            fatal = "sim: órgão vital, deve cair logo"
        elif any(any(k in o for k in self.LENTOS) for o in low):
            fatal = "sim, mas demora: espere uns minutos antes de seguir"
        elif onde.startswith("osso"):
            fatal = "não: ferido no osso, pode fugir longe"
        else:
            fatal = "não: só carne, o sangue some logo"
        tiros = sit.get("tiros") or 0
        return [("Seu último tiro" if ultimo else "Tiro", onde + (f" ({tiros} acertos)" if tiros > 1 else "")), ("Fatal", fatal)]

    # --- vento e barulho para o card de som (02/12)
    # WindAngle = de onde o vento VEM (yaw do mundo). Conferido em 02/12 na foto: com True a seta apontava
    # ao contrário do cone de cheiro do GPS do jogo.
    VENTO_SOPRA_PARA = False

    def seta_vento(self):
        """Para onde o vento vai, em graus da bússola (0 = norte), para a seta viva do card."""
        ang = ((self.estado or {}).get("vento") or {}).get("angulo")
        if not isinstance(ang, (int, float)):
            return None
        para = ang if self.VENTO_SOPRA_PARA else ang + 180
        return {"rumo": (para + 90) % 360}      # yaw do mundo (0 = leste, 90 = sul) -> bússola

    def anotar_movimento(self):
        p = (self.estado or {}).get("pos")
        if not isinstance(p, dict):
            return
        h = getattr(self, "_mov", [])
        h.append((time.time(), p["x"], p["y"]))
        self._mov = [x for x in h if time.time() - x[0] <= 6][-12:]

    def velocidade_recente(self):
        """Maior velocidade (m/s) nos últimos ~5 s, pelas posições do jogador."""
        h = getattr(self, "_mov", [])
        v = 0.0
        for (t0, x0, y0), (t1, x1, y1) in zip(h, h[1:]):
            if t1 - t0 > 0.3:
                v = max(v, math.hypot(x1 - x0, y1 - y0) / 100 / (t1 - t0))
        return v

    def vento_para_animal(self, esp, dist_txt):
        vento = (self.estado or {}).get("vento") or {}
        ang = vento.get("angulo")
        pos = (self.estado or {}).get("pos")
        m = re.search(r"(\d+)", dist_txt or "")
        if not isinstance(ang, (int, float)) or not pos or not esp or not m:
            return None
        dist = float(m.group(1))
        try:
            with open(self.caminho("animais.json"), encoding="utf-8") as f:
                vivos = json.load(f).get("animais", [])
        except Exception:
            return None
        g = grupo_de(esp)[0]
        cands = []
        for a in vivos:
            e = a.get("especie") or ""
            if not (e == esp or e.startswith(esp) or esp.startswith(e) or grupo_de(e)[0] == g):
                continue
            d = math.hypot(a["x"] - pos["x"], a["y"] - pos["y"]) / 100
            if abs(d - dist) <= max(40, dist * 0.5):
                cands.append((abs(d - dist), a))
        if not cands:
            return None
        a = min(cands, key=lambda c: c[0])[1]
        rumo = math.degrees(math.atan2(a["y"] - pos["y"], a["x"] - pos["x"]))
        para = ang if self.VENTO_SOPRA_PARA else ang + 180
        dif = abs((para - rumo + 540) % 360 - 180)
        if dif <= 50:
            return "leva seu cheiro até ele: dê a volta"
        if dif >= 130:
            return "a seu favor: ele não sente seu cheiro"
        return "de lado: cuidado ao chegar perto"

    def desenhar_situacao(self, seq, categoria, tipo_txt, especie_txt, dist_txt, extra=""):
        import situacao_png
        t0 = time.time()
        pegou = self.lock.acquire(timeout=0.25)
        try:
            s = self.dados_situacao(categoria, tipo_txt, especie_txt, dist_txt, extra)
        finally:
            if pegou:
                self.lock.release()
        img = situacao_png.desenhar(s, WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        nome = f"sit_{seq}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "sit_pronto.tmp")
        # seta viva (02/12): o card leva só o anel; o mod põe o ponteiro (cards\\seta.png) em cima e gira com a câmera.
        # Linha: seq, arquivo, largura, altura, centro x, centro y, lado da seta, rumo da bússola (0 = norte)
        # Linha (02/12): seq, arquivo, largura, altura, seta cx, cy, lado, rumo ("x" sem seta), e "E=cx,cy" do anel do E
        lado = situacao_png._s(situacao_png.SETA_LADO)
        linha = f"{seq}\t{nome}\t{img.width}\t{img.height}"
        if s.get("_seta"):
            cx, cy, rumo = s["_seta"]
            arq_seta = os.path.join(pasta, "seta.png")
            if not os.path.exists(arq_seta):
                situacao_png.desenhar_seta_viva().save(arq_seta)
            linha += f"\t{cx}\t{cy}\t{lado}\t{rumo:.1f}"
        else:
            linha += f"\t0\t0\t{lado}\tx"
        if s.get("_anel"):
            for i in range(situacao_png.ANEL_QUADROS + 1):
                arq = os.path.join(pasta, f"anel_{i:02d}.png")
                if not os.path.exists(arq) or os.path.getmtime(arq) < 1796200000:
                    situacao_png.desenhar_anel_quadro(i).save(arq)
            linha += f"\tE={s['_anel'][0]},{s['_anel'][1]}"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(linha)
        for _ in range(20):
            try:
                os.replace(tmp, os.path.join(pasta, "sit_pronto.txt"))
                break
            except PermissionError:
                time.sleep(0.02)
        print(f"card de situação {seq} ({tipo_txt}) pronto em {time.time() - t0:.2f} s")
        try:
            velhas = sorted((e for e in os.scandir(pasta) if e.name.startswith("sit_") and e.name.endswith(".png")),
                            key=lambda e: e.stat().st_mtime)
            for e in velhas[:-6]:
                os.remove(e.path)
        except OSError:
            pass

    def pedir_card(self, id_):
        """Evento 'marcado' (chega ~1 s depois, já com o peso): redesenha a ficha se ela ainda está na tela do jogo."""
        p = getattr(self, "_pedido_card", None)
        if self.card_no_jogo_ligado() and p and p[0] == str(id_) and time.time() - p[1] < 8:
            threading.Thread(target=self.desenhar_ficha, args=(str(id_), None), daemon=True).start()

    def animal_para_ficha(self, id_, ped=None):
        # a ficha tem pressa (o jogo espera ~2 s): se o laço principal estiver ocupado com o lock, lê sem ele
        # (só leitura; o pior caso é uma informação de um segundo atrás)
        pegou = self.lock.acquire(timeout=0.25)
        try:
            return self._animal_para_ficha(id_, ped)
        finally:
            if pegou:
                self.lock.release()

    def _animal_para_ficha(self, id_, ped=None):
        a = {k: v for k, v in (self.dados.get("marcados") or {}).get(id_, {}).items() if k != "seq"}
        if ped:
            a.update({k: v for k, v in ped.items() if v is not None})
        esp = a.get("especie")
        chave, nome = grupo_de(esp)
        a.update({"id": id_, "grupo": chave, "grupo_nome": nome, "especie_nome": nome_especie(esp) or nome,
                  "sexo_nome": SEXO.get(a.get("sexo"), "?")})
        st = self.estado or {}
        a["distancia_m"] = distancia_m(st.get("pos"), a.get("pos"))
        a["direcao"] = direcao(st.get("pos"), a.get("pos"), st.get("yaw"))
        a["ao_vivo"], a["minutos"] = True, 0
        try:
            a["idade_classe"] = self.classe_idade(a)
        except Exception as e:
            print("classe de idade:", e)
        try:
            mb = self.manejo_bandos()
            # o censo do save conhece o bando inteiro (todos os machos, não só os marcados)
            tag = populacao.etiqueta(self.pop_aqui(), id_, a.get("potencial"), esp) or mb["etiquetas"].get(id_)
            tag = self.com_destaque(tag, id_, esp)
            if not tag:      # animal recém-marcado: entra na conta do bando (ou da espécie) agora
                dia = self.dados.get("dia_jogo", 0)
                machos = {}
                for x in self.dados.get("avistamentos") or []:
                    if (x.get("reserva") == self.nivel() and x.get("especie") == esp and x.get("sexo") == 0
                            and isinstance(x.get("genetica"), (int, float)) and dia - (x.get("dia") or 0) <= 10):
                        machos[str(x.get("id"))] = x
                tag = manejo.etiqueta_para(a, mb["bandos"], self.zonas(), distancia_m, list(machos.values()))
            if tag:
                a["manejo"] = tag
            self.enriquecer_censo(a, id_, esp)
            tx = self.taxidermia_possivel(a, id_, esp)
            if tx:
                a["taxidermia"] = tx
            # 02/12: energia da bala no animal (68), licenças que restam (86) e as zonas do bando (92)
            try:
                a["energia"] = painel.energia_ficha(self, a)
            except Exception as e:
                print("energia na ficha:", e)
            a["licenca"] = painel.licenca_ficha(self, esp)
            if self.cfg.get("zonas_por_animal", True) and a.get("pos"):
                a["zonas_bando"] = painel.zonas_do_animal(self, a["pos"], esp)
            self.dilema_contrato(a, id_)
            self.crescimento(a, id_)
            alv = self.alvejados().get(id_)
            if alv:
                abatidos = {str(x.get("id")) for x in (self.dados.get("abates") or [])[-400:]}
                a["alvejado"] = self.situacao_alvejado(alv, abatidos)
        except Exception:
            pass
        return a

    def desenhar_ficha(self, id_, ped=None):
        import ficha_png
        t0 = time.time()
        a = self.animal_para_ficha(id_, ped)
        img = ficha_png.desenhar(a, WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        self._n_ficha = getattr(self, "_n_ficha", 0) + 1
        nome = f"ficha_{id_}_{self._n_ficha}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "pronto.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{id_}\t{nome}")
        for _ in range(20):          # o mod pode estar lendo o arquivo neste instante (Windows trava): tenta de novo
            try:
                os.replace(tmp, os.path.join(pasta, "pronto.txt"))
                break
            except PermissionError:
                time.sleep(0.02)
        print(f"ficha {id_} pronta em {time.time() - t0:.2f} s")
        # guarda só as 10 mais novas (e apaga as sobras do jeito antigo, com navegador)
        try:
            velhas = sorted((e for e in os.scandir(pasta) if e.name.endswith(".png") or e.name.startswith("_tmp_")),
                            key=lambda e: e.stat().st_mtime)
            for e in velhas[:-10]:
                try:
                    os.remove(e.path)
                except OSError:
                    pass
        except OSError:
            pass

    def separar_naturais(self):
        """Uma vez: carcaças de morte natural que entraram como abate (sem tiro e sem arma) saem do histórico."""
        if self.dados.get("naturais_revistos"):
            return
        naturais = [a for a in self.dados["abates"] if morte_natural(a) or a.get("natural")]
        if naturais:
            self.dados["abates"] = [a for a in self.dados["abates"] if a not in naturais]
            for a in naturais:
                a["natural"] = True
            self.dados["carcacas_recolhidas"] = ((self.dados.get("carcacas_recolhidas") or []) + naturais)[-50:]
        self.dados["naturais_revistos"] = True
        self.salvar_pendente = True

    def revisar_calibres(self):
        """Uma vez: completa calibre e 'calibre certo' dos abates antigos com a regra conferida no jogo (v 28/11)."""
        if self.dados.get("calibres_revistos") == 2 or not self.tabela_calibres():
            return
        for ab in self.dados.get("abates") or []:
            try:
                self.conferir_calibre(ab)
            except Exception:
                pass
        self.dados["calibres_revistos"] = 2
        self.salvar_pendente = True

    # --- mochila
    # --- contratos do próprio jogo (lidos pelo mod em contratos_jogo.json)
    PALAVRAS_PT = [("porco", ["javali", "porco", "caititu", "queixada", "cateto"]), ("cervo", ["cervo", "veado", "corça"]),
                   ("alce", ["alce", "wapiti", "uapiti"]), ("antilocapra", ["antilocapra", "pronghorn"]), ("pato", ["pato", "marreca", "arrabio"]),
                   ("ganso", ["ganso"]), ("peru", ["peru"]), ("faisao", ["faisão", "perdiz"]), ("codorna", ["codorna"]),
                   ("pomba", ["pomba", "rolinha"]), ("antilope", ["antílope", "nilgai", "órix"]), ("felino", ["lince", "puma", "felino"]),
                   ("roedor", ["cão-da-pradaria"]), ("coiote", ["coiote"]), ("lobo", ["lobo"]), ("raposa", ["raposa"]),
                   ("coelho", ["coelho", "lebre"]), ("urso", ["urso"]), ("carneiro", ["carneiro", "cabra"]), ("bisao", ["bisão"])]
    VENDEDORES = {"Ranger": "Guarda-florestal", "SportsShooter": "Atirador esportivo", "Hunter": "Caçador", "Guide": "Guia"}

    def especies_citadas(self, texto):
        """Espécies da reserva atual cujo nome aparece no texto (ex.: "queixada-de-coleira", "peru-selvagem")."""
        texto = (texto or "").lower()
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        nivel = (self.nivel() or "").lower().split("_")[0]
        achadas = []
        for a in dados.get("animais", []):
            if not nivel or not any(nivel in (mp or "").lower() for mp in a.get("mapas", [])):
                continue
            n = (nome_especie(a.get("tag")) or "").lower()
            chave = n.split(" ")[0] if n else ""
            if len(chave) >= 4 and chave in texto and a["tag"] not in achadas:
                achadas.append(a["tag"])
        return achadas

    def contratos_jogo(self):
        d = self.cache.json(self.caminho("contratos_jogo.json"), None)
        if not d or not self.em_reserva() or time.time() - (d.get("ts") or 0) > 120:
            return []
        limpo = lambda t: re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", str(t or ""))).strip()
        saida = []
        for c in d.get("contratos") or []:
            if not isinstance(c, dict):
                continue
            objs = []
            for o in c.get("objetivos") or []:
                meta = int(o.get("meta") or 1) if o.get("quantidade") else 1
                prog = min(int(o.get("progresso") or 0), meta)
                texto_o = limpo(o.get("titulo"))
                if texto_o.endswith("sob influência"):
                    texto_o += " de um chamador"
                objs.append({"texto": texto_o, "progresso": prog, "meta": meta, "feito": prog >= meta})
            vend = (c.get("vendedor") or "").split(".")[-1]
            tempo = c.get("tempo")
            texto = " ".join([limpo(c.get("titulo")), limpo(c.get("descricao"))] + [o["texto"] for o in objs]).lower()
            grupo = next((g for g, palavras in self.PALAVRAS_PT if any(p in texto for p in palavras)), None)
            dist = re.search(r"(\d{2,4})\s*m(?:etros)?\b", texto)
            tipo = "atrair" if re.search(r"apito|chamad|atrai|isca|chamariz", texto) else \
                ("distancia" if dist and re.search(r"dist|longe|mais de|alcance", texto) else ("abater_grupo" if grupo else "abater_qualquer"))
            especies_txt = self.especies_citadas(texto)
            saida.append({"id": "jogo:" + str(c.get("id") or len(saida)), "titulo": limpo(c.get("titulo")) or "Contrato do jogo",
                          "descricao": limpo(c.get("descricao")), "vendedor": self.VENDEDORES.get(vend, vend or "Jogo"), "vendedor_tag": c.get("vendedor"),
                          "rastreado": bool(c.get("rastreado")), "objetivos": objs, "do_jogo": True, "especies": especies_txt,
                          "tempo_min": round(tempo / 60) if isinstance(tempo, (int, float)) and c.get("limitado") and tempo > 0 else None,
                          "tipo": tipo, "grupo": grupo, "dist_min": int(dist.group(1)) if tipo == "distancia" else 0})
        return saida

    def vigiar_contratos_jogo(self):
        """Contrato do jogo que some da lista e paga (créditos ou reputação sobem logo depois) = concluído.
        Abandonado ou vencido não paga e não entra. Guarda os últimos 30 para o histórico do Earl."""
        agora = time.time()
        if agora - getattr(self, "_cj_visto", 0) < 2 or not self.estado:
            return
        self._cj_visto = agora
        cred = (self.estado.get("moedas") or {}).get("Currency.Credits")
        rep = {(r.get("vendedor"), r.get("mapa")): r.get("valor") or 0 for r in self.estado.get("reputacao") or [] if isinstance(r, dict)}
        foto = {"cred": cred, "rep": rep}
        mapa = (self.estado or {}).get("mapa_caminho")
        pend = getattr(self, "_cj_pend", [])
        for p in list(pend):
            c = p["c"]
            ganho = (cred - p["antes"]["cred"]) if cred is not None and p["antes"]["cred"] is not None else 0
            # dinheiro que o app pagou (contratos do Earl) no mesmo intervalo não é do contrato do jogo
            ganho -= sum(m.get("creditos_pagos") or 0 for m in self.dados.get("missoes") or []
                         if (m.get("enviado") or 0) >= p["ts"] - 5)
            chave = (c.get("vendedor_tag"), p["mapa"])
            g_rep = rep.get(chave, 0) - p["antes"]["rep"].get(chave, 0)
            fim = agora - p["ts"] > 25
            if ganho > 0 or g_rep > 0 or (fim and p["completo"]):
                self.dados.setdefault("contratos_jogo_feitos", []).append({
                    "titulo": c.get("titulo"), "vendedor": c.get("vendedor"), "creditos": max(0, ganho) if (ganho > 0 or g_rep > 0) else None,
                    "reputacao": g_rep if g_rep > 0 else None, "ts": p["ts"], "dia": self.dados.get("dia_jogo"),
                    "reserva": p["reserva"], "do_jogo": True})
                del self.dados["contratos_jogo_feitos"][:-30]
                self.salvar_pendente = True
                pend.remove(p)
            elif fim:
                pend.remove(p)
        if self.em_reserva():
            atuais = {c["id"]: c for c in self.contratos_jogo()}
            ant = getattr(self, "_cj_ant", None)
            if ant is not None and getattr(self, "_cj_mapa", None) == mapa:
                for id_, c in ant.items():
                    if id_ not in atuais:
                        objs = c.get("objetivos") or []
                        pend.append({"c": c, "ts": agora, "antes": getattr(self, "_cj_foto", foto), "mapa": mapa,
                                     "reserva": self.reserva(), "completo": bool(objs) and all(o["feito"] for o in objs)})
            self._cj_ant, self._cj_mapa = atuais, mapa
        else:
            self._cj_ant = None
        self._cj_pend, self._cj_foto = pend, foto

    def contratos_feitos(self, n=10):
        """Últimos contratos concluídos (do Earl e do jogo): quanto rendeu e para quem foi a reputação."""
        out = []
        for m in self.dados.get("missoes") or []:
            if m.get("status") in ("paga", "concluida"):
                out.append({"titulo": m.get("titulo"), "creditos": m.get("creditos_pagos", m.get("creditos")), "reputacao": m.get("reputacao"),
                            "vendedor": missoes.AGENTE_NOME.get(missoes.agente_de(m)) or "Earl", "ts": m.get("pago_em") or m.get("concluida_em") or 0,
                            "reserva": m.get("reserva"), "do_jogo": False, "pendente": m.get("status") == "concluida"})
        out += [dict(c) for c in self.dados.get("contratos_jogo_feitos") or []]
        out.sort(key=lambda x: x.get("ts") or 0, reverse=True)
        return out[:n]

    def _lida_mochila(self, pedir=True):
        """mochila.json + munição/acessórios das armas (armas.json); pede ao jogo uma leitura nova de vez em quando."""
        agora = time.time()
        if pedir and self.em_reserva() and agora - getattr(self, "_mochila_pedida", 0) > 12:
            self._mochila_pedida = agora
            self.enviar_comando(["mochila ler"])
        lida = self.cache.json(self.caminho("mochila.json"), None)
        if lida and not lida.get("itens") and lida.get("pronto") is not True:
            lida = None
        if lida:
            # slot vazio chega do jogo como "None:None": não é item
            lida = dict(lida, itens=[i for i in lida.get("itens") or []
                                     if (i.get("item") or "None").split(":")[-1] not in ("None", "")])
            # munição e acessórios: só das armas da mochila, lidos raramente (armas.json)
            armas = self.cache.json(self.caminho("armas.json"), None) or {}
            mun = armas.get("municao") if isinstance(armas.get("municao"), dict) else {}
            lida = dict(lida, municao=mun if mun or "municao" not in lida else lida["municao"])
            nas = {"DA_" + i["item"].split("ID_", 1)[-1] + "_StoreItem" for i in lida.get("itens") or []
                   if i.get("tipo") == "Inventory.Weapon" and "ID_" in (i.get("item") or "")}
            faltam = {x for x in nas if x not in mun and x.replace("_StoreItem", "_StoreAsset") not in mun}
            velho = agora - (armas.get("ts") or 0) > 300
            if self.em_reserva() and (faltam or velho) and agora - getattr(self, "_armas_pedidas", 0) > 30:
                self._armas_pedidas = agora
                self.enviar_comando(["mochila armas"])
        return lida

    def licencas(self):
        """licencas.json da reserva atual (pedido ao jogo a cada 30 s) + a última leitura guardada de cada reserva."""
        agora = time.time()
        if self.em_reserva() and agora - getattr(self, "_licencas_pedidas", 0) > 30:
            self._licencas_pedidas = agora
            self.enviar_comando(["licencas"])
        if not hasattr(self, "_licencas_todas"):
            self._licencas_todas = carregar_json(os.path.join(os.path.dirname(DADOS_PATH), "licencas_todas.json"), {})
        atual = self.cache.json(self.caminho("licencas.json"), None)
        if atual and atual.get("mapa") and self._licencas_todas.get(atual["mapa"]) != atual:
            self._licencas_todas[atual["mapa"]] = atual
            salvar_json(os.path.join(os.path.dirname(DADOS_PATH), "licencas_todas.json"), self._licencas_todas)
        nivel = (self.nivel() or "")
        if atual and (not self.em_reserva() or (atual.get("mapa") and atual["mapa"] not in nivel)):
            atual = None      # leitura de outra reserva: não vale para comprar aqui
        return atual, self._licencas_todas

    NIVEL_EARL, MAX_NIVEL_EARL = 200, 10

    def reputacao_guardada(self, st):
        """Última lista de reputação lida (todas as reservas). Fica salva para a patente não oscilar
        enquanto o mod está no período calmo ou o jogo está fechado."""
        rep = (st or {}).get("reputacao")
        if rep:
            if rep != self.dados.get("reputacao_ultima"):
                self.dados["reputacao_ultima"] = rep
            return rep
        return self.dados.get("reputacao_ultima") or []

    def pontos_earl(self):
        """Pontos próprios do Earl (todas as reservas): a reputação de cada contrato dele que foi pago,
        menos a perda dos contratos abortados. Entram na patente no recálculo final."""
        v = 0
        for m in self.dados.get("missoes") or []:
            if m.get("status") == "paga":
                v += int(m.get("reputacao") or 0)
            elif (m.get("penalidade") or {}).get("reputacao"):
                v -= int(m["penalidade"]["reputacao"])
        # manejo: a nota dos abates (positiva) também conta para a patente, 4 pontos por ponto de nota
        v += 4 * max(0, sum(((a.get("nota_manejo") or {}).get("pontos") or 0) for a in self.dados.get("abates") or []))
        v = max(0, v)
        nv = min(self.MAX_NIVEL_EARL, v // self.NIVEL_EARL)
        topo = nv >= self.MAX_NIVEL_EARL
        return {"nome": "Earl", "valor": v, "nivel": nv, "max": self.MAX_NIVEL_EARL,
                "proximo": None if topo else (nv + 1) * self.NIVEL_EARL,
                "progresso": 1.0 if topo else (v - nv * self.NIVEL_EARL) / self.NIVEL_EARL,
                "contratos": sum(1 for m in self.dados.get("missoes") or [] if m.get("status") == "paga")}

    # ------------------------------------------------------------ tempo real: estruturas, munição, alvejados
    @staticmethod
    def tipo_estrutura(e):
        """Classe do jogo + altura do caçador lá dentro -> torre (elevada) ou esconderijo (no chão / de pato)."""
        cl = (e or {}).get("classe") or ""
        if "Duck" in cl:
            return "esconderijo"
        alt = (e or {}).get("altura_m")
        if isinstance(alt, (int, float)) and alt >= 2.5:
            return "torre"
        return "esconderijo"

    def anotar_estrutura(self):
        """Guarda onde e em que tipo de estrutura você esteve (o abate só chega ao recolher, bem depois do tiro)."""
        e = (self.estado or {}).get("estrutura")
        pos = (self.estado or {}).get("pos")
        if not e or not pos or not self.em_reserva():
            self.na_estrutura = None
            return
        tipo = self.tipo_estrutura(e)
        self.na_estrutura = {"tipo": tipo, "classe": e.get("classe"), "altura_m": e.get("altura_m")}
        hist = self.dados.setdefault("estruturas_usadas", [])
        ult = hist[-1] if hist else None
        if ult and ult.get("reserva") == self.nivel() and distancia_m(pos, {"x": ult["x"], "y": ult["y"], "z": pos.get("z", 0)}) < 15:
            ult["ate"] = time.time()
            return
        hist.append({"tipo": tipo, "classe": e.get("classe"), "x": pos["x"], "y": pos["y"], "reserva": self.nivel(),
                     "de": time.time(), "ate": time.time()})
        del hist[:-60]
        self.salvar_pendente = True

    def estrutura_do_tiro(self, ab):
        """Tipo da estrutura de onde saiu o tiro: a que você usou mais perto da origem do tiro."""
        if ab.get("torre") is not True:
            return None
        o = ab.get("origem")
        melhor, md = None, 25
        for h in self.dados.get("estruturas_usadas", []):
            if not isinstance(o, dict) or h.get("reserva") != ab.get("reserva"):
                continue
            dd = distancia_m({"x": o["x"], "y": o["y"], "z": 0}, {"x": h["x"], "y": h["y"], "z": 0})
            if dd is not None and dd < md:
                melhor, md = h, dd
        return melhor["tipo"] if melhor else "estrutura"

    def zonas_cansadas(self):
        nv = self.nivel()
        if not nv:
            return []
        if time.time() - getattr(self, "_cansadas_ts", 0) < 20 and getattr(self, "_cansadas_nv", None) == nv:
            return self._cansadas
        abates = [a for a in self.dados.get("abates") or [] if a.get("reserva") == nv]
        try:
            self._cansadas = manejo.zonas_cansadas(abates, self.zonas(), self.dados.get("dia_jogo", 0), dist=distancia_m)
        except Exception as e:
            print("zonas cansadas:", e)
            self._cansadas = []
        self._cansadas_ts, self._cansadas_nv = time.time(), nv
        return self._cansadas

    def proximos_movimentos(self, tags=None):
        """O que fazer agora: zonas que você conhece onde o bando costuma estar nas próximas 3 horas do jogo."""
        h = (self.estado or {}).get("hora")
        pos = (self.estado or {}).get("pos")
        if not isinstance(h, (int, float)) or not self.em_reserva():
            return []
        out = {}
        for z in self.zonas():
            if not z.get("descoberta") or not z.get("horas") or (tags and z.get("especie") not in tags):
                continue
            futuras = [((x - h) % 24) for x in z["horas"]]
            falta = min(futuras)
            if falta > 3:
                continue
            dist = distancia_m(pos, {"x": z["x"], "y": z["y"], "z": 0}) if pos else None
            k = (z.get("especie"), z.get("tipo"))
            if k not in out or (falta, dist or 1e9) < (out[k]["falta_h"], out[k]["dist"] or 1e9):
                out[k] = {"especie": z.get("especie"), "especie_nome": z.get("especie_nome"), "tipo": z.get("tipo"),
                          "falta_h": round(falta, 1), "hora": int((h + falta) % 24), "dist": round(dist) if dist else None,
                          "x": z["x"], "y": z["y"]}
        return sorted(out.values(), key=lambda a: (a["falta_h"], a["dist"] or 1e9))[:5]

    @staticmethod
    def faixas_horas(horas):
        """[17, 18, 19, 6, 7] -> ["6h–8h", "17h–20h"] (cada hora vista vale até a hora seguinte)."""
        hs = sorted(set(int(h) % 24 for h in horas))
        if not hs:
            return []
        grupos, ini, ant = [], hs[0], hs[0]
        for h in hs[1:]:
            if h != ant + 1:
                grupos.append((ini, ant)); ini = h
            ant = h
        grupos.append((ini, ant))
        if len(grupos) > 1 and grupos[0][0] == 0 and grupos[-1][1] == 23:   # passa da meia-noite
            grupos = [(grupos[-1][0], grupos[0][1])] + grupos[1:-1]
        return [f"{a}h–{(b + 1) % 24}h" for a, b in grupos]

    def melhor_hora(self, tag):
        """12 (02/12): para a espécie, a próxima janela boa e a zona com mais chance de achar o bando.
        Chance = tamanho do bando da zona (censo) + avistamentos ali + seus abates perto − distância."""
        h = (self.estado or {}).get("hora")
        pos = (self.estado or {}).get("pos")
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva para ver a melhor hora."}
        mesma = lambda e: bool(e) and (e == tag or e.startswith(tag + ".") or tag.startswith(e + "."))
        pop = self.pop_aqui()
        # o bando que usa cada zona: os animais marcados perto dela, e o tamanho do bando deles no censo
        avs = [a for a in self.dados.get("avistamentos") or [] if a.get("reserva") == self.nivel() and mesma(a.get("especie"))
               and isinstance(a.get("pos"), dict)]

        def bando_da_zona(z):
            raio = (z.get("raio") or 3000) + 3000
            maior = 0
            vistos = {a.get("id"): a for a in avs if (a["pos"]["x"] - z["x"]) ** 2 + (a["pos"]["y"] - z["y"]) ** 2 <= raio * raio}
            for id_, a in list(vistos.items())[:30]:
                try:
                    membros = populacao.bando_de(pop, id_, a.get("especie")) if pop else None
                except Exception:
                    membros = None
                maior = max(maior, len(membros) if membros else 0)
            return maior
        abates = [a for a in self.dados.get("abates") or [] if mesma(a.get("especie")) and isinstance(a.get("pos"), dict)
                  and a.get("reserva") == self.nivel()]
        opcoes = []
        for z in self.zonas():
            if not z.get("descoberta") or not mesma(z.get("especie")):
                continue
            dist = distancia_m(pos, {"x": z["x"], "y": z["y"], "z": 0}) if pos else None
            tam = bando_da_zona(z)
            perto = sum(1 for a in abates if (distancia_m(a["pos"], {"x": z["x"], "y": z["y"], "z": a["pos"].get("z", 0)}) or 1e9) < 300)
            falta = None
            if isinstance(h, (int, float)) and z.get("horas"):
                falta = min(((x - h) % 24) for x in z["horas"])
                if any(min(abs(x - int(h)), 24 - abs(x - int(h))) <= 0 for x in z["horas"]):
                    falta = 0.0
            nota = tam * 2 + (z.get("vistos") or 0) + perto - (dist or 0) / 1000 * 0.8
            if falta is not None:
                nota += max(0, 6 - falta)            # janela perto vale mais
            opcoes.append({"x": z["x"], "y": z["y"], "tipo": z.get("tipo"), "tipo_nome": NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo")),
                           "bando": tam, "vistos": z.get("vistos") or 0, "abates_perto": perto, "dist": round(dist) if dist else None,
                           "faixas": self.faixas_horas(z.get("horas") or []), "falta_h": round(falta, 1) if falta is not None else None,
                           "nota": round(nota, 1)})
        if not opcoes:
            return {"ok": True, "especie_nome": nome_especie(tag), "zonas": [],
                    "dica": "Ainda não há zonas descobertas desta espécie aqui. Ache uma (bebida, comida ou descanso) para o app calcular."}
        opcoes.sort(key=lambda o: -o["nota"])
        m = opcoes[0]
        return {"ok": True, "especie_nome": nome_especie(tag), "hora": h, "melhor": m, "zonas": opcoes[:5],
                "falta_real_min": round(m["falta_h"] * 15) if m.get("falta_h") is not None else None}

    # --- 16 (02/12): plano de caçada — armas (suas e da loja), munição e chamarizes por contrato,
    # o cão para aves e bichos pequenos, e a licença que falta. A decisão continua sua (só sugere).
    CAO_BUSCA = {"pato", "ganso", "peru", "faisao", "codorna", "pomba", "coelho", "roedor"}

    def plano_cacada(self, ids=None):
        dados = self.cache.json(self.caminho("jogo_dados.json"), None)
        if not dados or not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva para montar o plano."}
        lida = self._lida_mochila(pedir=False)
        lic_mod, lic_todas = self.licencas()
        nivel = (self.nivel() or "").lower().split("_")[0]
        aqui = [a for a in dados.get("animais", []) if any(nivel and nivel in (mp or "").lower() for mp in a.get("mapas", []))]
        contratos = self.por_status("ativa") + self.contratos_jogo()
        if ids:
            contratos = [c for c in contratos if c.get("id") in ids]
        saida, kits = [], {}
        for c in contratos[:8]:
            grupo = c.get("grupo") or (grupo_de(c.get("especie"))[0] if c.get("especie") else None)
            tags = [c["especie"]] if c.get("especie") else []
            if not tags and c.get("do_jogo"):
                # contrato do jogo: as espécies que o texto cita (ex.: "queixada-de-coleira" não é o javali)
                texto = " ".join([c.get("titulo") or ""] + [o.get("texto") or "" for o in c.get("objetivos") or []]).lower()
                for a in aqui:
                    n = (nome_especie(a.get("tag")) or "").lower()
                    if n and n.split(" ")[0] in texto and a["tag"] not in tags:
                        tags.append(a["tag"])
            if not tags:
                tags = [a["tag"] for a in aqui if grupo and grupo_de(a.get("tag"))[0] == grupo]
            item = {"id": c.get("id"), "titulo": c.get("titulo"), "do_jogo": bool(c.get("do_jogo")),
                    "creditos": c.get("creditos"), "prazo_dia": c.get("prazo_dia"), "especies": []}
            for tag in tags[:2]:
                if tag not in kits:
                    try:
                        kits[tag] = extras.kit_especie(dados, self.tabela_calibres(), self.equipamento(), lida, tag, nome_especie, lic_mod, lic_todas)
                    except Exception as e:
                        print("plano:", tag, e)
                        kits[tag] = None
                k = kits[tag]
                if not k:
                    continue
                suas = [a for a in k["armas"] if a.get("tem")][:3]
                loja = sorted([a for a in k["armas"] if not a.get("tem") and a.get("indicada") and a.get("preco")],
                              key=lambda a: a.get("preco") or 0)[:2]
                # em que espaço a arma iria (o mesmo critério da tela da espécie): o dela, um livre, um que não serve, o último
                armas_sl = [x for x in k.get("slots") or [] if x.get("tipo") == "Inventory.Weapon"]
                servem = {x.get("item") for x in k["armas"] if x.get("slot")}

                def espaco(a):
                    if a.get("slot"):
                        return a["slot"], None
                    alvo = next((x for x in armas_sl if not x.get("item")), None) or next((x for x in armas_sl if x.get("item") not in servem), None) \
                        or (armas_sl[-1] if armas_sl else None)
                    return (alvo.get("n"), alvo.get("nome") if alvo and alvo.get("item") else None) if alvo else (None, None)

                def arma_txt(a):
                    n, sai = espaco(a)
                    return {"id": a["id"], "nome": a["nome"], "preco": a.get("preco"), "moeda": a.get("moeda"),
                            "calibres": a.get("calibres"), "na_mochila": a.get("slot") is not None, "espaco": n, "sai": sai,
                            "municao": next((m["nome"] for m in a.get("municoes") or [] if m.get("tem")), None),
                            "imagem": a.get("imagem")}
                atrair = [o for o in k["objetos"] if o["papel"] in ("chamador", "chamariz")]
                lic = k.get("licenca") or {}
                falta_lic = bool(lic) and not lic.get("ilimitada") and (not lic.get("tem") or lic.get("restam") == 0)
                item["especies"].append({
                    "tag": tag, "nome": k.get("nome"),
                    "armas_suas": [arma_txt(a) for a in suas], "armas_loja": [arma_txt(a) for a in loja],
                    "atrair": [{"nome": o["nome"], "item": o.get("item"), "id": o.get("id"), "papel": o["papel"], "tem": o["tem"],
                                "na_mochila": o.get("slot") is not None, "espaco": o.get("slot"), "preco": o.get("preco"),
                                "imagem": o.get("imagem")} for o in atrair[:3]],
                    "cao": grupo_de(tag)[0] in self.CAO_BUSCA,
                    "licenca": {"falta": falta_lic, "preco": lic.get("preco"), "comprar_aqui": lic.get("comprar_aqui"),
                                "restam": lic.get("restam")} if lic else None})
            saida.append(item)
        return {"ok": True, "contratos": saida}

    # --- Caçadas (02/12): semana, conquistas, dinheiro e cães
    AVES = {"pato", "ganso", "peru", "faisao", "codorna", "pomba"}
    PREDADORES_G = {"lobo", "coiote", "felino", "urso", "raposa"}

    def cacadas_extra(self):
        d = self.dados
        ab = [a for a in d.get("abates") or [] if not a.get("natural")]
        agora = time.time()
        limpo = lambda a: bool(a.get("vital")) and (a.get("tiros") or 0) == 1
        # semana (7 dias reais)
        sem = [a for a in ab if agora - (a.get("ts") or 0) <= 7 * 86400]
        por_esp = {}
        for a in sem:
            por_esp[a.get("especie_nome") or a.get("grupo_nome") or "?"] = por_esp.get(a.get("especie_nome") or a.get("grupo_nome") or "?", 0) + 1
        melhor = max((a for a in sem if isinstance(a.get("pontos_trofeu"), (int, float))), key=lambda a: a["pontos_trofeu"], default=None)
        pagos = [m for m in d["missoes"] if m.get("status") == "paga" and agora - (m.get("pago_em") or 0) <= 7 * 86400]
        censo_mud = []
        try:
            hist = d.get("censo_hist") or {}
            for nv, snaps in hist.items():
                velho = next((x for x in snaps if agora - x["ts"] >= 6 * 86400), None) or (snaps[0] if snaps else None)
                novo = snaps[-1] if snaps else None
                if velho and novo and velho is not novo:
                    for esp, n in novo["por"].items():
                        dif = n - velho["por"].get(esp, n)
                        if dif:
                            censo_mud.append({"reserva": extras.nome_mapa(nv), "especie": nome_especie(esp) or esp, "dif": dif, "total": n})
        except Exception as e:
            print("censo da semana:", e)
        semana = {"abates": len(sem), "limpos": sum(1 for a in sem if limpo(a)), "por_especie": sorted(por_esp.items(), key=lambda x: -x[1])[:6],
                  "melhor": melhor and {"especie": melhor.get("especie_nome"), "pontos": melhor.get("pontos_trofeu"), "medalha": melhor.get("medalha_nivel")},
                  "maior_distancia": max((a.get("distancia_m") or 0 for a in sem), default=0),
                  "contratos": len(pagos), "creditos_contratos": sum(m.get("creditos_pagos") or m.get("creditos") or 0 for m in pagos),
                  "censo": sorted(censo_mud, key=lambda x: -abs(x["dif"]))[:8]}
        # conquistas
        espec_res = {}
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        for an in dados.get("animais", []):
            for mp in an.get("mapas") or []:
                nm = extras.nome_mapa(mp)
                if nm != "Rancho":
                    espec_res.setdefault(nm, set()).add(an.get("tag"))
        abatidas = {(extras.nome_mapa(a.get("reserva") or ""), a.get("especie")) for a in ab}
        earl_pagos = [m for m in d["missoes"] if m.get("status") == "paga" and not m.get("do_jogo")]
        conq = [
            ("primeiro", "Primeiro abate", "Faça o primeiro abate", len(ab), 1),
            ("limpos10", "Mão firme", "10 abates limpos (1 tiro, órgão vital)", sum(1 for a in ab if limpo(a)), 10),
            ("longe300", "Atirador de elite", "Um abate a 300 m ou mais", 1 if any((a.get("distancia_m") or 0) >= 300 for a in ab) else 0, 1),
            ("ouro", "Troféu de ouro", "Um troféu de ouro", 1 if any((a.get("medalha_nivel") or 0) >= 3 for a in ab) else 0, 1),
            ("diamante", "Diamante", "Um troféu de diamante", 1 if any((a.get("medalha_nivel") or 0) >= 4 for a in ab) else 0, 1),
            ("earl5", "Homem de confiança", "5 contratos do Earl pagos", len(earl_pagos), 5),
            ("dificil", "Contrato difícil", "Um contrato difícil do Earl concluído", sum(1 for m in earl_pagos if m.get("dificuldade") == "dificil"), 1),
            ("aves10", "Caçador de aves", "10 aves abatidas", sum(1 for a in ab if a.get("grupo") in self.AVES), 10),
            ("pred5", "Controle de predadores", "5 predadores abatidos", sum(1 for a in ab if a.get("grupo") in self.PREDADORES_G), 5),
            ("madrugada", "Madrugador", "Um abate antes das 7h do jogo", 1 if any(isinstance(a.get("hora_jogo"), (int, float)) and a["hora_jogo"] < 7 for a in ab) else 0, 1),
            ("fiscal", "Caçador exemplar", "20 abates sem multa do fiscal", sum(1 for a in ab if not a.get("multa_fiscal")), 20),
        ]
        pc = " ".join((self.estado or {}).get("pontos_campo") or {}).lower()
        visitadas = {extras.nome_mapa(a.get("reserva") or "") for a in ab} | {extras.nome_mapa(self.nivel() or "")}
        for res, tags in sorted(espec_res.items()):
            if res not in visitadas and res.lower() not in pc:
                continue                                   # reserva que você ainda não jogou
            feitas = sum(1 for t in tags if (res, t) in abatidas)
            conq.append((f"todas_{res}", f"Todas de {res}", f"Abater todas as {len(tags)} espécies de {res}", feitas, len(tags)))
        conquistas = [{"id": c[0], "nome": c[1], "desc": c[2], "atual": min(c[3], c[4]), "meta": c[4], "feita": c[3] >= c[4]} for c in conq]
        # dinheiro por sessão (só no app; dados das sessões salvas + a atual)
        sessoes = list(d.get("sessoes") or [])[-12:]
        atual = self.resumo_sessao()
        if atual and atual.get("ativa"):
            sessoes.append(dict(atual, fim=agora, atual=True))
        compras = [c for c in d.get("compras") or [] if isinstance(c, dict)]
        dinheiro = []
        for se in sessoes:
            ini, fim = se.get("inicio") or 0, se.get("fim") or agora
            contratos = sum(m.get("creditos_pagos") or 0 for m in d["missoes"] if m.get("status") == "paga" and ini <= (m.get("pago_em") or 0) <= fim)
            multas = sum((a.get("multa_fiscal") or {}).get("valor") or 0 for a in ab if ini <= (a.get("ts") or 0) <= fim)
            loja = sum(c.get("preco") or 0 for c in compras if ini <= (c.get("ts") or 0) <= fim)
            dinheiro.append({"inicio": ini, "fim": fim, "minutos": se.get("minutos"), "saldo": se.get("creditos"), "ganhos": se.get("ganhos"),
                             "gastos": se.get("gastos"), "contratos": contratos, "multas": multas, "compras_app": loja, "atual": bool(se.get("atual"))})
        # cães
        caes = []
        com_cao = {}
        for a in ab:
            c = (a.get("cao") or {}).get("nome")
            if c:
                com_cao.setdefault(c, []).append(a)
        cao_atual = (self.estado or {}).get("cao") or {}
        comprados = {b.get("id") for b in (self.equipamento() or {}).get("comprados") or []}
        vistos_c = set()
        pasta_img = self.caminho("img")

        def foto_cao(c):
            """A foto do cão: a da definição; senão a do item da loja (os labradores só têm essa)."""
            if c.get("imagem") and os.path.isfile(os.path.join(pasta_img, c["imagem"])):
                return c["imagem"]
            cid = c.get("id") or ""
            for nome_arq in (f"item_{cid.replace('_Definition', '_StoreItem').replace('Definition', 'StoreItem')}.png",
                             f"item_{cid.replace('_Definition', 'StoreItem').replace('Definition', 'StoreItem')}.png"):
                if os.path.isfile(os.path.join(pasta_img, nome_arq)):
                    return nome_arq
            return None
        for c in dados.get("caes", []):
            nome = c.get("nome")
            if nome in vistos_c:
                continue                                   # variações de pelagem da mesma raça
            vistos_c.add(nome)
            c = dict(c, imagem=foto_cao(c))
            seu = c.get("id") in comprados or (cao_atual.get("raca") and cao_atual.get("raca") == c.get("raca"))
            lst = [a for a in ab if (a.get("cao") or {}).get("raca") == c.get("raca")] if c.get("raca") else []
            caes.append({"nome": nome, "raca": c.get("raca"), "imagem": c.get("imagem"), "seu": bool(seu),
                         "atual": bool(cao_atual.get("raca") and cao_atual.get("raca") == c.get("raca")), "nome_atual": cao_atual.get("nome") if cao_atual.get("raca") == c.get("raca") else None,
                         "abates_junto": len(lst), "aves_junto": sum(1 for a in lst if a.get("grupo") in self.AVES),
                         "especies": sorted({a.get("especie_nome") for a in lst if a.get("especie_nome")})[:6]})
        caes.sort(key=lambda x: (not x["atual"], not x["seu"], x["nome"] or ""))
        return {"semana": semana, "conquistas": conquistas, "dinheiro": dinheiro, "caes": caes}

    def album_html(self):
        """25 (02/12): álbum da Sala de troféus para salvar em PDF ou mandar (cada foto com os dados do abate)."""
        import html as _h
        e = lambda v: _h.escape(str(v if v is not None else ""))
        ab = [a for a in self.dados.get("abates") or [] if not a.get("natural")]
        med = {1: "Bronze", 2: "Prata", 3: "Ouro", 4: "Diamante"}
        cards = []
        for t in reversed(self.dados.get("trofeus") or []):
            if not t.get("arquivo"):
                continue
            perto = [a for a in ab if 0 <= (t.get("ts") or 0) - (a.get("ts") or 0) <= 1800 and (not t.get("reserva") or a.get("reserva") == t.get("reserva"))]
            a = max(perto, key=lambda a: a.get("ts") or 0) if perto else None
            linhas = []
            if a:
                linhas.append(f"<h3>{e(a.get('especie_nome') or a.get('grupo_nome'))}</h3>")
                det = [a.get("sexo_nome"), a.get("idade_classe"),
                       f"{a['peso_kg']:.1f} kg".replace(".", ",") if isinstance(a.get("peso_kg"), (int, float)) else None,
                       f"{a['pontos_trofeu']:.1f} pts".replace(".", ",") if isinstance(a.get("pontos_trofeu"), (int, float)) else None,
                       med.get(a.get("medalha_nivel"))]
                linhas.append("<p>" + " · ".join(e(x) for x in det if x) + "</p>")
                tiro = [f"{a['distancia_m']:.0f} m" if isinstance(a.get("distancia_m"), (int, float)) else None,
                        ", ".join(a.get("orgaos_nome") or []) or None, a.get("arma_nome")]
                linhas.append("<p class='t'>" + " · ".join(e(x) for x in tiro if x) + "</p>")
            quando_txt = time.strftime("%d/%m/%Y %H:%M", time.localtime(t.get("ts") or 0))
            linhas.append(f"<p class='q'>{e(quando_txt)}{' · dia ' + e(t.get('dia')) if t.get('dia') is not None else ''}{' · ' + e(extras.nome_mapa(t.get('reserva'))) if t.get('reserva') else ''}</p>")
            cards.append(f"<figure><img src='/api/trofeu/{e(t['arquivo'])}' alt=''><figcaption>{''.join(linhas)}</figcaption></figure>")
        corpo = "".join(cards) or "<p>Nenhuma foto na Sala de troféus ainda. Aperte F9 no jogo com o animal abatido.</p>"
        return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Álbum de troféus</title><style>
body{{font-family:Georgia,serif;background:#efe6cf;color:#3a2316;margin:0;padding:24px}}
header{{display:flex;justify-content:space-between;align-items:center;max-width:1100px;margin:0 auto 18px}}
h1{{margin:0;font-size:28px}} button{{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid #6b4a32;background:#cb4f0b;color:#fff;cursor:pointer}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px;max-width:1100px;margin:0 auto}}
figure{{margin:0;background:#fffaf0;border:1px solid #cfc099;border-radius:10px;overflow:hidden;break-inside:avoid}}
img{{width:100%;display:block;aspect-ratio:16/9;object-fit:cover}} figcaption{{padding:10px 12px}}
h3{{margin:0 0 4px;font-size:18px}} p{{margin:2px 0;font-size:14px}} .t{{color:#6b4a32}} .q{{color:#8a7a5a;font-size:12px}}
@media print{{button{{display:none}} body{{background:#fff;padding:0}} main{{gap:10px}}}}
</style></head><body><header><h1>Álbum de troféus</h1><button onclick="print()">Salvar em PDF / imprimir</button></header>
<main>{corpo}</main></body></html>"""

    def anotar_censo(self):
        """Fotografia diária do censo (total por espécie) para o resumo da semana mostrar o que mudou."""
        pops = getattr(self, "populacao", None) or {}
        hist = self.dados.setdefault("censo_hist", {})
        for nv, pop in pops.items():
            snaps = hist.setdefault(nv, [])
            if snaps and time.time() - snaps[-1]["ts"] < 86400:
                continue
            por = {}
            for a in (pop.get("animais") or {}).values():
                por[a.get("especie")] = por.get(a.get("especie"), 0) + 1
            snaps.append({"ts": time.time(), "por": por})
            del snaps[:-10]

    def municao_baixa(self):
        """Armas da mochila com 5 tiros ou menos no total (pente + câmara + reserva; lido do jogo a cada 15 s)."""
        if not self.em_reserva():
            return []
        eq = self.equipamento() or {}
        out = []
        for r in eq.get("municao") or []:
            if not isinstance(r, dict) or r.get("Spare") is None:
                continue
            reserva = int(r.get("Spare") or 0)
            na_arma = int(r.get("Amount") or 0) + int(r.get("Chamber") or 0)
            if reserva + na_arma <= 5:
                nome = re.sub(r"_C$", "", str(r.get("arma") or "")).replace("ID_", "").replace("_", " ").strip()
                out.append({"arma": nome, "reserva": reserva, "na_arma": na_arma, "total": reserva + na_arma, "max": r.get("max")})
        return out

    def alvejados(self):
        """Animais que levaram tiro seu neste mapa (alvejados.json, gravado pelo mod), por id."""
        arq = self.cache.json(self.caminho("alvejados.json"), None)
        if not isinstance(arq, dict) or not isinstance(arq.get("lista"), list):
            return {}
        if self.nivel() and arq.get("mapa") and arq["mapa"] not in self.nivel() and self.nivel() not in arq["mapa"]:
            return {}
        return {str(a.get("id")): a for a in arq["lista"] if isinstance(a, dict)}

    @staticmethod
    def situacao_alvejado(a, abatidos_ids):
        """Resumo para o card: fatal (morreu) ou ferido (vivo), com tiros e órgãos atingidos."""
        orgaos = []
        for o in a.get("orgaos") or []:
            n = missoes.nome_orgao(o)
            if n and n not in orgaos:
                orgaos.append(n)
        vital = missoes.acertou_vital(a.get("orgaos"))
        if a.get("morto") or a.get("vivo") is False or str(a.get("id")) in abatidos_ids:
            estado = "fatal"
        elif a.get("vivo"):
            estado = "ferido"
        else:
            estado = "incerto"
        return {"estado": estado, "tiros": int(a.get("tiros") or 0), "orgaos": orgaos[:5], "vital": vital}

    # ------------------------------------------------------------ divulgação: card da semana
    def card_semana(self):
        """Resumo dos últimos 7 dias do jogo nesta reserva, para a imagem de divulgação."""
        with self.lock:
            nv = self.nivel() if self.em_reserva() else None
            if not nv:
                nv = next((a.get("reserva") for a in reversed(self.dados.get("abates") or []) if a.get("reserva")), None)
            dia = self.dados.get("dia_jogo", 0)
            p = manejo.painel(self.dados, nv, nome_especie, grupo_de)
            ab = [a for a in self.dados.get("abates") or [] if a.get("reserva") == nv
                  and isinstance(a.get("dia_jogo"), int) and dia - a["dia_jogo"] < 7]
            melhor = max(ab, key=lambda a: a.get("pontos_trofeu") or 0, default=None)
            esp = {}
            for a in ab:
                esp[a.get("especie_nome") or a.get("grupo_nome") or "?"] = esp.get(a.get("especie_nome") or a.get("grupo_nome") or "?", 0) + 1
            pat = (self.estado_cache_patente() or {})
            return {"reserva": nv, "dia": dia, "abates": len(ab), "limpos": sum(1 for a in ab if (a.get("tiros") or 1) == 1),
                    "vitais": sum(1 for a in ab if a.get("vital")),
                    "avistados": sum(x["avistados"] for x in p["semana"]), "indice": p["indice"].get("valor"), "selo": p["indice"].get("selo"),
                    "especies": sorted(esp.items(), key=lambda x: -x[1])[:5],
                    "melhor": {"especie": melhor.get("especie_nome"), "pontos": melhor.get("pontos_trofeu"), "peso_kg": melhor.get("peso_kg"),
                               "genetica": melhor.get("genetica")} if melhor and melhor.get("pontos_trofeu") else None,
                    "patente": pat.get("patente"), "semana": p["semana"]}

    def estado_cache_patente(self):
        try:
            earl = self.pontos_earl()
            return extras.patente(self.reputacao_guardada(self.estado), earl["valor"], {t for t, _ in AGENTES})
        except Exception:
            return None

    def salvar_card(self, data_url, nome):
        import base64
        if not isinstance(data_url, str) or not data_url.startswith("data:image/png;base64,"):
            return {"ok": False, "erro": "Imagem inválida."}
        bruto = base64.b64decode(data_url.split(",", 1)[1])
        if len(bruto) > 8_000_000:
            return {"ok": False, "erro": "Imagem grande demais."}
        pasta = os.path.join(BASE_DIR, "Divulgacao")
        os.makedirs(pasta, exist_ok=True)
        nome = re.sub(r"[^\w\-]+", "-", str(nome or "card-semana"))[:60] + ".png"
        with open(os.path.join(pasta, nome), "wb") as f:
            f.write(bruto)
        return {"ok": True, "arquivo": os.path.join("Divulgacao", nome)}

    # ------------------------------------------------------------ sessão de jogo (resumo)
    def cuidar_sessao(self):
        agora = time.time()
        cred = (self.estado.get("moedas") or {}).get("Currency.Credits") if self.estado else None
        ligado = self.conectado() and self.em_reserva()
        se = getattr(self, "sessao", None)
        if ligado:
            if not se:
                self.sessao = {"inicio": agora, "visto": agora, "cred_ini": cred, "cred": cred,
                               "abates_ini": len(self.dados["abates"]), "pagas_ini": sum(1 for m in self.dados["missoes"] if m["status"] == "paga"),
                               "marcados_ini": len(self.dados.get("avistamentos") or []),
                               "alv_ini": {k: int(v.get("tiros") or 0) for k, v in self.alvejados().items()}}
            else:
                if isinstance(cred, (int, float)) and isinstance(se.get("cred"), (int, float)) and cred != se["cred"]:
                    dif = cred - se["cred"]
                    se["ganhos" if dif > 0 else "gastos"] = se.get("ganhos" if dif > 0 else "gastos", 0) + abs(dif)
                se["visto"], se["cred"] = agora, cred if cred is not None else se.get("cred")
        elif se and agora - se["visto"] > 600:       # 10 min sem jogo: a sessão acabou
            r = self.resumo_sessao()
            if r and r["minutos"] >= 5:
                self.dados.setdefault("sessoes", []).append(dict(r, fim=se["visto"]))
                del self.dados["sessoes"][:-20]
                self.salvar_pendente = True
            self.sessao = None

    def resumo_sessao(self):
        se = getattr(self, "sessao", None)
        if not se:
            ult = (self.dados.get("sessoes") or [None])[-1]
            return {"ativa": False, "ultima": ult}
        d = self.dados
        ganho = (se["cred"] - se["cred_ini"]) if isinstance(se.get("cred"), (int, float)) and isinstance(se.get("cred_ini"), (int, float)) else None
        return {"ativa": True, "inicio": se["inicio"], "minutos": int((se["visto"] - se["inicio"]) / 60),
                "abates": len(d["abates"]) - se["abates_ini"], "creditos": ganho,
                "ganhos": se.get("ganhos", 0), "gastos": se.get("gastos", 0),
                "contratos": sum(1 for m in d["missoes"] if m["status"] == "paga") - se["pagas_ini"],
                "avistados": len(d.get("avistamentos") or []) - se["marcados_ini"], "precisao": self.precisao_sessao(se)}

    def precisao_sessao(self, se):
        """Pontaria da sessão: acertos (o jogo só registra tiro que pega no animal), abates de um tiro só,
        acertos vitais, órgão mais atingido e animais feridos que ainda estão vivos."""
        abs_ = self.dados["abates"][se["abates_ini"]:]
        ini = se.get("alv_ini") or {}
        alv = self.alvejados()
        acertos = sum(max(0, int(v.get("tiros") or 0) - ini.get(k, 0)) for k, v in alv.items())
        feridos = sum(1 for k, v in alv.items() if v.get("vivo") and int(v.get("tiros") or 0) > ini.get(k, 0))
        orgaos = {}
        for a in abs_:
            for o in a.get("orgaos_nome") or []:
                if o not in ("Carne", "Osso"):
                    orgaos[o] = orgaos.get(o, 0) + 1
        return {"acertos": acertos, "um_tiro": sum(1 for a in abs_ if (a.get("tiros") or 1) == 1),
                "vitais": sum(1 for a in abs_ if a.get("vital")), "feridos_vivos": feridos,
                "orgao_top": max(orgaos, key=orgaos.get) if orgaos else None}

    # ------------------------------------------------------------ agenda do bando (horários que você viu nas zonas)
    def agenda_agora(self):
        if not self.em_reserva():
            return []
        agora = time.time()
        if agora - getattr(self, "_agenda_ts", 0) < 30:
            return getattr(self, "_agenda", [])
        self._agenda_ts = agora
        h = (self.estado or {}).get("hora")
        pos = (self.estado or {}).get("pos")
        if not isinstance(h, (int, float)):
            self._agenda = []
            return []
        hh = int(h)
        perto = lambda x: min(abs(x - hh), 24 - abs(x - hh)) <= 1
        melhor = {}
        for z in self.zonas():
            if not z.get("descoberta") or not z.get("horas") or not any(perto(x) for x in z["horas"]):
                continue
            dist = distancia_m(pos, {"x": z["x"], "y": z["y"], "z": 0}) if pos else None
            k = (z.get("especie"), z.get("tipo"))
            if k not in melhor or (dist or 1e9) < (melhor[k]["dist"] or 1e9):
                melhor[k] = {"especie": z.get("especie"), "especie_nome": z.get("especie_nome"), "grupo": z.get("grupo"), "tipo": z.get("tipo"),
                             "x": z["x"], "y": z["y"], "dist": round(dist) if dist else None, "vistos": z.get("vistos", 0)}
        self._agenda = sorted(melhor.values(), key=lambda a: a["dist"] or 1e9)[:6]
        return self._agenda

    def apagar_marca(self, id_):
        with self.lock:
            for lista in (self.dados.get("marcas") or {}).values():
                lista[:] = [m for m in lista if m.get("id") != id_]
            self.salvar_pendente = True
        return {"ok": True}

    def cuidar_desafio(self):
        """Desafio semanal do Earl: um por semana do jogo; vence no fim da semana."""
        d = self.dados
        dia = d.get("dia_jogo", 0)
        r = self.reserva()
        mudou = False
        for m in d["missoes"]:
            if m.get("prazo_dia") is not None and m["status"] in ("oferta", "ativa") and dia > m["prazo_dia"]:
                m["status"] = "abandonada"
                m["expirou"] = True
                mudou = True
        if r and self.em_reserva() and not any(m.get("desafio") and m["status"] in ("oferta", "ativa") for m in d["missoes"]) \
                and dia >= d.get("desafio_dia", -99) + 7:
            grupos, cap = self.info_gerador()
            m = missoes.desafio_semanal(grupos, nome_grupo, int(cap.get("nivel") or 0), dia)
            if m:
                m["reserva"] = r
                d["missoes"].append(m)
                d["desafio_dia"] = dia
                mudou = True
        if mudou:
            self.salvar_pendente = True

    def vigiar_zonas_novas(self):
        """Zona de necessidade que passou a descoberta vira evento (contrato de reconhecimento)."""
        if not self.em_reserva() or time.time() - getattr(self, "_zn_vista", 0) < 20:
            return
        self._zn_vista = time.time()
        nv = self.nivel()
        zs = self.zonas()
        if not zs:
            return
        achadas = {str(z.get("hash")): z for z in zs if z.get("descoberta") and z.get("hash") is not None}
        salvas = self.dados.setdefault("zonas_descobertas", {})
        if nv not in salvas:                # primeira vez nesta reserva: só guarda a base
            salvas[nv] = sorted(achadas)
            self.salvar_pendente = True
            return
        antes = set(salvas[nv])
        novas = [h for h in achadas if h not in antes]
        if not novas:
            return
        salvas[nv] = sorted(antes | set(novas))
        for h in novas:
            z = achadas[h]
            avaliar_missoes(self.dados, {"tipo": "zona_descoberta", "id": h, "grupo": z.get("grupo"),
                                         "especie": z.get("especie"), "ts": time.time()}, self.reserva())
        self.salvar_pendente = True

    PASTA_TROFEUS = os.path.join(BASE_DIR, "trofeus")

    def print_trofeu(self, reg):
        """Print da tela do PC (tecla F9; só no Windows com Pillow)."""
        try:
            from PIL import ImageGrab
            os.makedirs(self.PASTA_TROFEUS, exist_ok=True)
            nome = time.strftime("trofeu_%Y%m%d_%H%M%S.jpg")
            if reg.get("sem_hud"):
                time.sleep(0.15)             # o mod acabou de esconder o HUD: espera o jogo desenhar um quadro sem ele
            img = ImageGrab.grab(all_screens=False).convert("RGB")
            if reg.get("sem_hud"):
                self.enviar_comando(["hud_volta"])
            img.save(os.path.join(self.PASTA_TROFEUS, nome), quality=88)
            with self.lock:
                reg["arquivo"] = nome
                self.salvar_pendente = True
                self.foto_nova = {"ts": time.time(), "arquivo": nome}
                self.hud_oculto_ate = 0      # devolve os contratos à tela do jogo
                self.escrever_hud()
        except Exception as e:
            print("print do troféu falhou:", e)
            self.hud_oculto_ate = 0

    def apagar_foto(self, ts):
        """Tira a foto da Sala de troféus e apaga a cópia do app (a original do jogo não é mexida)."""
        lista = self.dados.get("trofeus") or []
        alvo = next((t for t in lista if abs((t.get("ts") or 0) - ts) < 0.001), None)
        if not alvo:
            return False
        lista.remove(alvo)
        for k in ("arquivo", "arquivo_auto"):
            n = alvo.get(k)
            if n and re.fullmatch(r"trofeu_[\w]+\.jpg", n):
                try:
                    os.remove(os.path.join(self.PASTA_TROFEUS, n))
                except OSError:
                    pass
        self.salvar_pendente = True
        return True

    def vigiar_hora_sair(self):
        """02/12: "Hora de sair para a tocaia" (uma vez por plano), agora no app do PC para o celular avisar também
        em segundo plano. Não fala se você já está no círculo da tocaia."""
        e = getattr(self, "emboscada_ativa", None)
        st = self.estado or {}
        h, pos = st.get("hora"), st.get("pos")
        if not e or not isinstance(h, (int, float)) or not isinstance(pos, dict):
            return
        sair = str(e.get("sair") or "")
        m_ = re.fullmatch(r"(\d+)h(\d+)", sair)
        if not m_:
            return
        chave = str(e.get("criada"))
        if self.dados.get("sair_avisado") == chave:
            return
        falta = ((int(m_.group(1)) + int(m_.group(2)) / 60 - h) % 24 + 24) % 24
        esp = e.get("espera") or {}
        no_ponto = "x" in esp and math.hypot(pos["x"] - esp["x"], pos["y"] - esp["y"]) / 100 < missoes.RAIO_TOCAIA_M
        if falta < 0.1 and not no_ponto:
            self.dados["sair_avisado"] = chave
            self.salvar_pendente = True
            self.avisar(f"Hora de sair para a tocaia de {e.get('especie_nome') or 'animais'}"
                        + (f". Viagem rápida até {e['viagem']}" if e.get("viagem") else "") + ".",
                        titulo="Hora de sair", sub=e.get("especie_nome"), icone="trilha")

    def vigiar_licencas(self):
        """Espécies da reserva atual com 1 ou 0 animal restante na licença (aviso no mapa)."""
        if not self.em_reserva() or time.time() - getattr(self, "_lic_vista", 0) < 5:
            return
        self._lic_vista = time.time()
        lic_mod, todas = self.licencas()
        alerta = []
        for l in (lic_mod or {}).get("licencas") or []:
            info = extras.licenca_da_especie(l.get("tag"), lic_mod, todas)
            if info and info.get("restam") is not None and info["restam"] <= 1:
                alerta.append({"tag": l["tag"], "especie_nome": nome_especie(l["tag"]), "restam": info["restam"], "max": info["max"]})
        self.licencas_alerta = sorted(alerta, key=lambda x: (x["restam"], x["especie_nome"]))
        zeradas = sorted({x["especie_nome"] for x in alerta if x["restam"] == 0 and x["especie_nome"]})
        antes = getattr(self, "_lic_zeradas", None)
        self._lic_zeradas = zeradas
        novas = [n for n in zeradas if antes is not None and n not in antes]
        if novas:
            self.avisar(f"Acabou a licença de {' e '.join(novas)}.", titulo="Licença acabou", icone="trilha")

    # --- comandos do cão pelo app (02/12): funcionam também dentro das estruturas de caça, onde o jogo desliga a roda
    CAO_COMANDOS = {"Callback": "Vem", "Heel": "Junto", "Stay": "Fica", "Retrieve": "Traz", "Trail": "Rastrear", "Treat": "Carinho"}

    # O jogo só aceita comando com o cão a até ~70 m de você (o usuário mediu em 02/12). "Ir até o ponto" vale
    # de qualquer distância: com o cão longe, o app primeiro o chama para perto e aplica o comando quando ele chega.
    CAO_ALCANCE_M, CAO_PERTO_M, CAO_ESPERA_S = 70, 25, 90

    def dist_cao(self):
        c, p = (self.estado or {}).get("cao") or {}, (self.estado or {}).get("pos") or {}
        if not all(isinstance(v.get(k), (int, float)) for v in (c, p) for k in ("x", "y")):
            return None
        return math.hypot(c["x"] - p["x"], c["y"] - p["y"]) / 100

    def chamar_cao_perto(self):
        """Manda o cão até 4 m de você (ao lado), pela ordem de ir até um ponto."""
        p = (self.estado or {}).get("pos") or {}
        yaw = math.radians(((self.estado or {}).get("yaw") or 0) + 90)
        x, y = p["x"] + math.cos(yaw) * 400, p["y"] + math.sin(yaw) * 400
        return self.enviar_comando([f"cao_ir {x:.0f} {y:.0f}"])

    def vigiar_cao_pendente(self):
        """Comando guardado enquanto o cão vinha de longe: aplica quando ele chega perto (ou desiste)."""
        pend = getattr(self, "_cao_pend", None)
        if not pend:
            return
        d = self.dist_cao()
        if d is not None and d <= self.CAO_PERTO_M:
            self._cao_pend = None
            self.enviar_comando([f"cao {pend['acao']}"])
        elif (d is not None and not pend.get("teleporte") and time.time() - pend["ts"] > 8
              and d > (pend.get("d0") or d) - 5):
            # 8 s e ele não saiu do lugar (em "fica" o jogo ignora "ir até"): traz para o seu lado
            pend["teleporte"] = True
            self.enviar_comando(["cao_teleporte"])
        elif time.time() - pend["ts"] > self.CAO_ESPERA_S or not self.em_reserva():
            self._cao_pend = None
            self.aviso_tecla = {"ts": time.time(), "texto": f"Cão: {self.CAO_COMANDOS.get(pend['acao'], pend['acao'])} não foi (ele não chegou perto a tempo)."}

    # 02/12 (antes do Advanced Dogs de 9/12): comandos que o jogo tem para o cão (o mod grava cao_comandos.txt).
    # Os que o app ainda não conhece aparecem no cão do mapa como "novos", com um nome provável em português.
    CAO_NOMES_PROVAVEIS = {"Follow": "Seguir", "Bay": "Acuar", "Baying": "Acuar", "Point": "Amarrar (apontar a caça)",
                           "Search": "Procurar", "Seek": "Procurar", "Flush": "Levantar a caça", "Track": "Seguir o rastro",
                           "Fetch": "Buscar", "Guard": "Vigiar", "Quiet": "Quieto", "Sit": "Senta", "Down": "Deita",
                           "Bark": "Latir", "Hunt": "Caçar", "Sniff": "Farejar", "Scent": "Farejar", "Drive": "Tocar a caça",
                           "Chase": "Perseguir", "Hold": "Segurar", "Release": "Soltar", "Steady": "Firme"}

    def comandos_cao_jogo(self):
        try:
            mt = os.path.getmtime(self.caminho("cao_comandos.txt"))
        except OSError:
            return []
        c = getattr(self, "_cao_cmds", None)
        if not c or c[0] != mt:
            try:
                with open(self.caminho("cao_comandos.txt"), encoding="utf-8") as f:
                    nomes = [l.strip() for l in f if re.fullmatch(r"[A-Za-z]\w{0,39}", l.strip())]
            except OSError:
                nomes = []
            c = self._cao_cmds = (mt, nomes)
        return c[1]

    def cao_comandos_novos(self):
        conhecidos = set(self.CAO_COMANDOS) | {"GotoLocation", "Follow"}
        return [{"k": n, "nome": self.CAO_NOMES_PROVAVEIS.get(n) or re.sub(r"(?<!^)([A-Z])", r" \1", n)}
                for n in self.comandos_cao_jogo() if n not in conhecidos]

    def comando_cao(self, corpo):
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        if not ((self.estado or {}).get("cao")):
            return {"ok": False, "erro": "Seu cão não está em campo."}
        acao = str(corpo.get("acao") or "")
        self._cao_pend = None                     # comando novo substitui o que estava esperando
        if acao in self.CAO_COMANDOS:
            d = self.dist_cao()
            if d is not None and d > self.CAO_ALCANCE_M:
                if not self.chamar_cao_perto():
                    return {"ok": False, "erro": "O jogo não está respondendo."}
                self._cao_pend = {"acao": acao, "ts": time.time(), "d0": d}
                return {"ok": True, "aviso": f"{self.CAO_COMANDOS[acao]}: o cão está a {d:.0f} m (o jogo só aceita até {self.CAO_ALCANCE_M} m). Chamei ele para perto; o comando vai quando ele chegar."}
            linha = f"cao {acao}"
        elif acao in self.comandos_cao_jogo():
            linha = f"cao {acao}"                  # comando novo do jogo (Advanced Dogs)
        elif acao == "mira":
            linha = "cao_mira"
        elif acao == "ir":
            try:
                x, y = float(corpo["x"]), float(corpo["y"])
            except (KeyError, TypeError, ValueError):
                return {"ok": False, "erro": "Ponto inválido."}
            linha = f"cao_ir {x:.0f} {y:.0f}"
        else:
            return {"ok": False, "erro": "Comando desconhecido."}
        if not self.enviar_comando([linha]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True}

    CARRO_RAIO_M = 60

    def ponto_viagem_perto(self, pos):
        """O ponto de viagem rápida mais perto: agente, acampamento ou torre descobertos, ou
        uma barraca do app. Os mesmos lugares para onde o app deixa viajar (PODE_IR no app.js)."""
        if not isinstance(pos, dict) or "x" not in pos:
            return None
        cands = [(p.get("nome") or p.get("categoria"), p) for p in self.pois()
                 if p.get("categoria") in ("npc", "acampamento", "torre") and p.get("descoberto") and "x" in p]
        cands += [(b.get("nome") or "Barraca", b) for b in self.barracas() if not b.get("pendente") and "x" in b]
        melhor = None
        for nome, p in cands:
            d = math.hypot(p["x"] - pos["x"], p["y"] - pos["y"]) / 100
            if melhor is None or d < melhor[1]:
                melhor = (nome, d)
        return melhor            # (nome, metros) do mais perto, mesmo longe; quem chama confere o raio

    def trazer_carro(self, corpo):
        """Traz o último carro usado para ~12 m de um ponto (acampamento), do lado de onde você vem."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        try:
            x, y = float(corpo["x"]), float(corpo["y"])
            z = float(corpo["z"]) if corpo.get("z") not in (None, "") else None
        except (KeyError, TypeError, ValueError):
            return {"ok": False, "erro": "Ponto inválido."}
        p = (self.estado or {}).get("pos") or {}
        dx, dy = (p.get("x", x + 1) - x), (p.get("y", y) - y)
        n = math.hypot(dx, dy) or 1.0
        x, y = x + dx / n * 1200, y + dy / n * 1200
        if not self.enviar_comando([f"carro {x:.0f} {y:.0f}" + (f" {z:.0f}" if z is not None else "")]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True}

    def ir_ate(self, corpo):
        """Viagem rápida até um ponto descoberto do mapa (acampamento, torre, agente, cabana...)."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        try:
            x, y = float(corpo["x"]), float(corpo["y"])
            z = float(corpo["z"]) if corpo.get("z") not in (None, "") else None
        except (KeyError, TypeError, ValueError):
            return {"ok": False, "erro": "Ponto inválido."}
        # chega a 10 m do ponto, do lado de onde você vem (no centro da estrutura o jogo prende o caçador)
        p = (self.estado or {}).get("pos") or {}
        dx, dy = (p.get("x", x + 1) - x), (p.get("y", y) - y)
        n = math.hypot(dx, dy) or 1.0
        x, y = x + dx / n * 1000, y + dy / n * 1000
        self.pausa_pos_ate = time.time() + 45        # não grava "último local" no meio da viagem (o mapa ainda carrega)
        # com a altura do ponto (o traço do chão falha quando o destino está longe e o terreno ainda não carregou)
        self.vigiar_queda(x, y, z)
        if not self.enviar_comando([f"teleport {x:.0f} {y:.0f}" + (f" {z:.0f}" if z is not None else "")]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True}

    # ------------------------------------------------------------ câmeras de trilha: saíram (v0.1.72)
    def reembolsar_cameras(self):
        """O jogo só tem animais a ~750 m de você, então as câmeras saíram da loja: devolve o que foi pago, uma vez."""
        d = self.dados
        if d.get("cameras_reembolsadas") or not self.em_reserva():
            return
        cams = [c for lista in (d.get("cameras") or {}).values() for c in lista if not c.get("falhou") and not c.get("pendente")]
        valor = 150 * len(cams)
        if valor and not self.enviar_comando([f"add_credits {valor} reembolso_cameras"]):
            return
        d["cameras_reembolsadas"] = {"valor": valor, "ts": time.time()}
        d.pop("cameras", None)
        d.pop("camera_registros", None)
        if valor:
            self.aviso_app = {"texto": f"As câmeras saíram da loja. Devolvemos ${valor} ({len(cams)} câmera{'s' if len(cams) != 1 else ''}).", "ts": time.time()}
        salvar_json(DADOS_PATH, d)

    # ------------------------------------------------------------ barracas (Loja do Earl)
    PRECO_BARRACA, MAX_BARRACAS = 300, 15          # 02/12: 10 -> 15 por reserva (pedido do usuário)

    def barracas(self):
        return [b for b in (self.dados.get("barracas") or {}).get(self.reserva() or "", []) if not b.get("falhou")]

    def acao_barraca(self, corpo):
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        reserva = self.reserva()
        acao = corpo.get("acao")
        lista = self.dados.setdefault("barracas", {}).setdefault(reserva, [])
        lista[:] = [b for b in lista if not b.get("falhou")]
        if acao == "comprar":
            if len(lista) >= self.MAX_BARRACAS:
                return {"ok": False, "erro": f"Você já tem {self.MAX_BARRACAS} barracas nesta reserva. Desmonte uma primeiro."}
            cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
            if cred < self.PRECO_BARRACA:
                return {"ok": False, "erro": "Créditos insuficientes."}
            # a barraca é montada 10 m à sua frente (com a barraca 3D ligada o mod mede o chão ali)
            p = (self.estado or {}).get("pos")
            if not p or self.estado.get("chao") is False:
                return {"ok": False, "erro": "Fique parado no chão para montar a barraca."}
            x, y, z = float(p["x"]), float(p["y"]), float(p.get("z") or 0)
            if self.barraca_fisica():
                yaw = math.radians((self.estado or {}).get("yaw") or 0)
                x, y = x + math.cos(yaw) * 1000, y + math.sin(yaw) * 1000
            ref = uuid.uuid4().hex[:6]
            if not self.enviar_comando([f"cobrar {self.PRECO_BARRACA} {ref}"]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
            lista.append({"id": ref, "x": x, "y": y, "z": z, "nome": f"Barraca {len(lista) + 1}", "ts": time.time(), "pendente": ref})
        elif acao == "carro":
            b = next((b for b in lista if b["id"] == corpo.get("id")), None)
            if not b:
                return {"ok": False, "erro": "Barraca não encontrada."}
            # 8 m ao lado da barraca (o jogo leva o último carro usado, com o setup dele)
            alvo = f"carro {b['x'] + 800:.0f} {b['y']:.0f}" + (f" {b['z']:.0f}" if b.get("z") is not None else "")
            if not self.enviar_comando([alvo]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
        elif acao == "desmontar":
            lista[:] = [b for b in lista if b["id"] != corpo.get("id")]
        elif acao == "ir":
            b = next((b for b in lista if b["id"] == corpo.get("id")), None)
            if not b:
                return {"ok": False, "erro": "Barraca não encontrada."}
            self.pausa_pos_ate = time.time() + 15
            # 10 m a oeste da barraca (o carro fica 8 m a leste); a altura ali é outra, então o mod mede o chão
            alvo = f"teleport {b['x'] - 1000:.0f} {b['y']:.0f}"
            self.pausa_pos_ate = time.time() + 45
            self.vigiar_queda(b["x"] - 1000, b["y"], None)
            if not self.enviar_comando([alvo]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
        else:
            return {"ok": False, "erro": "Ação inválida."}
        salvar_json(DADOS_PATH, self.dados)
        return {"ok": True, "barracas": self.barracas()}

    def recarregar_municao(self):
        """Enche a reserva de munição das armas da mochila (no jogo a munição não custa nada)."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        ref = uuid.uuid4().hex[:6]
        if not self.enviar_comando([f"municao 0 {ref}"]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True, "ref": ref}

    def comprar_licenca(self, tag):
        if not re.fullmatch(r"Animals\.Types\.[\w.]+", tag or ""):
            return {"ok": False, "erro": "Espécie inválida."}
        lic_mod, todas = self.licencas()
        info = extras.licenca_da_especie(tag, lic_mod, todas)
        if not info:
            return {"ok": False, "erro": "Esta espécie não tem licença no jogo."}
        if not self.em_reserva() or not info["comprar_aqui"]:
            return {"ok": False, "erro": "A licença só pode ser comprada dentro da reserva onde a espécie vive."}
        cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
        if info["preco"] > cred:
            return {"ok": False, "erro": "Créditos insuficientes."}
        ref = uuid.uuid4().hex[:6]
        if not self.enviar_comando([f"licenca {tag} {int(info['preco'])} {ref}"]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        self._licencas_pedidas = 0
        return {"ok": True, "ref": ref}

    def dados_kit(self, tag):
        dados = self.cache.json(self.caminho("jogo_dados.json"), None)
        if not dados:
            return {"pronto": False}
        lida = self._lida_mochila()
        lic_mod, lic_todas = self.licencas()
        with self.lock:
            r = extras.kit_especie(dados, self.tabela_calibres(), self.equipamento(), lida, tag, nome_especie, lic_mod, lic_todas)
        r["pronto"] = True
        r["em_reserva"] = self.em_reserva()
        r["fila"] = getattr(self, "_mochila_fila_ate", 0) > time.time()
        r["sugestao"] = extras.sugestao_kit(r)
        return r

    def dados_mochila(self, ids=None, especies=None):
        agora = time.time()
        dados = self.cache.json(self.caminho("jogo_dados.json"), None)
        lida = self._lida_mochila()
        do_jogo = self.contratos_jogo()
        with self.lock:
            ativas = self.por_status("ativa") + do_jogo
            escolhidas = [m for m in ativas if not ids or m["id"] in ids]
            if not dados:
                return {"pronto": False}
            # espécies escolhidas na Mochila entram como "alvos" junto com os contratos
            validas = {a.get("tag") for a in dados.get("animais", [])}
            alvos = [t for t in (especies or []) if t in validas]
            extras_alvo = [{"id": "esp:" + t, "titulo": nome_especie(t), "tipo": "abater_grupo", "grupo": grupo_de(t)[0], "especie": t}
                           for t in alvos]
            r = extras.mochila(dados, self.tabela_calibres(), self.equipamento(), lida, escolhidas + extras_alvo,
                               nome_especie, grupo_de, nome_grupo)
            reserva = (self.nivel() or "").lower().split("_")[0]
            r["especies"] = sorted(
                [{"tag": a["tag"], "nome": nome_especie(a["tag"]) or a.get("titulo"),
                  "reservas": sorted({extras.nome_mapa(m) for m in a.get("mapas") or []} - {"Rancho"}),
                  "aqui": bool(reserva) and any(reserva in (m or "").lower() for m in a.get("mapas") or []),
                  "escolhida": a["tag"] in alvos}
                 for a in dados.get("animais", []) if a.get("tag") and not a["tag"].endswith(".Hub")],
                key=lambda e: (not e["aqui"], e["nome"] or ""))
            r["pronto"] = True
            r["ativas"] = [{"id": m["id"], "titulo": m["titulo"], "escolhida": m in escolhidas, "do_jogo": bool(m.get("do_jogo")),
                            "vendedor": m.get("vendedor")} for m in ativas]
            r["em_reserva"] = self.em_reserva()
            r["no_jogo"] = r["em_reserva"]
            r["lida_idade"] = round(agora - lida["ts"]) if lida and lida.get("ts") else None
            r["fila"] = getattr(self, "_mochila_fila_ate", 0) > agora
            r["tem_anterior"] = bool(self.dados.get("setup_anterior"))
            r["especies_salvas"] = self.dados.get("mo_especies")
            r["setups"] = [x.get("nome") for x in self.dados.get("setups") or []]
            return r

    def acao_mochila(self, corpo):
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo para mexer na mochila."}
        acao = corpo.get("acao")
        ok_id = lambda x: bool(x) and bool(re.fullmatch(r"[\w:.\-]+", str(x)))
        tipos = ("Inventory.Weapon", "Inventory.Objects", "Inventory.GPS")
        linhas = []
        if acao == "por" and ok_id(corpo.get("item")) and corpo.get("tipo") in tipos:
            linhas = [f"mochila por {corpo['item']} {corpo['tipo']} {max(0, int(corpo.get('idx') or 0))}"]
        elif acao == "tirar" and ok_id(corpo.get("item")):
            linhas = [f"mochila tirar {corpo['item']}"]
        elif acao == "municao" and ok_id(corpo.get("arma")) and ok_id(corpo.get("municao")):
            linhas = [f"mochila municao {corpo['arma']} {corpo['municao']}"]
        elif acao == "acessorio" and ok_id(corpo.get("arma")) and ok_id(corpo.get("acessorio")):
            linhas = [f"mochila acessorio {corpo['arma']} {corpo['acessorio']}"]
        elif acao == "tirar_acessorio" and ok_id(corpo.get("arma")) and ok_id(corpo.get("acessorio")):
            linhas = [f"mochila tirar_acessorio {corpo['arma']} {corpo['acessorio']}"]
        elif acao in ("kit", "kit_auto") and ok_id(corpo.get("tag")):
            kit = self.dados_kit(corpo["tag"])
            if not kit.get("pronto") or not kit.get("lida"):
                return {"ok": False, "erro": "A mochila ainda não foi lida do jogo. Espere alguns segundos."}
            escolha = corpo.get("escolha") if acao == "kit" else extras.sugestao_kit(kit, corpo.get("espaco"))
            linhas, _ = extras.plano_kit(kit, escolha if isinstance(escolha, dict) else {})
            linhas = [l for l in linhas if all(ok_id(x) for x in l.split()[2:])]
            if not linhas:
                return {"ok": True, "nada": True}
        elif acao == "kit_previa" and ok_id(corpo.get("tag")):
            kit = self.dados_kit(corpo["tag"])
            escolha = corpo.get("escolha") if isinstance(corpo.get("escolha"), dict) else extras.sugestao_kit(kit, corpo.get("espaco"))
            _, resumo = extras.plano_kit(kit, escolha)
            return {"ok": True, "resumo": resumo, "escolha": escolha}
        elif acao == "montar":
            ids = [str(x) for x in (corpo.get("missoes") or [])] or None
            esp = [str(x) for x in (corpo.get("especies") or []) if re.fullmatch(r"[\w.]+", str(x))]
            plano = self.dados_mochila(ids, esp).get("plano") or []
            for t in plano:
                if t["acao"] == "por" and ok_id(t["item"]):
                    linhas.append(f"mochila por {t['item']} {t['tipo']} {int(t['idx'])}")
                elif t["acao"] == "municao" and ok_id(t["arma"]) and ok_id(t["municao"]):
                    linhas.append(f"mochila municao {t['arma']} {t['municao']}")
            if not linhas:
                return {"ok": True, "nada": True}
        elif acao == "setup_voltar":
            linhas = self.plano_setup(self.dados.get("setup_anterior"))
            if linhas is None:
                return {"ok": False, "erro": "Ainda não há um setup anterior guardado."}
            if not linhas:
                return {"ok": True, "nada": True}
        elif acao == "setup_aplicar":
            setups = self.dados.get("setups") or []
            i = int(corpo.get("idx") if str(corpo.get("idx", "")).isdigit() else -1)
            if not 0 <= i < len(setups):
                return {"ok": False, "erro": "Setup não encontrado."}
            linhas = self.plano_setup(setups[i].get("foto"))
            if not linhas:
                return {"ok": True, "nada": True}
        else:
            return {"ok": False, "erro": "Ação inválida."}
        linhas, erro = self.com_compras(linhas)
        if erro:
            return {"ok": False, "erro": erro}
        foto = self.foto_setup()
        if foto:
            self.dados["setup_anterior"] = foto      # "Setup anterior" = como estava antes desta troca
        if acao in ("setup_voltar", "setup_aplicar"):
            fase1 = [l for l in linhas if l.split()[0] == "mochila" and l.split()[1] in ("tirar", "por")]
            fase2 = [l for l in linhas if l not in fase1]
            if fase1 and fase2:
                # a arma recém-posta demora para aceitar acessórios: manda munição/acessórios depois
                if not self.enviar_comando(fase1):
                    return {"ok": False, "erro": "O jogo não está respondendo."}
                threading.Timer(len(fase1) + 4, lambda: self.enviar_comando(fase2)).start()
                total = len(fase1) + 4 + len(fase2)
                self._mochila_fila_ate = time.time() + total + 3
                self._mochila_pedida = time.time() + total
                return {"ok": True, "trocas": len(linhas), "segundos": total + 2}
        if not self.enviar_comando(linhas):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        # o mod faz uma troca por segundo e depois salva e relê
        self._mochila_fila_ate = time.time() + len(linhas) + 3
        self._mochila_pedida = time.time() + len(linhas)
        return {"ok": True, "trocas": len(linhas), "segundos": len(linhas) + 2}

    def com_compras(self, linhas):
        """Munição/acessório que você ainda não comprou: compra antes de montar (o jogo não aceita item não comprado)."""
        equip = self.equipamento()
        comprados = {b["id"] for b in equip.get("comprados", [])}
        cat = {c.get("id"): c for c in self.catalogo()}
        cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
        saida, custo = [], 0
        for l in linhas:
            partes = l.split()
            if len(partes) == 4 and partes[1] in ("municao", "acessorio"):
                item = cat.get(partes[3]) or {}
                if item and partes[3] not in comprados and not item.get("padrao"):
                    custo += item.get("preco") or 0
                    if custo > cred:
                        return None, f"Créditos insuficientes para comprar {item.get('nome') or partes[3]}."
                    saida.append(f"comprar {partes[3]} {uuid.uuid4().hex[:6]}")
                    comprados.add(partes[3])
            saida.append(l)
        return saida, None

    # ------------------------------------------------------------ setups da mochila (anterior e salvos)
    def foto_setup(self):
        """Retrato da mochila agora: o que está em cada espaço e munição/acessórios de cada arma."""
        lida = self._lida_mochila()
        if not lida or not lida.get("itens"):
            return None
        itens = [{"tipo": i.get("tipo"), "idx": i.get("idx"), "item": i.get("item")} for i in lida["itens"]
                 if i.get("tipo") in ("Inventory.Weapon", "Inventory.Objects") and i.get("item")]
        mun = lida.get("municao") if isinstance(lida.get("municao"), dict) else {}
        return {"itens": itens, "armas": {k: list(v) for k, v in mun.items()}, "ts": time.time()}

    def plano_setup(self, foto):
        """Comandos para deixar a mochila igual à foto (None = sem foto)."""
        if not foto:
            return None
        agora = self.foto_setup()
        if not agora:
            return []
        ok_id = lambda x: bool(x) and bool(re.fullmatch(r"[\w:.\-]+", str(x)))
        atual = {(i["tipo"], i["idx"]): i["item"] for i in agora["itens"]}
        onde = {i["item"]: (i["tipo"], i["idx"]) for i in agora["itens"]}
        linhas = []
        for i in foto.get("itens") or []:
            chave = (i.get("tipo"), i.get("idx"))
            if atual.get(chave) == i.get("item") or not ok_id(i.get("item")):
                continue
            if i["item"] in onde:
                linhas.append(f"mochila tirar {i['item']}")
            linhas.append(f"mochila por {i['item']} {i['tipo']} {int(i['idx'])}")
        armas_agora = agora.get("armas") or {}
        for arma, quer in (foto.get("armas") or {}).items():
            if not ok_id(arma):
                continue
            tem = set(armas_agora.get(arma) or [])
            for x in quer:
                if x not in tem and ok_id(x):
                    linhas.append(f"mochila {'municao' if '_Ammo_' in x else 'acessorio'} {arma} {x}")
            for x in tem - set(quer):
                if "_Ammo_" not in x and ok_id(x):
                    linhas.append(f"mochila tirar_acessorio {arma} {x}")
        return linhas

    def setups(self, corpo):
        """Predefinições de setup com nome: listar, salvar o atual, apagar."""
        lista = self.dados.setdefault("setups", [])
        acao = corpo.get("acao")
        if acao == "salvar":
            nome = str(corpo.get("nome") or "").strip()[:40] or f"Setup {len(lista) + 1}"
            foto = self.foto_setup()
            if not foto:
                return {"ok": False, "erro": "A mochila ainda não foi lida do jogo."}
            lista.append({"nome": nome, "foto": foto})
            del lista[:-20]
        elif acao == "apagar" and str(corpo.get("idx", "")).isdigit() and int(corpo["idx"]) < len(lista):
            lista.pop(int(corpo["idx"]))
        elif acao == "renomear" and str(corpo.get("idx", "")).isdigit() and int(corpo["idx"]) < len(lista):
            lista[int(corpo["idx"])]["nome"] = str(corpo.get("nome") or "").strip()[:40] or lista[int(corpo["idx"])]["nome"]
        salvar_json(DADOS_PATH, self.dados)
        return {"ok": True, "setups": [{"nome": x["nome"], "armas": [i["item"].split("ID_", 1)[-1].replace("_", " ")
                                                                    for i in x["foto"]["itens"] if i["tipo"] == "Inventory.Weapon"]}
                                       for x in lista],
                "tem_anterior": bool(self.dados.get("setup_anterior"))}

    def dados_loja(self):
        with self.lock:
            lida = self._lida_mochila(pedir=False) or {}      # a Loja só usa a última leitura (não pede leitura ao jogo)
            na_mochila = {i.get("item") for i in lida.get("itens") or [] if i.get("item")}
            jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
            icones = {i.get("id"): i.get("icone") for i in jd.get("itens", []) if i.get("id") and i.get("icone")}
            r = extras.loja(self.catalogo(), self.equipamento(), na_mochila, icones)
            r["creditos"] = (self.estado.get("moedas") or {}).get("Currency.Credits")
            r["compras"] = self.dados["compras"][-5:]
            return r

    def dados_enciclopedia(self):
        dados = self.cache.json(self.caminho("jogo_dados.json"), None)
        with self.lock:
            if dados:
                return extras.enciclopedia_jogo(dados, self.tabela_calibres(), self.equipamento(), self.dados["abates"],
                                                self.dados["especies_vistas"], nome_especie, grupo_de)
            return {"pronto": False}

    def comprar(self, id_):
        with self.lock:
            item = next((c for c in self.catalogo() if c.get("id") == id_), None)
            if not item:
                return {"ok": False, "erro": "Item não encontrado no catálogo."}
            if not self.em_reserva():
                return {"ok": False, "erro": "Entre numa reserva para comprar."}
            cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
            if (item.get("preco") or 0) > cred:
                return {"ok": False, "erro": "Créditos insuficientes."}
            ref = uuid.uuid4().hex[:6]
            if not self.enviar_comando([f"comprar {id_} {ref}"]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True, "ref": ref}

    def resultado_compra(self, ref):
        with self.lock:
            ev = next((e for e in reversed(self.dados["compras"]) if e.get("ref") == ref), None)
        if not ev:
            return {"pronto": False}
        return {"pronto": True, "ok": bool(ev.get("ok")), "saldo": ev.get("depois")}

    # --- ciclo
    def texto_hud(self, m):
        """Linha do objetivo no formato da caixa de contratos do jogo (<Target> destaca o número)."""
        desc = re.sub(r"\s+\([^)]*\)", "", (m.get("descricao") or m.get("titulo") or "")).strip().rstrip(".")
        desc = re.sub(r"\s+nº\s*\d+", " que você marcou", desc)      # contratos antigos traziam o número interno do animal
        desc = re.sub(r"(\d+(?:[–-]\d+)?(?:\s*m\b|%)?)", r"<Target>\1</>", desc, count=1)
        texto = ("Earl (temporada): " if m.get("temporada") else "Earl: ") + desc
        meta = int(m.get("meta") or 1)
        prog = min(int(m.get("progresso") or 0), meta)
        feito = m["status"] != "ativa"
        progresso = f"<Progress>{meta if feito else prog}</> / {meta}"
        limpo = lambda t: str(t).replace("\t", " ").replace("\n", " ").replace("\r", " ")
        return "O\t" + limpo(texto) + "\t" + progresso + "\t" + ("1" if feito else "0")

    def linhas_hud_manejo(self):
        """Até 3 linhas de manejo na caixa de objetivos do jogo: defesos e a cota da espécie que você está caçando.
        Cache de 10 s."""
        c = getattr(self, "_hud_mj", None)
        if c and time.time() - c[0] < 10:
            return c[1]
        limpo = lambda t: str(t).replace("\t", " ").replace("\n", " ")
        nv, dia = self.nivel(), self.dados.get("dia_jogo", 0)
        out = []
        for t, d in ((self.dados.get("defeso") or {}).get(nv) or {}).items():
            if d["ate"] >= dia:
                out.append("O\t" + limpo(f"Manejo: <Target>{(nome_especie(t) or '').lower()}</> em defeso até o dia {d['ate']}") + "\t\t0")
        # espécie em foco: a última marcada nos últimos 20 minutos
        foco = None
        marc = [m for m in (self.dados.get("marcados") or {}).values() if m.get("especie") and time.time() - (m.get("ts") or 0) < 1200]
        if marc:
            foco = max(marc, key=lambda m: m.get("ts") or 0)["especie"]
        if foco:
            ano = (self.dados.get("ano_manejo") or {}).get(nv) or {"inicio": dia, "fim": dia + manejo.ANO_DIAS - 1}
            abs_ = [a for a in self.dados.get("abates") or [] if a.get("reserva") == nv]
            abs_ano = [a for a in abs_ if ano["inicio"] <= (a.get("dia_jogo") or 0) <= ano["fim"]]
            avist = [a for a in self.dados.get("avistamentos") or [] if a.get("reserva") == nv]
            cot = next((x for x in self.cotas_mistas(self.pop_aqui(nv), ano.get("censo_ini"), abs_ano, avist, abs_, ano["inicio"], ano["fim"])
                        if x["tag"] == foco), None)
            if cot and cot["cota"]:
                out.append("O\t" + limpo(f"Manejo: cota de <Target>{(cot['nome'] or '').lower()}</> no ano") + "\t"
                           + f"<Progress>{min(cot['feitos'], cot['cota'])}</> / {cot['cota']}" + "\t0")
        out = out[:3]
        self._hud_mj = (time.time(), out)
        return out

    def escrever_hud(self):
        linhas = ["T\tContratos do Velho Earl"]
        if "hud" in compat.ruins(self.dados.get("compat")):
            linhas = []
        if linhas and self.cfg.get("contratos_no_jogo", True) and time.time() > getattr(self, "hud_oculto_ate", 0):
            agora = time.time()
            r = self.reserva()
            for m in self.dados["missoes"]:
                if m.get("reserva") and m["reserva"] != r:
                    continue
                recente = m["status"] == "concluida" or (m["status"] == "paga" and agora - (m.get("pago_em") or 0) < 5)
                if m["status"] == "ativa" or recente:
                    linhas.append(self.texto_hud(m))
        if linhas and self.cfg.get("manejo_no_jogo", True) and self.em_reserva():
            try:
                linhas += self.linhas_hud_manejo()
            except Exception as e:
                print("hud manejo:", e)
        txt = "\n".join(linhas) + "\n"
        if txt != getattr(self, "_hud_txt", None):
            try:
                with open(self.caminho("hud.txt"), "w", encoding="utf-8") as f:
                    f.write(txt)
                self._hud_txt = txt
            except OSError:
                pass

    def _temporada_snap(self):
        try:
            return painel.temporada(self) if self.em_reserva() else None
        except Exception as e:
            print("temporada:", e)
            return None

    def _passo(self, nome, fn, *args):
        """Um passo do ciclo: erro num passo não para os outros (02/12: um erro repetido travava o resto do ciclo,
        e a barraca nova não chegava ao jogo). O detalhe do erro vai para o registro uma vez por mensagem."""
        try:
            return fn(*args)
        except Exception as e:
            erros = self.__dict__.setdefault("_erros_passo", {})
            if erros.get(nome) != str(e):
                erros[nome] = str(e)
                import traceback
                print(f"erro no passo {nome}:", traceback.format_exc())
            return None

    def ciclo(self):
        with self.lock:
            self._passo("escrever_hud", self.escrever_hud)
            if (not ARMA_TIPOS or not TITULOS_JOGO) and time.time() - getattr(self, "_armas_em", 0) > 60:
                self._armas_em = time.time()
                try:
                    self.info_gerador()
                except Exception:
                    pass
            self._passo("ler_estado", self.ler_estado)
            self._passo("vigiar_carreira", self.vigiar_carreira)
            # nome do caçador no jogo (02/12): guardado para o app chamar você pelo nome mesmo com o jogo fechado
            nome = (self.estado or {}).get("jogador")
            if isinstance(nome, str) and nome.strip() and self.dados.get("jogador") != nome.strip():
                self.dados["jogador"] = nome.strip()
                self.salvar_pendente = True
            if getattr(self, "_nevoa_pedir_em", 0) and time.time() > self._nevoa_pedir_em and self.em_reserva():
                self._nevoa_pedir_em = 0
                self.enviar_comando(["nevoa"])
            self._passo("vigiar_pino", self.vigiar_pino)
            self._passo("separar_por_reserva", self.separar_por_reserva)
            self._passo("ler_animais", self.ler_animais)
            mudou = False
            for ev in self._passo("ler_eventos", self.ler_eventos) or []:
                self._passo("processar", self.processar, ev)
                mudou = True
            self._passo("cuidar_posicao", self.cuidar_posicao)
            self._passo("contar_dias", self.contar_dias)
            self._passo("recontar_marcacoes", self.recontar_marcacoes)
            self._passo("reembolsar_cameras", self.reembolsar_cameras)
            self._passo("vigiar_licencas", self.vigiar_licencas)
            self._passo("vigiar_zonas_novas", self.vigiar_zonas_novas)
            self._passo("cuidar_sessao", self.cuidar_sessao)
            if time.time() - getattr(self, "_desafio_visto", 0) > 30:
                self._desafio_visto = time.time()
                try:
                    self.cuidar_desafio()
                except Exception as e:
                    print("desafio:", e)
            self._passo("vigiar_mortos", self.vigiar_mortos)
            self._passo("anotar_movimento", self.anotar_movimento)
            self._passo("ler_relevo", self.ler_relevo)
            self._passo("relevo_fundo", self.relevo_fundo)
            if time.time() - getattr(self, "_lote_dez", 0) > 3:
                self._lote_dez = time.time()
                try:      # 88 (02/12): cópia automática do save do jogo a cada gravação
                    painel.copiar_save(self, os.path.join(BASE_DIR, "copias_do_save"))
                except Exception as e:
                    print("cópia do save:", e)
                try:      # a tocaia em uso acompanha você (rota e hora de sair a partir de onde está)
                    if not hasattr(self, "emboscada_ativa"):
                        self.emboscada_ativa = self.dados.get("emboscada")
                    painel.atualizar_emboscada(self)
                except Exception as e:
                    print("tocaia (atualizar):", e)
                try:      # 02/12: o app aprende o horário real das zonas olhando o jogo
                    painel.observar_zonas(self)
                except Exception as e:
                    print("observar zonas:", e)
                try:      # 02/12: rumo e velocidade dos animais (para a chegada na zona e as respostas do Earl)
                    painel.rastrear_animais(self)
                except Exception as e:
                    print("rastrear animais:", e)
                try:      # 02/12: a sua velocidade de corrida (tempo até a tocaia)
                    painel.medir_meu_passo(self)
                except Exception as e:
                    print("medir passo:", e)
                try:      # 02/12 (em teste): card do alvo da missão no jogo, sem voz
                    if self.cfg.get("card_alvo_missao", True) is not False and self.situacoes_ligadas():
                        r = painel.card_alvo(self)
                        if r:
                            self.desenhar_abate(None, None, {"categoria": "abate", "tipo": "abate", "icone": "trilha",
                                                             "cor": (150, 110, 60), "titulo": r[0], "especie_nome": r[1],
                                                             "silhueta": (None, None), "linhas": r[2]})
                except Exception as e:
                    print("card do alvo:", e)
                try:      # 02/12: missão de tocaia do Earl (oferta sozinha, lendo o alvo antes)
                    self.oferecer_tocaia_earl()
                except Exception as e:
                    print("missão de tocaia do Earl:", e)
                try:      # 02/12: troféu veterano (pode morrer de velhice): missão urgente de abate + taxidermia
                    self.missao_veterano_urgente()
                except Exception as e:
                    print("missão urgente do veterano:", e)
                try:      # 02/12: campanha do Earl (rastro → estudo → tocaia → troféu), com as falhas previstas
                    self.campanha_earl()
                except Exception as e:
                    print("campanha do Earl:", e)
                try:      # 02/12: o alvo de uma missão em andamento mudou de rumo (outra zona)
                    self.vigiar_rumo_alvo()
                except Exception as e:
                    print("rumo do alvo:", e)
                try:      # 02/12: hora de sair para a tocaia (no PC: o celular avisa também em segundo plano)
                    self.vigiar_hora_sair()
                except Exception as e:
                    print("hora de sair:", e)
                try:      # 02/12: o bando está parado em outra zona da espécie (até 750 m): a tocaia muda para lá
                    if self.cfg.get("tocaia_troca_auto", True) is not False:
                        txt = painel.vigiar_troca_tocaia(self)
                        if txt:
                            self.avisar(txt, titulo="Tocaia mudou de zona", sub=(self.emboscada_ativa or {}).get("especie_nome"), icone="trilha", card=False)
                except Exception as e:
                    print("troca da tocaia:", e)
                # 03/12 (usuário: "não auxilia mais nas caçadas para não perder a imersão"): sem avisos do chamariz,
                # do bando que não veio, de bicho chegando/se afastando da zona e do alvo durante a caçada. Só o resumo
                # ao chegar no círculo da tocaia (vento e se o bicho ainda vai para lá ou se algo o assustou), por voz.
                try:
                    if self.cfg.get("aviso_chegada_emboscada", True) is not False:
                        txt = painel.briefing_tocaia(self)
                        if txt:
                            self.avisar(txt, titulo="Chegou na tocaia", sub=(self.emboscada_ativa or {}).get("especie_nome"),
                                        icone="trilha", falar=True)
                except Exception as e:
                    print("chegada na tocaia:", e)
                try:      # 94: o vento virou na tocaia. 03/12: sem aviso (o vento só no resumo da chegada); a função
                    painel.vigiar_vento_emboscada(self)   # segue rodando porque encerra a tocaia velha (3 h)
                except Exception as e:
                    print("vento da tocaia:", e)
            if time.time() - getattr(self, "_censo_snap", 0) > 600:
                self._censo_snap = time.time()
                try:
                    self.anotar_censo()
                except Exception as e:
                    print("censo da semana:", e)
            if time.time() - getattr(self, "_abc_visto", 0) > 2:
                self._abc_visto = time.time()
                try:
                    self.vigiar_cao_pendente()
                except Exception as e:
                    print("comando do cão guardado:", e)
            self._passo("vigiar_contratos_jogo", self.vigiar_contratos_jogo)
            self._passo("vigiar_populacao", self.vigiar_populacao)
            self._passo("vigiar_compat", self.vigiar_compat)
            self._passo("limpar_restos", self.limpar_restos)
            self._passo("marcar_estruturas_perto", self.marcar_estruturas_perto)
            self._passo("anotar_estrutura", self.anotar_estrutura)
            self._passo("revisar_calibres", self.revisar_calibres)
            self._passo("separar_naturais", self.separar_naturais)
            if time.time() - getattr(self, "_ano_visto", 0) > 30:
                self._ano_visto = time.time()
                try:
                    self.cuidar_ano_manejo()
                except Exception as e:
                    print("ano de manejo:", e)
            if time.time() - getattr(self, "_card_flag_em", 0) > 30:
                self._card_flag_em = time.time()
                self._passo("escrever_flag_card", self.escrever_flag_card)
                if self.card_no_jogo_ligado() and not getattr(self, "_vigia_card", None):
                    os.makedirs(self.caminho("cards"), exist_ok=True)
                    self._vigia_card = threading.Thread(target=self.vigiar_pedidos_card, daemon=True)
                    self._vigia_card.start()
                if self.situacoes_ligadas() and not getattr(self, "_vigia_sit", None):
                    os.makedirs(self.caminho("cards"), exist_ok=True)
                    self._vigia_sit = threading.Thread(target=self.vigiar_pedidos_situacao, daemon=True)
                    self._vigia_sit.start()
            self._passo("revisar_contratos", self.revisar_contratos)
            self._passo("escrever_emboscada_jogo", self.escrever_emboscada_jogo)
            self._passo("voz_remover", self.voz_remover)
            try:
                self._passo("escrever_barracas_jogo", self.escrever_barracas_jogo)
            except Exception as e:
                print("barracas no mapa do jogo:", e)
            if self.em_reserva():
                if self._passo("avaliar_posicao", lambda: avaliar_missoes(self.dados, {"tipo": "posicao", "id": "local", "pos": self.estado["pos"],
                                                                                     "ts": time.time()}, self.reserva())):
                    mudou = True
            self._passo("corrigir_missoes_tocaia", self.corrigir_missoes_tocaia)
            self._passo("pagar_pendentes", self.pagar_pendentes)
            limite = time.time() - 7200
            self.dados["marcados"] = {k: v for k, v in self.dados["marcados"].items() if v.get("visto_em", 0) > limite}
            self.dados["posicoes"] = {k: v for k, v in self.dados["posicoes"].items() if k in self.dados["marcados"]}
            fim = [m for m in self.dados["missoes"] if m["status"] not in ("ativa", "oferta")]
            if len(fim) > 60:
                remover = {m["id"] for m in fim[:-60]}
                self.dados["missoes"] = [m for m in self.dados["missoes"] if m["id"] not in remover]
            if mudou or self.salvar_pendente or any(m["status"] == "concluida" for m in self.dados["missoes"]):
                salvar_json(DADOS_PATH, self.dados)
                self.salvar_pendente = False
        self._passo("manter_ofertas", self.manter_ofertas)

    def loop(self):
        while True:
            self._pulso = time.time()
            try:
                self.ciclo()
            except Exception as e:  # nunca derruba a ponte
                msg = str(e)
                if msg != getattr(self, "_erro_ciclo", None):      # 02/12: o lugar exato do erro vai para o registro (uma vez)
                    self._erro_ciclo = msg
                    import traceback
                    print("erro no ciclo (detalhe):", traceback.format_exc())
                print("erro no ciclo:", e)
            self._pulso = time.time()
            time.sleep(0.5)

    def vigia(self):
        """Se o ciclo parar (trava, como em 01/12 21:24), o app se atualiza ou se reinicia sozinho.
        Até 3 reinícios em 30 min; depois só avisa no log, para não ficar reiniciando sem parar."""
        while True:
            time.sleep(20)
            parado = time.time() - getattr(self, "_pulso", time.time())
            if parado < 120:
                continue
            print(f"o app parou de responder há {parado:.0f} s: reiniciando sozinho")
            caminho = os.path.join(BASE_DIR, "travas.json")
            travas = [t for t in carregar_json(caminho, []) if isinstance(t, (int, float)) and time.time() - t < 1800]
            if len(travas) >= 3:
                print("já reiniciei 3 vezes em 30 min; não reinicio de novo")
                self._pulso = time.time() + 3600
                continue
            salvar_json(caminho, travas + [time.time()])
            try:
                if getattr(sys, "frozen", False):
                    ATUALIZADOR.verificar()
                    if ATUALIZADOR.disponivel():
                        ATUALIZADOR._aplicar()          # baixa, troca e reabre (termina este processo)
                    iniciar_nova_instancia(sys.executable, ["--sem-navegador", "--aguardar-porta"])
                    os._exit(0)
            except Exception as e:
                print("vigia:", e)

    def estatisticas(self):
        ab = self.dados["abates"]
        por_grupo, por_arma = {}, {}
        dist = [a["distancia_m"] for a in ab if a.get("distancia_m")]
        for a in ab:
            por_grupo[a.get("grupo_nome", "?")] = por_grupo.get(a.get("grupo_nome", "?"), 0) + 1
            if a.get("arma"):
                por_arma[a["arma"]] = por_arma.get(a["arma"], 0) + 1
        melhor = max(ab, key=lambda a: a.get("genetica") or 0, default=None)
        return {
            "total_abates": len(ab),
            "por_grupo": sorted(por_grupo.items(), key=lambda x: -x[1]),
            "por_arma": sorted(por_arma.items(), key=lambda x: -x[1]),
            "distancia_media": round(sum(dist) / len(dist), 1) if dist else None,
            "distancia_maxima": round(max(dist), 1) if dist else None,
            "melhor_genetica": melhor and {"especie": melhor.get("especie_nome"), "genetica": melhor.get("genetica")},
            "missoes_concluidas": sum(1 for m in self.dados["missoes"] if m["status"] in ("concluida", "paga")),
            "creditos_ganhos": sum(m.get("creditos_pagos", 0) for m in self.dados["missoes"] if m.get("enviado")),
            "recordes": self.recordes(ab),
            "sessoes": list(reversed(self.dados.get("sessoes") or []))[:5],
        }

    @staticmethod
    def recordes(ab):
        """Melhor troféu (pontos) de cada espécie; sem pontos, a melhor genética."""
        rec = {}
        for a in ab:
            e = a.get("especie_nome") or a.get("grupo_nome")
            if not e:
                continue
            nota = (a.get("pontos_trofeu") or 0, a.get("genetica") or 0)
            if e not in rec or nota > rec[e]["_nota"]:
                rec[e] = {"_nota": nota, "especie": e, "pontos": a.get("pontos_trofeu"), "genetica": a.get("genetica"),
                          "peso_kg": a.get("peso_kg"), "ts": a.get("ts"), "reserva": a.get("reserva"), "sexo": a.get("sexo_nome"),
                          "lendario": a.get("lendario"), "distancia_m": a.get("distancia_m")}
        saida = sorted(rec.values(), key=lambda r: (-(r["pontos"] or 0), -(r["genetica"] or 0)))
        for r in saida:
            r.pop("_nota", None)
        return saida

    def snapshot(self):
        with self.lock:
            st = self.estado
            pos, yaw = st.get("pos"), st.get("yaw")
            agora = time.time()
            rastreados = []
            for id_, m in self.dados["marcados"].items():
                if m.get("reserva") and self.nivel() and m["reserva"] != self.nivel():
                    continue
                item = {k: v for k, v in m.items() if k not in ("seq",)}
                viva = self.dados["posicoes"].get(id_)
                if viva and agora - viva["ts"] < 20:
                    item["pos"], item["ao_vivo"], item["yaw"] = {"x": viva["x"], "y": viva["y"], "z": viva["z"]}, True, viva.get("yaw")
                else:
                    item["ao_vivo"] = False
                    if viva:
                        item["pos"] = {"x": viva["x"], "y": viva["y"], "z": viva["z"]}
                item["distancia_m"] = distancia_m(pos, item.get("pos"))
                item["direcao"] = direcao(pos, item.get("pos"), yaw)
                item["minutos"] = round((agora - m.get("visto_em", agora)) / 60, 1)
                try:      # 02/12: energia (68), licença (86) e zonas do bando (92) também na ficha do mapa
                    item["energia"] = painel.energia_ficha(self, item)
                    item["licenca"] = painel.licenca_ficha(self, item.get("especie"))
                    if self.cfg.get("zonas_por_animal", True) and item.get("pos"):
                        item["zonas_bando"] = painel.zonas_do_animal(self, item["pos"], item.get("especie"))
                except Exception as e:
                    print("ficha do mapa (lote 02/12):", e)
                rastreados.append(item)
            # animal baleado que já morreu e ainda não foi recolhido (o jogo marca no mapa): ícone de abatido
            try:
                mortos = (self.cache.json(self.caminho("mortos.json"), None) or {}).get("mortos") or []
                mortos_tiro = {str(x.get("id")): x for x in mortos if isinstance(x, dict) and x.get("tiro")}
            except Exception:
                mortos_tiro = {}
            mostrar_abatidos = self.cfg.get("mostrar_abatidos", True)
            if not mostrar_abatidos:          # quem prefere achar o animal pelos rastros: o app não entrega onde ele caiu
                mortos_tiro = {}
            alv = self.alvejados()
            abatidos_ids = {str(a.get("id")) for a in self.dados.get("abates", [])[-400:] if a.get("id") is not None}
            try:
                tags_m = self.manejo_bandos()["etiquetas"]
            except Exception:
                tags_m = {}
            pop = self.pop_aqui()
            for item in rastreados:
                tg = None
                if pop:
                    try:
                        tg = populacao.etiqueta(pop, item.get("id"), item.get("potencial"), item.get("especie"))
                    except Exception:
                        tg = None
                tg = tg or tags_m.get(str(item.get("id")))
                if pop:
                    tg = self.com_destaque(tg, item.get("id"), item.get("especie"))
                if tg:
                    item["manejo"] = tg
                if pop:
                    self.enriquecer_censo(item, item.get("id"), item.get("especie"))
                self.crescimento(item, item.get("id"))
                a = alv.get(str(item.get("id")))
                if a:
                    item["alvejado"] = self.situacao_alvejado(a, abatidos_ids)
                mt = mortos_tiro.pop(str(item.get("id")), None)
                if mt:
                    item["morto"] = True
                    item["pos"] = {"x": mt["x"], "y": mt["y"], "z": mt.get("z", 0)}
                    item["distancia_m"] = distancia_m(pos, item["pos"])
            for mt in mortos_tiro.values():     # baleado sem ter sido marcado no binóculo
                rastreados.append({"id": mt.get("id"), "morto": True, "pos": {"x": mt["x"], "y": mt["y"], "z": mt.get("z", 0)},
                                   "especie": mt.get("especie"), "especie_nome": nome_especie(mt.get("especie")) if mt.get("especie") else "Animal",
                                   "grupo": grupo_de(mt.get("especie"))[0] if mt.get("especie") else "outro", "grupo_nome": "",
                                   "distancia_m": distancia_m(pos, {"x": mt["x"], "y": mt["y"], "z": 0}), "ao_vivo": False, "minutos": 0})
            rastreados.sort(key=lambda x: x["distancia_m"] if x["distancia_m"] is not None else 1e9)
            rep = next((r for r in st.get("reputacao", []) or [] if self.nivel() and self.nivel() in (r.get("mapa") or "")), None)
            # os 4 agentes de campo da reserva (níveis do jogo: 200, 400, 600, 800, 1000 pontos)
            agentes = []
            for tag, nome in AGENTES:
                r = next((r for r in st.get("reputacao", []) or [] if r.get("vendedor") == tag
                          and self.nivel() and self.nivel() in (r.get("mapa") or "")), None)
                v = int((r or {}).get("valor") or 0)
                nivel = min(5, v // 200)
                agentes.append({"tag": tag, "nome": nome, "valor": v, "nivel": nivel,
                                "proximo": None if nivel >= 5 else (nivel + 1) * 200,
                                "progresso": 1.0 if nivel >= 5 else (v - nivel * 200) / 200})
            earl = self.pontos_earl()
            r_atual = self.reserva()
            lista = [m for m in self.dados["missoes"] if r_atual and m.get("reserva") == r_atual]
            for m in lista:
                m["agente_nome"] = missoes.AGENTE_NOME.get(missoes.agente_de(m))
            return {
                "versao": VERSAO,
                "atualizacao": ATUALIZADOR.info() if ATUALIZADOR else None,
                "conectado": self.conectado(),
                "em_reserva": self.em_reserva(),
                "estado": st,
                "reputacao_mapa_atual": rep, "agentes": agentes, "earl": earl, "contratos_feitos": self.contratos_feitos(),
                "mapa": self.info_mapa(),
                "pino_app": self.dados.get("pino_app"),
                "rastreados": rastreados, "ultimo_marcado": getattr(self, "ultimo_marcado", None),
                "saude_bandos": [{k: b[k] for k in ("x", "y", "media", "n", "cor", "especie", "especie_nome", "tendencia")}
                                 for b in self.manejo_bandos()["saude"]],
                "barracas": self.barracas(), "preco_barraca": self.PRECO_BARRACA, "max_barracas": self.MAX_BARRACAS,
                "cao_comandos_novos": self.cao_comandos_novos(),
                "licencas_alerta": getattr(self, "licencas_alerta", []), "municao_baixa": self.municao_baixa(), "cansadas": self.zonas_cansadas() if self.em_reserva() else [], "aviso_app": getattr(self, "aviso_app", None),
                "carcaca_nova": getattr(self, "carcaca_nova", None), "na_estrutura": getattr(self, "na_estrutura", None), "boletim_novo": getattr(self, "boletim_novo", None),
                "novidade_vista": self.dados.get("novidade_vista"),
                "temporada": self._temporada_snap(),
                "emboscada": getattr(self, "emboscada_ativa", self.dados.get("emboscada")),
                "dia_jogo": self.dados.get("dia_jogo"),       # 02/12: o dia do jogo aparece no botão do relógio do Mapa
                "foto_nova": getattr(self, "foto_nova", None), "aviso_tecla": getattr(self, "aviso_tecla", None), "jogador": self.dados.get("jogador"),
                "marcas": (self.dados.get("marcas") or {}).get(self.nivel()) or [],
                "sessao": self.resumo_sessao(), "agenda": self.agenda_agora(),
                "ofertas": [m for m in lista if m["status"] == "oferta"],
                "ativas": [m for m in lista if m["status"] == "ativa"],
                "confianca_earl": missoes.confianca_earl(self.dados["missoes"]),
                "contratos_jogo": self.contratos_jogo(),
                # concluído fica à vista só até o pagamento confirmar (+5 s para você ver o "pago"); depois só no histórico
                "finalizadas": [m for m in lista if m["status"] == "concluida" or (m["status"] == "paga"
                                and time.time() - (m.get("pago_em") or m.get("concluida_em") or 0) < 5)][-8:][::-1],
                "gerando": self.gerando,
                "reserva": r_atual,
                "outras_reservas": self.outras_reservas(),
                "abates": self.dados["abates"][-30:][::-1],
                "estatisticas": self.estatisticas(),
                "npc": missoes.NPC,
                "patente": extras.patente(self.reputacao_guardada(st), earl["valor"], {t for t, _ in AGENTES}),
                "aviso_teleporte": self.aviso_teleporte,
                "config": {"voltar_ao_ultimo_local": self.cfg.get("voltar_ao_ultimo_local"), "mostrar_abatidos": self.cfg.get("mostrar_abatidos", True),
                           "card_no_jogo": self.cfg.get("card_no_jogo", True),
                           "cards_situacao": self.cfg.get("cards_situacao", True),
                           **{k: self.cfg.get(k, True) for k in ("card_tipo_som", "card_tipo_rastro", "card_tipo_zona",
                                                                  "card_aviso_correndo", "zonas_por_animal", "avisos_falados",
                                                                  "emboscada_no_jogo", "aviso_chegada_emboscada", "tocaia_troca_auto", "relevo_jogo", "missao_tocaia_earl", "card_alvo_missao")},
                           "barraca_fisica": self.cfg.get("barraca_fisica", True),
                           "mod_desligado": bool(self.cfg.get("mod_desligado")),

                           "fiscal_manejo": self.cfg.get("fiscal_manejo", True),
                           "manejo_no_jogo": self.cfg.get("manejo_no_jogo", True),
                           "relatos_auto": self.cfg.get("relatos_auto", True),
                           "contratos_no_jogo": self.cfg.get("contratos_no_jogo", True)},
                "tem_local_salvo": bool(getattr(self, "anterior", None)),
                "chat": [{"role": c["role"], "content": c["content"]} for c in self.dados["chat"][-20:]],
                "pasta_mod": self.cfg["pasta_mod"],
                "pasta_mod_existe": os.path.isdir(self.cfg["pasta_mod"] or ""),
                "carreira": self.nome_carreira(),
                "compat": dict(compat.resumo(self.dados.get("compat"), getattr(self, "mod_mudo", False)),
                               censo_suspeito=list(populacao.SUSPEITOS)),
            }


def abrir_janela(url):
    """Abre o app numa janela própria (modo aplicativo do Edge/Chrome), sem barra de navegador."""
    candidatos = []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        candidatos += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                       os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    for exe in candidatos:
        if os.path.isfile(exe):
            # 02/12: o perfil da janela (cache do Edge, ~600 MB) saiu da pasta do app, que fica no OneDrive: lá o
            # OneDrive ficava enviando arquivo de cache o tempo todo, inclusive durante o jogo. Agora fica no
            # AppData\Local (fora da nuvem) e sem as atualizações de componentes do Edge (modelos de 170 MB).
            local = os.environ.get("LOCALAPPDATA")
            perfil = os.path.join(local, "HS3Companion", "perfil_janela") if local else os.path.join(BASE_DIR, "perfil_janela")
            try:
                env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
                subprocess.Popen([exe, f"--app={url}", "--window-size=1400,900", f"--user-data-dir={perfil}",
                                  "--no-first-run", "--no-default-browser-check", "--disable-component-update"], env=env)
                return
            except Exception:
                pass
    webbrowser.open(url)


def iniciar_nova_instancia(exe, args):
    """Abre uma cópia nova do programa, independente desta (sem herdar o ambiente do PyInstaller)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    flags = 0
    for nome in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP", "CREATE_BREAKAWAY_FROM_JOB"):
        flags |= getattr(subprocess, nome, 0)
    try:
        subprocess.Popen([exe] + args, env=env, creationflags=flags, close_fds=True, cwd=os.path.dirname(exe))
    except OSError:
        flags &= ~getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
        subprocess.Popen([exe] + args, env=env, creationflags=flags, close_fds=True, cwd=os.path.dirname(exe))


def _apagar(pasta, teste):
    try:
        for nome in os.listdir(pasta):
            if teste(nome):
                try:
                    os.remove(os.path.join(pasta, nome))
                except OSError:
                    pass
    except OSError:
        pass


def limpar_antigos(pasta_mod=None):
    """Apaga sobras de versões antigas: executáveis velhos e arquivos que o mod não usa mais."""
    _apagar(BASE_DIR, lambda n: n.endswith(".old") or n in ("HS3Companion_novo.exe", "ATUALIZAR.cmd"))
    copia = os.path.join(BASE_DIR, "HS3Discovery")   # cópia do mod que sobra ao extrair o zip à mão
    if os.path.isfile(os.path.join(copia, "Scripts", "main.lua")) and os.path.normcase(os.path.abspath(copia)) != os.path.normcase(os.path.abspath(pasta_mod or "")):
        shutil.rmtree(copia, ignore_errors=True)
    if pasta_mod and os.path.isdir(pasta_mod):
        # catálogo antigo (v1) e exportações feitas no acampamento (Hub não é reserva)
        _apagar(pasta_mod, lambda n: n == "catalogo.json" or "_L_Hub." in n or n.endswith(".tmp"))


def porta_em_uso(porta):
    with socket.socket() as sk:
        return sk.connect_ex(("127.0.0.1", porta)) == 0


def porta_e_do_companion(porta):
    """03/12 (usuário: com o App de Carreira do PES aberto, abrir o HS3 Companion abria o app do PES): a porta ocupada
    só é "o app já está aberto" se quem responde é o HS3 Companion (/api/ping diz app = hs3companion)."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/ping", timeout=2) as r:
            return json.loads(r.read(4096).decode("utf-8", "replace")).get("app") == "hs3companion"
    except Exception:
        return False


def aviso_porta_ocupada(porta):
    """Outro programa está na porta do app: diz isso numa janela do Windows (e no console) em vez de abrir o outro."""
    msg = (f"A porta {porta} do HS3 Companion está sendo usada por outro programa (por exemplo, o App de Carreira do "
           f"PES numa versão antiga). Feche esse programa ou atualize-o e abra o HS3 Companion de novo.")
    print(msg)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, "HS3 Companion", 0x30)
    except Exception:
        pass

APP = None
ATUALIZADOR = None

TIPOS = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css",
         ".json": "application/json", ".webmanifest": "application/manifest+json",
         ".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".woff2": "font/woff2"}


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        """Celular que fecha a tela no meio de uma resposta derruba a conexão: é normal, não vai para o log."""
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, codigo, corpo, tipo="application/json", cache=False):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        extra = {}
        # respostas grandes (zonas, mochila, loja): o navegador revalida e, se nada mudou, recebe só "304" (bom no celular pelo Wi-Fi)
        if codigo == 200 and not cache and tipo.startswith("application/json") and len(corpo) > 8000:
            etag = '"' + hashlib.md5(corpo).hexdigest()[:16] + '"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                return
            extra["ETag"] = etag
        comprimir = len(corpo) > 4000 and "gzip" in (self.headers.get("Accept-Encoding") or "") and \
            (tipo.startswith("application/json") or tipo.startswith("text/") or tipo.startswith("application/javascript"))
        if comprimir:
            corpo = gzip.compress(corpo, 5)
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "max-age=86400" if cache else ("no-cache" if "ETag" in extra else "no-store"))
        for k, v in extra.items():
            self.send_header(k, v)
        if comprimir:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    # --- acesso pelo celular: o próprio PC entra direto; outros aparelhos precisam do PIN
    def local(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def liberado(self):
        if self.local():
            return True
        if not APP.cfg.get("celular"):
            return False
        pin = str(APP.cfg.get("pin") or "")
        cookies = dict(c.strip().split("=", 1) for c in (self.headers.get("Cookie") or "").split(";") if "=" in c)
        return bool(pin) and hmac.compare_digest(cookies.get("hs3pin", ""), pin)

    def porteiro(self):
        """True se pode seguir. Senão já respondeu (página do PIN, ou 403 para a API)."""
        if self.liberado():
            return True
        q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
        tentado = (q.get("pin") or [""])[0]
        pin = str(APP.cfg.get("pin") or "")
        if APP.cfg.get("celular") and tentado and pin and hmac.compare_digest(tentado, pin):
            self.send_response(302)
            self.send_header("Set-Cookie", f"hs3pin={pin}; Path=/; Max-Age=31536000; SameSite=Lax")
            self.send_header("Location", "/")
            self.end_headers()
            return False
        if tentado:
            time.sleep(1.5)      # freia quem tenta adivinhar
        if self.path.startswith("/api/"):
            self.responder(403, {"erro": "PIN necessário"})
        elif not APP.cfg.get("celular"):
            self.responder(403, "Acesso pelo celular desligado no app do PC.".encode("utf-8"), "text/plain; charset=utf-8")
        else:
            erro = '<p class="erro">PIN errado. Confira no app do PC.</p>' if tentado else ""
            self.responder(200, PAGINA_PIN.replace("__ERRO__", erro).encode("utf-8"), "text/html; charset=utf-8")
        return False

    def arquivo_mod(self, nome, tipo):
        nivel = (APP.nivel() or "").replace("/", "")
        path = APP.caminho(nome.format(nivel=nivel))
        if not nivel or not os.path.isfile(path):
            return self.responder(404, {"erro": "não encontrado"})
        with open(path, "rb") as f:
            return self.responder(200, f.read(), tipo)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/ping":
            # o app Android procura o PC na rede por aqui (sem PIN: só diz que é o HS3 Companion)
            corpo = json.dumps({"app": "hs3companion", "versao": VERSAO, "celular": bool(APP.cfg.get("celular")),
                                "pc": socket.gethostname()}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        if not self.porteiro():
            return
        caminho = self.path.split("?")[0]
        if caminho == "/api/celular":
            if not self.local():
                return self.responder(403, {"erro": "só no PC"})
            ip = ip_local()
            porta = APP.cfg["porta"]
            outros = [x for x in ips_locais() if x != ip]
            return self.responder(200, {"ligado": bool(APP.cfg.get("celular")), "ip": ip, "pin": APP.cfg.get("pin"),
                                        "outros": [f"http://{x}:{porta}" for x in outros],
                                        "endereco": f"http://{ip}:{porta}" if ip else None,
                                        "url_qr": f"http://{ip}:{porta}/?pin={APP.cfg.get('pin')}" if ip else None})
        if caminho == "/api/estado":
            return self.responder(200, APP.snapshot())
        if caminho == "/api/pois":
            with APP.lock:
                return self.responder(200, [{k: v for k, v in p.items() if not k.startswith("_")} for p in APP.pois()])
        if caminho == "/api/rota":
            return self.responder(200, APP.rota_pino())
        if caminho in ("/api/estande", "/api/colecao", "/api/lucro", "/api/pop_grafico", "/api/armas_comparar",
                       "/api/dossies", "/api/calendario"):
            fn = {"/api/estande": painel.estande, "/api/colecao": painel.colecao, "/api/lucro": painel.lucro,
                  "/api/pop_grafico": painel.pop_grafico, "/api/armas_comparar": painel.comparar_armas,
                  "/api/dossies": painel.dossies, "/api/calendario": painel.calendario}[caminho]
            try:
                with APP.lock:
                    return self.responder(200, fn(APP))
            except Exception as e:
                print(caminho, e)
                return self.responder(200, {"ok": False, "erro": "Não consegui montar esta tela agora."})
        if caminho in ("/api/dossie", "/api/emboscada"):
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            try:
                with APP.lock:
                    if caminho == "/api/dossie":
                        return self.responder(200, painel.dossie(APP, (q.get("id") or [""])[0]))
                    tag = (q.get("especie") or [""])[0]
                    if not re.fullmatch(r"[\w.]+", tag or ""):
                        return self.responder(400, {"ok": False, "erro": "espécie inválida"})
                    zx, zy = (q.get("zx") or [""])[0], (q.get("zy") or [""])[0]
                    ze = {"x": float(zx), "y": float(zy)} if re.fullmatch(r"-?[\d.]+", zx or "") and re.fullmatch(r"-?[\d.]+", zy or "") else None
                    e = getattr(APP, "emboscada_ativa", None)
                    if (q.get("ativa") or [""])[0] == "1" and e and e.get("especie") == tag:
                        # o plano em uso, do jeito que está (zona e ponto de espera fixos), para a janela da tocaia
                        pl = painel.emboscada(APP, tag, fixo={"zona": e["zona"], "espera": e["espera"]})
                        if pl.get("ok"):
                            try:
                                pl["equipamento"] = painel.equipamento_emboscada(APP, tag, pl["espera"]["dist_zona"])
                            except Exception as e_:
                                print("equipamento (plano em uso):", e_)
                            pl.update(em_uso=True, criada=e.get("criada"))
                        return self.responder(200, pl)
                    return self.responder(200, painel.emboscada(APP, tag, zona_escolhida=ze))
            except Exception as e:
                print(caminho, e)
                return self.responder(200, {"ok": False, "erro": "Não consegui calcular agora."})
        if caminho.startswith("/api/trofeu_card/"):
            nome = caminho.rsplit("/", 1)[1]
            if not re.fullmatch(r"trofeu_\w+\.jpg", nome) or not os.path.isfile(os.path.join(Companion.PASTA_TROFEUS, nome)):
                return self.responder(404, {"erro": "sem imagem"})
            with APP.lock:
                img = painel.cartao_trofeu(APP, nome, Companion.PASTA_TROFEUS, WEB_DIR)
            if not img:
                return self.responder(404, {"erro": "sem imagem"})
            return self.responder(200, img, "image/jpeg")
        if caminho == "/api/cacadas_extra":
            with APP.lock:
                return self.responder(200, APP.cacadas_extra())
        if caminho == "/album":
            with APP.lock:
                return self.responder(200, APP.album_html().encode("utf-8"), "text/html; charset=utf-8")
        if caminho == "/api/plano":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            ids = [x for x in (q.get("ids", [""])[0]).split(",") if x]
            with APP.lock:
                return self.responder(200, APP.plano_cacada(ids))
        if caminho == "/api/melhor_hora":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            tag = (q.get("especie", [""])[0])
            if not re.fullmatch(r"[\w.]+", tag or ""):
                return self.responder(400, {"erro": "espécie inválida"})
            with APP.lock:
                return self.responder(200, APP.melhor_hora(tag))
        if caminho == "/api/zonas":
            with APP.lock:
                return self.responder(200, APP.zonas())
        if caminho == "/api/mochila":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            ids = [x for x in (q.get("missoes", [""])[0]).split(",") if x]
            esp = [x for x in (q.get("especies", [""])[0]).split(",") if re.fullmatch(r"[\w.]+", x)]
            return self.responder(200, APP.dados_mochila(ids, esp))
        if caminho == "/api/loja":
            return self.responder(200, APP.dados_loja())
        if caminho == "/api/manejo_mapa":
            return self.responder(200, APP.mapa_manejo())
        if caminho == "/api/manejo":
            return self.responder(200, APP.dados_manejo())
        if caminho == "/api/tocaia_opcoes":
            with APP.lock:
                try:
                    return self.responder(200, {"ok": True, "lista": painel.opcoes_tocaia(APP)})
                except Exception as e:
                    print("opções de tocaia:", e)
                    return self.responder(200, {"ok": False, "lista": []})
        if caminho == "/api/card_semana":
            return self.responder(200, APP.card_semana())
        if caminho == "/api/instalacao":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            return self.responder(200, APP.info_instalacao((q.get("pasta") or [None])[0]))
        if caminho == "/api/compra":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            return self.responder(200, APP.resultado_compra((q.get("ref") or [""])[0]))
        if caminho == "/api/kit":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            tag = (q.get("tag") or [""])[0]
            return self.responder(200, APP.dados_kit(tag) if re.fullmatch(r"[\w.]+", tag or "") else {"pronto": False})
        if caminho == "/api/enciclopedia":
            return self.responder(200, APP.dados_enciclopedia())
        if caminho.startswith("/api/trofeu/"):
            nome = caminho.rsplit("/", 1)[1]
            path = os.path.join(Companion.PASTA_TROFEUS, nome)
            if not re.fullmatch(r"trofeu_\w+\.jpg", nome) or not os.path.isfile(path):
                return self.responder(404, {"erro": "sem imagem"})
            with open(path, "rb") as f:
                return self.responder(200, f.read(), "image/jpeg", cache=True)
        if caminho == "/api/relatos":
            inst, tok = relatos.identidade(APP.cfg, lambda: salvar_json(CONFIG_PATH, APP.cfg))
            return self.responder(200, relatos.meus(inst, tok))
        if caminho == "/api/abates":
            with APP.lock:
                return self.responder(200, APP.abates_detalhados())
        if caminho == "/api/trofeus":
            with APP.lock:
                return self.responder(200, list(reversed(APP.dados.get("trofeus") or []))[:60])
        if caminho.startswith("/api/img/"):
            nome = caminho.rsplit("/", 1)[1]
            path = APP.caminho(os.path.join("img", nome))
            if not re.fullmatch(r"[\w\-]+\.png", nome) or not os.path.isfile(path):
                return self.responder(404, {"erro": "sem imagem"})
            leve = "p=1" in self.path or "r=1" in self.path
            if "r=1" in self.path:      # 02/12: foto do cão recortada no rosto (aba Cães); se falhar, cai no ícone comum
                try:
                    r = imagens.rosto_cao(path, os.path.join(BASE_DIR, "cache", "img"))
                    path = r or imagens.icone(path, os.path.join(BASE_DIR, "cache", "img")) or path
                except Exception as e:
                    print("rosto do cão falhou:", nome, repr(e))
            elif "p=1" in self.path:      # versão pequena e recortada (listas, mochila, celular)
                try:
                    path = imagens.icone(path, os.path.join(BASE_DIR, "cache", "img")) or path
                except Exception as e:
                    print("ícone leve falhou:", nome, repr(e))
            # revalida sempre (os ícones podem ser refeitos em alta resolução), mas sem baixar de novo se não mudou
            marca = str(int(os.path.getmtime(path)))
            if self.headers.get("If-None-Match") == marca:
                self.send_response(304)
                self.send_header("ETag", marca)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                return
            with open(path, "rb") as f:
                corpo = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("ETag", marca)
            # versão pequena: o navegador guarda por 10 min (a mochila redesenha os ícones toda hora)
            self.send_header("Cache-Control", "max-age=600" if leve else "no-cache")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        if caminho == "/api/mapa.jpg":
            nivel = (APP.nivel() or "").replace("/", "")
            origem = APP.caminho(f"mapa_{nivel}.png")
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            try:
                lado = int((q.get("lado") or ["2048"])[0])
                jpg = imagens.mapa_jpeg(origem, os.path.join(BASE_DIR, "cache")) if lado <= 2048 else \
                    imagens.mapa_jpeg(origem, os.path.join(BASE_DIR, "cache"), lado=4096, qualidade=85)
            except Exception as e:
                print("mapa leve falhou:", repr(e))
                jpg = None
            if not jpg:
                return self.arquivo_mod("mapa_{nivel}.png", "image/png")
            with open(jpg, "rb") as f:
                return self.responder(200, f.read(), "image/jpeg", cache=True)
        if caminho == "/api/mapa.png":
            return self.arquivo_mod("mapa_{nivel}.png", "image/png")
        if caminho == "/api/nevoa.png":
            try:
                return self.responder(200, APP.nevoa_png(APP.nivel()), "image/png")
            except Exception:
                return self.responder(404, {"erro": "sem névoa"})
        if caminho == "/":
            caminho = "/index.html"
        arq = os.path.normpath(os.path.join(WEB_DIR, caminho.lstrip("/")))
        if not arq.startswith(os.path.normpath(WEB_DIR)) or not os.path.isfile(arq):
            return self.responder(404, {"erro": "não encontrado"})
        with open(arq, "rb") as f:
            ext = os.path.splitext(arq)[1]
            self.responder(200, f.read(), TIPOS.get(ext, "application/octet-stream"), cache=ext in (".png", ".jpg", ".woff2"))

    def do_POST(self):
        if not self.porteiro():
            return
        if self.path in ("/api/sair", "/api/instalacao", "/api/celular") and not self.local():
            return self.responder(403, {"ok": False, "erro": "Isso só pode ser feito no app do PC."})
        tam = int(self.headers.get("Content-Length") or 0)
        try:
            corpo = json.loads(self.rfile.read(tam) or b"{}")
        except Exception:
            corpo = {}
        p = self.path
        if p == "/api/sair":
            self.responder(200, {"ok": True})
            threading.Timer(0.5, lambda: os._exit(0)).start()
            return
        if p == "/api/celular":
            if corpo.get("acao") == "novo_pin":
                APP.cfg["pin"] = f"{secrets.randbelow(10000):04d}"
            elif "ligado" in corpo:
                APP.cfg["celular"] = bool(corpo["ligado"])
            salvar_json(CONFIG_PATH, APP.cfg)
            return self.responder(200, {"ok": True, "reiniciar": "ligado" in corpo})
        if p == "/api/relatos":
            return self.responder(200, APP.enviar_relato(corpo.get("tipo"), corpo.get("texto"), bool(corpo.get("anexar"))))
        if p == "/api/compat/testar":
            with APP.lock:
                (APP.dados.setdefault("compat", {}))["autoteste_impressao"] = None
                APP._at_pedido = 0
            return self.responder(200, {"ok": True, "msg": "O autoteste roda quando você estiver numa reserva (leva alguns segundos)."})
        if p == "/api/compat/relatar":
            return self.responder(200, APP.relatar_compat())
        if p == "/api/trofeus/apagar":
            with APP.lock:
                return self.responder(200, {"ok": APP.apagar_foto(float(corpo.get("ts") or 0))})
        if p == "/api/atualizar":
            return self.responder(200, {"ok": ATUALIZADOR.atualizar()})
        if p == "/api/verificar":
            ATUALIZADOR.verificar()
            return self.responder(200, ATUALIZADOR.info())
        if p.startswith("/api/missoes/"):
            acao = p.rsplit("/", 1)[1]
            if acao == "gerar":
                APP.manter_ofertas()
                return self.responder(200, {"ok": True})
            return self.responder(200, APP.acao_missao(acao, corpo.get("id")))
        if p == "/api/pino":
            return self.responder(200, APP.pino(corpo.get("x"), corpo.get("y"), corpo.get("rotulo") or "Meu pino"))
        if p == "/api/tempo":
            with APP.lock:
                return self.responder(200, APP.passar_tempo(corpo.get("horas"), corpo.get("ate")))
        if p == "/api/pino/remover":
            with APP.lock:
                return self.responder(200, APP.remover_pino())
        if p == "/api/mochila":
            return self.responder(200, APP.acao_mochila(corpo))
        if p == "/api/nevoa":
            ok = APP.em_reserva() and APP.enviar_comando(["nevoa"])
            return self.responder(200, {"ok": bool(ok), "erro": None if ok else "Entre numa reserva no jogo primeiro."})
        if p == "/api/instalacao":
            return self.responder(200, APP.acao_instalacao(corpo))
        if p == "/api/mo_especies":
            lista = [str(x) for x in (corpo.get("lista") or []) if re.fullmatch(r"[\w.]+", str(x))][:40]
            with APP.lock:
                APP.dados["mo_especies"] = lista
                salvar_json(DADOS_PATH, APP.dados)
            return self.responder(200, {"ok": True})
        if p == "/api/setups":
            return self.responder(200, APP.setups(corpo))
        if p == "/api/barraca":
            with APP.lock:
                return self.responder(200, APP.acao_barraca(corpo))
        if p == "/api/carro":
            return self.responder(200, APP.trazer_carro(corpo))
        if p == "/api/cao":
            return self.responder(200, APP.comando_cao(corpo))
        if p == "/api/ir":
            return self.responder(200, APP.ir_ate(corpo))
        if p == "/api/municao":
            return self.responder(200, APP.recarregar_municao())
        if p == "/api/tocaia_mudar":
            return self.responder(200, APP.mudar_tocaia_para_alvo(str(corpo.get("missao") or "")))
        if p == "/api/emboscada_usar":
            with APP.lock:
                if corpo.get("parar"):
                    APP.emboscada_ativa = None
                    APP.dados.pop("emboscada", None)
                    APP.salvar_pendente = True
                    APP._emb_jogo_em = 0          # o mapa do jogo limpa já na próxima volta
                    return self.responder(200, {"ok": True})
                tag = str(corpo.get("especie") or "")
                if not re.fullmatch(r"[\w.]+", tag):
                    return self.responder(400, {"ok": False})
                ze = corpo.get("zona") if isinstance(corpo.get("zona"), dict) else None
                if ze:
                    try:
                        ze = {"x": float(ze["x"]), "y": float(ze["y"])}
                    except (KeyError, TypeError, ValueError):
                        ze = None
                pl = APP.usar_tocaia(tag, ze)
                if not pl.get("ok"):
                    return self.responder(200, pl)
                return self.responder(200, {"ok": True, "plano": pl})
        if p == "/api/licenca":
            return self.responder(200, APP.comprar_licenca(str(corpo.get("tag") or "")))
        if p == "/api/comprar":
            return self.responder(200, APP.comprar(corpo.get("id")))
        if p == "/api/mod_ligar":
            return self.responder(200, APP.ligar_mod(bool(corpo.get("ligar"))))
        if p == "/api/voltar":
            return self.responder(200, APP.voltar_agora())
        if p == "/api/config":
            return self.responder(200, APP.configurar(corpo.get("chave"), corpo.get("valor")))
        if p == "/api/salvar_card":
            return self.responder(200, APP.salvar_card(corpo.get("png"), corpo.get("nome")))
        if p == "/api/marca":
            return self.responder(200, APP.apagar_marca(str(corpo.get("id") or "")))
        if p == "/api/novidade_vista":
            with APP.lock:
                APP.dados["novidade_vista"] = str(corpo.get("id") or "")[:40]
                APP.salvar_pendente = True
            return self.responder(200, {"ok": True})
        if p == "/api/chat":
            return self.responder(200, APP.conversar(corpo.get("texto")))
        if p == "/api/exportar_dados":
            if not APP.em_reserva():
                return self.responder(200, {"ok": False, "erro": "Entre numa reserva no jogo primeiro."})
            return self.responder(200, {"ok": APP.enviar_comando(["exportar_dados"])})
        if p == "/api/exportar_mapa":
            return self.responder(200, {"ok": APP.enviar_comando(["export_map"])})
        self.responder(404, {"erro": "não encontrado"})



painel.ligar(nome_especie=nome_especie, grupo_de=grupo_de, distancia_m=distancia_m, nome_grupo=nome_grupo,
             NOME_ZONA_TIPO=NOME_ZONA_TIPO)

def main():
    global APP, ATUALIZADOR
    cfg = carregar_config()
    url = f"http://localhost:{cfg['porta']}"
    if "--aguardar-porta" in sys.argv:
        for _ in range(30):
            if not porta_em_uso(cfg["porta"]):
                break
            time.sleep(0.5)
    limpar_antigos()
    if porta_em_uso(cfg["porta"]):
        if porta_e_do_companion(cfg["porta"]):
            # já está rodando: só abre a janela de novo
            abrir_janela(url)
        else:
            aviso_porta_ocupada(cfg["porta"])
        return
    APP = Companion()
    try:   # erros automáticos (só se ligado em Ajustes)
        relatos.Vigia(lambda: APP.cfg.get("relatos_auto", True) is True,
                      lambda: relatos.identidade(APP.cfg, lambda: salvar_json(CONFIG_PATH, APP.cfg)), VERSAO).instalar()
    except Exception:
        pass
    limpar_antigos(APP.cfg.get("pasta_mod"))
    # mod no jogo de outra versão (ex.: copiado à mão de um pacote antigo): acerta com o que veio no programa
    try:
        w = instalador.win64_de(APP.cfg.get("pasta_mod"))
        if w and getattr(sys, "frozen", False) and not APP.cfg.get("mod_desligado") and not instalador.arquivos_mod_iguais(w):
            APP.ler_estado()
            if not APP.conectado():
                instalador.instalar(w)
                print("mod do jogo atualizado para a versão do programa")
    except Exception as e:
        print("não consegui conferir o mod:", repr(e))
    ATUALIZADOR = Atualizador(APP.cfg)
    threading.Thread(target=ATUALIZADOR.loop, daemon=True).start()
    porta = APP.cfg["porta"]
    print(f"HS3 Companion {VERSAO}")
    print(f"Pasta do mod: {APP.cfg['pasta_mod']}")
    if not os.path.isdir(APP.cfg["pasta_mod"] or ""):
        print("Mod ainda não instalado: abra o app e siga a tela Instalação.")
    threading.Thread(target=APP.loop, daemon=True).start()
    threading.Thread(target=APP.vigia, daemon=True).start()
    # "0.0.0.0" = também a rede de casa (celular, com PIN). Na primeira vez o Windows pergunta se libera: clique em Permitir.
    endereco = "0.0.0.0" if APP.cfg.get("celular") else "127.0.0.1"
    try:
        servidor = Servidor((endereco, porta), Handler)
    except OSError:
        servidor = Servidor(("127.0.0.1", porta), Handler)
    print(f"App aberto em {url}  (deixe esta janela aberta enquanto joga)")
    if APP.cfg.get("abrir_navegador") and "--sem-navegador" not in sys.argv:
        threading.Timer(1.0, lambda: abrir_janela(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
