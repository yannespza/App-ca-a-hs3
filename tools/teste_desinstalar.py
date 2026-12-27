"""Desinstalador: num jogo e numa pasta de app de mentira, sai só o que é do app. No Windows, usa a Lixeira de verdade."""
import os
import shutil
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "bridge"))
import desinstalador as d  # noqa: E402
import instalador  # noqa: E402

FALHAS = []


def confere(certo, nome):
    print("ok  " if certo else "FALHA", nome)
    if not certo:
        FALHAS.append(nome)


def por(*partes, texto="x"):
    c = os.path.join(*partes)
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "w", encoding="utf-8") as f:
        f.write(texto)
    return c


def tudo(pasta):
    return sorted(os.path.relpath(os.path.join(r, a), pasta).replace("\\", "/") for r, _, arqs in os.walk(pasta) for a in arqs)


def jogo(t):
    w = os.path.join(t, "HS3", "HS3", "Binaries", "Win64")
    por(w, instalador.EXE_JOGO)
    por(w, "tbb12.dll")
    instalador.instalar(w)
    por(w, "ue4ss", "Mods", "HS3Discovery", "state.json")
    por(w, "ue4ss", "Mods", "HS3Discovery", "dev", "a.txt")
    por(w, "ue4ss", "UE4SS.log")
    por(w, "ue4ss", "crash_2026.dmp")
    return w


def app(t):
    b, loc = os.path.join(t, "app"), os.path.join(t, "local", "HS3Companion")
    for a in ("HS3Companion.exe", "config.json", "hs3companion.log", "LEIA-ME.txt", "alturas_Texas_a.json", "relevo_Texas_a.json",
              "HS3Companion.exe.old", "cache/img/1.png", "voz_cao/v.ps1", "carreiras/s0/dados_hs3.json", "copias_do_save/s0/a.sav",
              "backup/dados_hs3_2026.json", "dados_hs3.json", "Divulgacao/card.png", "fotos da familia/1.jpg", "notas.txt"):
        por(b, *a.split("/"))
    for a in ("narracao/1.wav", "perfil_janela/x", "perfil_tela/x", "prints/1.jpg"):
        por(loc, *a.split("/"))
    return b, loc


kit = instalador.kit_ue4ss()
t = tempfile.mkdtemp(prefix="hs3des_")
try:
    w = jogo(t)
    p = d.plano(t, w, "")
    confere(p["mod"] and p["ue4ss"] and not p["outros_mods"], "plano: mod e UE4SS saem quando só o app usa")
    confere(d.tirar_do_jogo(w, kit) == [] and tudo(w) == sorted([instalador.EXE_JOGO, "tbb12.dll"]), "jogo: volta a ter só os arquivos dele")
    confere(not os.path.exists(os.path.join(w, "ue4ss")), "jogo: a pasta vazia do UE4SS também sai")
    confere(d.tirar_do_jogo(w, kit) == [] and d.tirar_do_jogo(None, kit) == [], "jogo: repetir, ou não achar o jogo, não dá erro")

    w = jogo(os.path.join(t, "b"))
    os.replace(os.path.join(w, "dwmapi.dll"), os.path.join(w, "dwmapi.dll.desligado"))
    d.tirar_do_jogo(w, kit)
    confere(tudo(w) == sorted([instalador.EXE_JOGO, "tbb12.dll"]), "jogo: com o mod desligado, o carregador renomeado também sai")

    w = jogo(os.path.join(t, "c"))
    por(w, "ue4ss", "Mods", "OutroMod", "Scripts", "main.lua")
    p = d.plano(t, w, "")
    d.tirar_do_jogo(w, kit)
    confere(p["outros_mods"] == ["OutroMod"] and not p["ue4ss"], "plano: com outro mod, avisa que o UE4SS fica")
    confere(os.path.isfile(os.path.join(w, "dwmapi.dll")) and os.path.isfile(os.path.join(w, "ue4ss", "UE4SS.dll"))
            and os.path.isfile(os.path.join(w, "ue4ss", "Mods", "OutroMod", "Scripts", "main.lua"))
            and not os.path.exists(os.path.join(w, "ue4ss", "Mods", "HS3Discovery")), "jogo: com outro mod, sai só o HS3Discovery")

    w = jogo(os.path.join(t, "e"))
    por(w, "ue4ss", "coisa_minha.txt")
    d.tirar_do_jogo(w, kit)
    confere(tudo(os.path.join(w, "ue4ss")) == ["coisa_minha.txt"], "jogo: arquivo desconhecido na pasta do UE4SS fica")

    b, loc = app(os.path.join(t, "f"))
    fica = ["Divulgacao/card.png", "HS3Companion.exe", "fotos da familia/1.jpg", "hs3companion.log", "notas.txt"]
    prog = ["backup/dados_hs3_2026.json", "carreiras/s0/dados_hs3.json", "copias_do_save/s0/a.sav", "dados_hs3.json"]
    confere(d.plano(b, None, loc)["progresso"] == ["backup", "carreiras", "copias_do_save", "dados_hs3.json"], "plano: mostra o progresso")
    confere(d.tirar_do_app(b, loc, False) == [] and tudo(b) == sorted(fica + prog), "app: sem marcar, o progresso e os arquivos da pessoa ficam")
    confere(tudo(loc) == ["perfil_janela/x"], "app: da pasta local só espera a janela fechar")
    confere(d.tirar_janela(loc) and not os.path.exists(loc), "app: com a janela fechada, a pasta local some")
    confere(d.sobrou(b, os.path.join(b, "HS3Companion.exe")) == ["Divulgacao", "backup", "carreiras", "copias_do_save", "dados_hs3.json",
                                                                "fotos da familia", "notas.txt"], "app: diz o que ficou")
    er = d.tirar_do_app(b, loc, True, para_lixeira=lambda c: False)
    confere(er and tudo(b) == sorted(fica + prog), "app: se a Lixeira falhar, o progresso não é apagado, e avisa")
    pedido = []
    d.tirar_do_app(b, loc, True, para_lixeira=lambda c: pedido.extend(os.path.basename(x) for x in c) or True)
    confere(sorted(pedido) == ["backup", "carreiras", "copias_do_save", "dados_hs3.json"], "app: marcado, só o progresso vai para a Lixeira")
    if sys.platform == "win32":
        confere(d.tirar_do_app(b, loc, True) == [] and tudo(b) == sorted(fica), "Windows: o progresso foi para a Lixeira de verdade")
finally:
    shutil.rmtree(t, True)
print("FALHAS:", len(FALHAS))
sys.exit(1 if FALHAS else 0)
