"""Instalação no PC de quem for usar: acha o jogo, instala o UE4SS e o mod HS3Discovery e diz o que falta.

O UE4SS (carregador de mods, licença MIT) e o mod vão dentro do HS3Companion.exe; nada é baixado na instalação.
"""
import glob
import os
import re
import shutil
import string
import sys

import protecao

EXE_JOGO = "HS3-Win64-Shipping.exe"


def recursos():
    """Pasta com os arquivos embutidos no .exe (ou a pasta do repositório, rodando pelo Python)."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS  # type: ignore[attr-defined]
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def kit_ue4ss():
    return os.path.join(recursos(), "ue4ss_kit")


def mod_embutido():
    p = os.path.join(recursos(), "HS3Discovery")
    return p if os.path.isdir(p) else os.path.join(recursos(), "mod", "HS3Discovery")


def win64_de(pasta):
    """Aceita a pasta do jogo em qualquer nível (…\\common\\HS3, …\\HS3\\HS3, …\\Win64) e devolve a Win64."""
    if not pasta:
        return None
    pasta = os.path.normpath(pasta.strip().strip('"'))
    candidatos = [pasta, os.path.join(pasta, "Binaries", "Win64"), os.path.join(pasta, "HS3", "Binaries", "Win64")]
    # subiu demais? (ex.: escolheu …\Win64\ue4ss\Mods\HS3Discovery)
    p = pasta
    for _ in range(4):
        p = os.path.dirname(p)
        candidatos.append(p)
    for c in candidatos:
        if os.path.isfile(os.path.join(c, EXE_JOGO)):
            return c
    return None


def raiz_jogo(win64):
    """…\\common\\HS3\\HS3\\Binaries\\Win64 -> …\\common\\HS3"""
    return os.path.dirname(os.path.dirname(os.path.dirname(win64))) if win64 else None


def _bibliotecas_steam():
    pastas = []
    try:
        import winreg
        for raiz, chave in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(raiz, chave) as k:
                    for nome in ("SteamPath", "InstallPath"):
                        try:
                            pastas.append(winreg.QueryValueEx(k, nome)[0])
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass
    libs = []
    for s in pastas:
        s = os.path.normpath(s)
        libs.append(s)
        vdf = os.path.join(s, "steamapps", "libraryfolders.vdf")
        try:
            with open(vdf, encoding="utf-8", errors="ignore") as f:
                for linha in f:
                    linha = linha.strip()
                    if linha.startswith('"path"'):
                        libs.append(os.path.normpath(linha.split('"')[3].replace("\\\\", "\\")))
        except OSError:
            pass
    return libs


def achar_jogo():
    """Procura o Hunting Simulator 3 nas bibliotecas da Steam e nos lugares comuns de cada disco."""
    candidatos = [os.path.join(l, "steamapps", "common", "HS3") for l in _bibliotecas_steam()]
    if os.name == "nt":
        for letra in string.ascii_uppercase:
            d = f"{letra}:\\"
            if not os.path.exists(d):
                continue
            for sub in (r"SteamLibrary\steamapps\common\HS3", r"Steam\steamapps\common\HS3",
                        r"Program Files (x86)\Steam\steamapps\common\HS3", r"Program Files\Steam\steamapps\common\HS3",
                        r"Jogos\SteamLibrary\steamapps\common\HS3", r"Games\SteamLibrary\steamapps\common\HS3"):
                candidatos.append(os.path.join(d, sub))
    vistos = set()
    for c in candidatos:
        w = win64_de(c)
        if w and os.path.normcase(w) not in vistos:
            vistos.add(os.path.normcase(w))
            return w
    return None


def pasta_save():
    """Onde o jogo grava o progresso (só para mostrar; o app não mexe no save)."""
    base = os.environ.get("LOCALAPPDATA") or ""
    for c in (os.path.join(base, "HS3", "Saved", "SaveGames"), os.path.join(base, "HS3")):
        if c and os.path.isdir(c):
            return c
    return None


def situacao(win64):
    if not win64 or not os.path.isfile(os.path.join(win64, EXE_JOGO)):
        return {"jogo": False, "ue4ss": False, "mod": False, "win64": win64}
    ue = os.path.join(win64, "ue4ss")
    mod = os.path.join(ue, "Mods", "HS3Discovery")
    return {
        "jogo": True, "win64": win64, "raiz": raiz_jogo(win64),
        "ue4ss": os.path.isfile(os.path.join(win64, "dwmapi.dll")) and os.path.isfile(os.path.join(ue, "UE4SS.dll")),
        "mod": os.path.isfile(os.path.join(mod, "Scripts", "main.lua")) and os.path.isfile(os.path.join(mod, "enabled.txt")),
        "pasta_mod": mod, "save": pasta_save(),
    }


def _copiar_arvore(origem, destino, sobrescrever=True):
    for raiz, _, arquivos in os.walk(origem):
        alvo = os.path.join(destino, os.path.relpath(raiz, origem))
        os.makedirs(alvo, exist_ok=True)
        for a in arquivos:
            d = os.path.join(alvo, a)
            if sobrescrever or not os.path.exists(d):
                shutil.copy2(os.path.join(raiz, a), d)


def instalar(win64):
    """Instala o UE4SS (só se faltar) e o mod. Não apaga nada do jogo nem do save."""
    s = situacao(win64)
    if not s["jogo"]:
        raise RuntimeError("Não achei o jogo nesta pasta (falta o HS3-Win64-Shipping.exe).")
    achados = protecao.procurar(win64)              # 23/12: com anti-trapaça no jogo, o mod não entra
    if achados:
        raise RuntimeError(f"o jogo tem {achados[0]['nome']}, e usar o mod assim pode dar banimento.")
    if not s["ue4ss"]:
        kit = kit_ue4ss()
        if not os.path.isdir(kit):
            raise RuntimeError("Os arquivos do UE4SS não vieram dentro do programa.")
        # se já existir um UE4SS de outra pessoa, mantém as configurações dela
        _copiar_arvore(kit, win64, sobrescrever=False)
        for obrig in ("dwmapi.dll", os.path.join("ue4ss", "UE4SS.dll")):
            shutil.copy2(os.path.join(kit, obrig), os.path.join(win64, obrig))
    origem = mod_embutido()
    if not os.path.isdir(origem):
        raise RuntimeError("O mod HS3Discovery não veio dentro do programa.")
    destino = os.path.join(win64, "ue4ss", "Mods", "HS3Discovery")
    _copiar_arvore(origem, destino, sobrescrever=True)
    open(os.path.join(destino, "enabled.txt"), "a").close()
    desligar_mods_exemplo(win64)
    desligar_ganchos_sem_uso(win64)
    return situacao(win64)


# 29/12: ganchos do UE4SS que o mod não usa. Cada gancho ligado guarda o começo de uma função do jogo num pedaço da memória
# comum do processo (docs/descobertas-tecnicas-hs3.md); em 28/12 (10h55 e 12h47) e 29/12 (11h21) o jogo fechou ao executar
# o do ProcessLocalScriptFunction, por onde passavam os ganchos de Blueprint do binóculo, do chamado e do "segure E". O mod
# lê os três sem gancho (Scripts/avisos.lua) e estes quatro ficam desligados. BeginPlay e EndPlay rodam a cada ator que
# nasce ou some e só servem a funções do UE4SS que o mod não chama. Os ganchos de função nativa (abate, tecla E das câmeras)
# não dependem de nenhum deles.
GANCHOS_SEM_USO = ("HookProcessInternal", "HookProcessLocalScriptFunction", "HookBeginPlay", "HookEndPlay")


def desligar_ganchos_sem_uso(win64):
    """Põe os GANCHOS_SEM_USO em 0 no UE4SS-settings.ini do jogo, sem tocar no resto. Guarda uma cópia do original
    (UE4SS-settings.ini.antes_app) na primeira vez. Vale na próxima vez que o jogo abrir. Devolve os que desligou."""
    caminho = os.path.join(win64, "ue4ss", "UE4SS-settings.ini")
    if not os.path.isfile(caminho):
        return []
    with open(caminho, "rb") as f:
        bruto = f.read()
    texto = bruto.decode("utf-8", "replace")
    desligados = []

    def trocar(m):
        if m.group(2) in GANCHOS_SEM_USO and m.group(4) != "0":
            desligados.append(m.group(2))
            return m.group(1) + m.group(2) + m.group(3) + "0"
        return m.group(0)
    novo = re.sub(r"(?m)^([ \t]*)(Hook\w+)([ \t]*=[ \t]*)(\d+)", trocar, texto)
    if not desligados:
        return []
    copia = caminho + ".antes_app"
    if not os.path.exists(copia):
        with open(copia, "wb") as f:
            f.write(bruto)
    tmp = caminho + ".tmp"
    with open(tmp, "wb") as f:
        f.write(novo.encode("utf-8"))
    os.replace(tmp, caminho)
    return desligados


def desligar_mods_exemplo(win64):
    """09/12 (atualização Advanced Dogs): com os mods de exemplo do UE4SS ligados (CheatManagerEnabler, ConsoleEnabler,
    KismetDebugger, EventViewer...), vindos de uma instalação antiga do UE4SS, o jogo FECHAVA ao entrar na reserva;
    com eles desligados, entrou e o autoteste passou inteiro (Claude, pelo PC do usuário). O app só precisa do
    HS3Discovery (ligado pelo enabled.txt da pasta dele): no mods.txt tudo fica ': 0'. Guarda uma cópia do original
    (mods.txt.antes_app) na primeira vez. Devolve a lista dos que desligou."""
    caminho = os.path.join(win64, "ue4ss", "Mods", "mods.txt")
    if not os.path.isfile(caminho):
        return []
    with open(caminho, "rb") as f:
        bruto = f.read()
    texto = bruto.decode("utf-8", "replace").lstrip("\ufeff")
    nl = "\r\n" if "\r\n" in texto else "\n"
    desligados, linhas = [], []
    for linha in texto.splitlines():
        m = re.match(r"^\s*([^;:\s][^:]*?)\s*:\s*1\s*$", linha)
        if m and m.group(1) != "HS3Discovery":
            desligados.append(m.group(1))
            linhas.append(f"{m.group(1)} : 0")
        else:
            linhas.append(linha)
    if not desligados:
        return []
    copia = caminho + ".antes_app"
    if not os.path.exists(copia):
        with open(copia, "wb") as f:
            f.write(bruto)
    tmp = caminho + ".tmp"
    with open(tmp, "wb") as f:
        f.write((nl.join(linhas) + nl).encode("utf-8"))
    os.replace(tmp, caminho)
    return desligados


def escolher_pasta(titulo="Escolha a pasta do Hunting Simulator 3"):
    """Abre a janela do Windows para escolher uma pasta (no PC onde o app roda)."""
    try:
        import tkinter
        from tkinter import filedialog
        r = tkinter.Tk()
        r.withdraw()
        r.attributes("-topmost", True)
        p = filedialog.askdirectory(title=titulo, mustexist=True)
        r.destroy()
        return os.path.normpath(p) if p else None
    except Exception:
        return None


def arquivos_mod_iguais(win64):
    """True se os scripts do mod no jogo são os mesmos do programa (senão: reinstalar / atualizar)."""
    origem = os.path.join(mod_embutido(), "Scripts")
    destino = os.path.join(win64 or "", "ue4ss", "Mods", "HS3Discovery", "Scripts")
    for a in glob.glob(os.path.join(origem, "*.lua")):
        b = os.path.join(destino, os.path.basename(a))
        try:
            with open(a, "rb") as fa, open(b, "rb") as fb:
                if fa.read() != fb.read():
                    return False
        except OSError:
            return False
    return True
