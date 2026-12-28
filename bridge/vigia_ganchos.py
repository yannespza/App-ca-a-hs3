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
BLOCO = 104                                # o trampolim inteiro: fica num bloco de 112 bytes da memória comum do jogo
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


def volta(end, dados):
    """Para onde o trampolim devolve o jogo: o endereço guardado depois do primeiro "jmp [rip+n]" (ff 25). None se não achar.
    Medido em 28/12: fica nos últimos bytes do bloco, e é o que o jogo executa a cada chamada."""
    i = dados.find(b"\xff\x25", 0, 40)
    if i < 0 or i + 6 > len(dados):
        return None
    o = i + 6 + struct.unpack_from("<i", dados, i + 2)[0]
    return struct.unpack_from("<Q", dados, o)[0] if 0 <= o <= len(dados) - 8 else None


def retrato(ler, consultar, base):
    """{nome: (trampolim, estado, proteção, bytes do bloco em hex)}"""
    r = {}
    for nome, end in ganchos(ler, base).items():
        estado, prot = consultar(end)
        r[nome] = (end, estado, prot, (ler(end, BLOCO) or b"").hex())
    return r


def bom(item):
    return item[1] == MEM_COMMIT and (item[2] & 0xFF) in EXECUTAVEL


def descrever(nome, item, inteiro=False):
    prot = NOMES_PROT.get(item[2] & 0xFF, hex(item[2])) if item[1] == MEM_COMMIT else "memória devolvida ao Windows"
    dados = bytes.fromhex(item[3])
    v = volta(item[0], dados)
    texto = f"{nome} em {item[0]:#x}: {prot}, volta para " + (f"{v:#x}" if v else "?")
    return texto + (f", bytes {item[3] or 'ilegíveis'}" if inteiro else "")


def diferenca(a, b):
    """Em que posições do bloco os bytes mudaram, em poucas palavras."""
    x, y = bytes.fromhex(a[3]), bytes.fromhex(b[3])
    if len(x) != len(y):
        return "tamanho lido mudou"
    onde = [i for i in range(len(x)) if x[i] != y[i]]
    return f"bytes {onde[0]} a {onde[-1]} mudaram ({len(onde)})" if onde else "bytes iguais"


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
        elif a[0] != b[0]:
            linhas.append("MUDOU DE LUGAR: " + descrever(nome, a) + " -> " + descrever(nome, b, True))
        elif not bom(b):
            linhas.append(f"PERDEU A PERMISSÃO ({diferenca(a, b)}): " + descrever(nome, a) + " -> " + descrever(nome, b, True))
        else:
            linhas.append(f"BYTES MUDARAM ({diferenca(a, b)}): " + descrever(nome, a, True) + " -> " + descrever(nome, b, True))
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


def vigiar(registrar=print, passo=0.2):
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
            registrar(f"{time.strftime('%H:%M:%S')} memória dos ganchos: o jogo fechou ({len(antes)} ganchos vigiados)")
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
