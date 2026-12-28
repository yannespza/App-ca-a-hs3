"""Popup "O que mudou" automático (04/12/2026). Roda no CI antes de gerar o programa.

Se a versão não trouxe entrada nova no bridge/web/novidades.json, monta uma com a mensagem do commit:
título = 1ª linha; itens = linhas que começam com "- ". E acrescenta, olhando os arquivos que mudaram, se
precisa reinstalar o app do celular (android/) e se precisa fechar e abrir o jogo (mod/).
Só mexe na cópia que vai dentro do programa (não grava no repositório).

uso: python tools/novidades_auto.py <versão> <mensagem do commit> <lista de arquivos mudados> [novidades.json da versão anterior]
"""
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOV = os.path.join(RAIZ, "bridge", "web", "novidades.json")


# scripts do mod que só valem ao reabrir o jogo; os outros são recarregados a cada uso
MOD_FIXO = ("main.lua", "barraca3d.lua", "carreira.lua", "card.lua", "barracas.lua", "cameras.lua", "lugar.lua")


def mod_fixo():
    """MOD_FIXO mais todo script que o mod carrega com modulo("nome.lua"): esses ficam na memória do jogo até ele fechar
    (26/12: painel_tela.lua mudou e o popup dizia que não precisava reabrir o jogo)."""
    import re
    nomes = set(MOD_FIXO)
    pasta = os.path.join(RAIZ, "mod", "HS3Discovery", "Scripts")
    try:
        for arq in os.listdir(pasta):
            if arq.endswith(".lua"):
                with open(os.path.join(pasta, arq), encoding="utf-8") as f:
                    nomes.update(re.findall(r'modulo\("([\w]+\.lua)"\)', f.read()))
    except OSError:
        pass
    return tuple(sorted(nomes))


def precisa(mudados):
    """(jogo, celular): precisa fechar e abrir o jogo? precisa reinstalar o app do celular?"""
    cel = any(m.startswith("android/") for m in mudados)
    fixos = tuple("/" + n for n in mod_fixo())
    jogo = any(m.startswith("ue4ss_kit/") or (m.startswith("mod/") and m.endswith(fixos)) for m in mudados)
    return jogo, cel


def linha_final(mudados):
    jogo, cel = precisa(mudados)
    a = "Precisa reinstalar o app do celular." if cel else "Não precisa reinstalar o app do celular"
    if jogo:
        return ("Precisa fechar e abrir o jogo uma vez (o mod mudou). " + a).rstrip(".") + "."
    return a + (" nem fechar o jogo." if not cel else " Não precisa fechar o jogo.")


def montar(versao, mensagem, mudados):
    linhas = [l.rstrip() for l in mensagem.splitlines()]
    titulo = next((l.strip() for l in linhas if l.strip()), "Atualização")[:90]
    itens = [l.strip()[2:].strip() for l in linhas[1:] if l.strip().startswith("- ")]
    itens = [i for i in itens if i][:8] or ["Melhorias e correções."]
    jogo, cel = precisa(mudados)
    return {"id": "auto-" + versao, "titulo": titulo, "jogo": jogo, "celular": cel, "itens": itens + [linha_final(mudados)]}


def juntar(lista, anterior):
    """08/12: as entradas automáticas não ficam no repositório. Para o popup e o aviso de versão nova mostrarem TUDO
    o que entrou desde a versão do usuário, as automáticas da versão anterior (as que vinham antes da primeira entrada
    que o repositório conhece) entram de novo, logo depois das entradas novas desta versão. Menos as que uma entrada do
    repositório aposenta com "substitui"."""
    ids = {n.get("id") for n in lista}
    ids_ant = {n.get("id") for n in anterior}
    # 28/12: uma entrada do repositório pode aposentar automáticas anteriores que ficaram erradas ("substitui": [ids])
    fora = {i for n in lista for i in (n.get("substitui") or ())}
    guardadas = []
    for n in anterior:
        if n.get("id") in ids:
            break
        if str(n.get("id", "")).startswith("auto-") and n.get("id") not in fora:
            guardadas.append(n)
    novas = [n for n in lista if n.get("id") not in ids_ant]
    velhas = [n for n in lista if n.get("id") in ids_ant]
    if not velhas:              # sem ponto em comum (lista anterior ilegível ou muito antiga): não mexe
        return lista
    return novas + guardadas[:30] + velhas


def main():
    versao = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as f:
        mensagem = f.read()
    with open(sys.argv[3], encoding="utf-8") as f:
        mudados = [l.strip() for l in f if l.strip()]
    with open(NOV, encoding="utf-8") as f:
        lista = json.load(f)
    if "bridge/web/novidades.json" in mudados:
        print("novidades.json já veio com entrada nova nesta versão")
        jogo, cel = precisa(mudados)
        lista[0].setdefault("jogo", jogo)
        lista[0].setdefault("celular", cel)
    elif not any(m.startswith(("bridge/", "mod/", "android/", "ue4ss_kit/")) for m in mudados):
        print("nada do app mudou; sem popup")
    else:
        lista.insert(0, montar(versao, mensagem, mudados))
        print("popup automático:", lista[0]["titulo"])
    if len(sys.argv) > 4 and os.path.exists(sys.argv[4]):          # novidades.json da versão anterior publicada
        try:
            with open(sys.argv[4], encoding="utf-8") as f:
                lista = juntar(lista, json.load(f))
        except (OSError, ValueError) as e:
            print("lista anterior ilegível:", e)
    with open(NOV, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
