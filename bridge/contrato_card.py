"""Card de contrato cumprido no meio da tela do jogo (22/12/2026).

Pedido do usuário: "vamos criar cards, iguais o da história, pra cada missão finalizada. Ela aparece após a tela do abate.
Indicando que a missão foi finalizada, a frase de agradecimento de quem pediu (pode ser voz tbm)".

- Vale para todo contrato do app (os do próprio jogo já têm o aviso deles). Quem agradece é o morador que pediu; sem
  morador (sem chave do Gemini, espreita, urgente), o agente do contrato ou o Earl.
- O agradecimento do morador vem junto com o pedido (avulsas.py, mesmo pedido ao Gemini); se faltar, sai uma frase pronta.
- A voz é preparada enquanto o contrato está aceito, uma vez por contrato, começando pelo modelo mais leve: a cota do
  melhor fica para a história. Sem voz pronta, o card aparece só com o texto; ele nunca espera a voz.
- O agradecimento falado é curto (uns 4 s): o card fica CONTRATO_CARD_S mesmo assim, para dar tempo de ler.
- Os cards da história e dos contratos passam pela mesma fila: um abate que fecha os dois mostra um depois do outro.
"""
import hashlib
import os
import threading
import time

import missoes
import narrador
from caminhos import WEB_DIR
from especies import nome_especie

AGENTE_VOZ = {"NPC.Vendor.Ranger": "guarda", "NPC.Vendor.Butcher": "acougueiro", "NPC.Vendor.SportsShooter": "atirador",
              "NPC.Vendor.DogHandler": "adestrador"}
AGENTE_REP = {"NPC.Vendor.Ranger": "o guarda-florestal", "NPC.Vendor.Butcher": "o açougueiro",
              "NPC.Vendor.SportsShooter": "o atirador esportivo", "NPC.Vendor.DogHandler": "o adestrador de cães"}
# frases prontas (sem dizer obrigado/obrigada: valem para qualquer pessoa)
FRASES = {
    "morador": ["Serviço bem feito. Fico te devendo uma.", "Era disso mesmo que eu precisava. Passa aqui depois para um café.",
                "Palavra dada, palavra cumprida. Aqui você tem porta aberta.", "Eu sabia que podia contar com você. Leva um pão da casa na volta."],
    "ameaca": ["Hoje a gente dorme em paz por aqui. Fico te devendo essa.", "Voltou o sossego. O café é por minha conta.",
               "Já dá para deixar a porteira aberta de novo. Bom trabalho."],
    "earl": ["Bom serviço. O dinheiro já está na mesa.", "É assim que se faz. Descansa um pouco, que amanhã tem mais.",
             "Não esperava menos de você. Negócio fechado."],
    "guarda": ["Relatório fechado. A reserva agradece.", "Do jeito que tinha de ser. Bom trabalho de campo."],
    "acougueiro": ["Olha só que beleza de peça! Esta eu vendo antes do meio-dia.", "Carne boa, caçador bom. Negócio fechado."],
    "atirador": ["Tá bom, tá bom, eu pago a aposta. Belo tiro.", "Confesso que eu duvidei. Belo tiro."],
    "adestrador": ["Os cães também agradecem. Bom trabalho.", "Trabalho calmo e bem feito. É assim que eu gosto."],
}


def quem_agradece(m):
    """(voz, nome mostrado, frase)."""
    p = m.get("pedido") or {}
    if p.get("quem"):
        voz, nome, lista = "m:" + p["quem"].split(",")[0].strip(), p["quem"], FRASES["ameaca" if m.get("ameaca") else "morador"]
        if p.get("obrigado"):
            return voz, nome, p["obrigado"]
    elif m.get("estilo") and AGENTE_VOZ.get(m.get("vendedor")):
        voz = AGENTE_VOZ[m["vendedor"]]
        nome, lista = missoes.AGENTE_NOME[m["vendedor"]], FRASES[voz]
    else:
        voz, nome, lista = "earl", "Velho Earl", FRASES["earl"]
    return voz, nome, lista[int(hashlib.md5(str(m.get("id")).encode()).hexdigest()[:6], 16) % len(lista)]


def desenhar(t, pw):
    """O card, no mesmo papel dos cards da história."""
    import historia_png as H
    S, _s = H.S, H.S._s
    p = H._Pagina(pw)
    p.texto("MISSÃO CUMPRIDA", "oswald-latin-700-normal", 14, H.LIQUEN, "c", antes=4, depois=8)
    p.texto(t.get("titulo") or "", "rye-latin-400-normal", 32, H.TINTA, "c", passo=44, depois=8, max_linhas=2, titulo=True)
    p.texto(t.get("descricao") or "", "roboto-slab-latin-400-normal", 15, H.TINTA2, "c", passo=23, depois=14, max_linhas=4)
    if t.get("especie_nome"):
        f_esp, f_pg = H._f(pw, "oswald-latin-700-normal", 19), H._f(pw, "oswald-latin-700-normal", 17)

        def bicho(d, im, y):
            d.rounded_rectangle((_s(H.MARGEM), _s(y), _s(H.LARG - H.MARGEM), _s(y + 70)), radius=_s(8), fill=H.PAPEL2 + (255,),
                                outline=H.BORDA + (255,), width=_s(2))
            sl, x = S._silhueta(pw, t.get("grupo"), t.get("especie"), 46, H.TINTA, max_w=80), H.MARGEM + 22
            if sl is not None:
                im.alpha_composite(sl, (_s(x + 40) - sl.width // 2, _s(y + 35) - sl.height // 2))
                x += 104
            d.text((_s(x), _s(y + 21)), t["especie_nome"], font=f_esp, fill=H.TINTA + (255,))
            if t.get("feito"):
                lx = d.textlength(t["feito"], font=f_pg)
                d.text((_s(H.LARG - H.MARGEM - 20) - lx, _s(y + 23)), t["feito"], font=f_pg, fill=H.TINTA2 + (255,))
        p.bloco(90, bicho)
    p.texto(f"“{t['frase']}”", "roboto-slab-latin-400-normal", 19, H.TINTA, "c", passo=30, antes=4, depois=6, max_linhas=5)
    p.texto(t.get("quem") or "", "oswald-latin-700-normal", 16, H.AMBAR, "c", passo=24, depois=8)
    ganho = "  ·  ".join(x for x in (f"$ {int(t['creditos']):,}".replace(",", ".") if t.get("creditos") else None,
                                       f"+{t['reputacao']} de reputação com {t['agente']}" if t.get("reputacao") else None) if x)
    if ganho:
        p.linha(4, 12)
        p.texto(ganho, "oswald-latin-700-normal", 18, H.TINTA, "c", passo=28, depois=0)
    return p.desenhar()


class CardContrato:
    CONTRATO_CARD_S = 12
    CONTRATO_RECENTE_S = 600       # app reaberto depois disso: o card não aparece mais

    def contrato_card_ligado(self):
        return self.cfg.get("contrato_card_jogo", True) is not False

    def contrato_voz_ligada(self):
        return (self.contrato_card_ligado() and self.cfg.get("contrato_voz", True) is not False
                and bool(str(self.cfg.get("gemini_chave") or "").strip()))

    def contrato_card_dados(self, m):
        voz, quem, frase = quem_agradece(m)
        ids = [k.split(":", 1)[1] for k in m.get("contados") or [] if str(k).startswith("abate_confirmado:")]
        ab = next((a for a in reversed(self.dados.get("abates") or []) if ids and str(a.get("id")) == ids[-1]), None) or {}
        ag, meta = missoes.agente_de(m), int(m.get("meta") or 1)
        return {"titulo": m.get("titulo"), "descricao": m["desc_base"] + "." if m.get("desc_base") else m.get("descricao"), "voz": voz, "quem": quem, "frase": frase,
                "grupo": ab.get("grupo"), "especie": ab.get("especie"),
                "especie_nome": (ab.get("especie_nome") or nome_especie(ab.get("especie"))) if ab else None,
                "feito": f"{meta} de {meta}" if meta > 1 else None,
                "creditos": m.get("creditos_pagos") if m.get("enviado") else m.get("creditos"),
                "reputacao": m.get("reputacao"), "agente": AGENTE_REP.get(ag, "Earl")}

    def cuidar_card_contrato(self):
        """No ciclo, depois do pagamento: contrato que terminou agora ganha o card (uma vez)."""
        agora = time.time()
        for m in self.dados.get("missoes") or []:
            if m.get("status") not in ("concluida", "paga") or m.get("card_fim") or not m.get("concluida_em"):
                continue
            recente = agora - m["concluida_em"] < self.CONTRATO_RECENTE_S
            if recente and not self.em_reserva():
                continue
            m["card_fim"] = agora
            self.salvar_pendente = True
            if not recente:
                continue
            ok = self.contrato_card(m)
            _, quem, frase = quem_agradece(m)
            self.avisar(f"{m.get('titulo')}. {quem}: “{frase}”", titulo="Missão cumprida", sub="Contrato", tipo="contrato", card=not ok)
        self._contrato_voz_preparar()

    def contrato_card(self, m):
        if not self.contrato_card_ligado():
            return False
        t = self.contrato_card_dados(m)
        wav = self.narracao_guardada([(t["voz"], t["frase"])]) if self.contrato_voz_ligada() else None
        seg = max(self.CONTRATO_CARD_S, int(narrador.duracao_wav(wav) + 4)) if wav else self.CONTRATO_CARD_S
        ok = self.cards_meio_por([("contrato", t)], [wav], [seg], ordem=0, minimo=self.CONTRATO_CARD_S)
        if ok:
            print(f"card de contrato cumprido: {m.get('titulo')}" + (" (com voz)" if wav else ""))
        return ok

    def contrato_card_teste(self, voz=False):
        """O card do último contrato cumprido, de novo (conferência no PC). voz: se faltar o áudio, pede agora."""
        m = max((x for x in self.dados.get("missoes") or [] if x.get("concluida_em")), key=lambda x: x["concluida_em"], default=None)
        r = {"titulo": (m or {}).get("titulo")}
        if m and voz and self.contrato_voz_ligada():
            q, _, frase = quem_agradece(m)
            wav, r["erro_voz"] = self.narracao_wav([(q, frase)], ligada=True, modelos=narrador.MODELOS_LEVES)
            r["voz_s"] = round(narrador.duracao_wav(wav), 1) if wav else None
        r["ok"] = bool(m) and self.contrato_card(m)
        return r

    def _contrato_voz_preparar(self):
        """Deixa pronta a voz do agradecimento dos contratos aceitos, um por vez, em segundo plano."""
        agora = time.time()
        if os.name != "nt" or agora - getattr(self, "_contrato_voz_em", 0) < 15 or getattr(self, "_contrato_voz_indo", False):
            return
        self._contrato_voz_em = agora
        if not self.contrato_voz_ligada():
            return
        for m in self.dados.get("missoes") or []:
            if m.get("status") != "ativa" or agora - (m.get("aceita_em") or agora) < 20:       # 20 s: desistiu logo, não gasta
                continue
            voz, _, frase = quem_agradece(m)
            falas = [(voz, frase)]
            if self.narracao_guardada(falas) or self.narracao_falhou(falas):
                continue
            self._contrato_voz_indo = True

            def rodar():
                try:
                    self.narracao_wav(falas, ligada=True, modelos=narrador.MODELOS_LEVES)
                finally:
                    self._contrato_voz_indo = False
            threading.Thread(target=rodar, daemon=True).start()
            return

    # ---------------------------------------------------------------- a fila dos cards do meio da tela
    def cards_meio_por(self, cards, wavs=None, tempos=None, ordem=1, minimo=0):
        """Desenha [(tipo, dados)] e põe na fila. O envio ao mod é em cards_meio_cuidar, no mesmo ciclo."""
        nomes = self.card_meio_imagens(cards)
        if not nomes:
            return False
        self.__dict__.setdefault("_meio_fila", []).append({
            "nomes": nomes, "ordem": ordem, "minimos": [minimo] * len(nomes), "wavs": list(wavs) if wavs else [None] * len(nomes),
            "tempos": list(tempos) if isinstance(tempos, (list, tuple)) else [int(tempos or self.HIST_CARD_S)] * len(nomes)})
        return True

    def _meio_livre(self, agora):
        """Os cards enviados antes já saíram da tela?"""
        a = getattr(self, "_meio_atual", None)
        if not a:
            return True
        if agora - a["em"] > 330 + sum(a["tempos"]):             # o jogo fechou, ou a tela de abate ficou aberta demais
            return True
        v = self._narra_na_tela()
        if v is None:                                            # mod antigo, que não avisa
            return agora - a["em"] > sum(a["tempos"]) + 5
        if v != (a["seq"], len(a["tempos"]) - 1):
            return False
        a.setdefault("ultimo_em", agora)
        return agora - a["ultimo_em"] > a["tempos"][-1] + (8 if a["voz"] else 1)       # a voz pode esperar o Earl terminar

    def cards_meio_cuidar(self):
        fila, agora = getattr(self, "_meio_fila", None), time.time()
        if not fila or not self._meio_livre(agora):
            return
        self._meio_fila = []
        fila = sorted(fila, key=lambda x: x["ordem"])
        nomes, wavs, tempos, minimos = ([y for x in fila for y in x[k]] for k in ("nomes", "wavs", "tempos", "minimos"))
        if not self.card_meio_enviar(nomes, tempos):
            return
        voz = any(wavs)
        self._meio_atual = {"seq": self._hcard_seq, "em": agora, "tempos": tempos, "nomes": nomes, "voz": voz}
        if voz:
            self.narracao_tocar(wavs, tempos, card=self._hcard_seq if self.narracao_mod_avisa() else None,
                                 minimos=minimos)

    def card_meio_imagens(self, cards):
        """Os arquivos dos cards em cards\\ (lista de nomes; vazia = não deu). Só no PC com o mod."""
        if os.name != "nt" or not self.cfg.get("pasta_mod") or not cards:
            return []
        try:
            import historia_png
            from cameras import desenhar_card
            feito = {"descoberta": historia_png.desenhar_descoberta, "missao": historia_png.desenhar_missao,
                     "decisao": historia_png.desenhar_decisao, "contrato": desenhar, "camera": desenhar_card}
            pasta = self.caminho("cards")
            os.makedirs(pasta, exist_ok=True)
            nomes = []
            for tipo, dd in cards:
                img = feito[tipo](dd, WEB_DIR)
                fator = min(0.75, self.HIST_CARD_ALT / img.height)     # cabe na tela de 1080p, no meio, com folga
                img = img.resize((round(img.width * fator), round(img.height * fator)), historia_png.Image.LANCZOS)
                self._hcard_n = getattr(self, "_hcard_n", int(time.time())) + 1
                nome = f"historia_{self._hcard_n}.png"
                img.save(os.path.join(pasta, nome))
                nomes.append(nome)
            return nomes
        except Exception as e:
            print("card no meio da tela do jogo:", repr(e))
            return []

    def card_meio_enviar(self, nomes, tempos):
        """Avisa o mod: cards\\historia_pronto.txt = seq, depois arquivo e segundos de cada card, um atrás do outro."""
        try:
            pasta = self.caminho("cards")
            self._hcard_seq = getattr(self, "_hcard_seq", int(time.time()) % 100000) + 1
            partes = [str(self._hcard_seq)]
            for n, s in zip(nomes, tempos):
                partes += [n, str(int(s))]
            tmp = os.path.join(pasta, "historia_pronto.tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write("\t".join(partes))
            os.replace(tmp, os.path.join(pasta, "historia_pronto.txt"))
            em_uso = set(nomes) | {n for x in getattr(self, "_meio_fila", None) or [] for n in x["nomes"]}
            for velho in os.listdir(pasta):
                if velho.startswith("historia_") and velho.endswith(".png") and velho not in em_uso:
                    try:
                        if time.time() - os.path.getmtime(os.path.join(pasta, velho)) > 300:
                            os.remove(os.path.join(pasta, velho))
                    except OSError:
                        pass
            return True
        except Exception as e:
            print("card no meio da tela do jogo:", repr(e))
            return False
