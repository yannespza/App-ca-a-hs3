"""A janela do app abre como foi fechada (bridge/janela.py, 30/12).
python tools/teste_janela.py"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import janela  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


sim, nao = (lambda x, y: True), (lambda x, y: False)

confere(janela.args(None, sim) == ["--window-size=1400,900"], "sem nada guardado: tamanho de sempre")
confere(janela.args({"x": 2563, "y": 3, "w": 916, "h": 1560, "max": True}, sim)
        == ["--window-size=916,1560", "--window-position=2563,3", "--start-maximized"], "segundo monitor, maximizada: volta igual")
confere(janela.args({"x": 100, "y": 80, "w": 1200, "h": 800, "max": False}, sim)
        == ["--window-size=1200,800", "--window-position=100,80"], "janela solta: tamanho e lugar")
confere(janela.args({"x": 2563, "y": 3, "w": 916, "h": 1560, "max": True}, nao)
        == ["--window-size=916,1560", "--start-maximized"], "monitor desligado: abre no principal, sem o lugar antigo")
visto = []
janela.args({"x": 100, "y": 80, "w": 1200, "h": 800}, lambda x, y: visto.append((x, y)) or True)
confere(visto == [(700, 480)], "o monitor é procurado no meio da janela")

# o que a página manda é conferido
confere(janela.limpar({"x": -21333, "y": -21333, "w": 900, "h": 1529}) is None, "janela escondida (-21333) não é guardada")
confere(janela.limpar({"x": -32000, "y": -32000, "w": 160, "h": 28}) is None, "janela minimizada não é guardada")
confere(janela.limpar({"x": 0, "y": 0, "w": 200, "h": 100}) is None, "tamanho pequeno demais não é guardado")
confere(janela.limpar({"x": "a", "y": 0, "w": 900, "h": 900}) is None and janela.limpar([1, 2]) is None
        and janela.limpar({"x": 1}) is None and janela.limpar({"x": 1e999, "y": 0, "w": 900, "h": 900}) is None, "lixo não é guardado")
confere(janela.limpar({"x": -8, "y": -8, "w": 2576.4, "h": 1408, "max": 1, "outra": "x"})
        == {"x": -8, "y": -8, "w": 2576, "h": 1408, "max": True}, "maximizada no monitor principal (-8,-8) vale; só as 5 chaves ficam")
confere(janela.args({"x": 0, "y": 0, "w": 99999, "h": 900}, sim) == ["--window-size=1400,900"], "guardado estragado: tamanho de sempre")

# o endereço da janela leva a marca, uma vez só
confere(janela.com_marca("http://localhost:8765") == "http://localhost:8765/?janela=1", "marca no endereço do app")
confere(janela.com_marca("http://localhost:8765/?a=1") == "http://localhost:8765/?a=1&janela=1", "marca junto de outra opção")
confere(janela.com_marca("http://localhost:8765/?janela=1") == "http://localhost:8765/?janela=1", "marca não repete")
confere(janela.monitor_em(0, 0) is True, "fora do Windows, o monitor existe")

print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
