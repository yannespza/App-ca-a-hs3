"""13/12 12h08 (usuário escolheu as ideias 3, 4 e 6):

3. Recordes de tiro (dos tiros guardados no save, tiros_save): o tiro com mais energia, a bala que atravessou mais
   longe, o abate limpo mais longe (um tiro só, em órgão vital) e o bicho que mais correu depois do 1º tiro. Quando um
   recorde é batido, aviso só em texto (como os outros recordes: sem card no jogo e sem voz).
4. Líder do bando abatido: o app lembra quem era líder de quem entre os bichos perto (memoria.TabelaLocal). Abateu um
   líder: avisa e passa a acompanhar os que o seguiam: quem virou o novo líder (quando eles estão perto de novo) e se
   o bando se espalhou (posição de todos pela simulação, memoria.posicoes_reserva). É estudo: anota o que o jogo faz.
6. Série do manejo (aba Abates × reserva): potencial médio e idade média dos vivos de cada espécie, dia a dia, das
   fotos do censo (a idade média só existe a partir de 13/12; o potencial, desde o começo do censo).
"""
import math
import time

import missoes
import populacao
from especies import nome_especie

ACOMPANHAR_S = 6 * 3600          # acompanha o bando por até 6 h de jogo aberto (tempo real)
AMOSTRA_S = 300                  # uma medida do espalhamento a cada 5 min


def classe_concorda(classe, sexo):
    """'Adulto maduro' + fêmea -> 'adulta madura' (texto do app em português)."""
    c = (classe or "").lower()
    if sexo in (1, "fêmea", "Fêmea"):
        c = c.replace("adulto", "adulta").replace("maduro", "madura").replace("veterano", "veterana")
    return c


def _espalhamento(pos):
    """Distância mediana (m) de cada bicho ao centro do grupo."""
    if len(pos) < 2:
        return None
    cx = sum(p[0] for p in pos) / len(pos)
    cy = sum(p[1] for p in pos) / len(pos)
    d = sorted(math.hypot(p[0] - cx, p[1] - cy) / 100 for p in pos)
    return round(d[len(d) // 2])


class RecordesLider:
    # ------------------------------------------------------------------ 3. recordes de tiro
    def recordes_tiro(self):
        """Os 4 recordes, cada um {valor, texto, especie, reserva, ts, dia, antes_do_app} ou None."""
        if not populacao.TIROS_SAVE:
            return {}
        por_id = {a.get("id"): a for a in self.abates_carreira() if a.get("id") is not None}
        rec = {"energia": None, "atravessou": None, "limpo": None, "correu": None}

        def base(a, aid):
            a = a or {}
            return {"especie": a.get("especie_nome") or nome_especie(a.get("especie")) or "Animal", "tag": a.get("especie"),
                    "grupo": a.get("grupo"), "reserva": a.get("reserva"), "ts": a.get("ts"), "dia": a.get("dia_jogo"),
                    "antes_do_app": bool(a.get("do_save")), "id": aid}

        for aid, d in populacao.TIROS_SAVE.items():
            a = por_id.get(aid)
            tiros = d.get("tiros") or []
            for t in tiros:
                if not t.get("bagos") and isinstance(t.get("energia_j"), (int, float)) and t["energia_j"] > ((rec["energia"] or {}).get("valor") or 0):
                    rec["energia"] = dict(base(a, aid), valor=t["energia_j"], dist=t.get("distancia_m"))
                if t.get("atravessou") and isinstance(t.get("distancia_m"), (int, float)) and t["distancia_m"] > ((rec["atravessou"] or {}).get("valor") or 0):
                    rec["atravessou"] = dict(base(a, aid), valor=t["distancia_m"], energia=t.get("energia_j"))
            if len(tiros) == 1 and missoes.acertou_vital([o[0] for o in tiros[0].get("orgaos") or []]):
                dist = tiros[0].get("distancia_m")
                if isinstance(dist, (int, float)) and dist > ((rec["limpo"] or {}).get("valor") or 0):
                    rec["limpo"] = dict(base(a, aid), valor=dist)
            if a and tiros and tiros[0].get("local") and isinstance(a.get("pos"), dict) and a["pos"].get("x") is not None:
                andou = math.hypot(a["pos"]["x"] - tiros[0]["local"][0], a["pos"]["y"] - tiros[0]["local"][1]) / 100
                if andou > ((rec["correu"] or {}).get("valor") or 0):
                    rec["correu"] = dict(base(a, aid), valor=round(andou), tiros=len(tiros))
        return rec

    def conferir_recordes_tiro(self):
        """Depois de cada leitura do save: aviso em texto quando um recorde de tiro sobe (dentro do lock)."""
        try:
            rec = self.recordes_tiro()
        except Exception as e:
            print("recordes de tiro:", repr(e))
            return
        if not rec:
            return
        vistos = self.dados.get("recordes_tiro_vistos")
        atual = {k: (v or {}).get("valor") for k, v in rec.items()}
        self.dados["recordes_tiro_vistos"] = atual
        if vistos is None:              # primeira vez: só guarda (não avisa os recordes antigos)
            self.salvar_pendente = True
            return
        txt = {"energia": lambda r: f"Tiro com mais energia: {r['valor']:,} J".replace(",", ".") + f" no {r['especie'].lower()}.",
               "atravessou": lambda r: f"Bala que atravessou mais longe: {round(r['valor'])} m ({r['especie'].lower()}).",
               "limpo": lambda r: f"Abate limpo mais longe (um tiro, órgão vital): {round(r['valor'])} m ({r['especie'].lower()}).",
               "correu": lambda r: f"Bicho que mais correu depois do tiro: {r['valor']} m ({r['especie'].lower()})."}
        for k, v in atual.items():
            if v is not None and (vistos.get(k) is None or v > vistos[k]) and rec[k] and not rec[k].get("antes_do_app"):
                self.avisar(txt[k](rec[k]), titulo="Recorde de tiro", icone="trilha", card=False, falar=False)
        if atual != vistos:
            self.salvar_pendente = True

    # ------------------------------------------------------------------ 4. líder do bando abatido
    def anotar_lideres(self, vivos):
        """Chamado na leitura dos bichos perto: guarda quem é líder de quem (os últimos 2 min) e acompanha os bandos
        que perderam o líder."""
        agora = time.time()
        if agora - getattr(self, "_lid_ts", 0) < 10 or self.cfg.get("bandos_memoria", True) is False:
            return
        self._lid_ts = agora
        import memoria
        pos = {int(a["id"]): (a["x"], a["y"]) for a in vivos
               if isinstance(a, dict) and a.get("id") and a.get("x") is not None and ".Bird." not in str(a.get("especie"))}
        tab = memoria.lideres_perto(pos, (self.estado or {}).get("pos"))
        if not tab:
            return
        mem = self.__dict__.setdefault("_lid_mem", {})
        for i, v in tab.items():
            mem[i] = {"lider": v.get("lider"), "ts": agora}
        for i in [i for i, v in mem.items() if agora - v["ts"] > 120]:
            mem.pop(i, None)
        for ac in self.dados.get("lideres_abatidos") or []:
            if ac.get("fim") or not ac.get("seguidores"):
                continue
            for s in ac["seguidores"]:
                v = tab.get(s)
                if not v:
                    continue
                novo = v.get("lider")
                if isinstance(novo, int) and novo > 0 and novo != ac["id"] and novo != ac.get("novo_lider"):
                    ac["novo_lider"], ac["novo_lider_ts"], ac["novo_lider_dia"] = novo, agora, self.dados.get("dia_jogo", 0)
                    ac["novo_lider_desc"] = self._desc_bicho(novo)
                    self.avisar(f"O bando de {ac['especie_nome'].lower()} que perdeu o líder já segue outro: "
                                f"{ac['novo_lider_desc'] or 'Nº ' + str(novo)}.", titulo="Bando sem líder",
                                icone="trilha", card=False, falar=False)
                    self.salvar_pendente = True
                    break

    def _desc_bicho(self, id_):
        try:
            b = (self.pop_aqui() or {}).get("animais", {}).get(int(id_))
            if not b:
                return None
            cl = populacao.classe(b.get("idade_dias"), b.get("especie"), populacao._maiores(self.pop_aqui()).get(b.get("especie")))
            return " ".join(x for x in ({0: "macho", 1: "fêmea"}.get(b.get("sexo")), classe_concorda(cl, b.get("sexo"))) if x) or None
        except Exception:
            return None

    def lider_abatido(self, ab):
        """No abate (processar): o bicho era líder de outros nos últimos 2 min? Avisa e começa a acompanhar o bando."""
        try:
            id_ = int(ab.get("id"))
        except (TypeError, ValueError):
            return
        mem = self.__dict__.get("_lid_mem") or {}
        agora = time.time()
        seg = [i for i, v in mem.items() if i != id_ and v.get("lider") == id_ and agora - v["ts"] <= 120]
        if not seg:
            return
        nome = ab.get("especie_nome") or nome_especie(ab.get("especie")) or "Animal"
        ac = {"id": id_, "especie": ab.get("especie"), "especie_nome": nome, "reserva": self.nivel(), "ts": agora,
              "dia": self.dados.get("dia_jogo", 0), "seguidores": seg, "sexo": ab.get("sexo_nome"),
              "amostras": []}
        p0 = self._pos_seguidores(seg)
        if p0:
            ac["amostras"].append({"ts": agora, "esp": _espalhamento(p0), "n": len(p0)})
        lst = self.dados.setdefault("lideres_abatidos", [])
        lst.append(ac)
        del lst[:-30]
        self.salvar_pendente = True
        self.avisar(f"Você abateu o líder do bando de {nome.lower()}: ele guiava mais {len(seg)}. "
                    "O app vai acompanhar o bando (Animais › Manejo › Abates × reserva).", titulo="Líder do bando", icone="trilha",
                    card=False, falar=False)

    def _pos_seguidores(self, ids):
        try:
            import memoria
            pr = memoria.posicoes_reserva() or {}
        except Exception:
            pr = {}
        return [pr[i] for i in ids if i in pr]

    def acompanhar_bandos(self):
        """A cada 5 min: espalhamento dos seguidores de cada líder abatido (pela simulação, a reserva toda)."""
        agora = time.time()
        if agora - getattr(self, "_acomp_ts", 0) < AMOSTRA_S:
            return
        self._acomp_ts = agora
        for ac in self.dados.get("lideres_abatidos") or []:
            if ac.get("fim"):
                continue
            if agora - ac["ts"] > ACOMPANHAR_S:
                ac["fim"] = agora
                self.salvar_pendente = True
                continue
            if ac.get("reserva") != self.nivel():
                continue
            vivos = set((self.pop_aqui() or {}).get("animais", {}))
            ac["vivos"] = sum(1 for s in ac["seguidores"] if s in vivos) if vivos else ac.get("vivos")
            p = self._pos_seguidores(ac["seguidores"])
            if len(p) >= 2:
                ac["amostras"].append({"ts": agora, "esp": _espalhamento(p), "n": len(p)})
                del ac["amostras"][:-80]
                self.salvar_pendente = True

    def lideres_abatidos_lista(self, nv=None):
        out = []
        for ac in reversed(self.dados.get("lideres_abatidos") or []):
            if nv and ac.get("reserva") != nv:
                continue
            am = ac.get("amostras") or []
            out.append({"especie": ac.get("especie"), "especie_nome": ac.get("especie_nome"), "dia": ac.get("dia"), "ts": ac.get("ts"),
                        "seguidores": len(ac.get("seguidores") or []), "vivos": ac.get("vivos"),
                        "esp_antes": am[0]["esp"] if am else None, "esp_agora": am[-1]["esp"] if len(am) > 1 else None,
                        "esp_max": max((x["esp"] for x in am if x.get("esp") is not None), default=None),
                        "horas": round(((am[-1]["ts"] if am else ac["ts"]) - ac["ts"]) / 3600, 1),
                        "novo_lider": ac.get("novo_lider_desc") or (f"Nº {ac['novo_lider']}" if ac.get("novo_lider") else None),
                        "novo_lider_dia": ac.get("novo_lider_dia"), "acompanhando": not ac.get("fim")})
        return out

    # ------------------------------------------------------------------ 6. série do manejo
    def serie_manejo(self, nv, especie):
        """[[dia, potencial médio dos vivos, idade média em dias ou None, total]] da espécie, das fotos do censo."""
        fotos = (((self.dados.get("censo") or {}).get(nv)) or {}).get("fotos") or []
        out = []
        for f in fotos:
            e = (f.get("especies") or {}).get(especie)
            if not e:
                continue
            out.append([f.get("dia"), e[3], e[5] if len(e) > 5 else None, e[0]])
        return out
