"""Testes da rapidez do app (29/12/2026): a vez de cada tarefa (bridge/ritmo.py) e o relevo lido antes da hora.
O teste imita a leitura do save: uma conta pesada em segundo plano, com o ciclo abrindo muitos arquivinhos ao mesmo tempo.

uso: python tools/teste_ritmo.py        (sai com código 1 se algo quebrar)
"""
import json
import os
import re
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "bridge"))
import ritmo  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


pasta = tempfile.mkdtemp()
arq = os.path.join(pasta, "a.json")
with open(arq, "w", encoding="utf-8") as f:
    f.write("{}")


def ciclo(n=60):
    t = time.perf_counter()
    for _ in range(n):
        with open(arq, "rb") as f:
            f.read()
    return time.perf_counter() - t


def com_conta_pesada():
    parar = []

    def conta():
        x = 0
        while not parar:
            x = (x * 31 + 7) % 1000003
    th = threading.Thread(target=conta, daemon=True)
    th.start()
    time.sleep(0.05)
    v = sorted(ciclo() for _ in range(5))[2]
    parar.append(1)
    th.join()
    return v


antes = sys.getswitchinterval()
so = ciclo()
velho = com_conta_pesada()
ritmo.ajustar()
novo = com_conta_pesada()
print(f"     ({os.name}, Python {sys.version.split()[0]}) 60 arquivos: sozinho {so * 1000:.1f} ms; com conta pesada ao lado {velho * 1000:.0f} ms; com o ajuste {novo * 1000:.0f} ms")
confere(sys.getswitchinterval() <= 0.00011, "o ajuste vale")
confere(novo < velho / 3, "com o save sendo lido, o ciclo espera pelo menos 3 vezes menos")
fonte = open(os.path.join(os.path.dirname(AQUI), "bridge", "companion.py"), encoding="utf-8").read()
confere(re.search(r"def main\(\):\n    global [^\n]+\n    ritmo\.ajustar\(\)", fonte), "o app faz o ajuste ao abrir")

# relevo lido antes da hora: uma vez só, e quem precisar no meio espera o fim (a altura do teleporte sai dele)
import companion  # noqa: E402
base_antes, companion.BASE_DIR = companion.BASE_DIR, pasta
try:
    for nv, idade in (("Texas_a", 100), ("Colorado_BlockOut", 0)):
        p = os.path.join(pasta, f"relevo_{nv}.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"passo": 1000, "z": {f"{i},0": i for i in range(50)}}, f)
        os.utime(p, (time.time() - idade,) * 2)
    k = companion.Companion.__new__(companion.Companion)
    k.cfg, k.nivel = {}, lambda: "Colorado_BlockOut"
    lidos, ler = [], companion.carregar_json

    def devagar(c, *a):
        lidos.append(os.path.basename(c))
        time.sleep(0.3)
        return ler(c, *a)
    companion.carregar_json = devagar
    try:
        th = threading.Thread(target=k.precarregar_relevo)
        th.start()
        time.sleep(0.1)
        r = k.relevo_obj()
        th.join()
    finally:
        companion.carregar_json = ler
    confere(len(r.z) == 50 and lidos == ["relevo_Colorado_BlockOut.json"], f"relevo da última reserva, lido uma vez só ({lidos})")
    k.nivel = lambda: "Texas_a"
    confere(len(k.relevo_obj().z) == 50, "a outra reserva é lida quando precisa, como antes")
finally:
    companion.BASE_DIR = base_antes
sys.setswitchinterval(antes)
print("FALHAS:", len(falhas), falhas or "")
sys.exit(1 if falhas else 0)
