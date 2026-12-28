"""28/12 (quedas de 10h55 e 12h47, "TDetourInstance...::Invoke"): vigia a memória dos ganchos do UE4SS. Só leitura.

O que se sabe (docs/descobertas-tecnicas-hs3.md): o UE4SS guarda o começo de cada função do jogo que ele intercepta (o
"trampolim") num pedaço de memória comum, marcado como executável. Nas duas quedas o jogo tentou executar esse pedaço e o
Windows recusou. Falta saber o que muda essa memória, e quando. Este vigia olha a permissão de cada trampolim e escreve
no registro do app só quando algo muda. Não escreve nada no jogo.
"""
import struct
import sys
import threading
import time

DLL = "ue4ss.dll"
TAMANHO_DLL = 20713984                     # o UE4SS que vai com o app: noutro, os endereços abaixo não valem
INICIO, FIM = 0x1360D30, 0x1360E00         # UE4SS.dll: um ponteiro por gancho, de 16 em 16 bytes
EXECUTAVEL = {0x10, 0x20, 0x40, 0x80}
NOMES_PROT = {0x01: "sem acesso", 0x02: "R", 0x04: "RW", 0x08: "RW cópia", 0x10: "X", 0x20: "RX", 0x40: "RWX", 0x80: "RWX cópia"}
MEM_COMMIT = 0x1000


def ganchos(ler, base):
    """{nome: endereço do trampolim} dos ganchos instalados. `ler(endereço, tamanho)` devolve bytes ou None."""
    achados = {}
    for rva in range(INICIO, FIM, 16):
        d = ler(base + rva, 8)
        p = struct.unpack("<Q", d)[0] if d and len(d) == 8 else 0
        d = ler(p, 0x28) if 0x10000 < p < 0x7FFFFFFFFFFF else None
        if not d or len(d) < 0x28:
            continue
        nome_p, nome_n, _, detour, trampolim = struct.unpack("<QQQQQ", d)
        if not (3 <= nome_n <= 60 and detour and trampolim):
            continue
        t = ler(nome_p, nome_n * 2)
        nome = t.decode("utf-16-le", "replace") if t else ""
        if nome.isascii() and nome.isidentifier():          # confere sozinho que o endereço é mesmo de um gancho
            achados[nome] = trampolim
    return achados


def retrato(ler, consultar, base):
    """{nome: (trampolim, estado, proteção, 16 primeiros bytes)}"""
    r = {}
    for nome, end in ganchos(ler, base).items():
        estado, prot = consultar(end)
        r[nome] = (end, estado, prot, (ler(end, 16) or b"").hex())
    return r


def bom(item):
    return item[1] == MEM_COMMIT and (item[2] & 0xFF) in EXECUTAVEL


def descrever(nome, item):
    prot = NOMES_PROT.get(item[2] & 0xFF, hex(item[2])) if item[1] == MEM_COMMIT else "memória devolvida ao Windows"
    return f"{nome} em {item[0]:#x}: {prot}, bytes {item[3] or 'ilegíveis'}"


def mudancas(antes, agora):
    """Linhas para o registro: ganchos novos, que sumiram ou cuja memória mudou."""
    linhas = []
    for nome in sorted(set(antes) | set(agora)):
        a, b = antes.get(nome), agora.get(nome)
        if a == b:
            continue
        if b is None:
            linhas.append(f"tirado: {descrever(nome, a)}")
        elif a is None:
            linhas.append(("novo: " if bom(b) else "NOVO SEM PERMISSÃO: ") + descrever(nome, b))
        else:
            linhas.append(("mudou: " if bom(b) else "PERDEU A PERMISSÃO: ") + descrever(nome, a) + " -> " + descrever(nome, b))
    return linhas


def _base_dll(leitor):
    """Endereço da UE4SS.dll no jogo, ou None se não está lá ou não é a do app."""
    import ctypes
    import os
    import memoria as m
    snap = m.K32.CreateToolhelp32Snapshot(m.TH32CS_SNAPMODULE | m.TH32CS_SNAPMODULE32, leitor.pid)
    me = m.ME32()
    me.dwSize = ctypes.sizeof(m.ME32)
    try:
        ok = m.K32.Module32FirstW(snap, ctypes.byref(me))
        while ok:
            if me.szModule.lower() == DLL:
                return int(me.modBaseAddr or 0) if os.path.getsize(me.szExePath) == TAMANHO_DLL else None
            ok = m.K32.Module32NextW(snap, ctypes.byref(me))
    except OSError:
        return None
    finally:
        m.K32.CloseHandle(snap)
    return None


def _consulta(leitor):
    import ctypes
    import memoria as m

    def consultar(end):
        mbi = m.MBI()
        if not m.K32.VirtualQueryEx(leitor.h, ctypes.c_void_p(end), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            return 0, 0
        return mbi.State, mbi.Protect
    return consultar


def vigiar(registrar=print, passo=0.5):
    import memoria as m
    while True:
        leitor = None
        try:
            if m.BLOQUEADO or not m.Leitor._pid():
                time.sleep(10)
                continue
            leitor = m.Leitor()
            base = _base_dll(leitor)
            if not base:
                time.sleep(20)
                continue
            consultar, antes = _consulta(leitor), {}
            while not m.BLOQUEADO and leitor.ler(base, 2) == b"MZ":
                agora = retrato(leitor.ler, consultar, base)
                for linha in mudancas(antes, agora):
                    registrar(f"{time.strftime('%H:%M:%S')} memória dos ganchos: {linha}")
                antes = agora
                time.sleep(passo)
        except Exception:                                    # o jogo fechou no meio da leitura: tenta de novo depois
            time.sleep(10)
        finally:
            if leitor:
                leitor.fechar()


def iniciar():
    if sys.platform != "win32":
        return None
    t = threading.Thread(target=vigiar, daemon=True, name="vigia_ganchos")
    t.start()
    return t
