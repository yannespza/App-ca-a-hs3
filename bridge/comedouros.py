"""Comedouros (29/12, dono): tambor de grãos (uapiti e veados), tambor deitado (urso), carcaça (lobos) barril (javali e queixada), feno e sal (antílopes e carneiros) e caça pendurada (felinos, coiote e raposa, 30/12), pelo botão do mapa ou pela tela da F3 no jogo (comedouro_tela.py).
Pedido das 17h06: com custo e milho que acaba, 10 por mapa, a qualquer hora, chamando a cada 30 s até algum animal ficar
a menos de 10 m, alcance de 300 m (400 m desde as 21h20; sem limite desde 30/12 12h41: o mod escolhe o bando, conduzir.lua). 17h21: um tipo por vez (uapiti, veados) e, com o milho acabando, até 1 min entre chamadas. Quem monta e chama é o mod (Scripts\\comedouro.lua, lê comedouros_jogo.txt)."""
import hashlib
import math
import os
import re
import time
import uuid

import compat
import simulacao


class Comedouros:
    PRECO_COMEDOURO, PRECO_MILHO, MAX_COMEDOUROS = 500, 100, 10
    MILHO_H = 72.0                  # o milho dura 3 dias do jogo, contados só com você nesta reserva
    PERTO_ABASTECER = 3000          # cm
    # modelo → (nome na lista, a isca nos avisos, título e bichos na tela de escolha do jogo). O mod conhece os mesmos (TIPOS em comedouro.lua)
    MODELOS = {"milho": ("Comedouro de uapiti e veados", "O milho", "Uapiti e veados", "Uapiti, veado-mula e veado-de-cauda-branca"), "urso": ("Comedouro de urso", "A comida", "Urso", "Urso-negro"),
               "lobo": ("Comedouro de lobos", "A carcaça", "Lobos", "Lobo-cinzento"),
               "porco": ("Comedouro de javali e queixada", "A comida", "Javali e queixada", "Porco-feral e queixada"),
               "antilope": ("Comedouro de antílopes e carneiros", "A ração", "Antílopes e carneiros", "Nilgai, órix, antilocapra, carneiro-selvagem e aoudad"),
               "felino": ("Comedouro de felinos, coiote e raposa", "A carne", "Felinos, coiote e raposa", "Lince, puma, coiote e raposa")}

    # as espécies de cada modelo (a etiqueta mãe pega as filhas): as mesmas de TIPOS em comedouro.lua
    CHAMA = {"milho": ("Elk", "Deer"), "urso": ("Bear",), "lobo": ("Wolf",), "porco": ("Pig", "Peccary"), "antilope": ("Antelope", "Pronghorn", "Sheep"),
             "felino": ("Feline", "Canine.Coyote", "Fox")}
    # chamar com você longe (30/12 23h07). LONGE_M: abaixo disso é o mod que escolhe e conduz (ALCANCE_CHAMA = 800 m)
    # LONGE_RAIO_M é só o teto da chamada do mod (RAIO_M), não uma regra: 30/12 12h41, dono: "não precisa estar no raio estabelecido", e 31/12
    # 8h06, "já havíamos tirado esse limite de alcance" (eu tinha posto 450 m aqui, e 3 antilocapras a 434 m saíram do raio e se perderam).
    LONGE_M, LONGE_RAIO_M, LONGE_MAX = 850, 1500, 4
    TROTA_M = 80             # além disto o mod traz o bando (puxar.lua: trote até 300 m e caminhada dali até o comedouro)
    FOLGA_M = 150            # a chamada vai além do último do bando: ele pode estar indo embora quando ela sai
    # CHEGOU_M: quem come fica parado, e o último ponto do rastro para a até uns 50 m dele. Com 40, em 31/12 as 3 antilocapras comiam e uma
    # delas "não tinha chegado" (45 m): a visita não acabava nunca antes do prazo
    CHEGOU_M, FICA_S, VEM_S, PAZ_S, DESCANSA_S = 55, 900, 2700, 1200, 120

    def comedouro_ligado(self):
        return self.cfg.get("comedouro_ligado", False) is True

    def comedouro_modelo(self):
        """O último modelo escolhido, no app ou na tela do jogo: já vem marcado."""
        m = self.dados.get("comedouro_modelo")
        return m if m in self.MODELOS else "milho"

    def comedouros(self):
        return [c for c in (self.dados.get("comedouros") or {}).get(self.reserva() or "", []) if not c.get("falhou")]

    def comedouros_resumo(self):
        return {"ligado": self.comedouro_ligado(), "preco": self.PRECO_COMEDOURO, "preco_milho": self.PRECO_MILHO, "max": self.MAX_COMEDOUROS,
                "dura_h": self.MILHO_H, "modelo": self.comedouro_modelo(),
                "lista": [{k: c.get(k) for k in ("id", "nome", "x", "y", "pendente")} | {"modelo": c.get("modelo") or "milho"}
                                                 | {"milho": round(100 * max(0.0, c.get("resta_h") or 0) / self.MILHO_H),
                                                    "resta_h": round(max(0.0, c.get("resta_h") or 0), 1), "abastecendo": bool(c.get("milho_ref"))}
                                                 for c in self.comedouros()]}

    def comedouros_perto(self, pos, ate_m=3000):
        """Os comedouros montados perto de um ponto: [{"modelo", "m"}], do mais perto ao mais longe. Para os contratos do Earl (missoes.no_comedouro)."""
        if not isinstance(pos, dict) or "x" not in pos or "y" not in pos:
            return []
        l = [{"modelo": c.get("modelo") or "milho", "m": round(math.hypot(c["x"] - pos["x"], c["y"] - pos["y"]) / 100)}
             for c in self.comedouros() if not c.get("pendente")]
        return sorted((x for x in l if x["m"] <= ate_m), key=lambda x: x["m"])

    def _creditos(self):
        return (self.estado.get("moedas") or {}).get("Currency.Credits") or 0

    def _comedouro_lugar(self):
        """(x, y, z, yaw) do ponto 10 m à frente de onde você olha."""
        p, yaw = self.estado["pos"], float(self.estado.get("yaw") or 0)
        return (float(p["x"]) + math.cos(math.radians(yaw)) * 1000, float(p["y"]) + math.sin(math.radians(yaw)) * 1000, float(p.get("z") or 0), yaw)

    def comedouro_impede(self):
        """Por que não dá para montar aqui e agora (None = dá)."""
        if not (self.estado or {}).get("pos") or self.estado.get("chao") is False:
            return "Fique parado no chão."
        lista = self.comedouros()
        if len(lista) >= self.MAX_COMEDOUROS:
            return f"Você já tem {self.MAX_COMEDOUROS} comedouros nesta reserva. Desmonte um primeiro."
        cx, cy = self._comedouro_lugar()[:2]
        if any(math.hypot(o["x"] - cx, o["y"] - cy) < 5000 for o in lista):
            return "Já tem um comedouro a menos de 50 m daqui."
        return "Créditos insuficientes." if self._creditos() < self.PRECO_COMEDOURO else None

    def acao_comedouro(self, corpo):
        if corpo.get("modelo") in self.MODELOS and corpo.get("acao") in ("modelo", "montar"):
            self.dados["comedouro_modelo"] = corpo["modelo"]
            self.salvar_pendente = True
            if corpo["acao"] == "modelo":
                return {"ok": True}
        if not self.em_reserva():
            return {"ok": False, "erro": "Entre numa reserva no jogo primeiro."}
        acao = corpo.get("acao")
        lista = self.dados.setdefault("comedouros", {}).setdefault(self.reserva(), [])
        lista[:] = [c for c in lista if not c.get("falhou")]
        c = next((c for c in lista if c["id"] == corpo.get("id")), None)
        if acao == "desmontar":
            lista[:] = [o for o in lista if o is not c]
            self.salvar_pendente = True
            return {"ok": True}
        if not self.comedouro_ligado():
            return {"ok": False, "erro": "Ligue primeiro em Ajustes: \"Comedouros\"."}
        p = (self.estado or {}).get("pos")
        if not p or self.estado.get("chao") is False:
            return {"ok": False, "erro": "Fique parado no chão."}
        x, y, z = float(p["x"]), float(p["y"]), float(p.get("z") or 0)
        if acao == "montar":
            impede = self.comedouro_impede()
            if impede:
                return {"ok": False, "erro": impede}
            cx, cy, z, yaw = self._comedouro_lugar()
            ref = "ali" + uuid.uuid4().hex[:6]
            if not self.enviar_comando([f"comedouro_lugar {ref} {cx:.1f} {cy:.1f} {z:.1f} {yaw:.1f} {self.comedouro_modelo()}"]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
            self._com_pondo = {"ref": ref, "x": cx, "y": cy, "z": z, "giro": round(yaw, 1), "modelo": self.comedouro_modelo(),
                               "reserva": self.reserva(), "ts": time.time()}
            return {"ok": True}
        elif acao == "abastecer":
            if not c or c.get("pendente"):
                return {"ok": False, "erro": "Comedouro não encontrado."}
            if c.get("milho_ref") and time.time() - (c.get("milho_ts") or 0) < 60:
                return {"ok": False, "erro": "A isca já está sendo comprada."}
            if math.hypot(c["x"] - x, c["y"] - y) > self.PERTO_ABASTECER:
                return {"ok": False, "erro": "Chegue a menos de 30 m do comedouro para abastecer."}
            if (c.get("resta_h") or 0) > self.MILHO_H * .9:
                return {"ok": False, "erro": "O comedouro ainda está cheio."}
            if self._creditos() < self.PRECO_MILHO:
                return {"ok": False, "erro": "Créditos insuficientes."}
            ref = "mil" + uuid.uuid4().hex[:6]
            if not self.enviar_comando([f"cobrar {self.PRECO_MILHO} {ref}"]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
            c["milho_ref"], c["milho_ts"] = ref, time.time()
        else:
            return {"ok": False, "erro": "Pedido desconhecido."}
        self.salvar_pendente = True
        return {"ok": True}

    def _com_diz(self, texto, erro=False, sub=None):
        self.avisar(texto, titulo="Comedouro", icone="trilha", sub=sub or ("Não deu" if erro else ""))

    def comedouro_tecla(self):
        """F3 no jogo, avisada pelo mod. Quem abre a tela de escolha é o app, que lê a tecla direto (comedouro_tela.py); aqui
        só se diz por que ela não abriu."""
        if not self.comedouro_ligado():
            self._com_diz("Ligue primeiro em Ajustes: \"Comedouros\".", erro=True)

    def comedouro_lugar(self, ev):
        """O mod mediu o chão: serve, cobra e entra na lista; não serve, avisa e nada é cobrado."""
        p = getattr(self, "_com_pondo", None)
        if not p or p["ref"] != ev.get("ref"):
            return
        self._com_pondo = None
        if p["reserva"] != self.reserva():
            return
        if not ev.get("ok"):
            return self._com_diz((ev.get("erro") or "Não deu para montar aqui.") + " Nada foi cobrado.", erro=True)
        lista = self.dados.setdefault("comedouros", {}).setdefault(p["reserva"], [])
        if not self.enviar_comando([f"cobrar {self.PRECO_COMEDOURO} {p['ref']}"]):
            return self._com_diz("O jogo não está respondendo.", erro=True)
        nome = self.MODELOS[p["modelo"]][0]
        nums = {int(m.group(1)) for o in lista for m in [re.fullmatch(re.escape(nome) + r" (\d+)", str(o.get("nome") or ""))] if m}
        n = next(i for i in range(1, self.MAX_COMEDOUROS + 2) if i not in nums)
        lista.append({"id": p["ref"], "x": p["x"], "y": p["y"], "z": p["z"], "giro": p["giro"], "nome": f"{nome} {n}", "modelo": p["modelo"], "ts": time.time(),
                      "pendente": p["ref"], "resta_h": self.MILHO_H})
        self.salvar_pendente = True

    def comedouro_compra(self, ev):
        """O jogo respondeu à cobrança (evento "compra"): o comedouro aparece ou o milho é reposto."""
        ref = str(ev.get("ref") or "")
        for lista in (self.dados.get("comedouros") or {}).values():
            for c in lista:
                if c.get("pendente") == ref:
                    c.pop("pendente")
                    if not ev.get("ok"):
                        c["falhou"] = True
                    else:
                        self._com_diz(f"{c['nome']} pago (${self.PRECO_COMEDOURO}). Ele aparece à sua frente em alguns segundos.", sub=c["nome"])
                elif c.get("milho_ref") == ref:
                    c.pop("milho_ref")
                    if ev.get("ok"):
                        c["resta_h"] = self.MILHO_H
                else:
                    continue
                if not ev.get("ok"):
                    self.aviso_app = {"texto": "O jogo não aceitou o pagamento: créditos insuficientes.", "ts": time.time()}
                self.salvar_pendente = True

    def cuidar_comedouros(self):
        """Gasta o milho pela hora do jogo (passar o tempo também gasta) e escreve a lista que o mod lê."""
        reserva, hora = self.reserva(), (self.estado or {}).get("hora")
        antes, self._com_relogio = getattr(self, "_com_relogio", None), None
        if self.em_reserva() and self.comedouro_ligado() and isinstance(hora, (int, float)):
            self._com_relogio = (reserva, hora)
            if antes and antes[0] == reserva:
                passou = (hora - antes[1]) % 24
                if passou > 23.5:               # a hora do jogo oscilou para trás: não é um dia inteiro
                    passou = 0.0
                for c in self.comedouros():
                    resta = c.get("resta_h") or 0
                    if passou <= 0 or resta <= 0 or c.get("pendente"):
                        continue
                    c["resta_h"] = max(0.0, resta - passou)
                    if int(c["resta_h"]) != int(resta) or not c["resta_h"]:
                        self.salvar_pendente = True
                    if not c["resta_h"]:
                        self.avisar(f"{self.MODELOS.get(c.get('modelo'), self.MODELOS['milho'])[1]} do {c['nome']} acabou. Ele parou de chamar os animais.", titulo="Comedouro", icone="trilha", card=False)
        self.escrever_comedouros_jogo()
        self.chamar_de_longe()

    def chamar_de_longe(self):
        """Com você a mais de 850 m do comedouro, ele continua chamando o bando mais próximo dele, que vem andando na simulação do jogo, sem
        corpo. Uma ordem por comedouro: vale até o bando comer por 15 min, ir embora ou não chegar em 45 min mais 1 min a cada 20 m. O mod só faz a chamada."""
        agora = time.time()
        if agora - getattr(self, "_com_longe_em", 0) < 5:
            return
        self._com_longe_em = agora
        ordens, paz, prox = (self.__dict__.setdefault(k, {}) for k in ("_com_ordens", "_com_paz", "_com_prox"))
        pos, sim = (self.estado or {}).get("pos"), {}
        if self.em_reserva() and self.comedouro_ligado() and self.cfg.get("comedouro_longe", True) is not False and isinstance(pos, dict) and "x" in pos:
            sim = simulacao.bichos(self)
        nv = self.nivel()
        if getattr(self, "_com_longe_nv", nv) != nv:
            ordens.clear(), paz.clear(), prox.clear()
        self._com_longe_nv = nv
        longe = {c["id"]: c for c in self.comedouros() if sim and not c.get("pendente") and (c.get("resta_h") or 0) > 0
                 and math.hypot(c["x"] - pos["x"], c["y"] - pos["y"]) / 100 > self.LONGE_M}
        animais = ((self.pop_aqui() or {}).get("animais") or {}) if longe else {}
        mortos = {str(a.get("id")) for a in self.dados.get("abates") or []} if longe else set()

        def dist(c, i):
            b = sim.get(i)
            return math.hypot(b["x"] - c["x"], b["y"] - c["y"]) / 100 if b else None
        for id_, o in list(ordens.items()):
            c, fim = longe.get(id_), None
            ds = [d for d in (dist(c, i) for i in o["ids"] if str(i) not in mortos) if d is not None] if c else []
            if not ds:
                fim = "longe" if c is None else "sumiu"
            else:
                o["melhor"] = min(o["melhor"], min(ds))
                o["raio"] = self._com_raio(max(ds))
                o["trota"] = self._com_trota(sim, [i for i in o["ids"] if (dist(c, i) or 0) > self.TROTA_M], mortos) if "chegou" not in o else None
                if min(ds) <= self.CHEGOU_M:
                    o.setdefault("primeiro", agora)      # quem ficou para trás não segura a conta para sempre: 5 min depois do primeiro, começa
                if max(ds) <= self.CHEGOU_M or agora - o.get("primeiro", agora) > 300 or (min(ds) <= self.CHEGOU_M and agora - o["ini"] > o["prazo"]):
                    o.setdefault("chegou", agora)
                if min(ds) > o["melhor"] + 2 * self.FOLGA_M:
                    fim = "foi embora"
                elif agora - o.get("chegou", agora) >= self.FICA_S or ("chegou" not in o and agora - o["ini"] >= o["prazo"]):
                    fim = "acabou"
            if fim:
                del ordens[id_]
                if fim != "longe":                       # você chegou perto: quem assume é o mod, com o mesmo bando
                    paz.update({i: agora + self.PAZ_S for i in o["ids"]})
                    prox[id_] = agora + self.DESCANSA_S
        for i in [i for i, ate in paz.items() if ate <= agora]:
            del paz[i]
        for id_, c in longe.items():
            if id_ in ordens or len(ordens) >= self.LONGE_MAX or agora < prox.get(id_, 0):
                continue
            # a mesma espécie em dois lugares: quem atende a um ponto fica preso a ele por minutos
            usadas = {o["esp"] for o in ordens.values()}
            tipos = tuple("Animals.Types." + t for t in self.CHAMA.get(c.get("modelo") or "milho", ()))
            perto = []
            for i in sim:
                a = animais.get(i)
                esp = (a or {}).get("especie") or ""
                if not a or i in paz or str(i) in mortos or esp in usadas or not any(esp == t or esp.startswith(t + ".") for t in tipos):
                    continue
                d = dist(c, i)
                if d <= self.LONGE_RAIO_M:
                    perto.append((d, i, esp, a.get("bando")))
            if not perto:
                prox[id_] = agora + 30
                continue
            d0, i0, esp, bando = min(perto, key=lambda t: t[0])
            meus = [t for t in perto if t[2] == esp and (t[3] == bando if bando is not None else t[1] == i0)]
            ordens[id_] = {"esp": esp, "ids": [t[1] for t in meus], "ini": agora, "melhor": d0, "prazo": self.VEM_S + 3 * d0,
                           "raio": self._com_raio(max(t[0] for t in meus)),
                           "trota": self._com_trota(sim, [t[1] for t in meus if t[0] > self.TROTA_M], mortos)}
            print(f"comedouro {id_}: de longe, {len(meus)} {esp} a {d0:.0f} m")
        self.escrever_comedouros_longe(ordens)

    def _com_raio(self, m):
        """Raio da chamada, de 50 em 50 m, com folga: vai até o último do bando e quase não chama os outros."""
        return int(min(self.LONGE_RAIO_M, math.ceil((m + self.FOLGA_M) / 50) * 50))

    def _com_trota(self, sim, ids, mortos):
        """Quem ainda não está no comedouro: onde (o meio deles, de 50 em 50 m, em cm do jogo) e os números, para o mod trazer.
        31/12 11h56: dois já estavam a 130 m e o terceiro a 495; com o bando todo na lista, o mod pegava os dois da frente e nada andava."""
        vivos = [i for i in ids if str(i) not in mortos and i in sim]
        if not vivos:
            return None
        xs, ys = sorted(sim[i]["x"] for i in vivos), sorted(sim[i]["y"] for i in vivos)
        return round(xs[len(xs) // 2] / 5000) * 5000, round(ys[len(ys) // 2] / 5000) * 5000, ",".join(str(i) for i in vivos[:10])

    def escrever_comedouros_longe(self, ordens):
        if os.name != "nt" and not getattr(self, "simular_windows", False):
            return
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        corpo = "".join("\t".join(str(v) for v in (i, o["esp"], o["raio"]) + tuple(o.get("trota") or ())) + "\n" for i, o in sorted(ordens.items()))
        texto = f"#versao {hashlib.md5((nivel + corpo).encode()).hexdigest()[:10]} {nivel}\n{corpo}"
        if texto == getattr(self, "_com_longe_escrito", None) or (not corpo and getattr(self, "_com_longe_escrito", None) is None
                                                                  and not os.path.exists(os.path.join(pasta, "comedouros_longe.txt"))):
            return
        with open(os.path.join(pasta, "comedouros_longe.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        self._com_longe_escrito = texto

    def escrever_comedouros_jogo(self):
        if os.name != "nt" and not getattr(self, "simular_windows", False):
            return
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        if not self.em_reserva() and getattr(self, "_com_escrito", None):
            return          # 30/12 17h10: o app travou uns segundos, achou que não havia reserva, e o comedouro foi desmontado no meio da visita
        liga = "1" if self.comedouro_ligado() and "comedouro" not in compat.ruins(self.dados.get("compat")) else "0"
        if liga == "1" and self.cfg.get("comedouro_fita", True) is not False:
            liga = "1 fita"                     # estaca alta com fita laranja, para achar de longe
        corpo = "".join(f"{c['id']}\t{c['x']:.1f}\t{c['y']:.1f}\t{c['z']:.1f}\t{c.get('giro') or 0:.1f}\t{math.ceil(100 * max(0.0, c.get('resta_h') or 0) / self.MILHO_H)}\t{c.get('modelo') or 'milho'}\n"
                        for c in (self.comedouros() if self.em_reserva() else []) if not c.get("pendente"))
        texto = f"#versao {hashlib.md5((nivel + corpo).encode()).hexdigest()[:10]} {nivel}\n{corpo}"
        if (liga, texto) == getattr(self, "_com_escrito", None):
            return
        if liga == "0" and not os.path.exists(os.path.join(pasta, "comedouro.txt")):
            return                              # nunca ligou: nada para o mod ler
        with open(os.path.join(pasta, "comedouros_jogo.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        with open(os.path.join(pasta, "comedouro.txt"), "w", encoding="utf-8") as f:
            f.write(liga)
        self._com_escrito = (liga, texto)
