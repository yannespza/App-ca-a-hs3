"""A vez de cada tarefa do app (29/12/2026).

O app faz várias coisas ao mesmo tempo (o ciclo, a leitura do save, a página, a voz), mas o Python só deixa uma andar por
vez. Quem quer a vez espera até 5 ms por ela (de fábrica), e perde a vez a cada arquivo que abre. Com o save sendo lido
em segundo plano (1,4 a 1,7 s no PC do usuário, a cada gravação do jogo), o ciclo, que abre dezenas de arquivinhos,
esperava 5 ms ou mais em cada um: 542 ms no lugar de menos de 1 ms (medido em 29/12). No registro de 28/12, 108 dos 167
ciclos lentos caíam junto da leitura do save. Com a espera em 0,1 ms o mesmo ciclo leva 26 ms, e o save é lido no mesmo tempo.
"""
import sys

ESPERA_S = 0.0001


def ajustar():
    sys.setswitchinterval(ESPERA_S)
