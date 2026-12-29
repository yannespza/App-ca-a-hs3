"""27/12/2026 (usuário: "vamos criar apenas um desinstalador na versão principal"): tira o app do computador.

Regras:
- Só apaga o que o app criou, pelo nome. O que não conhece fica, e a tela diz o que ficou.
- O save do jogo nunca é tocado.
- O progresso no app (carreiras, fotos, cópias do save) fica, a não ser que a pessoa marque; e aí vai para a Lixeira.
- O UE4SS só sai se não houver outro mod usando ele.
- O HS3Companion.exe não consegue apagar a si mesmo enquanto roda: no fim o app abre a pasta para a pessoa apagar.
"""
import fnmatch
import os
import shutil
import sys

MOD = "HS3Discovery"
NOSSAS_PASTAS_DE_MOD = {MOD.lower(), "shared"}
GERADOS_UE4SS = ("UE4SS.log", "imgui.ini", "crash_*.dmp")
ARQ_APP = ("config.json", "gemini_uso.json", "calibres_todos.json", "travas.json", "alturas_*.json", "relevo_*.json",
           "LEIA-ME.txt", "HS3Companion*.old", "HS3Companion_novo.exe", "ATUALIZAR.cmd")
PASTAS_APP = ("cache", "voz_cao", "voz_cao_teste", "narracao", "prints", "recorte", "_mod_nao_instalado_")
ARQ_PROGRESSO = ("dados_hs3*.json", "censo_hs3*.json", "zonas_*.json", "licencas_todas.json")
PASTAS_PROGRESSO = ("carreiras", "copias_do_save", "trofeus", "backup")
PASTAS_LOCAL = ("narracao", "prints", "voz", "perfil_tela", "perfil_jogo")
LOG, JANELA = "hs3companion.log", "perfil_janela"


def _achar(pasta, padroes, eh_pasta=False):
    try:
        nomes = sorted(os.listdir(pasta))
    except OSError:
        return []
    certo = os.path.isdir if eh_pasta else os.path.isfile
    return [os.path.join(pasta, n) for n in nomes
            if any(fnmatch.fnmatch(n.lower(), p.lower()) for p in padroes) and certo(os.path.join(pasta, n))]


def outros_mods(win64):
    """Mods de outras pessoas na pasta do UE4SS (se houver, o UE4SS fica)."""
    pasta = os.path.join(win64, "ue4ss", "Mods")
    try:
        return sorted(n for n in os.listdir(pasta) if os.path.isdir(os.path.join(pasta, n)) and n.lower() not in NOSSAS_PASTAS_DE_MOD)
    except OSError:
        return []


def plano(base, win64, local):
    """O que sai, para mostrar antes de confirmar."""
    ue = os.path.join(win64, "ue4ss") if win64 else ""
    outros = outros_mods(win64) if win64 else []
    return {"mod": bool(ue) and os.path.isdir(os.path.join(ue, "Mods", MOD)), "ue4ss": bool(ue) and os.path.isdir(ue) and not outros,
            "outros_mods": outros, "pasta_jogo": win64 or "", "pasta_app": base,
            "progresso": [os.path.basename(p) for p in _achar(base, PASTAS_PROGRESSO, True) + _achar(base, ARQ_PROGRESSO)]}


def _apagar(caminhos, erros):
    for c in caminhos:
        try:
            if os.path.isdir(c) and not os.path.islink(c):
                shutil.rmtree(c)
            elif os.path.lexists(c):
                os.remove(c)
        except OSError as e:
            erros.append(f"{c} ({e.strerror or e})")


def tirar_do_jogo(win64, kit):
    """Mod e, se ninguém mais usa, o UE4SS. Devolve os erros (lista vazia = saiu tudo)."""
    erros = []
    if not win64:
        return erros
    ue = os.path.join(win64, "ue4ss")
    fica = bool(outros_mods(win64))
    _apagar([os.path.join(ue, "Mods", MOD)], erros)
    if fica:
        return erros
    # primeiro o carregador: sem ele, o jogo já abre limpo mesmo que algo abaixo falhe
    _apagar([os.path.join(win64, n) for n in ("dwmapi.dll", "dwmapi.dll.desligado")], erros)
    do_kit = []
    for raiz, _, arquivos in os.walk(os.path.join(kit, "ue4ss")):
        do_kit += [os.path.join(ue, os.path.relpath(os.path.join(raiz, a), os.path.join(kit, "ue4ss"))) for a in arquivos]
    _apagar(do_kit + _achar(ue, GERADOS_UE4SS) + [os.path.join(ue, "Mods", "mods.txt.antes_app"), os.path.join(ue, "UE4SS-settings.ini.antes_app")], erros)
    for raiz, _, _ in os.walk(ue, topdown=False):           # só as pastas que ficaram vazias
        try:
            os.rmdir(raiz)
        except OSError:
            pass
    return erros


def lixeira(caminhos):
    """Manda para a Lixeira do Windows. False = não deu, e nada foi apagado de vez."""
    if not caminhos:
        return True
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class Op(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_wchar_p), ("pTo", ctypes.c_wchar_p),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", ctypes.c_wchar_p)]
    lista = ctypes.create_unicode_buffer("\0".join(os.path.abspath(c) for c in caminhos) + "\0\0")
    # apagar | com desfazer (Lixeira), sem perguntar, sem janela de erro nem de progresso
    op = Op(None, 3, ctypes.cast(lista, ctypes.c_wchar_p), None, 0x40 | 0x10 | 0x400 | 0x4, False, None, None)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.fAnyOperationsAborted


def tirar_do_app(base, local, progresso, para_lixeira=lixeira):
    """Configuração, imagens guardadas e, se pedido, o progresso (Lixeira). O registro e a janela ficam para o fim."""
    erros = []
    _apagar(_achar(base, ARQ_APP) + _achar(base, PASTAS_APP, True), erros)
    if local:
        _apagar(_achar(local, PASTAS_LOCAL, True), erros)
    if progresso:
        alvo = _achar(base, PASTAS_PROGRESSO, True) + _achar(base, ARQ_PROGRESSO)
        if not para_lixeira(alvo):
            erros.append("o progresso não foi para a Lixeira; as pastas continuam em " + base)
    return erros


def tirar_janela(local):
    """O perfil da janela do app só sai depois que ela fecha. True = não sobrou nada."""
    p = os.path.join(local, JANELA) if local else ""
    if p and os.path.isdir(p):
        velho = p + "_apagar"
        try:
            os.rename(p, velho)            # com a janela aberta o Windows recusa: tenta de novo depois
        except OSError:
            return False
        shutil.rmtree(velho, True)
    if local and os.path.isdir(local):
        shutil.rmtree(os.path.join(local, JANELA + "_apagar"), True)
        try:
            os.rmdir(local)
        except OSError:
            pass
    return True


def sobrou(base, exe):
    """O que ficou na pasta do app, fora o próprio programa."""
    try:
        return sorted(n for n in os.listdir(base) if n.lower() not in (os.path.basename(exe).lower(), LOG))
    except OSError:
        return []
