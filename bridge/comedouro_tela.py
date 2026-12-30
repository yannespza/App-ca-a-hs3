"""Escolher o comedouro na tela do jogo (30/12).

Dono (30/12 10h13): "leve a tela de seleção ao jogo apertando F3. Após escolher o modelo, um botão COLOCAR. Tela no jogo
como missões e escolha de munição".

- F3: o app desenha os cartões dos modelos (foto, nome e bichos) e pede ao mod para mostrar, pelo mesmo caminho da lista de
  munição (Scripts\\municao_tela.lua, pedido "modelos"). O mouse fica solto e o jogo não recebe nada enquanto ela está aberta.
- Clicar num cartão marca; COLOCAR cobra e monta 10 m à frente (comedouros.py). Já vem marcado o último escolhido.
- Fecha sem montar: clique fora, botão direito, F3 de novo, Esc ou tecla de janela do jogo, sair do jogo, ou PARADA_S sem clicar.
"""
import os
import threading
import time

import voz_cao
from municao_tela import (BORDA, CINZA, CREME, MOTIVOS, OURO, RESPOSTA_S, VK_DIR, VK_ESQ, VK_JANELAS, Teclas, _botoes_trocados)

VK_F3 = 0x72
PARADA_S, VIVO_S = 60, 5
COLUNAS, FOTO, TEXTO, VAO, MARGEM = 3, (546, 364), 168, 30, 48         # na medida do HUD do jogo (tela 4K = 3840 x 2160)
TOPO, PE = 160, 170
BOTAO = (420, 104)
FUNDO, CARTAO, VERMELHO = (15, 21, 12), (32, 40, 25), (235, 150, 120, 255)


def areas(n):
    """(largura, altura, cartões, botão), com cada lugar em (x, y, largura, altura)."""
    c_l, c_a = FOTO[0], FOTO[1] + TEXTO
    linhas = -(-n // COLUNAS)
    larg = 2 * MARGEM + COLUNAS * c_l + (COLUNAS - 1) * VAO
    alt = TOPO + linhas * c_a + (linhas - 1) * VAO + PE
    cart = [(MARGEM + (i % COLUNAS) * (c_l + VAO), TOPO + (i // COLUNAS) * (c_a + VAO), c_l, c_a) for i in range(n)]
    return larg, alt, cart, (larg - MARGEM - BOTAO[0], alt - (PE + BOTAO[1]) // 2, *BOTAO)


def quebrar(d, texto, f, larg, linhas=2):
    """O texto em até `linhas` linhas."""
    out, atual = [], ""
    for p in texto.split():
        t = (atual + " " + p).strip()
        if atual and d.textlength(t, font=f) > larg:
            out.append(atual)
            atual = p
        else:
            atual = t
    return (out + [atual])[:linhas]


def desenhar(modelos, preco, quantos, maximo, impede, pasta_web):
    """(tela, cartão aceso, cartão marcado, botão aceso). modelos = [(chave, título, bichos)]; impede = motivo de não poder montar."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    def f(nome, px):
        return ImageFont.truetype(os.path.join(pasta_web, "fontes", nome + "-normal.ttf"), px)

    f_tit, f_nome, f_sub, f_bot = f("oswald-latin-700", 53), f("oswald-latin-500", 42), f("barlow-latin-500", 31), f("oswald-latin-700", 50)
    larg, alt, cart, bot = areas(len(modelos))
    im = Image.new("RGB", (larg, alt), FUNDO)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((0, 0, larg - 1, alt - 1), outline=BORDA, width=4)
    d.text((MARGEM, 24), "COMEDOURO", font=f_sub, fill=OURO)
    d.text((MARGEM, 60), "Escolha o modelo", font=f_tit, fill=CREME)
    t = f"${preco}  ·  {quantos} de {maximo} nesta reserva"
    d.text((larg - MARGEM - d.textlength(t, font=f_nome), 72), t, font=f_nome, fill=OURO)
    for (x, y, l, a), (chave, titulo, quem) in zip(cart, modelos):
        d.rectangle((x, y, x + l - 1, y + a - 1), fill=CARTAO)
        try:
            with Image.open(os.path.join(pasta_web, "img", f"comedouro_{chave}.jpg")) as foto:
                im.paste(ImageOps.fit(foto.convert("RGB"), FOTO, Image.LANCZOS), (x, y))
        except OSError:
            pass
        d.text((x + 20, y + FOTO[1] + 8), titulo, font=f_nome, fill=CREME)
        for i, linha in enumerate(quebrar(d, quem, f_sub, l - 40)):
            d.text((x + 20, y + FOTO[1] + 70 + i * 40), linha, font=f_sub, fill=CINZA)
    x, y, l, a = bot
    linhas = [impede] if impede else ["Montado 10 m à sua frente. Atrai animais da região, sem som; a isca dura 3 dias do jogo.", "Clique fora ou aperte F3 para fechar."]
    for i, linha in enumerate(linhas):
        d.text((MARGEM, y + (6 if len(linhas) > 1 else 30) + i * 46), linha, font=f_sub, fill=VERMELHO if impede else CINZA)
    d.rounded_rectangle((x, y, x + l - 1, y + a - 1), radius=14, fill=(70, 74, 62, 255) if impede else (74, 122, 52, 255), outline=BORDA, width=3)
    d.text((x + (l - d.textlength("COLOCAR", font=f_bot)) / 2, y + 12), "COLOCAR", font=f_bot, fill=(150, 150, 140, 255) if impede else CREME)

    def moldura(tam, raio, cor, borda, grossa):
        m = Image.new("RGBA", tam, (0, 0, 0, 0))
        ImageDraw.Draw(m).rounded_rectangle((0, 0, tam[0] - 1, tam[1] - 1), radius=raio, fill=cor, outline=borda, width=grossa)
        return m
    c = cart[0][2:]
    marca = moldura(c, 0, (0, 0, 0, 0), OURO, 10)
    dm = ImageDraw.Draw(marca)
    lt = dm.textlength("ESCOLHIDO", font=f_sub)
    dm.rectangle((c[0] - lt - 40, 0, c[0] - 1, 54), fill=OURO)
    dm.text((c[0] - lt - 20, 8), "ESCOLHIDO", font=f_sub, fill=(30, 26, 14, 255))
    return im, moldura(c, 0, (240, 217, 160, 34), (240, 217, 160, 150), 4), marca, moldura(BOTAO, 14, (255, 255, 255, 46), CREME, 5)


class ComedouroTela:
    def cuidar_comedouro_tela(self):
        t = getattr(self, "_comt_thread", None)
        if os.name == "nt" and self.comedouro_ligado() and not (t and t.is_alive()):
            self._comt_thread = threading.Thread(target=self._comt_laco, daemon=True)
            self._comt_thread.start()

    def comedouro_tela_viva(self):
        """O app está de olho na F3? (senão vale o aviso do mod, que demora mais a chegar)"""
        t = getattr(self, "_comt_thread", None)
        return bool(t and t.is_alive())

    def _comt_laco(self):
        solta = False
        while self.comedouro_ligado():
            time.sleep(0.02)
            try:
                ap = voz_cao.tecla_foi_apertada(VK_F3)
                if ap and solta and self.em_reserva() and voz_cao.jogo_na_frente():
                    self.comedouro_escolher()
                    ap = True                       # a F3 que fechou só vale de novo depois de solta
                solta = not ap
            except Exception as e:
                print("comedouro na tela:", e)
                time.sleep(1)

    def comedouro_escolher(self):
        """Mostra a tela e espera a escolha. Devolve o modelo montado ou None."""
        r = self._comt_abrir()
        if not r["ok"]:
            self._com_diz(r["erro"], erro=True)
            return None
        n = self._comt_esperar(r["seq"])
        if n is None:
            return None
        modelo = list(self.MODELOS)[n]
        with self.lock:
            r = self.acao_comedouro({"acao": "montar", "modelo": modelo})
        if not r["ok"]:
            self._com_diz(r["erro"], erro=True)
            return None
        return modelo

    def _comt_abrir(self):
        from caminhos import WEB_DIR
        chaves = list(self.MODELOS)
        impede = self.comedouro_impede()
        seq = self._munt_seq = max(getattr(self, "_munt_seq", 0) + 1, int(time.time()))
        tela = f"com_tela_{seq % 2}.jpg"             # dois nomes que se alternam: o mod pode ainda estar com o anterior aberto
        imgs = desenhar([(k, *self.MODELOS[k][2:]) for k in chaves], self.PRECO_COMEDOURO, len(self.comedouros()), self.MAX_COMEDOUROS, impede, WEB_DIR)
        os.makedirs(self.caminho("cards"), exist_ok=True)
        imgs[0].save(self.caminho(os.path.join("cards", tela)), quality=90)
        figs = ("com_acesa.png", "com_marca.png", "com_botao.png")
        for nome, im in zip(figs, imgs[1:]):
            im.save(self.caminho(os.path.join("cards", nome)), compress_level=1)
        larg, alt, cart, bot = areas(len(chaves))

        def ret(r):
            return ",".join(str(int(v)) for v in r)
        if not self._munt_mandar("modelos", seq, tela, larg, alt, chaves.index(self.comedouro_modelo()) + 1, ";".join(map(ret, cart)),
                                 "-" if impede else ret(bot), *figs):
            return {"ok": False, "erro": "O jogo não respondeu."}
        fim = time.monotonic() + RESPOSTA_S
        while time.monotonic() < fim:
            e = self._munt_estado(seq)
            if e == "aberta":
                return {"ok": True, "seq": seq}
            if e:
                m = MOTIVOS.get(e.partition(" ")[2], "não consegui mostrar a tela").replace("a lista", "a tela")
                return {"ok": False, "erro": m[0].upper() + m[1:] + "."}
            time.sleep(0.02)
        self._munt_mandar("fechar", seq)
        return {"ok": False, "erro": "O jogo não respondeu. Se acabou de atualizar o app, feche e abra o jogo uma vez."}

    def _comt_esperar(self, seq):
        """Repassa os cliques ao mod até a tela fechar. Devolve o número do modelo (0, 1, ...) se foi COLOCAR."""
        k = Teclas()
        clicou = vivo = time.monotonic()
        while True:
            time.sleep(0.02)
            e = self._munt_estado(seq)
            if e == "fechada":
                p = self._munt_campos()
                return int(p[3]) - 1 if len(p) > 3 and p[2] == "colocar" else None
            agora, foi = time.monotonic(), voz_cao.tecla_foi_apertada
            esq, dir_ = (VK_DIR, VK_ESQ) if _botoes_trocados() else (VK_ESQ, VK_DIR)
            ac = k.aberto(foi(VK_F3), foi(esq), foi(dir_), any([foi(v) for v in VK_JANELAS]))
            if ac == "clique":
                clicou = vivo = agora
                self._munt_mandar("clique", seq)
            elif ac or agora - clicou > PARADA_S or not self.em_reserva() or not voz_cao.jogo_na_frente():
                self._munt_mandar("fechar", seq)
                return None
            elif agora - vivo > VIVO_S:
                vivo = agora
                self._munt_mandar("vivo", seq)
