"""Patrulha de bandos (04/12/2026).

Pedido do usuário: "fazer o app ler vários bandos sem eu precisar estar de fato jogando". Um botão: o app junta os
bandos médios e grandes da reserva que ainda não aprendeu (zonas do mapa sem voto suficiente em bando_zonas), vai
até um ponto a ~350 m de cada um com o andar automático (sem parar por bicho perto), espera até 3 min ali (o jogo
mostra os bichos até ~750 m; o app aprende com o bicho calmo dentro da zona ou indo para ela) e segue para o próximo,
sempre o mais perto. Longe (> 2 km) usa a viagem rápida até o ponto de viagem (agente, acampamento, torre, barraca)
mais perto do próximo bando. O que já aprendeu fica guardado (bando_zonas); bando visitado 3 vezes sem aparecer fica
para a próxima patrulha. Para com o botão, com S/W/F6 no jogo, ou quando não falta nenhum.
A classe Companion herda estes métodos (Patrulha)."""
import math
import time

import missoes
import painel
import rotas
from especies import grupo_de, nome_especie

ESPERA_S = 180
OBSERVA_M = 350                # para tão longe do centro do bando (fora da estrada)
ESTRADA_MIN_M, ESTRADA_MAX_M = 250, 650     # 04/12: ponto de observação de preferência numa estrada/trilha nesta faixa
COBRE_M = 700                  # bandos a esta distância do ponto contam como "vistos" daqui
VIAGEM_SE_M = 2000             # mais longe que isso: tenta viagem rápida
VISITAS_MAX = 3
REVISITA_S = 1800              # 04/12: bando olhado sem aparecer só volta a ser alvo nesta patrulha depois de 30 min


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1]) / 100


class Patrulha:
    def bandos_sabidos(self):
        """Bandos do mapa (chave bando_jogo das zonas) que o app já aprendeu nesta reserva."""
        nv = self.nivel()
        tabela = ((self.dados.get("bando_zonas") or {}).get(nv) or {})
        sabidos = set()
        for b, votos in tabela.items():
            if votos and painel._bando_aprendido(self, b, nv):
                sabidos.add(str(max(votos.items(), key=lambda kv: kv[1])[0]))
        return sabidos

    def zonas_mapa(self):
        """04/12 (usuário): zonas para o mapa do app; as de bando aprendido aparecem mesmo sem descobrir no jogo."""
        sabidos = self.bandos_sabidos()
        lista = self.zonas()
        for z in lista:
            if str(z.get("bando_jogo")) in sabidos:
                z["aprendida"] = True
        return lista

    # --- 04/12 (usuário): zonas dos bandos aprendidos viram descobertas no mapa do JOGO (comando "descobrir" do mod;
    # sonda 09h39: o jogo mostrou a zona). Liga/desliga: cfg "descobrir_zonas_jogo".
    # 05/12 15h12: o jogo fechou ("Loading is stuck, flush will never finish") no mesmo segundo em que o mod marcou 2 zonas
    # como descobertas, com a patrulha andando (o mapa carregando). Marcar acrescenta itens na lista de descobertas do
    # save, e o jogo reage carregando os ícones da zona. Agora vem DESLIGADO de fábrica (opção em Ajustes).
    DESCOBRIR_LOTE = 60

    def descobrir_zonas_jogo(self):
        if self.cfg.get("descobrir_zonas_jogo") is not True:
            return
        if getattr(self, "autoandar", None):
            return                     # com o andar automático/patrulha andando o jogo carrega o mapa: não marca
        if not self.em_reserva() or not self.conectado():
            self._reserva_desde = None
            return
        nv = self.nivel()
        if getattr(self, "_reserva_desde", None) is None or self._reserva_desde[0] != nv:
            self._reserva_desde = (nv, time.time())
            return
        # espera a reserva carregar e o mod sair do período calmo; depois, no máximo um pedido a cada 20 s
        if time.time() - self._reserva_desde[1] < 150 or time.time() - getattr(self, "_descobrir_em", 0) < 20:
            return
        self._descobrir_em = time.time()
        sabidos = self.bandos_sabidos()
        if not sabidos:
            return
        pend = self.__dict__.setdefault("_descobrir_pend", {})
        agora = time.time()
        faltam = [z["hash"] for z in self.zonas() if not z.get("descoberta") and z.get("hash") is not None
                  and str(z.get("bando_jogo")) in sabidos and agora - pend.get(z["hash"], 0) > 120]
        if not faltam:
            return
        lote = faltam[:self.DESCOBRIR_LOTE]
        if self.enviar_comando(["descobrir " + " ".join(str(int(h)) for h in lote)]):
            for h in lote:
                pend[h] = agora

    def _bandos_faltando(self):
        """{bando do mapa: {"c": (x, y), "especie", "n_zonas"}} dos bandos médios/grandes ainda não aprendidos."""
        sabidos = self.bandos_sabidos()
        grupos = {}
        for z in self.zonas():
            g = z.get("bando_jogo")
            if g is None or grupo_de(z.get("especie"))[0] in missoes.PEQUENOS or not isinstance(z.get("x"), (int, float)):
                continue
            if str(g) in sabidos:
                continue
            grupos.setdefault(str(g), []).append(z)
        return {g: {"c": (sum(z["x"] for z in zs) / len(zs), sum(z["y"] for z in zs) / len(zs)),
                    "especie": zs[0].get("especie"), "n_zonas": len(zs)} for g, zs in grupos.items()}

    def _visitas(self):
        return self.dados.setdefault("patrulha_visitas", {}).setdefault(self.nivel() or "", {})

    # 04/12: patrulha interrompida porque o jogo fechou (ou o app reiniciou) fica guardada; ao voltar à mesma
    # reserva em até 6 h, a página oferece continuar (um toque; nada anda sozinho sem você pedir)
    RETOMAR_S = 6 * 3600

    def _patrulha_pausada(self):
        pp = self.dados.get("patrulha_pausada")
        if not isinstance(pp, dict) or time.time() - (pp.get("ts") or 0) > self.RETOMAR_S:
            return None
        return pp

    def info_patrulha(self):
        p = getattr(self, "patrulha", None)
        if not p:
            pp = self._patrulha_pausada()
            if pp and self.em_reserva() and pp.get("nivel") == self.nivel():
                return {"ativa": False, "pode_retomar": True, "aprendeu": pp.get("aprendeu", 0), "faltam": pp.get("faltam"),
                        "pausada_em": pp.get("ts")}
            return {"ativa": False}
        return {"ativa": True, "estado": p.get("estado"), "faltam": p.get("faltam"), "aprendeu": p.get("aprendeu", 0),
                "alvo": p.get("alvo_nome"), "alvo_m": p.get("alvo_m"), "inicio": p.get("inicio"), "ponto": p.get("ponto")}

    def iniciar_patrulha(self):
        if not self.em_reserva() or not self.conectado():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        falta = self._bandos_faltando()
        if not falta:
            return {"ok": False, "erro": "O app já aprendeu todos os bandos médios e grandes desta reserva."}
        self.patrulha = {"estado": "planejar", "inicio": time.time(), "faltam": len(falta), "faltam_ini": len(falta),
                         "aprendeu": 0, "viajou": False, "nivel": self.nivel()}
        self.dados["patrulha_pausada"] = {"nivel": self.nivel(), "ts": time.time(), "aprendeu": 0, "faltam": len(falta)}
        self.salvar_pendente = True
        self.aviso_tecla = {"ts": time.time(), "texto": f"Patrulha de bandos começou: faltam {len(falta)} nesta reserva. "
                                                        "S, F6 ou o botão param."}
        return {"ok": True, "faltam": len(falta)}

    def esquecer_patrulha(self):
        if self.dados.pop("patrulha_pausada", None) is not None:
            self.salvar_pendente = True
        return {"ok": True}

    def parar_patrulha(self, motivo="você parou", pausar=False):
        p = getattr(self, "patrulha", None)
        if not p:
            if not pausar:
                self.esquecer_patrulha()
            return {"ok": True}
        self.patrulha = None
        if pausar:        # o jogo fechou: guarda para continuar depois
            self.dados["patrulha_pausada"] = {"nivel": p.get("nivel") or self.nivel(), "ts": time.time(),
                                              "aprendeu": p.get("aprendeu", 0), "faltam": p.get("faltam")}
        else:
            self.dados.pop("patrulha_pausada", None)
        self.salvar_pendente = True
        aa = getattr(self, "autoandar", None)
        if aa and aa.get("patrulha"):
            self.enviar_comando(["autoandar parar app"])
        minutos = round((time.time() - p["inicio"]) / 60)
        texto = f"Patrulha parou ({motivo}): aprendeu {p.get('aprendeu', 0)} bandos em {minutos} min; faltam {p.get('faltam')}."
        self._aviso_auto(texto, card=True, titulo="Patrulha de bandos", sub=motivo.capitalize(),
                         linhas=[("Aprendidos", f"{p.get('aprendeu', 0)} em {minutos} min"), ("Faltam", str(p.get("faltam")))])
        try:
            self.guardar_aviso(texto, "Patrulha de bandos", "bandos")
        except Exception:
            pass
        return {"ok": True}

    def patrulha_evento(self, motivo):
        """Fim de um trecho do andar automático durante a patrulha."""
        p = getattr(self, "patrulha", None)
        if not p:
            return
        if motivo == "chegou":
            p["estado"], p["espera_ini"] = "esperando", time.time()
        elif motivo in ("travou", "sem_rota"):
            self._contar_visita(p.get("alvos") or [])
            p["estado"] = "planejar"
        elif motivo in ("voce", "f6", "personagem", "no_carro", "outra_reserva", "sem_personagem", "jogo_recusou"):
            self.parar_patrulha({"voce": "você assumiu o controle", "f6": "F6"}.get(motivo, motivo.replace("_", " ")))

    def _contar_visita(self, alvos):
        v = self._visitas()
        p = getattr(self, "patrulha", None)
        for g in alvos:
            v[g] = v.get(g, 0) + 1
            if p is not None:
                p.setdefault("recentes", {})[g] = time.time()
        self.salvar_pendente = True

    def _ponto_viagem_para(self, alvo):
        """O ponto de viagem rápida (agente, acampamento, torre, barraca) mais perto do alvo: (ponto, metros)."""
        cands = [p for p in self.pois() if p.get("categoria") in ("npc", "acampamento", "torre") and p.get("descoberto") and "x" in p]
        cands += [b for b in self.barracas() if not b.get("pendente") and "x" in b]
        melhor = None
        for p in cands:
            dm = _d((p["x"], p["y"]), alvo)
            if melhor is None or dm < melhor[1]:
                melhor = (p, dm)
        return melhor

    def _ponto_estrada(self, c, eu):
        g = rotas.grafo(self.nivel())
        if g is None:
            return None
        melhor = None
        cx, cy = int(c[0] // 20000), int(c[1] // 20000)          # grade de 200 m do grafo
        idx = [i for gx in range(cx - 4, cx + 5) for gy in range(cy - 4, cy + 5) for i in g.grade.get((gx, gy), ())]
        for i in idx[::3]:
            q = g.pts[i]
            dc = _d(q, c)
            if ESTRADA_MIN_M <= dc <= ESTRADA_MAX_M:
                de = _d(q, eu)
                if melhor is None or de < melhor[0]:
                    melhor = (de, q)
        return melhor[1] if melhor else None

    def cuidar_patrulha(self):
        p = getattr(self, "patrulha", None)
        if not p:
            return
        if not self.em_reserva() or not self.conectado():
            self.parar_patrulha("saiu da reserva ou fechou o jogo", pausar=True)
            return
        pos = (self.estado or {}).get("pos") or {}
        if pos.get("x") is None:
            return
        eu = (pos["x"], pos["y"])
        falta = self._bandos_faltando()
        antes = p.get("faltam")
        p["faltam"] = len(falta)
        if antes is not None and len(falta) < antes:
            p["aprendeu"] = p.get("aprendeu", 0) + (antes - len(falta))
        if not falta:
            self.parar_patrulha("todos os bandos aprendidos")
            return
        est = p.get("estado")
        if est == "viajando":
            dest = p["viagem"]
            chegou = _d(eu, dest) < 300
            if (chegou and time.time() - p.get("chegou_em", time.time()) > 6) or time.time() - p["viagem_em"] > 30:
                p["estado"] = "planejar"
            elif chegou:
                p.setdefault("chegou_em", time.time())
            return
        if est == "andando":
            # 04/12 (usuário): os bandos do destino foram aprendidos no caminho → troca de destino na hora
            # (a rota nova substitui a atual no mod; não precisa parar antes)
            if p.get("alvos") and not any(g in falta for g in p["alvos"]):
                p["estado"] = "planejar"
                p["trocou"] = p.get("trocou", 0) + 1
                self.aviso_tecla = {"ts": time.time(), "texto": f"Patrulha: o bando de {p.get('alvo_nome') or '?'} foi aprendido no caminho; indo para o próximo."}
                return
            aa = getattr(self, "autoandar", None)
            if not aa and time.time() - p.get("andando_em", 0) > 20:
                p["estado"] = "planejar"           # o andar não começou (o mod não respondeu): planeja de novo
            return
        if est == "esperando":
            alvos = [g for g in p.get("alvos") or [] if g in falta]
            perto = [g for g, b in falta.items() if _d(eu, b["c"]) <= COBRE_M]
            if not alvos and not perto or time.time() - p["espera_ini"] > ESPERA_S:
                self._contar_visita([g for g in set(alvos) | set(perto)])
                p["estado"] = "planejar"
            return
        # planejar: o bando que falta mais perto (os visitados 3 vezes ficam para a próxima patrulha)
        visitas = self._visitas()
        recentes = p.get("recentes") or {}
        cands = {g: b for g, b in falta.items() if visitas.get(g, 0) < VISITAS_MAX}
        # 04/12 (usuário: "está há muito tempo parado"): o mesmo bando não é olhado de novo logo em seguida (ficava
        # 3 x 3 min no mesmo ponto); só depois de 30 min, quando os outros já foram vistos
        livres = {g: b for g, b in cands.items() if time.time() - recentes.get(g, 0) > REVISITA_S}
        if cands and not livres:
            self.parar_patrulha("os bandos que faltam já foram olhados agora há pouco; tente de novo mais tarde")
            return
        cands = livres
        if not cands:
            for g in falta:
                visitas.pop(g, None)            # na próxima patrulha tenta de novo (outra hora do dia)
            self.parar_patrulha(f"os {len(falta)} que faltam não apareceram em {VISITAS_MAX} visitas; tente outra hora do dia")
            return
        g, b = min(cands.items(), key=lambda kv: _d(eu, kv[1]["c"]))
        c = b["c"]
        dist = _d(eu, c)
        p["alvo_nome"] = nome_especie(b["especie"]) or "bando"
        p["alvos"] = [h for h, bb in falta.items() if _d(c, bb["c"]) <= COBRE_M]
        if dist <= OBSERVA_M + 100:
            p["estado"], p["espera_ini"], p["alvo_m"], p["ponto"] = "esperando", time.time(), round(dist), None
            return
        # ponto de observação (04/12, usuário: "priorize estradas e trilhas"): numa estrada/trilha a 250–650 m do centro
        # do bando, a mais perto de você; sem estrada ali, a 350 m do centro, do lado de onde você vem
        ponto = self._ponto_estrada(c, eu)
        if ponto is None:
            f = (dist - OBSERVA_M) / dist
            ponto = (eu[0] + (c[0] - eu[0]) * f, eu[1] + (c[1] - eu[1]) * f)
        p["ponto"] = [round(ponto[0]), round(ponto[1])]
        p["alvo_m"] = round(_d(eu, ponto))
        if p["alvo_m"] > VIAGEM_SE_M and not p.get("viajou"):
            via = self._ponto_viagem_para(ponto)
            if via and via[1] + 1000 < p["alvo_m"]:
                r = self.ir_ate({"x": via[0]["x"], "y": via[0]["y"], "z": via[0].get("z")})
                if r.get("ok"):
                    p.update(estado="viajando", viagem=(via[0]["x"], via[0]["y"]), viagem_em=time.time(), viajou=True)
                    p.pop("chegou_em", None)
                    return
        p["viajou"] = False
        r = self.iniciar_autoandar([ponto], patrulha=True)
        if r.get("ok"):
            p["estado"], p["andando_em"] = "andando", time.time()
        else:
            self._contar_visita(p["alvos"])
