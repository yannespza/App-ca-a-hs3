"""Rota de carro até o pino, pelas estradas do mapa (GPS).

As estradas de cada reserva foram tiradas do mapa do jogo (tools/estradas_build.py) e vêm prontas em
estradas/estradas_<nivel>.json: nós (x, y em cm, coordenadas do jogo) e arestas [a, b, custo, pontos do meio].
Custo = comprimento x peso (estrada principal 1; estrada de terra 1,6; trecho sem estrada desenhada 1,5 a 4).
Aqui o grafo é aberto ponto a ponto e a rota sai do Dijkstra (caminho mais curto).
"""
import heapq
import json
import math
import os
import sys

_PASTA = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "estradas")
_cache = {}


# 04/12 (usuário: "havia uma ponte ao lado do jogador, mas a trilha preferiu ir pela água"): máscara de água fina
# (agua2k_<nivel>.png, 2048 px, ~6 m; tools/agua2k_build.py). Ponte e vau não são azuis no mapa (a estrada/trilha é
# desenhada por cima), então só a água de verdade fica marcada. Trecho do grafo que cruza água (pulo do esqueleto ou
# ligação sem estrada desenhada) custa 50x; a ligação até a estrada que cruza água também.
MUNDO = {"Colorado_BlockOut": 1224200.0, "Texas_a": 1224000.0}
PESO_AGUA = 50.0
_agua2k = {}
# Passagens (pontes e vaus) que o mapa pinta de azul: células da máscara fina (2048) que valem como chão seco.
# O app aprende sozinho por onde você (ou o carro) atravessou um rio e o usuário pode marcar no mapa (companion).
_passagens = {}


def definir_passagens(nivel, celulas):
    """celulas: conjunto de (cx, cy) da máscara de 2048. Refaz o grafo da reserva na próxima rota."""
    novo = set(celulas)
    if _passagens.get(nivel) == novo:
        return False
    _passagens[nivel] = novo
    _cache.pop(nivel, None)
    terreno_limpar(nivel)      # 04/12: a trilha que cruza a passagem nova passa a valer (antes só depois de reabrir o app)
    return True


def celulas_cruzadas(nivel, a, b, folga=1):
    """Células de água (máscara fina) que o segmento a–b atravessa, com `folga` células de cada lado."""
    m = agua_fina(nivel)
    if m is None:
        return set()
    out = set()
    for cx, cy in _linha(m.cel(*a), m.cel(*b)):
        if m.m[cx, cy] > 127:
            for dx in range(-folga, folga + 1):
                for dy in range(-folga, folga + 1):
                    out.add((cx + dx, cy + dy))
    return out


class Grade:
    """Conversão mundo (cm) <-> célula da imagem n×n (04/12: era repetida em três classes)."""
    n = 1
    mundo = 1

    def cel(self, x, y):
        n = self.n
        return (min(n - 1, max(0, int((x / self.mundo + 0.5) * n))), min(n - 1, max(0, int((y / self.mundo + 0.5) * n))))

    def mundo_de(self, cx, cy):
        n = self.n
        return [round(((cx + 0.5) / n - 0.5) * self.mundo), round(((cy + 0.5) / n - 0.5) * self.mundo)]


class AguaFina(Grade):
    def __init__(self, img, mundo, nivel=None):
        self.n = img.size[0]
        self.mundo = mundo
        self.m = img.convert("L").load()
        self.nivel = nivel

    def agua(self, cx, cy):
        return self.m[cx, cy] > 127 and (cx, cy) not in _passagens.get(self.nivel, ())

    def cruza(self, a, b):
        """O segmento a–b (mundo) passa por água? (as pontas não contam: começar/terminar na margem pode)"""
        cs = _linha(self.cel(*a), self.cel(*b))
        return any(self.agua(*c) for c in cs[1:-1]) if len(cs) > 2 else False


def agua_fina(nivel, mundo=None):
    if nivel not in _agua2k:
        try:
            from PIL import Image
            _agua2k[nivel] = AguaFina(Image.open(os.path.join(_PASTA, f"agua2k_{nivel}.png")), mundo or MUNDO.get(nivel, 1224000.0), nivel)
        except Exception:
            _agua2k[nivel] = None
    return _agua2k[nivel]


# 07/12 23h55 (usuário: "os testes que está fazendo está teleportando pra lagoa"): a viagem em saltos ia em linha
# reta e parava dentro do lago; o jogo devolve você para onde estava. Agora todo ponto de salto é seco.
def seco(nivel, x, y, folga=2):
    """O ponto (mundo, cm) e as `folga` células em volta (~6 m cada) estão fora da água? Sem máscara: True.
    Passagem marcada (ponte, vau) NÃO conta como seco aqui: teleporte em vau cai na água."""
    m = agua_fina(nivel)
    if m is None:
        return True
    cx, cy = m.cel(x, y)
    n = m.n
    for dx in range(-folga, folga + 1):
        for dy in range(-folga, folga + 1):
            ax, ay = cx + dx, cy + dy
            if 0 <= ax < n and 0 <= ay < n and m.m[ax, ay] > 127:
                return False
    return True


def seco_mais_perto(nivel, x, y, raio_max=40000, folga=2):
    """O ponto seco mais perto de (x, y), em anéis de 10 em 10 m. O próprio ponto, se já for seco. None se não achar."""
    if seco(nivel, x, y, folga):
        return (x, y)
    for r in range(1000, raio_max + 1, 1000):
        for ang in range(0, 360, 15):
            q = (x + math.cos(math.radians(ang)) * r, y + math.sin(math.radians(ang)) * r)
            if seco(nivel, q[0], q[1], folga):
                return q
    return None


def rota_saltos(nivel, a, b, passo=30000, celula=6000, folga=3, evitar=(), raio_evitar=10000):
    """Pontos de salto de a até b (mundo, cm), todos secos e cada salto com no máximo `passo`: o teleporte pode passar
    por cima da água, só não pode PARAR nela; lago mais largo que um salto é contornado. A* numa grade de `celula`.
    `evitar`: pontos (x, y) que o jogo recusou nesta viagem; nenhum salto para a menos de `raio_evitar` deles.
    Devolve a lista de pontos depois de a, terminando em b ([b] se já está a um salto). None sem caminho ou sem
    máscara de água."""
    m = agua_fina(nivel)
    if m is None:
        return None
    a, b = (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
    if math.hypot(b[0] - a[0], b[1] - a[1]) <= passo and not evitar:
        return [b]
    meio = m.mundo / 2
    k = int(passo // celula)
    viz = [(i, j) for i in range(-k, k + 1) for j in range(-k, k + 1) if (i or j) and math.hypot(i, j) * celula <= passo]
    cache = {}

    def ok(c):
        if c not in cache:
            x, y = c[0] * celula, c[1] * celula
            cache[c] = (abs(x) < meio and abs(y) < meio and seco(nivel, x, y, folga)
                        and not any(math.hypot(x - e[0], y - e[1]) < raio_evitar for e in evitar))
        return cache[c]

    def pos(no):
        return a if no == "a" else b if no == "b" else (no[0] * celula, no[1] * celula)

    def h(no):
        q = pos(no)
        return math.hypot(b[0] - q[0], b[1] - q[1])

    CUSTO_SALTO = 3000          # prefere menos saltos (cada um leva ~5 s no jogo)
    g = {"a": 0.0}
    veio = {}
    fila = [(h("a"), 0, "a")]
    n = 0
    fechados = set()
    while fila:
        _, _, no = heapq.heappop(fila)
        if no in fechados:
            continue
        fechados.add(no)
        if no == "b":
            out = []
            while no != "a":
                out.append(pos(no))
                no = veio[no]
            return out[::-1]
        q = pos(no)
        if math.hypot(b[0] - q[0], b[1] - q[1]) <= passo:
            cand = ["b"]
        elif no == "a":
            ci, cj = round(a[0] / celula), round(a[1] / celula)
            cand = [(ci + i, cj + j) for i in range(-k - 1, k + 2) for j in range(-k - 1, k + 2)
                    if math.hypot((ci + i) * celula - a[0], (cj + j) * celula - a[1]) <= passo]
        else:
            cand = [(no[0] + i, no[1] + j) for i, j in viz]
        for c in cand:
            if c in fechados or (c != "b" and not ok(c)):
                continue
            r = pos(c)
            novo = g[no] + math.hypot(r[0] - q[0], r[1] - q[1]) + CUSTO_SALTO
            if novo < g.get(c, 1e18):
                g[c] = novo
                veio[c] = no
                n += 1
                heapq.heappush(fila, (novo + h(c), n, c))
    return None


class Grafo:
    def __init__(self, dados, agua=None):
        pts, viz = [], []
        idx = {}

        def ponto(p):
            k = (p[0], p[1])
            if k not in idx:
                idx[k] = len(pts)
                pts.append(k)
                viz.append([])
            return idx[k]

        for a, b, custo, meio in dados["arestas"]:
            linha = [dados["nos"][a]] + meio + [dados["nos"][b]]
            comp = sum(math.dist(linha[i], linha[i + 1]) for i in range(len(linha) - 1)) or 1
            fator = custo / comp                      # peso do tipo de via, espalhado pelos trechos
            ids = [ponto(p) for p in linha]
            for i in range(len(ids) - 1):
                u, v = ids[i], ids[i + 1]
                if u == v:
                    continue
                w = math.dist(pts[u], pts[v]) * fator
                if agua is not None and agua.cruza(pts[u], pts[v]):
                    w *= PESO_AGUA
                viz[u].append((v, w))
                viz[v].append((u, w))
        self.pts, self.viz = pts, viz
        self.agua = agua
        # grade de 200 m para achar o ponto de estrada mais perto rápido
        self.grade = {}
        for i, (x, y) in enumerate(pts):
            self.grade.setdefault((int(x // 20000), int(y // 20000)), []).append(i)

    def perto(self, x, y, n=6):
        """Os n pontos de estrada mais perto (procura em anéis de 200 m até achar)."""
        cx, cy = int(x // 20000), int(y // 20000)
        for r in range(0, 40):
            cand = []
            for gx in range(cx - r, cx + r + 1):
                for gy in range(cy - r, cy + r + 1):
                    cand.extend(self.grade.get((gx, gy), ()))
            if len(cand) >= n or (cand and r >= 2):
                cand.sort(key=lambda i: (self.pts[i][0] - x) ** 2 + (self.pts[i][1] - y) ** 2)
                return cand[:n]
        return []

    def rota(self, origem, destino):
        """Caminho mais curto. Os trechos até a estrada (a pé ou fora da via) contam 3x a distância; se a ligação até a
        estrada cruza água (rio sem ponte), 50x."""
        o = self.perto(*origem, n=12)
        d = self.perto(*destino, n=12)
        if not o or not d:
            return None
        FORA = 3.0
        dist, ant = {}, {}
        fila = []
        def fora(p, q):
            c = math.dist(p, q) * FORA
            return c * PESO_AGUA if self.agua is not None and self.agua.cruza(p, q) else c
        for i in o:
            c = fora(origem, self.pts[i])
            dist[i] = c
            ant[i] = None
            heapq.heappush(fila, (c, i))
        fim = {i: fora(self.pts[i], destino) for i in d}
        melhor, alvo = math.inf, None
        while fila:
            c, u = heapq.heappop(fila)
            if c >= melhor:
                break
            if c > dist.get(u, math.inf):
                continue
            if u in fim and c + fim[u] < melhor:
                melhor, alvo = c + fim[u], u
            for v, w in self.viz[u]:
                nc = c + w
                if nc < dist.get(v, math.inf):
                    dist[v], ant[v] = nc, u
                    heapq.heappush(fila, (nc, v))
        if alvo is None:
            return None
        cam = []
        u = alvo
        while u is not None:
            cam.append(self.pts[u])
            u = ant[u]
        cam.reverse()
        estrada = [[round(x), round(y)] for x, y in cam]
        km = sum(math.dist(cam[i], cam[i + 1]) for i in range(len(cam) - 1)) / 100000
        return {
            "estrada": estrada,
            "ate_estrada": [list(origem), estrada[0]],        # trecho até a estrada (tracejado)
            "da_estrada": [estrada[-1], list(destino)],        # da estrada até o pino (tracejado)
            "km_estrada": round(km, 2),
            "m_fora": round((math.dist(origem, cam[0]) + math.dist(cam[-1], destino)) / 100),
        }


# --- trecho a pé (02/12): sai da estrada e vai até o pino desviando de rios e lagos (máscara da imagem do mapa,
# tools/agua_build.py; 1024 x 1024, ~12 m por célula). Morros não: o app não tem a altura do terreno.
_agua = {}


class Agua(AguaFina):
    def __init__(self, img, mundo, nivel=None):
        super().__init__(img, mundo, nivel)
        self.nivel = nivel if self.n == 2048 else None      # passagens valem só na máscara fina

    def caminho(self, a, b, margem=None, limite=250000):
        """A* em 8 direções, só numa caixa em volta dos dois pontos. Devolve pontos do mundo ou None."""
        (ax, ay), (bx, by) = self.cel(*a), self.cel(*b)
        if (ax, ay) == (bx, by):
            return None
        if margem is None:
            margem = 40 * self.n // 1024           # ~480 m de folga em volta (a máscara fina tem o dobro de células)
        x0, x1 = max(0, min(ax, bx) - margem), min(self.n - 1, max(ax, bx) + margem)
        y0, y1 = max(0, min(ay, by) - margem), min(self.n - 1, max(ay, by) + margem)
        h = lambda x, y: math.hypot(x - bx, y - by)
        fila, custo, ant, vistos = [(h(ax, ay), 0.0, ax, ay)], {(ax, ay): 0.0}, {(ax, ay): None}, 0
        passos = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        while fila:
            _, c, x, y = heapq.heappop(fila)
            if (x, y) == (bx, by):
                break
            vistos += 1
            if vistos > limite:
                return None
            if c > custo.get((x, y), math.inf):
                continue
            for dx, dy, w in passos:
                nx_, ny_ = x + dx, y + dy
                if not (x0 <= nx_ <= x1 and y0 <= ny_ <= y1):
                    continue
                # água só se não tiver outro jeito (04/12: 400x; o personagem não entra na água fora das passagens)
                pen = 400 if self.agua(nx_, ny_) and (nx_, ny_) != (bx, by) else 1
                nc = c + w * pen
                if nc < custo.get((nx_, ny_), math.inf):
                    custo[(nx_, ny_)], ant[(nx_, ny_)] = nc, (x, y)
                    heapq.heappush(fila, (nc + h(nx_, ny_), nc, nx_, ny_))
        if (bx, by) not in ant:
            return None
        cel, u = [], (bx, by)
        while u is not None:
            cel.append(u)
            u = ant[u]
        cel.reverse()
        # só os pontos onde a direção muda
        pts = [cel[0]]
        for i in range(1, len(cel) - 1):
            d1 = (cel[i][0] - cel[i - 1][0], cel[i][1] - cel[i - 1][1])
            d2 = (cel[i + 1][0] - cel[i][0], cel[i + 1][1] - cel[i][1])
            if d1 != d2:
                pts.append(cel[i])
        pts.append(cel[-1])
        desvio = any(self.agua(x, y) for x, y in _linha(cel[0], cel[-1]))
        return {"pontos": [list(a)] + [self.mundo_de(x, y) for x, y in pts[1:-1]] + [list(b)], "desvia_agua": desvio}


def _linha(a, b):
    n = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)]


def agua(nivel, mundo):
    if nivel not in _agua:
        try:
            from PIL import Image
            fina = os.path.join(_PASTA, f"agua2k_{nivel}.png")       # 04/12: rios estreitos também
            _agua[nivel] = Agua(Image.open(fina if os.path.exists(fina) else os.path.join(_PASTA, f"agua_{nivel}.png")), mundo, nivel)
        except Exception:
            _agua[nivel] = None
    return _agua[nivel]


def a_pe(nivel, mundo, a, b):
    """Trecho a pé de a até b desviando da água; se não der, a linha reta."""
    if math.dist(a, b) < 5000:           # menos de 50 m: reto
        return [list(a), list(b)]
    m = agua(nivel, mundo)
    r = m.caminho(a, b) if m else None
    return r["pontos"] if r else [list(a), list(b)]


def grafo(nivel):
    if nivel not in _cache:
        caminho = os.path.join(_PASTA, f"estradas_{nivel}.json")
        try:
            with open(caminho, encoding="utf-8") as f:
                _cache[nivel] = Grafo(json.load(f), agua_fina(nivel))
        except (OSError, ValueError):
            _cache[nivel] = None
    return _cache[nivel]


def rota(nivel, origem, destino, mundo=None):
    g = grafo(nivel)
    r = g.rota(origem, destino) if g else None
    if r and mundo:
        try:
            r["ate_estrada"] = a_pe(nivel, mundo, r["ate_estrada"][0], r["ate_estrada"][1])
            r["da_estrada"] = a_pe(nivel, mundo, r["da_estrada"][0], r["da_estrada"][1])
        except Exception as e:
            print("rota a pé:", e)
    return r


# --- rota a pé da emboscada (02/12): trilhas e estradas do mapa quando a distância é grande; fora delas, A* que
# evita água, rocha/neve e encostas fortes (máscaras tiradas da imagem do mapa: tools/relevo_build.py) e aceita um
# custo extra por ponto (ex.: lugares de onde o vento leva o seu cheiro para a zona). O terreno é estimado pela
# imagem do mapa: o app não tem a altura de verdade.
_terreno = {}


class Terreno(Grade):
    def __init__(self, nivel, mundo, n=512, fino=False):
        from PIL import Image
        self.mundo, self.n = mundo, n
        carregar = lambda nome: Image.open(os.path.join(_PASTA, f"{nome}_{nivel}.png")).convert("L").resize((n, n), Image.BILINEAR).load()
        self.nivel = nivel
        fina = os.path.join(_PASTA, f"agua2k_{nivel}.png")
        if os.path.exists(fina):
            # 04/12: máscara fina reduzida pelo MÁXIMO (rio estreito não some na célula grande)
            self.agua = Image.open(fina).convert("L").resize((n, n), Image.BOX).point(lambda v: 255 if v > 0 else 0).load()
            self.k_fina = 2048 // n
        else:
            self.agua = carregar("agua")
            self.k_fina = None
        try:
            self.relevo = carregar("relevo")
        except OSError:
            self.relevo = None
        try:
            self.mata = carregar("mata")
        except OSError:
            self.mata = None
        # trilhas e estradas do mapa viram células baratas: o A* passa a seguir as trilhas sozinho
        self.trilha = set()
        try:
            with open(os.path.join(_PASTA, f"estradas_{nivel}.json"), encoding="utf-8") as f:
                ed = json.load(f)
            af = agua_fina(nivel, mundo)
            for a, b, _c, meio in ed["arestas"]:
                linha = [ed["nos"][a]] + meio + [ed["nos"][b]]
                for i in range(len(linha) - 1):
                    if af is not None and af.cruza(linha[i], linha[i + 1]):
                        continue           # pulo do esqueleto por cima da água: não é ponte
                    c1, c2 = self.cel(*linha[i]), self.cel(*linha[i + 1])
                    for q in _linha(c1, c2):
                        self.trilha.add(q)
        except (OSError, ValueError, KeyError):
            pass
        self.custo_trilha = 0.85
        if fino:      # 04/12 (andar automático): trilhas finas (tools/trilhas2k_build.py) e trilha bem mais barata
            self.custo_trilha = 0.55
            try:
                t2 = Image.open(os.path.join(_PASTA, f"trilhas2k_{nivel}.png")).convert("L")
                t2 = t2.resize((n, n), Image.BOX).load()
                for cx in range(n):
                    for cy in range(n):
                        if t2[cx, cy] > 0:
                            self.trilha.add((cx, cy))
            except OSError:
                pass
        try:      # trilhas a pé tiradas da imagem do mapa (tools/trilhas_build.py; só onde a cor é confiável)
            tr = Image.open(os.path.join(_PASTA, f"trilhas_{nivel}.png")).convert("L").resize((n, n), Image.BOX).load()
            for cx in range(n):
                for cy in range(n):
                    if tr[cx, cy] > 40:
                        self.trilha.add((cx, cy))
        except OSError:
            pass

    def valor(self, camada, x, y):
        m = getattr(self, camada)
        if m is None:
            return 0.0
        cx, cy = self.cel(x, y)
        return m[cx, cy] / 255.0

    def eh_agua(self, cx, cy):
        if self.agua[cx, cy] <= 127:
            return False
        pas = _passagens.get(self.nivel)
        if pas and self.k_fina:
            k = self.k_fina
            if any((cx * k + i, cy * k + j) in pas for i in range(k) for j in range(k)):
                return False
        return True

    def custo(self, cx, cy):
        if (cx, cy) in self.trilha:
            return self.custo_trilha     # na trilha (ponte inclusa): mais fácil; atalho pelo vale ganha quando encurta
        c = 1.0
        if self.eh_agua(cx, cy):
            c += 400                     # 04/12: o personagem não entra na água fora das passagens
        if self.relevo is not None:
            r = self.relevo[cx, cy] / 255.0
            if self.custo_trilha < 0.85:
                c += r * 4 + r ** 3 * 40   # andar automático (04/12): rocha cinza costuma ser paredão; contorna mais
            else:
                c += r * 2 + r ** 4 * 16  # rocha e neve pesam muito (contorna); morro com mata, pouco (passa por cima)
        return c

    def caminho(self, a, b, extra=None, margem=40, limite=150000, vento_para=None):
        (ax, ay), (bx, by) = self.cel(*a), self.cel(*b)
        if (ax, ay) == (bx, by):
            return [list(a), list(b)]
        x0, x1 = max(0, min(ax, bx) - margem), min(self.n - 1, max(ax, bx) + margem)
        y0, y1 = max(0, min(ay, by) - margem), min(self.n - 1, max(ay, by) + margem)
        hz = lambda x, y: math.hypot(x - bx, y - by)
        fila, custo, ant, vistos = [(hz(ax, ay), 0.0, ax, ay)], {(ax, ay): 0.0}, {(ax, ay): None}, 0
        passos = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        if vento_para is not None:
            # andar contra o vento (o seu cheiro fica para trás): andar com o vento nas costas custa até 2,5x
            vx, vy = math.cos(math.radians(vento_para)), math.sin(math.radians(vento_para))
            passos = [(dx, dy, w * (1 + 1.5 * max(0.0, (dx * vx + dy * vy) / math.hypot(dx, dy)))) for dx, dy, w in passos]
        memo = {}

        def c_cel(x, y):
            k = (x, y)
            if k not in memo:
                v = self.custo(x, y)
                if extra:
                    v += extra(*self.mundo_de(x, y))
                memo[k] = v
            return memo[k]
        while fila:
            _, c, x, y = heapq.heappop(fila)
            if (x, y) == (bx, by):
                break
            vistos += 1
            if vistos > limite:
                return None
            if c > custo.get((x, y), math.inf):
                continue
            for dx, dy, w in passos:
                nx_, ny_ = x + dx, y + dy
                if not (x0 <= nx_ <= x1 and y0 <= ny_ <= y1):
                    continue
                nc = c + w * (c_cel(nx_, ny_) if (nx_, ny_) != (bx, by) else 1)
                if nc < custo.get((nx_, ny_), math.inf):
                    custo[(nx_, ny_)], ant[(nx_, ny_)] = nc, (x, y)
                    heapq.heappush(fila, (nc + hz(nx_, ny_), nc, nx_, ny_))
        if (bx, by) not in ant:
            return None
        cel, u = [], (bx, by)
        while u is not None:
            cel.append(u)
            u = ant[u]
        cel.reverse()
        pts = [cel[0]]
        for i in range(1, len(cel) - 1):
            d1 = (cel[i][0] - cel[i - 1][0], cel[i][1] - cel[i - 1][1])
            d2 = (cel[i + 1][0] - cel[i][0], cel[i + 1][1] - cel[i][1])
            if d1 != d2:
                pts.append(cel[i])
        pts.append(cel[-1])
        return [list(a)] + [self.mundo_de(x, y) for x, y in pts[1:-1]] + [list(b)]


def terreno(nivel, mundo, fino=False):
    chave = (nivel, fino)
    if chave not in _terreno:
        try:
            _terreno[chave] = Terreno(nivel, mundo, 1024 if fino else 512, fino)
        except Exception as e:
            print("terreno:", e)
            _terreno[chave] = None
    return _terreno[chave]


def terreno_limpar(nivel):
    """Passagens novas: refaz o terreno (água e trilhas) na próxima rota."""
    for k in [k for k in _terreno if k[0] == nivel]:
        _terreno.pop(k, None)


def caminhada(nivel, mundo, a, b, extra=None, vento_para=None, fino=False):
    """Rota a pé de a até b pelo terreno: segue trilhas e estradas do mapa quando estão no caminho (custam ~metade),
    desvia de água, rocha/neve e encosta forte, e do custo `extra`. Devolve {"pontos", "trilha_m"}."""
    t = terreno(nivel, mundo, fino)
    a, b = tuple(a), tuple(b)
    pts = t.caminho(a, b, extra, vento_para=vento_para, limite=400000 if fino else 150000) if t else None
    if not pts:
        return {"pontos": [list(a), list(b)], "trilha_m": 0}
    trilha = 0.0
    for i in range(len(pts) - 1):
        for q in _linha(t.cel(*pts[i]), t.cel(*pts[i + 1]))[:1]:
            if q in t.trilha:
                trilha += math.dist(pts[i], pts[i + 1])
    return {"pontos": pts, "trilha_m": round(trilha / 100)}


# ------------------------------------------------------------------ 02/12: relevo medido no jogo (traços no chão)
def custo_declive(g):
    """Custo extra de uma célula pela inclinação (subida/distância). Encosta forte pesa; paredão (foto F9 do usuário,
    02/12: pedras e mata numa encosta impossível de subir) fica praticamente fechado."""
    if g is None or g < 0.3:
        return 0.0
    if g < 0.55:
        return (g - 0.3) * 16            # até ~4
    if g < 0.8:
        return 4 + (g - 0.55) * 200      # até ~54
    return 500.0                         # paredão: só passa se não houver volta nenhuma


class Relevo:
    """Alturas do chão (cm) numa grade de `passo` cm, medidas pelo mod (relevo.lua) por onde a tocaia passa."""

    def __init__(self, dados=None, passo=1000):
        dados = dados or {}
        self.passo = int(dados.get("passo") or passo)
        self.z = {}
        for k, v in (dados.get("z") or {}).items():
            try:
                ix, iy = k.split(",")
                self.z[(int(ix), int(iy))] = v
            except ValueError:
                pass
        self._dc = {}

    def dados(self):
        return {"passo": self.passo, "z": {f"{ix},{iy}": v for (ix, iy), v in self.z.items()}}

    def juntar(self, x0, y0, nx, ny, passo, zs):
        """Junta uma grade medida (zs em ordem linha a linha; None onde não achou chão). Tira picos de árvore:
        ponto mais de 3 m acima da mediana dos vizinhos vira a mediana."""
        def g(ix, iy):
            if 0 <= ix < nx and 0 <= iy < ny:
                return zs[iy * nx + ix]
            return None
        n = 0
        for iy in range(ny):
            for ix in range(nx):
                v = g(ix, iy)
                if v is None:
                    continue
                viz = sorted(w for w in (g(ix + dx, iy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)) if w is not None)
                if len(viz) >= 5:
                    med = viz[len(viz) // 2]
                    if v - med > 300:
                        v = med
                k = (round((x0 + ix * passo) / self.passo), round((y0 + iy * passo) / self.passo))
                self.z[k] = int(v)
                n += 1
        self._dc = {}
        return n

    def cobertura(self, xmin, ymin, xmax, ymax, passo):
        """Fração (0 a 1) dos pontos da grade `passo` dentro da caixa que já têm altura (perto de um ponto medido)."""
        tot = ok = 0
        x = xmin
        while x <= xmax:
            y = ymin
            while y <= ymax:
                tot += 1
                ix, iy = round(x / self.passo), round(y / self.passo)
                r = max(0, round(passo / self.passo) - 1)
                if any((ix + dx, iy + dy) in self.z for dx in range(-r, r + 1) for dy in range(-r, r + 1)):
                    ok += 1
                y += passo * 3
            x += passo * 3
        return ok / tot if tot else 1.0

    def declive(self, x, y, meia=1200):
        """Maior inclinação (subida/distância) entre pontos medidos vizinhos dentro da caixa de lado 2×meia em volta
        de (x, y). None sem pontos suficientes."""
        chave = (round(x / 600), round(y / 600), meia)
        if chave in self._dc:
            return self._dc[chave]
        p = self.passo
        ix0, ix1 = math.floor((x - meia) / p), math.ceil((x + meia) / p)
        iy0, iy1 = math.floor((y - meia) / p), math.ceil((y + meia) / p)
        gmax, n = None, 0
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                a = self.z.get((ix, iy))
                if a is None:
                    continue
                n += 1
                for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1), (2, 0), (0, 2)):
                    b = self.z.get((ix + dx, iy + dy))
                    if b is not None:
                        g = abs(a - b) / (math.hypot(dx, dy) * p)
                        if gmax is None or g > gmax:
                            gmax = g
        r = gmax if n >= 3 else None
        self._dc[chave] = r
        return r
