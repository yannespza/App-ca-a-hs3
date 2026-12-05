"""Popup "O que mudou" automático (04/12/2026). Roda no CI antes de gerar o programa.

Se a versão não trouxe entrada nova no bridge/web/novidades.json, monta uma com a mensagem do commit:
título = 1ª linha; itens = linhas que começam com "- ". E acrescenta, olhando os arquivos que mudaram, se
precisa reinstalar o app do celular (android/) e se precisa fechar e abrir o jogo (mod/).
Só mexe na cópia que vai dentro do programa (não grava no repositório).

uso: python tools/novidades_auto.py <versão> <arquivo com a mensagem do commit> <arquivo com a lista de arquivos mudados>
"""
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOV = os.path.join(RAIZ, "bridge", "web", "novidades.json")


def linha_final(mudados):
    cel = any(m.startswith("android/") for m in mudados)
    jogo = any(m.startswith("mod/") or m.startswith("ue4ss_kit/") for m in mudados)
    a = "Precisa reinstalar o app do celular." if cel else "Não precisa reinstalar o app do celular"
    if jogo:
        return ("Precisa fechar e abrir o jogo uma vez (o mod mudou). " + a).rstrip(".") + "."
    return a + (" nem fechar o jogo." if not cel else " Não precisa fechar o jogo.")


def montar(versao, mensagem, mudados):
    linhas = [l.rstrip() for l in mensagem.splitlines()]
    titulo = next((l.strip() for l in linhas if l.strip()), "Atualização")[:90]
    itens = [l.strip()[2:].strip() for l in linhas[1:] if l.strip().startswith("- ")]
    itens = [i for i in itens if i][:8] or ["Melhorias e correções."]
    return {"id": "auto-" + versao, "titulo": titulo, "itens": itens + [linha_final(mudados)]}


def main():
    versao = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as f:
        mensagem = f.read()
    with open(sys.argv[3], encoding="utf-8") as f:
        mudados = [l.strip() for l in f if l.strip()]
    if "bridge/web/novidades.json" in mudados:
        print("novidades.json já veio com entrada nova nesta versão")
        return
    if not any(m.startswith(("bridge/", "mod/", "android/", "ue4ss_kit/")) for m in mudados):
        print("nada do app mudou; sem popup")
        return
    with open(NOV, encoding="utf-8") as f:
        lista = json.load(f)
    lista.insert(0, montar(versao, mensagem, mudados))
    with open(NOV, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=1)
    print("popup automático:", lista[0]["titulo"])


if __name__ == "__main__":
    main()
