"""O app não pesa no jogo (30/12/2026): a busca do líder do bando na memória só roda parado, dorme entre os blocos e desiste.
uso: python tools/teste_leveza.py   (sai com código 1 se algo quebrar)"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bridge"))
import memoria  # noqa: E402

falhas = []


def confere(cond, nome):
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


class Leitor:
    """200 MB de memória de mentira, sem a tabela."""
    pid = 7

    def __init__(self): self.lidos = 0

    @staticmethod
    def _pid(): return 7

    def regioes(self, *_): return [(0x1000000 * i, memoria.BLOCO) for i in range(1, 51)]
    def ler(self, base, n): self.lidos += 1; return bytes(n)
    def fechar(self): pass


BICHOS = {i: (1000.0 * i, 500.0 * i) for i in range(1, 11)}
lt, t0, c0 = Leitor(), time.perf_counter(), time.process_time()
confere(memoria.achar_tabela_local(lt, BICHOS) is None and lt.lidos >= 50, "sem a tabela: varre tudo e devolve nada")
gasto, passou = time.process_time() - c0, time.perf_counter() - t0
confere(gasto < 0.5 * passou, f"a busca ocupa menos de meio núcleo ({100 * gasto / passou:.0f}%)")

plataforma, sys.platform = sys.platform, "win32"
pedidos, relogio = [], [1000000.0]
memoria.Leitor, hora = Leitor, time.time
memoria.time.time = lambda: relogio[0]
try:
    t = memoria.TabelaLocal()

    def buscar(lt_, pos):
        pedidos.append(relogio[0])
        t.buscando, t.falhas, t.estado = False, t.falhas + 1, "não achou"
    t._buscar = buscar

    def passa(seg, bichos):
        for k in range(int(seg // 10)):
            relogio[0] += 10
            t.lideres(bichos(k))
            time.sleep(0.002)

    passa(1200, lambda k: {k * 5 + i: (0.0, 0.0) for i in range(10)})
    confere(not pedidos, "andando ou de carro (os bichos em volta mudam): não procura")
    passa(50, lambda k: BICHOS)
    confere(not pedidos, "acabou de parar: ainda não procura")
    passa(60, lambda k: BICHOS)
    confere(len(pedidos) == 1, "parado há 1 minuto: procura uma vez")
    passa(500, lambda k: BICHOS)
    confere(len(pedidos) == 1, "não achou: a próxima busca só 10 minutos depois")
    passa(7200, lambda k: BICHOS)
    confere(len(pedidos) == memoria.TENTATIVAS, f"depois de {memoria.TENTATIVAS} buscas sem achar, desiste até o jogo ser reaberto")
finally:
    sys.platform, memoria.time.time = plataforma, hora

print(f"\nFALHAS: {len(falhas)}")
sys.exit(1 if falhas else 0)
