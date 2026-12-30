"""Compatibilidade com atualizações do jogo.

1. Impressão digital do jogo: tamanho + data do executável e do pacote principal (muda em toda atualização/DLC).
2. Quando muda: o app pede ao mod um autoteste (Scripts/autoteste.lua, só leitura) dentro da reserva.
3. Cada função do app que mexe no jogo pertence a um grupo; grupo que falhou no autoteste fica desligado
   (o app continua funcionando no resto) até a próxima versão do app/mod corrigir.
4. Mod mudo: o jogo está aberto mas o mod não escreve nada (UE4SS não carregou depois da atualização).
"""
import ctypes
import json
import os
import time
import subprocess

EXE = "HS3-Win64-Shipping.exe"

# comando do mod -> grupo do autoteste
GRUPO_DO_COMANDO = {
    "add_credits": "dinheiro", "cobrar": "dinheiro", "comprar": "dinheiro", "municao": "dinheiro",
    "add_rep": "reputacao", "pin": "pino", "unpin": "pino", "teleport": "pino", "dormir": "dormir",
    "mochila": "mochila", "licenca": "licencas", "licencas": "licencas", "carro": "veiculo",
    "export_map": "mapa", "nevoa": "mapa",
    "cao": "cao", "cao_ir": "cao", "cao_mira": "cao", "cao_teleporte": "cao",      # 02/12
    "relevo": "relevo", "visada": "relevo",
    "exportar_dados": "imagens", "nitido": "imagens",                               # 08/12
}

# 08/12: leituras pesadas de imagens do jogo. Depois de uma atualização do jogo só rodam com o autoteste
# da versão nova já feito (é o ponto que mais depende de como o jogo carrega as texturas).
SO_COM_AUTOTESTE = {"exportar_dados", "nitido"}

NOMES = {
    "leitura": "Leitura de dinheiro, reputação e hora", "binoculo": "Animal marcado no binóculo",
    "abate": "Abates", "dinheiro": "Créditos, multas e compras", "reputacao": "Reputação",
    "pino": "Pino e teleporte", "dormir": "Passar o tempo", "mochila": "Mochila, munição e acessórios",
    "licencas": "Licenças", "contratos": "Contratos do jogo", "hud": "Caixa de objetivos (HUD)",
    "card": "Ficha do app no jogo", "mapa": "Mapa, névoa e pontos", "veiculo": "Veículo",
    "cao": "Comandos do cão pelo app", "relevo": "Relevo e visão da espreita", "mapa_itens": "Barracas e espreita no mapa do jogo",
    "barraca3d": "Barraca 3D no jogo", "imagens": "Leitura de ícones e fotos do jogo", "feridos": "Feridos e abatidos no mapa",
    "horarios": "Agenda das espécies", "situacoes": "Cards de som, zona e pegada",
    "trofeus": "Sala de troféus do jogo", "tocas": "Tocas e caça pequena",
}


def pastas(pasta_mod):
    """(Win64, Content/Paks) a partir da pasta do mod (...\\Win64\\ue4ss\\Mods\\HS3Discovery)."""
    if not pasta_mod:
        return None, None
    win64 = os.path.abspath(os.path.join(pasta_mod, "..", "..", ".."))
    paks = os.path.abspath(os.path.join(win64, "..", "..", "Content", "Paks"))
    return win64, paks


def versao_exe(caminho):
    """Versão do arquivo do executável (Windows), ou None."""
    if os.name != "nt":
        return None
    try:
        tam = ctypes.windll.version.GetFileVersionInfoSizeW(caminho, None)
        if not tam:
            return None
        buf = ctypes.create_string_buffer(tam)
        ctypes.windll.version.GetFileVersionInfoW(caminho, 0, tam, buf)
        p = ctypes.c_void_p()
        n = ctypes.c_uint()
        ctypes.windll.version.VerQueryValueW(buf, "\\", ctypes.byref(p), ctypes.byref(n))
        info = ctypes.cast(p, ctypes.POINTER(ctypes.c_uint32 * 13)).contents
        ms, ls = info[4], info[5]
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        return None


def impressao(pasta_mod):
    """Impressão digital da instalação do jogo: muda quando o jogo atualiza ou ganha DLC."""
    win64, paks = pastas(pasta_mod)
    if not win64:
        return None, None
    partes = []
    exe = os.path.join(win64, EXE)
    try:
        st = os.stat(exe)
        partes.append(f"exe{st.st_size}-{int(st.st_mtime)}")
    except OSError:
        return None, None
    try:
        for nome in sorted(os.listdir(paks)):
            if nome.endswith(".utoc") or nome.endswith(".pak"):
                st = os.stat(os.path.join(paks, nome))
                partes.append(f"{nome}{st.st_size}")
    except OSError:
        pass
    return "|".join(partes), versao_exe(exe)


def jogo_rodando():
    """O executável do jogo está aberto? (Windows; sem abrir janela)."""
    if os.name != "nt":
        return False
    try:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH"], capture_output=True, text=True,
                           timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return EXE.lower() in (r.stdout or "").lower()
    except Exception:
        return False


def ue4ss_falhou(pasta_mod, mod_respondeu_em, agora=None):
    """17/12: o UE4SS falhou ao iniciar nesta abertura do jogo? O registro dele (ue4ss/UE4SS.log, refeito a cada
    abertura) termina com "Fatal Error" e o mod não escreveu nada depois disso. Só olha o fim do arquivo."""
    if not pasta_mod:
        return False
    log = os.path.normpath(os.path.join(pasta_mod, "..", "..", "UE4SS.log"))
    try:
        mt = os.path.getmtime(log)
        if (mod_respondeu_em or 0) > mt or (agora or time.time()) - mt < 15:     # o mod respondeu, ou o registro ainda está sendo escrito
            return False
        with open(log, "rb") as f:
            f.seek(max(0, os.path.getsize(log) - 6000))
            fim = f.read().decode("utf-8", "ignore")
    except OSError:
        return False
    return "Fatal Error" in fim


def ler_autoteste(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f), os.path.getmtime(caminho)
    except (OSError, ValueError):
        return None, None


def ruins(compat):
    """Grupos que falharam no último autoteste desta versão do jogo."""
    at = (compat or {}).get("autoteste") or {}
    if (compat or {}).get("autoteste_impressao") != (compat or {}).get("impressao"):
        return set()
    return {g for g, r in (at.get("grupos") or {}).items() if not r.get("ok")}


def autoteste_pendente(compat):
    """O jogo mudou e o autoteste da versão nova ainda não rodou (roda sozinho ao entrar numa reserva)."""
    c = compat or {}
    return bool(c.get("autoteste_impressao")) and c.get("autoteste_impressao") != c.get("impressao")


def resumo(compat, mod_mudo):
    at = (compat or {}).get("autoteste") or {}
    grupos = []
    for g, r in sorted((at.get("grupos") or {}).items(), key=lambda x: NOMES.get(x[0], x[0])):
        grupos.append({"grupo": g, "nome": NOMES.get(g, g), "ok": r.get("ok"), "pulado": r.get("pulado"),
                       "falhas": r.get("falhas") or [], "avisos": r.get("avisos") or []})
    atual = (compat or {}).get("autoteste_impressao") == (compat or {}).get("impressao")
    return {"versao_jogo": (compat or {}).get("versao_jogo"), "mudou_em": (compat or {}).get("mudou_em"),
            "testado_em": at.get("ts") if atual else None, "atual": atual, "grupos": grupos if atual else [],
            "ruins": sorted(ruins(compat)), "mod_mudo": bool(mod_mudo),
            "precisa_reler": bool((compat or {}).get("precisa_reler")), "historico": (compat or {}).get("historico", [])[-5:]}
