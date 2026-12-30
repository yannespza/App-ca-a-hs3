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
  rastro                             acha a lista de caminhos do EcoSim e lê a posição de todos os bichos

06/12: a lista de caminhos virou a posição ao vivo dos bandos no mapa (Rastro, mais abaixo).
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
    MEM_COMMIT, PAGE_GUARD, SEM_CACHE = 0x1000, 0x100, 0x200 | 0x400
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


BLOQUEADO = False      # 23/12: anti-trapaça no jogo (protecao.py): ninguém abre nem lê a memória dele


class Leitor:
    """Abre o processo do jogo só para leitura."""

    def __init__(self):
        if BLOQUEADO:
            raise RuntimeError("leitura desligada: anti-trapaça no jogo")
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
        while not BLOQUEADO and self.h and K32.VirtualQueryEx(self.h, ctypes.c_void_p(end), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            base, tam = mbi.BaseAddress, mbi.RegionSize
            prot = mbi.Protect & 0xFF
            # 30/12: fora a memória que o jogo divide com a placa de vídeo (sem cache: ler é lento e atrapalha os quadros)
            if mbi.State == MEM_COMMIT and not (mbi.Protect & (PAGE_GUARD | SEM_CACHE)) and prot in (ESCREVIVEL if so_escrita else LEGIVEL):
                yield base, tam
            end = base + tam
            if tam == 0 or end >= 0x7FFFFFFFFFFF:
                break

    def ler(self, end, tam):
        if BLOQUEADO or not self.h:
            return None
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


# ---------------------------------------------------------------- 06/12: bichos de toda a reserva, ao vivo
# Achado com o jogo aberto (pedidos t1–t3 de 06/12, Colorado): a simulação dos bichos (EcoSim) guarda o caminho que
# cada bicho da reserva vai andar, MESMO os longe de você (o jogo só cria o bicho de verdade a até ~800 m), numa
# lista de pontos de 24 bytes:  x (f32, m), y (f32, m), ordem (i32), id do bicho (i32 = CreatureId do censo; -1 =
# ponto livre), célula (i32), 0.  É o RASTRO de cada bicho (por onde ele passou), numa roda de 50 posições: o ponto
# novo entra com a ordem logo ABAIXO do mais novo (mod 50) e os mais velhos saem. O mais novo é o começo da sequência
# circular (a ordem anterior a ele não existe) = onde o bicho está agora (conferido: 0 m do lince à vista; 18–81 m nos
# veados; andando, a simulação anda ~1,1 m/s reais e deixa um ponto a cada ~70 m).
# A lista fica num contêiner do EcoSim com este desenho (endereço X muda a cada vez que o jogo abre):
#   X-0x30: ponteiro da lista   X-0x10: capacidade (500000)   X: capacidade (500000), usados (u32)   X+8: ponteiro
# O app procura esse desenho UMA vez por sessão do jogo (varredura só de leitura, em segundo plano) e depois só lê a
# lista (~0,5 MB) quando a camada Bandos do mapa pede.
CAPACIDADE_RASTRO = 500000
_CAP = struct.pack("<I", CAPACIDADE_RASTRO)
REG = struct.Struct("<ffiiii")


def _registros_ok(d, n_max=4000):
    """Fração de registros com cara de ponto do EcoSim (coordenada da reserva em metros, último campo 0)."""
    n = min(len(d) // 24, n_max)
    if n == 0:
        return 0.0
    bons = 0
    for x, y, _o, i, _l, z in REG.iter_unpack(d[:n * 24]):
        if z == 0 and -20000 < x < 20000 and -20000 < y < 20000 and (i == -1 or i > 0):
            bons += 1
    return bons / n


def _contem_desenho(d, i):
    """O par (capacidade, usados) em d[i] tem o desenho do contêiner? Devolve (ponteiro, usados) ou None."""
    if i < 0x30 or i + 16 > len(d) or i % 8:
        return None
    usados = struct.unpack_from("<I", d, i + 4)[0]
    p1 = struct.unpack_from("<Q", d, i + 8)[0]
    p0 = struct.unpack_from("<Q", d, i - 0x30)[0]
    cap2 = struct.unpack_from("<I", d, i - 0x10)[0]
    if 0 < usados <= CAPACIDADE_RASTRO and p1 == p0 and p1 > 0x10000 and p1 % 8 == 0 and cap2 == CAPACIDADE_RASTRO:
        return p1, usados
    return None


def descansar(comeco, partes=3):
    """30/12 (dono: "tá pesando demais o jogo"): depois de cada bloco a busca dorme `partes` vezes o tempo que gastou, para
    nunca ocupar um núcleo do processador nem segurar o resto do app."""
    time.sleep(max(0.002, partes * (time.perf_counter() - comeco)))


def achar_rastro(lt, parar=None):
    """Varre a memória viva do jogo atrás do contêiner. Devolve o endereço X (ou None)."""
    melhor = None
    for base, tam in lt.regioes():
        off = 0
        while off < tam:
            if parar and parar():
                return None
            n = min(BLOCO, tam - off)
            comeco = time.perf_counter()
            ini = max(0, off - 0x40)                    # 0x40 antes: o desenho começa 0x30 antes do par
            d = lt.ler(base + ini, n + (off - ini) + 16) or lt.ler(base + ini, n + (off - ini))
            if d:
                i = d.find(_CAP)
                while i != -1:
                    achado = _contem_desenho(d, i)
                    if achado:
                        ptr, usados = achado
                        amostra = lt.ler(ptr, min(usados, 4000) * 24)
                        if amostra and _registros_ok(amostra) >= 0.95 and (melhor is None or usados > melhor[1]):
                            melhor = (base + ini + i, usados)
                    i = d.find(_CAP, i + 4)
            off += n
            descansar(comeco)
    return melhor[0] if melhor else None


def ordenar_rastro(pts):
    """[(ordem, x, y)] de um bicho -> [(x, y)] do mais novo para o mais velho (roda de 50: o mais novo é o começo
    da sequência circular)."""
    ords = {o for o, _x, _y in pts}
    ini = next((o for o in sorted(ords) if (o - 1) % 50 not in ords), min(ords))
    return [(x, y) for o, x, y in sorted(pts, key=lambda p: (p[0] - ini) % 50)]


def ler_rastro(lt, x):
    """Lê o contêiner em X e devolve {id: [(x_cm, y_cm), ...]} (rastro de cada bicho, do mais novo para o mais velho)
    ou None se X não vale mais."""
    cab = lt.ler(x - 0x30, 0x40)
    if not cab or len(cab) < 0x40:
        return None
    achado = _contem_desenho(cab, 0x30)
    if not achado:
        return None
    ptr, usados = achado
    partes = []
    for off in range(0, usados * 24, BLOCO):
        d = lt.ler(ptr + off, min(BLOCO, usados * 24 - off))
        if not d:
            return None
        partes.append(d)
    d = b"".join(partes)
    if _registros_ok(d) < 0.95:
        return None
    por = {}
    for px, py, ordem, i, _l, _z in REG.iter_unpack(d[:len(d) // 24 * 24]):
        if i > 0:
            por.setdefault(i, []).append((ordem % 50, px * 100.0, py * 100.0))
    return {i: ordenar_rastro(v) for i, v in por.items()}


class Rastro:
    """Rastro de todos os bichos da reserva. trilhas() devolve {id: [(x_cm, y_cm), ...]} (mais novo primeiro) ou None
    (jogo fechado, ainda procurando, ou não achou). Só lê; a busca roda numa linha à parte e no máximo 1 vez por
    minuto."""

    def __init__(self):
        self.trava = threading.Lock()
        self.lt = None
        self.x = None
        self.cache, self.cache_ts = None, 0.0
        self.buscando = False
        self.ultima_busca = 0.0
        self.estado = "parado"

    def _leitor(self):
        if self.lt is not None and self.lt.pid == Leitor._pid():
            return self.lt
        if self.lt is not None:
            self.lt.fechar()
            self.lt, self.x = None, None
        self.lt = Leitor()
        return self.lt

    def _buscar(self, lt):
        try:
            self.estado = "procurando"
            x = achar_rastro(lt)
            with self.trava:
                self.x = x
                self.estado = "achou" if x else "não achou"
        except Exception as e:
            self.estado = f"erro: {e}"
        finally:
            self.buscando = False

    def trilhas(self, validade=4.0):
        if sys.platform != "win32":
            return None
        with self.trava:
            if self.cache is not None and time.time() - self.cache_ts < validade:
                return self.cache
            try:
                lt = self._leitor()
            except Exception as e:
                self.estado, self.cache = f"sem jogo ({e})", None
                return None
            if self.x is not None:
                r = ler_rastro(lt, self.x)
                if r is not None:
                    self.cache, self.cache_ts, self.estado = r, time.time(), "ao vivo"
                    return r
                self.x = None                       # mudou de reserva ou o jogo refez a lista: procura de novo
            # 06/12 23h46 (usuário: "o app tá muito pesado"): a busca varre a memória toda do jogo (~2 min de CPU);
            # depois de uma busca que não achou, espera 10 min (no carregamento do mapa o contêiner ainda não existe)
            # 14/12: as 3 primeiras tentativas sem achar voltam em 2 min (bichos acabando de carregar); depois, 10 min
            espera = (120 if self.falhas <= 3 else 600) if self.estado == "não achou" else 60
            if not self.buscando and time.time() - self.ultima_busca > espera:
                self.buscando, self.ultima_busca = True, time.time()
                threading.Thread(target=self._buscar, args=(lt,), daemon=True, name="rastro").start()
            self.cache = None
            return None


RASTRO = Rastro()


def bloquear(sim):
    """Liga/desliga toda a leitura da memória do jogo. Ao bloquear, solta na hora o que estava aberto."""
    global BLOQUEADO
    if BLOQUEADO == bool(sim):
        return
    BLOQUEADO = bool(sim)
    if sim:
        for r in (RASTRO, TABELA_LOCAL):
            with r.trava:
                if r.lt is not None:
                    r.lt.fechar()
                r.lt, r.cache, r.estado = None, None, "bloqueado"


def trilhas_reserva():
    """{id do bicho: [(x_cm, y_cm), ...]} (mais novo primeiro) de todos os bichos da simulação, ou None."""
    if BLOQUEADO:
        return None
    try:
        return RASTRO.trilhas()
    except Exception as e:
        RASTRO.estado = f"erro: {e}"
        return None


def posicoes_reserva():
    """{id do bicho: (x_cm, y_cm)} (onde cada bicho está agora), ou None."""
    t = trilhas_reserva()
    return {i: v[0] for i, v in t.items() if v} if t else None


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
        elif acao == "pelagens":                    # 14/12: pelagens raras de cada espécie (ver pelagens_especie)
            r["especies"] = [dict(e, **pelagens_especie(lt, int(str(e["endereco"]), 0), pedido.get("etiquetas") or {}))
                             for e in pedido.get("especies") or []]
        elif acao == "rastro":                      # testa a busca do contêiner e a leitura da lista
            x = achar_rastro(lt)
            tr = ler_rastro(lt, x) if x else None
            r.update(endereco=hex(x) if x else None, bichos=len(tr) if tr else 0,
                     amostra={str(k): [[round(p[0]), round(p[1])] for p in v[:3]] for k, v in list((tr or {}).items())[:20]})
        else:
            r["erro"] = f"ação desconhecida: {acao}"
    finally:
        lt.fechar()
    r["segundos"] = round(time.time() - t0, 2)
    return r


def _mapa(lt, end, passo, maximo=16):
    """(ponteiro, quantos) de um TMap/TSet do jogo em `end` e os bytes dos elementos (todos ocupados)."""
    h = lt.ler(end, 0x50)
    if not h or len(h) < 0x50:
        return []
    ptr, num = struct.unpack_from("<Qi", h, 0)
    livres = struct.unpack_from("<i", h, 0x34)[0]
    if not ptr or not (0 < num <= maximo) or livres != 0:      # com vaga livre o passo não vale: não arrisca
        return []
    d = lt.ler(ptr, num * passo) if num else b""
    return [d[i * passo:(i + 1) * passo] for i in range(num)] if d and len(d) >= num * passo else []


def pelagens_especie(lt, end, etiquetas):
    """14/12 (lista da caça pequena, item 12): pelagens raras que o jogo tem para a espécie, lidas DE FORA (o UE4SS não
    lê mapa com chave enum). USpeciesDefinitionDataAsset: Male em +0xC8 e Female em +0x180 (FAnimalGenderData);
    AgeGroupData (TMap<EAgeGroupCoarse, ...>) em +0 de cada um, elementos de 0x20 bytes: faixa (u8) em +0 e um ponteiro
    para os dados da faixa em +8; nos dados: LegendaryBlueprints (TMap<FGameplayTag, ...>) em +0x30, elementos de 0x38
    com o índice do nome da etiqueta em +0; MaxScale/MinScale em +0x80/+0x84. Conferido com o uapiti (14/12):
    3 faixas por sexo, albino/melânico/malhado em cada, escala 0,90–1,15."""
    faixas = {0: "jovem", 1: "adulto", 2: "maduro"}
    saida = {}
    for sexo, desl in (("macho", 0xC8), ("femea", 0x180)):
        porfaixa = {}
        for el in _mapa(lt, end + desl, 0x20, 4):
            faixa = el[0]
            ptr = struct.unpack_from("<Q", el, 8)[0]
            d = lt.ler(ptr, 0x90) if ptr else None
            if faixa not in faixas or not d or len(d) < 0x88:
                continue
            esc_max, esc_min = struct.unpack_from("<ff", d, 0x80)
            tipos = []
            for e2 in _mapa(lt, ptr + 0x30, 0x38, 8):
                i = struct.unpack_from("<I", e2, 0)[0]
                tipos.append(etiquetas.get(str(i)) or etiquetas.get(i) or f"?{i}")
            porfaixa[faixas[faixa]] = {"pelagens": sorted(tipos),
                                       "escala": [round(esc_min, 3), round(esc_max, 3)] if 0.05 < esc_min <= esc_max < 20 else None}
        saida[sexo] = porfaixa
    return saida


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


# ---------------------------------------------------------------- 13/12: líder do bando (tabela dos bichos perto)
# Achado com o jogo aberto (pedidos lider2–lider6 de 13/12, Texas, perto de um bando de veado-mula e de javalis): além
# do rastro, o jogo tem uma tabela dos bichos carregados perto de você, registros de 100 bytes:
#   +0 id (i32, CreatureId; -1 = vaga livre)  +4 estado (bits do EAnimalState)  +8 id do LÍDER do bando (o próprio id
#   = é o líder; -1 = anda sozinho)  +12/+16 posição (f32, m)  +20/+24 destino (f32, m)  +48 número do grupo.
# Conferido: veados 16691, 16692 e 16694 -> líder 16689 (que aponta para ele mesmo; fêmea adulta); o macho 16693,
# afastado, -1; javalis 173229 -> 189611 e 288013 -> 49513. O endereço muda a cada sessão: o app acha por varredura
# (só leitura, uma vez, em segundo plano) procurando o id de um bicho perto com a posição dele 12 bytes depois.
REG_LOCAL = 100


def _reg_local(d, o):
    """(id, estado, líder, x_m, y_m, grupo) do registro em d[o], ou None se não tem cara de registro."""
    if o < 0 or o + REG_LOCAL > len(d):
        return None
    i, est, lid = struct.unpack_from("<iii", d, o)
    x, y = struct.unpack_from("<ff", d, o + 12)
    grupo = struct.unpack_from("<i", d, o + 48)[0]
    if not (i == -1 or 0 < i < 100_000_000):
        return None
    if not (-20000 < x < 20000 and -20000 < y < 20000):         # NaN também cai aqui
        return None
    return i, est, lid, x, y, grupo


def achar_tabela_local(lt, posicoes, tol_m=100.0, parar=None):
    """posicoes: {id: (x_cm, y_cm)} de bichos perto agora. Devolve (início, n) da tabela ou None."""
    alvos = {struct.pack("<i", int(i)): (x / 100.0, y / 100.0) for i, (x, y) in list(posicoes.items())[:2]}
    if not alvos:
        return None
    for base, tam in lt.regioes():
        off = 0
        while off < tam:
            if parar and parar():
                return None
            n = min(BLOCO, tam - off)
            comeco = time.perf_counter()
            d = lt.ler(base + off, n + REG_LOCAL) or lt.ler(base + off, n)
            if d:
                for p, (px, py) in alvos.items():
                    i = d.find(p)
                    while i != -1 and i < n:
                        r = _reg_local(d, i)
                        if r and abs(r[3] - px) <= tol_m and abs(r[4] - py) <= tol_m:
                            achado = _limites_tabela(lt, base + off + i)
                            if achado:
                                return achado
                        i = d.find(p, i + 4)
            off += n
            descansar(comeco)
    return None


def _trecho_legivel(lt, a, raio):
    """(início, bytes) das páginas legíveis seguidas em volta de `a` (até `raio` bytes para cada lado). Ler um trecho
    que passa de uma página que não existe falha inteiro, por isso vai de página em página."""
    pg = 0x1000
    pa = a - a % pg
    meio = lt.ler(pa, pg)
    if not meio:
        return None, None
    antes, ini = [], pa
    while pa - ini < raio:
        d = lt.ler(ini - pg, pg)
        if not d or len(d) < pg:
            break
        antes.append(d)
        ini -= pg
    depois, fim = [], pa + pg
    while fim - pa < raio:
        d = lt.ler(fim, pg)
        if not d:
            break
        depois.append(d)
        fim += len(d)
        if len(d) < pg:
            break
    return ini, b"".join(reversed(antes)) + meio + b"".join(depois)


def _limites_tabela(lt, a, maximo=600):
    """A partir de um registro bom em `a`, anda para trás e para frente enquanto os registros têm cara de registro."""
    ini_lido, d = _trecho_legivel(lt, a, maximo * REG_LOCAL)
    if d is None:
        return None
    o = a - ini_lido
    ini = o
    while _reg_local(d, ini - REG_LOCAL):
        ini -= REG_LOCAL
    fim = o
    while _reg_local(d, fim + REG_LOCAL):
        fim += REG_LOCAL
    n = (fim - ini) // REG_LOCAL + 1
    vivos = sum(1 for k in range(n) if (_reg_local(d, ini + k * REG_LOCAL) or (-1,))[0] > 0)
    return (ini_lido + ini, n) if vivos >= 2 else None


# 30/12 17h20 (dono: "tá pesando demais o jogo"): a tabela muda de lugar sempre que os bichos em volta mudam. Andando, a busca nunca
# chegava ao fim e recomeçava: o app passava 100% do tempo lendo a memória inteira do jogo (uns 120 ms por bloco de 4 MB). Agora só
# procura com os mesmos bichos por perto há QUIETO_S, para depois de BUSCA_S ou se eles mudarem, e desiste depois de TENTATIVAS.
QUIETO_S, BUSCA_S, ENTRE_BUSCAS_S, TENTATIVAS = 60, 240, 600, 3


class TabelaLocal:
    """lideres(posicoes) -> {id: {"lider": id ou -1, "grupo": n}} dos bichos perto, ou None (procurando/sem jogo)."""

    def __init__(self):
        self.trava = threading.Lock()
        self.lt = None
        self.tab = None
        self.cache, self.cache_ts = None, 0.0
        self.buscando, self.ultima_busca = False, 0.0
        self.estado, self.falhas = "parado", 0
        self.perto, self.quieto_desde = frozenset(), 0.0

    def _mesmos(self, posicoes, agora):
        """Os bichos por perto são quase os mesmos há QUIETO_S? (andando ou de carro eles mudam o tempo todo)"""
        ids = frozenset(posicoes or ())
        if not ids or len(ids & self.perto) < 0.7 * max(len(ids), len(self.perto)):
            self.perto, self.quieto_desde = ids, agora
        return bool(ids) and agora - self.quieto_desde >= QUIETO_S

    def _buscar(self, lt, posicoes):
        fim, desde = time.time() + BUSCA_S, self.quieto_desde
        try:
            self.estado = "procurando"
            t = achar_tabela_local(lt, posicoes, parar=lambda: BLOQUEADO or time.time() > fim or self.quieto_desde != desde)
            with self.trava:
                self.tab = t
                self.estado = "achou" if t else "não achou"
                self.falhas = 0 if t else self.falhas + (self.quieto_desde == desde)      # parou porque você andou: não conta
        except Exception as e:
            self.estado = f"erro: {e}"
        finally:
            self.buscando = False

    def lideres(self, posicoes, validade=5.0):
        if sys.platform != "win32":
            return None
        with self.trava:
            quieto = self._mesmos(posicoes, time.time())
            if self.cache is not None and time.time() - self.cache_ts < validade:
                return self.cache
            try:
                if self.lt is None or self.lt.pid != Leitor._pid():
                    if self.lt is not None:
                        self.lt.fechar()
                    self.lt, self.tab, self.falhas = Leitor(), None, 0
            except Exception as e:
                self.estado, self.cache, self.lt = f"sem jogo ({e})", None, None
                return None
            if self.tab:
                t = _limites_tabela(self.lt, self.tab[0])      # a tabela cresce e encolhe com os bichos em volta
                if t:
                    self.tab = t
                ini, n = self.tab
                d = self.lt.ler(ini, n * REG_LOCAL)
                regs = [_reg_local(d, k * REG_LOCAL) for k in range(n)] if d else []
                if regs and all(regs):
                    # 14/12 (caça pequena, item 5): a tabela inteira (id, x m, y m, grupo) para conferir até onde ela vai
                    self.ultima_tabela = [[r[0], round(r[3], 1), round(r[4], 1), r[5]] for r in regs if r[0] > 0]
                    out = {r[0]: {"lider": r[2], "grupo": r[5]} for r in regs if r[0] > 0}
                    # confere com os bichos que o mod vê perto: se nenhum bate, a tabela mudou de lugar
                    if not posicoes or any(i in out for i in posicoes):
                        self.cache, self.cache_ts, self.estado = out, time.time(), "ao vivo"
                        return out
                self.tab, self.estado = None, "mudou de lugar"
            if quieto and not self.buscando and self.falhas < TENTATIVAS and time.time() - self.ultima_busca > ENTRE_BUSCAS_S:
                self.buscando, self.ultima_busca = True, time.time()
                threading.Thread(target=self._buscar, args=(self.lt, dict(posicoes)), daemon=True, name="lider").start()
            self.cache = None
            return None


TABELA_LOCAL = TabelaLocal()


def lideres_perto(posicoes, eu=None):
    """eu: posição do caçador; a busca usa os bichos mais perto dele, que com certeza estão na tabela do jogo."""
    if isinstance(eu, dict) and "x" in eu:
        posicoes = dict(sorted((posicoes or {}).items(), key=lambda i: (i[1][0] - eu["x"]) ** 2 + (i[1][1] - eu["y"]) ** 2))
    if BLOQUEADO:
        return None
    try:
        return TABELA_LOCAL.lideres(posicoes)
    except Exception as e:
        TABELA_LOCAL.estado = f"erro: {e}"
        return None
