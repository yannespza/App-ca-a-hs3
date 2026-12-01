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


def grafo(nivel):
    if nivel not in _cache:
        caminho = os.path.join(_PASTA, f"estradas_{nivel}.json")
        try:
            with open(caminho, encoding="utf-8") as f:
                _cache[nivel] = Grafo(json.load(f))
        except (OSError, ValueError):
            _cache[nivel] = None
    return _cache[nivel]


def rota(nivel, origem, destino):
    g = grafo(nivel)
    return g.rota(origem, destino) if g else None
