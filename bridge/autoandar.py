"""Andar automático pela rota do GPS e rota com várias paradas (04/12/2026).

Pedido do usuário: marcar o pino (ou várias paradas) e o personagem segue sozinho a rota de carro do app, usando o
andar automático do próprio jogo (tecla Z). Paradas: com o "modo rota" ligado, cada pino marcado no jogo e cada
clique "Adicionar parada" no mapa do app entram numa lista (até 9, numeradas nos dois mapas). A rota sai trecho a
trecho (rotas.rota): a pé até a estrada, a estrada, a pé até a parada; quando a parada está mais perto em linha reta
do que o trecho fora da estrada, vai direto a pé. F6 no jogo (ou o botão do app) começa; F6 de novo, S/W ou o botão
param. O mod (Scripts\\autoandar.lua) faz o andar e o desvio de árvores; o app para se aparecer um bicho médio ou
grande perto. Sondas e números: documento do projeto estudo-andar-automatico-hs3.md.
A classe Companion herda estes métodos (AutoAndar)."""
import json
import math
import os
import time
import uuid

import missoes
import painel
import rotas
from especies import grupo_de, nome_especie

MAX_PARADAS = 9
ANIMAL_PARAR_M = 120           # bicho médio/grande que chega a esta distância para o andar automático
PARADA_ALCANCADA_M = 25
VEL_ANDAR_AUTO = 2.2           # m/s: andar automático do jogo, medido nas sondas (04/12). Correndo: painel.vel_correr

MOTIVOS = {
    "chegou": "chegou ao destino",
    "voce": "você assumiu o controle",
    "f6": "parado com F6",
    "app": "parado pelo app",
    "animal": "bicho por perto",
    "travou": "travou num obstáculo",
    "personagem": "você entrou no carro ou trocou de personagem",
    "sem_rota": "sem rota",
    "outra_reserva": "a rota é de outra reserva",
    "sem_personagem": "personagem não encontrado",
    "no_carro": "você está no carro",
    "sem_raio": "o mod não conseguiu olhar o caminho",
    "jogo_recusou": "o jogo recusou o andar automático",
    "reiniciada": "rota trocada",
}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def juntar_trechos(trechos):
    """Lista única de pontos (x, y) de todos os trechos, sem pontos repetidos seguidos."""
    pts = []
    for t in trechos:
        partes = [t["a_pe"]] if t.get("a_pe") else [t.get("ate_estrada") or [], t.get("estrada") or [], t.get("da_estrada") or []]
        for parte in partes:
            for p in parte:
                q = (round(p[0]), round(p[1]))
                if not pts or _d(pts[-1], q) > 50:
                    pts.append(q)
    return pts


def _comp(pts):
    return sum(_d(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) / 100


def trecho(nivel, mundo, a, b, extra=None, rapido=False):
    """Um trecho de a até b: pela estrada (rota de carro) ou direto a pé.
    04/12 (usuário: a rota mandava subir um morro impossível; "priorize estradas e trilhas"): os pedaços a pé (até a
    estrada, da estrada até o destino, ou direto) saem do terreno fino (rotas.caminhada fino=True): trilhas finas do
    mapa bem baratas, água quase proibida, rocha/neve e encosta forte medida no jogo caras (`extra`), lugares onde o
    personagem já travou caros. Direto a pé só quando o caminho a pé é mais curto que a rota pela estrada.
    rapido=True (só para estimar a distância): pedaços a pé em linha reta, sem o terreno."""
    r = None
    try:
        r = rotas.rota(nivel, a, b, None)
    except Exception as e:
        print("rota (andar automático):", e)

    def pe(p, q):
        p, q = (round(p[0]), round(p[1])), (round(q[0]), round(q[1]))
        if rapido or not mundo or _d(p, q) < 5000:
            return [list(p), list(q)]
        try:
            return [[round(v[0]), round(v[1])] for v in rotas.caminhada(nivel, mundo, p, q, extra, fino=True)["pontos"]]
        except Exception as e:
            print("caminhada (andar automático):", e)
            return [list(p), list(q)]
    reto = _d(a, b) / 100
    direto = None
    if not r or reto <= 1500:
        direto = pe(a, b)
    if r:
        ate, da = pe(a, r["estrada"][0]), pe(r["estrada"][-1], b)
        m_estrada = r["km_estrada"] * 1000 + _comp(ate) + _comp(da)
        if direto is None or _comp(direto) > m_estrada * 0.9:
            return dict(r, ate_estrada=ate, da_estrada=da, m=round(m_estrada))
    return {"a_pe": direto, "m": round(_comp(direto))}


class AutoAndar:
    # --- paradas (modo rota)
    def paradas(self):
        nv = self.nivel()
        return list(((self.dados.get("paradas") or {}).get(nv) or [])) if nv else []

    def _gravar_paradas(self, lista):
        nv = self.nivel()
        if not nv:
            return
        for i, p in enumerate(lista):
            p["n"] = i + 1
        self.dados.setdefault("paradas", {})[nv] = lista[:MAX_PARADAS]
        self.salvar_pendente = True
        try:
            self.escrever_emboscada_jogo(forcar=True)
        except Exception as e:
            print("paradas no mapa do jogo:", e)

    def modo_rota(self):
        return bool(self.dados.get("modo_rota"))

    def _add_parada(self, x, y, z=None, origem="app"):
        lista = self.paradas()
        if len(lista) >= MAX_PARADAS:
            return {"ok": False, "erro": f"Já tem {MAX_PARADAS} paradas. Tire uma antes de pôr outra."}
        if any(_d((p["x"], p["y"]), (x, y)) < 1500 for p in lista):
            return {"ok": False, "erro": "Já tem uma parada aqui."}
        lista.append({"id": uuid.uuid4().hex[:6], "x": float(x), "y": float(y), "z": z, "origem": origem, "ts": time.time()})
        self._gravar_paradas(lista)
        return {"ok": True, "n": len(lista)}

    def vigiar_paradas(self):
        """Modo rota: cada pino novo marcado no jogo vira uma parada."""
        if not self.modo_rota() or not self.em_reserva():
            self._pino_rota_visto = None
            return
        pj = (self.estado or {}).get("pino_jogo")
        if not isinstance(pj, dict) or pj.get("x") is None:
            self._pino_rota_visto = None
            return
        visto = getattr(self, "_pino_rota_visto", None)
        if visto and _d(visto, (pj["x"], pj["y"])) < 1500:
            return
        self._pino_rota_visto = (pj["x"], pj["y"])
        r = self._add_parada(pj["x"], pj["y"], pj.get("z"), "jogo")
        if r.get("ok"):
            self.aviso_tecla = {"ts": time.time(), "texto": f"Rota: parada {r['n']} marcada pelo pino do jogo."}

    def acao_rota(self, corpo):
        acao = (corpo or {}).get("acao")
        if not self.em_reserva() and acao not in ("parar",):
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        if acao == "modo":
            ligar = bool(corpo.get("ligar"))
            self.dados["modo_rota"] = ligar
            self.salvar_pendente = True
            if ligar:
                pj = (self.estado or {}).get("pino_jogo")
                if not self.paradas() and isinstance(pj, dict) and pj.get("x") is not None:
                    self._add_parada(pj["x"], pj["y"], pj.get("z"), "jogo")     # o pino que já estava vira a parada 1
                self._pino_rota_visto = (pj["x"], pj["y"]) if isinstance(pj, dict) and pj.get("x") is not None else None
            try:
                self.escrever_emboscada_jogo(forcar=True)
            except Exception as e:
                print("paradas no mapa do jogo:", e)
            return {"ok": True, "modo_rota": ligar}
        if acao == "add":
            if not self.modo_rota():
                if not corpo.get("ligar"):
                    return {"ok": False, "erro": "Ligue o modo rota primeiro."}
                # 04/12 (usuário marcou um 2º pino e só mudou o pino de lugar): "Somar como parada" no mapa do app liga
                # o modo rota sozinho; o pino que já estava vira a parada 1
                self.acao_rota({"acao": "modo", "ligar": True})
            try:
                return self._add_parada(float(corpo["x"]), float(corpo["y"]), None, "app")
            except (KeyError, TypeError, ValueError):
                return {"ok": False, "erro": "Ponto inválido."}
        if acao in ("tirar", "subir"):
            lista = self.paradas()
            i = next((k for k, p in enumerate(lista) if p.get("id") == corpo.get("id")), None)
            if i is None:
                return {"ok": False, "erro": "Parada não encontrada."}
            if acao == "tirar":
                lista.pop(i)
            elif i > 0:
                lista[i - 1], lista[i] = lista[i], lista[i - 1]
            self._gravar_paradas(lista)
            return {"ok": True}
        if acao == "limpar":
            self._gravar_paradas([])
            return {"ok": True}
        if acao == "andar":
            return self.iniciar_autoandar()
        if acao == "passagem":
            try:
                return self.marcar_passagem(float(corpo["x"]), float(corpo["y"]))
            except (KeyError, TypeError, ValueError):
                return {"ok": False, "erro": "Ponto inválido."}
        if acao == "patrulha":
            return self.iniciar_patrulha()
        if acao == "parar_patrulha":
            return self.parar_patrulha()
        if acao == "esquecer_patrulha":
            return self.esquecer_patrulha()
        if acao == "parar":
            if getattr(self, "patrulha", None):
                return self.parar_patrulha()
            if self.enviar_comando(["autoandar parar app"]):
                return {"ok": True}
            return {"ok": False, "erro": "O jogo não está aberto."}
        return {"ok": False, "erro": "ação inválida"}

    # --- rota (para o mapa do app e para o andar automático)
    def destinos_rota(self):
        """Para onde ir: as paradas (modo rota) ou o pino."""
        if self.modo_rota():
            ps = self.paradas()
            if ps:
                return [(p["x"], p["y"]) for p in ps]
        pj = (self.estado or {}).get("pino_jogo")
        pino = pj if isinstance(pj, dict) and pj.get("x") else self.dados.get("pino_app")
        return [(pino["x"], pino["y"])] if pino else []

    def _mundo(self):
        nivel = self.nivel()
        try:
            with open(self.caminho(f"mapa_{nivel}.json"), encoding="utf-8") as f:
                return (json.load(f) or {}).get("tamanho_mundo") or 1224000
        except Exception:
            return 1224000

    def _extra_terreno(self):
        """Custo extra por ponto na rota a pé: encosta forte/paredão medidos no jogo (relevo) e lugares onde o
        andar automático já travou."""
        rel = self.relevo_obj() if hasattr(self, "relevo_obj") else None
        bl = [(b[0], b[1]) for b in ((self.dados.get("bloqueios") or {}).get(self.nivel()) or [])]

        def extra(x, y):
            v = 0.0
            if rel is not None:
                v += rotas.custo_declive(rel.declive(x, y))
            for bx, by in bl:
                if abs(bx - x) < 5000 and abs(by - y) < 5000:
                    dm = math.hypot(bx - x, by - y) / 100
                    if dm < 50:
                        v += 300 if dm < 25 else 60
            return v
        return extra

    def anotar_bloqueio(self, x, y):
        nv = self.nivel()
        if not nv or x is None:
            return
        lista = self.dados.setdefault("bloqueios", {}).setdefault(nv, [])
        lista.append([round(x), round(y), round(time.time())])
        del lista[:-300]
        self.salvar_pendente = True
        self._trechos_cache = None

    def _trechos(self, destinos, rapido=False):
        """Rota da sua posição passando pelos destinos (trechos), com cache enquanto você anda pouco
        (estimativa rápida: 30 m; rota com terreno: 150 m)."""
        nivel = self.nivel()
        pos = (self.estado or {}).get("pos") or {}
        if not (nivel and destinos and pos.get("x") is not None):
            return {"ok": False}
        q = 3000 if rapido else 15000
        chave = (nivel, rapido, round(pos["x"] / q), round(pos["y"] / q), tuple((round(x), round(y)) for x, y in destinos))
        cache = self.__dict__.setdefault("_trechos_caches", {})
        if self.__dict__.get("_trechos_cache", 1) is None or len(cache) > 20:    # bloqueio/passagem nova: refaz
            cache.clear()
            self._trechos_cache = True
        if chave in cache:
            return cache[chave]
        mundo = self._mundo()
        extra = None if rapido else self._extra_terreno()
        trechos, a = [], (pos["x"], pos["y"])
        for b in destinos:
            trechos.append(trecho(nivel, mundo, a, b, extra, rapido))
            a = b
        res = {"ok": True, "trechos": trechos, "m_total": sum(t.get("m") or 0 for t in trechos)}
        cache[chave] = res
        return res

    def rota_andando(self):
        """04/12 (usuário): a rota que o andar automático está fazendo (inclusive na patrulha) aparece no GPS do app."""
        aa = getattr(self, "autoandar", None)
        if aa and aa.get("trechos"):
            return {"ok": True, "trechos": aa["trechos"], "m_total": aa.get("m_total") or 0, "andando": True}
        return None

    # --- passagens (pontes e vaus): a máscara de água do mapa pinta o rio por baixo de algumas pontes
    def carregar_passagens(self):
        nv = self.nivel()
        if not nv:
            return
        lista = (self.dados.get("passagens") or {}).get(nv) or []
        if getattr(self, "_passagens_n", None) == (nv, len(lista)):
            return
        self._passagens_n = (nv, len(lista))
        cel = set()
        for k in lista:
            try:
                cx, cy = k.split(",")
                cel.add((int(cx), int(cy)))
            except ValueError:
                pass
        rotas.definir_passagens(nv, cel)
        self._trechos_cache = None

    def _somar_passagem(self, celulas):
        nv = self.nivel()
        if not nv or not celulas:
            return 0
        lista = self.dados.setdefault("passagens", {}).setdefault(nv, [])
        tem = set(lista)
        novas = [f"{cx},{cy}" for cx, cy in sorted(celulas) if f"{cx},{cy}" not in tem]
        lista.extend(novas)
        del lista[:-6000]
        if novas:
            self.salvar_pendente = True
            self.carregar_passagens()
        return len(novas)

    def aprender_passagens(self):
        """Por onde você (a pé ou de carro) atravessou um rio do mapa é ponte ou vau: vira passagem para as rotas."""
        if not self.em_reserva():
            self._pos_passagem = None
            return
        st = self.estado or {}
        pos = st.get("pos") or {}
        if pos.get("x") is None:
            return
        atual = (self.nivel(), pos["x"], pos["y"], st.get("ts"))
        ant = getattr(self, "_pos_passagem", None)
        self._pos_passagem = atual
        if not ant or ant[0] != atual[0] or ant[3] == atual[3] or time.time() < getattr(self, "pausa_pos_ate", 0):
            return
        d = math.hypot(atual[1] - ant[1], atual[2] - ant[2]) / 100
        if not 0.5 < d < 40:              # parado, ou viagem rápida (pulo grande)
            return
        cel = rotas.celulas_cruzadas(self.nivel(), (ant[1], ant[2]), (atual[1], atual[2]))
        if cel and self._somar_passagem(cel):
            print(f"passagem aprendida: {len(cel)} células perto de {atual[1]:.0f},{atual[2]:.0f}")

    def marcar_passagem(self, x, y):
        nv = self.nivel()
        m = rotas.agua_fina(nv) if nv else None
        if m is None:
            return {"ok": False, "erro": "Sem máscara de água nesta reserva."}
        cx, cy = m.cel(x, y)
        cel = {(cx + dx, cy + dy) for dx in range(-3, 4) for dy in range(-3, 4) if m.m[cx + dx, cy + dy] > 127}
        if not cel:
            return {"ok": False, "erro": "Aqui não tem água no mapa: não precisa marcar."}
        self._somar_passagem(cel)
        return {"ok": True}

    def rota_paradas(self):
        ps = self.paradas()
        return self._trechos([(p["x"], p["y"]) for p in ps]) if ps else {"ok": False}

    def tempo_rota(self):
        """04/12 (usuário): distância pela rota até o pino (ou passando pelas paradas) e o tempo real andando e correndo."""
        aa = getattr(self, "autoandar", None)
        if aa and aa.get("trechos"):          # andando: o que falta da rota que ele está fazendo
            return self._tempo(self._falta_rota(aa), len(aa["trechos"]))
        r = self._trechos(self.destinos_rota(), rapido=True) if self.em_reserva() else {"ok": False}
        if not r.get("ok"):
            return None
        return self._tempo(r["m_total"], len(r["trechos"]))

    def _tempo(self, m, n):
        return {"m": m, "andando_s": round(m / VEL_ANDAR_AUTO), "correndo_s": round(m / painel.vel_correr(self)), "paradas": n}

    def _falta_rota(self, aa):
        pts = aa.get("pts") or []
        pos = (self.estado or {}).get("pos") or {}
        if len(pts) < 2 or pos.get("x") is None:
            return aa.get("m_total") or 0
        eu = (pos["x"], pos["y"])
        i = min(range(len(pts)), key=lambda k: _d(pts[k], eu))
        return round((_d(eu, pts[i]) + sum(_d(pts[k], pts[k + 1]) for k in range(i, len(pts) - 1))) / 100)

    # --- andar automático
    def iniciar_autoandar(self, destinos=None, patrulha=False):
        if not self.em_reserva() or not self.conectado():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        if not patrulha and getattr(self, "patrulha", None):
            self.parar_patrulha("você mandou andar pela rota")
        pos = (self.estado or {}).get("pos") or {}
        destinos = destinos or self.destinos_rota()
        if not destinos or pos.get("x") is None:
            self._aviso_auto("Andar sozinho: marque um pino no mapa (ou ligue o modo rota e marque as paradas).", card=True,
                             titulo="Sem destino", sub="Marque um pino primeiro")
            return {"ok": False, "erro": "Marque um pino no mapa (ou as paradas, no modo rota) primeiro."}
        nivel = self.nivel()
        r = self._trechos(destinos)
        trechos = r.get("trechos") or []
        pts = juntar_trechos(trechos)
        if len(pts) < 2:
            return {"ok": False, "erro": "Você já está no destino."}
        rid = uuid.uuid4().hex[:8]
        tmp = self.caminho("rota_auto.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"#rota {rid} {nivel}\n")
            for x, y in pts:
                f.write(f"{x}\t{y}\n")
        os.replace(tmp, self.caminho("rota_auto.txt"))
        if not self.enviar_comando(["autoandar iniciar"]):
            return {"ok": False, "erro": "O jogo não está aberto."}
        m_total = sum(t.get("m") or 0 for t in trechos)
        self.autoandar = {"rota": rid, "pedido_em": time.time(), "ativo": False, "m_total": m_total, "patrulha": patrulha,
                          "trechos": trechos, "pts": pts,
                          "paradas": len(destinos), "ignorar": self._animais_perto(ANIMAL_PARAR_M * 1.5)}
        if patrulha:
            return {"ok": True, "m_total": m_total}
        km = f"{m_total / 1000:.1f} km".replace(".", ",") if m_total >= 1000 else f"{m_total} m"
        self.aviso_tecla = {"ts": time.time(), "texto": f"Andando sozinho: {km}" + (f", {len(destinos)} paradas" if len(destinos) > 1 else "")
                            + ". Shift corre; S ou F6 param."}
        return {"ok": True, "m_total": m_total}

    def _animais_perto(self, raio_m):
        pos = (self.estado or {}).get("pos") or {}
        if pos.get("x") is None:
            return {}
        vivos = painel._sem_abatidos(self, (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or [])
        perto = {}
        for a in vivos:
            if grupo_de(a.get("especie"))[0] in missoes.PEQUENOS or a.get("x") is None:
                continue
            dm = _d((a["x"], a["y"]), (pos["x"], pos["y"])) / 100
            if dm <= raio_m:
                perto[str(a.get("id"))] = (a, dm)
        return perto

    def cuidar_autoandar(self):
        aa = getattr(self, "autoandar", None)
        if not aa:
            return
        if not aa.get("ativo") and time.time() - aa["pedido_em"] > 15:
            self.autoandar = None             # o mod não respondeu (jogo fechado, menu…)
            return
        if not aa.get("ativo"):
            return
        pos = (self.estado or {}).get("pos") or {}
        if aa.get("patrulha"):
            return                    # patrulha de bandos: não para por bicho perto nem mexe nas paradas
        # parada alcançada sai da lista (modo rota)
        if self.modo_rota() and pos.get("x") is not None:
            ps = self.paradas()
            if ps and _d((ps[0]["x"], ps[0]["y"]), (pos["x"], pos["y"])) / 100 < PARADA_ALCANCADA_M:
                ps.pop(0)
                self._gravar_paradas(ps)
        # bicho médio/grande chegando perto: para
        raio = self.cfg.get("autoandar_animal_m", ANIMAL_PARAR_M)
        if raio and time.time() - aa.get("animais_em", 0) > 2:
            aa["animais_em"] = time.time()
            for id_, (a, dm) in self._animais_perto(float(raio)).items():
                if id_ not in aa["ignorar"]:
                    aa["animal"] = {"nome": nome_especie(a.get("especie")), "m": round(dm)}
                    self.enviar_comando(["autoandar parar animal"])
                    aa["ignorar"][id_] = True
                    break

    def evento_autoandar(self, ev):
        aa = getattr(self, "autoandar", None) or {}
        if ev.get("estado") == "inicio":
            if aa:
                aa["ativo"] = True
            return
        motivo = ev.get("motivo") or "?"
        andou = ev.get("andou_m") or 0
        if motivo == "travou":            # 04/12: lugar onde travou (morro impossível, pedra) fica caro nas próximas rotas
            pos = (self.estado or {}).get("pos") or {}
            self.anotar_bloqueio(ev.get("x", pos.get("x")), ev.get("y", pos.get("y")))
        if aa.get("patrulha"):
            if ev.get("rota") in (None, aa.get("rota")):
                self.autoandar = None
            self.patrulha_evento(motivo)
            return
        texto = f"Andar sozinho parou: {MOTIVOS.get(motivo, motivo)}" + (f" (andou {andou} m)" if andou else "") + "."
        if motivo == "chegou":
            if self.modo_rota():
                self._gravar_paradas([])
            self._aviso_auto("Andar sozinho: chegou ao destino.", card=True, titulo="Chegou", sub="Fim da rota",
                             linhas=[("Andou", f"{andou} m")])
        elif motivo == "animal":
            an = aa.get("animal") or {}
            self._aviso_auto(f"Andar sozinho parou: {an.get('nome') or 'bicho'} a {an.get('m', '?')} m.", card=True,
                             titulo="Bicho por perto", sub="O andar automático parou",
                             linhas=[("Animal", f"{an.get('nome') or '?'} a {an.get('m', '?')} m"), ("Continuar", "F6")])
        elif motivo == "travou":
            self._aviso_auto("Andar sozinho parou: travou num obstáculo. Saia andando e aperte F6 de novo.", card=True,
                             titulo="Travou no caminho", sub="Desvie e aperte F6",
                             linhas=[("Falta", f"{ev.get('falta_m', '?')} m até o fim")])
        elif motivo in ("no_carro", "sem_rota", "outra_reserva", "sem_personagem", "jogo_recusou", "sem_raio"):
            self._aviso_auto(texto, card=motivo == "no_carro", titulo="Não deu para andar sozinho", sub=MOTIVOS.get(motivo, motivo))
        else:
            self.aviso_tecla = {"ts": time.time(), "texto": texto}
        if aa and ev.get("rota") in (None, aa.get("rota")):
            self.autoandar = None

    def _aviso_auto(self, texto, card=False, titulo="", sub="", linhas=None):
        self.aviso_tecla = {"ts": time.time(), "texto": texto}
        if not card:
            return
        try:
            self.desenhar_abate(None, None, {
                "categoria": "abate", "tipo": "abate", "icone": "trilha", "cor": (60, 110, 150),
                "titulo": titulo, "especie_nome": sub, "silhueta": (None, None), "linhas": linhas or []})
        except Exception as e:
            print("card do andar automático:", e)

    def info_autoandar(self):
        aa = getattr(self, "autoandar", None)
        return {"modo_rota": self.modo_rota(), "paradas": self.paradas(), "max_paradas": MAX_PARADAS,
                "andando": bool(aa and aa.get("ativo")), "pedido": bool(aa and not aa.get("ativo")),
                "m_total": aa.get("m_total") if aa else None, "tempo": self.tempo_rota(), "patrulha": self.info_patrulha()}
