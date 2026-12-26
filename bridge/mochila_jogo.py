"""Painel do app por cima do jogo (26/12): Mochila, Loja, Caminhonete, contratos do Earl e História, em abas.

Usuário (26/12 07h55 e 08h00): "abrir a mochila inteira do app na tela do jogo ... faria todas as alterações por lá sem
precisar ir pro app"; "use outra tecla para a mochila ... com todas as funcionalidades do app".

- Uma segunda janela do app (Edge/Chrome em modo aplicativo, página /?mochila=1), sempre por cima, no meio do jogo. É a
  mesma aba Mochila (com Loja e Caminhonete), então toda função nova dela aparece aqui sozinha. 26/12 09h47 (usuário:
  "Conseguimos fazer o mesmo com a tela de missões do Earl e modo história? Pode ser a mesma tecla e trocamos em abas"):
  as duas entraram na mesma janela. Ela abre na aba em que você parou.
- A tecla mostra; de novo (ou Esc, ou o botão, ou clicar no jogo) esconde e devolve o jogo. A janela fica guardada
  escondida: só a primeira vez demora.
- Com a janela na frente o Windows manda teclado e mouse para ela: nada chega ao jogo. O mod não participa.
- A tecla fecha pelo app e pela página (no_jogo.js), que também cuida do Esc e do botão e pede em /api/mochila_jogo. Só a
  página sabe se você está escrevendo o nome de um setup: ela avisa, e a tecla então é só uma letra.
- Precisa do jogo em Janela sem borda: em tela cheia exclusiva nada aparece por cima.
"""
import os
import threading
import time

import voz_cao

TECLA_PADRAO = "Y"
TITULO = "Painel no jogo"            # título da página em modo jogo: é como a janela é achada
ESPERA_ABRIR_S = 10
FORA_S = 0.3                         # outra janela na frente por esse tempo: a mochila se esconde
TELA_CHEIA = "o painel do app não aparece com o jogo em tela cheia. Nas opções de vídeo do jogo, escolha Janela sem borda"


def lugar(ret):
    """(x, y, largura, altura) da mochila no meio da janela do jogo (esquerda, topo, direita, baixo)."""
    e, t, d, b = ret
    lj, aj = max(1, d - e), max(1, b - t)
    larg, alt = min(lj, max(round(lj * 0.70), 1000)), min(aj, max(round(aj * 0.90), 700))
    return e + (lj - larg) // 2, t + (aj - alt) // 2, larg, alt


class Janelas:
    """O que se pede ao Windows. Ligação própria com a user32: os tipos daqui não mexem nos da voz e das teclas."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        u = self.u = ctypes.WinDLL("user32")
        self.PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        for nome, args, volta in (("GetForegroundWindow", [], wintypes.HWND), ("SetForegroundWindow", [wintypes.HWND], wintypes.BOOL),
                                  ("IsWindow", [wintypes.HWND], wintypes.BOOL), ("ShowWindow", [wintypes.HWND, ctypes.c_int], wintypes.BOOL),
                                  ("GetWindowRect", [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
                                  ("GetWindowTextW", [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
                                  ("GetClassNameW", [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
                                  ("EnumWindows", [self.PROC, wintypes.LPARAM], wintypes.BOOL),
                                  ("PostMessageW", [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], wintypes.BOOL),
                                  ("SetWindowPos", [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT], wintypes.BOOL)):
            f = getattr(u, nome)
            f.argtypes, f.restype = args, volta

    def frente(self):
        return self.u.GetForegroundWindow()

    def existe(self, h):
        return bool(h and self.u.IsWindow(h))

    def achar(self):
        """A janela da mochila, mesmo escondida (serve também a que sobrou de antes de o app reiniciar)."""
        achadas = []

        def ver(h, _):
            t, c = self.ct.create_unicode_buffer(200), self.ct.create_unicode_buffer(60)
            self.u.GetWindowTextW(h, t, 200)
            if TITULO in t.value:
                self.u.GetClassNameW(h, c, 60)
                if c.value.startswith("Chrome_WidgetWin"):
                    achadas.append(h)
            return True
        self.u.EnumWindows(self.PROC(ver), 0)
        return achadas[0] if achadas else None

    def retangulo(self, h):
        r = self.wt.RECT()
        self.u.GetWindowRect(h, self.ct.byref(r))
        return r.left, r.top, r.right, r.bottom

    def tela_cheia(self):
        """Algum programa em tela cheia exclusiva (QUNS_RUNNING_D3D_FULL_SCREEN)?"""
        e = self.ct.c_int(0)
        return self.ct.WinDLL("shell32").SHQueryUserNotificationState(self.ct.byref(e)) == 0 and e.value == 3

    def mostrar(self, h, x, y, larg, alt):
        self.u.ShowWindow(h, 1)                                                  # sai de escondida ou minimizada
        # 26/12 (no jogo): criada em outro monitor, com outra escala, o Windows a aumentava ao mudar de tela (a primeira
        # abertura saía 1,5 vez maior). Repete até ficar do tamanho pedido em duas conferências seguidas
        certas = 0
        for _ in range(12):
            if self.retangulo(h) != (x, y, x + larg, y + alt) or not certas:
                self.u.SetWindowPos(h, self.wt.HWND(-1), x, y, larg, alt, 0x0040)    # sempre por cima
            time.sleep(0.05)
            certas = certas + 1 if self.retangulo(h) == (x, y, x + larg, y + alt) else 0
            if certas == 2:
                break
        self.trazer(h)
        self.u.SetCursorPos(x + larg // 2, y + alt // 2)

    def esconder(self, h):
        self.u.ShowWindow(h, 0)

    def fechar(self, h):
        self.u.PostMessageW(h, 0x0010, 0, 0)

    def trazer(self, h):
        """Põe a janela na frente. O Windows só deixa quem recebeu a última entrada: uma tecla vazia (código 0, que
        não é tecla nenhuma) resolve; se não, minimizar e restaurar também põe na frente."""
        for jeito in (lambda: None, lambda: self.u.keybd_event(0, 0, 0, 0), lambda: (self.u.ShowWindow(h, 6), self.u.ShowWindow(h, 9))):
            jeito()
            self.u.SetForegroundWindow(h)
            for _ in range(5):
                if self.frente() == h:
                    return True
                time.sleep(0.02)
        return False


class Controle:
    """Quando mostrar e quando esconder (testável: jan e abrir vêm de fora)."""

    def __init__(self, jan, abrir, pode, jogo_na_frente, avisar):
        self.jan, self.abrir_pagina, self.pode, self.jogo_na_frente, self.avisar = jan, abrir, pode, jogo_na_frente, avisar
        self.h = self.jogo = None
        self.aberta = self.visto = self.escrevendo = False
        self.antes = True                 # tecla já apertada ao começar não conta
        self.fora = None
        self.pedido = None

    def passo(self, agora, tecla):
        apertou, self.antes = tecla and not self.antes, tecla
        pedido, self.pedido = self.pedido, None
        if not self.aberta:
            if apertou and self.jogo_na_frente() and self.pode():
                self.mostrar()
            return
        if not self.jan.existe(self.h):               # fechou no X
            return self.esconder()
        if pedido == "fechar":
            return self.esconder()
        frente = self.jan.frente()
        if frente == self.h:
            self.visto, self.fora = True, None
            if apertou and not self.escrevendo:
                self.esconder()
            return
        if apertou and frente == self.jogo:           # a janela não pegou a frente: a tecla ainda fecha
            return self.esconder()
        if self.visto:
            self.fora = self.fora or agora
            if agora - self.fora >= FORA_S:           # clicou no jogo ou foi para outra janela
                self.esconder(voltar=False)

    def mostrar(self):
        if self.jan.tela_cheia():
            return self.avisar(TELA_CHEIA)
        self.jogo = self.jan.frente()
        if not self.jan.existe(self.h):
            self.h = self.jan.achar()
        if not self.h:
            self.h = self.abrir_pagina()
        if not self.h:
            return self.avisar("não consegui abrir o painel do app no jogo (ela precisa do Edge ou do Chrome)")
        self.jan.mostrar(self.h, *lugar(self.jan.retangulo(self.jogo)))
        self.aberta, self.visto, self.fora, self.pedido = True, self.jan.frente() == self.h, None, None
        self.escrevendo = False

    def esconder(self, voltar=True):
        self.aberta, self.fora = False, None
        if self.jan.existe(self.h):
            self.jan.esconder(self.h)
        else:
            self.h = None
        if voltar and self.jan.existe(self.jogo):
            self.jan.trazer(self.jogo)


class MochilaJogo:
    def mochila_tecla(self):
        t = self.cfg.get("mochila_tecla", TECLA_PADRAO)
        return t if t in voz_cao.TECLAS else None              # "" = desligada

    def mochila_teclas_info(self):
        return self.tecla_info("mochila_tecla", self.mochila_tecla())

    def cuidar_mochila_jogo(self):
        ligado = bool(voz_cao.tecla_que_vale(self.cfg, "mochila_tecla", self.mochila_tecla())) and os.name == "nt"
        t = getattr(self, "_mj_thread", None)
        if ligado and not (t and t.is_alive()):
            self._mj_thread = threading.Thread(target=self._mj_laco, daemon=True)
            self._mj_thread.start()

    def _mj_laco(self):
        try:
            jan = Janelas()
        except Exception as e:
            print("mochila no jogo:", e)
            time.sleep(60)
            return

        def avisar(t):
            self.aviso_tecla = {"ts": time.time(), "texto": t[0].upper() + t[1:] + "."}
            print("mochila no jogo:", t)
        c = self._mj = Controle(jan, lambda: self._mj_abrir_pagina(jan), self.em_reserva, voz_cao.jogo_na_frente, avisar)
        while True:
            time.sleep(0.02)
            nome = voz_cao.tecla_que_vale(self.cfg, "mochila_tecla", self.mochila_tecla())
            if not nome:
                if c.aberta:
                    c.esconder()
                return
            try:
                c.passo(time.monotonic(), voz_cao.tecla_foi_apertada(voz_cao.TECLAS[nome][0]))
            except Exception as e:
                print("mochila no jogo:", e)
                time.sleep(1)

    def _mj_abrir_pagina(self, jan):
        self.abrir_janela_app("/?mochila=1")
        fim = time.monotonic() + ESPERA_ABRIR_S
        while time.monotonic() < fim:
            h = jan.achar()
            if h:
                return h
            time.sleep(0.05)
        return None

    def mochila_jogo_pedido(self, acao):
        """/api/mochila_jogo: a página pede para fechar, ou avisa que você começou ou parou de escrever."""
        c = getattr(self, "_mj", None)
        if acao not in ("fechar", "escrevendo", "parou") or not c:
            return {"ok": False}
        if acao == "fechar":
            c.pedido = "fechar"
        else:
            c.escrevendo = acao == "escrevendo"
        return {"ok": True}

    def mochila_jogo_sair(self):
        """O app vai fechar: a janela escondida não pode ficar para trás."""
        c = getattr(self, "_mj", None)
        try:
            if c and c.jan.existe(c.h):
                c.jan.fechar(c.h)
        except Exception as e:
            print("mochila no jogo:", e)
