"""Ficha de vida de cada bicho (13/12, lista dos animais, item 1).

O mod manda os animais perto de você (~800 m) a cada segundo (animais.json). O app guarda, para cada bicho, cada
encontro: dia e hora do jogo e onde ele estava (um encontro novo só depois de 30 min sem vê-lo). Assim a ficha mostra
quando você o viu pela primeira vez, quantas vezes cruzou com ele, por onde ele anda e a genética e idade de quando
começou a ser visto. O peso exato não fica guardado (regra do app: só a faixa, na marcação).

Arquivo próprio na pasta da carreira (vida_animais.json), para não inchar dados_hs3.json.
"""
import json
import math
import os
import time

INTERVALO_S = 1800        # encontro novo depois de 30 min (tempo real) sem ver o bicho
MAX_LUGARES = 20
MAX_BICHOS = 4000


class VidaAnimais:
    PASTA_CARREIRA = None    # a carreira em uso (companion.usar_carreira troca)

    def _vida_arq(self):
        pasta = self.PASTA_CARREIRA or os.path.dirname(os.path.abspath(__file__))
        return os.path.join(pasta, "vida_animais.json")

    def vida_dados(self):
        arq = self._vida_arq()
        if getattr(self, "_vida_arq_atual", None) != arq:
            try:
                with open(arq, encoding="utf-8") as f:
                    d = json.load(f)
                self._vida = d if isinstance(d, dict) else {}
            except Exception:
                self._vida = {}
            self._vida_arq_atual, self._vida_mudou = arq, False
            self._vida_limpar()
        return self._vida

    def _vida_limpar(self):
        """14/12: tira os "encontros" no ponto (0, 0) do mapa, gravados em 13–14/12 de bichos que o jogo ainda estava
        criando (ver extras.limpar_animais). Bicho que só tinha esse encontro sai da ficha."""
        for k in list(self._vida):
            r = self._vida[k]
            if not isinstance(r, dict):
                self._vida.pop(k)
                self._vida_mudou = True
                continue
            lug = [x for x in (r.get("l") or []) if not (len(x) > 1 and x[0] == 0 and x[1] == 0)]
            p = r.get("p") or []
            ruim_p = len(p) > 2 and p[1] == 0 and p[2] == 0
            if len(lug) == len(r.get("l") or []) and not ruim_p:
                continue
            self._vida_mudou = True
            if not lug:
                self._vida.pop(k)
                continue
            r["l"] = lug
            r["n"] = max(1, r.get("n", 1) - 1) if ruim_p else r.get("n", 1)
            if ruim_p:
                r["p"] = [p[0]] + lug[0]

    def anotar_vida(self, vivos, ts=None):
        """vivos: a lista de animais.json. Chamado a cada leitura; trabalha no máximo a cada 20 s."""
        agora = time.time()
        if agora - getattr(self, "_vida_ts", 0) < 20 or not vivos:
            return
        self._vida_ts = agora
        d = self.vida_dados()
        dia = self.dados.get("dia_jogo", 0)
        hora = (self.estado or {}).get("hora")
        hora = round(hora, 2) if isinstance(hora, (int, float)) else None
        nv = self.nivel()
        for a in vivos:
            if not isinstance(a, dict) or a.get("id") is None or a.get("x") is None:
                continue
            k = str(a["id"])
            r = d.get(k)
            lugar = [round(a["x"]), round(a["y"]), dia, hora]
            if not r:
                d[k] = {"e": a.get("especie"), "r": nv, "s": a.get("sexo"), "n": 1, "p": [agora] + lugar, "u": agora,
                        "g0": a.get("genetica"), "i0": a.get("idade_dias"), "l": [lugar]}
                self._vida_mudou = True
                continue
            if agora - r.get("u", 0) >= INTERVALO_S:
                r["n"] = r.get("n", 1) + 1
                r.setdefault("l", []).append(lugar)
                del r["l"][:-MAX_LUGARES]
                self._vida_mudou = True
            r["u"] = agora
        if len(d) > MAX_BICHOS:
            for k, _ in sorted(d.items(), key=lambda kv: kv[1].get("u", 0))[:len(d) - MAX_BICHOS]:
                d.pop(k, None)
        if self._vida_mudou and agora - getattr(self, "_vida_salvo", 0) > 120:
            self.salvar_vida()

    def salvar_vida(self):
        if not getattr(self, "_vida_mudou", False):
            return
        arq = self._vida_arq()
        try:
            tmp = arq + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._vida, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, arq)
            self._vida_mudou, self._vida_salvo = False, time.time()
        except Exception as e:
            print("vida dos animais:", repr(e))

    def vida_do(self, id_, genetica=None):
        """Resumo para a ficha: primeiro encontro, quantos encontros, área por onde anda, genética de quando começou."""
        r = self.vida_dados().get(str(id_))
        if not r:
            return None
        p = r.get("p") or []
        out = {"vezes": r.get("n", 1), "primeiro_dia": p[3] if len(p) > 3 else None, "primeiro_hora": p[4] if len(p) > 4 else None}
        lug = r.get("l") or []
        if len(lug) >= 3:
            cx = sum(x[0] for x in lug) / len(lug)
            cy = sum(x[1] for x in lug) / len(lug)
            out["area_m"] = round(max(math.hypot(x[0] - cx, x[1] - cy) for x in lug) / 100)
            horas = [x[3] for x in lug if isinstance(x[3], (int, float))]
            if len(horas) >= 3:
                per = {"madrugada": 0, "manhã": 0, "tarde": 0, "noite": 0}
                for h in horas:
                    per["madrugada" if h < 6 else "manhã" if h < 12 else "tarde" if h < 18 else "noite"] += 1
                melhor = max(per, key=per.get)
                if per[melhor] >= 2 and per[melhor] / len(horas) >= 0.5:
                    out["periodo"] = melhor
        if r.get("u"):
            out["ultimo_min"] = round((time.time() - r["u"]) / 60)
        g0 = r.get("g0")
        if isinstance(g0, (int, float)) and isinstance(genetica, (int, float)) and genetica - g0 >= 0.005:
            out["genetica_antes"] = round(g0, 3)
        if isinstance(r.get("i0"), int):
            out["idade_primeiro"] = r["i0"]
        return out

    # 13/12 (lista dos animais, item 2): líder do bando, lido da tabela dos bichos perto na memória do jogo (só leitura,
    # memoria.TabelaLocal). Só para os bichos carregados perto de você; Ajustes › bandos_memoria desliga.
    def lider_do(self, id_):
        if self.cfg.get("bandos_memoria", True) is False or not self.em_reserva():
            return None
        try:
            id_ = int(id_)
        except (TypeError, ValueError):
            return None
        import memoria
        arq = self.cache.json(self.caminho("animais.json"), None) or {}
        vivos = (arq.get("animais") or []) if time.time() - (arq.get("ts") or 0) < 30 else []     # 14/12: só lista fresca
        pos = {int(a["id"]): (a["x"], a["y"]) for a in vivos
               if isinstance(a, dict) and a.get("id") and a.get("x") is not None and ".Bird." not in str(a.get("especie"))}
        tab = memoria.lideres_perto(pos, (self.estado or {}).get("pos"))
        r = (tab or {}).get(id_)
        if not r:
            return None
        lid = r.get("lider")
        seguem = sum(1 for k, v in tab.items() if k != id_ and v.get("lider") == id_)
        if lid == id_ or seguem:              # cão-da-pradaria: o líder às vezes tem -1 no próprio campo
            return {"papel": "lider", "seguem": seguem}
        if not isinstance(lid, int) or lid <= 0:
            return {"papel": "sozinho"}
        out = {"papel": "segue", "lider": lid}
        try:
            b = (self.pop_aqui() or {}).get("animais", {}).get(lid)
            if b:
                import populacao
                out["lider_sexo"] = {0: "macho", 1: "fêmea"}.get(b.get("sexo"))
                cl = populacao.classe(b.get("idade_dias"), b.get("especie"), populacao._maiores(self.pop_aqui()).get(b.get("especie")))
                from recordes_lider import classe_concorda
                out["lider_classe"] = classe_concorda(cl, b.get("sexo")) if cl else None
        except Exception:
            pass
        return out
