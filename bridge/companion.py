"""Painel do Caçador HS3 - ponte entre o mod UE4SS do Hunting Simulator 3 e o app.

Lê state.json, events.jsonl e os outros arquivos gravados pelo mod, gera e confere os contratos,
paga recompensas escrevendo comandos em cmd.txt e serve o app (bridge/web) na rede da casa.
Só usa a biblioteca padrão do Python (+ certifi; Pillow só para o print do troféu no Windows).

Mapa deste arquivo (procure pelos títulos "# ---"):
  caminhos, catálogo, persistência, geometria, missões, atualização automática (Atualizador)
  Companion: instalação · arquivos do mod · processamento de eventos (marcado, peso, abate) · missões
             pinos · dicas para iniciantes · voltar ao último local · armário/loja/enciclopédia · contratos do jogo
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

import carreira
import janela
import extras
import imagens
import iniciantes
import painel
import ritmo
import pequenos
import cacapequena
import marcos
import simulacao
import espreita
import instalador
import desinstalador
import dia_reserva
import earl_animais
import genetica
import missoes
import manejo
import mapa
import populacao
import rotas
import censo
import relatos
import compat
import trofeus_vistos
from tocaia_earl import TocaiaEarl
from censo_app import CensoManejo, CENSO_SUJO
from cards_jogo import BARRACA_FABRICA, BARRACA_LONAS, CardsJogo
from autoandar import AutoAndar
from voz_cao import VozCao
from earl_ia import EarlIA
from narrador import Narrador
from avulsas import Avulsas
from contrato_card import CardContrato
import ameaca
from earl_acoes import EarlAcoes
from luneta import Luneta
from municao_tela import MunicaoTela
import tela_jogo
from mochila_jogo import MochilaJogo
from progresso import Progresso, reserva_de
from pinturas import Pinturas
from cameras import Cameras
from comedouros import Comedouros
from comedouro_tela import ComedouroTela
from guiados import Guiados
from protecao import Protecao
from vida_animais import VidaAnimais
from controle import Controle
from cruzado import Cruzado
from recordes_lider import RecordesLider
import historia
from historia_app import HistoriaApp
import voz_cao
import gemini_uso
from zonas_bandos import ZonasBandos


# ------------------------------------------------------------------ caminhos
from caminhos import BASE_DIR, WEB_DIR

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
    Companion.PASTA_CARREIRA = pasta



CONFIG_PADRAO = {
    "pasta_mod": "",          # achada sozinha (ou escolhida na tela Instalação do app)
    "porta": 8765,
    "abrir_navegador": True,
    "missoes_ativas": 4,
    "ofertas": 4,             # 03/12 (usuário): no máximo 4 na mesa do Earl (ofertas + contratos aceitos)
    "voltar_ao_ultimo_local": True,
    "carro_pela_sede": True,   # 28/12: ao entrar na reserva passa pela sede (o jogo cria o carro lá) e volta
    "contratos_no_jogo": True,
    "limite_diario_creditos": 20000,
    "github_token": "",
    "celular": True,          # aceita o celular na mesma rede Wi-Fi (com PIN)
    "pin": "",                # criado sozinho na primeira vez
    "versao_config": 4,
    "card_no_jogo": True,     # ficha do app no lugar do card "Animal avistado" (ligada de fábrica desde 30/11)
    "cards_situacao": True,   # cards do app no lugar dos avisos de som dos animais e de indício descoberto (01/12)
    # 02/12 (ideia 90): cada tipo de card liga e desliga; desligado, o aviso normal do jogo aparece
    "card_tipo_som": True, "card_tipo_rastro": True, "card_tipo_zona": True, "card_aviso_correndo": True,
    "zonas_por_animal": True,  # 92: zonas do bando na ficha e no mapa
    "avisos_falados": True,    # 54: avisos falados (cada aparelho escolhe se fala, em Ajustes)
    "emboscada_no_jogo": True,  # 02/12: rota, ponto de espera e zona da tocaia no mapa do jogo (sem viagem rápida)
    "aviso_chegada_emboscada": True,  # 02/12: aviso falado quando o animal se aproxima ou chega à zona da tocaia
    "relevo_jogo": True,              # 02/12: mede no jogo o relevo e a visão do ponto da tocaia (traços no chão, só leitura)
    "bandos_memoria": True,           # 06/12: camada Bandos do mapa com a reserva toda ao vivo (lê a memória do jogo, só leitura)
    "aviso_bandos_aprendidos": True,  # 03/12: aviso (só texto) quando o app aprende os bandos da área onde você está
    "missao_tocaia_earl": True,       # 02/12: o Earl oferece missões de tocaia quando vê um alvo bom a até 750 m
    "protecao": {},                   # 23/12: anti-trapaça achado no jogo (protecao.py)
    "mod_desligado": False,           # 02/12: UE4SS desligado em Ajustes (emergência depois de atualização do jogo)
    "relatos_auto": True,     # erros técnicos vão sozinhos para quem cuida do app
    "voz_cao": False,         # 09/12: comandos do cão por voz (segurar N no jogo); desligado de fábrica (voz_cao.py)
    "voz_cao_tecla": "N",     # 10/12: tecla da voz (Ajustes; o app sugere as que o jogo não usa)
    "luneta_tecla": "H",      # 10/12: tecla que tira/põe a luneta da arma na mão ("" = desligada; luneta.py)
    "municao_tecla": "T",     # 26/12: segurar abre a lista de munição na tela do jogo ("" = desligada; municao_tela.py)
    "mochila_tecla": "Y",     # 26/12: abre o app por cima do jogo ("" = desligada; mochila_jogo.py)
    "painel_no_jogo": True,   # 26/12: painel desenhado DENTRO do jogo pelo mod (tela_jogo.py); desligado, o painel abre numa janela por cima
    "painel_abate": True,     # 22/12: ficha do app no lugar da do jogo na tela de abate (Scripts\\painel_abate.lua)
    "cameras_ligadas": True,      # 23/12: câmeras de trilha (cameras.py)
    "cameras_avisos": True,       # aviso no jogo quando a câmera com sinal pega algo importante
    "cameras_voz": False,         # esse aviso também falado
    "cameras_fotos_dia": 6,       # fotos por câmera a cada dia do jogo (3 a 12)
    "contrato_card_jogo": True,   # 22/12: card no meio da tela quando um contrato do app termina (contrato_card.py)
    "contrato_voz": True,         # 22/12: quem pediu agradece em voz alta (Gemini; sem chave, só o texto)
    "pouso_seguro": True,     # 08/12: teleporte chega acima, espera o chão carregar e pousa (Scripts\\pouso.lua)
    "barraca_fisica": True,   # barracas do app aparecem no jogo como barraca 3D (01/12; Scripts\\barraca3d.lua)
    "barraca_lona": {},       # 30/12: a lona de cada reserva (cards_jogo.BARRACA_LONAS); vazio = as de fábrica
    "guiar_animais": False,       # 30/12: animais no lugar da Espreita, da ameaça e da História (guiados.py; Scripts\\guiados.lua)
    "comedouro_longe": True,     # 30/12: continua chamando o bando mais próximo dele com o caçador longe
    "comedouro_fita": True,      # 30/12: estaca de 3 m com fita laranja ao lado de cada comedouro
    "comedouro_ligado": False,    # 29/12: tambor de grãos que chama uapiti e veados (comedouros.py; Scripts\\comedouro.lua)
    # 07/12 21h36 (usuário): versões de teste. Toda versão nova sai como "pré-lançamento" no GitHub; só quem liga isto
    # recebe na hora. As outras instalações só veem a versão que o dono do app liberar (lançamento normal).
    "versoes_teste": False,
}
CONFIG_OBSOLETAS = {"modelo", "modelo_ia", "gps_app", "gps_so_gps", "gps_fundo", "gps_zoom",
                    "mapa_tecla", "minimapa", "minimapa_canto", "minimapa_tamanho"}      # 27/12: mapa e mini-mapa saíram do jogo

from especies import (grupo_de, TITULOS_JOGO, nome_especie, SEXO, NOME_ZONA_TIPO,
                      distancia_m, direcao, nome_grupo, ARMA_TIPOS, arma_tipo_de, dentro)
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


_GRAVANDO = threading.Lock()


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
    # 08/12 (revisão): os dados do jogador já passam de 2 MB e são gravados a cada mudança. json.dump com indent
    # escreve pelo caminho lento do Python (67 ms) e quase dobra o arquivo; json.dumps compacto leva 15 ms e o
    # arquivo cai de 2,0 para 1,1 MB (menos trabalho também para o OneDrive, onde a pasta costuma ficar).
    # O config.json continua legível (é pequeno e às vezes aberto à mão).
    texto = (json.dumps(dados, ensure_ascii=False, indent=1) if path == CONFIG_PATH
             else json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
    # 26/12 (conferência): dois pedidos de Ajustes no mesmo instante gravavam o mesmo .tmp e o segundo "os.replace"
    # não achava o arquivo (FileNotFoundError no registro). Uma gravação de cada vez.
    with _GRAVANDO:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texto)
        if path == DADOS_PATH:
            copia_do_dia(path)
        os.replace(tmp, path)


def abrir_dados(path):
    """08/12 (revisão): lê os dados do jogador. Antes, arquivo estragado (queda de energia, conflito do OneDrive)
    virava {} calado e a gravação seguinte apagava o histórico. Agora o estragado é guardado ao lado
    (dados_hs3.estragado_<data>.json) e entra a cópia do dia mais nova que abrir (pasta backup)."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return d
        raise ValueError("o arquivo não é um objeto")
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f"dados do jogador não abriram ({os.path.basename(path)}): {e!r}")
    try:
        if os.path.getsize(path) > 0:
            shutil.copy2(path, path[:-5] + time.strftime(".estragado_%Y-%m-%d_%H%M.json"))
    except OSError:
        pass
    pasta = os.path.join(os.path.dirname(path), "backup")
    try:
        copias = sorted((f for f in os.listdir(pasta) if f.startswith("dados_hs3_") and f.endswith(".json")), reverse=True)
    except OSError:
        copias = []
    for nome in copias:
        try:
            with open(os.path.join(pasta, nome), "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                print("dados do jogador: recuperados da cópia", nome)
                return d
        except Exception:
            continue
    print("dados do jogador: nenhuma cópia para recuperar; começando vazio")
    return {}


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
    if salvo.get("versao_config", 1) < 4:
        # versões antigas gravaram outros limites: passa para os limites novos (03/12: 4 contratos do Earl)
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




def avaliar_missoes(dados, evento, reserva=None):
    """Atualiza o progresso das missões ativas com um evento (abate confirmado, marcação ou posição).
    Cada contrato vale só na reserva onde foi oferecido."""
    try:                                   # 17/12: a missão da história em andamento vê os mesmos eventos
        historia.avaliar(dados, evento)
    except Exception as e:
        print("história: avaliar:", repr(e))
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


def _pede(itens, campo, valor):
    """Entradas antigas não têm os campos jogo/celular: vale a frase final ("Precisa fechar e abrir o jogo...")."""
    if isinstance(valor, bool):
        return valor
    for t in itens:
        for frase in re.split(r"(?<=[.!?])\s+", str(t).lower()):
            if "não precisa" in frase:
                continue
            if campo == "jogo" and ("fechar e abrir o jogo" in frase or "reabrir o jogo" in frase):
                return True
            if campo == "celular" and "reinstalar" in frase and "celular" in frase:
                return True
    return False


def resumo_versao(nova, local):
    """O que a versão nova traz em relação a esta: entradas que vêm antes da primeira já conhecida aqui."""
    conhecidas = {n.get("id") for n in local if isinstance(n, dict)}
    novas = []
    for n in nova if isinstance(nova, list) else []:
        if not isinstance(n, dict) or n.get("id") in conhecidas:
            break
        novas.append(n)
    if not novas or len(novas) == len(nova):          # nada em comum: não dá para saber o que é novo
        novas = novas[:1]
    novas = novas[:15]
    return {"novidades": [{"titulo": str(n.get("titulo", ""))[:120], "itens": [str(i)[:400] for i in (n.get("itens") or [])[:9]]} for n in novas],
            "jogo": any(_pede(n.get("itens") or [], "jogo", n.get("jogo")) for n in novas),
            "celular": any(_pede(n.get("itens") or [], "celular", n.get("celular")) for n in novas)}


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

    @staticmethod
    def versoes_do_feed(txt):
        """Tags vX.Y.Z da página pública de versões (releases.atom), da mais nova para a mais velha."""
        tags = set(re.findall(r"/releases/tag/(v\d+(?:\.\d+)+)", txt or ""))
        return sorted(tags, key=lambda t: _versao_tupla(t.lstrip("v")), reverse=True)

    def _mais_nova_pelo_feed(self):
        """08/12 20h32 (usuário: "pode fazer então"): com a API do GitHub sem consultas (60 por hora por endereço de
        internet, gastas por outros na rede da operadora), o canal de teste lê a página pública de versões
        (github.com/<repo>/releases.atom), que não tem esse limite e traz também as de teste. Baixa pelo endereço
        direto do pacote, como o plano B do canal normal."""
        url = f"https://github.com/{REPO}/releases.atom"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "HS3Companion"}),
                                        timeout=30, context=CTX_SSL) as r:
                txt = r.read().decode("utf-8", "ignore")
        except Exception:
            txt = _curl_windows(url, headers={"User-Agent": "HS3Companion"}).decode("utf-8", "ignore")
        tags = self.versoes_do_feed(txt)
        if not tags:
            raise RuntimeError("página de versões sem versões")
        tag = tags[0]
        try:
            liberada = (self._ultima_pelo_site() or {}).get("versao")
        except Exception:
            liberada = None
        zip_ = f"https://github.com/{REPO}/releases/download/{tag}/HS3Companion.zip"
        return {"versao": tag.lstrip("v"), "asset_api": zip_, "asset_url": zip_, "notas": "",
                "teste": bool(liberada) and _versao_tupla(tag.lstrip("v")) > _versao_tupla(liberada), "via_feed": True}

    def _mais_nova_com_teste(self):
        """Com "versões de teste" ligado: a versão mais nova, pré-lançamento ou não."""
        with self._req(f"https://api.github.com/repos/{REPO}/releases?per_page=20") as r:
            lista = json.load(r)
        boas = [x for x in lista if not x.get("draft") and any(a["name"].endswith(".zip") for a in x.get("assets") or [])]
        if not boas:
            raise RuntimeError("nenhuma versão com o pacote")
        return max(boas, key=lambda x: _versao_tupla(x["tag_name"].lstrip("v")))

    def verificar(self):
        self.estado = "verificando"
        self.erro = None
        try:
            rel = None
            if self.cfg.get("versoes_teste"):
                try:
                    rel = self._mais_nova_com_teste()
                except Exception as e0:
                    print("versões de teste:", repr(e0))
                    try:
                        self.ultima = self._mais_nova_pelo_feed()
                        self.estado = "parado"
                        self._ler_resumo()
                        return
                    except Exception as e0b:
                        print("versões de teste pela página:", repr(e0b))
            if rel is None:
                with self._req(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
                    rel = json.load(r)
            asset = next(a for a in rel["assets"] if a["name"].endswith(".zip"))
            self.ultima = {"versao": rel["tag_name"].lstrip("v"), "asset_api": asset["url"],
                           "asset_url": asset["browser_download_url"], "notas": rel.get("body", ""),
                           "teste": bool(rel.get("prerelease"))}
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
        self._ler_resumo()

    # 08/12 10h21 (usuário: "um aviso sobre atualização nova assim que abre o app, avisando se precisa fechar o jogo,
    # reiniciar o app e celular"): cada versão publicada leva o novidades.json dela; o que vem antes da primeira
    # entrada que este app já conhece é o que a versão nova traz.
    def _ler_resumo(self):
        u = self.ultima
        if not u or not self.disponivel() or u.get("resumo_de") == u["versao"]:
            return
        u["resumo_de"], u["resumo"] = u["versao"], None
        try:
            ped = urllib.request.Request(f"https://github.com/{REPO}/releases/download/v{u['versao']}/novidades.json",
                                         headers={"User-Agent": "HS3Companion"})
            with urllib.request.urlopen(ped, timeout=30, context=CTX_SSL) as r:
                nova = json.load(r)
            u["resumo"] = resumo_versao(nova, carregar_json(os.path.join(WEB_DIR, "novidades.json"), []))
        except Exception as e:
            print("resumo da versão nova:", repr(e))
        u["resumo_pronto"] = True

    def disponivel(self):
        return bool(self.ultima) and VERSAO != "dev" and _versao_tupla(self.ultima["versao"]) > _versao_tupla(VERSAO)

    def info(self):
        return {"atual": VERSAO, "nova": self.ultima and self.ultima["versao"], "disponivel": self.disponivel(),
                "estado": self.estado, "erro": self.erro, "teste": bool(self.ultima and self.ultima.get("teste")),
                "canal_teste": bool(self.cfg.get("versoes_teste")),
                "resumo": self.ultima.get("resumo") if self.ultima and self.disponivel() else None,
                "resumo_pronto": bool(self.ultima and self.ultima.get("resumo_pronto"))}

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
            if APP is not None:
                APP.mochila_jogo_sair()        # o navegador sem janela do painel não fica para trás
                APP.gravar_ao_sair()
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


class Cadeado:
    """Cadeado do app (04/12): reentrante, e sabe se está na mão de quem pergunta (as respostas da rede esperam
    ele ser solto para sair; ver Handler.responder)."""

    def __init__(self):
        self._l = threading.RLock()
        self._dono = None
        self._n = 0

    def acquire(self, blocking=True, timeout=-1):
        ok = self._l.acquire(blocking, timeout)
        if ok:
            self._dono = threading.get_ident()
            self._n += 1
        return ok

    def release(self):
        self._n -= 1
        if self._n == 0:
            self._dono = None
        self._l.release()

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *a):
        self.release()

    def meu(self):
        return self._dono == threading.get_ident()


# ------------------------------------------------------------------ núcleo
DADOS_JOGO_VERSAO = 6   # versão do jogo_dados.json que o app espera (mod/Scripts/exportar.lua, M.VERSAO)


class Companion(TocaiaEarl, Guiados, CensoManejo, CardsJogo, AutoAndar, ZonasBandos, VozCao, EarlIA, EarlAcoes, Narrador, Avulsas, ameaca.Ameacas, CardContrato, Luneta, MunicaoTela, ComedouroTela, MochilaJogo, Progresso, VidaAnimais, Cruzado, Controle, RecordesLider, HistoriaApp, Pinturas, Cameras, Comedouros, Protecao):
    VERSAO_APP = VERSAO
    BONUS_IMERSAO = 0.25

    def imersao(self):
        """09/12 (usuário): modo imersão: o mapa não mostra bichos (animais, zonas com bicho, bandos, feridos) nem a
        Espreita; ficam o GPS, o vento e os contratos. Contrato aceito e feito com ele ligado paga 25% a mais.
        17/12 (usuário): com uma missão da história em andamento o mapa fica assim também (a aba História tem o botão
        "Ligar ajuda"); o bônus dos contratos continua valendo só para quem ligou o modo nos Ajustes."""
        return self.cfg.get("imersao") is True or historia.esconde_mapa(getattr(self, "dados", None) or {})

    def _salvar_cfg(self):
        salvar_json(CONFIG_PATH, self.cfg)

    def __init__(self):
        self.cfg = carregar_config()
        gemini_uso.ARQUIVO = os.path.join(BASE_DIR, "gemini_uso.json")   # 21/12: contador do uso do Gemini
        self.lock = Cadeado()   # 04/12: reentrante (pegar de novo dentro do ciclo travou o app em 01/12)
        self.estado = {}
        self.estado_lido_em = 0
        atual = self.cfg.get("carreira_atual")
        if atual:
            info = (self.cfg.get("carreiras") or {}).get(atual)
            usar_carreira(pasta_carreira(info["pasta"] if info else atual))   # sem registro: versão anterior (pasta = slot)
        self.dados = self._abrir_dados()
        se = self.dados.get("sessao_aberta")     # 04/12: sessão de caça que estava aberta quando o app fechou
        if isinstance(se, dict) and isinstance(se.get("visto"), (int, float)) and "inicio" in se:
            self.sessao = se
        self.gerando = False
        self._pois_cache = (None, 0, [])
        self.salvar_pendente = False
        self.cache = extras.Cache()
        self.estava_em = None            # reserva em que o jogador estava no ciclo anterior
        self.teleporte = None            # (destino, hora) aguardando
        self.aviso_teleporte = None
        self._ponte = None               # 07/12: viagem em etapas (destino sem altura conhecida)
        self._aviso_tele_ate = 0

    def _abrir_dados(self):
        """Lê a carreira em uso (DADOS_PATH/CENSO_PATH) e completa o que faltar."""
        d = abrir_dados(DADOS_PATH)
        if "censo" in d:              # versão anterior guardava o censo aqui: passa para o arquivo próprio
            CENSO_SUJO[0] = True
        else:
            d["censo"] = carregar_json(CENSO_PATH, {})
        self._completar_dados(d)
        # 07/12 (usuário: "sem patrulha, não há por que ter a rota com várias paradas"): o modo rota saiu do app; as
        # paradas guardadas somem (e com elas os ícones numerados no mapa do jogo)
        d.pop("modo_rota", None)
        d.pop("paradas", None)
        # 07/12 (usuário: "ainda tem muita coisa escrita tocaia"): textos guardados de missões e relatórios antigos
        troca = {"tocaia": "espreita", "Tocaia": "Espreita", "TOCAIA": "ESPREITA", "tocaias": "espreitas", "Tocaias": "Espreitas"}

        def espreitar(t):
            return re.sub(r"\b(tocaias|Tocaias|tocaia|Tocaia|TOCAIA)\b", lambda m_: troca[m_.group(1)], t) if isinstance(t, str) else t
        for m in d.get("missoes") or []:
            for k in ("titulo", "descricao", "aviso", "motivo_fim"):
                if k in m:
                    m[k] = espreitar(m[k])
            if isinstance(m.get("local"), dict) and "nome" in m["local"]:
                m["local"]["nome"] = espreitar(m["local"]["nome"])
        for r in d.get("tocaias_relatorios") or []:
            if isinstance(r, dict) and "texto" in r:
                r["texto"] = espreitar(r["texto"])
        # 07/12 21h34: agente por tipo mudou (controle de população -> Guarda-florestal); os contratos que já existiam
        # guardam o agente que mostravam
        if not d.get("agentes_fixos_1207"):
            missoes.fixar_agentes(d.get("missoes"))
            d["agentes_fixos_1207"] = True
        # missões da versão antiga continuam valendo como ativas
        for m in d["missoes"]:
            if m.get("status") == "concluida" and (m.get("pago") or {}).get("creditos"):
                m["status"] = "paga"
            m.setdefault("aceita_em", m.get("criada", 0))
            m.setdefault("fala", "")
            if m.get("status") in ("oferta", "ativa") and m.get("origem") == "local" and re.search(r"rapaz|garoto", m["fala"], re.I):
                m["fala"] = missoes.sem_rapaz(m["fala"])       # 22/12: contratos que já estavam na mesa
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
                if self.protecao_ativa():
                    return {"ok": False, "erro": self.protecao_erro()}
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
            # o que vinha do save antigo: pontos descobertos (o mod refaz) e o censo (relido já)
            for arq in os.listdir(self.cfg.get("pasta_mod") or BASE_DIR):
                if re.fullmatch(r"(nevoa_.+\.bin|pois_.+\.json)", arq):      # névoa: sobra de antes de 03/12
                    try:
                        os.remove(self.caminho(arq))
                    except OSError:
                        pass
            self._pop_chave = None
            self._pop_visto = 0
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
        self._fechar_sessao()           # 04/12: a sessão de caça aberta fica na carreira de antes
        salvar_json(DADOS_PATH, self.dados)
        self.salvar_vida()              # 13/12: a ficha de vida dos bichos também é da carreira de antes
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
        # pontos e zonas descobertas que estão na pasta do mod são do jogo anterior: apaga (o mod refaz; até lá o
        # app usa a cópia guardada na carreira). 03/12: a camada Névoa saiu (o jogo travava ao ler); sobra apagada
        for nome_arq in os.listdir(self.cfg.get("pasta_mod") or BASE_DIR):
            if re.fullmatch(r"(nevoa_.+\.bin|pois_.+\.json|zonas_.+\.json)", nome_arq):
                try:
                    os.remove(self.caminho(nome_arq))
                except OSError:
                    pass
        self.cfg["carreira_atual"], self.cfg["slot_atual"] = chave, slot
        salvar_json(CONFIG_PATH, self.cfg)
        salvar_json(DADOS_PATH, self.dados)
        if atual:
            self.aviso_app = {"texto": f"Jogo trocado: o app abriu a carreira {info['nome']}"
                                       + ("." if existia else " (nova, do zero)."), "ts": time.time()}
        print(f"carreira: {info['nome']} ({'existente' if existia else 'nova'}) — {slot}, criado em {data}")
        self.manter_ofertas()

    def _ref_carreira(self):
        """Pedaço da referência de pagamento que muda de uma carreira (save) para outra (04/12: o mod guarda as
        referências pagas em pagos.txt, que vale para todos os saves)."""
        return re.sub(r"\W", "", str(self.cfg.get("carreira_atual") or ""))[-10:]

    # --- pasta e arquivos da carreira em uso (17/12: para os módulos de fora, que não enxergam DADOS_PATH)
    def pasta_carreira(self):
        return os.path.dirname(DADOS_PATH)

    def arquivos_carreira(self):
        return (DADOS_PATH, CENSO_PATH)

    def salvar_dados_agora(self):
        with self.lock:
            salvar_json(DADOS_PATH, self.dados)
            self.salvar_pendente = False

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

    def pos_rapida(self):
        """09/12 23h21: posição e direção do caçador a cada 0,2 s (pos.txt do mod), para a seta do mapa virar na hora.
        Só vale dentro da reserva e com o arquivo novo (até 3 s); fora disso o mapa segue o state.json."""
        try:
            caminho = self.caminho("pos.txt")
            mt = os.path.getmtime(caminho)
            if not self.em_reserva() or time.time() - mt > 3:
                return {"ok": False}
            if mt != getattr(self, "_pos_mt", None):
                with open(caminho, "r", encoding="utf-8") as f:
                    x, y, z, yaw = (float(v) for v in f.read().split())
                self._pos_mt, self._pos = mt, {"ok": True, "pos": {"x": x, "y": y, "z": z}, "yaw": yaw}
            return self._pos
        except Exception:
            return {"ok": False}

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
        self._snap = None             # chegou novidade do jogo: a página não pode ver o estado guardado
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
            with self._relevo_lendo:                 # já sendo lido por precarregar_relevo: espera o fim, não lê duas vezes
                if nv not in cache:
                    cache[nv] = rotas.Relevo(carregar_json(os.path.join(BASE_DIR, f"relevo_{nv}.json"), {}) or {}, self.RELEVO_PASSO)
        return cache[nv]

    _relevo_lendo = threading.Lock()

    def precarregar_relevo(self):
        """29/12: o relevo da última reserva usada (733 mil pontos no Colorado) era lido dentro do ciclo, ao entrar na
        reserva: o app inteiro parava de 0,8 a 1,7 s. Agora é lido em segundo plano logo que o app abre."""
        try:
            arqs = glob.glob(os.path.join(BASE_DIR, "relevo_*.json"))
            if not arqs or self.cfg.get("relevo_jogo", True) is False:
                return
            arq = max(arqs, key=os.path.getmtime)
            nv = os.path.basename(arq)[len("relevo_"):-len(".json")]
            cache = self.__dict__.setdefault("_relevo", {})
            t0 = time.perf_counter()
            with self._relevo_lendo:
                if nv not in cache:
                    cache[nv] = rotas.Relevo(carregar_json(arq, {}) or {}, self.RELEVO_PASSO)
                    print(f"relevo de {nv} pronto em {time.perf_counter() - t0:.1f} s ({len(cache[nv].z)} pontos)")
        except Exception as e:
            print("relevo (antes da hora):", repr(e))

    # 08/12 07h15 (usuário: "calcule os teleportes pelo terreno e não pela barraca, porque ela pode bugar de novo; veja
    # antes o ponto para onde vou, para medir o terreno antes de chegar"). De longe o jogo não deixa medir (o terreno
    # ainda não carregou e o traço sai metros errado), mas o app já tem o terreno medido de perto: o relevo (grade de
    # 10 m que o mod mede por onde você anda e planeja; 733 mil pontos no Colorado). Conferido em 08/12: contra a
    # chegada de 11 barracas (diferença de −38 a +5 cm) e contra ~1.000 bichos marcados (desvio de 11 a 15 cm em chão
    # plano). Todo teleporte com altura passa por aqui: nunca abaixo do terreno medido naquele ponto.
    ALTURA_CACADOR = 88           # cm do chão até o ponto que o jogo dá como posição do caçador de pé

    def chao_medido(self, x, y):
        """(altura do chão em cm, desnível do quadrado de 10 m) pelo relevo medido, ou None se algum dos 4 pontos em
        volta ainda não foi medido."""
        rel = self.relevo_obj()
        if rel is None or not rel.z:
            return None
        p = rel.passo
        i0, j0 = math.floor(x / p), math.floor(y / p)
        v = [rel.z.get((i0 + a, j0 + b)) for a in (0, 1) for b in (0, 1)]       # (0,0) (0,1) (1,0) (1,1)
        if any(t is None for t in v):
            return None
        tx, ty = x / p - i0, y / p - j0
        z = v[0] * (1 - tx) * (1 - ty) + v[2] * tx * (1 - ty) + v[1] * (1 - tx) * ty + v[3] * tx * ty
        return z, max(v) - min(v)

    def altura_segura(self, x, y, z=None, origem="teleporte"):
        """Altura para teleportar em (x, y): a guardada (z), mas nunca abaixo do terreno medido ali + a altura do caçador
        (+ folga de 15% do desnível do quadrado, até 1 m). Só sobe, nunca desce: em cima de pedra ou estrutura a
        altura guardada fica acima do terreno e vale ela. Sem relevo medido no ponto: devolve z como veio."""
        cm = self.chao_medido(x, y)
        if not cm:
            return z
        piso = cm[0] + self.ALTURA_CACADOR + min(100.0, 0.15 * cm[1])
        if z is None or z < piso:
            if z is not None and z < piso - 100:
                print(time.strftime("%H:%M:%S"), f"{origem}: altura guardada {z:.0f} está {piso - z:.0f} cm abaixo do terreno medido "
                      f"em {x:.0f}, {y:.0f}; usei o terreno ({piso:.0f})")
            return piso
        return z

    def _teleporte_pelo_terreno(self, linha):
        """Comando "teleport x y z" do app: a altura passa pelo terreno medido (altura_segura)."""
        m = re.fullmatch(r"teleport (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)", linha)
        if not m:
            return linha
        try:
            x, y, z = (float(t) for t in m.groups())
            z2 = self.altura_segura(x, y, z)
        except Exception as e:
            print("altura pelo terreno:", repr(e))
            return linha
        return linha if z2 is None or z2 <= z else f"teleport {x:.0f} {y:.0f} {z2:.0f}"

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
                # 07/12: aves podem estar voando: a altura delas não é a do chão
                if isinstance(a.get("z"), (int, float)) and ".Bird." not in str(a.get("especie") or a.get("tag") or ""):
                    mudou |= painel.anotar_altura(alt, a["x"], a["y"], a["z"])
        if mudou:
            self._alt_mudou = True
        if getattr(self, "_alt_mudou", False) and agora - getattr(self, "_alt_salvo", 0) > 60:
            self._alt_salvo, self._alt_mudou = agora, False
            salvar_json(os.path.join(BASE_DIR, f"alturas_{nv}.json"), alt)

    def ler_animais(self):
        try:
            with open(self.caminho("animais.json"), encoding="utf-8") as f:
                vivos = extras.limpar_animais(json.load(f))
        except Exception:
            return
        # 14/12 (conferência geral): com o jogo fechado, ou nos primeiros segundos depois de abrir, o arquivo ainda é o
        # da sessão anterior. Lista velha não vale para alturas, ficha de vida nem líder: contava "encontro" com bicho
        # de ontem ao abrir o app e a primeira procura do líder na memória saía com bichos que não estavam lá.
        fresca = time.time() - (vivos.get("ts") or 0) < 30
        try:
            if fresca:
                self.anotar_alturas(vivos.get("animais") or [])
        except Exception as e:
            print("alturas:", e)
        try:
            if fresca:
                self.anotar_vida(vivos.get("animais") or [])        # 13/12: ficha de vida de cada bicho
        except Exception as e:
            print("vida dos animais:", e)
        try:                        # 14/12 (caça pequena, item 3): o mesmo coelho/pato que volta com número novo
            if fresca and time.time() - getattr(self, "_pequenos_ts", 0) >= 10:
                self._pequenos_ts = time.time()
                reg = self.dados.setdefault("pequenos_vistos", {})
                if sum(missoes.limitar_sem_luneta(m) for m in self.dados.get("missoes") or [] if m.get("status") in ("oferta", "ativa")):
                    self.salvar_pendente = True
                if pequenos.migrar(self.dados):
                    self.salvar_pendente = True
                antes = len(reg.get(self.nivel()) or [])
                if pequenos.anotar(reg, self.nivel(), vivos.get("animais") or [], self.dados.get("dia_jogo"), time.time()) \
                        or len(reg.get(self.nivel()) or []) != antes:
                    self.salvar_pendente = True
        except Exception as e:
            print("caça pequena:", e)
        try:                        # 13/12 12h08 (ideia 4): quem é líder de quem; bandos que perderam o líder
            if fresca:
                self.anotar_lideres(vivos.get("animais") or [])
            self.acompanhar_bandos()
        except Exception as e:
            print("líderes:", e)
        marcados = self.dados["marcados"]
        for a in vivos.get("animais", []):
            id_ = str(a.get("id"))
            if id_ in marcados:
                self.dados["posicoes"][id_] = {"x": a["x"], "y": a["y"], "z": a["z"], "yaw": a.get("yaw"),
                                               "ts": vivos.get("ts", time.time())}

    def zonas(self):
        """Zonas de necessidade da reserva atual (com cache curto: várias partes do app pedem a mesma lista)."""
        return [dict(z) for z in self.zonas_ro()]

    def zonas_ro(self):
        """A mesma lista de zonas() sem copiar: SÓ para ler (06/12: com a simulação, a tocaia olha centenas de bichos
        e pedia a lista copiada milhares de vezes)."""
        nivel = self.nivel()
        if not nivel:
            return []
        try:
            mt = os.path.getmtime(self.caminho(f"zonas_{nivel}.json"))
        except OSError:
            mt = 0
        try:
            mt_h = os.path.getmtime(self.caminho(f"horarios_{nivel}.json"))
        except OSError:
            mt_h = 0
        chave = (nivel, mt, mt_h, len(self.dados.get("avistamentos") or []))
        c = getattr(self, "_zonas_cache", None)
        if c and c[0] == chave and time.time() - c[1] < 10:
            return c[2]
        lista = self._zonas_calc(nivel)
        self._zonas_cache = (chave, time.time(), lista)
        return lista

    def tocas(self, nivel=None):
        """14/12 (caça pequena, item 2): tocas e áreas de comer de cada grupo de caça pequena. O mod só vê as que
        estão carregadas perto do caçador (tocas_<mapa>.json); o app junta tudo numa cópia na pasta da carreira, que
        cresce conforme você anda e vale com o jogo fechado. Devolve um item por grupo."""
        nivel = nivel or self.nivel()
        if not nivel:
            return {"nivel": None, "grupos": []}
        copia = os.path.join(os.path.dirname(DADOS_PATH), f"tocas_{nivel}.json")
        try:
            mt = os.path.getmtime(self.caminho(f"tocas_{nivel}.json"))
        except OSError:
            mt = 0
        c = getattr(self, "_tocas_cache", None)
        if c and c[0] == (nivel, mt):
            return c[1]
        guardadas = carregar_json(copia, {}) or {}
        if not isinstance(guardadas, dict):
            guardadas = {}
        # zona que o jogo ainda estava criando vinha em (0,0) (14/12, conferência: 2 guardadas assim): fora
        lixo = [k for k, z in guardadas.items() if not isinstance(z, dict) or (not z.get("x") and not z.get("y"))]
        for k in lixo:
            del guardadas[k]
        d = carregar_json(self.caminho(f"tocas_{nivel}.json"), None)
        novas = len(lixo)
        for z in (d.get("zonas") if isinstance(d, dict) else None) or []:
            try:
                if not z["x"] and not z["y"]:
                    continue
                chave = f'{z["classe"]}:{int(z["x"]) // 100}:{int(z["y"]) // 100}'      # mesmo lugar = mesma zona
            except (KeyError, TypeError, ValueError):
                continue
            if chave not in guardadas:
                novas += 1
            guardadas[chave] = {k: z.get(k) for k in ("grupo", "classe", "especie", "x", "y", "raio")}
        if novas:
            salvar_json(copia, guardadas)
        grupos = {}
        for z in guardadas.values():
            g = grupos.setdefault((z.get("especie"), z.get("grupo")), {
                "grupo": z.get("grupo"), "especie": z.get("especie"), "especie_nome": nome_especie(z.get("especie")) or "",
                "grupo_ic": grupo_de(z.get("especie"))[0], "tocas": [], "comer": [], "aves": []})
            if z.get("classe") == "toca":
                g["tocas"].append([z["x"], z["y"]])
            else:
                g["comer" if z.get("classe") == "comer" else "aves"].append({"x": z["x"], "y": z["y"], "raio": z.get("raio") or 0})
        r = {"nivel": nivel, "grupos": sorted(grupos.values(), key=lambda g: (g["especie"] or "", g["grupo"] or 0))}
        self._tocas_cache = ((nivel, mt), r)
        return r

    def horarios_especies(self, nivel):
        """05/12: horários de comer/dormir de cada espécie lidos do jogo pelo mod (horarios_<mapa>.json). Guarda uma
        cópia na pasta da carreira para valer com o jogo fechado."""
        copia = os.path.join(os.path.dirname(DADOS_PATH), f"horarios_{nivel}.json")
        d = carregar_json(self.caminho(f"horarios_{nivel}.json"), None)
        if isinstance(d, dict) and isinstance(d.get("especies"), dict) and d["especies"]:
            salvos = getattr(self, "_horarios_salvos", {})
            if salvos.get(nivel) != d.get("ts"):
                salvar_json(copia, d)
                self._horarios_salvos = dict(salvos, **{nivel: d.get("ts")})
            return d["especies"]
        d = carregar_json(copia, None)
        return (d.get("especies") or {}) if isinstance(d, dict) else {}

    def agenda_bichos(self):
        """06/12 (sugestão 2): agenda do dia (comer/dormir) de cada reserva com horários lidos do jogo: a atual pelo
        arquivo do mod e as outras pelas cópias guardadas na pasta da carreira."""
        por_nivel = {}
        pasta = os.path.dirname(DADOS_PATH)
        for arq in glob.glob(os.path.join(pasta, "horarios_*.json")):
            nivel = os.path.basename(arq)[len("horarios_"):-len(".json")]
            d = carregar_json(arq, None)
            if isinstance(d, dict) and isinstance(d.get("especies"), dict) and d["especies"]:
                por_nivel[nivel] = d["especies"]
        atual = self.nivel()
        if atual:
            esps = self.horarios_especies(atual)
            if esps:
                por_nivel[atual] = esps
        return painel.montar_agenda(por_nivel, (self.estado or {}).get("hora") if atual else None, atual)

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
        horarios = self.horarios_especies(nivel)
        hj_memo = {}        # 22/12 (revisão): o horário só depende da espécie e do tipo (19 espécies, 1.766 zonas)
        for z in lista:
            z["especie_nome"] = nome_especie(z.get("especie")) or z.get("especie")
            # 05/12: horário real da espécie no jogo (comer/dormir do EcoSim) no lugar da tabela padrão
            et = (z.get("especie"), z.get("tipo"))
            if et not in hj_memo:
                hj_memo[et] = painel.horas_jogo(horarios, *et)
            hj = hj_memo[et]
            if hj:
                z["horas_jogo"] = list(hj)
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
                base = z.get("horas_jogo") or painel.HORARIO_PADRAO.get(z.get("tipo"), [])
                extra = {h for h in base if h in pouco and h not in set(z.get("horas_vazias") or [])}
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

    def revisar_lendarios(self):
        """07/12 01h27 (usuário: "lendário somente se o troféu for ACIMA DE OURO; genética ouro = potencial troféu
        apenas"): os contratos "Caça ao lendário" antigos pediam a pelagem rara (a fêmea de 36% do Colorado valia).
        Com o censo da reserva: se há um lendário de verdade (adulto com troféu estimado acima de ouro), o contrato
        passa a pedir troféu acima de ouro; se não há, sai sem multa e sem perda de reputação."""
        nv = self.nivel()
        pop = self.pop_aqui(nv) if nv else None
        if not pop:
            return
        res = extras.nome_mapa(nv)
        mudou = False
        for m in self.dados.get("missoes") or []:
            c = m.get("cond") or {}
            if m.get("status") != "ativa" or not c.get("lendario") or c.get("medalha_min") or m.get("reserva") not in (res, None):
                continue
            esp = c.get("especie")
            maior = populacao._maiores(pop)
            vivos = [x for x in pop["animais"].values() if x["especie"] == esp
                     and censo.e_lendario(x, self.medalhas_especie(esp, x.get("sexo")), populacao.faixa(x["idade_dias"], maior.get(esp)))]
            nome = (nome_especie(esp) or "animal").lower()
            if vivos:
                c["medalha_min"] = 4
                m["descricao"] = f"Abata um {nome} com troféu acima de ouro."
            else:
                m["status"] = "abandonada"
                m["penalidade"] = {"reputacao": 0, "multa": 0, "agente": missoes.agente_de(m)}
                m["motivo_fim"] = "regra nova: lendário é só troféu acima de ouro, e não há nenhum vivo na reserva (sem multa)"
                if (self.dados.get("pino_app") or {}).get("missao") == m.get("id"):
                    self.remover_pino()
                print("contrato de lendário retirado (regra nova):", m.get("titulo"))
            mudou = True
        if mudou:
            self.salvar_pendente = True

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

    def info_mapa(self):
        nivel = self.nivel()
        info = carregar_json(self.caminho(f"mapa_{nivel}.json"), {}) if nivel else {}
        info.setdefault("tamanho_mundo", 1224000)
        info["imagem"] = bool(nivel) and os.path.exists(self.caminho(f"mapa_{nivel}.png"))
        info["nivel"] = nivel
        return info

    def enviar_comando(self, linhas):
        """Escreve comandos para o mod. Com o jogo fechado não escreve nada (o mod descarta comandos antigos ao abrir).
        Depois de uma atualização do jogo, comandos de funções que falharam no autoteste não são enviados."""
        if not self.conectado():
            return False
        ruins = compat.ruins(self.dados.get("compat"))
        if compat.autoteste_pendente(self.dados.get("compat")):      # 08/12: imagens só depois do autoteste da versão nova
            espera = [l for l in linhas if (l.split() or [""])[0] in compat.SO_COM_AUTOTESTE]
            if espera:
                print("comando adiado (autoteste da versão nova ainda não rodou):", "; ".join(espera))
                linhas = [l for l in linhas if l not in espera]
                if not linhas:
                    return False
        if ruins:
            barrados = [l for l in linhas if compat.GRUPO_DO_COMANDO.get((l.split() or [""])[0]) in ruins]
            if barrados:
                print("comando barrado (autoteste):", "; ".join(barrados))
                linhas = [l for l in linhas if l not in barrados]
                if not linhas:
                    return False
        linhas = [self._teleporte_pelo_terreno(l) for l in linhas]
        with open(self.caminho("cmd.txt"), "a", encoding="utf-8") as f:
            for l in linhas:
                f.write(l + "\n")
        for l in linhas:                    # 07/12 17h28 (teleporte da espreita que falhou): cada viagem fica no registro
            if l.startswith("teleport "):
                print(time.strftime("%H:%M:%S"), "teleporte pedido ao jogo:", l)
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

    def potencial_marcado(self, ev):
        """29/12: o binóculo é lido sem gancho (o gancho fechava o jogo) e o card do jogo não guarda o potencial genético.
        Médios e grandes: o potencial do save, pelo número do animal. Caça pequena e aves (fora do save): calculado da
        genética e da idade de hoje, pela mesma conta de genetica.py, e marcado como estimado. Sem dado, fica sem."""
        if isinstance(ev.get("potencial"), (int, float)) and not isinstance(ev.get("potencial"), bool):
            return
        ev.pop("potencial", None)
        try:
            a = earl_animais.por_id(self, ev.get("id"))
        except Exception:
            a = None
        pot = (a or {}).get("potencial")
        if isinstance(pot, (int, float)) and not isinstance(pot, bool) and pot > 0:
            ev["potencial"] = pot
            return
        g, dias, au = ev.get("genetica"), ev.get("idade_dias"), genetica.auge(ev.get("especie"))
        if au and isinstance(g, (int, float)) and isinstance(dias, (int, float)) and g > 0 and dias > 0:
            f = math.sin(math.pi / 2 * min(dias / au, 2))
            if f >= 0.25:                      # muito novo ou muito velho: a conta ao contrário erra demais
                ev["potencial"] = round(min(1.0, max(g, g / f)), 4)
                ev["potencial_estimado"] = True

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
            self.potencial_marcado(ev)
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
                          | {"ts": time.time(), "dia": d.get("dia_jogo", 0), "hora": (self.estado or {}).get("hora"), "reserva": self.nivel()}
                          | ({"potencial_estimado": True} if ev.get("potencial_estimado") else {}))
                del av[:-4000]
            self.registrar_grupo(chave)
            # conta para "marque N ... diferentes" mesmo se o animal já tinha sido marcado antes (o contrato não repete o mesmo id)
            # 17/12 (história, versão 3): de onde foi marcado (dentro de estrutura de caça?) e a que distância
            eu = (self.estado or {}).get("pos")
            dist_marca = distancia_m(eu, ev["pos"]) if isinstance(eu, dict) and isinstance(ev.get("pos"), dict) else None
            return avaliar_missoes(d, {"tipo": "marcado", "id": ev.get("id"), "grupo": chave, "especie": ev.get("especie"),
                                       "pos": ev.get("pos"), "ts": time.time(), "dia": d.get("dia_jogo"),
                                       "hora": (self.estado or {}).get("hora"), "sexo": ev.get("sexo"),
                                       "estrutura": bool((self.estado or {}).get("estrutura")), "distancia_m": dist_marca,
                                       "comedouros": self.comedouros_perto(ev.get("pos"))}, self.reserva())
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
            self.municao_do_abate(ab, ev.get("ts"))
            ab.update(self.caes_no_abate())               # 22/12: todos os cães em campo, e na frente o que trabalhou
            try:
                self.lider_abatido(ab)                        # 13/12 12h08 (ideia 4): abateu o líder do bando?
            except Exception as e:
                print("líder abatido:", e)
            # 13/12 (lista da caçada, item 1): o clima na hora do abate (o vento de cada tiro vem do save)
            try:
                cl = carreira.clima_info(self.estado)
                if cl and cl.get("agora"):
                    ab["clima"] = cl["agora"]
            except Exception:
                pass
            if chave in missoes.PREDADORES and isinstance(ab.get("pos"), dict):
                try:
                    zs = [z for z in self.zonas() if z.get("descoberta") and z.get("grupo") not in missoes.PREDADORES]
                    dz = min((distancia_m(ab["pos"], {"x": z["x"], "y": z["y"], "z": ab["pos"].get("z", 0)}) or 0 for z in zs), default=None)
                    ab["perto_presa_m"] = round(dz) if dz is not None and dz < 1e8 else None
                except Exception:
                    pass
            self.conferir_calibre(ab)
            ab["estrutura_tipo"] = self.estrutura_do_tiro(ab)
            ab["comedouros"] = self.comedouros_perto(ab.get("pos"))       # 30/12: contratos do Earl com comedouro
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
                if id_ not in d.get("carcacas", {}) and self.enviar_comando([f"add_credits 80 san{id_}"]):   # 04/12: referência única (a fixa só pagava a 1ª da sessão)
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
                if pop and self.no_plano(id_):
                    ab["do_plano"] = True              # 30/12: não gasta a cota do ano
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
                if pop and self.cfg.get("fiscal_manejo", True) and not urgente:
                    inf = censo.infracao(pop, ab, et_c)
                    dfz = censo.defeso_ativo((self.dados.get("defeso") or {}).get(self.nivel()), ab.get("especie"), self.dados.get("dia_jogo", 0))
                    if dfz and not inf:
                        inf = {"valor": 250, "motivo": f"abate em defeso (espécie fechada até o dia {dia_reserva.dia(dfz['ate'])})"}
                    cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
                    mc = self.multa_cota(id_, ab.get("especie"), (et or {}).get("papel"))       # 30/12: acima da cota do ano
                    if mc and mc["valor"] > (inf or {}).get("valor", 0):
                        # sem o valor inteiro, leva o que houver
                        inf = dict(mc, valor=int(min(mc["valor"], cred))) if cred >= 1 else None
                    if inf and cred >= inf["valor"] and self.enviar_comando([f"cobrar {inf['valor']} fiscal{id_}"]):
                        ab["multa_fiscal"] = inf
            except Exception as e:
                print("nota de manejo:", e)
            try:
                self.enriquecer_para_contratos(ab)
            except Exception as e:
                print("dados do abate para contratos:", e)
            # 22/12: ficha do app na tela de abate do jogo (Scripts\\painel_abate.lua a mostra)
            if self.painel_abate_ligado():
                try:
                    self.desenhar_painel_abate(ab)
                except Exception as e:
                    print("ficha na tela de abate:", repr(e))
            self.registrar_grupo(chave)
            # 09/12 (usuário: "coloque no ranking se o abate foi feito com as ajudas do app ligadas ou modo raiz"):
            # modo raiz = modo imersão ligado na hora do abate (sem bichos no mapa e sem Espreita)
            ab["raiz"] = self.imersao()
            d["abates"].append(ab)
            try:
                self.progresso_abate(ab)          # 09/12: recordes pessoais (só texto) e placar a enviar de novo
            except Exception as e:
                print("recordes:", e)
            # 02/12 (usuário: "a voz tem que entender que eu abati"): abateu o alvo da tocaia de missão → a tocaia
            # acaba (sem mais avisos do alvo) e o app diz o que falta.
            # 02/12 22h26 (usuário: "Eu abati e ele continuou me atualizando sobre a posição da raposa"): na tocaia
            # comum (sem missão) também: abateu um bicho da espécie da tocaia → a tocaia acaba e a voz para.
            try:
                e_ = getattr(self, "emboscada_ativa", None)
                mm = next((m for m in d["missoes"] if e_ and m.get("id") == e_.get("missao")), None)
                if mm and str((mm.get("cond") or {}).get("alvo_id")) == id_:
                    if (mm.get("cond") or {}).get("taxidermia"):
                        # 08/12 22h08: quantos da espécie já foram para a taxidermia antes deste abate (último save lido)
                        esp_ = ab.get("especie_jogo") or ab.get("especie")
                        mm["taxid_base"] = {"especie": esp_, "n": populacao.TAXIDERMIA_SAVE.get(esp_)}
                    painel.encerrar_tocaia(self, "abate", abatido=True)     # 06/12: com relatório
                    falta = " Escolha Taxidermia (não venda) para fechar a missão." if (mm.get("cond") or {}).get("taxidermia") else ""
                    self.avisar(f"Alvo abatido.{falta}", titulo="Alvo abatido", sub=nome_especie(ab.get("especie")), icone="trilha", falar=True)
                elif e_ and not e_.get("missao") and (espreita.abate_encerra(self, e_, ab) if e_.get("espreita")
                                                      else painel._mesma(ab.get("especie"), e_.get("especie"))):
                    painel.encerrar_tocaia(self, "abate", abatido=True)
                    nome_ = nome_especie(ab.get("especie")) or "Animal"
                    self.avisar(f"{nome_} abatido. Espreita encerrada.", titulo="Abatido na espreita", sub=nome_, icone="trilha", falar=True)
            except Exception as e:
                print("fim da espreita no abate:", e)
            return avaliar_missoes(d, dict(ab, tipo="abate_confirmado"), self.reserva())
        elif tipo == "empalhado":
            # sem foto automática: as fotos da Sala de troféus vêm só do F9. Conta para a missão urgente do veterano
            return avaliar_missoes(d, {"tipo": "empalhado", "id": f"t{int(time.time())}", "ts": time.time()}, self.reserva())
        elif tipo == "cao_comando":
            nome = self.CAO_COMANDOS.get(ev.get("comando")) or {"GotoLocation": "Lá (ponto do mapa)", "Mira": "Lá (onde você mira)",
                                                                "Teleporte": "não saiu do lugar, trouxe para o seu lado"}.get(ev.get("comando"), ev.get("comando"))
            self.aviso_tecla = {"ts": time.time(), "texto": f"Cão: {nome}" + ("" if ev.get("ok") else f" não foi ({ev.get('erro') or 'o jogo recusou'})")}
            return []
        elif tipo == "autoandar":
            self.evento_autoandar(ev)
            return []
        elif tipo == "mochila" and ev.get("acao") == "municao":
            self.municao_trocada(ev)
            return []
        elif tipo == "pouso":
            # 08/12: resultado do pouso seguro do teleporte (Scripts\\pouso.lua). Fica no registro e nos últimos 30 pousos
            # da carreira, para conferir quanto a altura esperada errava (diferenca_cm) e quanto tempo ficou parado no ar.
            print(time.strftime("%H:%M:%S"), "pouso:", {k: v for k, v in ev.items() if k not in ("tipo", "ts")})
            lista = self.dados.setdefault("pousos", [])
            lista.append({k: ev.get(k) for k in ("motivo", "x", "y", "chao", "terreno", "z_esperado", "diferenca_cm", "espera_s", "z")
                          if ev.get(k) is not None} | {"ts": time.time()})
            del lista[:-30]
            if ev.get("motivo") != "pousou":
                self.aviso_tecla = {"ts": time.time(), "texto": f"Teleporte: {ev.get('motivo')}."}
            return []
        elif tipo == "carro":                    # 27/12: o que houve com o pedido do carro (Scripts\\carro.lua)
            print(time.strftime("%H:%M:%S"), "carro:", ev.get("motivo"))
            self._carro_resposta(ev.get("motivo"))
            return []
        elif tipo == "zonas_descobertas":
            if ev.get("n"):
                self.aviso_tecla = {"ts": time.time(), "texto": f"Mapa do jogo: {ev['n']} zonas de bandos aprendidos foram descobertas."}
                try:
                    self.guardar_aviso(self.aviso_tecla["texto"], "Zonas descobertas", "bandos")
                except Exception:
                    pass
            return []
        elif tipo == "tecla":
            pos = (self.estado or {}).get("pos") or {}
            if not pos or not self.em_reserva():
                return []
            if ev.get("tecla") == "carro":       # F8: carro a ~10 m, do lado direito de onde você olha
                r = self.carro_aqui()
                if not r["ok"] and r.get("onde"):
                    self.carro_nao_veio(r["erro"], "Chame perto de um ponto de viagem",
                                        [("Onde vale", f"até {self.CARRO_RAIO_M} m de agente, acampamento, torre ou barraca"), ("Mais perto", r["onde"])])
            elif ev.get("tecla") == "andar":     # F6 (04/12): anda sozinho pela rota do GPS (pino ou paradas)
                self.iniciar_autoandar()
            elif ev.get("tecla") == "camera":    # F5 (23/12): põe uma câmera de trilha na árvore para onde ele olha (ou numa estaca)
                r = self._cam_por({})
                if not r.get("ok"):
                    self._cam_diz(r.get("erro"), erro=True)
            elif ev.get("tecla") == "comedouro":  # F3 (30/12): a tela de escolha (comedouro_tela.py)
                self.comedouro_tecla()
            elif ev.get("tecla") == "marca":     # F7: marca este lugar no mapa do app
                nv = self.nivel()
                lista = d.setdefault("marcas", {}).setdefault(nv, [])
                lista.append({"id": uuid.uuid4().hex[:6], "x": pos["x"], "y": pos["y"], "z": pos.get("z"), "ts": time.time(),
                              "dia": d.get("dia_jogo"), "hora": (self.estado or {}).get("hora")})
                del lista[:-40]
                self.aviso_tecla = {"ts": time.time(), "texto": "F7: lugar marcado no mapa do app."}
            return []
        elif tipo == "comedouro_lugar":         # 29/12: o chão serve para o comedouro? (comedouros.py)
            self.comedouro_lugar(ev)
            return []
        elif tipo == "camera_lugar":            # 23/12: câmeras de trilha (cameras.py)
            self.cam_lugar(ev)
            return []
        elif tipo == "camera_tecla":
            self.cam_tecla(ev)
            return []
        elif tipo == "camera_foto":
            self.cam_foto_evento(ev)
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
            if str(ev.get("ref") or "").startswith("cam"):
                self.cam_compra(ev)
            self.comedouro_compra(ev)
            for lista in list((d.get("barracas") or {}).values()):
                for b in lista:
                    if b.get("pendente") and b["pendente"] == ev.get("ref"):
                        b.pop("pendente")
                        if not ev.get("ok"):
                            b["falhou"] = True
        elif tipo == "recompensa":
            d["recompensas"] = (d["recompensas"] + [ev])[-100:]
            for m in d["missoes"] + historia.pagamentos(d):        # 17/12: missões da história pagam pelo mesmo caminho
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
        for m in self.dados["missoes"] + historia.pagamentos(self.dados):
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
            # 09/12 (usuário, modo imersão): contrato feito do aceite ao fim com o modo imersão ligado paga 25% a mais
            bruto = int(round(m["creditos"] * (1 + self.BONUS_IMERSAO) / 10) * 10) if m.get("imersao") else m["creditos"]
            if m.get("imersao"):
                m["bonus_imersao"] = bruto - m["creditos"]
            cred = min(bruto, max(0, self.cfg["limite_diario_creditos"] - pago_hoje))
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
        # 03/12 (usuário): no máximo 4 contratos comuns do Earl (oferta + aceito); um novo só depois de concluir ou
        # recusar. Tocaia e missão urgente seguem o bicho e não entram na conta.
        comuns = [m for m in self.por_status("oferta", "ativa") if not m.get("tocaia_earl") and not m.get("urgente")]
        faltam = min(self.cfg["ofertas"], 4) - len(comuns)
        if faltam < 0:                     # mesa antiga com mais de 4: sobram as mais antigas
            for m in sorted([m for m in comuns if m["status"] == "oferta"], key=lambda m: -(m.get("criada") or 0))[:-faltam]:
                m["status"], m["motivo_fim"] = "retirada", "mesa do Earl com no máximo 4 contratos"
                self.salvar_pendente = True
            return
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
            cap["caes_tipos"] = sorted({voz_cao.tipo_do_cao(c_.get("raca")) for c_ in self.caes_em_campo()} - {None})   # 09/12
            # 29/12 15h10 (usuário: "faça assim"): a missão com cão paga a reputação ao Adestrador de cães. Só quando o jogo
            # já tem esse agente nesta reserva (ele entra na lista depois da visita): sem ele, o ponto não teria onde cair.
            nv_ = self.nivel() or ""
            cap["adestrador"] = bool(nv_) and any(
                r_.get("vendedor") == "NPC.Vendor.DogHandler" and str(r_.get("mapa") or "").endswith(nv_)
                for r_ in (self.estado or {}).get("reputacao") or [])
        except Exception:
            pass
        return grupos, cap

    def _gerar_ofertas(self, n, reserva):
        try:
            grupos, cap = self.info_gerador()
            with self.lock:
                if self.reserva() != reserva:
                    return  # trocou de reserva no meio: gera de novo na próxima volta
                # 03/12 (usuário): prefere as espécies escolhidas no passo 1 da Mochila (~70% das ofertas)
                pref = [g for g in dict.fromkeys(grupo_de(t)[0] for t in self.dados.get("mo_especies") or []) if g in grupos]
                n_pref = min(n, math.ceil(n * 0.7)) if pref else 0
                novas = (missoes.gerar(self.dados, self.pois(), nome_grupo, pref, cap, n_pref) if n_pref else []) \
                    + (missoes.gerar(self.dados, self.pois(), nome_grupo, grupos, cap, n - n_pref) if n - n_pref > 0 else [])
                novas = list({m["titulo"]: m for m in novas}.values())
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
                    # 14/12 (lista da caça pequena, item 7): contrato só de caça pequena de vez em quando
                    if any(g in missoes.PEQUENOS for g in grupos) and random.random() < 0.25:
                        cp = self.contrato_pequeno(grupos, cap)
                        if cp:
                            extra.append(cp)
                    # 30/12 (dono: "Crie algumas missões do Earl com comedouros tbm"): uma por vez, só com os comedouros ligados
                    if self.comedouro_ligado() and random.random() < 0.6 and not any(
                            m.get("com_comedouro") and m.get("status") in ("oferta", "ativa") and m.get("reserva") in (None, reserva) for m in self.dados["missoes"]):
                        extra.append(missoes.contrato_comedouro(grupos, nome_grupo, cap.get("nivel") or 0, cap))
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
                    # 07/12 21h50 (usuário: "ter mais contratos da espécie da temporada, de cada agente pela especialidade
                    # dele"): metade da mesa do Earl fica com a espécie da temporada, um contrato de cada agente diferente
                    if temp and temp["grupo"] in grupos and novas:
                        g_t = temp["grupo"]
                        mesa = [m for m in self.dados["missoes"] if m.get("status") in ("oferta", "ativa")
                                and m.get("reserva") == reserva and m.get("grupo") == g_t]
                        quero = painel.quantos_temporada(len(mesa), len(novas), min(self.cfg["ofertas"], 4))
                        ofertas = [m for m in self.por_status("oferta") if not m.get("tocaia_earl") and not m.get("urgente")]
                        fora = painel.vaga_fora_da_temporada(ofertas, len(novas), g_t)
                        if fora:
                            quero = min(quero, len(novas) - 1)
                        if quero:
                            cands = [m for m in missoes.gerar(self.dados, self.pois(), nome_grupo, [g_t], cap, quero * 5)
                                     if m.get("grupo") == g_t and espera.get(missoes.agente_de(m), -1) <= dia]
                            for m in cands:
                                painel.ajustar_oferta(self, m, temp, fe)
                                m["_ajustada"] = True
                            escolhidas = painel.escolher_temporada(cands, {missoes.agente_de(m) for m in mesa}, quero,
                                                                   missoes.agente_de)
                            trocar = [i for i, m in enumerate(novas) if m.get("grupo") != g_t]
                            random.shuffle(trocar)
                            for i, m in zip(trocar, escolhidas):
                                novas[i] = m
                        # a Mochila pode estar só com a espécie da temporada: aí a vaga de fora é gerada à parte
                        if fora and all(m.get("grupo") == g_t for m in novas):
                            outras = [m for m in missoes.gerar(self.dados, self.pois(), nome_grupo, [g for g in grupos if g != g_t], cap, 3)
                                      if m.get("grupo") != g_t and espera.get(missoes.agente_de(m), -1) <= dia]
                            if outras:
                                novas[-1] = outras[0]
                    for m in novas:
                        if not m.pop("_ajustada", False):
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

    def contrato_pequeno(self, grupos=None, cap=None, tipo=None):
        if grupos is None:
            grupos, cap = self.info_gerador()
        col, lag = cacapequena.colonias_e_lagoas(self, self.nivel())
        m = missoes.contrato_pequeno(col, lag, grupos, nome_grupo, (cap or {}).get("nivel") or 0, tipo)
        for loc in (m or {}).get("locais") or []:          # a ronda mede a distância com a altura: usa a do chão
            loc["z"] = self.altura_conhecida(loc["x"], loc["y"]) or ((self.estado or {}).get("pos") or {}).get("z") or 0
        return m

    def pedir_contrato_pequeno(self, tipo=None):
        """14/12: botão da aba Caça pequena: o Earl põe na mesa um contrato só de caça pequena (no lugar da oferta mais
        antiga, se a mesa já tem 4)."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        grupos, cap = self.info_gerador()
        with self.lock:
            m = self.contrato_pequeno(grupos, cap, tipo)
            if not m:
                return {"ok": False, "erro": "Ainda não dá: o app precisa conhecer colônias ou lagoas desta reserva, ou você "
                                             "precisa de arma e munição para caça pequena."}
            comuns = [x for x in self.por_status("oferta", "ativa") if not x.get("tocaia_earl") and not x.get("urgente")]
            if len(comuns) >= min(self.cfg["ofertas"], 4):
                velhas = sorted([x for x in comuns if x["status"] == "oferta"], key=lambda x: x.get("criada") or 0)
                if not velhas:
                    return {"ok": False, "erro": "A mesa do Earl está cheia de contratos aceitos. Termine ou desista de um."}
                velhas[0]["status"], velhas[0]["motivo_fim"] = "retirada", "trocada por um contrato de caça pequena"
            m["reserva"] = self.reserva()
            self.dados["missoes"].append(m)
            self.salvar_pendente = True
        return {"ok": True, "titulo": m["titulo"], "descricao": m["descricao"]}

    def caca_pequena(self, reserva=None):
        jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        nome_item = {}
        for c in jd.get("itens") or []:
            k = (c.get("item") or "").split(":")[-1]
            if k and c.get("nome"):
                nome_item[k] = c["nome"]
        ni = lambda a: nome_item.get(str(a)) or re.sub(r"^ID_|_C$", "", str(a or "")).replace("_", " ")
        nm = lambda a: (extras.nome_calibre(a.get("calibre")) if a.get("calibre") not in (None, "", "None")
                        else re.sub(r"^B_Ammo_", "", str(a.get("municao") or "")).replace("_", " "))
        return cacapequena.montar(self, reserva or self.nivel(), ni, nm)

    def enriquecer_para_contratos(self, ab):
        """Medalha (pelos pontos de troféu e as faixas da espécie), altura do tiro e zona onde o animal caiu."""
        pts = ab.get("pontos_trofeu")
        if isinstance(pts, (int, float)) and pts > 0:
            dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
            esp = ab.get("especie") or ""
            for e in dados.get("especies", []):
                t = e.get("tag") or ""
                if e.get("medalhas") and (t == esp or esp.startswith(t + ".") or t.startswith(esp + ".")):
                    ab["medalha_nivel"] = censo.nivel_medalha(censo.medalhas_do_sexo(e, ab.get("sexo"))[0], pts)
                    break
        o, p = ab.get("origem") or {}, ab.get("pos") or {}
        if isinstance(o.get("z"), (int, float)) and isinstance(p.get("z"), (int, float)):
            ab["de_cima_m"] = round((o["z"] - p["z"]) / 100, 1)
        if p.get("x") is not None:
            perto = [z for z in self.zonas() if z.get("especie") == ab.get("especie") and z.get("tipo") in ("Eating", "Drinking", "Sleeping")
                     and (distancia_m(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}) or 1e9) <= 80]
            if perto:
                ab["zona_tipo"] = min(perto, key=lambda z: distancia_m(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}))["tipo"]
            # 17/12 (história): distância até a área de alimentação da espécie mais próxima de onde o animal caiu
            # (um bicho atingido comendo corre antes de cair: os 80 m de cima são pouco para "estava comendo")
            comer = [distancia_m(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}) for z in self.zonas_ro()
                     if z.get("especie") == ab.get("especie") and z.get("tipo") == "Eating"]
            comer = [c for c in comer if c is not None]
            if comer:
                ab["comer_m"] = round(min(comer))
            beber = [distancia_m(p, {"x": z["x"], "y": z["y"], "z": p.get("z", 0)}) for z in self.zonas_ro()
                     if z.get("especie") == ab.get("especie") and z.get("tipo") == "Drinking"]
            beber = [c for c in beber if c is not None]
            if beber:
                ab["beber_m"] = round(min(beber))
        # 14/12 (lista da caça pequena, item 7): colônia, lagoa e se você já conhecia o bicho (contratos de caça pequena)
        if populacao.pequeno_fora_do_save(ab.get("especie")):
            try:
                ab.update(cacapequena.colonia_de(self, ab))
                inf = pequenos.info(self.dados.get("pequenos_vistos"), ab.get("reserva") or self.nivel(), ab.get("id"))
                if inf:
                    ab["visitas"] = inf["visitas"]
            except Exception as e:
                print("caça pequena no abate:", e)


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
                if not ameaca.garantir(self, m):         # 22/12: predador rondando só vale na área da ameaça
                    return {"ok": False, "erro": "Ainda não sei onde está a ameaça (logo depois de abrir o app leva alguns minutos). "
                                                 "Tente de novo daqui a pouco."}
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
                m["imersao"] = self.cfg.get("imersao") is True   # 09/12: aceito com o modo imersão ligado → paga mais (se ficar ligado)
                alvo_ = (m.get("cond") or {}).get("alvo_id")
                if m.get("tocaia") and alvo_ is not None:
                    # 08/12 06h50 (usuário: "me mandou fora do horário e para a zona errada"): a zona da oferta foi vista
                    # minutos antes de aceitar. Ao aceitar vale onde o alvo está AGORA; sem a leitura dele (o app acabou
                    # de abrir: ~2 min), não marca nada: o app marca assim que achar (tocaia_earl, "sem tocaia ainda")
                    zv_, _mot = painel.zona_do_alvo(self, alvo_, m["tocaia"]["especie"])
                    if zv_ is not None:
                        m["tocaia"] = {"especie": m["tocaia"]["especie"], "zona": painel.zona_ref(zv_)}
                    else:
                        m.pop("tocaia", None)
                        m.pop("local", None)
                if m.get("tocaia"):              # missão de tocaia do Earl: o plano entra em uso com a zona da missão
                    t_ = m["tocaia"]
                    pl_ = self.usar_tocaia(t_["especie"], t_["zona"], missao=m["id"])
                    if pl_.get("ok"):
                        m["local"] = {"x": pl_["espera"]["x"], "y": pl_["espera"]["y"], "z": 0, "nome": "Ponto sugerido da espreita",
                                      "raio_m": missoes.RAIO_TOCAIA_M}
                if m.get("urgente"):             # 03/12 (usuário): ao aceitar a missão do veterano, resumo da zona por voz
                    txt = painel.resumo_zona_veterano(self, m) if m.get("tocaia") else None
                    self.avisar("Missão do veterano aceita. " + (txt or "Ainda não achei ele na leitura da reserva (logo depois de "
                                "abrir o app leva uns 2 minutos). Assim que achar, marco a espreita onde ele estiver."),
                                titulo="Missão aceita", icone="trilha", falar=True)
                if m.get("censo") and not m.get("local"):
                    loc = self.zona_provavel(m)
                    if loc:
                        m["local"] = loc
                if m.get("local"):
                    self._pino(m["local"], m["titulo"], m["id"])
                # 06/12 (usuário): aceitou uma tocaia -> a página mostra a missão com Teleportar e Montar mochila
                if m.get("tocaia"):
                    self.salvar_pendente = True
                    t_ = m["tocaia"]
                    return {"ok": True, "tocaia": {"id": m["id"], "titulo": m.get("titulo"), "especie": t_.get("especie"),
                                                   "especie_nome": nome_especie(t_.get("especie")) or "",
                                                   "alvo": m.get("alvo"), "indo": m.get("indo"), "local": m.get("local"),
                                                   "creditos": m.get("creditos")}}
                # 04/12: um setup salvo serve melhor para a espécie do contrato? A página oferece trocar com um toque
                try:
                    tag = (m.get("cond") or {}).get("especie") or (m.get("alvo") or {}).get("especie") \
                        or (m.get("tocaia") or {}).get("especie")
                    sug = painel.sugerir_setup(self, tag) if tag and self.em_reserva() else None
                    if sug:
                        self.salvar_pendente = True
                        return {"ok": True, "setup": sug}
                except Exception as e:
                    print("setup sugerido:", e)
            elif acao == "recusar" and m["status"] == "oferta":
                m["status"] = "recusada"
            elif acao == "abandonar" and m["status"] == "ativa" and m.get("tocaia_earl"):
                # 03/12 (usuário): tocaia depende do bicho; abandonar não tem multa nem perde reputação
                m["status"], m["motivo_fim"] = "abandonada", "abandonada por você (sem multa)"
                if (self.dados.get("pino_app") or {}).get("missao") == id_:
                    self.remover_pino()
                if (getattr(self, "emboscada_ativa", None) or {}).get("missao") == id_:
                    painel.encerrar_tocaia(self, "abandonada")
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
        """GPS: rota de carro da sua posição até o pino, pelas estradas da reserva (bridge/rotas.py).
        04/12: com o modo rota ligado e paradas marcadas, a rota passa por todas (trechos, autoandar.py)."""
        andando = self.rota_andando()
        if andando:
            return andando
        if self.modo_rota() and self.paradas():
            return self.rota_paradas()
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

    # --- 15/12: a caixa de perguntas ao Earl (palavras-chave e frases prontas) virou "Dicas para iniciantes"
    # (pedido do usuário). O histórico antigo fica em dados["chat"], sem uso.
    def dicas_iniciantes(self):
        return iniciantes.montar(self)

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

    def anotar_dia_reserva(self, ja=False):
        """30/12 18h09: o dia que aparece nas telas é o da reserva (dia_reserva.py); o contador do app segue só para as contas."""
        g = self.dados.setdefault("dias_reserva", {})
        if dia_reserva.AQUI[0] != self.nivel() or getattr(self, "_dias_de", None) is not g:
            dia_reserva.AQUI[0], self._dias_de, ja = self.nivel(), g, True
            dia_reserva.carregar(g)
        assin = (len(populacao.TIROS_SAVE), len(self.dados.get("abates") or []))
        if getattr(self, "_dias_assin", None) != assin:
            self._dias_assin = assin
            if dia_reserva.dos_abates(g, self.dados.get("abates"), populacao.TIROS_SAVE):
                self.salvar_pendente = True
        if not ja and time.time() - getattr(self, "_dia_res_em", 0) < 20:
            return
        self._dia_res_em = time.time()
        i = self.ano_reserva(self.nivel())
        if i and dia_reserva.anotar(g, self.nivel(), self.dados.get("dia_jogo", 0), i["dia"]):
            self.salvar_pendente = True

    def contar_dias(self):
        """Dia do jogo contado pelo app: a hora volta de ~24 para ~0 (noite passando ou "dormir")."""
        h = (self.estado or {}).get("hora")
        if not isinstance(h, (int, float)) or not self.em_reserva():
            return
        antes = getattr(self, "_hora_antes", None)
        self._hora_antes = h
        virou = antes is not None and h < antes - 6
        if virou:
            self.dados["dia_jogo"] = self.dados.get("dia_jogo", 0) + 1
        self.anotar_dia_reserva(virou)
        if virou:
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
            # 07/12 17h46 (usuário): filtro "só espécies das missões ativas" na camada Manejo
            try:
                missoes = sorted(espreita.especies_missoes(self))
            except Exception as e_:
                print("manejo: espécies das missões:", e_)
                missoes = []
            try:
                feridos = [] if self.imersao() else self.feridos_vivos()     # 09/12: modo imersão
            except Exception as e_:
                print("manejo: feridos:", e_)
                feridos = []
            return {"avistamentos": av, "abates": ab, "dia": dia, "missoes": missoes, "feridos": feridos}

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
        if ligar and self.protecao_ativa():      # 23/12: com anti-trapaça no jogo, não liga
            return {"ok": False, "erro": self.protecao_erro()}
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
        except (OSError, RuntimeError) as e:
            return {"ok": False, "erro": f"Não consegui: {e}"}
        self.cfg["mod_desligado"] = not ligar
        salvar_json(CONFIG_PATH, self.cfg)
        return {"ok": True, "desligado": not ligar}

    # --- desinstalar (27/12; desinstalador.py)
    def _pasta_local(self):
        raiz = os.environ.get("LOCALAPPDATA")
        return os.path.join(raiz, "HS3Companion") if raiz else ""

    def desinstalar_plano(self):
        w = instalador.win64_de(self.cfg.get("pasta_mod")) or instalador.achar_jogo()
        return {"ok": True, **desinstalador.plano(BASE_DIR, w, self._pasta_local()), "jogo_aberto": bool(compat.jogo_rodando()),
                "placar": self.placar_ativo(), "pode": bool(getattr(sys, "frozen", False))}

    def desinstalar(self, progresso=False, placar=True):
        if not getattr(sys, "frozen", False):
            return {"ok": False, "erro": "Só o programa instalado pode ser desinstalado por aqui."}
        if compat.jogo_rodando():
            return {"ok": False, "erro": "Feche o jogo primeiro (ele trava os arquivos do mod)."}
        if placar and self.placar_ativo():        # o código que apaga os números do servidor está na configuração
            r = self.placar_sair()
            if not r.get("ok"):
                return {"ok": False, "erro": r["erro"] + " Ou desmarque a opção do placar."}
        w = instalador.win64_de(self.cfg.get("pasta_mod")) or instalador.achar_jogo()
        ficou = desinstalador.outros_mods(w) if w else []
        self.mochila_jogo_sair()
        self.gravar_ao_sair()
        _GRAVANDO.acquire()                       # daqui em diante ninguém mais grava: o app está saindo
        self.cfg["pasta_mod"] = ""
        erros = desinstalador.tirar_do_jogo(w, instalador.kit_ue4ss())
        erros += desinstalador.tirar_do_app(BASE_DIR, self._pasta_local(), progresso is True)
        print("desinstalar:", "sem erros" if not erros else "; ".join(erros))
        return {"ok": True, "erros": erros, "outros_mods": ficou, "pasta": BASE_DIR, "exe": os.path.basename(sys.executable),
                "sobrou": desinstalador.sobrou(BASE_DIR, sys.executable)}

    def desinstalar_fim(self):
        """Espera a janela do app fechar (até 2 min), tira o resto, abre a pasta do programa e sai."""
        try:
            for _ in range(120):
                if desinstalador.tirar_janela(self._pasta_local()):
                    break
                time.sleep(1)
            shutil.rmtree(os.path.join(BASE_DIR, "_mod_nao_instalado_"), True)
            log = sys.stdout
            sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
            log.close()
            os.remove(os.path.join(BASE_DIR, desinstalador.LOG))
        except Exception:
            pass
        try:
            os.startfile(BASE_DIR)
        except Exception:
            pass
        os._exit(0)

    def salvar_cfg_protecao(self):
        with self.lock:
            salvar_json(CONFIG_PATH, self.cfg)

    # 09/12 22h (quedas 0x34 ao entrar na reserva, sempre na leitura de pontos e zonas do mod): as posições não mudam,
    # então o app entrega ao mod um arquivo Lua pronto (geo_<reserva>.lua) feito das leituras que já deram certo
    # (pois_/zonas_<reserva>.json). Depois de uma atualização do jogo o arquivo sai e só volta com uma leitura nova.
    GEO_VERSAO = "-- geo v2"
    GEO_CAMPOS_POI = ("tipo", "hash", "x", "y", "z", "estado")          # estado/descoberta: da última leitura (o mod
    GEO_CAMPOS_ZONA = ("especie", "tipo", "x", "y", "grupo", "hash", "descoberta")   # usa nos 5 min depois de entrar)

    @staticmethod
    def _lua_valor(v):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, int):
            return str(v)
        if isinstance(v, float):
            return repr(v) if math.isfinite(v) else "0"
        if v is None:
            return "nil"
        t = str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
        return f'"{t}"'

    def escrever_geo_mod(self):
        pasta = self.cfg.get("pasta_mod")
        if not pasta or not os.path.isdir(pasta):
            return 0
        mudou = (self.dados.get("compat") or {}).get("mudou_em") or 0
        feitos = 0
        for arq in os.listdir(pasta):
            m = re.fullmatch(r"zonas_(.+)\.json", arq)
            if not m:
                continue
            nivel = m.group(1)
            zonas_p, pois_p, geo_p = (os.path.join(pasta, f"{k}_{nivel}.{e}") for k, e in (("zonas", "json"), ("pois", "json"), ("geo", "lua")))
            try:
                mz = os.path.getmtime(zonas_p)
                if mz < mudou or not os.path.exists(pois_p):         # leitura de antes da atualização do jogo: não vale
                    if os.path.exists(geo_p) and os.path.getmtime(geo_p) < mudou:
                        os.remove(geo_p)
                    continue
                if os.path.exists(geo_p) and os.path.getmtime(geo_p) >= max(mz, os.path.getmtime(pois_p)):
                    with open(geo_p, encoding="utf-8") as f:
                        if f.readline().startswith(self.GEO_VERSAO):
                            continue                       # em dia (versão antiga sem o estado: refaz)
                zonas, pois = carregar_json(zonas_p, []) or [], carregar_json(pois_p, []) or []
                if not zonas:
                    continue
                def lin(d, campos):
                    return "{" + ",".join(f"{k}={self._lua_valor(d.get(k))}" for k in campos if d.get(k) is not None) + "}"
                txt = (f"{self.GEO_VERSAO} gerado pelo app (posições de pontos e zonas; o mod lê em vez das listas do jogo)\nreturn {{\npois={{\n"
                       + ",\n".join(lin(x, self.GEO_CAMPOS_POI) for x in pois if isinstance(x, dict))
                       + "},\nzonas={\n" + ",\n".join(lin(x, self.GEO_CAMPOS_ZONA) for x in zonas if isinstance(x, dict)) + "}}\n")
                tmp = geo_p + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(txt)
                os.replace(tmp, geo_p)
                feitos += 1
            except Exception as e:
                print("geo do mod:", nivel, e)
        return feitos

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
                try:                                  # depois de ver a versão: com o jogo atualizado, o arquivo antigo sai
                    self.escrever_geo_mod()
                except Exception as e:
                    print("geo do mod:", e)
                # mod mudo: o jogo leva minutos para carregar (intro, shaders, menu) antes de o UE4SS ligar o mod.
                # Só reclama com o jogo aberto há mais de 5 min (contados pelo app) e o mod sem escrever há 3 min.
                rodando = bool(self.cfg.get("pasta_mod")) and compat.jogo_rodando()
                if getattr(self, "_protecao_falta", False) and not rodando:
                    self.protecao_terminar()
                if not rodando:
                    self._jogo_visto_em = None
                elif not getattr(self, "_jogo_visto_em", None):
                    self._jogo_visto_em = agora
                sem_mod = agora - (self.estado_lido_em or 0) > 180
                self.mod_mudo = rodando and sem_mod and agora - (self._jogo_visto_em or agora) > 300 and not self.cfg.get("mod_desligado")
                if self.mod_mudo and not getattr(self, "_mod_mudo_avisado", False):
                    self._mod_mudo_avisado = True
                    self.aviso_app = {"texto": "O jogo está aberto há alguns minutos, mas o mod não respondeu. Feche e abra o jogo; "
                                               "se continuar, reinstale o mod em Ajustes › Ajuda e use Enviar relatório.", "ts": agora, "tipo": "mod_mudo"}
                    print("compat: mod mudo com o jogo aberto")
                # 17/12 (achado num teste): às vezes o UE4SS falha ao iniciar e o jogo abre sem mod nenhum; o aviso de cima
                # só saía depois de 5 min. O registro do UE4SS diz na hora: avisa em até 1 min, e some quando o mod responde.
                falhou = rodando and not self.cfg.get("mod_desligado") and compat.ue4ss_falhou(self.cfg.get("pasta_mod"), self.estado_lido_em, agora)
                if falhou and not getattr(self, "mod_sem_carregar", False):
                    self.aviso_app = {"texto": "O jogo abriu sem o mod: o UE4SS falhou ao iniciar. Feche o jogo e abra de novo "
                                               "(costuma resolver na segunda vez).", "ts": agora, "tipo": "mod_sem_carregar"}
                    self._mod_mudo_avisado = True
                    print("compat: UE4SS falhou ao iniciar (Fatal Error no UE4SS.log)")
                if not falhou and (getattr(self, "aviso_app", None) or {}).get("tipo") == "mod_sem_carregar":
                    self.aviso_app = None
                self.mod_sem_carregar = bool(falhou)
                if not self.mod_mudo and not falhou:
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
            # 09/12 (usuário: fotos e informações dos cães novos também para o amigo): depois de uma atualização do
            # jogo, lê os dados de novo sozinho, uma vez, 3 min depois de entrar numa reserva e com o autoteste em dia
            if not self.em_reserva():
                self._reler_desde = None
            elif not getattr(self, "_reler_desde", None):
                self._reler_desde = agora
            if (c.get("precisa_reler") and imp and c.get("releitura_pedida") != imp and c.get("autoteste_impressao") == imp
                    and self.em_reserva()
                    and agora - (getattr(self, "_reler_desde", None) or agora) > 180
                    and not compat.autoteste_pendente(c) and "imagens" not in compat.ruins(c)):
                if self.enviar_comando(["exportar_dados"]):
                    c["releitura_pedida"] = imp
                    self._dados_versao_pedida = True      # essa leitura já traz a versão nova
                    self.salvar_pendente = True
                    print("dados do jogo: leitura de novo pedida (jogo atualizado)")
            # 14/12: o mod passou a exportar mais coisas do jogo (medalhas, ícones do mapa e por etiqueta). Quem tem
            # jogo_dados.json de versão antiga lê de novo, uma vez por sessão, 3 min depois de entrar numa reserva
            if (self.em_reserva() and not getattr(self, "_dados_versao_pedida", False)
                    and agora - (getattr(self, "_reler_desde", None) or agora) > 180
                    and (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("versao", 0) < DADOS_JOGO_VERSAO
                    and not compat.autoteste_pendente(c) and "imagens" not in compat.ruins(c)):
                if self.enviar_comando(["exportar_dados"]):
                    self._dados_versao_pedida = True
                    print(f"dados do jogo: leitura de novo pedida (versão {DADOS_JOGO_VERSAO} dos dados)")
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
        if pasta and not self.cfg.get("restos_cameras_limpos"):      # 23/12: fotos dos testes da câmera de trilha (~200 MB)
            for x in glob.glob(os.path.join(pasta, "dev", "cam_*.png")) + glob.glob(os.path.join(pasta, "dev", "camera2_*.png")) \
                    + glob.glob(os.path.join(pasta, "cameras", "*.png")):
                try:
                    os.remove(x)
                except OSError:
                    pass
            self.cfg["restos_cameras_limpos"] = True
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


    # ---- passar pela sede ao entrar na reserva (28/12, pedido do dono: "nascer no casarão como o próprio jogo fazia antes
    # e depois levar o jogador pro último ponto"). Desde a última atualização o jogo põe o caçador no ponto de viagem mais
    # perto de onde ele saiu, e o carro só é criado quando ele chega perto da sede (medido no jogo). Com a chave ligada o
    # app leva até a sede, espera o carro aparecer (pergunta ao mod a cada 2 s) e leva de volta.
    SEDE_PERTO_M, SEDE_ESPERA_S, SEDE_TENTATIVAS = 80, 30, 3

    def agendar_sede(self, nivel, agora, volta):
        """Ao entrar na reserva. volta = o último local (ou None: volta para onde o jogo pôs o caçador). True se agendou."""
        self._sede = None
        if not self.cfg.get("carro_pela_sede", True):
            return False
        pos = (self.estado or {}).get("pos") or {}
        sede = None
        for p in self.pois():
            if p.get("categoria") == "sede" and "x" in p and isinstance(p.get("z"), (int, float)) and p["z"] != 0:
                d = math.hypot(p["x"] - pos.get("x", 0), p["y"] - pos.get("y", 0)) / 100
                if sede is None or d < sede[1]:
                    sede = (p, d)
        if not sede or "x" not in pos or sede[1] <= self.SEDE_PERTO_M:
            return False               # reserva sem sede conhecida, ou o jogo já pôs o caçador ao lado dela
        self._sede = {"fase": "ir", "hora": agora + 20, "nivel": nivel, "sede": {k: sede[0][k] for k in ("x", "y", "z")}, "volta": volta,
                      "ultimo": bool(volta)}
        self._carro_tem = None
        self.pausa_pos_ate = agora + 150           # o último local não é regravado com a posição da sede
        self.aviso_teleporte = "Passando pela sede para o jogo criar o seu carro…"
        return True

    def cuidar_sede(self, nivel, agora):
        sd = getattr(self, "_sede", None)
        if not sd:
            return
        if not nivel:                              # tela de carregamento no meio da viagem: espera
            return
        if sd["nivel"] != nivel:                   # foi para outra reserva no meio: desiste
            self._sede = None
            self.aviso_teleporte = None
            return
        pos = (self.estado or {}).get("pos") or {}
        if "x" not in pos:
            return

        def mandar():
            x, y, z = sd["alvo"]
            self.enviar_comando([f"teleport {x:.0f} {y:.0f} {z:.0f}"])
            self.vigiar_queda(x, y, z)
            sd["enviado"], sd["n"] = agora, sd.get("n", 0) + 1
            self.pausa_pos_ate = agora + 150

        if sd["fase"] == "ir":
            if agora < sd["hora"]:
                return
            if not sd["volta"]:                    # sem último local: volta para onde o jogo pôs o caçador
                sd["volta"] = {"x": pos["x"], "y": pos["y"], "z": pos["z"]}
            # chega a 20 m da sede, do lado de onde vem (como a viagem do mapa)
            s0 = sd["sede"]
            dx, dy = pos["x"] - s0["x"], pos["y"] - s0["y"]
            n = math.hypot(dx, dy) or 1.0
            sd["alvo"] = (s0["x"] + dx / n * 2000, s0["y"] + dy / n * 2000, s0["z"])
            sd["fase"] = "esperar"
            mandar()
            return
        chegou = math.hypot(pos["x"] - sd["alvo"][0], pos["y"] - sd["alvo"][1]) / 100 <= 150
        fim = None
        if not chegou:
            if agora - sd["enviado"] > 25:         # o pedido pode cair enquanto o jogo ainda carrega: repete
                if sd["n"] >= self.SEDE_TENTATIVAS:
                    fim = "nao_foi"
                else:
                    mandar()
        else:
            sd.setdefault("chegou", agora)
            tem = getattr(self, "_carro_tem", None)
            if tem and tem[0] and tem[1] >= sd["chegou"]:
                fim = "tem"
            elif agora - sd["chegou"] > self.SEDE_ESPERA_S:
                fim = "sem"
            elif agora - sd.get("pergunta", 0) >= 2:
                sd["pergunta"] = agora
                self.enviar_comando(["carro_tem"])
        if fim:
            self._sede = None
            print(time.strftime("%H:%M:%S"), "passagem pela sede:", fim)
            if fim == "nao_foi":                   # nem saiu do lugar: só resta a volta ao último local, se havia
                self.aviso_teleporte = None
                if sd["ultimo"]:
                    self.teleporte = (sd["volta"], agora)
                    self.aviso_teleporte = "Voltando ao último local em instantes…"
                return
            self.aviso_tecla = {"ts": agora, "texto": "Carro criado na sede. O F8 traz ele até você." if fim == "tem"
                                else "O jogo não criou o carro na sede desta vez. Pegue um na garagem."}
            self.teleporte = (sd["volta"], agora)
            self.aviso_teleporte = "Voltando ao último local…"

    def cuidar_posicao(self):
        nivel = self.nivel() if self.em_reserva() else None
        agora = time.time()
        if nivel and nivel != self.estava_em and "Hub" not in nivel:
            destino = self.dados["ultima_pos"].get(nivel)
            if destino and not destino.get("solo"):
                destino = None   # posição gravada antes da v0.1.39 (podia ser no meio de uma queda)
            self.anterior = destino if destino and (distancia_m(self.estado["pos"], destino) or 0) > 150 else None
            volta = destino if self.cfg.get("voltar_ao_ultimo_local") and destino else None
            if self.agendar_sede(nivel, agora, volta):
                pass                                       # 28/12: passa pela sede (o jogo cria o carro lá) e só depois volta
            elif volta and (distancia_m(self.estado["pos"], destino) or 0) > 150:
                self.teleporte = (destino, agora + 20)     # espera o mapa carregar um pouco
                self.aviso_teleporte = "Voltando ao último local em instantes…"
        self.estava_em = nivel
        self.cuidar_sede(nivel, agora)
        if self.teleporte:
            destino, hora = self.teleporte
            if agora >= hora:
                self.enviar_comando([f"teleport {destino['x']:.0f} {destino['y']:.0f} {destino['z']:.0f}"])
                self.vigiar_queda(destino["x"], destino["y"], destino["z"])
                self.teleporte = None
                self.aviso_teleporte = None
                self.pausa_pos_ate = agora + 45
                # 04/12 (usuário reabriu o jogo e nasceu na base): o pedido pode cair enquanto o jogo ainda abre (o mod
                # descarta o cmd.txt antigo ao iniciar). Confere e repete até 4 vezes, se você ainda não saiu andando.
                p0 = self.estado.get("pos") or {}
                self._volta = {"destino": destino, "enviado": agora, "n": 1, "de": (p0.get("x"), p0.get("y")), "nivel": nivel}
            return
        vt = getattr(self, "_volta", None)
        if vt and nivel:
            p = self.estado.get("pos") or {}
            if p.get("x") is not None:
                perto = (distancia_m(p, vt["destino"]) or 0) <= 150
                andou = vt["de"][0] is not None and math.hypot(p["x"] - vt["de"][0], p["y"] - vt["de"][1]) / 100 > 60
                if perto or andou or vt["n"] >= 4 or vt.get("nivel") != nivel:
                    self._volta = None
                elif agora - vt["enviado"] > 25:
                    d = vt["destino"]
                    self.enviar_comando([f"teleport {d['x']:.0f} {d['y']:.0f} {d['z']:.0f}"])
                    self.vigiar_queda(d["x"], d["y"], d["z"])
                    vt["enviado"], vt["n"] = agora, vt["n"] + 1
                    self.pausa_pos_ate = agora + 45
                    print("voltar ao último local: repetindo o pedido", vt["n"])
                    return
        elif vt and not nivel:
            pass                 # jogo fechado/carregando: espera
        # depois de uma viagem: se o chão ainda não tinha carregado e o caçador está caindo, manda de novo para o ponto
        v = getattr(self, "_vigia", None)
        if v and nivel:
            p = self.estado.get("pos") or {}
            # só é queda se o caçador continua em cima do ponto (andou mais de 40 m para o lado: está andando, ex. descendo um morro)
            longe = p.get("x") is not None and ((p["x"] - v["x"]) ** 2 + (p["y"] - v["y"]) ** 2) ** 0.5 > 4000
            z = p.get("z")
            # 07/12 01h07 (largado no céu): caindo de verdade = o jogo diz que não está no chão e a altura desce mais de
            # 8 m desde a leitura anterior. Já no destino o terreno carregou: pede o teleporte SEM altura e o mod mede o
            # chão ali e põe você em cima dele (antes de bater no chão e desmaiar).
            caindo_ar = (z is not None and v.get("z_ant") is not None and self.estado.get("chao") is False
                         and z < v["z_ant"] - 800)
            if z is not None:
                v["z_ant"] = z
            if agora > v["ate"] or longe:
                self._vigia = None
            elif (caindo_ar or (z is not None and v.get("z") is not None and z < v["z"] - 1500)) and agora - v["ultimo"] > 2:
                if v["n"] >= 4:
                    self._vigia = None
                else:
                    v["n"] += 1
                    v["ultimo"] = agora
                    # 1ª e 2ª: o mod mede o chão de perto; depois, a altura conhecida (se houver)
                    if v["n"] <= 2 or v.get("z") is None:
                        self.enviar_comando([f"teleport {v['x']:.0f} {v['y']:.0f}"])
                    else:
                        self.enviar_comando([f"teleport {v['x']:.0f} {v['y']:.0f} {v['z']:.0f}"])
                    self.pausa_pos_ate = agora + 45
                    print("viagem: caindo depois do teleporte, pondo no chão de novo", v["n"], "(no ar)" if caindo_ar else "")
        if getattr(self, "_ponte", None):
            if nivel:
                self._etapa_viagem(agora)
        elif getattr(self, "_aviso_tele_ate", 0) and agora > self._aviso_tele_ate:
            self._aviso_tele_ate = 0
            self.aviso_teleporte = None
        if getattr(self, "_chegada_espreita", None) and nivel:
            self.avisar_chegada_espreita(agora)
        if nivel and "Hub" not in nivel and agora >= getattr(self, "pausa_pos_ate", 0):
            p = self.estado["pos"]
            # só guarda com o caçador no chão: altura quase igual nas últimas leituras (nada de queda ou pulo)
            alturas = (getattr(self, "_alturas", []) + [p["z"]])[-4:]
            self._alturas = alturas
            no_chao = self.estado.get("chao")
            # 14/12 22h42 (usuário: "jogo reaberto e não me levou pro último local"): depois de passar o tempo, de entrar
            # na reserva ou de uma viagem o mod fica até 90 s sem dizer se o caçador está no chão (leituras leves
            # paradas). O app gravava o local nesses segundos como "não confirmado" por cima do local bom, e na volta o
            # local não confirmado é descartado: fechou o jogo logo depois de dormir, nasceu na cabana. Agora, sem a
            # informação do chão, o local confirmado fica guardado por até 3 min.
            ant = self.dados["ultima_pos"].get(nivel) or {}
            if no_chao is None and ant.get("solo") and agora - (ant.get("ts") or 0) < 180:
                return
            if len(alturas) == 4 and max(alturas) - min(alturas) < 40 and no_chao is not False:
                self.dados["ultima_pos"][nivel] = {"x": p["x"], "y": p["y"], "z": p["z"], "ts": agora, "chao": True,
                                                   "solo": no_chao is True}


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
        if chave in ("voltar_ao_ultimo_local", "carro_pela_sede", "contratos_no_jogo", "mostrar_abatidos", "card_no_jogo", "fiscal_manejo", "manejo_no_jogo", "relatos_auto",
                     "cards_situacao", "barraca_fisica", "card_tipo_som", "card_tipo_rastro", "card_tipo_zona",
                     "card_aviso_correndo", "zonas_por_animal", "avisos_falados", "emboscada_no_jogo", "aviso_chegada_emboscada", "relevo_jogo", "missao_tocaia_earl", "aviso_bandos_aprendidos",
                     "descobrir_zonas_jogo", "aviso_camera_tocaia", "agenda_na_ficha", "bandos_memoria", "versoes_teste", "pouso_seguro", "painel_abate", "contrato_card_jogo", "contrato_voz", "cameras_ligadas", "cameras_avisos", "cameras_voz", "voz_cao", "cao_alcance_maior",
                     "guiar_animais", "comedouro_ligado", "comedouro_fita", "comedouro_longe", "imersao", "earl_ia", "earl_voz_pc", "earl_ao_vivo", "earl_avisos_voz", "gemini_voz_cao", "narracao_historia", "narracao_no_jogo", "gemini_contratos", "earl_acoes", "painel_no_jogo", "noite_pc"):
            self.cfg[chave] = bool(valor)
            salvar_json(CONFIG_PATH, self.cfg)
            if chave == "imersao" and not valor:       # 09/12: desligou no meio: os contratos aceitos perdem o bônus
                for m_ in self.dados.get("missoes") or []:
                    if m_.get("status") == "ativa" and m_.get("imersao"):
                        m_["imersao"] = False
                self.salvar_pendente = True
            if chave == "versoes_teste":         # procura de novo já no canal escolhido
                at = getattr(self, "atualizador", None) or globals().get("ATUALIZADOR")
                if at is not None:
                    threading.Thread(target=at.verificar, daemon=True).start()
            if chave in ("card_no_jogo", "cards_situacao", "barraca_fisica", "card_tipo_som", "card_tipo_rastro", "card_tipo_zona", "pouso_seguro", "painel_abate",
                         "cao_alcance_maior"):
                self.escrever_flag_card()
            if chave == "cao_alcance_maior":     # 10/12: o mod põe os números na hora (sem reabrir o jogo)
                self.enviar_comando(["cao_alcance"])
            return {"ok": True}
        if chave == "barraca_lona":                     # 30/12: "Texas=deserto"
            mapa, _, lona = str(valor).partition("=")
            if mapa not in BARRACA_FABRICA or lona not in BARRACA_LONAS:
                return {"ok": False, "erro": "Lona desconhecida."}
            self.cfg[chave] = {**self.barraca_lonas(), mapa: lona}
            salvar_json(CONFIG_PATH, self.cfg)
            self.escrever_flag_card()                   # o mod pinta as barracas do mapa na hora
            return {"ok": True}
        if chave == "visual_pc" and isinstance(valor, str) and valor.isalpha() and valor.islower() and len(valor) <= 12:
            self.cfg[chave] = valor
            salvar_json(CONFIG_PATH, self.cfg)
            return {"ok": True}
        # 10/12: tecla da luneta; 26/12: a da lista de munição e a da mochila na tela ("" desliga)
        if chave in ("luneta_tecla", "municao_tecla", "mochila_tecla") and (valor in voz_cao.TECLAS or valor == ""):
            self.cfg[chave] = valor
            salvar_json(CONFIG_PATH, self.cfg)
            return {"ok": True}
        if chave == "earl_tecla" and (valor in voz_cao.TECLAS or valor == ""):   # 21/12: tecla do Pergunte ao Earl ("" desliga)
            self.cfg[chave] = valor
            salvar_json(CONFIG_PATH, self.cfg)
            return {"ok": True}
        if chave in ("volume_earl", "volume_narracao") and isinstance(valor, (int, float)) and not isinstance(valor, bool):   # 21/12 19h37
            self.cfg[chave] = int(max(0, min(100, valor)))
            salvar_json(CONFIG_PATH, self.cfg)
            self._snap = None
            return {"ok": True, "valor": self.cfg[chave]}
        if chave == "cameras_fotos_dia" and isinstance(valor, (int, float)) and not isinstance(valor, bool):   # 23/12: câmeras de trilha
            self.cfg[chave] = int(max(3, min(12, valor)))
            salvar_json(CONFIG_PATH, self.cfg)
            return {"ok": True, "valor": self.cfg[chave]}
        if chave == "earl_manter" and valor in ("vazio", "audio", "nada"):   # 21/12: como manter a sessão ao vivo acordada
            self.cfg[chave] = valor
            salvar_json(CONFIG_PATH, self.cfg)
            return {"ok": True}
        if chave == "gemini_chave" and isinstance(valor, str) and len(valor) < 200:   # 21/12: chave do Gemini (só no config.json)
            self.cfg[chave] = valor.strip()
            salvar_json(CONFIG_PATH, self.cfg)
            return {"ok": True}
        if chave == "voz_cao_tecla" and valor in voz_cao.TECLAS:   # 10/12: tecla da voz do cão (padrão N)
            self.cfg[chave] = valor
            salvar_json(CONFIG_PATH, self.cfg)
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
        e = e if isinstance(e, dict) else {}          # arquivo pela metade (o mod gravando) vira lista/None
        for r in e.get("municao") or []:              # 28/12: com a reserva em zero o jogo tira o "Spare" da arma; o aviso de
            if isinstance(r, dict) and r.get("max") and r.get("Spare") is None:   # munição baixa e a conta de tiros a pulavam
                r["Spare"] = 0
        # 26/12 (no jogo): no menu o mod grava tudo vazio, e nos 90 s depois de carregar o mapa ele não lê de novo; a
        # tecla da munição dizia "pegue a arma na mão". Vale a última leitura boa deste mesmo save
        save = self.cfg.get("carreira_atual")
        if e.get("mochila") or e.get("comprados"):
            self._equip_bom = (save, e)
        else:
            antes = getattr(self, "_equip_bom", None)
            if antes and antes[0] == save:
                return antes[1]
        return e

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

    def calibrar_regua(self):
        """A régua de idade por espécie (dias × classe do jogo), com os abates do app e os guardados no save
        (08/12: o save tem todos os da carreira, com classe e dias)."""
        abates = self.dados.get("abates") or []
        chave = (id(self.dados), len(abates), len(populacao.ABATES_SAVE), self.dados.get("idade_vista_n"))
        if getattr(self, "_regua_chave", None) != chave:
            populacao.calibrar(list(abates) + list(populacao.ABATES_SAVE) + earl_animais.para_regua(self.dados))     # 28/12: e os vistos perto
            do_save = {a.get("id") for a in populacao.ABATES_SAVE}                       # 29/12: a conta da genética (genetica.py)
            genetica.calibrar(list(populacao.ABATES_SAVE) + [a for a in abates if a.get("id") not in do_save]
                              + [{k: x.get(k) for k in ("especie", "idade_dias", "genetica", "potencial")} for x in (self.dados.get("avistamentos") or [])[-1500:]
                                 if not x.get("potencial_estimado")])         # o potencial que a própria conta estimou não ensina a conta
            self._regua_chave = chave

    def classe_idade(self, a):
        """Classe de idade do jogo para um animal: a que o jogo deu no abate ou a estimada pelos dias."""
        self.calibrar_regua()
        esp = a.get("especie")
        pop = self.pop_aqui(a.get("reserva"))
        maior = populacao._maiores(pop).get(esp) if pop else None
        return populacao.classe(a.get("idade_dias"), esp, maior, a.get("faixa_idade"))

    def silhueta_jogo_arquivo(self, grupo, especie):
        """14/12: arquivo da silhueta tirada do ícone de espécie do jogo (mesmo critério do silhuetas.js), ou None."""
        tags = self.icones_jogo()["tags"]
        if not tags:
            return None
        if not hasattr(self, "_sil_grupo_tag"):
            try:
                js = open(os.path.join(WEB_DIR, "silhuetas.js"), encoding="utf-8").read()
                m = re.search(r"SIL_GRUPO_TAG\s*=\s*\{(.*?)\};", js, re.S)
                self._sil_grupo_tag = dict(re.findall(r'(\w+):\s*"([\w.]+)"', m.group(1))) if m else {}
            except OSError:
                self._sil_grupo_tag = {}

        def achar(tag):
            if not tag:
                return None
            if tag in tags:
                return tags[tag]
            p = tag
            while p.rfind(".") > 14:
                p = p[:p.rfind(".")]
                if p in tags:
                    return tags[p]
            filhos = sorted((t for t in tags if t.startswith(tag + ".")), key=len)
            return tags[filhos[0]] if filhos else None
        arq = (achar(especie) if (especie or "").startswith("Animals.Types.") else None) or achar(self._sil_grupo_tag.get(grupo or ""))
        if not arq:
            return None
        origem = self.caminho(os.path.join("img", arq))
        return imagens.silhueta_jogo(origem, os.path.join(BASE_DIR, "cache", "img")) if os.path.isfile(origem) else None

    def foto_cao_jogo(self, c):
        """A foto do cão (c = entrada de jogo_dados["caes"]): a da definição; senão a do item da loja (os labradores só
        têm essa). Só arquivo que existe na pasta img do mod."""
        pasta_img = self.caminho("img")
        if c.get("imagem") and os.path.isfile(os.path.join(pasta_img, c["imagem"])):
            return c["imagem"]
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        loja_do_cao = {str(i.get("item") or "").split(":")[-1]: i.get("id") for i in dados.get("itens", [])
                       if str(i.get("item") or "").startswith("HS3CompanionDefinitionDataAsset:")}
        cid = c.get("id") or ""
        # 09/12: o item da loja ligado à definição (o Braco malhado é DA_GermanPointerStoreItem, sem a cor no nome)
        loja_id = loja_do_cao.get(cid)
        if loja_id and os.path.isfile(os.path.join(pasta_img, f"item_{loja_id}.png")):
            return f"item_{loja_id}.png"
        for nome_arq in (f"item_{cid.replace('_Definition', '_StoreItem').replace('Definition', 'StoreItem')}.png",
                         f"item_{cid.replace('_Definition', 'StoreItem').replace('Definition', 'StoreItem')}.png"):
            if os.path.isfile(os.path.join(pasta_img, nome_arq)):
                return nome_arq
        return None

    def icones_jogo(self):
        """14/12: ícones que o mod exportou do jogo: {"tags": {etiqueta: arquivo}, "mapa": {DA_...: arquivo}}."""
        jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        pasta = self.caminho("img")
        try:                                   # só o que existe na pasta (sem imagem quebrada no app)
            marca = os.path.getmtime(pasta), id(jd)
        except OSError:
            return {"tags": {}, "mapa": {}, "medalhas": {}}
        if getattr(self, "_icones_marca", None) == marca:
            return self._icones
        tem = set(os.listdir(pasta))
        tags = {e["tag"]: e["imagem"] for e in jd.get("icones_tag") or [] if e.get("tag") and e.get("imagem") in tem}
        mapa = {e["id"]: e["imagem"] for e in jd.get("mapicons") or [] if e.get("id") and e.get("imagem") in tem}
        med = {f'{(e.get("tag") or "").split(".")[-1]}.{(e.get("tier") or "").split(".")[-1]}': e["imagem"]
               for e in jd.get("medalhas") or [] if e.get("imagem") in tem}
        # 16/12: imagens soltas do jogo que o app usa como ícone (o desenho de clima do diário de campo)
        extras_ = {k: v for k, v in {"clima": "diario_D_FieldJournalEntry_Gameplay_Weather.png"}.items() if v in tem}
        self._icones_marca, self._icones = marca, {"tags": tags, "mapa": mapa, "medalhas": med, "extras": extras_}
        return self._icones

    def abates_detalhados(self):
        """Todos os abates (mais novo primeiro) com nome de arma, munição e calibre legíveis, para o Histórico."""
        jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        itens = jd.get("itens") or []
        nome_item = {}
        for c in itens:
            chave = (c.get("item") or "").split(":")[-1]
            if chave and c.get("nome"):
                nome_item[chave] = c["nome"]
        fig = extras.figuras_abate(jd)
        rec = self.recordes_por_especie()          # 22/12: recorde da carreira inteira (com os abates de antes do app)
        saida = []
        for a in reversed(self.dados.get("abates") or []):
            a = dict(self.com_pontos(a))
            if a.get("sexo") is None:
                a["sexo"] = {"Macho": 0, "Fêmea": 1}.get(a.get("sexo_nome"))
            if a.get("pontos_trofeu") and not a.get("medalha_nivel"):
                a["medalha_nivel"] = self.nivel_medalha(a)
            r = rec.get((a.get("especie_nome") or a.get("grupo_nome"), reserva_de(a)))
            if r:
                a["recorde_especie"] = r
            arma = str(a.get("arma") or "")
            a["arma_nome"] = nome_item.get(arma) or re.sub(r"^ID_|_C$", "", arma).replace("_", " ") or None
            cal = a.get("calibre")
            a["calibre_nome"] = extras.nome_calibre(cal) if cal and cal != "None" else None
            a["idade_classe"] = self.classe_idade(a)
            pt = self.pontuacao_abate(a.get("id"))
            if pt:
                a["pontuacao"] = pt
            det = self.tiros_do_abate(a, nome_item)
            if det:
                a.update(det)
            fig.anotar(a)                  # 14/12: imagens do jogo e medalhas da espécie para a ficha do abate
            saida.append(a)
        return saida

    # 19/12 22h55 (usuário, com prints: "divergências nas distâncias dos abates. A tela de resumo fala uma distância e
    # depois na detalhada outra. A real é a detalhada"): o mod media da origem do tiro até onde o corpo ESTAVA ao
    # registrar o abate; com o cão buscando (pato: 3 m × 133 m) ou o bicho correndo, dava errado. O save guarda a
    # distância que a bala percorreu (DistanceTraveledCm do 1º acerto, a da ficha): ela passa a valer para o abate.
    def corrigir_distancias(self):
        ab = self.dados.get("abates") or []
        assin = (len(populacao.TIROS_SAVE), len(ab))
        if getattr(self, "_dist_assin", None) == assin:
            return 0
        self._dist_assin = assin
        n = 0
        for a in ab:
            d = populacao.TIROS_SAVE.get(a.get("id"))
            tiros = (d or {}).get("tiros") or []
            dm = tiros[0].get("distancia_m") if tiros and isinstance(tiros[0], dict) else None
            if not isinstance(dm, (int, float)) or dm <= 0:
                continue
            if a.get("distancia_m") != dm:
                if a.get("distancia_fonte") != "save":
                    a["distancia_mod_m"] = a.get("distancia_m")
                a["distancia_m"] = dm
                a["distancia_fonte"] = "save"
                n += 1
        if n:
            dist = {a.get("id"): a["distancia_m"] for a in ab if a.get("distancia_fonte") == "save"}
            try:
                for mid, antes, nova in historia.revisar_distancias(self.dados, dist):
                    print(f"história {mid}: distância corrigida, medalha {antes} → {nova}")
            except Exception as e:
                print("história: revisar distâncias:", repr(e))
            self.salvar_pendente = True
            print(f"distâncias dos abates corrigidas pelo save: {n}")
        return n

    # 13/12 (lista da caçada, itens 1, 4, 6, 7, 8 e 9): o save guarda cada tiro que pegou no bicho (ver tiros_save.py)
    def tiros_do_abate(self, a, nome_item=None):
        """Os tiros do abate lidos do save, com nomes legíveis, a distância do tiro até onde o bicho foi recolhido
        e a galhada/chifre e o tom do pelo. {} se o save ainda não tem o abate."""
        d = populacao.TIROS_SAVE.get(a.get("id"))
        if not d:
            return {}
        nome_item = nome_item or {}
        tiros = []
        for i, t in enumerate(d.get("tiros") or []):
            t = dict(t)
            arma = str(t.get("arma") or "")
            t["arma_nome"] = nome_item.get(arma) or re.sub(r"^ID_|_C$", "", arma).replace("_", " ") or None
            t["calibre_nome"] = extras.nome_calibre(self.calibre_da_municao(t.get("municao"))) if t.get("municao") else None
            org = sorted(t.get("orgaos") or [], key=lambda o: -o[1])
            t["orgaos_nome"] = list(dict.fromkeys(missoes.nome_orgao(o[0]) for o in org))
            dano, etiqueta = {}, {}                    # 14/12: dano em cada órgão (o lado esquerdo e o direito somam)
            for o in org:
                n = missoes.nome_orgao(o[0])
                dano[n] = dano.get(n, 0) + (o[1] or 0)
                etiqueta.setdefault(n, o[0])
            # [nome, dano, etiqueta do jogo]: a etiqueta acha o ícone do órgão que o próprio jogo usa
            t["orgaos_dano"] = sorted(([n, round(v), etiqueta.get(n)] for n, v in dano.items() if v), key=lambda x: -x[1])
            t["n"] = i + 1
            tiros.append(t)
        out = {"tiros_save": tiros}
        prim = tiros[0] if tiros else None
        if prim and prim.get("local") and isinstance(a.get("pos"), dict) and a["pos"].get("x") is not None:
            dx = a["pos"]["x"] - prim["local"][0]
            dy = a["pos"]["y"] - prim["local"][1]
            out["andou_m"] = round(math.hypot(dx, dy) / 100)
        g = d.get("galhada")
        if g:
            out["galhada"] = g
        if d.get("pelo"):
            out["pelo"] = self.tom_do_pelo(a.get("especie") or d.get("especie"), d["pelo"])
        return out

    def tom_do_pelo(self, especie, pelo):
        """O tom do pelo comparado com os outros da mesma espécie no save (saturação e contraste da cor do jogo)."""
        sat = pelo.get("sat")
        if sat is None:
            return None
        vals = getattr(self, "_pelo_cache", None)
        if not vals or vals[0] is not populacao.TIROS_SAVE:
            por = {}
            for x in populacao.TIROS_SAVE.values():
                if x.get("pelo") and x.get("especie"):
                    por.setdefault(x["especie"], []).append(x["pelo"]["sat"])
            vals = (populacao.TIROS_SAVE, {k: sorted(v) for k, v in por.items()})
            self._pelo_cache = vals
        lista = vals[1].get(especie) or []
        if len(lista) < 5:
            return {"sat": sat, "con": pelo.get("con")}
        pos = sum(1 for v in lista if v < sat) / len(lista)
        txt = "mais vivo que o normal" if pos >= 0.8 else "mais apagado que o normal" if pos <= 0.2 else "comum"
        return {"sat": sat, "con": pelo.get("con"), "tom": txt}

    # 08/12 (pedido: pontuação do abate item por item): o save guarda, para cada abate recolhido, os pontos do animal
    # (peso, chifre, galhada, presas) e a nota da caçada em 7 itens. O que cada item premia foi medido nos 404 abates
    # do usuário (ver docs/descobertas-tecnicas-hs3.md).
    ITENS_CACA = {
        "Age": ("Idade do animal", "25 para adulto jovem ou mais velho; jovem (1 ano) não pontua."),
        "License": ("Licença", "25 com a licença da espécie; sem licença, zero."),
        "Movement": ("Animal parado", "10 só com o bicho parado na hora do tiro; andando ou correndo, zero."),
        "Caliber": ("Calibre certo", "20 com calibre indicado para a espécie; fora disso, zero."),
        "TimeOfSuffering": ("Sofrimento", "30 se cai em até uns 4 s; 20 até 10 s; 10 até 30 s; 5 até 40 s; zero se demora mais."),
        "NeededShots": ("Um tiro só", "30 com 1 tiro; 20 com 2; 10 com 3; zero com 4 ou mais."),
        "ShotPlacement": ("Local do tiro", "30 no coração; 20 no pulmão ou na artéria; 10 em coluna, cérebro, fígado, estômago ou tripas; zero só em carne e osso."),
    }
    ITENS_ANIMAL = {"Weight": "Peso", "Horn.Score": "Chifres", "Antler.Score": "Galhada", "Tusk.Score": "Presas"}

    def _pontos_save(self):
        ab = populacao.ABATES_SAVE
        cache = getattr(self, "_pontos_save_cache", None)
        if not cache or cache[0] is not ab or cache[1] != len(ab):
            cache = (ab, len(ab), {a.get("id"): a["pontuacao"] for a in ab if a.get("pontuacao")})
            self._pontos_save_cache = cache
        return cache[2]

    def pontuacao_abate(self, id_):
        """A pontuação que o jogo deu a um abate, item por item, com o nome e a regra de cada item. None se o save
        ainda não tem esse abate."""
        p = self._pontos_save().get(id_)
        if not p:
            return None
        caca = [{"item": n, "nome": self.ITENS_CACA.get(n, (n, ""))[0], "dica": self.ITENS_CACA.get(n, (n, ""))[1], "pts": v, "max": m}
                for n, v, m in p["caca"]]
        return {"animal": [{"item": n, "nome": self.ITENS_ANIMAL.get(n, n), "pts": v} for n, v in p["animal"]], "caca": caca,
                "total": round(sum(i["pts"] for i in caca), 1), "max": round(sum(i["max"] for i in caca), 1),
                "creditos": p.get("creditos"), "xp": p.get("xp")}

    def pontuacao_resumo(self):
        """Da carreira inteira (todos os abates do save): a média de cada item da nota da caçada e em quantos abates
        você perdeu ponto nele. Do item em que mais se perde para o que menos se perde."""
        tot = {}
        n_ab = 0
        for p in self._pontos_save().values():
            n_ab += 1
            for n, v, m in p["caca"]:
                t = tot.setdefault(n, [0.0, 0.0, 0, 0])
                t[0] += v
                t[1] += m
                t[2] += 1
                t[3] += 1 if v < m else 0
        itens = [{"item": n, "nome": self.ITENS_CACA.get(n, (n, ""))[0], "dica": self.ITENS_CACA.get(n, (n, ""))[1],
                  "media": round(t[0] / t[2], 1), "max": round(t[1] / t[2], 1), "abates": t[2], "perdeu": t[3],
                  "perda": round((t[1] - t[0]) / t[2], 1)} for n, t in tot.items() if t[2]]
        itens.sort(key=lambda i: -i["perda"])
        return {"abates": n_ab, "itens": itens}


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

    def revisar_medalhas_femeas(self):
        """14/12 22h40: quando os dados do jogo chegam com a tabela de medalhas da fêmea, refaz uma vez a medalha das
        fêmeas já abatidas (antes saíam pela tabela do macho: a fêmea de 69 pts que deu prata ficava "sem medalha")."""
        if self.dados.get("medalhas_femeas_revistas"):
            return
        jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        if not any(e.get("medalhas_femea") for e in jd.get("especies") or []):
            return
        n = 0
        for ab in self.dados.get("abates") or []:
            if ab.get("sexo") == 1 and isinstance(ab.get("pontos_trofeu"), (int, float)):
                antes = ab.get("medalha_nivel")
                try:
                    self.enriquecer_para_contratos(ab)
                except Exception:
                    continue
                n += ab.get("medalha_nivel") != antes
        self.dados["medalhas_femeas_revistas"] = True
        self.salvar_pendente = True
        print(f"medalhas das fêmeas refeitas pela tabela da fêmea: {n} abates mudaram")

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
    VENDEDORES = {"Ranger": "Guarda-florestal", "SportsShooter": "Atirador esportivo", "Hunter": "Caçador", "Guide": "Guia",
                  "Butcher": "Açougueiro", "Taxidermist": "Taxidermista", "DogHandler": "Adestrador de cães"}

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

    def carreira_jogo(self):
        """07/12: carreira.json do mod (Scripts\\carreira.lua, a cada 60 s numa reserva)."""
        return self.cache.json(self.caminho("carreira.json"), None)

    def dados_carreira(self):
        d = self.carreira_jogo()
        return {"pronto": isinstance(d, dict), "reservas": carreira.resumo(d), "objetivos": carreira.objetivos(d, self.nivel()),
                "lido_em": (d or {}).get("ts") if isinstance(d, dict) else None}

    def contratos_jogo(self):
        d = self.cache.json(self.caminho("contratos_jogo.json"), None)
        if not d or not self.em_reserva():
            return []
        # 07/12 20h03 (usuário: "o filtro do manejo pega só as missões do Earl, não as do jogo"): desde a manhã o mod
        # grava o arquivo só quando a lista muda (ao entrar, após abate, contrato novo); a regra antiga "mais velho que
        # 2 min = ignorar" apagava os contratos do jogo 2 min depois de cada leitura, no app inteiro. Agora vale o
        # arquivo gravado nesta visita à reserva.
        self.vigiar_entrada_reserva()
        if (d.get("ts") or 0) < getattr(self, "_reserva_entrou_em", 0) - 5:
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
            cat = carreira.contrato_info(c.get("id")) or {}      # 07/12: quanto paga de reputação (catálogo do jogo)
            saida.append({"id": "jogo:" + str(c.get("id") or len(saida)), "titulo": limpo(c.get("titulo")) or "Contrato do jogo",
                          "reputacao": cat.get("reputacao") or None, "sequencia": cat.get("sequencia") or None,
                          "dificuldade": {"Easy": "Fácil", "Medium": "Médio", "Hard": "Difícil"}.get(cat.get("dificuldade")) if cat.get("diario") else None,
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

    def ler_mochila_agora(self):
        """03/12 (usuário): a mochila é lida sozinha ao entrar na reserva e ao abrir a aba Mochila."""
        if not self.em_reserva():
            return {"ok": False}
        self._mochila_pedida = self._armas_pedidas = time.time()
        self.enviar_comando(["mochila ler", "mochila armas"])
        return {"ok": True}

    def vigiar_entrada_reserva(self):
        """Entrou numa reserva (ou trocou de reserva): lê a mochila depois de ~8 s (o jogo termina de carregar)."""
        nv = self.nivel() if self.em_reserva() else None
        if nv != getattr(self, "_reserva_vista", None):
            # o app abriu com o jogo já na reserva: o que o mod gravou antes do app abrir ainda vale (entrou_em = 0)
            self._reserva_entrou_em = time.time() if hasattr(self, "_reserva_vista") else 0
            self._reserva_vista = nv
            self._mochila_entrada_em = time.time() + 8 if nv and "Hub" not in nv else None
            self._mochila_entrada_vez = 0
        quando = getattr(self, "_mochila_entrada_em", None)
        if quando and time.time() >= quando:
            # 26/12: o mod não lê a mochila nos primeiros ~90 s da reserva (jogo carregando) e o pedido se perdia: a aba
            # Mochila dizia "atualizada há 9 min" logo depois de entrar. Pede de novo a cada 20 s até a leitura desta
            # entrada chegar (no máximo 5 min).
            entrou = getattr(self, "_reserva_entrou_em", 0)
            lida = self.cache.json(self.caminho("mochila.json"), None) or {}
            if entrou and (lida.get("ts") or 0) >= entrou:
                self._mochila_entrada_em = None
            elif getattr(self, "_mochila_entrada_vez", 0) and entrou:
                self._mochila_pedida = time.time()          # de novo: só a mochila (as armas já foram lidas no 1º pedido)
                self.enviar_comando(["mochila ler"])
                self._mochila_entrada_em = time.time() + 20 if time.time() - entrou < 300 else None
            else:
                self.ler_mochila_agora()
                self._mochila_entrada_vez = 1
                self._mochila_entrada_em = time.time() + 20 if entrou and time.time() - entrou < 300 else None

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
            ("diamante", "Platina", "Um troféu de platina", 1 if any((a.get("medalha_nivel") or 0) >= 4 for a in ab) else 0, 1),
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
            for c in missoes.caes_do_abate(a):
                if c.get("nome"):
                    com_cao.setdefault(c["nome"], []).append(a)
        cao_atual = (self.estado or {}).get("cao") or {}
        comprados = {b.get("id") for b in (self.equipamento() or {}).get("comprados") or []}
        vistos_c = set()
        foto_cao = self.foto_cao_jogo
        for c in dados.get("caes", []):
            nome = c.get("nome")
            if nome in vistos_c:
                continue                                   # variações de pelagem da mesma raça
            vistos_c.add(nome)
            c = dict(c, imagem=foto_cao(c))
            seu = c.get("id") in comprados or (cao_atual.get("raca") and cao_atual.get("raca") == c.get("raca"))
            lst = [a for a in ab if any(x.get("raca") == c["raca"] for x in missoes.caes_do_abate(a))] if c.get("raca") else []
            tipo = voz_cao.tipo_do_cao(c.get("raca"))
            caes.append({"nome": nome, "raca": c.get("raca"), "imagem": c.get("imagem"), "seu": bool(seu),
                         "funcao": voz_cao.FUNCAO.get(tipo), "especial": self.CAO_COMANDOS.get(voz_cao.TIPOS[tipo]["acao"]) if tipo else None,
                         "voz": voz_cao.TIPOS[tipo]["frases"][:3] if tipo else [],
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
        med = {1: "Bronze", 2: "Prata", 3: "Ouro", 4: "Platina"}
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
        out = {str(a.get("id")): a for a in arq["lista"] if isinstance(a, dict)}
        # 08/12: o sangramento do ferimento. O mod manda logo depois do tiro; para tiro antigo (antes de o mod ler
        # isso) vale o que está no save do jogo (gravado a cada 5 min).
        do_save = populacao.FERIDOS_SAVE.get(self.nivel() or "") or {}
        for k, a in out.items():
            if a.get("sangue") is None and k.isdigit() and int(k) in do_save:
                f = do_save[int(k)]
                if f.get("tiros") == a.get("tiros"):
                    out[k] = dict(a, sangue=f["sangue"], na_hora=f["na_hora"])
        return out

    @staticmethod
    def prognostico_ferido(sangue, na_hora=False):
        """08/12 (pedido: gravidade do ferimento): o bicho morre desse ferimento? Pela soma do sangramento que o jogo
        guarda em cada tiro (ver populacao.SANGUE_MORRE; medido nos 404 abates do usuário). None sem o dado."""
        if not isinstance(sangue, (int, float)):
            return None
        seg = populacao.segundos_ate_morrer(sangue, na_hora)
        if seg is None:
            falta = populacao.SANGUE_MORRE - sangue
            pct = round(100 * sangue / populacao.SANGUE_MORRE)
            texto = (f"Não morre deste ferimento: sangramento em {pct}% do que mata. "
                     + ("Falta pouco: outro acerto parecido derruba." if falta <= 40 else "Precisa de outro tiro, em órgão vital."))
            return {"morre": False, "sangue": int(sangue), "pct": pct, "texto": texto}
        if seg <= 5:
            texto = "Ferimento mortal: cai em poucos segundos."
        else:
            texto = f"Ferimento mortal: sangra até morrer em cerca de {seg} s. Se ainda está vivo depois de 1 minuto, levou pouco sangramento."
        return {"morre": True, "sangue": int(sangue), "segundos": seg, "pct": 100, "texto": texto}

    def feridos_vivos(self):
        """07/12 22h41 (usuário: "não tô vendo animal ferido no mapa"): os bichos que levaram tiro seu e continuam vivos,
        com a posição de agora. alvejados.json só traz o id e onde você estava ao atirar; a posição vem da leitura da
        reserva (o que o jogo mostra perto + a simulação). Morto (abatido, carcaça no mapa ou sumido da simulação) fica
        de fora."""
        alv = self.alvejados()
        if not alv or not self.em_reserva():
            return []
        abatidos = {str(a.get("id")) for a in self.dados.get("abates") or []}
        try:
            mortos = {str(x.get("id")) for x in (self.cache.json(self.caminho("mortos.json"), None) or {}).get("mortos") or []
                      if isinstance(x, dict)}
        except Exception:
            mortos = set()
        vivos = {str(a.get("id")): a for a in painel._vivos_tocaia(self)}
        out = []
        for k, a in alv.items():
            if k in abatidos or k in mortos or a.get("morto") or a.get("vivo") is False:
                continue
            v = vivos.get(k)
            if not v or not isinstance(v.get("x"), (int, float)):
                continue
            sit = self.situacao_alvejado(a, abatidos)
            out.append({"id": k, "especie": v.get("especie"), "especie_nome": nome_especie(v.get("especie")) if v.get("especie") else None,
                        "x": v["x"], "y": v["y"], "tiros": sit["tiros"], "orgaos": sit["orgaos"], "vital": sit["vital"],
                        "prognostico": sit.get("prognostico")})
        return out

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
        return {"estado": estado, "tiros": int(a.get("tiros") or 0), "orgaos": orgaos[:5], "vital": vital,
                "prognostico": Companion.prognostico_ferido(a.get("sangue"), bool(a.get("na_hora")))}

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
                self.sessao = {"inicio": agora, "visto": agora, "cred_ini": cred, "cred": cred, "reserva": self.nivel(),
                               "abates_ini": len(self.dados["abates"]), "pagas_ini": sum(1 for m in self.dados["missoes"] if m["status"] == "paga"),
                               "marcados_ini": len(self.dados.get("avistamentos") or []),
                               "alv_ini": {k: int(v.get("tiros") or 0) for k, v in self.alvejados().items()}}
            else:
                if isinstance(cred, (int, float)) and isinstance(se.get("cred"), (int, float)) and cred != se["cred"]:
                    dif = cred - se["cred"]
                    se["ganhos" if dif > 0 else "gastos"] = se.get("ganhos" if dif > 0 else "gastos", 0) + abs(dif)
                se["visto"], se["cred"] = agora, cred if cred is not None else se.get("cred")
            try:
                self.contar_disparos(self.sessao)
            except Exception as e:
                print("contar disparos:", repr(e))
        elif se and agora - se["visto"] > 600:       # 10 min sem jogo: a sessão acabou
            self._fechar_sessao()
        # 04/12: a sessão aberta fica guardada (a cada 1 min): se o app fechar ou reiniciar no meio, ela continua
        se = getattr(self, "sessao", None)
        if se and agora - se.get("_guardada", 0) > 60:
            se["_guardada"] = agora
            self.dados["sessao_aberta"] = se
            self.salvar_depois = True

    def _fechar_sessao(self):
        se = getattr(self, "sessao", None)
        if se:
            r = self.resumo_sessao()
            if r and r.get("minutos", 0) >= 5:
                try:
                    self.fechar_sessao_progresso(r, se)        # 09/12: nota de ética e diário da caçada
                except Exception as e:
                    print("diário da caçada:", e)
                self.dados.setdefault("sessoes", []).append(dict(r, fim=se["visto"]))
                del self.dados["sessoes"][:-20]
        self.sessao = None
        if self.dados.pop("sessao_aberta", None) is not None or se:
            self.salvar_pendente = True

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

    # 13/12 (lista da caçada, item 5): o jogo só guarda tiro que pega no bicho. As balas gastas o app conta pela
    # munição de cada arma da mochila (pente + câmara + reserva, lida pelo mod a cada ~15 s): quando o total cai,
    # foram tiros. Recarregar não muda o total; comprar ou encher a reserva aumenta (ignorado). Queda grande de uma
    # vez (trocar de munição, tirar a arma) não conta.
    def contar_disparos(self, se):
        eq = self.equipamento()
        ts = eq.get("ts")
        if not ts or ts == getattr(self, "_disp_ts", None):
            return
        tot = {}
        for r in eq.get("municao") or []:
            if isinstance(r, dict) and r.get("arma") and r.get("Spare") is not None:
                k = re.sub(r"_C$", "", str(r["arma"]))
                tot[k] = tot.get(k, 0) + int(r.get("Amount") or 0) + int(r.get("Chamber") or 0) + int(r.get("Spare") or 0)
        ant = getattr(self, "_disp_ant", None)
        self._disp_ts, self._disp_ant = ts, tot
        if not ant:
            return
        geral = self.dados.setdefault("disparos", {})
        for k, n in tot.items():
            gasto = ant.get(k, n) - n
            if 0 < gasto <= 12:
                se.setdefault("disparos", {})[k] = se.get("disparos", {}).get(k, 0) + gasto
                g = geral.setdefault(k, {"n": 0, "desde": time.time()})
                g["n"] += gasto
                self.salvar_pendente = True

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
        disparos = sum((se.get("disparos") or {}).values())
        return {"acertos": acertos, "disparos": disparos or None,
                "pontaria": round(100 * min(acertos, disparos) / disparos) if disparos else None,
                "um_tiro": sum(1 for a in abs_ if (a.get("tiros") or 1) == 1),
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
        zs = self.zonas_ro()                # só leitura: sem copiar as 1.766 zonas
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

    # fora da pasta do app, que fica no OneDrive de quem a pôs em Documentos (cada print tem 1 a 3 MB)
    PASTA_PRINTS = os.path.join(os.environ.get("LOCALAPPDATA") or BASE_DIR, "HS3Companion", "prints")

    def limpar_prints_antigos(self):
        """Os prints das versões 0.1.565 e 0.1.566 ficavam na pasta do app (no OneDrive): saem de lá. Só os arquivos que
        o app criou; a pasta só é apagada se ficar vazia."""
        velha = os.path.join(BASE_DIR, "prints")
        try:
            for f in os.listdir(velha):
                if f.startswith("jogo_") and f.endswith(".jpg"):
                    os.remove(os.path.join(velha, f))
            os.rmdir(velha)
        except OSError:
            pass

    def print_jogo(self):
        """Print da tela do PC como ela está, com o que o app desenha dentro do jogo (o F9 esconde o HUD, onde o painel e
        os cards moram). Só com o jogo na frente; guarda as 12 mais novas, fora do álbum de troféus."""
        if os.name != "nt" or not voz_cao.jogo_na_frente():
            return {"ok": False, "erro": "O jogo precisa estar na frente."}
        try:
            from PIL import ImageGrab
            os.makedirs(self.PASTA_PRINTS, exist_ok=True)
            nome = time.strftime("jogo_%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}.jpg"
            ImageGrab.grab(all_screens=False).convert("RGB").save(os.path.join(self.PASTA_PRINTS, nome), quality=90)
            for velho in sorted(f for f in os.listdir(self.PASTA_PRINTS) if f.startswith("jogo_") and f.endswith(".jpg"))[:-12]:
                os.remove(os.path.join(self.PASTA_PRINTS, velho))
            return {"ok": True, "arquivo": os.path.join(self.PASTA_PRINTS, nome)}
        except Exception as e:
            return {"ok": False, "erro": repr(e)[:160]}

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

    def avaliar_evento(self, evento, reserva=None):
        """Missões com um evento vindo de fora do mod (ex.: taxidermia vista no save, censo_app)."""
        return avaliar_missoes(self.dados, evento, reserva)

    def vigiar_mochila_missao(self):
        """06/12: a mochila montada para uma missão voltava sozinha ao fim dela. 07/12 (usuário): saiu; a mochila só
        muda pelo que você confirma. Só limpa o que ficou guardado da versão anterior."""
        if self.dados.pop("mochila_missao", None) is not None:
            self.salvar_pendente = True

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
            self.avisar(f"Hora de sair para a espreita de {e.get('especie_nome') or 'animais'}"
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
    CAO_COMANDOS = {"Callback": "Vem", "Heel": "Junto", "Stay": "Fica", "Retrieve": "Traz", "Trail": "Rastrear", "Treat": "Carinho",
                    # 09/12 (Advanced Dogs): comando especial de cada tipo de cão (Companions/Types/AS_*Commands)
                    "Follow": "Examinar", "Baying": "Acuar", "Search": "Procurar e apontar", "Beagle": "Perseguir"}

    # O jogo só aceita comando com o cão a até ~70 m de você (o usuário mediu em 02/12). "Ir até o ponto" vale
    # de qualquer distância: com o cão longe, o app primeiro o chama para perto e aplica o comando quando ele chega.
    CAO_ALCANCE_M, CAO_PERTO_M, CAO_ESPERA_S = 70, 25, 90

    def cao_alcance_m(self):
        """10/12 11h44 (usuário: "ele deve vir sozinho, sem a dinâmica do mod de teleportar"): os ~70 m que o usuário mediu
        em 02/12 são o OperationalRange do jogo (80 m). Com "Cães com alcance maior" ligado o mod põe 200 m: o app manda o
        comando direto até lá (150 m desde 12h07; teste com 300 m em 11h57), sem chamar para perto nem teleportar."""
        return 145 if self.cfg.get("cao_alcance_maior") is True else self.CAO_ALCANCE_M

    def dist_cao(self):
        """Distância até o cão mais longe (09/12: até 3 cães; o jogo ignora comando de quem está a mais de ~70 m)."""
        p = (self.estado or {}).get("pos") or {}
        caes = self.caes_em_campo() or [(self.estado or {}).get("cao") or {}]
        ds = [math.hypot(c["x"] - p["x"], c["y"] - p["y"]) / 100 for c in caes
              if isinstance(c, dict) and all(isinstance(v.get(k), (int, float)) for v in (c, p) for k in ("x", "y"))]
        return max(ds) if ds else None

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
    CAO_NOMES_PROVAVEIS = {"Follow": "Examinar", "Bay": "Acuar", "Baying": "Acuar", "Point": "Amarrar (apontar a caça)",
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
        conhecidos = set(self.CAO_COMANDOS) | {"GotoLocation", "GoToLocation"}
        return [{"k": n, "nome": self.CAO_NOMES_PROVAVEIS.get(n) or re.sub(r"(?<!^)([A-Z])", r" \1", n)}
                for n in self.comandos_cao_jogo() if n not in conhecidos]

    # 09/12 (Advanced Dogs; sonda_caes1): até 3 cães em campo (estado["caes"]), ferimento de cada um e energia.
    # O jogo agora recusa comando de cão sem energia (DoesCompanionHaveEnergyForCommand); a energia volta em ~10 min
    # (CompanionSettings.StaminaRecoveryTime = 600 s). O limite exato por comando não é exposto: o app avisa abaixo de 15%.
    CAO_LADO_FERIDO = {1: "pata esquerda", 2: "pata direita"}
    CAO_ENERGIA_BAIXA = 0.15

    def caes_em_campo(self):
        st = self.estado or {}
        lst = [c for c in (st.get("caes") or []) if isinstance(c, dict)]
        return lst or ([st["cao"]] if isinstance(st.get("cao"), dict) else [])

    # 22/12 20h46: trocar a munição pelo app não tira a bala que já estava na arma. O tiro seguinte saiu com a antiga em 4
    # trocas (22/11, 30/11, 07/12 e 22/12), e a missão recusava o abate de quem tinha escolhido a munição certa.
    MUNICAO_ANTIGA_S = 1800

    @staticmethod
    def _nome_arma(id_):
        return re.sub(r"^(ID_|DA_)|_Store(Item|Asset)$", "", str(id_ or ""))

    def municao_trocada(self, ev):
        """O app trocou a munição de uma arma: guarda a escolha até o próximo tiro com ela."""
        item = next((c for c in self.catalogo() if isinstance(c, dict) and c.get("id") == ev.get("municao")), None) or {}
        cal = (item.get("compat") or [None])[0]
        if cal:
            self.__dict__.setdefault("_mun_trocada", {})[self._nome_arma(ev.get("arma"))] = {
                "id": ev.get("municao"), "calibre": cal, "ts": ev.get("ts") or time.time()}

    def municao_do_abate(self, ab, ts=None):
        """A bala que matou não é a que o app pôs na arma há pouco: anota a escolhida (a história aceita as duas)."""
        t = (self.__dict__.get("_mun_trocada") or {}).get(self._nome_arma(ab.get("arma")))
        cal = ab.get("calibre")
        if not t or not cal or cal == "None" or cal == t["calibre"] or not 0 <= (ts or time.time()) - t["ts"] <= self.MUNICAO_ANTIGA_S:
            return
        ab["municao_escolhida"] = {"id": t["id"], "calibre": t["calibre"]}
        print(f"munição: a arma {self._nome_arma(ab.get('arma'))} atirou {cal}, mas a escolhida há {int((ts or time.time()) - t['ts'])} s era {t['calibre']}")

    CAO_TRABALHOU_S = 600

    def caes_no_abate(self):
        """{"cao": o que trabalhou por último (acuou, buscou, rastreou...), "caes": todos os que estavam em campo}."""
        caes = [c for c in self.caes_em_campo() if c.get("nome")]
        if not caes:
            return {}
        trab, agora = self.__dict__.get("_cao_trabalhou") or {}, time.time()
        quando = {c["nome"]: trab.get(c["nome"], 0) for c in caes}
        caes.sort(key=lambda c: -quando[c["nome"]] if agora - quando[c["nome"]] < self.CAO_TRABALHOU_S else 0)
        lst = [{"nome": c["nome"], "raca": c.get("raca")} for c in caes]
        return {"cao": lst[0], "caes": lst}

    def recontar_com_cao(self):
        """Uma vez ao abrir (22/12): até a v0.1.539 o abate guardava só o primeiro cão em campo. Contrato "com o cão"
        aceito: vale o abate de antes desta versão se a ficha mostra que um cão daquele tipo entrou em ação na hora
        anterior ao tiro. A área da ameaça não entra na conta: ela pode ter mudado de lugar depois do abate."""
        if getattr(self, "_recontou_cao", False) or not self.em_reserva():
            return
        self._recontou_cao = True
        fichas = self.dados.get("caes_ficha") or {}
        for m in self.dados.get("missoes") or []:
            tipo = (m.get("cond") or {}).get("cao_tipo")
            if (not tipo or m.get("status") != "ativa" or m.get("tipo") != "combo" or m.get("etapas")
                    or (m.get("reserva") and m["reserva"] != self.reserva())):
                continue
            sem_area = {k: v for k, v in m.items() if k != "ameaca"}
            for ab in self.dados.get("abates") or []:
                ts = ab.get("ts") or 0
                chave = f"abate_confirmado:{ab.get('id')}"
                if (ts < (m.get("aceita_em") or m["criada"]) or "caes" in ab or chave in m["contados"]
                        or extras.nome_mapa(ab.get("reserva")) != self.reserva()):
                    continue
                junto = [{"nome": n, "raca": f.get("raca")} for n, f in fichas.items()
                         if voz_cao.tipo_do_cao(f.get("raca")) == tipo and 0 <= ts - (f.get("desde") or 0) <= 3600]
                if not junto:
                    continue
                novo = dict(ab, caes=junto + missoes.caes_do_abate(ab), cao=junto[0])
                if not missoes.conta(sem_area, dict(novo, tipo="abate_confirmado"), dentro, arma_tipo_de):
                    continue
                ab.update({"caes": novo["caes"], "cao": novo["cao"]})
                m["contados"].append(chave)
                m["progresso"] = len(m["contados"])
                self.salvar_pendente, self._snap = True, None
                print(f"contrato {m['id']}: abate {ab.get('id')} recuperado (cão {junto[0]['nome']})")
                if m["progresso"] >= m["meta"]:
                    m.update({"status": "concluida", "concluida_em": time.time()})
                    break

    def vigiar_caes(self):
        """Avisa (só texto) quando um cão se machuca."""
        antes = getattr(self, "_caes_feridos", None)
        agora_ = {}
        for c in self.caes_em_campo():
            k = c.get("id") or c.get("nome") or "cão"
            f = c.get("ferido") or 0
            agora_[k] = f
            if f and antes is not None and not antes.get(k):
                self.avisar(f"{c.get('nome') or 'Seu cão'} se machucou ({self.CAO_LADO_FERIDO.get(f, 'ferido')}).",
                            titulo="Cão ferido", icone="trilha")
        self._caes_feridos = agora_

    def cao_especiais(self):
        """Botões do comando especial de cada tipo de cão em campo (sem repetir)."""
        saida, vistos = [], set()
        for c in self.caes_em_campo():
            tipo = voz_cao.tipo_do_cao(c.get("raca"))
            if not tipo or tipo in vistos:
                continue
            vistos.add(tipo)
            k = voz_cao.TIPOS[tipo]["acao"]
            saida.append({"k": k, "nome": self.CAO_COMANDOS.get(k, k), "tipo": voz_cao.TIPOS[tipo]["nome"]})
        return saida

    def cao_especial(self):
        """Botão do comando especial do tipo do cão em campo (09/12): Labrador busca, Coonhound/Foxhound acuar,
        Bávaro rastrear sangue, Braco procurar e apontar, Beagle tocar a caça."""
        tipo = voz_cao.tipo_do_cao(((self.estado or {}).get("cao") or {}).get("raca"))
        if not tipo:
            return None
        k = voz_cao.TIPOS[tipo]["acao"]
        return {"k": k, "nome": self.CAO_COMANDOS.get(k, k), "tipo": voz_cao.TIPOS[tipo]["nome"]}

    def comando_cao(self, corpo):
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        if not ((self.estado or {}).get("cao")):
            return {"ok": False, "erro": "Seu cão não está em campo."}
        acao = str(corpo.get("acao") or "")
        self._cao_pend = None                     # comando novo substitui o que estava esperando
        if acao in self.CAO_COMANDOS:
            d = self.dist_cao()
            if d is not None and d > self.cao_alcance_m():
                if not self.chamar_cao_perto():
                    return {"ok": False, "erro": "O jogo não está respondendo."}
                self._cao_pend = {"acao": acao, "ts": time.time(), "d0": d}
                return {"ok": True, "aviso": f"{self.CAO_COMANDOS[acao]}: o cão está a {d:.0f} m (o jogo só aceita até {self.cao_alcance_m():.0f} m). Chamei ele para perto; o comando vai quando ele chegar."}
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
        cansados = [c for c in self.caes_em_campo()
                    if isinstance(c.get("energia"), (int, float)) and c["energia"] < self.CAO_ENERGIA_BAIXA]
        if cansados:
            nomes = ", ".join(f"{c.get('nome') or 'seu cão'} ({round(c['energia'] * 100)}%)" for c in cansados)
            return {"ok": True, "aviso": f"Cão cansado: {nomes}. O jogo pode recusar o comando; a energia volta em até 10 min."}
        return {"ok": True}

    CARRO_RAIO_M = 60
    CARRO_SEDE_M = 400       # até aqui da sede o mod espera uns segundos pelo carro que o jogo cria lá (28/12)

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

    def sede_perto(self, pos):
        """(nome, metros) da sede de caça mais perto, ou None. É perto dela que o jogo cria o carro a cada entrada na reserva."""
        melhor = None
        for p in self.pois():
            if p.get("categoria") == "sede" and "x" in p:
                d = math.hypot(p["x"] - pos["x"], p["y"] - pos["y"]) / 100
                if melhor is None or d < melhor[1]:
                    melhor = (p.get("nome") or "Sede de caça", d)
        return melhor

    def _carro_resposta(self, m):
        if m in ("tem", "nao_tem"):              # resposta à pergunta da passagem pela sede (não é um pedido de F8)
            self._carro_tem = (m == "tem", time.time())
            return
        if m in ("veio", "pedido"):              # "pedido": não deu para conferir onde ele ficou
            self.aviso_tecla = {"ts": time.time(), "texto": "O carro está perto de você." if m == "veio" else "Carro pedido ao jogo."}
        elif m == "procurando":                  # 28/12: perto da sede o jogo cria o carro em alguns segundos
            self.carro_nao_veio("procurando o seu carro perto da sede. Espere uns 10 segundos.",
                                "Procurando o seu carro", [("Espere", "uns 10 segundos"), ("Não precisa", "apertar de novo")], "Buscando o carro")
        elif m == "sem_carro":
            # 28/12 (medido no jogo): a cada entrada na reserva o jogo cria o último carro na vaga da sede de caça, e só
            # quando o jogador chega perto dela. Longe da sede a lista fica vazia o tempo que for.
            sede = getattr(self, "_carro_sede", None)
            if sede and sede[1] <= self.CARRO_SEDE_M:
                self.carro_nao_veio("o jogo não tem carro seu nesta reserva. Pegue um na garagem; depois o F8 traz.",
                                    "Pegue o carro na garagem primeiro", [("Por quê", "o jogo não tem carro seu nesta reserva"), ("Depois", "o F8 traz ele até você")])
            else:
                longe = [(sede[0], "a " + (f"{sede[1] / 1000:.1f} km".replace(".", ",") if sede[1] >= 1000 else f"{sede[1]:.0f} m"))] if sede else []
                self.carro_nao_veio("o jogo só cria o seu carro quando você chega perto da sede de caça. Passe por lá uma vez (ou pegue um na garagem); depois o F8 traz.",
                                    "Passe pela sede de caça primeiro", [("Por quê", "o jogo só cria o carro perto da sede")] + longe + [("Depois", "o F8 traz ele até você")])
        else:
            self.carro_nao_veio("o jogo não trouxe desta vez. Tente de outro lugar, mais plano.", "O jogo não trouxe desta vez", [("Tente", "de outro lugar, mais plano")])

    def carro_nao_veio(self, texto, titulo, linhas, titulo_card="O carro não veio"):
        """O motivo no app e num card dentro do jogo, pelo mesmo caminho do card de abate."""
        self.aviso_tecla = {"ts": time.time(), "texto": "Carro: " + texto[0].lower() + texto[1:]}
        try:
            self.desenhar_abate(None, None, {"categoria": "abate", "tipo": "abate", "icone": "trilha", "cor": (150, 110, 60), "titulo": titulo_card,
                                             "especie_nome": titulo, "silhueta": (None, None), "linhas": linhas})
        except Exception as e:
            print("card do carro:", e)

    def carro_aqui(self):
        """Pede o carro a ~10 m, do lado direito de onde você olha: o F8 do jogo e o botão "Trazer o carro" do mapa (26/12).
        Regra de 02/12: só perto de um ponto de viagem (agente, acampamento, torre ou barraca do app)."""
        pos = (self.estado or {}).get("pos") or {}
        if not pos or not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        perto = self.ponto_viagem_perto(pos)
        if not perto or perto[1] > self.CARRO_RAIO_M:
            onde = f"{perto[0]} a {perto[1]:.0f} m" if perto else "nenhum descoberto nesta reserva"
            return {"ok": False, "onde": onde,
                    "erro": f"O carro só vem até {self.CARRO_RAIO_M} m de um agente, acampamento, torre ou barraca. Mais perto: {onde}."}
        yaw = math.radians(((self.estado or {}).get("yaw") or 0) + 90)
        x, y = pos["x"] + math.cos(yaw) * 1000, pos["y"] + math.sin(yaw) * 1000
        self._carro_sede = self.sede_perto(pos)
        espera = " espera" if self._carro_sede and self._carro_sede[1] <= self.CARRO_SEDE_M else ""
        if not self.enviar_comando([f"carro {x:.0f} {y:.0f}{espera}"]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True}

    def trazer_carro(self, corpo):
        """Traz o último carro usado para ~12 m de um ponto (acampamento), do lado de onde você vem."""
        if corpo.get("aqui"):
            return self.carro_aqui()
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

    def altura_conhecida(self, x, y):
        """03/12: altura de um ponto de viagem que o app já sabe (ponto do mapa ou barraca a até 30 m; senão a média
        das alturas anotadas naquele quadrado de 50 m). Sem ela o mod mede o chão no destino, e isso falha quando o
        destino está longe (terreno ainda não carregado): a viagem era cancelada."""
        perto = []
        for q in list(self.pois() or []) + self._barracas_exatas():
            try:
                if isinstance(q.get("z"), (int, float)) and q["z"] != 0:
                    d = math.hypot(q["x"] - x, q["y"] - y)
                    if d <= 3000:
                        perto.append((d, q["z"]))
            except (KeyError, TypeError):
                continue
        if perto:
            return min(perto)[1]
        # 07/12 01h07 (usuário: "o teleporte me largou no céu e vou desmaiar"): a grade de alturas (quadrados de 50 m,
        # com alturas de bichos, aves voando incluídas) NÃO serve para teleporte: um ponto só no quadrado, de uma ave
        # no ar ou de um morro ao lado, largava o caçador dezenas de metros acima do chão. Sem ponto exato: em etapas,
        # e o mod mede o chão de perto.
        return None

    PASSO_ETAPA = 30000          # 300 m (07/12 12h17; antes 500): perto assim o terreno já carregou e o mod mede o chão

    def _barracas_exatas(self):
        """07/12 23h35: barracas como ponto de altura conhecida SÓ pela chegada exata (onde você ficou de pé). A altura
        antiga (de onde você montou, 10 m dela) não serve para chegar do lado da barraca: era o que fazia cair do céu."""
        out = []
        for b in self.barracas() or []:
            ch = b.get("chegada")
            if isinstance(ch, dict) and ch.get("z"):
                out.append({"x": ch["x"], "y": ch["y"], "z": ch["z"], "nome": b.get("nome")})
        return out

    def ancora_viagem(self, x, y, max_m=3000):
        """(distância, ponto com altura) mais perto de (x, y): ponto do mapa ou barraca, a até max_m metros."""
        melhor = None
        for q in list(self.pois() or []) + self._barracas_exatas():
            try:
                z = q.get("z")
                if isinstance(z, (int, float)) and z != 0:
                    d = math.hypot(q["x"] - x, q["y"] - y)
                    if d <= max_m * 100 and (melhor is None or d < melhor[0]):
                        melhor = (d, {"x": float(q["x"]), "y": float(q["y"]), "z": float(z)})
            except (KeyError, TypeError, ValueError):
                continue
        return melhor

    def ponto_seco(self, x, y):
        """07/12 23h55: (x, y) fora da água: o próprio ponto, ou o seco mais perto dele (até 400 m)."""
        try:
            q = rotas.seco_mais_perto(self.nivel(), x, y)
        except Exception:
            q = None
        return q or (x, y)

    def fora_da_agua(self, x, y, z):
        """14/12 18h30 (conferência: uma viagem com altura conhecida parou dentro da lagoa, 20 m "antes" do ponto, e o
        jogo mandou o caçador para a cabana): a checagem de água só valia para ponto SEM altura. Agora vale sempre: ponto
        dentro da água vira o seco mais perto; a altura antiga só serve se o ponto andou menos de 100 m."""
        try:
            if rotas.seco(self.nivel(), x, y, folga=0):
                return x, y, z
        except Exception:
            return x, y, z
        sx, sy = self.ponto_seco(x, y)
        if (sx, sy) == (x, y):
            return x, y, z
        if z is not None and math.hypot(sx - x, sy - y) > 10000:
            z = self.altura_conhecida(sx, sy)
        print(time.strftime("%H:%M:%S"), f"teleporte: ponto {x:.0f}, {y:.0f} fica na água; usei o seco mais perto ({sx:.0f}, {sy:.0f})")
        return sx, sy, z

    def _proximo_salto(self, pt, em, dest, passo):
        """07/12 23h55 (usuário: "os testes que está fazendo está teleportando pra lagoa"): o próximo ponto da viagem
        em etapas. Antes era linha reta e o salto parava dentro do lago (o jogo devolve você para onde estava). Agora
        segue uma rota de pontos secos (rotas.rota_saltos), que contorna lago largo; sem rota, linha reta com o ponto
        puxado para o seco mais perto."""
        if pt.get("rota_para") != dest:
            try:
                rota = rotas.rota_saltos(self.nivel(), em, dest, passo=self.PASSO_ETAPA, evitar=pt.get("falhas") or ())
            except Exception:
                rota = None
            pt["rota"], pt["rota_para"] = rota, dest
        rota = pt.get("rota")
        while rota and rota[0] != dest and math.hypot(rota[0][0] - em[0], rota[0][1] - em[1]) <= 6000:
            rota.pop(0)                     # ponto já alcançado
        if rota:
            q = rota[0]
            d = math.hypot(q[0] - em[0], q[1] - em[1]) or 1.0
            if d <= passo + 100:
                return q
            m = (em[0] + (q[0] - em[0]) / d * passo, em[1] + (q[1] - em[1]) / d * passo)     # salto menor (nova tentativa)
            return m if rotas.seco(self.nivel(), m[0], m[1]) else q
        resta = math.hypot(dest[0] - em[0], dest[1] - em[1]) or 1.0
        k = min(resta, passo) / resta
        return self.ponto_seco(em[0] + (dest[0] - em[0]) * k, em[1] + (dest[1] - em[1]) * k)

    def viajar(self, x, y, z=None, evitar=None, so_saltos=False):
        """Teleporte até (x, y). Devolve (ok, em_etapas).
        Com altura conhecida: direto. 07/12 (usuário: "Não tá funcionando teleporte pra essa espreita"): o ponto de
        chegada da espreita fica no meio do mato, sem altura conhecida, e longe o terreno ainda não carregou: o mod
        cancelava ("sem altura do chão no destino"). Agora vai em etapas: primeiro ao ponto com altura conhecida mais
        perto do destino (ponto do mapa ou barraca; senão parte de onde você está) e de lá em saltos de até 500 m,
        em que o terreno já carregou e o mod mede o chão. A última etapa é o próprio destino."""
        self._ponte = None
        if z is None and not so_saltos:     # so_saltos (07/12 23h35, visita às barracas): nada de altura de outro ponto
            z = self.altura_conhecida(x, y)
        self.pausa_pos_ate = time.time() + 45
        x, y, z = self.fora_da_agua(x, y, z)
        if z is not None:
            self.vigiar_queda(x, y, z)
            return bool(self.enviar_comando([f"teleport {x:.0f} {y:.0f} {z:.0f}"])), False
        x, y = self.ponto_seco(x, y)        # 07/12 23h55: sem altura conhecida, nunca dentro da água
        p = (self.estado or {}).get("pos") or {}
        base = math.hypot(p["x"] - x, p["y"] - y) if p.get("x") is not None and p.get("y") is not None else None
        if base is not None and base <= self.PASSO_ETAPA:
            self.vigiar_queda(x, y, None, sempre=True)
            return bool(self.enviar_comando([f"teleport {x:.0f} {y:.0f}"])), False     # perto: o mod mede o chão
        anc = None if so_saltos else self.ancora_viagem(x, y)
        if anc and isinstance(evitar, dict) and math.hypot(anc[1]["x"] - evitar["x"], anc[1]["y"] - evitar["y"]) < espreita.ZONA_LONGE_M * 100:
            anc = None                      # 07/12: ponto do mapa perto da zona da espreita espanta o bando
        agora = time.time()
        if anc and (base is None or anc[0] < base):
            d, a = anc
            n = d or 1.0
            k = min(2000.0, d) / n          # 20 m antes do ponto, do lado do destino (07/12: nunca no centro de estrutura)
            ax, ay = a["x"] + (x - a["x"]) * k, a["y"] + (y - a["y"]) * k
            self.vigiar_queda(ax, ay, a["z"])
            if not self.enviar_comando([f"teleport {ax:.0f} {ay:.0f} {a['z']:.0f}"]):
                return False, False
            self._ponte = {"x": x, "y": y, "alvo": (ax, ay), "z_alvo": a["z"], "em": None, "chegou": None,
                           "enviado": agora, "ini": agora, "tent": 0, "passo": self.PASSO_ETAPA, "saltos": 1}
        elif base is not None:
            self._ponte = {"x": x, "y": y, "alvo": (p["x"], p["y"]), "z_alvo": None, "em": None, "chegou": agora - 10,
                           "enviado": agora, "ini": agora, "tent": 0, "passo": self.PASSO_ETAPA}
        else:
            return bool(self.enviar_comando([f"teleport {x:.0f} {y:.0f}"])), False
        self.aviso_teleporte = "Indo em etapas até o ponto (o terreno carrega no caminho)…"
        return True, True

    def _ao_lado(self, x, y, zona, metros=20):
        try:
            terr = painel.rotas.terreno(self.nivel(), self.mundo_cm()) if self.mundo_cm() else None
        except Exception:
            terr = None
        base = math.atan2(y - zona["y"], x - zona["x"])
        pts = [(x + math.cos(base + math.radians(g)) * metros * 100, y + math.sin(base + math.radians(g)) * metros * 100)
               for g in (0, 45, -45, 90, -90, 135, -135, 180)]
        return next((p for p in pts if not painel._na_agua(terr, {"x": p[0], "y": p[1]})), pts[0])

    def viajar_espreita(self, e):
        """07/12 22h15 (usuário, regra 1 da espreita: "mandar pro teleporte oficial (agentes, cabanas, barracas, torres)
        mais próximo"): um salto só, para o ponto de viagem rápida descoberto mais perto da zona, na altura guardada
        desse ponto (sem etapas e sem medir de longe: era o que fazia cair do céu). Barraca: 10 m ao lado dela. De lá
        você vai a pé, agachado, até o ponto de espera marcado no mapa."""
        zona = e["zona"]
        self._erro_viagem = None
        vp = painel._vento_para(self)
        of = espreita.ponto_oficial(self, zona, vp)
        if not of:
            self._erro_viagem = ("Nenhum ponto de viagem rápida descoberto perto desta zona (agente, acampamento, torre ou "
                                 "barraca). Monte uma barraca perto ou vá a pé.")
            return False, False
        x, y, z = of["x"], of["y"], of["z"]
        if of.get("barraca"):
            x -= 1000                       # 10 m ao lado da barraca, nunca em cima (07/12)
        elif of.get("categoria"):
            # 02/01/2027 (teste no Texas): no centro da Torre de observação 4 não há chão para medir, e o caçador ficou preso no piso.
            # Vale a regra de 07/12 das outras viagens: 20 m antes do lugar, do lado oposto ao da zona e fora da água
            x, y = self._ao_lado(x, y, zona)
        self._ponte = None
        agora = time.time()
        if not self.enviar_comando([f"teleport {x:.0f} {y:.0f} {z:.0f}"]):
            return False, False
        print(time.strftime("%H:%M:%S"), "espreita: teleporte para o ponto oficial", of["nome"], f"a {of['metros']} m da zona")
        self.pausa_pos_ate = agora + 45
        self._chegada_espreita = {"x": x, "y": y, "zona": zona, "ate": agora + 600}
        self.aviso_teleporte = (f"Indo para {of['nome']}, a {of['metros']} m da zona. De lá, vá agachado até o ponto de "
                                "espera marcado no mapa."
                                + (" Atenção: dali o vento leva o seu cheiro até a zona; dê a volta." if of.get("cheiro") else ""))
        self._aviso_tele_ate = agora + 25
        return True, False

    def _visada_crua(self, a, b):
        """Valor guardado da visada a→b: dict (medido), -1 (sem chão carregado) ou None (não medido)."""
        return (self.__dict__.get("_visadas") or {}).get(
            (self.nivel(), round(a["x"] / 500), round(a["y"] / 500), round(b["x"] / 500), round(b["y"] / 500)))

    def _escolher_chegada_espreita(self, pt, agora, p):
        """Com você a ~500 m do ponto da espreita: pede ao mod a visada de cada candidato até a zona e dele até ele
        mesmo (essa só confere se há chão ali), espera até 15 s e escolhe: chão > estrutura > visão. Depois o laço de
        etapas leva você até o escolhido."""
        cands, zona = pt["cands"], pt["zona"]
        pares = [(c_, c_) for c_ in cands]          # visada do ponto até ele mesmo: só confere se há chão ali
        falta = [pr for pr in pares if self._visada_crua(*pr) is None]
        if pt.get("medindo") is None:
            pt["medindo"] = agora
        if falta and agora - pt["medindo"] < 15:
            if not getattr(self, "_relevo_pend", None):
                self.pedir_visada(falta)
            return

        def nota(c_):
            chao = c_.get("z") is not None or isinstance(self._visada_crua(c_, c_), dict)
            return espreita.nota_chegada(c_, chao, self.visada(c_, zona)) + (-math.hypot(c_["x"] - p["x"], c_["y"] - p["y"]),)
        melhor = max(cands, key=nota)
        n = nota(melhor)
        print("espreita: chegada escolhida", {k: melhor.get(k) for k in ("x", "y", "z", "estrutura")}, n[:3])
        pt.update(escolhido=True, x=melhor["x"], y=melhor["y"], tent=0, passo=self.PASSO_ETAPA)
        self._chegada_espreita = {"x": melhor["x"], "y": melhor["y"], "zona": zona, "ate": agora + 600}
        if melhor.get("z") is not None:     # estrutura: altura do mapa, salto direto
            self.vigiar_queda(melhor["x"], melhor["y"], melhor["z"])
            self.enviar_comando([f"teleport {melhor['x']:.0f} {melhor['y']:.0f} {melhor['z']:.0f}"])
            pt.update(alvo=(melhor["x"], melhor["y"]), em=(p["x"], p["y"]), chegou=None, enviado=agora, saltos=pt.get("saltos", 0) + 1)
            self.pausa_pos_ate = agora + 45
        else:                               # o laço de etapas segue até ele (o mod mede o chão no destino)
            pt.update(alvo=(p["x"], p["y"]), em=(p["x"], p["y"]), chegou=agora - 10, enviado=agora)
        self.aviso_teleporte = f"Ponto de chegada escolhido, a {melhor.get('dist_zona') or '?'} m da zona…"

    def avisar_chegada_espreita(self, agora):
        """07/12 (usuário): ao chegar pelo teleporte da espreita, diz se você está contra ou a favor do vento."""
        ch = getattr(self, "_chegada_espreita", None)
        if not ch or getattr(self, "_ponte", None):
            return
        if agora > ch["ate"]:
            self._chegada_espreita = None
            return
        pos = (self.estado or {}).get("pos")
        if not isinstance(pos, dict) or math.hypot(pos["x"] - ch["x"], pos["y"] - ch["y"]) > 3000 or agora < getattr(self, "pausa_pos_ate", 0) - 40:
            return
        self._chegada_espreita = None
        txt = espreita.aviso_vento_chegada(self, pos, ch["zona"])
        if txt:
            self.avisar(txt, titulo="Chegou à espreita", sub="Vento", icone="trilha", falar=True)

    def _etapa_viagem(self, agora):
        """Uma vez por ciclo, com uma viagem em etapas em andamento: chegou à etapa, espera 3 s e pede a próxima."""
        pt = self._ponte
        p = (self.estado or {}).get("pos") or {}
        if not pt or p.get("x") is None or p.get("y") is None:
            return
        # 07/12: teleporte da espreita: perto (~500 m) do ponto, mede os candidatos no jogo antes do último salto
        if pt.get("cands") and not pt.get("escolhido"):
            if pt["chegou"] is None and math.hypot(p["x"] - pt["alvo"][0], p["y"] - pt["alvo"][1]) <= 6000:
                pt["chegou"], pt["em"], pt["tent"] = agora, pt["alvo"], 0
                return
            parado = pt["chegou"] is not None and agora - pt["chegou"] >= 3
            if math.hypot(p["x"] - pt["centro"][0], p["y"] - pt["centro"][1]) <= 52000:
                # 07/12 (teste no jogo): perto do ponto, espera parar e mede; antes caía no "chegou ao destino" e a
                # viagem acabava no ponto de espera atrás da espreita, sem o último salto
                if pt["chegou"] is None:
                    pt["chegou"], pt["em"], pt["tent"] = agora, (p["x"], p["y"]), 0
                    return
                if parado:
                    return self._escolher_chegada_espreita(pt, agora, p)
                return

        def fim(msg=None, motivo=""):
            self._ponte = None
            self.aviso_teleporte = msg
            self._aviso_tele_ate = agora + 25 if msg else 0
            print(time.strftime("%H:%M:%S"), "viagem em etapas: fim", motivo, msg or "")

        def dist(q):
            return math.hypot(p["x"] - q[0], p["y"] - q[1])
        dest = (pt["x"], pt["y"])
        if dist(dest) <= 6000:
            # 07/12 17h28 (usuário: "um teleporte clicado na espreita falhou"): com você já no ponto escolhido nada se
            # mexia e a viagem acabava calada; agora diz que você já está lá
            if not pt.get("saltos"):
                return fim("Você já está no ponto de chegada.", "já no destino, sem salto")
            return fim(motivo="chegou")
        # 07/12 23h55: 300 s sem avançar (antes: 300 s no total, e a rota que contorna lago tem mais saltos)
        if agora - pt.get("avancou", pt["ini"]) > 300:
            return fim(motivo="tempo", msg="A viagem em etapas demorou demais e parou. Tente de novo ou use a viagem rápida do plano.")
        if dist(pt["alvo"]) <= 6000:
            if pt["chegou"] is None:
                pt["chegou"], pt["em"], pt["tent"], pt["avancou"] = agora, pt["alvo"], 0, agora
                return
            if agora - pt["chegou"] < 3:
                return
            em = pt["alvo"]
            nx, ny = self._proximo_salto(pt, em, dest, pt["passo"])
            if pt.get("evitar") and not pt.get("escolhido"):      # o ponto escolhido já respeita a zona
                nx, ny = espreita.ponto_seguro_viagem(pt["evitar"], em, (nx, ny))
                nx, ny = self.ponto_seco(nx, ny)
            pt.update(em=em, alvo=(nx, ny), z_alvo=None, chegou=None, enviado=agora)
            self.pausa_pos_ate = agora + 45
            if math.hypot(nx - dest[0], ny - dest[1]) < 100:
                self.vigiar_queda(nx, ny, None, sempre=True)        # última etapa: vigia a queda no destino
            self.enviar_comando([f"teleport {nx:.0f} {ny:.0f}"])
            pt["saltos"] = pt.get("saltos", 0) + 1
            return
        # ainda não chegou à etapa pedida
        if pt["em"] is not None and dist(pt["em"]) > 15000:
            # 08/12: logo depois de um salto (até 20 s) e já longe do ponto anterior: o jogo jogou você para outro
            # lugar (salto que parou na água: ele devolve você para o último chão firme). Os dois pontos ficam
            # recusados e a rota é refeita de onde você está. Fora disso, você saiu andando ou viajou: para aqui.
            if pt["z_alvo"] is None and agora - pt["enviado"] <= 20 and len(pt.get("falhas") or ()) < 12:
                pt.setdefault("falhas", []).extend(q for q in (pt["alvo"], pt["em"])
                                                   if math.hypot(q[0] - dest[0], q[1] - dest[1]) > 100)
                em = (p["x"], p["y"])
                pt["rota_para"] = None
                pt.update(em=em, alvo=em, chegou=agora - 10, enviado=agora)
                print(time.strftime("%H:%M:%S"), "viagem em etapas: o jogo devolveu você; refazendo o caminho")
                return
            return fim(motivo="você saiu de perto da etapa")   # saiu andando (ou viajou para outro lugar): para aqui
        # 08/12 00h10 (teste no jogo, indo à Barraca 1): há pontos secos que o jogo recusa (o mod mede o chão, pede a
        # viagem e você não sai do lugar; em -318000, 48000 foram 5 pedidos seguidos). Antes o app insistia no mesmo
        # ponto e desistia. Agora, 8 s sem chegar a um salto: guarda o ponto como recusado e refaz a rota a partir de
        # onde você está, sem passar a menos de 100 m dele.
        if agora - pt["enviado"] < (15 if pt["z_alvo"] is not None else 8):
            return
        pt["tent"] += 1
        if pt["tent"] > (4 if pt["z_alvo"] is not None else 6) or len(pt.get("falhas") or ()) >= 12:
            return fim(motivo="tentativas", msg="Não deu para chegar ao ponto: o jogo recusou os pontos do caminho. Use a viagem rápida do plano.")
        if pt["z_alvo"] is not None:        # primeira etapa (ponto do mapa): pede de novo
            ax, ay = pt["alvo"]
            self.enviar_comando([f"teleport {ax:.0f} {ay:.0f} {pt['z_alvo']:.0f}"])
        else:
            em = (p["x"], p["y"])
            if math.hypot(pt["alvo"][0] - dest[0], pt["alvo"][1] - dest[1]) > 100:     # o destino não dá para evitar
                pt.setdefault("falhas", []).append(pt["alvo"])
            pt["rota_para"] = None
            nx, ny = self._proximo_salto(pt, em, dest, pt["passo"])
            if not pt.get("rota"):          # sem rota (reserva sem máscara de água): salto menor, em linha reta
                pt["passo"] = max(10000, pt["passo"] / 2)
                nx, ny = self._proximo_salto(pt, em, dest, pt["passo"])
            if pt.get("evitar") and not pt.get("escolhido"):      # o ponto escolhido já respeita a zona
                nx, ny = espreita.ponto_seguro_viagem(pt["evitar"], em, (nx, ny))
                nx, ny = self.ponto_seco(nx, ny)
            pt.update(em=em, alvo=(nx, ny))
            print(time.strftime("%H:%M:%S"), f"viagem em etapas: o jogo recusou o salto; outro caminho ({len(pt.get('falhas') or ())} recusado(s))")
            self.enviar_comando([f"teleport {nx:.0f} {ny:.0f}"])
            pt["saltos"] = pt.get("saltos", 0) + 1
        pt["enviado"] = agora
        self.pausa_pos_ate = agora + 45

    def _missao_tocaia(self, mid):
        """(missão ativa de tocaia, plano em uso dela ou None)."""
        m = next((x for x in self.dados.get("missoes") or [] if x.get("id") == mid and x.get("status") == "ativa"), None)
        if not m or not m.get("tocaia"):
            return None, None
        e = getattr(self, "emboscada_ativa", None)
        return m, (e if e and e.get("missao") == mid else None)

    def teleporte_tocaia(self, corpo):
        """06/12 (usuário): "a opção de teleporte direto pro ponto da tocaia depois que eu aceitar a tarefa". Chega 10 m
        atrás do ponto de espera; se o vento virou e leva o cheiro para a zona, chega do lado de onde o vento vem."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        self._erro_viagem = None
        m, e = self._missao_tocaia(str(corpo.get("missao") or ""))
        if not m:
            # 06/12 20h37 (usuário: "a tocaia do urso não me teleportou pro ponto"; ele usou a viagem rápida do plano):
            # o plano em uso, com ou sem missão, também tem "Teleportar para o ponto"
            e = getattr(self, "emboscada_ativa", None)
            if not e or not corpo.get("tocaia_em_uso"):
                return {"ok": False, "erro": "Missão de espreita não encontrada (ou já acabou)."}
            m = {"indo": {}, "tocaia": {"especie": e.get("especie"), "zona": e.get("zona")}}
        if not e:
            t_ = m["tocaia"]
            pl_ = self.usar_tocaia(t_["especie"], t_["zona"], missao=m["id"])
            e = getattr(self, "emboscada_ativa", None) if pl_.get("ok") else None
        espera = (e or {}).get("espera") or m.get("local")
        zona = (e or {}).get("zona") or m["tocaia"].get("zona")
        if not isinstance(espera, dict) or not isinstance(zona, dict):
            return {"ok": False, "erro": "A espreita ainda não tem ponto marcado."}
        # 08/12 06h50 (usuário: "fui, deu desmaio; fui de novo, deu certo"): a missão do veterano ainda usava o caminho
        # antigo (salto 20 m ao lado de um ponto do mapa, na altura dele, e etapas até o ponto de espera: caía).
        # Regra 1 da espreita (07/12 22h15) para TODA tocaia: um salto só, para o ponto oficial mais perto, e de lá a pé.
        virou = False
        ok, etapas = self.viajar_espreita(e or {"zona": zona})
        if not ok:
            return {"ok": False, "erro": getattr(self, "_erro_viagem", None) or "O jogo não está respondendo."}
        espera_h = None
        if e and not (m.get("indo") or {}).get("chega_min"):
            mm = re.fullmatch(r"(\d+)h(\d+)", str(e.get("chegada") or ""))
            h = (self.estado or {}).get("hora")
            if mm and isinstance(h, (int, float)):
                ch = int(mm.group(1)) + int(mm.group(2)) / 60
                if (ch - h) % 24 > 0.5:
                    espera_h = round((ch - 0.25) % 24, 2)
        return {"ok": True, "virou": virou, "esperar_ate": espera_h, "chegada": (e or {}).get("chegada"), "etapas": etapas,
                "espreita": bool((e or {}).get("espreita"))}

    def esperar_tocaia(self, corpo):
        """06/12 (usuário: "Esperar até ele chegar"): passa o tempo no jogo até ~15 min antes da hora prevista. Se o
        jogo já mostra o alvo indo para a zona, não precisa: ele chega em minutos."""
        m, e = self._missao_tocaia(str(corpo.get("missao") or ""))
        if not m:
            return {"ok": False, "erro": "Missão de espreita não encontrada (ou já acabou)."}
        if (m.get("indo") or {}).get("chega_min"):
            return {"ok": False, "erro": "Ele já está indo para a zona: é só esperar no ponto."}
        mm = re.fullmatch(r"(\d+)h(\d+)", str((e or {}).get("chegada") or ""))
        if not mm:
            return {"ok": False, "erro": "Ainda não sei a hora em que ele chega."}
        return self.passar_tempo(ate=((int(mm.group(1)) + int(mm.group(2)) / 60) - 0.25) % 24)

    def ir_ate(self, corpo):
        """Viagem rápida até um ponto descoberto do mapa (acampamento, torre, agente, cabana...)."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        try:
            x, y = float(corpo["x"]), float(corpo["y"])
            z = float(corpo["z"]) if corpo.get("z") not in (None, "") else None
        except (KeyError, TypeError, ValueError):
            return {"ok": False, "erro": "Ponto inválido."}
        if not z:
            z = self.altura_conhecida(x, y)
        # 07/12 (usuário: "nunca me teleportar pro centro das estruturas, barracas, torres"): chega a 20 m do ponto, do
        # lado de onde você vem; o mod ainda procura em volta um chão livre (nada a menos de 3 m acima)
        p = (self.estado or {}).get("pos") or {}
        dx, dy = (p.get("x", x + 1) - x), (p.get("y", y) - y)
        n = math.hypot(dx, dy) or 1.0
        x, y = x + dx / n * 2000, y + dy / n * 2000
        # com a altura do ponto (o traço do chão falha quando o destino está longe e o terreno ainda não carregou);
        # sem ela, em etapas (07/12)
        ok, etapas = self.viajar(x, y, z or None)
        if not ok:
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True, "etapas": etapas}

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
        lista = [b for b in (self.dados.get("barracas") or {}).get(self.reserva() or "", []) if not b.get("falhou")]
        # 08/12 (revisão): o nome era "Barraca <quantas há + 1>"; depois de desmontar uma, a seguinte repetia o número
        # (o usuário tinha três "Barraca 12"). As repetidas (as mais novas) ganham o próximo número livre, uma vez.
        # 08/12 07h15 (usuário: "o número das barracas vai de 1 a 15; não sei por que está contando a mais"): o nome
        # é o menor número livre. As que tinham passado do limite (16 a 21) ganham, uma vez, os números vagos.
        for b in sorted(lista, key=lambda b: b.get("ts") or 0):
            m_ = re.fullmatch(r"Barraca (\d+)", str(b.get("nome") or ""))
            if m_ and int(m_.group(1)) > self.MAX_BARRACAS:
                b["nome"] = self._nome_barraca([o for o in lista if o is not b])
                self.salvar_pendente = True
        vistos = set()
        for b in sorted(lista, key=lambda b: b.get("ts") or 0):
            if b.get("nome") in vistos:
                b["nome"] = self._nome_barraca(lista)
                self.salvar_pendente = True
            vistos.add(b.get("nome"))
        return lista

    @staticmethod
    def _nome_barraca(lista):
        """Nome da próxima barraca: o menor número livre (com o limite de 15 por reserva, vai de 1 a 15)."""
        nums = {int(m.group(1)) for b in lista for m in [re.fullmatch(r"Barraca (\d+)", str(b.get("nome") or ""))] if m}
        n = 1
        while n in nums:
            n += 1
        return f"Barraca {n}"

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
            # 08/12 06h50 (usuário: "tirei e coloquei a barraca, ela sai mas não reaparece"): logo depois de um teleporte
            # o mod só cria a barraca no jogo quando a região acaba de carregar (até 1 min e meio; criar antes fecha o
            # jogo). Ele comprou de novo sem ver a primeira (pagou 5, ficou com 2). Barraca montada aqui há menos de
            # 2 min: não cobra outra.
            agora_ = time.time()
            if any(agora_ - (b.get("ts") or 0) < 120 and math.hypot(b["x"] - x, b["y"] - y) < 4000 for b in lista):
                return {"ok": False, "erro": "Você acabou de montar uma barraca aqui. Depois de um teleporte o jogo leva até "
                                             "1 min e meio para mostrar a barraca nova: espere, sem comprar de novo."}
            if self.barraca_fisica():
                yaw = math.radians((self.estado or {}).get("yaw") or 0)
                x, y = x + math.cos(yaw) * 1000, y + math.sin(yaw) * 1000
            ref = uuid.uuid4().hex[:6]
            if not self.enviar_comando([f"cobrar {self.PRECO_BARRACA} {ref}"]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
            # 07/12 23h35 (usuário: "toda barraca que eu teleporto me faz despencar do céu; guarde as posições exatas"):
            # a chegada é onde você está de pé ao montar (x, y e altura exatos); o teleporte "ir" vai direto para ela
            lista.append({"id": ref, "x": x, "y": y, "z": z, "nome": self._nome_barraca(lista), "ts": time.time(), "pendente": ref,
                          "chegada": {"x": float(p["x"]), "y": float(p["y"]), "z": float(p.get("z") or 0)}})
            try:        # 08/12 07h15: o terreno em volta (60 m) fica medido já, com você lá: é ele que confere as viagens
                self.pedir_relevo(float(p["x"]) - 3000, float(p["y"]) - 3000, float(p["x"]) + 3000, float(p["y"]) + 3000)
            except Exception as e_:
                print("relevo da barraca:", repr(e_))
            if self.barraca_fisica() and agora_ < getattr(self, "pausa_pos_ate", 0) + 45:       # teleporte do app há menos de 90 s
                self.avisar("Barraca montada. Como você acabou de se teleportar, ela aparece no jogo em até 1 minuto e meio "
                            "(o jogo ainda está carregando a região).", titulo="Barraca", icone="trilha", card=False)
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
        elif acao == "registrar_chegadas":
            # 07/12 23h35 (usuário: "visite elas e registre a posição de cada uma"): vai a cada barraca sem chegada
            # registrada em saltos curtos (o jogo mede o chão de perto em cada um: sem queda) e guarda onde você ficou de pé
            fila = [b["id"] for b in lista if not b.get("pendente") and (corpo.get("todas") or not (b.get("chegada") or {}).get("z"))]
            if not fila:
                return {"ok": True, "fila": 0, "barracas": self.barracas()}
            self._visita_barracas = {"fila": fila, "atual": None, "feitas": 0, "total": len(fila), "reserva": reserva}
            return {"ok": True, "fila": len(fila), "barracas": self.barracas()}
        elif acao == "parar_registro":
            self._visita_barracas = None
            self._ponte = None
        elif acao == "ir":
            b = next((b for b in lista if b["id"] == corpo.get("id")), None)
            if not b:
                return {"ok": False, "erro": "Barraca não encontrada."}
            # 03/12 (usuário: "não está fazendo teleporte pelo celular"): sem altura, o mod media o chão no destino e,
            # longe (terreno ainda não carregado), cancelava a viagem. O ponto guardado da barraca é onde você estava de
            # pé ao montar (o carro, 8 m a leste): vai para perto dele, com a altura dele.
            z = b.get("z")
            tem_z = isinstance(z, (int, float)) and z != 0
            # 07/12 12h16 (usuário: "tá me teleportando em cima da barraca e não a 10 m dela"): a barraca 3D fica no
            # próprio ponto guardado; a chegada é 10 m a oeste dele (o carro vem 8 m a leste) e o mod mede o chão ali
            bx, by = b["x"] - 1000, b["y"]
            ch = b.get("chegada")
            if isinstance(ch, dict) and ch.get("z"):         # 07/12 23h35: chegada exata registrada (montagem ou visita)
                bx, by, z, tem_z = ch["x"], ch["y"], ch["z"], True
            else:
                # sem chegada exata: a altura guardada era de onde você estava, não do lado da barraca (caía do céu).
                # Vai em saltos curtos (o jogo mede o chão de perto) e, ao chegar, guarda a chegada exata
                self._visita_barracas = {"fila": [b["id"]], "atual": None, "feitas": 0, "total": 1, "reserva": reserva}
                self.cuidar_visita_barracas()
                salvar_json(DADOS_PATH, self.dados)
                return {"ok": True, "barracas": self.barracas()}
            alvo = f"teleport {bx:.0f} {by:.0f}" + (f" {z:.0f}" if tem_z else "")
            self.pausa_pos_ate = time.time() + 45
            self.vigiar_queda(bx, by, z if tem_z else None)
            if not self.enviar_comando([alvo]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
        else:
            return {"ok": False, "erro": "Ação inválida."}
        salvar_json(DADOS_PATH, self.dados)
        return {"ok": True, "barracas": self.barracas()}

    def cuidar_visita_barracas(self):
        """07/12 23h35: a visita às barracas (acao_barraca "registrar_chegadas"). Uma por vez: viaja SEM altura (em
        saltos de 300 m e, perto, o mod mede o chão: nunca cai do céu), espera você parado no chão perto do ponto e
        guarda essa posição como a chegada exata da barraca."""
        v = getattr(self, "_visita_barracas", None)
        if not v or not self.em_reserva():
            return
        agora = time.time()
        if v["reserva"] != self.reserva():
            self._visita_barracas = None
            return
        lista = (self.dados.get("barracas") or {}).get(v["reserva"]) or []
        p = (self.estado or {}).get("pos") or {}
        if v["atual"] is None:
            while v["fila"] and not any(b["id"] == v["fila"][0] for b in lista):
                v["fila"].pop(0)
            if not v["fila"]:
                self._visita_barracas = None
                self.aviso_teleporte = f"Pronto: chegada exata de {v['feitas']} de {v['total']} barracas registrada."
                self._aviso_tele_ate = agora + 30
                print(time.strftime("%H:%M:%S"), "barracas: visita terminou,", v["feitas"], "de", v["total"])
                salvar_json(DADOS_PATH, self.dados)
                return
            b = next(b for b in lista if b["id"] == v["fila"][0])
            # 10 m ao lado da barraca, fora da água; cada nova tentativa usa outro lado (o jogo recusa alguns pontos)
            dx, dy = ((-1000, 0), (1000, 0), (0, -1000), (0, 1000))[v.get("tent", 0) % 4]
            alvo = self.ponto_seco(b["x"] + dx, b["y"] + dy)
            v.update(atual=b["id"], alvo=alvo, desde=agora, tent=v.get("tent", 0) + 1, parado=None, sem_viagem=None)
            self.viajar(alvo[0], alvo[1], so_saltos=True)
            self.aviso_teleporte = (f"Registrando as barracas: indo até {b.get('nome') or 'a barraca'} "
                                    f"({v['feitas'] + 1} de {v['total']}). Não se mexa.")
            self._aviso_tele_ate = agora + 60
            return
        b = next((b for b in lista if b["id"] == v["atual"]), None)
        if b is None:
            v["atual"] = None
            return
        if p.get("x") is not None and not getattr(self, "_ponte", None) \
                and math.hypot(p["x"] - v["alvo"][0], p["y"] - v["alvo"][1]) <= 7000 and (self.estado or {}).get("chao") is not False:
            # parado no chão há 3 s (sem cair): é a chegada
            chave = (round(p["x"] / 30), round(p["y"] / 30), round((p.get("z") or 0) / 30))
            if not v.get("parado") or v["parado"][0] != chave:
                v["parado"] = (chave, agora)
                return
            if agora - v["parado"][1] < 3:
                return
            b["chegada"] = {"x": float(p["x"]), "y": float(p["y"]), "z": float(p.get("z") or 0)}
            v["feitas"] += 1
            print(time.strftime("%H:%M:%S"), "barracas: chegada registrada", b.get("nome"), b["chegada"])
            self.salvar_pendente = True
            v["fila"].pop(0)
            v.update(atual=None, tent=0)
            return
        # a viagem acabou sem chegar (ou passou de 6 min): tenta por outro lado da barraca, até 4 vezes; depois pula
        if getattr(self, "_ponte", None):
            v["sem_viagem"] = None
        elif not v.get("sem_viagem"):
            v["sem_viagem"] = agora
        if (v.get("sem_viagem") and agora - v["sem_viagem"] > 20) or agora - v["desde"] > 360:
            print(time.strftime("%H:%M:%S"), "barracas: não chegou em", b.get("nome"), "tentativa", v.get("tent", 0))
            self._ponte = None
            if v.get("tent", 0) >= 4:
                v["fila"].pop(0)
                v.update(atual=None, tent=0, sem_viagem=None)
            else:
                v.update(atual=None, sem_viagem=None)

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

    @staticmethod
    def _rifle_opcoes(corpo):
        """06/12 22h43: o que o caçador quer no rifle (mira, ponta do cano, bipé). None = só a regra da mira."""
        r = corpo.get("rifle")
        if not isinstance(r, dict):
            return None
        ponta = str(r.get("ponta") or "")
        return {"mira": bool(r.get("mira")), "ponta": ponta if ponta in ("silenciador", "freio") else "", "bipe": bool(r.get("bipe"))}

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
            # 07/12: nas munições, a aba da reserva em que você está vem primeiro (no Texas abria no Colorado)
            aqui_nome = extras.nome_mapa(self.nivel()) if self.nivel() else None
            for it in r.get("possuidos") or []:
                for m in it.get("municoes") or []:
                    if aqui_nome and m.get("por_mapa"):
                        m["por_mapa"].sort(key=lambda g: g.get("reserva") != aqui_nome)
            # 07/12: a mesma espécie em duas reservas (faisão) vem duas vezes do jogo: uma só, com as duas reservas
            mapas_tag = {}
            for a in dados.get("animais", []):
                if a.get("tag") and not a["tag"].endswith(".Hub"):
                    mapas_tag.setdefault(a["tag"], set()).update(m for m in a.get("mapas") or [] if m)
            r["especies"] = sorted(
                [{"tag": t, "nome": nome_especie(t) or t.split(".")[-1],
                  "reservas": sorted({extras.nome_mapa(m) for m in ms} - {"Rancho"}),
                  "aqui": bool(reserva) and any(reserva in m.lower() for m in ms),
                  "escolhida": t in alvos}
                 for t, ms in mapas_tag.items()],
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
            # 07/12 (Mochila mais simples): um alvo só (uma espécie) -> "Montar" usa as regras da espécie (arma e calibre
            # mais fortes, espaço 1/2, chamador e chamariz); e a licença só aparece quando falta
            reserva_nome = extras.nome_mapa(self.nivel() or "")
            alvos_v = [a for a in r.get("alvos") or [] if not a.get("sem_dados")]
            unico = None
            if len(alvos_v) == 1 and not str(alvos_v[0]["chave"]).startswith("g:"):
                tags = alvos_v[0].get("tags") or [alvos_v[0]["chave"]]
                unico = next((t for t in tags if reserva_nome and reserva_nome.lower() in t.lower()), tags[0])
            r["alvo_unico"] = {"tag": unico, "nome": nome_especie(unico)} if unico else None
            # 07/12: a Mochila automática sugere por espécie (uma seção para cada alvo)
            r["alvos_tags"] = []
            for a in alvos_v:
                if str(a["chave"]).startswith("g:"):
                    continue
                tags = a.get("tags") or [a["chave"]]
                t = next((x for x in tags if reserva_nome and reserva_nome.lower() in x.lower()), tags[0])
                r["alvos_tags"].append({"tag": t, "nome": nome_especie(t) or a.get("nome")})
            lic_mod, lic_todas = self.licencas()
            faltam = []
            for a in alvos_v:
                if str(a["chave"]).startswith("g:"):
                    continue
                tags = a.get("tags") or [a["chave"]]
                t = next((x for x in tags if reserva_nome and reserva_nome.lower() in x.lower()), tags[0])
                l = extras.licenca_da_especie(t, lic_mod, lic_todas)
                if l and not l.get("ilimitada") and (not l.get("tem") or (l.get("restam") or 0) <= 0):
                    faltam.append({"tag": t, "nome": a["nome"], "tem": l.get("tem"), "preco": l.get("preco"), "max": l.get("max"),
                                   "comprar_aqui": l.get("comprar_aqui")})
            r["licencas_faltam"] = faltam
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
            # 06/12 (usuário): "montar para a espécie" segue as regras (arma e calibre mais fortes, espaço 1/2, predador
            # com espingarda + rifle; só arma, calibre e chamador)
            escolha = corpo.get("escolha") if acao == "kit" else extras.sugestao_regras(kit, grupo_de(corpo["tag"])[0], self._rifle_opcoes(corpo))
            linhas, _ = extras.plano_kit(kit, escolha if isinstance(escolha, dict) else {})
            linhas = [l for l in linhas if all(ok_id(x) for x in l.split()[2:])]
            if not linhas:
                return {"ok": True, "nada": True}
            # 06/12 (usuário: "mochila volta sozinha"): montada para uma missão -> guarda como estava; volta ao fim dela.
            # 07/12 (usuário): saiu. Nada volta sozinho; a mochila só muda pelo que você confirma.
            mid = ""
            if mid and any(m.get("id") == mid and m.get("status") == "ativa" for m in self.dados.get("missoes") or []):
                ja = self.dados.get("mochila_missao") or {}
                if ja.get("missao") != mid:
                    foto0 = self.foto_setup()
                    if foto0:
                        self.dados["mochila_missao"] = {"missao": mid, "foto": foto0, "ts": time.time()}
                        self.salvar_pendente = True
        elif acao == "sugestoes" and ok_id(corpo.get("tag")):
            # 07/12 (usuário): Mochila automática = lista de sugestões; cada uma você confirma (vai para o jogo) ou descarta
            kit = self.dados_kit(corpo["tag"])
            if not kit.get("pronto") or not kit.get("lida"):
                return {"ok": False, "erro": "A mochila ainda não foi lida do jogo. Espere alguns segundos."}
            r = extras.sugestoes_mochila(kit, grupo_de(corpo["tag"])[0], self._rifle_opcoes(corpo))
            r["ok"] = True
            r["creditos"] = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
            return r
        elif acao == "sugestao" and ok_id(corpo.get("tag")) and isinstance(corpo.get("s"), dict):
            return self.aplicar_sugestao(corpo["tag"], corpo["s"])
        elif acao == "kit_previa" and ok_id(corpo.get("tag")):
            kit = self.dados_kit(corpo["tag"])
            if not kit.get("pronto") or not kit.get("lida"):
                return {"ok": False, "erro": "A mochila ainda não foi lida do jogo. Espere alguns segundos."}
            escolha = corpo.get("escolha") if isinstance(corpo.get("escolha"), dict) else extras.sugestao_regras(kit, grupo_de(corpo["tag"])[0], self._rifle_opcoes(corpo))
            _, resumo = extras.plano_kit(kit, escolha)
            # 07/12 (usuário: "mostrar as armas que escolheu e para qual espaço vai cada uma"): as armas da escolha e
            # o que está hoje em cada espaço de arma
            por_id = {a["id"]: a for a in kit.get("armas") or []}
            lista = escolha.get("armas") or ([{"arma": escolha.get("arma"), "espaco": escolha.get("espaco")}] if escolha.get("arma") else [])
            armas = [{"arma": w["arma"], "nome": por_id[w["arma"]]["nome"], "tipo": por_id[w["arma"]].get("tipo"),
                      "espaco": int(w.get("espaco") or por_id[w["arma"]].get("slot") or 1)}
                     for w in lista if isinstance(w, dict) and w.get("arma") in por_id]
            espacos = [{"n": x["n"], "nome": x.get("nome")} for x in kit.get("slots") or [] if x.get("tipo") == "Inventory.Weapon"]
            return {"ok": True, "resumo": resumo, "escolha": escolha, "classe": escolha.get("classe"), "armas": armas, "espacos": espacos}
        elif acao == "montar":
            ids = [str(x) for x in (corpo.get("missoes") or [])] or None
            esp = [str(x) for x in (corpo.get("especies") or []) if re.fullmatch(r"[\w.]+", str(x))]
            plano = self.dados_mochila(ids, esp).get("plano") or []
            # 07/12 (usuário): você escolhe o espaço de cada arma na hora de montar ({item: idx})
            quer = corpo.get("slots") if isinstance(corpo.get("slots"), dict) else {}
            n_armas = int((self._lida_mochila() or {}).get("slots", {}).get("Inventory.Weapon") or 2)
            quer = {k: int(v) for k, v in quer.items() if ok_id(k) and str(v).isdigit() and 0 <= int(v) < n_armas}
            if len(set(quer.values())) < len(quer):
                return {"ok": False, "erro": "Duas armas no mesmo espaço: escolha um espaço para cada."}
            for t in plano:
                if t["acao"] == "por" and t.get("tipo") == "Inventory.Weapon" and t.get("item") in quer:
                    t["idx"] = quer[t["item"]]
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
        if acao in ("setup_voltar", "setup_aplicar", "kit", "kit_auto"):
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

    def _enviar_fases(self, linhas):
        """Trocas da mochila: primeiro tira/põe; munição e acessórios uns segundos depois (a arma recém-posta demora
        para aceitar). Devolve os segundos que leva ou None se o jogo não respondeu."""
        fase1 = [l for l in linhas if l.split()[0] == "mochila" and l.split()[1] in ("tirar", "por")]
        fase2 = [l for l in linhas if l not in fase1]
        if not self.enviar_comando(fase1 or fase2):
            return None
        total = len(linhas) + 2
        espera = 0
        if fase1 and fase2:
            espera = len(fase1) + 4
            threading.Timer(espera, lambda: self.enviar_comando(fase2)).start()
            total = len(fase1) + 4 + len(fase2)
        pares = [tuple(l.split()[2:4]) for l in fase2 if l.split()[:2] == ["mochila", "municao"] and len(l.split()) == 4]
        if pares:
            threading.Timer(espera + len(fase2) + 6, lambda: self._conferir_municao(pares, 1)).start()
        self._mochila_fila_ate = time.time() + total + 3
        self._mochila_pedida = time.time() + total
        return total

    def _conferir_municao(self, pares, vez):
        """20/12 09h57 (usuário: "a missão da pomba monta a mochila com a arma mas não com a munição certa; tive que
        aplicar depois"): o registro do mod mostra o pedido de munição chegando 5 s depois da arma (09:38:37) e não
        valendo; o mesmo pedido feito à mão (09:39:50) valeu. Agora o app relê a munição da arma e repete o pedido
        (até 2 vezes) quando ela não entrou."""
        if not self.em_reserva():
            return
        self.enviar_comando(["mochila armas"])

        def depois():
            armas = carregar_json(self.caminho("armas.json"), {}) or {}
            if time.time() - (armas.get("ts") or 0) > 15:
                return
            mun = armas.get("municao") if isinstance(armas.get("municao"), dict) else {}
            falta = []
            for arma, m in pares:
                montada = mun.get(arma) or mun.get(arma.replace("_StoreItem", "_StoreAsset")) or []
                if isinstance(montada, list) and m not in montada:
                    falta.append((arma, m))
            if not falta:
                return
            print(f"mochila: munição não entrou ({falta}); pedindo de novo ({vez})")
            self.enviar_comando([f"mochila municao {a} {m}" for a, m in falta])
            if vez < 2:
                threading.Timer(6, lambda: self._conferir_municao(falta, vez + 1)).start()
        threading.Timer(4, depois).start()

    def aplicar_sugestao(self, tag, sug):
        """07/12: uma sugestão confirmada da Mochila automática (ou do calibre escolhido no Diário) vai para o jogo no
        espaço que você escolheu. Arma/munição/item da loja: compra antes (o jogo não aceita item não comprado)."""
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo para mexer na mochila."}
        ok_id = lambda x: bool(x) and bool(re.fullmatch(r"[\w:.\-]+", str(x)))
        kit = self.dados_kit(tag)
        if not kit.get("pronto") or not kit.get("lida"):
            return {"ok": False, "erro": "A mochila ainda não foi lida do jogo. Espere alguns segundos."}
        try:
            n = int(sug.get("espaco"))
        except (TypeError, ValueError):
            return {"ok": False, "erro": "Escolha o espaço."}
        slots = {x["n"]: x for x in kit["slots"]}
        compras, linhas = [], []
        cat = {c.get("id"): c for c in self.catalogo()}
        cred = (self.estado.get("moedas") or {}).get("Currency.Credits") or 0
        if sug.get("tipo") == "arma":
            a = next((x for x in kit["armas"] if x["id"] == sug.get("arma")), None)
            dest = slots.get(n)
            if not a or not dest or dest["tipo"] != "Inventory.Weapon" or not ok_id(a.get("item")):
                return {"ok": False, "erro": "Arma ou espaço inválido."}
            mun = sug.get("municao") if any(m["id"] == sug.get("municao") for m in a["municoes"]) else None
            if a["tem"]:
                w = {"arma": a["id"], "espaco": n, "municao": mun}
                if isinstance(sug.get("acessorios"), dict):
                    w["acessorios"] = {k: v for k, v in sug["acessorios"].items() if ok_id(k) and (v == "" or ok_id(v))}
                linhas, _ = extras.plano_kit(kit, {"armas": [w], "objetos": []})
                if mun and not any(m["id"] == mun and m["tem"] for m in a["municoes"]) and mun != a.get("municao_atual"):
                    linhas.append(f"mochila municao {a['id']} {mun}")        # munição da loja: com_compras compra antes
                linhas += self._linhas_acessorios(a, sug.get("acessorios_missao"), ok_id, tirar=True)
            else:
                item = cat.get(a["id"]) or {}
                preco = item.get("preco") or a.get("preco") or 0
                if "Credits" in (item.get("moeda") or "Currency.Credits") and preco > cred:
                    return {"ok": False, "erro": f"Créditos insuficientes para comprar {a['nome']} (${preco})."}
                compras.append(f"comprar {a['id']} {uuid.uuid4().hex[:6]}")
                linhas = [f"mochila por {a['item']} Inventory.Weapon {dest['idx']}"]
                if mun:
                    linhas.append(f"mochila municao {a['id']} {mun}")
                linhas += self._linhas_acessorios(a, sug.get("acessorios_missao"), ok_id, tirar=False)
        elif sug.get("tipo") == "objeto":
            o = next((x for x in kit["objetos"] if x["item"] == sug.get("item")), None)
            dest = slots.get(n)
            if not o or not dest or dest["tipo"] != "Inventory.Objects" or not ok_id(o["item"]):
                return {"ok": False, "erro": "Item ou espaço inválido."}
            if o.get("slot") == n:
                return {"ok": True, "nada": True}
            if not o["tem"]:
                preco = (cat.get(o["id"]) or {}).get("preco") or o.get("preco") or 0
                if preco > cred:
                    return {"ok": False, "erro": f"Créditos insuficientes para comprar {o['nome']} (${preco})."}
                compras.append(f"comprar {o['id']} {uuid.uuid4().hex[:6]}")
            if o.get("slot"):
                linhas.append(f"mochila tirar {o['item']}")
            linhas.append(f"mochila por {o['item']} Inventory.Objects {dest['idx']}")
        else:
            return {"ok": False, "erro": "Sugestão inválida."}
        linhas = [l for l in linhas if all(ok_id(x) for x in l.split()[2:])]
        if not linhas and not compras:
            return {"ok": True, "nada": True}
        linhas, erro = self.com_compras(linhas)
        if erro:
            return {"ok": False, "erro": erro}
        foto = self.foto_setup()
        if foto:
            self.dados["setup_anterior"] = foto
        if compras:
            # compra primeiro; as trocas 3 s depois (o item comprado entra no inventário do jogo)
            if not self.enviar_comando(compras):
                return {"ok": False, "erro": "O jogo não está respondendo."}
            threading.Timer(3, lambda: self._enviar_fases(linhas)).start()
            total = len(linhas) + 8
            self._mochila_fila_ate = time.time() + total + 3
            self._mochila_pedida = time.time() + total
            return {"ok": True, "trocas": len(linhas) + len(compras), "segundos": total}
        total = self._enviar_fases(linhas)
        if total is None:
            return {"ok": False, "erro": "O jogo não está respondendo."}
        return {"ok": True, "trocas": len(linhas), "segundos": total + 2}

    @staticmethod
    def _linhas_acessorios(a, acs, ok_id, tirar):
        """20/12: acessórios pedidos pela missão da história ({encaixe: id da loja, ou "" para tirar o montado}).
        O da loja que você não tem é comprado antes por com_compras ("mochila acessorio")."""
        if not isinstance(acs, dict):
            return []
        atual = {e.get("encaixe"): e.get("atual") for e in a.get("acessorios") or []}
        out = []
        for enc, quer in acs.items():
            if quer == "":
                if tirar and ok_id(atual.get(enc)):
                    out.append(f"mochila tirar_acessorio {a['id']} {atual[enc]}")
            elif ok_id(quer) and quer != atual.get(enc):
                out.append(f"mochila acessorio {a['id']} {quer}")
        return out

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
            if jd and not extras.ESPECIE_RESERVA:
                extras.mapear_especies(jd)          # 20/12: espécies que cada chamador/isca/chamariz atrai, por reserva
            r = extras.loja(self.catalogo(), self.equipamento(), na_mochila, icones)
            r["creditos"] = (self.estado.get("moedas") or {}).get("Currency.Credits")
            r["compras"] = self.dados["compras"][-5:]
            return r

    def dados_licencas_loja(self):
        """05/12: aba Licenças da Loja (todas as espécies, separadas por reserva)."""
        lic_mod, todas = self.licencas()
        jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        with self.lock:
            r = extras.licencas_loja(lic_mod, todas, jd, nome_especie, self.em_reserva())
        r["creditos"] = (self.estado.get("moedas") or {}).get("Currency.Credits")
        r["em_reserva"] = self.em_reserva()
        return r

    def dados_enciclopedia(self):
        dados = self.cache.json(self.caminho("jogo_dados.json"), None)
        with self.lock:
            if dados:
                try:
                    vida = censo.vida_por_especie(getattr(self, "populacao", None))
                except Exception:
                    vida = None
                return extras.enciclopedia_jogo(dados, self.tabela_calibres(), self.equipamento(), self.dados["abates"],
                                                self.dados["especies_vistas"], nome_especie, grupo_de, vida)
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
                out.append("O\t" + limpo(f"Manejo: <Target>{(nome_especie(t) or '').lower()}</> em defeso até o dia {dia_reserva.dia(d['ate'])}") + "\t\t0")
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
            try:                                       # 17/12: a missão da história em andamento
                lh = historia.linha_hud(self.dados)
                if lh:
                    linhas.append(lh)
            except Exception as e:
                print("hud história:", e)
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
        t0 = time.perf_counter()
        try:
            return fn(*args)
        except Exception as e:
            erros = self.__dict__.setdefault("_erros_passo", {})
            if erros.get(nome) != str(e):
                erros[nome] = str(e)
                import traceback
                print(f"erro no passo {nome}:", traceback.format_exc())
            return None
        finally:
            seg = time.perf_counter() - t0
            self._medir(nome, seg)
            self.__dict__.setdefault("_tempos_ciclo", {})[nome] = seg

    def _medir(self, nome, seg):
        """06/12 23h33 (usuário: "algumas coisas estão demorando pra atualizar"): quanto cada parte do ciclo leva.
        Passo lento (≥ 0,5 s) vai para o registro, no máximo 1 vez por minuto por passo; /api/lentidao mostra tudo."""
        m = self.__dict__.setdefault("_tempos", {})
        t = m.setdefault(nome, {"n": 0, "soma": 0.0, "max": 0.0, "ult": 0.0, "lentos": 0})
        t["n"] += 1
        t["soma"] += seg
        t["ult"] = seg
        t["max"] = max(t["max"], seg)
        if seg >= 0.5:
            t["lentos"] += 1
            av = self.__dict__.setdefault("_tempos_log", {})
            if time.time() - av.get(nome, 0) > 60:
                av[nome] = time.time()
                det = ""
                if nome == "ciclo (total)":          # 29/12: quase todo ciclo lento não tinha um passo culpado
                    p = sorted(self.__dict__.get("_tempos_ciclo", {}).items(), key=lambda x: -x[1])[:3]
                    det = " (" + ", ".join(f"{a} {b:.2f}" for a, b in p) + ("; lendo o save" if getattr(self, "_pop_lendo", False) else "") + ")"
                print(f"lento: {nome} levou {seg:.2f} s{det}")

    def lentidao(self):
        m = getattr(self, "_tempos", {}) or {}
        lst = [{"passo": k, "vezes": v["n"], "media_ms": round(v["soma"] / v["n"] * 1000, 1), "max_ms": round(v["max"] * 1000),
                "ultimo_ms": round(v["ult"] * 1000), "lentos": v["lentos"]} for k, v in m.items() if v["n"]]
        lst.sort(key=lambda x: -x["media_ms"] * x["vezes"])
        try:
            import memoria
            mem = memoria.RASTRO.estado
        except Exception:
            mem = None
        # 07/12 23h11 (usuário: "o bando tinha 3 fêmeas e 1 macho", o app dizia outros bichos na zona): confere se a
        # posição de cada bicho na simulação bate com a que o jogo mostra perto de você (mesmo id)
        conf = None
        try:
            import simulacao
            bs = simulacao.bichos(self)
            base = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
            ds = []
            for a_ in base:
                b_ = bs.get(a_.get("id")) or bs.get(str(a_.get("id")))
                if b_ is None and str(a_.get("id")).isdigit():
                    b_ = bs.get(int(a_.get("id")))
                if b_ and isinstance(a_.get("x"), (int, float)):
                    ds.append(round(math.hypot(a_["x"] - b_["x"], a_["y"] - b_["y"]) / 100))
            ds.sort()
            conf = {"perto": len(base), "na_simulacao": len(ds), "dist_m": ds[:40],
                    "ids_sim_exemplo": [str(k) for k in list(bs)[:5]], "ids_jogo_exemplo": [str(a_.get("id")) for a_ in base[:5]]}
        except Exception as e_:
            conf = {"erro": str(e_)}
        # 23/12: o lado do mod (tempos.json, gravado por ele a cada minuto): quanto cada parte gasta da linha do jogo
        mod = self.cache.json(self.caminho("tempos.json"), None) if self.cfg.get("pasta_mod") else None
        return {"ok": True, "passos": lst, "memoria": mem, "conferencia": conf, "mod": mod}

    def ciclo(self):
        t0 = time.perf_counter()
        self._tempos_ciclo = {}
        try:
            self._ciclo()
        finally:
            self._medir("ciclo (total)", time.perf_counter() - t0)

    def _ciclo(self):
        esp = time.perf_counter()
        with self.lock:
            esp = time.perf_counter() - esp
            self._medir("esperar o app soltar", esp)
            self._tempos_ciclo["esperar o app soltar"] = esp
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
            self._passo("vigiar_pino", self.vigiar_pino)
            self._passo("carregar_passagens", self.carregar_passagens)  # 04/12: pontes e vaus aprendidos
            self._passo("aprender_passagens", self.aprender_passagens)
            self._passo("vigiar_paradas", self.vigiar_paradas)        # 04/12: modo rota (pino do jogo vira parada)
            self._passo("cuidar_autoandar", self.cuidar_autoandar)    # 04/12: andar automático (paradas, bicho perto)
            self._passo("idades", earl_animais.aprender_idades, self)       # 28/12: dias e pesos de cada faixa de idade, dos animais perto
            self._passo("simulacao", simulacao.atualizar, self)      # 06/12: bichos da reserva toda (memória do jogo); a patrulha saiu
            self._passo("descobrir_zonas_jogo", self.descobrir_zonas_jogo)   # 04/12: zonas de bando aprendido no mapa do jogo
            self._passo("separar_por_reserva", self.separar_por_reserva)
            self._passo("ler_animais", self.ler_animais)
            mudou = False
            for ev in self._passo("ler_eventos", self.ler_eventos) or []:
                self._passo("processar", self.processar, ev)
                mudou = True
            self._passo("cuidar_posicao", self.cuidar_posicao)
            self._passo("contar_dias", self.contar_dias)
            self._passo("recontar_marcacoes", self.recontar_marcacoes)
            self._passo("recontar_com_cao", self.recontar_com_cao)
            self._passo("reembolsar_cameras", self.reembolsar_cameras)
            self._passo("vigiar_licencas", self.vigiar_licencas)
            self._passo("vigiar_zonas_novas", self.vigiar_zonas_novas)
            self._passo("vigiar_entrada_reserva", self.vigiar_entrada_reserva)
            self._passo("visita_barracas", self.cuidar_visita_barracas)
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
                self._passo("copia_do_save", self.copiar_save_fundo)      # 88 (02/12): cópia automática do save a cada gravação
                try:      # a tocaia em uso acompanha você (rota e hora de sair a partir de onde está)
                    if not hasattr(self, "emboscada_ativa"):
                        self.emboscada_ativa = self.dados.get("emboscada")
                    self._passo("atualizar_emboscada", painel.atualizar_emboscada, self)
                except Exception as e:
                    print("espreita (atualizar):", e)
                self._passo("espreita_vigiar", espreita.vigiar, self)   # 06/12 22h43: o bando saiu (voz) e o que aprender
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
                try:      # 03/12: só anota se o bando veio (para aprender a zona), sem aviso
                    painel.anotar_resultado_tocaia(self)
                except Exception as e:
                    print("resultado da espreita:", e)
                try:      # 06/12: relatório da tocaia (anota os momentos; o aviso, só texto, sai no fim)
                    painel.acompanhar_tocaia(self)
                    painel.mostrar_relatorio_pendente(self)
                except Exception as e:
                    print("relatório da espreita:", e)
                try:      # 02/12: missão de tocaia do Earl (oferta sozinha, lendo o alvo antes)
                    self.oferecer_tocaia_earl()
                except Exception as e:
                    print("missão de espreita do Earl:", e)
                try:      # 02/12: troféu veterano (pode morrer de velhice): missão urgente de abate + taxidermia
                    self.missao_veterano_urgente()
                except Exception as e:
                    print("missão urgente do veterano:", e)
                try:      # 02/12: o alvo de uma missão em andamento mudou de rumo (outra zona)
                    self.vigiar_rumo_alvo()
                except Exception as e:
                    print("rumo do alvo:", e)
                try:      # 06/12: a mochila montada para uma missão volta quando ela acaba
                    self.vigiar_mochila_missao()
                except Exception as e:
                    print("mochila da missão:", e)
                try:      # 02/12: hora de sair para a tocaia (no PC: o celular avisa também em segundo plano)
                    self.vigiar_hora_sair()
                except Exception as e:
                    print("hora de sair:", e)
                # 03/12 (usuário: "não auxilia mais nas caçadas para não perder a imersão"): sem avisos do chamariz,
                # do bando que não veio, de bicho chegando/se afastando da zona e do alvo durante a caçada. Só o resumo
                # ao chegar no círculo da tocaia (vento e se o bicho ainda vai para lá ou se algo o assustou), por voz.
                try:
                    if self.cfg.get("aviso_chegada_emboscada", True) is not False:
                        txt = painel.briefing_tocaia(self)
                        if txt:
                            self.avisar(txt, titulo="Chegou na espreita", sub=(self.emboscada_ativa or {}).get("especie_nome"),
                                        icone="trilha", falar=True)
                except Exception as e:
                    print("chegada na espreita:", e)
                try:      # 06/12 (usuário): aviso de voz "das câmeras" quando o bicho chega a ~100 m da zona
                    if self.cfg.get("aviso_camera_tocaia", True) is not False:
                        txt = painel.aviso_camera_tocaia(self)
                        zc = (self.emboscada_ativa or {}).get("zona") or {}
                        # 23/12: com as câmeras de verdade, este aviso só vale onde há uma câmera com sinal perto da zona
                        if txt and self.cam_cobre(zc.get("x") or 0, zc.get("y") or 0):
                            self.avisar(txt, titulo="Câmeras da reserva", sub=(self.emboscada_ativa or {}).get("especie_nome"),
                                        icone="trilha", falar=True)
                except Exception as e:
                    print("câmeras da espreita:", e)
                try:      # 94: o vento virou na tocaia. 03/12: sem aviso (o vento só no resumo da chegada); a função
                    painel.vigiar_vento_emboscada(self)   # segue rodando porque encerra a tocaia velha (3 h)
                except Exception as e:
                    print("vento da espreita:", e)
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
                self._passo("vigiar_caes", self.vigiar_caes)
                self._passo("contar_caes", self.contar_caes)        # 09/12: ficha de cada cão
                if self.placar_ativo() and time.time() - getattr(self, "_placar_olhou", 0) > 60:
                    self._placar_olhou = time.time()             # 09/12: placar só com o aceite do jogador
                    threading.Thread(target=self.placar_enviar, daemon=True, name="placar").start()
            self._passo("vigiar_contratos_jogo", self.vigiar_contratos_jogo)
            self._passo("vigiar_populacao", self.vigiar_populacao)
            self._passo("avisar_virada_proxima", self.avisar_virada_proxima)   # 18/12: virada do ano dos bichos chegando
            self._passo("vigiar_compat", self.vigiar_compat)
            self._passo("limpar_restos", self.limpar_restos)
            self._passo("marcar_estruturas_perto", self.marcar_estruturas_perto)
            self._passo("anotar_estrutura", self.anotar_estrutura)
            self._passo("revisar_calibres", self.revisar_calibres)
            self._passo("revisar_medalhas_femeas", self.revisar_medalhas_femeas)
            self._passo("registrar_marcos", marcos.registrar, self)      # 16/12: patente nova na Linha do tempo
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
                self._passo("aplicar_pintura", self.aplicar_pintura)
                if self.card_no_jogo_ligado() and not getattr(self, "_vigia_card", None):
                    os.makedirs(self.caminho("cards"), exist_ok=True)
                    self._vigia_card = threading.Thread(target=self.vigiar_pedidos_card, daemon=True)
                    self._vigia_card.start()
                if self.situacoes_ligadas() and not getattr(self, "_vigia_sit", None):
                    os.makedirs(self.caminho("cards"), exist_ok=True)
                    self._vigia_sit = threading.Thread(target=self.vigiar_pedidos_situacao, daemon=True)
                    self._vigia_sit.start()
            self._passo("revisar_contratos", self.revisar_contratos)
            self._passo("revisar_lendarios", self.revisar_lendarios)
            self._passo("escrever_emboscada_jogo", self.escrever_emboscada_jogo)
            self._passo("voz_remover", self.voz_remover)
            self._passo("cuidar_voz_cao", self.cuidar_voz_cao)
            self._passo("cuidar_luneta", self.cuidar_luneta)
            self._passo("cuidar_municao_tela", self.cuidar_municao_tela)
            self._passo("cuidar_comedouro_tela", self.cuidar_comedouro_tela)
            self._passo("cuidar_mochila_jogo", self.cuidar_mochila_jogo)
            self._passo("cuidar_earl", self.cuidar_earl)
            self._passo("cuidar_ameacas", self.cuidar_ameacas)      # antes dos moradores: o motivo combina com a área
            self._passo("avulsas", self.avulsas_cuidar)
            self._passo("cuidar_cameras", self.cuidar_cameras)          # 23/12: câmeras de trilha
            self._passo("cuidar_comedouros", self.cuidar_comedouros)    # 29/12: tambor de grãos
            try:
                self._passo("escrever_barracas_jogo", self.escrever_barracas_jogo)
            except Exception as e:
                print("barracas no mapa do jogo:", e)
            if self.em_reserva():
                if self._passo("avaliar_posicao", lambda: avaliar_missoes(self.dados, {"tipo": "posicao", "id": "local", "pos": self.estado["pos"],
                                                                                     "ts": time.time()}, self.reserva())):
                    mudou = True
            self._passo("corrigir_missoes_tocaia", self.corrigir_missoes_tocaia)
            self._passo("cuidar_historia", self.cuidar_historia)
            self._passo("cuidar_guiados", self.cuidar_guiados)          # 30/12: animais no lugar certo
            self._passo("pagar_pendentes", self.pagar_pendentes)
            self._passo("cuidar_card_contrato", self.cuidar_card_contrato)
            self._passo("cards_meio", self.cards_meio_cuidar)
            limite = time.time() - 7200
            self.dados["marcados"] = {k: v for k, v in self.dados["marcados"].items() if v.get("visto_em", 0) > limite}
            self.dados["posicoes"] = {k: v for k, v in self.dados["posicoes"].items() if k in self.dados["marcados"]}
            fim = [m for m in self.dados["missoes"] if m["status"] not in ("ativa", "oferta")]
            if len(fim) > 60:
                remover = {m["id"] for m in fim[:-60]}
                self.dados["missoes"] = [m for m in self.dados["missoes"] if m["id"] not in remover]
            # 08/12 (revisão): com um contrato concluído esperando o pagamento (jogo fechado, menu, acampamento) o app
            # regravava os dados inteiros (2 MB) duas vezes por segundo, sem nada ter mudado. Agora só grava quando
            # o estado do pagamento desses contratos muda.
            concl = tuple((m.get("id"), m.get("enviado"), m.get("tentativas"), json.dumps(m.get("pago"), sort_keys=True))
                          for m in self.dados["missoes"] if m["status"] == "concluida")
            # 22/12 (revisão): a sessão aberta e o que o app aprende olhando as zonas pediam a gravação dos dados
            # inteiros (2 MB, numa pasta do OneDrive) duas vezes por minuto. O que não tem pressa (salvar_depois)
            # espera a próxima gravação, ou no máximo GRAVAR_DEPOIS_S.
            if getattr(self, "salvar_depois", False) and time.time() - getattr(self, "_gravado_em", 0) >= self.GRAVAR_DEPOIS_S:
                self.salvar_pendente = True
            if mudou or self.salvar_pendente or concl != getattr(self, "_concl_gravado", ()):
                t0 = time.perf_counter()             # sem _passo: um erro aqui tem que subir, para gravar de novo na próxima volta
                salvar_json(DADOS_PATH, self.dados)
                self._tempos_ciclo["gravar_dados"] = time.perf_counter() - t0
                self._medir("gravar_dados", self._tempos_ciclo["gravar_dados"])
                self.salvar_pendente = self.salvar_depois = False
                self._gravado_em = time.time()
                self._concl_gravado = concl
        self._passo("manter_ofertas", self.manter_ofertas)

    def copiar_save_fundo(self):
        """29/12 (medido no jogo): a cópia do save vai para a pasta do OneDrive e parava o app inteiro por 0,8 s a cada
        gravação do jogo. Agora sai em segundo plano, uma de cada vez."""
        t = getattr(self, "_copia_save_t", None)
        if (t and t.is_alive()) or time.time() - getattr(self, "_save_visto", 0) < 30:
            return

        def copiar():
            try:
                painel.copiar_save(self, os.path.join(BASE_DIR, "copias_do_save"))
            except Exception as e:
                print("cópia do save:", e)
        self._copia_save_t = threading.Thread(target=copiar, daemon=True, name="copia-do-save")
        self._copia_save_t.start()

    GRAVAR_DEPOIS_S = 120

    def abrir_janela_app(self, caminho):
        return abrir_janela(f"http://localhost:{self.cfg['porta']}{caminho}")

    def gravar_ao_sair(self):
        """Antes de o app fechar ou reiniciar: grava o que estava esperando (sem travar a saída se o ciclo estiver preso)."""
        try:
            if not (self.salvar_pendente or getattr(self, "salvar_depois", False)):
                return
            if self.lock.acquire(timeout=2):
                try:
                    salvar_json(DADOS_PATH, self.dados)
                    self.salvar_pendente = self.salvar_depois = False
                finally:
                    self.lock.release()
        except Exception as e:
            print("gravar ao sair:", repr(e))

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

    def _com_nome_arma(self, lista):
        """16/12: cópia dos abates com "arma_nome" = o nome que o jogo mostra (Resumo › Últimos abates)."""
        nome_item = {}
        try:
            for c in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []:
                chave = (c.get("item") or "").split(":")[-1]
                if chave and c.get("nome"):
                    nome_item[chave] = c["nome"]
        except Exception:
            pass
        saida = []
        for a in lista:
            arma = str(a.get("arma") or "")
            saida.append({**a, "arma_nome": nome_item.get(arma) or re.sub(r"^ID_|_C$", "", arma).replace("_", " ") or None})
        return saida

    def estatisticas(self):
        ab = self.dados["abates"]
        por_grupo, por_arma = {}, {}
        dist = [a["distancia_m"] for a in ab if a.get("distancia_m")]
        for a in ab:
            por_grupo[a.get("grupo_nome", "?")] = por_grupo.get(a.get("grupo_nome", "?"), 0) + 1
            if a.get("arma"):
                por_arma[a["arma"]] = por_arma.get(a["arma"], 0) + 1
        melhor = max(ab, key=lambda a: a.get("genetica") or 0, default=None)
        # 16/12: no Resumo, a arma com o nome que o jogo mostra (como no Histórico e na ficha do abate), não o código
        nome_item = {}
        try:
            for c in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []:
                chave = (c.get("item") or "").split(":")[-1]
                if chave and c.get("nome"):
                    nome_item[chave] = c["nome"]
        except Exception:
            pass
        por_nome = {}
        for arma, n in por_arma.items():
            nome = nome_item.get(arma) or re.sub(r"^ID_|_C$", "", arma).replace("_", " ")
            por_nome[nome] = por_nome.get(nome, 0) + n
        return {
            "total_abates": len(ab),
            "por_grupo": sorted(por_grupo.items(), key=lambda x: -x[1]),
            "por_arma": sorted(por_nome.items(), key=lambda x: -x[1]),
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
                rec[e] = {"_nota": nota, "especie": e, "tag": a.get("especie"), "grupo": a.get("grupo"),
                          "pontos": a.get("pontos_trofeu"), "genetica": a.get("genetica"),
                          "peso_kg": a.get("peso_kg"), "ts": a.get("ts"), "reserva": a.get("reserva"), "sexo": a.get("sexo_nome"),
                          "lendario": a.get("lendario"), "distancia_m": a.get("distancia_m")}
        saida = sorted(rec.values(), key=lambda r: (-(r["pontos"] or 0), -(r["genetica"] or 0)))
        for r in saida:
            r.pop("_nota", None)
        return saida

    def snapshot(self):
        """Estado para a página. 04/12: o PC e o celular pedem a cada segundo e a ficha de cada animal marcado era
        recalculada a cada pedido, com o cadeado preso; agora vale o mesmo resultado por 0,9 s (ações zeram)."""
        c = getattr(self, "_snap", None)
        if c and time.time() - c[0] < 0.9:
            return c[1]
        r = self._snapshot()
        try:      # 06/12 23h46 (usuário: "o app tá muito pesado"): versão da parte pesada (abates, estatísticas)
            r["pesado_v"] = hashlib.md5(json.dumps([r.get("abates"), r.get("estatisticas")], ensure_ascii=False,
                                                   separators=(",", ":"), default=str).encode("utf-8")).hexdigest()[:12]
        except Exception:
            r["pesado_v"] = None
        self._snap = (time.time(), r)
        return r

    PESADOS = ("abates", "estatisticas")

    def snapshot_leve(self, pv):
        """O estado sem a parte pesada quando a página já tem a mesma versão dela (a página reaproveita a que tem)."""
        r = self.snapshot()
        if pv and r.get("pesado_v") == pv:
            return {k: v for k, v in r.items() if k not in self.PESADOS}
        return r

    def _snapshot(self):
        with self.lock:
            st = self.estado
            pos, yaw = st.get("pos"), st.get("yaw")
            agora = time.time()
            rastreados = []
            horarios_aqui = None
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
                if populacao.pequeno_fora_do_save(item.get("especie")):      # 14/12: já encontrou esse mesmo bicho?
                    item["ja_visto"] = pequenos.info(self.dados.get("pequenos_vistos"), self.nivel(), id_)
                try:      # 05/12 (usuário: "os cards no celular não mostram a idade, só os dias de vida"): classe de idade na ficha do mapa
                    item["idade_classe"] = self.classe_idade(item)
                except Exception as e:
                    print("classe de idade (ficha do mapa):", e)
                try:      # 02/12: energia (68), licença (86) e zonas do bando (92) também na ficha do mapa
                    item["energia"] = painel.energia_ficha(self, item)
                    item["licenca"] = painel.licenca_ficha(self, item.get("especie"))
                    if self.cfg.get("zonas_por_animal", True) and item.get("pos"):
                        item["zonas_bando"] = painel.zonas_do_animal(self, item["pos"], item.get("especie"))
                except Exception as e:
                    print("ficha do mapa (lote 02/12):", e)
                try:      # 06/12 (sugestão 4): agenda do dia da espécie na ficha do mapa
                    if self.cfg.get("agenda_na_ficha", True) is not False:
                        if horarios_aqui is None:
                            horarios_aqui = self.horarios_especies(self.nivel()) or {}
                        ag = painel.agenda_especie(horarios_aqui, item.get("especie"), (self.estado or {}).get("hora"))
                        if ag:
                            item["agenda"] = ag
                except Exception as e:
                    print("agenda na ficha do mapa:", e)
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
                try:
                    v = self.vida_do(item.get("id"), item.get("genetica"))
                    if v:
                        item["vida"] = v
                except Exception as e:
                    print("ficha de vida:", e)
                try:                                   # 13/12: líder do bando (lista dos animais, item 2)
                    ld = self.lider_do(item.get("id"))
                    if ld:
                        item["lider"] = ld
                except Exception as e:
                    print("líder do bando:", e)
                am = self.alvo_de_missao(item.get("id"), item.get("pos"))       # 05/12: alvo da tocaia/contrato
                if am:
                    item["alvo_missao"] = am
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
                                "progresso": 1.0 if nivel >= 5 else (v - nivel * 200) / 200,
                                # 07/12 (usuário): sequência (bônus do jogo, até 25) e contratos de história deste agente
                                "sequencia": int((r or {}).get("sequencia") or 0) if r else None,
                                "historia": carreira.historia(self.carreira_jogo(), self.nivel(), tag)})
            self.corrigir_distancias()
            earl = self.pontos_earl()
            r_atual = self.reserva()
            lista = [m for m in self.dados["missoes"] if r_atual and m.get("reserva") == r_atual]
            for m in lista:
                m["agente_nome"] = missoes.AGENTE_NOME.get(missoes.agente_de(m))
                if m.get("tocaia") and m.get("status") in ("oferta", "ativa"):
                    try:      # 06/12 (usuário: "licença antes de aceitar"): a licença da espécie do alvo, nesta reserva
                        m["licenca"] = painel.licenca_ficha(self, m["tocaia"].get("especie"))
                    except Exception:
                        m["licenca"] = None
            return {
                "versao": VERSAO,
                "atualizacao": ATUALIZADOR.info() if ATUALIZADOR else None,
                "conectado": self.conectado(),
                "em_reserva": self.em_reserva(),
                "historia_circulo": historia.circulo_mapa(self.dados),     # 19/12: círculo da missão no mapa principal
                "estado": st,
                "clima": carreira.clima_info(st),     # 07/12: card do clima (agora, o próximo e quanto falta)
                "reputacao_mapa_atual": rep, "agentes": agentes, "earl": earl, "contratos_feitos": self.contratos_feitos(),
                "mapa": self.info_mapa(),
                "pino_app": self.dados.get("pino_app"),
                "rota_auto": self.info_autoandar(),
                "rastreados": [] if self.imersao() else rastreados, "imersao": self.imersao(), "ultimo_marcado": getattr(self, "ultimo_marcado", None),
                "saude_bandos": [{k: b[k] for k in ("x", "y", "media", "n", "cor", "especie", "especie_nome", "tendencia")}
                                 for b in self.manejo_bandos()["saude"]],
                "cameras": self.cameras_resumo(), "comedouros": self.comedouros_resumo(),
                "barracas": self.barracas(), "preco_barraca": self.PRECO_BARRACA, "max_barracas": self.MAX_BARRACAS,
                "cao_comandos_novos": self.cao_comandos_novos(), "cao_especial": self.cao_especial(),
                "cao_especiais": self.cao_especiais(), "caes": self.caes_em_campo(),
                "licencas_alerta": getattr(self, "licencas_alerta", []), "municao_baixa": self.municao_baixa(), "cansadas": self.zonas_cansadas() if self.em_reserva() else [], "aviso_app": getattr(self, "aviso_app", None), "protecao": self.protecao_info(),
                "carcaca_nova": getattr(self, "carcaca_nova", None), "na_estrutura": getattr(self, "na_estrutura", None), "boletim_novo": getattr(self, "boletim_novo", None),
                "novidade_vista": self.dados.get("novidade_vista"),
                "temporada": self._temporada_snap(),
                "emboscada": getattr(self, "emboscada_ativa", self.dados.get("emboscada")),
                "guia_espreita": self.guiar_estado("espreita") if self.guiar_ligado() and self.em_reserva() else None,
                "dias_reserva": {k: dict(v) for k, v in dia_reserva.TABELA.items()}, "dias_aqui": self.nivel(),     # 30/12: contador do app -> dia de cada reserva (diaR em app.js)
                "dia_jogo": self.dados.get("dia_jogo"),       # 02/12: o dia do jogo aparece no botão do relógio do Mapa
                "anos": self.anos_info(),                     # 18/12: ano dos bichos de cada reserva (Ano N · Dia N)
                "ano_aqui": self.ano_reserva(self.nivel()) if self.em_reserva() else None,
                "foto_nova": getattr(self, "foto_nova", None), "aviso_tecla": getattr(self, "aviso_tecla", None), "jogador": self.dados.get("jogador"),
                "marcas": (self.dados.get("marcas") or {}).get(self.nivel()) or [],
                "sessao": self.resumo_sessao(), "agenda": self.agenda_agora(),
                "ofertas": [m for m in lista if m["status"] == "oferta"],
                "ativas": [m for m in lista if m["status"] == "ativa"],
                "contratos_jogo": self.contratos_jogo(),
                # concluído fica à vista só até o pagamento confirmar (+5 s para você ver o "pago"); depois só no histórico
                "finalizadas": [m for m in lista if m["status"] == "concluida" or (m["status"] == "paga"
                                and time.time() - (m.get("pago_em") or m.get("concluida_em") or 0) < 5)][-8:][::-1],
                "gerando": self.gerando,
                "reserva": r_atual,
                "outras_reservas": self.outras_reservas(),
                "abates": self._com_nome_arma(self.dados["abates"][-30:][::-1]),     # 16/12: nome da arma do jogo
                "estatisticas": self.estatisticas(),
                "npc": missoes.NPC,
                "patente": extras.patente(self.reputacao_guardada(st), earl["valor"], {t for t, _ in AGENTES}),
                "aviso_teleporte": self.aviso_teleporte,
                "config": {"voltar_ao_ultimo_local": self.cfg.get("voltar_ao_ultimo_local"), "carro_pela_sede": self.cfg.get("carro_pela_sede", True), "mostrar_abatidos": self.cfg.get("mostrar_abatidos", True),
                           "card_no_jogo": self.cfg.get("card_no_jogo", True),
                           "cards_situacao": self.cfg.get("cards_situacao", True),
                           **{k: self.cfg.get(k, True) for k in ("card_tipo_som", "card_tipo_rastro", "card_tipo_zona",
                                                                  "card_aviso_correndo", "zonas_por_animal", "avisos_falados",
                                                                  "emboscada_no_jogo", "aviso_chegada_emboscada", "relevo_jogo", "missao_tocaia_earl", "aviso_bandos_aprendidos")},
                           "barraca_fisica": self.cfg.get("barraca_fisica", True), "barraca_lona": self.barraca_lonas(), "comedouro_longe": self.cfg.get("comedouro_longe", True), "comedouro_ligado": self.comedouro_ligado(), "comedouro_fita": self.cfg.get("comedouro_fita", True) is not False, "guiar_animais": self.guiar_ligado(),
                           "pouso_seguro": self.cfg.get("pouso_seguro", True) is not False,
                           "painel_abate": self.cfg.get("painel_abate", True) is not False,
                           "contrato_card_jogo": self.cfg.get("contrato_card_jogo", True) is not False,
                           "cameras_ligadas": self.cam_ligada(), "cameras_avisos": self.cfg.get("cameras_avisos", True) is not False,
                           "cameras_voz": self.cfg.get("cameras_voz") is True, "cameras_fotos_dia": self.cam_fotos_dia(),
                           "cao_alcance_maior": self.cfg.get("cao_alcance_maior") is True,
                           "voz_cao": self.cfg.get("voz_cao") is True, "voz_cao_status": self.voz_cao_status(),
                           "luneta_tecla": self.luneta_tecla() or "", "luneta_teclas": self.luneta_teclas_info(),
                           "municao_teclas": self.municao_teclas_info(), "mochila_teclas": self.mochila_teclas_info(),
                           "painel_no_jogo": bool(self.cfg.get("painel_no_jogo", True)), "visual_pc": self.cfg.get("visual_pc", ""), "noite_pc": self.cfg.get("noite_pc"),
                           "earl": self.earl_status(),
                "imersao": self.imersao(), "placar_ativo": self.placar_ativo(),
                           "descobrir_zonas_jogo": self.cfg.get("descobrir_zonas_jogo") is True,
                           "aviso_camera_tocaia": self.cfg.get("aviso_camera_tocaia", True) is not False,
                           "agenda_na_ficha": self.cfg.get("agenda_na_ficha", True) is not False,
                           "bandos_memoria": self.cfg.get("bandos_memoria", True) is not False,
                           "versoes_teste": self.cfg.get("versoes_teste") is True,
                           "mod_desligado": bool(self.cfg.get("mod_desligado")),

                           "fiscal_manejo": self.cfg.get("fiscal_manejo", True),
                           "manejo_no_jogo": self.cfg.get("manejo_no_jogo", True),
                           "relatos_auto": self.cfg.get("relatos_auto", True),
                           "contratos_no_jogo": self.cfg.get("contratos_no_jogo", True)},
                "pasta_mod": self.cfg["pasta_mod"],
                "pasta_mod_existe": os.path.isdir(self.cfg["pasta_mod"] or ""),
                "carreira": self.nome_carreira(),
                "compat": dict(compat.resumo(self.dados.get("compat"), getattr(self, "mod_mudo", False)),
                               censo_suspeito=list(populacao.SUSPEITOS)),
            }


def abrir_janela(url, guardada=None, principal=False):
    """Abre o app numa janela própria (modo aplicativo do Edge/Chrome), sem barra de navegador. Sem nenhum dos dois, abre
    no navegador padrão. principal: a janela do app, que abre como foi fechada (guardada = cfg["janela_pc"], janela.py)."""
    opcoes = janela.args(guardada) if principal else list(janela.PADRAO)
    if principal:
        url = janela.com_marca(url)
    for exe in tela_jogo.navegadores():
        # 02/12: o perfil da janela (cache do Edge, ~600 MB) saiu da pasta do app, que fica no OneDrive: lá o
        # OneDrive ficava enviando arquivo de cache o tempo todo, inclusive durante o jogo. Agora fica no
        # AppData\Local (fora da nuvem) e sem as atualizações de componentes do Edge (modelos de 170 MB).
        local = os.environ.get("LOCALAPPDATA")
        perfil = os.path.join(local, "HS3Companion", "perfil_janela") if local else os.path.join(BASE_DIR, "perfil_janela")
        try:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
            subprocess.Popen([exe, f"--app={url}", *opcoes, f"--user-data-dir={perfil}",
                              "--no-first-run", "--no-default-browser-check", "--disable-component-update"], env=env)
            return True
        except Exception:
            pass
    webbrowser.open(url)
    return True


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
    # 08/12 (revisão): cada atualização deixava ~70 MB (zip + exe + mod) na pasta temporária do Windows para sempre
    try:
        tmp = tempfile.gettempdir()
        for nome in os.listdir(tmp):
            if nome.startswith("hs3upd_"):
                shutil.rmtree(os.path.join(tmp, nome), ignore_errors=True)
    except OSError:
        pass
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
    # 17/12: a fila de espera de fábrica é 5. Ao abrir a página o navegador pede dezenas de ícones de uma vez e, com o
    # app ocupado, o Windows recusava as conexões além da fila: ícones do jogo faltando até recarregar a página.
    request_queue_size = 128

    def handle_error(self, request, client_address):
        """Celular que fecha a tela no meio de uma resposta derruba a conexão: é normal, não vai para o log."""
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


PIN_ERROS = {}       # aparelho (IP) -> horas dos PINs errados recentes


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, codigo, corpo, tipo="application/json", cache=False):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        # 04/12: com o cadeado do app na mão, a resposta só sai pela rede depois de soltá-lo (ver do_GET/do_POST).
        # Antes o envio para o celular acontecia com o cadeado preso: Wi-Fi lento = ciclo do app parado.
        if APP.lock.meu():
            self._adiado = (codigo, corpo, tipo, cache)
            return
        self._enviar(codigo, corpo, tipo, cache)

    def _enviar(self, codigo, corpo, tipo, cache):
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
        travado = len([t for t in PIN_ERROS.get(self.client_address[0], []) if time.time() - t < 600]) >= 8
        if travado and tentado:
            return self.responder(429, "Muitas tentativas de PIN. Espere 10 minutos.".encode("utf-8"), "text/plain; charset=utf-8") or False
        if APP.cfg.get("celular") and tentado and pin and hmac.compare_digest(tentado, pin):
            self.send_response(302)
            self.send_header("Set-Cookie", f"hs3pin={pin}; Path=/; Max-Age=31536000; SameSite=Lax")
            self.send_header("Location", "/")
            self.end_headers()
            return False
        if tentado:
            time.sleep(1.5)      # freia quem tenta adivinhar
            # 08/12 (revisão): a espera era por conexão; várias conexões juntas testavam os 10 mil PINs em minutos.
            # Agora 8 erros do mesmo aparelho em 10 min travam esse aparelho por 10 min.
            erros = [t for t in PIN_ERROS.get(self.client_address[0], []) if time.time() - t < 600] + [time.time()]
            PIN_ERROS[self.client_address[0]] = erros[-20:]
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

    def _com_adiado(self, fn):
        self._adiado = None
        try:
            fn()
        finally:
            p, self._adiado = self._adiado, None
            if p:
                self._enviar(*p)

    def do_GET(self):
        self._com_adiado(self._get)

    def do_POST(self):
        APP._snap = None          # depois de uma ação a página vê o resultado já no próximo pedido
        self._com_adiado(self._post)
        APP._snap = None

    def _get(self):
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
        if caminho == "/api/pos":
            return self.responder(200, APP.pos_rapida())
        if caminho == "/api/estado":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            return self.responder(200, APP.snapshot_leve((q.get("pv") or [""])[0]))
        if caminho == "/api/pois":
            with APP.lock:
                return self.responder(200, [{k: v for k, v in p.items() if not k.startswith("_")} for p in APP.pois()])
        if caminho == "/api/cameras":              # 23/12: câmeras de trilha
            with APP.lock:
                return self.responder(200, APP.cameras_tela())
        if caminho.startswith("/api/camera_foto/"):
            nome = caminho.rsplit("/", 1)[1]
            path = os.path.join(APP.cam_pasta(), nome)
            if not re.fullmatch(r"[a-z0-9]+_\d+\.jpg", nome) or not os.path.isfile(path):
                return self.responder(404, {"erro": "sem imagem"})
            with open(path, "rb") as f:
                return self.responder(200, f.read(), "image/jpeg", cache=True)
        if caminho == "/api/pinturas":             # 22/12: pinturas da F-150
            return self.responder(200, APP.pinturas())
        if caminho == "/api/rota":
            return self.responder(200, APP.rota_pino())
        if caminho in ("/api/colecao", "/api/lucro", "/api/pop_grafico", "/api/armas_comparar", "/api/jornal", "/api/linha_tempo"):
            # 16/12 (lista de 16/12, itens 1, 3 e 4): Jornal da reserva, Coleção da caça grande e Linha do tempo (marcos.py)
            fn = {"/api/colecao": marcos.colecao, "/api/lucro": painel.lucro, "/api/jornal": marcos.jornal,
                  "/api/linha_tempo": marcos.linha_do_tempo,
                  "/api/pop_grafico": painel.pop_grafico, "/api/armas_comparar": painel.comparar_armas}[caminho]
            try:
                with APP.lock:
                    return self.responder(200, fn(APP))
            except Exception as e:
                print(caminho, e)
                return self.responder(200, {"ok": False, "erro": "Não consegui montar esta tela agora."})
        if caminho == "/api/emboscada":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            try:
                with APP.lock:
                    tag = (q.get("especie") or [""])[0]
                    if not re.fullmatch(r"[\w.]+", tag or ""):
                        return self.responder(400, {"ok": False, "erro": "espécie inválida"})
                    zx, zy = (q.get("zx") or [""])[0], (q.get("zy") or [""])[0]
                    ze = {"x": float(zx), "y": float(zy)} if re.fullmatch(r"-?[\d.]+", zx or "") and re.fullmatch(r"-?[\d.]+", zy or "") else None
                    e = getattr(APP, "emboscada_ativa", None)
                    if (q.get("ativa") or [""])[0] == "1" and e and e.get("especie") == tag:
                        # o plano em uso, do jeito que está (zona e ponto de espera fixos), para a janela da tocaia
                        org = None
                        pc = e.get("ponto_chegada") if e.get("espreita") else None
                        pos_ = (APP.estado or {}).get("pos")
                        if isinstance(pc, dict) and isinstance(pos_, dict) and painel._dist(pos_, pc) > 400:
                            org = pc                  # 06/12 23h33: espreita longe da chegada: o plano parte dela
                        pl = painel.emboscada(APP, tag, fixo={"zona": e["zona"], "espera": e["espera"]}, origem=org)
                        if pl.get("ok"):
                            try:
                                pl["equipamento"] = painel.equipamento_emboscada(APP, tag, pl["espera"]["dist_zona"])
                            except Exception as e_:
                                print("equipamento (plano em uso):", e_)
                            pl.update(em_uso=True, criada=e.get("criada"), missao=e.get("missao"))
                            if e.get("espreita"):
                                pl["espreita"] = {"estrutura": e.get("estrutura"), "local": "estrutura" if e.get("estrutura") else "chao",
                                                  "avancar_m": e.get("avancar_m"), "sugestao": e.get("sugestao"),
                                                  "dist_chegada_zona": round(painel._dist(e["ponto_chegada"], e["zona"])) if e.get("ponto_chegada") else None}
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
        if caminho == "/api/progresso":          # 09/12: recordes, armas, diário, cães e casarão
            with APP.lock:
                return self.responder(200, APP.progresso_pagina())
        if caminho == "/api/placar":              # 09/12: placar entre amigos (só com o aceite; rede fora do cadeado)
            return self.responder(200, APP.placar())
        if caminho == "/api/desafios":
            return self.responder(200, APP.desafios())
        if caminho == "/api/zonas_ocupadas":
            if APP.imersao():
                return self.responder(200, {"zonas": [], "imersao": True})
            with APP.lock:
                return self.responder(200, APP.zonas_ocupadas())
        if caminho == "/api/iniciantes":             # 15/12: Earl › Dicas para iniciantes
            with APP.lock:
                return self.responder(200, APP.dicas_iniciantes())
        if caminho == "/api/historia_copias":        # 17/12: cópias de segurança da história (Ajustes › Voltar para a cópia)
            return self.responder(200, {"copias": APP.historia_copias(), "jogo_aberto": bool(compat.jogo_rodando()), "local": self.local()})
        if caminho == "/api/historia_ensaio":        # 17/12: conferência do animal certo das missões (só leitura, só no PC)
            if not self.local():
                return self.responder(403, {"ok": False})
            with APP.lock:
                return self.responder(200, APP.historia_ensaio())
        if caminho == "/api/historia_card_teste":    # 20/12: mostra no jogo o card da última missão cumprida (só no PC)
            if not self.local():
                return self.responder(403, {"ok": False})
            with APP.lock:
                return self.responder(200, {"ok": APP.historia_card_jogo()})
        if caminho == "/api/contrato_card_teste":    # 22/12: mostra no jogo o card do último contrato cumprido (só no PC)
            if not self.local():
                return self.responder(403, {"ok": False})
            return self.responder(200, APP.contrato_card_teste(voz="voz=1" in self.path))
        if caminho == "/api/narracao":               # 21/12 17h: a voz de uma tela da história ou da missão aberta (WAV)
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            with APP.lock:
                falas = APP.narracao_falas((q.get("chave") or [""])[0])
            if not falas:
                return self.responder(404, {"ok": False, "erro": "Não há o que ler aqui."})
            wav, erro = APP.narracao_wav(falas)      # fora do cadeado: pode levar vários segundos na primeira vez
            if not wav:
                return self.responder(503, {"ok": False, "erro": erro or "A voz não ficou pronta."})
            return self.responder(200, wav, "audio/wav")
        if caminho == "/api/historia":               # 17/12: aba História ("A Linhagem")
            with APP.lock:
                return self.responder(200, APP.historia_painel())
        if caminho == "/api/caca_pequena":           # 14/12: aba Caça pequena (colônias, lagoas, caderno, álbum)
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            with APP.lock:
                return self.responder(200, APP.caca_pequena((q.get("reserva") or [None])[0]))
        if caminho == "/api/tocas":                  # 14/12: tocas e áreas de comer da caça pequena
            with APP.lock:
                return self.responder(200, APP.tocas())
        if caminho == "/api/zonas":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1], keep_blank_values=True) if "?" in self.path else {}
            with APP.lock:
                zs = APP.zonas_mapa()
            if "v" not in q:
                return self.responder(200, zs)
            # 06/12 23h46 (usuário: "o app tá muito pesado"): a página diz a versão que tem; igual = resposta mínima
            corpo = json.dumps(zs, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            v = hashlib.md5(corpo).hexdigest()[:12]
            if q["v"][0] == v:
                return self.responder(200, {"v": v, "igual": True})
            return self.responder(200, b'{"v":"' + v.encode() + b'","zonas":' + corpo + b"}")
        if caminho == "/api/historico_avisos":
            with APP.lock:
                lista = list(reversed(APP.dados.get("avisos_hist") or []))
                try:
                    bandos = painel.resumo_bandos(APP)
                except Exception as e:
                    print("resumo dos bandos:", e)
                    bandos = []
            nomes = {}
            saida = []
            for a in lista[:1500]:
                r = a.get("reserva")
                if r and r not in nomes:
                    nomes[r] = extras.nome_mapa(r)
                saida.append(dict(a, reserva_nome=nomes.get(r) if r else None))
            for b in bandos:
                b["reserva_nome"] = extras.nome_mapa(b["reserva"])
            return self.responder(200, {"avisos": saida, "total": len(lista), "bandos": bandos})
        if caminho == "/api/mochila":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            ids = [x for x in (q.get("missoes", [""])[0]).split(",") if x]
            esp = [x for x in (q.get("especies", [""])[0]).split(",") if re.fullmatch(r"[\w.]+", x)]
            r = APP.dados_mochila(ids, esp)
            # 26/12: a página usa munição e acessórios completos só das armas que estão na mochila (r["mochila"]). Nas
            # outras 80 e tantas que você tem basta saber quais munições existem: a resposta cai de ~800 KB para ~60 KB
            if r.get("possuidos"):
                r = dict(r, possuidos=[dict({k: v for k, v in p.items() if k not in ("acessorios", "cobre")},
                                            municoes=[{"id": m["id"]} for m in p["municoes"]]) if "municoes" in p else p
                                       for p in r["possuidos"]])
            return self.responder(200, r)
        if caminho == "/api/loja":
            return self.responder(200, APP.dados_loja())
        if caminho == "/api/carreira":
            return self.responder(200, APP.dados_carreira())
        if caminho == "/api/licencas_loja":
            return self.responder(200, APP.dados_licencas_loja())
        if caminho == "/api/bandos":
            if APP.imersao():
                return self.responder(200, [])
            with APP.lock:
                return self.responder(200, painel.bandos_mapa(APP))
        if caminho == "/api/agenda":
            with APP.lock:
                return self.responder(200, APP.agenda_bichos())
        if caminho == "/api/relatorios_tocaia":
            with APP.lock:
                return self.responder(200, painel.resumo_relatorios(APP))
        if caminho == "/api/manejo_mapa":
            return self.responder(200, APP.mapa_manejo())
        if caminho == "/api/manejo":
            return self.responder(200, APP.dados_manejo())
        if caminho == "/api/lideres":              # 13/12: conferência do líder do bando (bichos perto, memória do jogo)
            import memoria
            vivos = (APP.cache.json(APP.caminho("animais.json"), None) or {}).get("animais") or []
            ids = [a.get("id") for a in vivos if isinstance(a, dict)]
            r = {"estado": memoria.TABELA_LOCAL.estado, "lideres": {str(i): APP.lider_do(i) for i in ids if i is not None}}
            if "tudo=1" in self.path:              # 14/12: a tabela inteira (conferência do alcance, caça pequena)
                r["tabela"] = getattr(memoria.TABELA_LOCAL, "ultima_tabela", None)
            return self.responder(200, r)
        if caminho == "/api/familia":              # 16/12 (lista das 13h, item 1): a família do bicho pela linha da mãe
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            with APP.lock:
                nv = (q.get("reserva") or [None])[0] or APP.nivel()
                return self.responder(200, marcos.familia(APP, nv, (q.get("id") or [None])[0]) or {"vazio": True})
        if caminho == "/api/controle":             # 30/12: Manejo › Controle populacional
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            with APP.lock:
                return self.responder(200, APP.controle_populacional((q.get("reserva") or [None])[0]))
        if caminho == "/api/manejo_cruzado":       # 13/12: Manejo › Abates × reserva (sem localização)
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            with APP.lock:
                return self.responder(200, APP.manejo_cruzado((q.get("reserva") or [None])[0], (q.get("especie") or [None])[0]))
        if caminho == "/api/lentidao":
            return self.responder(200, APP.lentidao())
        if caminho == "/api/espreita_opcoes":
            if APP.imersao():
                return self.responder(200, {"ok": False, "lista": [], "erro": "Modo raiz ligado: a Espreita mostra onde estão os "
                                                                                 "bichos. Desligue em Ajustes › No jogo para usar."})
            with APP.lock:
                try:
                    t0 = time.perf_counter()
                    r = espreita.opcoes(APP)
                    APP._medir("api espreita_opcoes", time.perf_counter() - t0)
                    return self.responder(200, r)
                except Exception as e:
                    print("espreitas:", e)
                    return self.responder(200, {"ok": False, "erro": "Não consegui montar as espreitas agora.", "lista": []})
        if caminho == "/api/tocaia_opcoes":
            with APP.lock:
                try:
                    return self.responder(200, {"ok": True, "lista": painel.opcoes_tocaia(APP)})
                except Exception as e:
                    print("opções de espreita:", e)
                    return self.responder(200, {"ok": False, "lista": []})
        if caminho == "/api/trofeus_vistos":        # 05/12: aba dos avistamentos de possíveis troféus
            with APP.lock:
                try:
                    return self.responder(200, trofeus_vistos.lista(APP))
                except Exception as e:
                    print("troféus vistos:", e)
                    return self.responder(200, {"ok": False, "itens": [], "erro": str(e)})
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
        if caminho == "/api/pontuacao":
            with APP.lock:
                return self.responder(200, APP.pontuacao_resumo())
        if caminho == "/api/trofeus":
            with APP.lock:
                return self.responder(200, list(reversed(APP.dados.get("trofeus") or []))[:60])
        if caminho == "/api/icones":                # 14/12: o que o mod exportou do jogo (ícones do mapa e por etiqueta)
            return self.responder(200, APP.icones_jogo())
        if caminho.startswith("/api/sil/"):          # 14/12: silhueta tirada do ícone de espécie do jogo (máscara branca)
            nome = caminho.rsplit("/", 1)[1]
            path = APP.caminho(os.path.join("img", nome))
            if not re.fullmatch(r"tagicon_[\w\-]+\.png", nome) or not os.path.isfile(path):
                return self.responder(404, {"erro": "sem imagem"})
            try:
                path = imagens.silhueta_jogo(path, os.path.join(BASE_DIR, "cache", "img"))
            except Exception as e:
                print("silhueta do jogo falhou:", nome, repr(e))
                path = None
            if not path:
                return self.responder(404, {"erro": "sem imagem"})
            with open(path, "rb") as f:
                return self.responder(200, f.read(), "image/png", cache=True)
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
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            pedido = (q.get("nivel") or [""])[0]       # 17/12: a aba História mostra o mapa da reserva da missão
            nivel = pedido if re.fullmatch(r"\w{1,60}", pedido) else (APP.nivel() or "").replace("/", "")
            origem = APP.caminho(f"mapa_{nivel}.png")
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
        if caminho == "/":
            caminho = "/index.html"
        arq = os.path.normpath(os.path.join(WEB_DIR, caminho.lstrip("/")))
        if not arq.startswith(os.path.normpath(WEB_DIR)) or not os.path.isfile(arq):
            return self.responder(404, {"erro": "não encontrado"})
        with open(arq, "rb") as f:
            ext = os.path.splitext(arq)[1]
            self.responder(200, f.read(), TIPOS.get(ext, "application/octet-stream"), cache=ext in (".png", ".jpg", ".woff2"))

    def _post(self):
        # 08/12 (revisão): uma página de outro site aberta no navegador do PC conseguia mandar ações para o app
        # (o PC entra sem PIN). O navegador sempre diz de onde o pedido vem (Origin): só vale se for o próprio app.
        origem = self.headers.get("Origin")
        if origem and origem != "null" and urllib.parse.urlsplit(origem).netloc.lower() != (self.headers.get("Host") or "").lower():
            return self.responder(403, {"ok": False, "erro": "Pedido de outro site recusado."})
        if not self.porteiro():
            return
        if self.path in ("/api/sair", "/api/instalacao", "/api/celular", "/api/historia_voltar", "/api/mochila_jogo", "/api/desinstalar") and not self.local():
            return self.responder(403, {"ok": False, "erro": "Isso só pode ser feito no app do PC."})
        tam = int(self.headers.get("Content-Length") or 0)
        try:
            corpo = json.loads(self.rfile.read(tam) or b"{}")
        except Exception:
            corpo = {}
        p = self.path
        if p == "/api/sair":
            self.responder(200, {"ok": True})
            threading.Timer(0.5, lambda: (APP.mochila_jogo_sair(), APP.gravar_ao_sair(), os._exit(0))).start()
            return
        if p == "/api/desinstalar":
            if not origem or origem == "null":       # apaga coisas: só vale vindo da própria página do app
                return self.responder(403, {"ok": False, "erro": "Abra os Ajustes do app para desinstalar."})
            r = APP.desinstalar_plano() if corpo.get("acao") != "confirmar" else APP.desinstalar(corpo.get("progresso") is True, corpo.get("placar") is not False)
            self.responder(200, r)
            if r.get("ok") and corpo.get("acao") == "confirmar":
                threading.Thread(target=APP.desinstalar_fim, daemon=False).start()
            return
        if p == "/api/celular":
            if corpo.get("acao") == "novo_pin":
                APP.cfg["pin"] = f"{secrets.randbelow(10000):04d}"
            elif "ligado" in corpo:
                APP.cfg["celular"] = bool(corpo["ligado"])
            salvar_json(CONFIG_PATH, APP.cfg)
            return self.responder(200, {"ok": True, "reiniciar": "ligado" in corpo})
        if p == "/api/mochila_jogo":   # 26/12: a mochila por cima do jogo pede para fechar
            return self.responder(200, APP.mochila_jogo_pedido(corpo.get("acao"), corpo.get("nome")))
        if p == "/api/janela":   # 30/12: onde a janela do app está, para abrir igual da próxima vez (janela.py)
            j = janela.limpar(corpo) if self.local() else None
            if j and j != APP.cfg.get("janela_pc"):
                APP.cfg["janela_pc"] = j
                salvar_json(CONFIG_PATH, APP.cfg)
            return self.responder(200, {"ok": bool(j)})
        if p == "/api/tela":   # 09/12: tamanho da janela do app do PC no registro (layout que muda ao abrir o jogo)
            if self.local() and str(corpo.get("t", ""))[:200] != getattr(APP, "_tela_txt", None):   # só quando muda
                APP._tela_txt = str(corpo.get("t", ""))[:200]
                print(f"[tela {time.strftime('%H:%M:%S')}] {APP._tela_txt}", flush=True)
            return self.responder(200, {"ok": True})
        if p == "/api/voz_teste":
            if not self.local():
                return self.responder(403, {"ok": False, "erro": "Só no app do PC."})
            return self.responder(200, APP.voz_teste(corpo))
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
        if p == "/api/rota_auto":
            with APP.lock:
                return self.responder(200, APP.acao_rota(corpo))
        if p == "/api/pino/remover":
            with APP.lock:
                return self.responder(200, APP.remover_pino())
        if p == "/api/mochila_ler":
            return self.responder(200, APP.ler_mochila_agora())
        if p == "/api/mochila":
            return self.responder(200, APP.acao_mochila(corpo))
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
        if p == "/api/camera":
            with APP.lock:
                return self.responder(200, APP.acao_camera(corpo))
        if p == "/api/comedouro":
            with APP.lock:
                return self.responder(200, APP.acao_comedouro(corpo))
        if p == "/api/barraca":
            with APP.lock:
                return self.responder(200, APP.acao_barraca(corpo))
        if p == "/api/carro":
            return self.responder(200, APP.trazer_carro(corpo))
        if p == "/api/print_jogo":            # 26/12: print da tela com o jogo na frente (só pedido feito no próprio PC)
            return self.responder(200, APP.print_jogo() if self.local() else {"ok": False, "erro": "Só no PC do jogo."})
        if p == "/api/placar_aceitar":
            return self.responder(200, APP.placar_aceitar(corpo.get("apelido"), corpo.get("aceito") is True))
        if p == "/api/placar_sair":
            return self.responder(200, APP.placar_sair())
        if p == "/api/desafio_criar":
            return self.responder(200, APP.desafio_criar(corpo))
        if p == "/api/desafio_apagar":
            return self.responder(200, APP.desafio_apagar(str(corpo.get("id") or "")))
        if p == "/api/cao":
            return self.responder(200, APP.comando_cao(corpo))
        if p == "/api/historia_voltar":          # 17/12 11h18 (usuário: OK): volta o save e os dados do app à cópia; só no PC, jogo fechado
            return self.responder(200, APP.historia_voltar(corpo.get("id")))
        if p == "/api/historia":
            if corpo.get("acao") == "iniciar" and not APP.dados.get("historia", {}).get("iniciada"):
                copia = APP.historia_copia()           # fora do cadeado: copiar e conferir os saves leva alguns segundos
                if not copia.get("ok"):
                    return self.responder(200, copia)
                corpo = dict(corpo, _copia=copia)
            with APP.lock:
                return self.responder(200, APP.historia_acao(corpo))
        if p == "/api/pedir_contrato_pequeno":
            return self.responder(200, APP.pedir_contrato_pequeno(corpo.get("tipo")))
        if p == "/api/ir":
            return self.responder(200, APP.ir_ate(corpo))
        if p == "/api/municao":
            return self.responder(200, APP.recarregar_municao())
        if p == "/api/tocaia_teleporte":
            with APP.lock:
                return self.responder(200, APP.teleporte_tocaia(corpo))
        if p == "/api/tocaia_esperar":
            with APP.lock:
                return self.responder(200, APP.esperar_tocaia(corpo))
        if p == "/api/tocaia_mudar":
            return self.responder(200, APP.mudar_tocaia_para_alvo(str(corpo.get("missao") or "")))
        if p == "/api/espreita_usar":
            with APP.lock:
                tag = str(corpo.get("especie") or "")
                try:
                    zx, zy = float(corpo["zx"]), float(corpo["zy"])
                except (KeyError, TypeError, ValueError):
                    return self.responder(400, {"ok": False, "erro": "zona inválida"})
                if not re.fullmatch(r"[\w.]+", tag):
                    return self.responder(400, {"ok": False})
                pl = espreita.usar(APP, tag, zx, zy)
                if pl.get("ok") and corpo.get("teleportar"):
                    pl["teleporte"] = APP.teleporte_tocaia({"tocaia_em_uso": True})
                return self.responder(200, {"ok": bool(pl.get("ok")), "erro": pl.get("erro"), "plano": pl})
        if p == "/api/emboscada_usar":
            with APP.lock:
                if corpo.get("parar"):
                    painel.encerrar_tocaia(APP, "parada")     # o mapa do jogo limpa já na próxima volta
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
        if p == "/api/pintura":                    # 22/12: pintura da F-150
            return self.responder(200, APP.escolher_pintura(str(corpo.get("id") or ""), lambda c: salvar_json(CONFIG_PATH, c)))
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
        if p == "/api/exportar_dados":
            if not APP.em_reserva():
                return self.responder(200, {"ok": False, "erro": "Entre numa reserva no jogo primeiro."})
            cp = APP.dados.get("compat")
            if compat.autoteste_pendente(cp):
                return self.responder(200, {"ok": False, "erro": "O jogo foi atualizado. O app ainda está conferindo a compatibilidade "
                                                                  "(leva uns 2 minutos dentro da reserva). Tente de novo em seguida."})
            if "imagens" in compat.ruins(cp):
                return self.responder(200, {"ok": False, "erro": "Depois da atualização do jogo, a leitura de ícones e fotos ficou "
                                                                  "desligada para não dar problema. Aguarde a próxima versão do app."})
            return self.responder(200, {"ok": APP.enviar_comando(["exportar_dados"])})
        if p == "/api/luneta":        # 10/12: o mesmo da tecla da luneta (tira ou põe a da arma na mão)
            return self.responder(200, APP.luneta_alternar())
        if p == "/api/detectar_tecla":   # 19/12: espera o jogador apertar a tecla/botão que quer usar (só no PC)
            chave = corpo.get("chave")
            if chave not in ("voz_cao_tecla", "luneta_tecla", "earl_tecla", "municao_tecla", "mochila_tecla"):
                return self.responder(200, {"ok": False, "erro": "Opção desconhecida."})
            if not self.local() or os.name != "nt":
                return self.responder(200, {"ok": False, "erro": "Isso funciona só no app aberto no PC."})
            t = voz_cao.detectar_tecla(10.0)
            if t is None:
                return self.responder(200, {"ok": False, "erro": "Nenhuma tecla reconhecida em 10 s. Tente de novo ou escolha na lista."})
            if t == "":
                return self.responder(200, {"ok": False, "erro": "Cancelado.", "cancelado": True})
            r = APP.configurar(chave, t)
            return self.responder(200, {**r, "tecla": t, "rotulo": voz_cao.TECLAS[t][2]})
        if p == "/api/earl_teste":   # 21/12: testa a chave do Gemini com uma pergunta curtinha
            if corpo.get("volume"):   # 21/12 19h37: ouve no PC uma fala no volume escolhido
                return self.responder(200, APP.voz_ouvir_volume(str(corpo["volume"])))
            if corpo.get("tiro"):     # 21/12 16h35: o mesmo que o toque curto na tecla (o Earl comenta o último tiro)
                return self.responder(200, APP.earl_comentar_tiro(origem="app") if APP.cfg.get("earl_ia") is True
                                      else {"ok": False, "erro": "Ligue o Pergunte ao Earl em Ajustes › Voz e Earl."})
            if corpo.get("moradores"):    # 21/12 17h40: pede agora os pedidos de moradores e devolve o que veio (só no PC)
                if not self.local():
                    return self.responder(403, {"ok": False})
                with APP.lock:
                    for m_ in APP.dados.get("missoes") or []:
                        m_.pop("pedido_tentou", None)
                    APP._avulsas_espera = 0
                    APP.avulsas_cuidar()
                fim_ = time.time() + 35
                while getattr(APP, "_avulsas_rodando", False) and time.time() < fim_:
                    time.sleep(0.2)
                return self.responder(200, {"ok": True, "ligado": APP.avulsas_ligado(), "ultimo": getattr(APP, "_avulsas_ultimo", None),
                                            "contratos": [{"titulo": m_.get("titulo"), "objetivo": m_.get("descricao"), "pedido": m_.get("pedido")}
                                                          for m_ in APP.dados.get("missoes") or [] if m_.get("status") in ("oferta", "ativa")]})
            if isinstance(corpo.get("narrar"), dict):    # 21/12 17h: confere a voz da narração (só no PC)
                if not self.local():
                    return self.responder(403, {"ok": False})
                return self.responder(200, APP.narracao_teste(corpo["narrar"]))
            if corpo.get("aviso"):    # 21/12 14h50: faz o Earl dizer um recado de teste e devolve o que ele falou
                return self.responder(200, APP.earl_teste_aviso(str(corpo["aviso"])[:300]))
            return self.responder(200, APP.earl_teste())
        if p == "/api/earl":   # 21/12: Pergunte ao Earl por escrito (do app no PC ou no celular)
            return self.responder(200, APP.earl_perguntar(texto=str(corpo.get("texto") or "").strip()[:500], origem="app"))
        if p == "/api/teclas_jogo":   # 10/12: o mod lê de novo as teclas do jogo (depois de mudar os controles)
            return self.responder(200, {"ok": APP.enviar_comando(["teclas"])})
        if p == "/api/exportar_mapa":
            return self.responder(200, {"ok": APP.enviar_comando(["export_map"])})
        self.responder(404, {"erro": "não encontrado"})



painel.ligar(nome_especie=nome_especie, grupo_de=grupo_de, distancia_m=distancia_m, nome_grupo=nome_grupo,
             NOME_ZONA_TIPO=NOME_ZONA_TIPO)

def main():
    global APP, ATUALIZADOR
    ritmo.ajustar()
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
            abrir_janela(url, cfg.get("janela_pc"), True)
        else:
            aviso_porta_ocupada(cfg["porta"])
        return
    APP = Companion()
    APP.limpar_prints_antigos()
    imagens.SIL_JOGO = APP.silhueta_jogo_arquivo      # 14/12: cards dentro do jogo com a silhueta do próprio jogo
    # 08/12: o card do troféu saiu do app (usuário: "não compensa"); apaga o recorte automático que ficou baixado
    sobra = os.path.join(BASE_DIR, "recorte")
    if os.path.isdir(sobra):
        threading.Thread(target=shutil.rmtree, args=(sobra, True), daemon=True).start()
    try:   # erros automáticos (só se ligado em Ajustes)
        relatos.Vigia(lambda: APP.cfg.get("relatos_auto", True) is True,
                      lambda: relatos.identidade(APP.cfg, lambda: salvar_json(CONFIG_PATH, APP.cfg)), VERSAO).instalar()
    except Exception:
        pass
    try:   # 04/12: erros do mod e quedas do jogo também (mesma opção em Ajustes)
        def _salvar_cfg():
            with APP.lock:
                salvar_json(CONFIG_PATH, APP.cfg)
        relatos.VigiaJogo(lambda: APP.cfg.get("relatos_auto", True) is True,
                          lambda: relatos.identidade(APP.cfg, _salvar_cfg), VERSAO,
                          lambda: APP.cfg.get("pasta_mod"), lambda: APP.cfg.setdefault("vigia_jogo", {}), _salvar_cfg).instalar()
    except Exception as e:
        print("vigia do jogo:", e)
    limpar_antigos(APP.cfg.get("pasta_mod"))
    # 23/12: anti-trapaça no jogo? Confere antes de tudo o que mexe no mod ou lê o jogo; uma vez por abertura
    try:
        APP.conferir_protecao()
    except Exception as e:
        print("proteção:", repr(e))
    APP.iniciar_protecao(CTX_SSL)
    # mod no jogo de outra versão (ex.: copiado à mão de um pacote antigo): acerta com o que veio no programa
    try:
        w = instalador.win64_de(APP.cfg.get("pasta_mod"))
        if w and getattr(sys, "frozen", False) and not APP.cfg.get("mod_desligado") and not instalador.arquivos_mod_iguais(w):
            APP.ler_estado()
            if not APP.conectado():
                instalador.instalar(w)
                print("mod do jogo atualizado para a versão do programa")
        elif w and getattr(sys, "frozen", False) and not APP.cfg.get("mod_desligado"):
            # 29/12: o mod já é o do programa (lê binóculo e chamado sem gancho): confere os ganchos sem uso do UE4SS
            APP.ler_estado()
            if not APP.conectado() and instalador.desligar_ganchos_sem_uso(w):
                print("ganchos sem uso do UE4SS desligados (valem na próxima vez que o jogo abrir)")
    except Exception as e:
        print("não consegui conferir o mod:", repr(e))
    # 09/12: mods de exemplo do UE4SS (instalação antiga) faziam o jogo atualizado fechar ao entrar na reserva
    try:
        w = instalador.win64_de(APP.cfg.get("pasta_mod"))
        if w:
            fora = instalador.desligar_mods_exemplo(w)
            if fora:
                print("mods de exemplo do UE4SS desligados (o jogo fechava ao entrar na reserva):", ", ".join(fora))
    except Exception as e:
        print("não consegui conferir o mods.txt do UE4SS:", repr(e))
    ATUALIZADOR = Atualizador(APP.cfg)
    threading.Thread(target=ATUALIZADOR.loop, daemon=True).start()
    porta = APP.cfg["porta"]
    print(f"HS3 Companion {VERSAO}")
    print(f"Pasta do mod: {APP.cfg['pasta_mod']}")
    if not os.path.isdir(APP.cfg["pasta_mod"] or ""):
        print("Mod ainda não instalado: abra o app e siga a tela Instalação.")
    threading.Thread(target=APP.precarregar_relevo, daemon=True, name="relevo").start()
    threading.Thread(target=APP.loop, daemon=True).start()
    threading.Thread(target=APP.vigia, daemon=True).start()
    try:      # 06/12: pesquisa da posição ao vivo dos bandos (só leitura da memória do jogo; só com pedido em dev\)
        import memoria
        memoria.iniciar(APP.cfg.get("pasta_mod"))
        import vigia_ganchos              # 28/12: quando a memória dos ganchos do UE4SS muda (só leitura)
        vigia_ganchos.iniciar()
    except Exception as e:
        print("pesquisa de memória:", e)
    # "0.0.0.0" = também a rede de casa (celular, com PIN). Na primeira vez o Windows pergunta se libera: clique em Permitir.
    endereco = "0.0.0.0" if APP.cfg.get("celular") else "127.0.0.1"
    try:
        servidor = Servidor((endereco, porta), Handler)
    except OSError:
        servidor = Servidor(("127.0.0.1", porta), Handler)
    print(f"App aberto em {url}  (deixe esta janela aberta enquanto joga)")
    if APP.cfg.get("abrir_navegador") and "--sem-navegador" not in sys.argv:
        threading.Timer(1.0, lambda: abrir_janela(url, APP.cfg.get("janela_pc"), True)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        APP.gravar_ao_sair()


if __name__ == "__main__":
    main()
