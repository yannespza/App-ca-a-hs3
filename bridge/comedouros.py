"""Comedouros (29/12, dono): tambor de grãos (uapiti e veados), tambor deitado (urso), carcaça (lobos) barril (javali e queixada), feno e sal (antílopes e carneiros) e caça pendurada (felinos e coiote, 30/12), pelo botão do mapa ou pela tela da F3 no jogo (comedouro_tela.py).
Pedido das 17h06: com custo e milho que acaba, 10 por mapa, a qualquer hora, chamando a cada 30 s até algum animal ficar
a menos de 10 m, alcance de 300 m (400 m desde as 21h20, nos três modelos). 17h21: um tipo por vez (uapiti, veados) e, com o milho acabando, até 1 min entre chamadas. Quem monta e chama é o mod (Scripts\\comedouro.lua, lê comedouros_jogo.txt)."""
import hashlib
import math
import os
import re
import time
import uuid

import compat


class Comedouros:
    PRECO_COMEDOURO, PRECO_MILHO, MAX_COMEDOUROS = 500, 100, 10
    MILHO_H = 72.0                  # o milho dura 3 dias do jogo, contados só com você nesta reserva
    PERTO_ABASTECER = 3000          # cm
    SOLTA_S, VIZINHO = 360, 80000   # 30/12: o bicho chamado só larga o lugar antigo ~5 min depois da última chamada (comedouro.lua espera igual)
    # modelo → (nome na lista, a isca nos avisos, título e bichos na tela de escolha do jogo). O mod conhece os mesmos (TIPOS em comedouro.lua)
    MODELOS = {"milho": ("Comedouro de uapiti e veados", "O milho", "Uapiti e veados", "Uapiti, veado-mula e veado-de-cauda-branca"), "urso": ("Comedouro de urso", "A comida", "Urso", "Urso-negro"),
               "lobo": ("Comedouro de lobos", "A carcaça", "Lobos", "Lobo-cinzento"),
               "porco": ("Comedouro de javali e queixada", "A comida", "Javali e queixada", "Porco-feral e queixada"),
               "antilope": ("Comedouro de antílopes e carneiros", "A ração", "Antílopes e carneiros", "Nilgai, órix, antilocapra, carneiro-selvagem e aoudad"),
               "felino": ("Comedouro de felinos e coiote", "A carne", "Felinos e coiote", "Lince, puma e coiote")}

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
                                                    "resta_h": round(max(0.0, c.get("resta_h") or 0), 1), "abastecendo": bool(c.get("milho_ref")),
                                                    "espera_min": self.comedouro_espera(c)}
                                                 for c in self.comedouros()]}

    def comedouro_espera(self, c):
        """Minutos até este começar a chamar, se um do mesmo modelo foi desmontado por perto agora há pouco (0 = já chama)."""
        falta = [d["ts"] + self.SOLTA_S - time.time() for d in getattr(self, "_com_desmontados", [])
                 if d["reserva"] == self.reserva() and d["modelo"] == (c.get("modelo") or "milho")
                 and self.PERTO_ABASTECER < math.hypot(d["x"] - c["x"], d["y"] - c["y"]) <= self.VIZINHO]
        return max([0] + [math.ceil(f / 60) for f in falta])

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
            if c and (c.get("resta_h") or 0) > 0 and not c.get("pendente"):
                velhos = [d for d in getattr(self, "_com_desmontados", []) if time.time() - d["ts"] < self.SOLTA_S]
                self._com_desmontados = velhos + [{"modelo": c.get("modelo") or "milho", "x": c["x"], "y": c["y"], "reserva": self.reserva(), "ts": time.time()}]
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
                        falta = self.comedouro_espera(c)
                        self._com_diz(f"{c['nome']} pago (${self.PRECO_COMEDOURO}). Ele aparece à sua frente em alguns segundos."
                                      + (f" Os animais ainda vão ao comedouro que você desmontou: este começa a chamar em uns {falta} min." if falta else ""), sub=c["nome"])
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

    def escrever_comedouros_jogo(self):
        if os.name != "nt" and not getattr(self, "simular_windows", False):
            return
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        liga = "1" if self.comedouro_ligado() and "comedouro" not in compat.ruins(self.dados.get("compat")) else "0"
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
