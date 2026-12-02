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


class Grafo:
    def __init__(self, dados):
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
                viz[u].append((v, w))
                viz[v].append((u, w))
        self.pts, self.viz = pts, viz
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
        """Caminho mais curto. Os trechos até a estrada (a pé ou fora da via) contam 3x a distância."""
        o = self.perto(*origem)
        d = self.perto(*destino)
        if not o or not d:
            return None
        FORA = 3.0
        dist, ant = {}, {}
        fila = []
        for i in o:
            c = math.dist(origem, self.pts[i]) * FORA
            dist[i] = c
            ant[i] = None
            heapq.heappush(fila, (c, i))
        fim = {i: math.dist(destino, self.pts[i]) * FORA for i in d}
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


class Agua:
    def __init__(self, img, mundo):
        self.n = img.size[0]
        self.mundo = mundo
        self.m = img.convert("L").load()

    def cel(self, x, y):
        n = self.n
        return (min(n - 1, max(0, int((x / self.mundo + 0.5) * n))), min(n - 1, max(0, int((y / self.mundo + 0.5) * n))))

    def mundo_de(self, cx, cy):
        n = self.n
        return [round(((cx + 0.5) / n - 0.5) * self.mundo), round(((cy + 0.5) / n - 0.5) * self.mundo)]

    def agua(self, cx, cy):
        return self.m[cx, cy] > 127

    def caminho(self, a, b, margem=40, limite=60000):
        """A* em 8 direções, só numa caixa em volta dos dois pontos. Devolve pontos do mundo ou None."""
        (ax, ay), (bx, by) = self.cel(*a), self.cel(*b)
        if (ax, ay) == (bx, by):
            return None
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
                pen = 40 if self.agua(nx_, ny_) and (nx_, ny_) != (bx, by) else 1   # água só se não tiver outro jeito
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
            _agua[nivel] = Agua(Image.open(os.path.join(_PASTA, f"agua_{nivel}.png")), mundo)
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
                _cache[nivel] = Grafo(json.load(f))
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
