"""06/12 (usuário: "faça o 1, mesmo que feche o jogo a gente vai tentando"): pesquisa da posição ao vivo dos bandos
lendo a memória do jogo DE FORA, só leitura (ReadProcessMemory). Não injeta nada e não escreve nada no jogo: ler a
memória de outro programa não muda o que ele faz.

O jogo não expõe a simulação dos bichos (EcoSim, C++ sem reflexão; ver docs/descobertas-tecnicas-hs3.md). Para achar
onde ela guarda cada bicho, o pesquisador (Claude) grava um pedido em <mod>\\dev\\memoria_pedido.json e lê a resposta
em <mod>\\dev\\memoria_<id>.json. O app só atende pedidos enquanto esse arquivo existir; sem ele, nada roda.

Pedidos ({"id": "...", "acao": ...}):
  processo                           pid, módulo principal (base e tamanho), memória legível total
  procurar   valores=[{tipo, v}]     endereços de cada valor (i32, u32, i64, u64, f32, f64), até `limite` por valor
  ler        endereco, tamanho       bytes (hex) de um trecho (até 1 MB)
  registros  animais=[{id, x, y}]    para cada id (int32): endereços e, numa janela em volta, floats perto da posição
                                     (cm ou m, f32/f64) -> deslocamentos dos campos (acha o formato do registro)
  tabela     base, passo, n, campos  lê n registros seguidos (campos: [[nome, deslocamento, tipo]])
"""
import json
import os
import struct
import sys
import threading
import time

EXE = "HS3-Win64-Shipping.exe"
LIMITE_LER = 1 << 20
BLOCO = 4 << 20

if sys.platform == "win32":
    import ctypes
    import ctypes.wintypes as wt

    K32 = ctypes.WinDLL("kernel32", use_last_error=True)
    PROCESS_QUERY_INFORMATION, PROCESS_VM_READ = 0x0400, 0x0010
    TH32CS_SNAPPROCESS, TH32CS_SNAPMODULE, TH32CS_SNAPMODULE32 = 0x2, 0x8, 0x10
    MEM_COMMIT, PAGE_GUARD = 0x1000, 0x100
    LEGIVEL = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}
    ESCREVIVEL = {0x04, 0x08, 0x40, 0x80}

    class MBI(ctypes.Structure):
        _fields_ = [("BaseAddress", ctypes.c_ulonglong), ("AllocationBase", ctypes.c_ulonglong),
                    ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD), ("_a", wt.WORD),
                    ("RegionSize", ctypes.c_ulonglong), ("State", wt.DWORD), ("Protect", wt.DWORD),
                    ("Type", wt.DWORD), ("_b", wt.DWORD)]

    class PE32(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    class ME32(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.c_void_p),
                    ("modBaseSize", wt.DWORD), ("hModule", ctypes.c_void_p), ("szModule", ctypes.c_wchar * 256),
                    ("szExePath", ctypes.c_wchar * 260)]

    K32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    K32.CloseHandle.argtypes = [wt.HANDLE]
    K32.OpenProcess.restype = wt.HANDLE
    K32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    K32.VirtualQueryEx.restype = ctypes.c_size_t
    K32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                      ctypes.POINTER(ctypes.c_size_t)]
    K32.Process32FirstW.argtypes = K32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PE32)]
    K32.Module32FirstW.argtypes = K32.Module32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(ME32)]

FORMATO = {"i32": "<i", "u32": "<I", "i64": "<q", "u64": "<Q", "f32": "<f", "f64": "<d"}


class Leitor:
    """Abre o processo do jogo só para leitura."""

    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("só no Windows")
        self.pid = self._pid()
        if not self.pid:
            raise RuntimeError("jogo não está aberto")
        self.h = K32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, self.pid)
        if not self.h:
            raise RuntimeError(f"OpenProcess falhou ({ctypes.get_last_error()})")

    def fechar(self):
        if getattr(self, "h", None):
            K32.CloseHandle(self.h)
            self.h = None

    @staticmethod
    def _pid():
        snap = K32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        pe = PE32()
        pe.dwSize = ctypes.sizeof(PE32)
        pid = None
        try:
            ok = K32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                if pe.szExeFile.lower() == EXE.lower():
                    pid = pe.th32ProcessID
                    break
                ok = K32.Process32NextW(snap, ctypes.byref(pe))
        finally:
            K32.CloseHandle(snap)
        return pid

    def modulo(self):
        snap = K32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, self.pid)
        me = ME32()
        me.dwSize = ctypes.sizeof(ME32)
        try:
            if K32.Module32FirstW(snap, ctypes.byref(me)):
                return {"nome": me.szModule, "base": int(me.modBaseAddr or 0), "tamanho": int(me.modBaseSize)}
        finally:
            K32.CloseHandle(snap)
        return None

    def regioes(self, so_escrita=True):
        """(base, tamanho) das regiões com dados legíveis (de fábrica, só as que o jogo escreve: dados vivos)."""
        mbi = MBI()
        end = 0
        while K32.VirtualQueryEx(self.h, ctypes.c_void_p(end), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            base, tam = mbi.BaseAddress, mbi.RegionSize
            prot = mbi.Protect & 0xFF
            if mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_GUARD) and prot in (ESCREVIVEL if so_escrita else LEGIVEL):
                yield base, tam
            end = base + tam
            if tam == 0 or end >= 0x7FFFFFFFFFFF:
                break

    def ler(self, end, tam):
        buf = ctypes.create_string_buffer(tam)
        lido = ctypes.c_size_t(0)
        if not K32.ReadProcessMemory(self.h, ctypes.c_void_p(end), buf, tam, ctypes.byref(lido)):
            return None
        return buf.raw[:lido.value]

    def varrer(self, padroes, limite=200, so_escrita=True):
        """{padrão(bytes): [endereços]} em toda a memória viva do jogo."""
        achados = {p: [] for p in padroes}
        lidos = 0
        for base, tam in self.regioes(so_escrita):
            off = 0
            while off < tam:
                n = min(BLOCO, tam - off)
                d = self.ler(base + off, n + 16)      # 16 a mais: padrão na emenda dos blocos
                if d is None:
                    d = self.ler(base + off, n)
                if d:
                    lidos += len(d)
                    for p_ in padroes:
                        if len(achados[p_]) >= limite:
                            continue
                        i = d.find(p_)
                        while i != -1 and i < n and len(achados[p_]) < limite:
                            achados[p_].append(base + off + i)
                            i = d.find(p_, i + 1)
                off += n
        return achados, lidos


def _valor(tipo, v):
    return struct.pack(FORMATO[tipo], v)


def atender(pedido):
    """Executa um pedido e devolve o resultado (dict)."""
    t0 = time.time()
    acao = pedido.get("acao")
    r = {"id": pedido.get("id"), "acao": acao, "ts": t0}
    lt = Leitor()
    try:
        if acao == "processo":
            tot = 0
            n = 0
            for _b, tam in lt.regioes():
                tot += tam
                n += 1
            r.update(pid=lt.pid, modulo=lt.modulo(), regioes=n, bytes_vivos=tot)
        elif acao == "procurar":
            vals = pedido.get("valores") or []
            padroes = {_valor(x["tipo"], x["v"]): x for x in vals}
            achados, lidos = lt.varrer(list(padroes), int(pedido.get("limite") or 200), pedido.get("so_escrita", True))
            r["achados"] = [{"tipo": padroes[p]["tipo"], "v": padroes[p]["v"], "enderecos": [hex(e) for e in ends]}
                            for p, ends in achados.items()]
            r["bytes_lidos"] = lidos
        elif acao == "ler":
            end = int(str(pedido["endereco"]), 0)
            tam = min(int(pedido.get("tamanho") or 256), LIMITE_LER)
            d = lt.ler(end, tam)
            r.update(endereco=hex(end), hex=d.hex() if d else None)
        elif acao == "registros":
            janela = int(pedido.get("janela") or 512)
            tol_m = float(pedido.get("tolerancia_m") or 3)
            animais = pedido.get("animais") or []
            padroes = {_valor("i32", int(a["id"])): a for a in animais}
            achados, lidos = lt.varrer(list(padroes), int(pedido.get("limite") or 60))
            saida = []
            for p, ends in achados.items():
                a = padroes[p]
                x, y = float(a["x"]), float(a["y"])
                item = {"id": a["id"], "x": x, "y": y, "copias": len(ends), "perto": []}
                for e in ends:
                    d = lt.ler(e - janela, 2 * janela)
                    if not d:
                        continue
                    campos = []
                    for k in range(0, len(d) - 8, 4):
                        for fmt, esc, nome in (("<f", 1.0, "f32cm"), ("<f", 100.0, "f32m"), ("<d", 1.0, "f64cm"), ("<d", 100.0, "f64m")):
                            if fmt == "<d" and k + 16 > len(d):
                                continue
                            tam_ = 4 if fmt == "<f" else 8
                            vx = struct.unpack_from(fmt, d, k)[0] * esc
                            if abs(vx - x) > tol_m * 100:
                                continue
                            vy = struct.unpack_from(fmt, d, k + tam_)[0] * esc
                            if abs(vy - y) <= tol_m * 100:
                                campos.append({"desloc": k - janela, "tipo": nome, "x": round(vx, 1), "y": round(vy, 1)})
                    if campos:
                        item["perto"].append({"endereco": hex(e), "campos": campos[:8]})
                saida.append(item)
            r.update(resultado=saida, bytes_lidos=lidos)
        elif acao == "tabela":
            base = int(str(pedido["base"]), 0)
            passo, n = int(pedido["passo"]), min(int(pedido.get("n") or 100), 20000)
            campos = pedido.get("campos") or []
            d = lt.ler(base, min(passo * n, 64 << 20)) or b""
            linhas = []
            for i in range(min(n, len(d) // passo)):
                lin = {}
                for nome, desl, tipo in campos:
                    try:
                        lin[nome] = struct.unpack_from(FORMATO[tipo], d, i * passo + int(desl))[0]
                    except struct.error:
                        lin[nome] = None
                linhas.append(lin)
            r.update(linhas=linhas)
        else:
            r["erro"] = f"ação desconhecida: {acao}"
    finally:
        lt.fechar()
    r["segundos"] = round(time.time() - t0, 2)
    return r


def vigiar(pasta_dev, intervalo=3):
    """Linha à parte: atende <pasta_dev>\\memoria_pedido.json (um por vez) e grava memoria_<id>.json."""
    pedido_arq = os.path.join(pasta_dev, "memoria_pedido.json")
    while True:
        time.sleep(intervalo)
        try:
            if not os.path.isfile(pedido_arq):
                continue
            with open(pedido_arq, encoding="utf-8") as f:
                pedido = json.load(f)
            os.remove(pedido_arq)
            try:
                r = atender(pedido)
            except Exception as e:
                r = {"id": pedido.get("id"), "erro": str(e)}
            nome = f"memoria_{pedido.get('id') or int(time.time())}.json"
            with open(os.path.join(pasta_dev, nome), "w", encoding="utf-8") as f:
                json.dump(r, f, ensure_ascii=False)
        except Exception as e:
            print("pesquisa de memória:", e)


def iniciar(pasta_mod):
    if sys.platform != "win32" or not pasta_mod:
        return None
    dev = os.path.join(pasta_mod, "dev")
    os.makedirs(dev, exist_ok=True)
    t = threading.Thread(target=vigiar, args=(dev,), daemon=True, name="memoria")
    t.start()
    return t
