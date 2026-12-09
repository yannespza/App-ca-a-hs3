"""Testes dos comandos do cão por voz (bridge/voz_cao.py): frases, assobio e a opção nos Ajustes.
O reconhecedor do Windows e o microfone só existem no PC do usuário; aqui vale a parte que não depende deles.
python tools/teste_voz.py"""
import array
import math
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import voz_cao  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


# ---- frases
fr = voz_cao.montar_frases(["Callback", "Heel", "Stay", "Retrieve", "Trail", "Treat", "GotoLocation"])
confere(voz_cao.acao_da_frase("Vem", fr) == "Callback", "\"Vem\" chama o cão")
confere(voz_cao.acao_da_frase("vem cá", fr) == "Callback", "\"vem cá\" chama o cão")
confere(voz_cao.acao_da_frase("Fica!", fr) == "Stay", "\"Fica!\" = fica")
confere(voz_cao.acao_da_frase("vai lá", fr) == "mira", "\"vai lá\" = onde você mira")
confere(voz_cao.acao_da_frase("cheira isso", fr) == "Trail", "\"cheira isso\" = rastrear")
confere(voz_cao.acao_da_frase("CHEIRA ISSO", fr) == "Trail", "maiúsculas e sem acento contam igual")
confere(voz_cao.acao_da_frase("busca", fr) == "Retrieve", "\"busca\" = traz")
confere(voz_cao.acao_da_frase("muito bem", fr) == "Treat", "\"muito bem\" = carinho")
confere(voz_cao.acao_da_frase("junto", fr) == "Heel", "\"junto\" = junto")
confere(voz_cao.acao_da_frase("abacaxi", fr) is None, "palavra fora da lista não manda nada")
confere(voz_cao.acao_da_frase("", fr) is None, "texto vazio não manda nada")
confere("segue" not in fr, "\"segue\" só existe se o jogo tiver o comando Follow")
fr2 = voz_cao.montar_frases(["Callback", "Follow", "Bay", "Point"],
                            {"Bay": "Acuar", "Point": "Amarrar (apontar a caça)"})
confere(voz_cao.acao_da_frase("segue", fr2) == "Follow", "com Follow no jogo, \"segue\" vale")
confere(voz_cao.acao_da_frase("acua", fr2) == "Bay", "comando novo do jogo (Acuar) ganha a palavra \"acua\"")
confere(voz_cao.acao_da_frase("aponta", fr2) == "Point", "comando novo (apontar) ganha \"aponta\"")
confere(voz_cao.acao_da_frase("vem", fr2) == "Callback", "comando novo não troca as palavras da base")
confere(all(isinstance(f, str) and f for f in fr2), "todas as frases são texto")


# ---- assobio
TAXA = 16000


def tom(freq, seg, amp=8000, ruido=0):
    return array.array("h", [int(max(-32767, min(32767, amp * math.sin(2 * math.pi * freq * i / TAXA)
                                                   + random.uniform(-ruido, ruido)))) for i in range(int(TAXA * seg))])


def em_blocos(a, n=1024):
    return [a[i:i + n] for i in range(0, len(a), n)]


def detecta(amostras):
    d = voz_cao.Assobio()
    for b in em_blocos(amostras):
        d.alimentar(b)
    return d.achou


random.seed(9)
confere(detecta(tom(1800, 0.6)), "assobio limpo de 1.800 Hz por 0,6 s é reconhecido")
confere(detecta(tom(1200, 0.6, ruido=1500)), "assobio de 1.200 Hz com chiado de fundo é reconhecido")
confere(not detecta(tom(1800, 0.15)), "bipe curto (0,15 s) não conta")
confere(not detecta(array.array("h", [0] * TAXA)), "silêncio não conta")
confere(not detecta(array.array("h", [int(random.uniform(-9000, 9000)) for _ in range(TAXA)])), "chiado (vento, \"sss\") não conta")
fala = array.array("h", [int(4000 * math.sin(2 * math.pi * (140 + 40 * math.sin(i / 900)) * i / TAXA)
                            + 2500 * math.sin(2 * math.pi * 280 * i / TAXA) + 1500 * math.sin(2 * math.pi * 520 * i / TAXA))
                        for i in range(TAXA)])
confere(not detecta(fala), "voz grave (fala) não conta como assobio")
confere(not detecta(tom(1800, 0.6, amp=200)), "assobio fraco demais (longe do microfone) não conta")


# ---- PowerShell: o script tem o que o reconhecedor do Windows precisa
s = voz_cao.SCRIPT_PS
for trecho in ("SpeechRecognitionListConstraint", "pt-BR", "CompileConstraintsAsync", "RecognizeAsync",
               "voz_cao_frases.json", "voz_cao_parar.flag", "ReadLine()"):
    confere(trecho in s, f"script do PowerShell usa {trecho}")


# ---- mixin fora do Windows: não abre nada
class Falso(voz_cao.VozCao):
    CAO_NOMES_PROVAVEIS = {}

    def __init__(self, ligado):
        self.cfg = {"voz_cao": ligado}

    def comandos_cao_jogo(self):
        return []


f = Falso(True)
f.cuidar_voz_cao()
confere(os.name == "nt" or getattr(f, "_voz_thread", None) is None, "fora do Windows a voz não abre nada")
confere(Falso(False).voz_cao_status() == {"ligado": False}, "desligada: status só diz desligada")
confere(Falso(True).voz_cao_status()["ligado"] is True, "ligada: status mostra a situação")

print()
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
