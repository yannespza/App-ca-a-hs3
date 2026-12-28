"""28/12: vigia da memória dos ganchos do UE4SS (bridge/vigia_ganchos.py), com uma memória de mentira."""
import os
import struct
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "bridge"))
import vigia_ganchos as v  # noqa: E402

falhas = 0


def confere(ok, nome):
    global falhas
    falhas += not ok
    print(("ok    " if ok else "FALHA ") + nome)


BASE = 0x7FF000000000
MEM, PROT = {}, {}


def por(end, dados):
    MEM[end] = dados


def ler(end, tam):
    d = MEM.get(end)
    return d[:tam] if d and len(d) >= tam else None


def consultar(end):
    return PROT.get(end, (0, 0))


def gancho(rva, inst, nome, tramp):
    por(BASE + rva, struct.pack("<Q", inst))
    por(inst + 0x1000, nome.encode("utf-16-le"))
    por(inst, struct.pack("<QQQQQ", inst + 0x1000, len(nome), 0, 0x5000 if tramp else 0, tramp))


gancho(0x1360D70, 0x20000000, "ProcessLocalScriptFunction", 0x1DEE9D27E30)
gancho(0x1360D60, 0x21000000, "ProcessInternal", 0)                 # existe, mas não está instalado
gancho(0x1360D40, 0x22000000, "lixo %%", 0x1234560)
TRAMP = bytearray(b"\x48\x89\x5c\x24\x20\x56\x57\x41\x56\xff\x25\x49\x00\x00\x00" + bytes(73) + struct.pack("<Q", 0x7FF79596FAC9) + bytes(8))
por(0x1DEE9D27E30, bytes(TRAMP))
PROT[0x1DEE9D27E30] = (0x1000, 0x40)

r1 = v.retrato(ler, consultar, BASE)
confere(set(r1) == {"ProcessLocalScriptFunction"}, "só o gancho instalado e com nome de verdade entra")
confere(v.bom(r1["ProcessLocalScriptFunction"]), "RWX é permissão boa")
confere(v.mudancas({}, r1)[0].startswith("novo: ") and "volta para 0x7ff79596fac9" in v.mudancas({}, r1)[0], "primeira leitura: anota o gancho e para onde ele volta")
confere(v.mudancas(r1, v.retrato(ler, consultar, BASE)) == [], "nada mudou: nada no registro")
pisado = bytearray(TRAMP)
pisado[88:96] = struct.pack("<Q", 0x1DEE9D27E30)             # alguém escreveu por cima do endereço de volta
por(0x1DEE9D27E30, bytes(pisado))
lin = v.mudancas(r1, v.retrato(ler, consultar, BASE))
confere(len(lin) == 1 and lin[0].startswith("BYTES MUDARAM (bytes 88 a 93") and "volta para 0x1dee9d27e30" in lin[0], "endereço de volta pisado: diz onde e o valor novo")
por(0x1DEE9D27E30, bytes(TRAMP))
PROT[0x1DEE9D27E30] = (0x1000, 0x04)
r2 = v.retrato(ler, consultar, BASE)
confere(len(v.mudancas(r1, r2)) == 1 and v.mudancas(r1, r2)[0].startswith("PERDEU A PERMISSÃO (bytes iguais)"), "RWX -> RW: avisa que perdeu a permissão")
PROT[0x1DEE9D27E30] = (0x10000, 0)
MEM.pop(0x1DEE9D27E30)
linha = v.mudancas(r2, v.retrato(ler, consultar, BASE))[0]
confere("memória devolvida" in linha and "ilegíveis" in linha and "volta para ?" in linha, "memória liberada: diz isso, não cai")
confere(v.retrato(lambda e, t: None, consultar, BASE) == {}, "jogo fechado: lista vazia")
confere(os.path.getsize(os.path.join(RAIZ, "ue4ss_kit", "ue4ss", "UE4SS.dll")) == v.TAMANHO_DLL, "endereços valem para o UE4SS do app")
fonte = open(os.path.join(RAIZ, "bridge", "vigia_ganchos.py"), encoding="utf-8").read()
confere(not any(x in fonte for x in ("WriteProcessMemory", "VirtualProtect", "CreateRemoteThread")), "só leitura")
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
