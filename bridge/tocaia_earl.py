"""Missões de tocaia do Earl: a oferta que segue o bicho, a missão urgente do veterano e a tocaia em uso.
Saiu de companion.py em 03/12/2026 (divisão do arquivo grande, sem mudar o que o app faz). A classe Companion
herda estes métodos (TocaiaEarl)."""
import math
import time

import censo
import missoes
import painel
import populacao
import dia_reserva
from especies import NOME_ZONA_TIPO, distancia_m, grupo_de, nome_especie


# 05/12: "alvo mudou de rumo" só com a virada confirmada por 30 s e com o alvo fora da zona da tocaia (> 130 m do centro)
RUMO_NA_ZONA_M = 130
RUMO_CONFIRMA_S = 30

class TocaiaEarl:
    def usar_tocaia(self, tag, ze=None, missao=None):
        """Põe um plano de tocaia em uso (janela da Tocaia ou missão de tocaia do Earl)."""
        pl = painel.emboscada(self, tag, zona_escolhida=ze)
        if not pl.get("ok"):
            return pl
        if getattr(self, "emboscada_ativa", None):
            try:      # 06/12: a tocaia anterior fecha com relatório
                painel.relatorio_tocaia(self, self.emboscada_ativa, "trocada")
            except Exception as x:
                print("relatório da espreita anterior:", x)
        self.emboscada_ativa = {"criada": time.time(), "nivel": self.nivel(), "especie": tag, "especie_nome": pl["especie_nome"],
                                "zona": pl["zona"], "espera": pl["espera"], "sair": pl.get("sair_usar") or pl["sair"], "chegada": pl["chegada"],
                                "viagem": (pl.get("viagem_rapida") or {}).get("nome"),
                                "rota": pl["rota"], "origem": pl["origem"], "vento_para": pl["vento_para"],
                                "metros": pl["metros"], "passos": pl["passos"], "calc_em": time.time(), "vem_de": pl.get("vem_de"),
                                "missao": missao}
        self.dados["emboscada"] = self.emboscada_ativa     # guardada: o plano continua depois de atualizar o app
        self.salvar_pendente = True
        self._emb_jogo_em = 0
        return pl

    # ------------------------------------------------------------ 02/12: missões de tocaia do Earl (opção 2)
    TOC_OFERTAS_MAX = 3          # 03/12: até 3 ofertas de tocaia ao mesmo tempo (bichos diferentes)
    TOC_PRAZO_MIN = 45           # 03/12: missão aceita vale 45 min reais (ou até o alvo morrer); sem multa
    TOC_JANELA_H = 1.0           # 06/12: só oferece se a hora de sair é agora ou em até 1 h de jogo

    def _toc_destino(self, a, esp):
        """(zona, distância do bicho até ela em m) para onde o JOGO mostra o bicho indo, ou (None, None).
        Sem a leitura do jogo (mod antigo), pelo rumo da trilha."""
        if painel.tem_leitura_destino(self, a["id"]):
            zi = painel.indo_para(self, a["id"], esp)
            if zi is None:
                return None, None
            return zi, math.hypot(zi["x"] - a["x"], zi["y"] - a["y"]) / 100
        indo = []
        for zz in [z for z in self.zonas() if z.get("especie") == esp]:
            d_ = math.hypot(zz["x"] - a["x"], zz["y"] - a["y"]) / 100
            mv = painel._movimento(self, a["id"], zz)
            if 200 <= d_ <= 900 and mv and mv[1] >= 0.3:
                indo.append((d_ / mv[1], zz, d_))
        if not indo:
            return None, None
        _, z, dzz = min(indo, key=lambda t: t[0])
        return z, dzz

    def _toc_tempos(self, a, z, dzz, pl):
        """03/12 (usuário: "zona certa e no tempo certo"): minutos reais até o bicho chegar na zona (velocidade medida
        na trilha, senão ~0,6 m/s) e até você chegar no ponto (a pé ou viagem rápida + a pé)."""
        mv = painel._movimento(self, a["id"], z)
        vel = mv[1] if mv and mv[1] >= 0.3 else 0.6
        bicho = dzz / vel / 60
        rv = pl.get("viagem_rapida") or {}
        voce = (1.5 + painel.segundos_a_pe(self, rv.get("metros") or 0) / 60) if rv else (pl.get("viagem_min_reais") or 0)
        return bicho, voce

    def _toc_plano(self, esp, a, z, dzz):
        """Plano da tocaia para a zona `z` com as regras (visão boa, rota que não cruza o bicho, você chega antes).
        Devolve (plano, motivo_de_não)."""
        if not 150 <= dzz <= 900:
            return None, ("ele já está chegando na zona" if dzz < 150 else "a zona está longe demais dele")
        pl = painel.emboscada(self, esp, zona_escolhida={"x": z["x"], "y": z["y"]})
        if pl.get("ok") and pl.get("medindo"):
            return "medindo", None
        if not pl.get("ok"):
            return None, pl.get("erro") or "sem plano"
        if (pl["espera"].get("visao") or {}).get("nota", 0) < 0.55:
            return None, "a zona não tem ponto com boa visão"
        if pl.get("cruza"):
            return None, "a rota cruzaria o caminho de um bicho"
        # 06/12 (usuário: "as missões de tocaia podem aparecer mais perto do horário de fato"): o Earl não oferece
        # tocaia que manda dormir/esperar horas; só quando a hora de sair (pela zona) é agora ou em até 1 h de jogo
        h = (self.estado or {}).get("hora")
        rv = pl.get("viagem_rapida") or {}
        ja = pl.get("ja") or rv.get("ja")
        sair_h = rv.get("sair_h") if rv else pl.get("sair_h")
        if not ja and isinstance(h, (int, float)) and isinstance(sair_h, (int, float)) and (sair_h - h) % 24 > self.TOC_JANELA_H:
            return None, f"a hora da zona ainda está longe (sair às {rv.get('sair') if rv else pl.get('sair')})"
        bicho, voce = self._toc_tempos(a, z, dzz, pl)
        if voce + 2 > bicho:
            return None, f"ele chega em ~{max(1, round(bicho))} min e você levaria ~{max(1, round(voce))} min"
        pl["_tempos"] = (bicho, voce)
        return pl, None

    def _toc_indo(self, m, a, z, dzz, pl):
        zn = (pl.get("zona") or {}).get("tipo_nome") or NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo") or "")
        bicho, voce = pl.get("_tempos") or (None, None)
        pos = (self.estado or {}).get("pos") or {}
        esp = pl.get("espera") or {}
        d_voce = math.hypot(esp["x"] - pos["x"], esp["y"] - pos["y"]) / 100 if "x" in esp and "x" in pos else None
        m["indo"] = {"dist": round(dzz), "zona": zn.lower(), "ts": time.time(),
                     "chega_min": max(1, round(bicho)) if bicho else None, "voce_min": max(1, round(voce)) if voce is not None else None,
                     "voce_dist0": d_voce, "voce_min0": voce, "a_pe": not pl.get("viagem_rapida")}
        return zn

    def _toc_tempos_agora(self, m, a, z, dzz):
        """03/12 (usuário: "precisa atualizar o tempo que o animal vai chegar pra eu saber se quando eu for aceitar,
        ainda vale a pena"): a cada leitura (15 s), sem refazer o plano: o tempo dele pela distância de agora e a
        velocidade medida; o seu, a pé, na proporção da distância que falta até o ponto. Devolve (ele, você) em min."""
        ind = m.get("indo") or {}
        mv = painel._movimento(self, a["id"], z)
        vel = mv[1] if mv and mv[1] >= 0.3 else 0.6
        bicho = dzz / vel / 60
        voce = ind.get("voce_min0")
        pos = (self.estado or {}).get("pos") or {}
        loc = m.get("local") or {}
        if voce is not None and ind.get("a_pe") and ind.get("voce_dist0") and "x" in pos and "x" in loc:
            voce = voce * (math.hypot(loc["x"] - pos["x"], loc["y"] - pos["y"]) / 100) / ind["voce_dist0"]
        ind.update(dist=round(dzz), ts=time.time(), chega_min=max(1, round(bicho)),
                   voce_min=max(1, round(voce)) if voce is not None else ind.get("voce_min"))
        return bicho, voce

    def _toc_seguir_oferta(self, m, a, abatidos, agora):
        """03/12 (usuário): a oferta segue o bicho. Ela só existe enquanto o jogo mostra o alvo indo para a zona dela.
        Mudou de zona: a oferta vai para a zona nova (se ainda der tempo). Parou de ir, sumiu da leitura, se assustou
        ou foi abatido: a oferta sai da lista (e entra outra). Devolve o motivo de tirar, ou None."""
        alvo = str((m.get("cond") or {}).get("alvo_id"))
        if alvo in abatidos:
            return "o alvo foi abatido"
        if m.get("reserva") not in (None, self.reserva()):
            return None
        if a is None:
            if agora - m.get("visto_em", m.get("criada", agora)) > 90:
                return "o alvo saiu da leitura do jogo"
            return None
        m["visto_em"] = agora
        esp = (m.get("tocaia") or {}).get("especie") or a.get("especie")
        z, dzz = self._toc_destino(a, esp)
        if z is None:
            if a.get("alerta"):
                return "o alvo se assustou"
            if agora - m.get("indo_em", m.get("criada", agora)) > 60:
                return "o alvo parou de ir para a zona"
            return None
        m["indo_em"] = agora
        atual = (m.get("tocaia") or {}).get("zona") or {}
        mesma = atual and math.hypot(z["x"] - atual["x"], z["y"] - atual["y"]) / 100 < 50
        if mesma and agora - m.get("replanejada_em", 0) < 45:
            bicho, voce = self._toc_tempos_agora(m, a, z, dzz)
            if voce is None or voce + 2 <= bicho:
                self.salvar_pendente = True
                return None
            # pela conta rápida ele já chegaria antes: refaz o plano agora (com viagem rápida pode ainda dar);
            # se nem assim der, a oferta sai da lista
        pl, motivo = self._toc_plano(esp, a, z, dzz)
        if pl == "medindo":
            return None
        if pl is None:
            return ("o alvo mudou de rumo: " if not mesma else "") + motivo
        m["replanejada_em"] = agora
        zn = self._toc_indo(m, a, z, dzz, pl)
        if not mesma:
            m["tocaia"] = {"especie": esp, "zona": {"x": z["x"], "y": z["y"]}}
            m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da espreita",
                          "raio_m": missoes.RAIO_TOCAIA_M}
            m["mudou_zona"] = m.get("mudou_zona", 0) + 1
            self.avisar(f"A oferta de espreita mudou: o alvo agora vai para a zona de {zn.lower()}.",
                        titulo="Oferta de espreita", sub=nome_especie(esp), icone="trilha", falar=False, card=False)
        self.salvar_pendente = True
        return None

    def oferecer_tocaia_earl(self):
        """O Earl oferece sozinho missões de tocaia quando o jogo mostra (até 750 m) um animal que vale o serviço
        INDO para uma zona (03/12, usuário: "os contratos de tocaia deveriam ser gerados após o animal ser detectado
        indo pra uma zona"). Lê o alvo antes (censo do save: sexo, idade, potencial; manejo; defeso; licença) e monta o
        local pelo planejador da tocaia. A oferta acompanha o bicho a cada 15 s (_toc_seguir_oferta); até 3 ao mesmo
        tempo. Aceita, vale 45 min reais; abandonar não tem multa."""
        d, agora = self.dados, time.time()
        if not self.cfg.get("ofertas_tocaia_auto", False):
            # 06/12 (usuário): as ofertas automáticas de tocaia saíram; no lugar, a Espreita (bicho já na zona, só
            # espécies de missões ativas). Ofertas que ainda estavam na mesa saem.
            for m in d["missoes"]:
                if m.get("tocaia_earl") and not m.get("urgente") and m["status"] == "oferta":
                    m["status"], m["motivo_fim"], m["retirada_em"] = "retirada", "as ofertas antigas viraram Espreita", agora
                    self.salvar_pendente = True
            return
        if not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        if agora - getattr(self, "_toc_earl_olhou", 0) < 15:
            return
        self._toc_earl_olhou = agora
        r = self.reserva()
        vivos = painel._vivos_tocaia(self)        # 06/12: à vista + a simulação da reserva toda (memória do jogo)
        por_id = {str(a.get("id")): a for a in vivos if isinstance(a.get("x"), (int, float)) and a.get("id") is not None}
        abatidos = {str(a.get("id")) for a in (d.get("abates") or [])[-400:]}
        ofertas, alvos = [], set()
        for m in d["missoes"]:
            if not m.get("tocaia_earl") or m.get("urgente") or m["status"] not in ("oferta", "ativa"):
                continue
            alvo = str((m.get("cond") or {}).get("alvo_id"))
            if m["status"] == "ativa":
                lim = m.get("prazo_min")
                if lim and agora - (m.get("aceita_em") or agora) > lim * 60 and alvo not in abatidos:
                    m["status"], m["expirou"], m["motivo_fim"] = "abandonada", True, f"o prazo de {lim} minutos acabou"
                    self.salvar_pendente = True
                    if (getattr(self, "emboscada_ativa", None) or {}).get("missao") == m.get("id"):
                        painel.encerrar_tocaia(self, "prazo")     # 06/12: a missão acabou, a tocaia dela também
                    continue
                alvos.add(alvo)
                continue
            motivo = self._toc_seguir_oferta(m, por_id.get(alvo), abatidos, agora)
            if motivo:
                m["status"], m["motivo_fim"], m["retirada_em"] = "retirada", motivo, agora
                self.salvar_pendente = True
                continue
            alvos.add(alvo)
            if m.get("reserva") == r:
                ofertas.append(m)
        if len(ofertas) >= self.TOC_OFERTAS_MAX or agora - d.get("tocaia_earl_ultima", 0) < 60:
            return
        pop = self.pop_aqui()
        pos = (self.estado or {}).get("pos")
        if not pop or not isinstance(pos, dict):
            return
        maiores = populacao._maiores(pop)
        defeso = (d.get("defeso") or {}).get(self.nivel())
        reservados = self._alvos_reservados()
        retirados = {str((m.get("cond") or {}).get("alvo_id")) for m in d["missoes"]
                     if m.get("status") in ("retirada", "recusada") and agora - (m.get("retirada_em") or m.get("criada") or 0) < 300}
        cands = []
        for a in por_id.values():
            id_ = str(a.get("id"))
            if id_ in abatidos or id_ in reservados or id_ in alvos or id_ in retirados or a.get("alerta"):
                continue
            # à vista: até 750 m; pela simulação (06/12): até 2,5 km (o plano ainda exige você chegar antes dele)
            if (distancia_m(pos, {"x": a["x"], "y": a["y"], "z": pos.get("z", 0)}) or 1e9) > (2500 if a.get("fonte") == "simulacao" else 750):
                continue
            esp = a.get("especie") or ""
            info = pop["animais"].get(int(a["id"])) if id_.lstrip("-").isdigit() else None
            if not info or info["especie"] != esp:
                continue                                   # sem o alvo no censo, não há missão (lê o alvo antes)
            chave, _ = grupo_de(esp)
            if chave in missoes.PEQUENOS:
                continue
            fx = populacao.faixa(info["idade_dias"], maiores.get(esp))
            if fx == "jovem":
                continue
            et = populacao.etiqueta(pop, a["id"], None, esp)
            if (et or {}).get("papel") == "proteger":
                continue                                   # o melhor macho do bando fica (fiscal do manejo)
            sexo_nome = "macho" if info["sexo"] == 0 else "fêmea"
            if censo.infracao(pop, {"sexo": info["sexo"], "sexo_nome": sexo_nome, "especie": esp}, et):
                continue
            if censo.defeso_ativo(defeso, esp, d.get("dia_jogo", 0)):
                continue
            lic = painel.licenca_ficha(self, esp) or {}
            sem_lic = lic and not lic.get("ilimitada") and (not lic.get("tem") or lic.get("restam") == 0)
            if sem_lic and not lic.get("comprar_aqui"):
                continue                                   # sem licença e sem como comprar aqui
            pot = info.get("potencial") or 0
            if chave in missoes.PREDADORES:
                tipo, nota = "predador", 2.0 + pot
            elif info["sexo"] == 0 and fx == "velho" and pot >= 0.7:
                tipo, nota = "trofeu", 3.0 + pot + (info.get("chifre") or 0) * 0.5
            elif (et or {}).get("papel") == "abater":
                tipo, nota = "descarte", 2.0
            else:
                continue
            cands.append((nota, a, info, tipo, chave, fx))
        if not cands:
            return
        cands.sort(key=lambda t: -t[0])
        # o jogo diz para onde o bicho anda (trechos até a zona, só as zonas do bando dele): sem destino, sem missão.
        # 06/12: com a simulação há centenas de candidatos; os 4 melhores ENTRE os que estão indo para uma zona
        com_destino = []
        for cand in cands:
            z, dzz = self._toc_destino(cand[1], cand[1]["especie"])
            if z is not None:
                com_destino.append((cand, z, dzz))
            if len(com_destino) >= 4:
                break
        for (nota, a, info, tipo, chave, fx), z, dzz in com_destino:
            esp = a["especie"]
            pl, _motivo = self._toc_plano(esp, a, z, dzz)
            if pl == "medindo":
                self._toc_earl_olhou = agora - 10          # o mod está medindo relevo/visão: tenta de novo em ~5 s
                return
            if pl is None:
                continue
            m = missoes.tocaia_earl(tipo, info, a, pl, nome_especie(esp) or esp, chave, fx,
                                    populacao.classe(info["idade_dias"], esp, maiores.get(esp)), self.dados.get("dia_jogo", 0))
            m["reserva"] = r
            m["prazo_min"] = self.TOC_PRAZO_MIN
            m["visto_em"] = m["indo_em"] = m["replanejada_em"] = agora
            zn = self._toc_indo(m, a, z, dzz, pl)
            al_ = m.get("alvo") or {}
            quem = " ".join(x for x in ((nome_especie(esp) or esp).lower(), al_.get("sexo"), al_.get("idade")) if x)
            m["aviso"] = (f"O Earl tem uma espreita: {quem} a {round(dzz)} m da zona de "
                          f"{zn.lower()} e indo para ela. Veja o plano antes de aceitar.")
            d["missoes"].append(m)
            d["tocaia_earl_ultima"] = agora
            self.salvar_pendente = True
            # 02/12 (usuário): oferta de tocaia comum sem voz nem som; ele lê o plano e decide
            self.avisar(m["aviso"], titulo="Missão de espreita do Earl", sub=pl["especie_nome"], icone="trilha", falar=False)
            return

    def corrigir_missoes_tocaia(self):
        """02/12: missão de tocaia que não contou porque o ponto mudou na hora do tiro (regra antiga do "tiro do
        ponto de espera", tirada a pedido do usuário). Se o alvo foi abatido depois de aceitar, a missão conta e paga."""
        if getattr(self, "_toc_corrigidas", False):
            return
        self._toc_corrigidas = True
        for m in self.dados.get("missoes") or []:      # 02/12: círculo da tocaia maior (40 → 100 m)
            loc = m.get("local") or {}
            if m.get("status") in ("oferta", "ativa") and loc.get("nome") in ("Ponto sugerido da espreita", "Ponto sugerido da tocaia") and loc.get("raio_m", 0) < missoes.RAIO_TOCAIA_M:
                loc["raio_m"] = missoes.RAIO_TOCAIA_M
                self.salvar_pendente = True
        abates = {str(a.get("id")): a for a in self.dados.get("abates") or []}
        for m in self.dados.get("missoes") or []:
            if not m.get("tocaia_earl") or m.get("status") != "abandonada" or "fora do ponto" not in str(m.get("motivo_fim") or ""):
                continue
            ab = abates.get(str((m.get("cond") or {}).get("alvo_id")))
            if ab and (ab.get("ts") or 0) >= (m.get("aceita_em") or 1e18):
                m["status"], m["progresso"], m["concluida_em"] = "concluida", m.get("meta", 1), time.time()
                m["contados"] = [f"abate_confirmado:{ab.get('id')}"]
                m.pop("expirou", None)
                m["corrigida"] = "o ponto da espreita mudou na hora do tiro"
                (m.get("cond") or {}).pop("de_onde", None)
                self.salvar_pendente = True
                print("missão de espreita corrigida:", m.get("titulo"))

    # ------------------------------------------------------------ 02/12: missão URGENTE do veterano (taxidermia)
    def _onde_esta(self, pop, info, abatidos):
        """Onde procurar o animal: (pos, texto). Ao vivo (até 750 m) > último lugar visto pelo app > último lugar
        onde o bando dele foi visto > avistamento no binóculo. None se ninguém sabe."""
        id_ = str(info["id"])
        try:
            vivos = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
        except Exception:
            vivos = []
        a = next((x for x in vivos if str(x.get("id")) == id_ and isinstance(x.get("x"), (int, float)) and x.get("comp") != "Dead"), None)
        if a:
            return {"x": a["x"], "y": a["y"]}, "onde ele está agora", True
        # 07/12 23h33 (usuário: "o lince veterano urgente eu achei pelo filtro de bandos; a missão não avisou que tinha
        # achado o animal"): só olhava o que o jogo mostra perto de você. Agora também a leitura da reserva toda
        try:
            a = next((x for x in painel._vivos_tocaia(self) if str(x.get("id")) == id_ and isinstance(x.get("x"), (int, float))), None)
        except Exception:
            a = None
        if a:
            return {"x": a["x"], "y": a["y"]}, "onde ele está agora (leitura da reserva)", True
        dia = self.dados.get("dia_jogo", 0)
        uv = (self.dados.get("ultimo_visto") or {}).get(self.nivel()) or {}
        if id_ in uv:
            x, y, d0 = uv[id_]
            return {"x": x, "y": y}, ("onde ele foi visto hoje" if d0 == dia else f"onde ele foi visto no dia {dia_reserva.dia(d0)}"), False
        avs = [x for x in self.dados.get("avistamentos") or [] if str(x.get("id")) == id_ and isinstance(x.get("pos"), dict)
               and x.get("reserva") == self.nivel()]
        if avs:
            u = avs[-1]
            return u["pos"], f"onde você marcou ele no dia {dia_reserva.dia(u.get('dia'))}", False
        membros = [str(b["id"]) for b in (populacao.bando_de(pop, info["id"], info["especie"]) or []) if b["id"] != info["id"]]
        vistos = [(uv[k][2], uv[k]) for k in membros if k in uv]
        if vistos:
            d0, (x, y, _) = max(vistos, key=lambda t: t[0])
            return {"x": x, "y": y}, f"onde o bando dele foi visto no dia {dia_reserva.dia(d0)}", False
        return None, None, False

    def missao_veterano_urgente(self):
        """Troféu ACIMA DE OURO (regra de 09/12; antes potencial ≥ 85%) que já é veterano no censo do save: o Earl manda
        uma missão urgente para abater e empalhar, onde quer que ele esteja. Uma por vez por reserva. Acompanha:
        vence se ele morrer de velhice (some do censo) e marca a tocaia quando ele aparece perto de você."""
        d, agora = self.dados, time.time()
        if self.cfg.get("missao_tocaia_earl", True) is False or not self.em_reserva() or "Hub" in (self.nivel() or ""):
            return
        if agora - getattr(self, "_vet_olhou", 0) < 60:
            return
        self._vet_olhou = agora
        pop, r = self.pop_aqui(), self.reserva()
        if not pop:
            return
        abatidos = {str(a.get("id")) for a in d.get("abates") or []}
        aberta = None
        for m in d["missoes"]:
            if not m.get("urgente") or m.get("reserva") != r or m["status"] not in ("oferta", "ativa"):
                continue
            if ((m.get("alvo") or {}).get("potencial") or 0) < missoes.VETERANO_MIN * 100:
                # regra nova (85%+): o Earl retira a missão que saiu pela regra antiga, sem multa nem perda de confiança
                m["status"] = "recusada" if m["status"] == "oferta" else "abandonada"
                m["expirou"], m["motivo_fim"] = True, "abaixo de 85% de potencial (regra nova)"
                self.salvar_pendente = True
                continue
            alvo = (m.get("cond") or {}).get("alvo_id")
            info_ = pop["animais"].get(int(alvo)) if str(alvo).lstrip("-").isdigit() else None
            if m["status"] == "oferta" and info_ and not self._acima_de_ouro(pop, info_):
                # 09/12 (usuário: "só quando o veterano for ACIMA de ouro"): a oferta que saiu pela regra antiga (ouro)
                # some sem multa; a missão já aceita continua até o fim
                m["status"], m["expirou"], m["motivo_fim"] = "recusada", True, "troféu de ouro, não acima (regra nova)"
                self.salvar_pendente = True
                continue
            if str(alvo) not in abatidos and int(alvo) not in pop["animais"]:
                m["status"], m["expirou"], m["motivo_fim"] = "abandonada", True, "o veterano morreu de velhice antes"
                self.salvar_pendente = True
                self.avisar(f"Tarde demais: o {nome_especie((m.get('alvo') or {}).get('especie')) or 'animal'} veterano "
                            "da missão urgente morreu de velhice. A espreita acabou.", titulo="Missão urgente perdida", icone="trilha", falar=True)
                continue
            if self.dia_jogo_passou(m):
                m["status"], m["expirou"] = "abandonada", True
                self.salvar_pendente = True
                continue
            aberta = m
        if aberta:
            # sem tocaia ainda (ninguém sabia onde ele estava): quando ele aparece perto, marca a tocaia
            if not aberta.get("tocaia") and str(aberta["cond"]["alvo_id"]) not in abatidos:
                info = pop["animais"].get(int(aberta["cond"]["alvo_id"]))
                pos, onde, ao_vivo = self._onde_esta(pop, info, abatidos) if info else (None, None, False)
                z = painel.zona_do_alvo(self, info["id"], info["especie"])[0] if (info and ao_vivo) else None
                if info and ao_vivo and z is None and not aberta.get("achado_avisado"):
                    # 07/12 23h33: achou o veterano na leitura da reserva, mas ele ainda não está numa zona: avisa (texto)
                    aberta["achado_avisado"] = True
                    self.salvar_pendente = True
                    self.avisar(f"Achei o {nome_especie(info['especie']) or 'animal'} veterano da missão urgente, a "
                                f"{distancia_m((self.estado or {}).get('pos'), pos) or 0:.0f} m de você, fora das zonas. Marco a espreita assim "
                                "que ele parar numa zona ou começar a ir para uma.", titulo="Missão urgente", icone="trilha")
                if z is not None:
                    pl = painel.emboscada(self, info["especie"], zona_escolhida=painel.zona_ref(z))
                    if pl.get("ok"):
                        aberta["tocaia"] = {"especie": info["especie"], "zona": painel.zona_ref(z)}
                        aberta["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0,
                                           "nome": "Ponto sugerido da espreita", "raio_m": missoes.RAIO_TOCAIA_M}
                        self.salvar_pendente = True
                        if aberta["status"] == "ativa":
                            # 03/12 (usuário): missão do veterano aceita sem zona ainda: marcou a tocaia → resumo da zona por voz
                            self.usar_tocaia(info["especie"], aberta["tocaia"]["zona"], missao=aberta["id"])
                            txt = painel.resumo_zona_veterano(self, aberta)
                            if txt:
                                self.avisar("Espreita do veterano marcada. " + txt, titulo="Espreita do veterano", icone="trilha", falar=True)
            return
        maiores = populacao._maiores(pop)
        feitos = set(str(x) for x in d.get("veteranos_missao") or []) 
        cands = []
        for a in pop["animais"].values():
            id_ = str(a["id"])
            if id_ in abatidos or id_ in feitos:
                continue
            chave, _ = grupo_de(a["especie"])
            if chave in missoes.PEQUENOS:
                continue
            if populacao.classe_idx(a["idade_dias"], a["especie"], maiores.get(a["especie"])) != 5:
                continue                                   # só Veterano
            # 02/12 21h48 (usuário): só potencial de 85% para cima (saiu um bisão de 42% por ser top 3 da espécie)
            if (a.get("potencial") or 0) < missoes.VETERANO_MIN:
                continue
            # 09/12 (usuário: "muitos veteranos estão dando OURO; melhor surgirem só quando for ACIMA de ouro; assim
            # ficam missões especiais e vale a pena colocar no casarão"): só troféu estimado acima de ouro
            # (censo.e_lendario: potencial × pontos máximos ≥ a medalha acima de ouro da espécie)
            if not self._acima_de_ouro(pop, a, maiores):
                continue
            # 02/12 (usuário): sai mesmo em defeso: troféu veterano é exceção à regra
            med = self.medalhas_especie(a["especie"], a.get("sexo"))
            cands.append(((censo.trofeu_estimado(a, med) or 0) / med[1], a))
        if not cands:
            return
        cands.sort(key=lambda t: t[0], reverse=True)          # o mais acima do ouro primeiro
        a = cands[0][1]
        pos, onde, _ = self._onde_esta(pop, a, abatidos)
        pl = None
        # 02/12 (usuário): a tocaia só é marcada na zona para onde o jogo mostra ele indo (ou onde ele está parado);
        # sem isso, a missão sai sem tocaia e o app marca quando ele começar a andar para uma zona
        z, _motivo = painel.zona_do_alvo(self, a["id"], a["especie"])
        if z is not None:
            pl_ = painel.emboscada(self, a["especie"], zona_escolhida=painel.zona_ref(z))
            pl = pl_ if pl_.get("ok") else None
        preco = (self.dados_especie_jogo(a["especie"]) or {}).get("preco_taxidermia")
        m = missoes.veterano_urgente(a, nome_especie(a["especie"]) or a["especie"], grupo_de(a["especie"])[0], onde or "", pl,
                                     d.get("dia_jogo", 0), preco if isinstance(preco, (int, float)) and preco > 0 else None,
                                     pontos_est=censo.trofeu_estimado(a, self.medalhas_especie(a["especie"], a.get("sexo"))))
        m["reserva"] = r
        d["missoes"].append(m)
        d.setdefault("veteranos_missao", []).append(a["id"])
        self.salvar_pendente = True
        self.avisar(m["aviso"], titulo="Missão urgente do Earl", sub=nome_especie(a["especie"]), icone="trilha", falar=True)

    def _acima_de_ouro(self, pop, a, maiores=None):
        """09/12: troféu do bicho estimado acima de ouro (adulto; medalhas da espécie conhecidas)."""
        maiores = populacao._maiores(pop) if maiores is None else maiores
        med = self.medalhas_especie(a["especie"], a.get("sexo"))
        return bool(med) and censo.e_lendario(a, med, populacao.faixa(a["idade_dias"], maiores.get(a["especie"])))

    def _alvos_reservados(self):
        """ids que já são alvo de missão urgente em aberto (a tocaia comum do Earl não oferece o mesmo animal)."""
        return {str((m.get("cond") or {})["alvo_id"]) for m in self.dados.get("missoes") or []
                if m.get("status") in ("oferta", "ativa") and m.get("urgente") and (m.get("cond") or {}).get("alvo_id") is not None}




    def vigiar_rumo_alvo(self):
        """02/12 (usuário: a tocaia ficou numa zona e o veterano foi para outra): missão ativa com alvo e tocaia.
        Se o jogo mostra o alvo indo para OUTRA zona da espécie:
        - você longe do ponto (> 300 m): a tocaia vai sozinha para a zona nova, com aviso por voz;
        - você no ponto ou perto (≤ 300 m): não mexe (regra: o ponto não muda com você chegando), avisa por voz e
          deixa o botão "Mudar a tocaia para onde ele vai" na janela da Tocaia.
        Um aviso por zona nova; no máximo uma troca a cada 3 min."""
        agora = time.time()
        if agora - getattr(self, "_rumo_olhou", 0) < 10 or not self.em_reserva():
            return
        self._rumo_olhou = agora
        # 30/12: o bando do plano em uso está sendo levado para a zona dele: não muda a espreita nem avisa que saiu
        guiada = (getattr(self, "emboscada_ativa", None) or {}).get("missao") if self.guiando_espreita() else None
        pos = (self.estado or {}).get("pos")
        if not isinstance(pos, dict):
            return
        for m in self.dados.get("missoes") or []:
            if m.get("status") != "ativa" or not m.get("tocaia") or m.get("reserva") not in (None, self.reserva()):
                continue
            if guiada is not None and m.get("id") == guiada:
                m.pop("sugestao_zona", None)
                continue
            c_ = m.get("cond") or {}
            alvo = c_.get("alvo_id") if c_.get("alvo_id") is not None else None
            if alvo is None or str(alvo) in {str(x.get("id")) for x in (self.dados.get("abates") or [])[-60:]}:
                continue
            esp = m["tocaia"].get("especie")
            # 08/12 06h50 (usuário: "zona errada, o bando estava em outra; já monitoramos o bando em tempo real"): vale
            # ONDE O ALVO ESTÁ agora (zona dele ou, fora das zonas, o próprio lugar), não mais "para onde ele vai"
            z, motivo = painel.zona_do_alvo(self, alvo, esp)
            if z is None:
                continue
            atual = m["tocaia"]["zona"]
            conf = getattr(self, "_rumo_conf", None)
            if conf is None:
                conf = self._rumo_conf = {}
            # bicho andando fora das zonas: só conta como "saiu daqui" a 150 m+ do centro marcado (senão mudaria a cada passo)
            if math.hypot(z["x"] - atual["x"], z["y"] - atual["y"]) / 100 < (150 if z.get("vivo") and atual.get("vivo") else 50):
                m.pop("sugestao_zona", None)
                conf.pop(m.get("id"), None)
                continue
            # 05/12 (usuário: avisou "mudou de rumo" com o troféu já na zona da tocaia; ele ficou e foi abatido lá):
            # alvo dentro ou na beira da zona da tocaia (≤ 130 m do centro) não "mudou de rumo": um trecho apontando
            # para fora é o bicho andando dentro da zona. E a virada tem de se repetir por 30 s antes de avisar/mudar.
            try:
                vivos_ = painel._vivos_tocaia(self)
                a_ = next((x for x in vivos_ if str(x.get("id")) == str(alvo)), None)
            except Exception:
                a_ = None
            if a_ and math.hypot(a_["x"] - atual["x"], a_["y"] - atual["y"]) / 100 <= RUMO_NA_ZONA_M:
                conf.pop(m.get("id"), None)
                continue
            chave_c = ("vivo",) if z.get("vivo") else (round(z["x"]), round(z["y"]))
            c0 = conf.get(m.get("id"))
            if not c0 or c0[0] != chave_c:
                conf[m.get("id")] = (chave_c, agora)
                continue
            if agora - c0[1] < RUMO_CONFIRMA_S:
                continue
            nome = (nome_especie(esp) or "o alvo").lower()
            quem = "o veterano" if m.get("urgente") else f"o {nome} da missão"
            zn = NOME_ZONA_TIPO.get(z.get("tipo"), z.get("tipo") or "")
            # a que distância e para que lado da espreita marcada ele está agora
            d_alvo = round(math.hypot(z["x"] - atual["x"], z["y"] - atual["y"]) / 100)
            lado = painel._rumo_nome(painel._rumo_bussola(atual, z))
            onde_txt = ("andando fora das zonas" if z.get("vivo") else f"na zona de {zn}") + f", a {d_alvo} metros desta espreita, para o {lado}"
            esp_pt = (m.get("local") or {})
            perto = bool(esp_pt) and math.hypot(pos["x"] - esp_pt["x"], pos["y"] - esp_pt["y"]) / 100 <= 300
            # fora das zonas o lugar muda a cada leitura: o aviso vale por quadro de 200 m (e no máximo um a cada 3 min)
            chave = (round(z["x"] / 20000), round(z["y"] / 20000), "vivo") if z.get("vivo") else (round(z["x"]), round(z["y"]))
            if perto:
                sug = {"chave": list(chave), "x": z["x"], "y": z["y"], "tipo_nome": zn, "dist": d_alvo, "lado": lado,
                       "vivo": bool(z.get("vivo"))}
                if m.get("sugestao_zona", {}).get("chave") != list(chave):
                    avisa = agora - m.get("rumo_avisado_em", 0) >= 180
                    m["sugestao_zona"] = sug
                    self.salvar_pendente = True
                    if avisa:
                        m["rumo_avisado_em"] = agora
                        self.avisar(f"Atenção: {quem} saiu daqui. Está {onde_txt}. Na janela da Espreita tem o botão para "
                                    "mudar para onde ele está.", titulo="Alvo saiu daqui", sub=nome_especie(esp), icone="trilha", card=False)
                else:
                    m["sugestao_zona"].update(x=z["x"], y=z["y"], dist=d_alvo, lado=lado)     # o botão leva para onde ele está agora
                continue
            if agora - m.get("tocaia_mudou_em", 0) < 180:
                continue
            pl = painel.emboscada(self, esp, zona_escolhida=painel.zona_ref(z))
            if not pl.get("ok") or pl.get("medindo"):
                continue
            m["tocaia"] = {"especie": esp, "zona": painel.zona_ref(z)}
            m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da espreita",
                          "raio_m": missoes.RAIO_TOCAIA_M}
            m["tocaia_mudou_em"] = agora
            m.pop("sugestao_zona", None)
            if (getattr(self, "emboscada_ativa", None) or {}).get("missao") == m["id"]:
                self.usar_tocaia(esp, m["tocaia"]["zona"], missao=m["id"])
            self.salvar_pendente = True
            if not (z.get("vivo") and atual.get("vivo")):       # andando fora das zonas o círculo só segue ele, sem aviso a cada troca
                self.avisar(f"{quem[0].upper() + quem[1:]} saiu de onde estava. Está {onde_txt}. Mudei a espreita para onde ele "
                            "está agora.", titulo="Espreita mudou", sub=nome_especie(esp), icone="trilha", card=False)

    def mudar_tocaia_para_alvo(self, id_):
        """Botão "Mudar a tocaia para onde ele vai" (com você no ponto, o app não muda sozinho)."""
        with self.lock:
            m = next((x for x in self.dados.get("missoes") or [] if x.get("id") == id_), None)
            if not m or not m.get("sugestao_zona") or not m.get("tocaia"):
                return {"ok": False, "erro": "Não há outra zona sugerida para esta missão."}
            sz, esp = m["sugestao_zona"], m["tocaia"]["especie"]
            ze = painel.zona_ref(sz)
            alvo = (m.get("cond") or {}).get("alvo_id")
            if alvo is not None:                       # 08/12: o botão leva para onde ele está AGORA (não onde estava no aviso)
                zv, _mot = painel.zona_do_alvo(self, alvo, esp)
                if zv is not None:
                    ze = painel.zona_ref(zv)
            pl = self.usar_tocaia(esp, ze, missao=m["id"])
            if not pl.get("ok"):
                return pl
            m["tocaia"] = {"especie": esp, "zona": ze}
            m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da espreita",
                          "raio_m": missoes.RAIO_TOCAIA_M}
            m["tocaia_mudou_em"] = time.time()
            m.pop("sugestao_zona", None)
            self.salvar_pendente = True
            return {"ok": True}

    def dia_jogo_passou(self, m):
        return m.get("prazo_dia") is not None and self.dados.get("dia_jogo", 0) > m["prazo_dia"]
