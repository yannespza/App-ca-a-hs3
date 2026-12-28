"""Painel do app dentro do jogo (26/12): Mochila (com Loja e Caminhonete) e Missões (História e contratos do Earl).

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
- 26/12 15h10 (usuário: "Quero que coloque tudo dentro do jogo... sem precisar dar alt Tab ou ficar janela de navegador
  por cima. Como os cards e fichas aparecem"): o painel passou a ser desenhado DENTRO do jogo pelo mod, com fotos da
  página (tela_jogo.py, ControleTela aqui). A janela do Edge fica só de reserva: vale enquanto o jogo não for reaberto
  com o mod novo, ou se o navegador sem janela não ligar. Ela precisa do jogo em Janela sem borda.
- 27/12 23h19 (usuário: "Mapa do app não vai pro jogo, nem mini mapa. Pode tirar em definitivo. No Y mantenha somente
  Mochila e missões do earl com a historia. O resto ficam só no app"): o mapa (tecla M), o mini-mapa e as abas Animais,
  Caçadas e Ajustes saíram do jogo. Não propor de novo. As abas que valem estão em ABAS (e em no_jogo.js).
"""
import os
import threading
import time

import tela_jogo
import voz_cao

TECLA_PADRAO = "Y"
ABAS = ("armario", "loja", "pinturas", "historia", "contratos")      # as que existem no painel (no_jogo.js)
TITULO = "Painel no jogo"            # título da página em modo jogo: é como a janela é achada
ESPERA_ABRIR_S = 10
MESMO_TOQUE_S = 0.4                  # o mesmo toque chega pelo teclado e pela página
FORA_S = 0.3                         # outra janela na frente por esse tempo: a mochila se esconde
TELA_CHEIA = "o painel do app não aparece com o jogo em tela cheia. Nas opções de vídeo do jogo, escolha Janela sem borda"


def lugar(ret):
    """(x, y, largura, altura) no meio da janela do jogo (esquerda, topo, direita, baixo)."""
    e, t, d, b = ret
    lj, aj = max(1, d - e), max(1, b - t)
    larg, alt = min(lj, max(round(lj * 0.70), 1000)), min(aj, max(round(aj * 0.90), 700))
    return e + (lj - larg) // 2, t + (aj - alt) // 2, larg, alt


def pagina_dentro(janela, pagina):
    """A página medida faz sentido dentro da janela? Ela tem que estar toda dentro, ocupar quase toda a largura e a maior
    parte da altura, e sobrar em cima no máximo uma barra de título. Se não, nada é recortado: melhor a barra do Edge à
    vista do que um painel cortado no lugar errado."""
    je, jt, jd, jb = janela
    pe, pt, pd, pb = pagina
    lj, aj, lp, ap = jd - je, jb - jt, pd - pe, pb - pt
    if lp < 50 or ap < 50 or pe < je or pt < jt or pd > jd or pb > jb:
        return False
    return lp >= lj * 0.9 and ap >= aj * 0.6 and pt - jt <= max(140, aj * 0.25) and jb - pb <= max(40, aj * 0.08)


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

        g = self.g = ctypes.WinDLL("gdi32")
        P = ctypes.c_ssize_t
        for f, args, volta in ((u.GetWindowLongPtrW, [wintypes.HWND, ctypes.c_int], P), (u.SetWindowLongPtrW, [wintypes.HWND, ctypes.c_int, P], P),
                               (u.SetLayeredWindowAttributes, [wintypes.HWND, wintypes.DWORD, ctypes.c_ubyte, wintypes.DWORD], wintypes.BOOL),
                               (u.SetWindowRgn, [wintypes.HWND, wintypes.HANDLE, wintypes.BOOL], ctypes.c_int),
                               (u.GetWindowRgn, [wintypes.HWND, wintypes.HANDLE], ctypes.c_int),
                               (u.EnumChildWindows, [wintypes.HWND, self.PROC, wintypes.LPARAM], wintypes.BOOL),
                               (g.CreateRectRgn, [ctypes.c_int] * 4, wintypes.HANDLE), (g.CreateRoundRectRgn, [ctypes.c_int] * 6, wintypes.HANDLE),
                               (g.DeleteObject, [wintypes.HANDLE], wintypes.BOOL)):
            f.argtypes, f.restype = args, volta
        self.recorte = {}                 # janela -> (largura, altura, fx, fy, raio) do recorte em uso

    def frente(self):
        return self.u.GetForegroundWindow()

    def existe(self, h):
        return bool(h and self.u.IsWindow(h))

    def achar(self, *titulos):
        """A janela do painel (ou a de outro título), mesmo escondida (serve também a que sobrou de antes de o app reiniciar)."""
        achadas, titulos = [], titulos or (TITULO,)

        def ver(h, _):
            t, c = self.ct.create_unicode_buffer(200), self.ct.create_unicode_buffer(60)
            self.u.GetWindowTextW(h, t, 200)
            if any(n in t.value for n in titulos):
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

    def _ret(self, h):
        r = self.wt.RECT()
        return (r.left, r.top, r.right, r.bottom) if self.u.GetWindowRect(h, self.ct.byref(r)) else None

    def conteudo(self, h):
        """A parte da janela do Edge/Chrome onde a página é desenhada (sem a barra de título nem as bordas)."""
        achadas = []

        def ver(f, _):
            c = self.ct.create_unicode_buffer(60)
            self.u.GetClassNameW(f, c, 60)
            if c.value == "Chrome_RenderWidgetHostHWND":
                r = self._ret(f)
                if r:
                    achadas.append(((r[2] - r[0]) * (r[3] - r[1]), f))
            return True
        self.u.EnumChildWindows(h, self.PROC(ver), 0)
        return max(achadas)[1] if achadas else None

    def recortar(self, h):
        """Só a página fica à vista: o título e os botões do Edge somem (26/12, lista do usuário, item 6; a faixa da
        barra continua). As contas são em pixels de verdade, valha o que valer a escala do Windows para este programa."""
        f = self.conteudo(h)
        if not f:
            return False
        antes = None
        try:
            self.u.SetThreadDpiAwarenessContext.restype = self.ct.c_void_p
            antes = self.u.SetThreadDpiAwarenessContext(self.ct.c_void_p(-4))      # por monitor, v2
        except Exception:
            pass
        try:
            j, c = self._ret(h), self._ret(f)
            if not j or not c or not pagina_dentro(j, c):
                return False
            e, t = c[0] - j[0], c[1] - j[1]
            rg = self.g.CreateRectRgn(e, t, e + c[2] - c[0], t + c[3] - c[1])
            if not rg:
                return False
            if not self.u.SetWindowRgn(h, rg, True):
                self.g.DeleteObject(rg)
                return False
            return True
        finally:
            if antes:
                self.u.SetThreadDpiAwarenessContext(self.ct.c_void_p(antes))

    def sem_recorte(self, h):
        self.recorte.pop(h, None)
        self.u.SetWindowRgn(h, None, True)

    def tem_recorte(self, h):
        r = self.g.CreateRectRgn(0, 0, 0, 0)
        try:
            return self.u.GetWindowRgn(h, r) > 1
        finally:
            self.g.DeleteObject(r)

    def recortar_painel(self, h, larg, alt):
        """O painel sem a barra de título. O recorte fica guardado com a janela: da segunda vez ela já abre sem a barra."""
        chave = (larg, alt)
        if self.recorte.get(h) == chave and self.tem_recorte(h):
            return
        self.recorte[h] = chave if self.recortar(h) else None

    def mostrar(self, h, x, y, larg, alt):
        if self.recorte.get(h) != (larg, alt):                      # tamanho novo: o recorte de antes não serve
            self.sem_recorte(h)
        self.u.ShowWindow(h, 1)                                                  # sai de escondida ou minimizada
        self.u.SetWindowPos(h, self.wt.HWND(-1), x, y, larg, alt, 0x0040)        # sempre por cima
        self.trazer(h)                                                           # teclado e mouse já são dela
        self.u.SetCursorPos(x + larg // 2, y + alt // 2)
        # 26/12 (no jogo): criada em outro monitor, com outra escala, o Windows a aumentava ao mudar de tela (a primeira
        # abertura saía 1,5 vez maior). Confere e pede de novo até ficar do tamanho certo duas vezes seguidas
        certas = 0
        for _ in range(12):
            time.sleep(0.05)
            if self.retangulo(h) == (x, y, x + larg, y + alt):
                certas += 1
                if certas == 2:
                    break
            else:
                certas = 0
                self.u.SetWindowPos(h, self.wt.HWND(-1), x, y, larg, alt, 0x0040)
        try:
            self.recortar_painel(h, larg, alt)
        except Exception as e:
            print("painel no jogo (barra de título):", e)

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
    """Quando mostrar e quando esconder o painel (testável: jan e abrir vêm de fora). A mesma tecla abre e fecha."""

    def __init__(self, jan, abrir, pode, jogo_na_frente, avisar):
        self.jan, self.abrir_pagina, self.pode, self.jogo_na_frente, self.avisar = jan, abrir, pode, jogo_na_frente, avisar
        self.h = self.jogo = None
        self.aberta = self.visto = self.escrevendo = False
        self.antes = True                 # tecla já apertada ao começar não conta
        self.ultima = -9                  # quando a tecla foi atendida: a página e o app veem o mesmo toque
        self.fora = None
        self.pedido = None
        self.trava = threading.RLock()    # a página responde por outra linha do programa

    def passo(self, agora, tecla):
        with self.trava:
            apertou, self.antes = tecla and not self.antes, tecla
            pedido, self.pedido = self.pedido, None
            if self.aberta:
                return self._com_ela_aberta(agora, apertou, pedido)
            # a página fechou por este mesmo toque antes de o app o ver: não abre de novo
            if apertou and agora - self.ultima >= MESMO_TOQUE_S and self.jogo_na_frente() and self.pode():
                self.ultima = agora
                self.mostrar()

    def _com_ela_aberta(self, agora, apertou, pedido):
        if not self.jan.existe(self.h) or pedido == "fechar":         # fechou no X, ou a página pediu
            return self.esconder()
        frente = self.jan.frente()
        if frente == self.h:
            self.visto, self.fora = True, None
            if apertou and not self.escrevendo:
                self.tecla(agora)
            return
        if apertou and frente == self.jogo:           # a janela não pegou a frente: a tecla ainda fecha
            return self.esconder()
        if self.visto:
            self.fora = self.fora or agora
            if agora - self.fora >= FORA_S:           # clicou no jogo ou foi para outra janela
                self.esconder(voltar=False)

    def tecla(self, agora):
        """A tecla com o painel à vista: fecha. Devolve True se ele está fechado depois dela."""
        with self.trava:
            if self.aberta and agora - self.ultima >= MESMO_TOQUE_S:
                self.ultima = agora
                self.esconder()
            return not self.aberta

    def mostrar(self):
        if self.jan.tela_cheia():
            return self.avisar(TELA_CHEIA)
        self.jogo = self.jan.frente()
        if not self.jan.existe(self.h):
            self.h = self.jan.achar()
        if not self.h:
            self.h = self.abrir_pagina()
        if not self.h:
            return self.avisar("não consegui abrir o painel do app no jogo (ele precisa do Edge ou do Chrome)")
        self.jan.mostrar(self.h, *lugar(self.jan.retangulo(self.jogo)))
        self.aberta, self.visto, self.fora, self.pedido = True, self.jan.frente() == self.h, None, None
        self.escrevendo = False

    def recolher(self):
        """O app reiniciou (atualização): a janela que sobrou é escondida e fechada. Reaproveitada, ela continuava com a
        página da versão anterior (26/12, no jogo: o painel não entendia um pedido novo do app)."""
        h = self.jan.achar()
        if h:
            self.jan.esconder(h)
            self.jan.fechar(h)
        self.h = None

    def esconder(self, voltar=True):
        self.aberta, self.fora = False, None
        if self.jan.existe(self.h):
            self.jan.esconder(self.h)
        else:
            self.h = None
        if voltar and self.jan.existe(self.jogo):
            self.jan.trazer(self.jogo)


class ControleTela(Controle):
    """A mesma tecla, com o painel desenhado DENTRO do jogo (tela_jogo.Tela) no lugar da janela do Edge. O jogo
    continua na frente o tempo todo: não há janela para pegar nem devolver o teclado."""

    def __init__(self, jan, tela, pode, jogo_na_frente, avisar):
        super().__init__(jan, lambda: None, pode, jogo_na_frente, avisar)
        self.tela = tela
        self.recusou = False              # o jogo não mostrou: quem chamou abre a janela de reserva
        tela.fechar_pedido = self._pedir_fechar
        tela.escrevendo = lambda: self.escrevendo

    def _pedir_fechar(self):
        self.pedido = "fechar"

    def _com_ela_aberta(self, agora, apertou, pedido):
        if pedido == "fechar" or not self.jogo_na_frente() or not self.tela.viva():      # botão, clique fora, alt-tab, tela de abate
            return self.esconder()
        if apertou and not self.escrevendo:
            self.tecla(agora)

    def mostrar(self):
        self.jogo = self.jan.frente()
        r = self.tela.abrir(self.jogo)
        if r is None:                      # o jogo recusou agora (menu dele aberto, tela de abate): nada a fazer
            return
        if not r:
            self.recusou = True
            return
        self.aberta, self.visto, self.fora, self.pedido, self.escrevendo = True, True, None, None, False

    def recolher(self):
        self.tela.fechar()

    def esconder(self, voltar=True):
        self.aberta, self.fora = False, None
        self.tela.fechar()


class MochilaJogo:
    def mochila_tecla(self):
        t = self.cfg.get("mochila_tecla", TECLA_PADRAO)
        return t if t in voz_cao.TECLAS else None              # "" = desligada

    def mochila_teclas_info(self):
        return self.tecla_info("mochila_tecla", self.mochila_tecla())

    def _mj_tecla(self):
        """A tecla do painel que vale agora; None se está desligada ou repetida com outra do app."""
        return voz_cao.tecla_que_vale(self.cfg, "mochila_tecla", self.mochila_tecla())

    def _mj_aba(self):
        """A aba em que você parou. Uma que não existe mais no painel (Mapa, Animais, Ajustes... até 27/12) não conta."""
        a = self.cfg.get("painel_aba")
        return a if a in ABAS else None

    def painel_no_jogo_ligado(self):
        """O painel desenhado dentro do jogo (Ajustes). Com anti-trapaça no jogo, nada disso liga."""
        return bool(self.cfg.get("painel_no_jogo", True)) and not self.protecao_ativa()

    def cuidar_mochila_jogo(self):
        ligado = self._mj_tecla() and os.name == "nt"
        t = getattr(self, "_mj_linha", None)
        if ligado and not (t and t.is_alive()):
            self._mj_linha = threading.Thread(target=self._mj_laco, daemon=True)
            self._mj_linha.start()

    def _mj_tela(self, avisar):
        """O desenhista do painel dentro do jogo: um só enquanto o app vive (o navegador sem janela fica ligado)."""
        t = getattr(self, "_tela", None)
        if not t:
            local = os.environ.get("LOCALAPPDATA") or os.path.dirname(os.path.abspath(__file__))
            t = self._tela = tela_jogo.Tela(f"http://127.0.0.1:{self.cfg['porta']}", lambda: self.caminho("cards"), avisar,
                                            os.path.join(local, "HS3Companion", "perfil_tela"))
            t.aba_guardada = self._mj_aba
            # o perfil das versões 0.1.564 a 0.1.566: o Edge tinha entrado sozinho na conta da Microsoft nele
            threading.Thread(target=tela_jogo.fechar_sobra, args=(os.path.join(local, "HS3Companion", "perfil_jogo"),), daemon=True).start()
        return t

    def _mj_laco(self):
        try:
            jan = Janelas()
        except Exception as e:
            print("painel no jogo:", e)
            time.sleep(60)
            return

        def avisar(t):
            self.aviso_tecla = {"ts": time.time(), "texto": t[0].upper() + t[1:] + "."}
            print("painel no jogo:", t)
        tela = self._mj_tela(avisar)
        ce = Controle(jan, lambda: self._mj_abrir_pagina(jan), self.em_reserva, voz_cao.jogo_na_frente, avisar)      # janela do Edge (reserva)
        ct = ControleTela(jan, tela, self.em_reserva, voz_cao.jogo_na_frente, avisar)                                # dentro do jogo
        c = self._mj = ce
        self._mj_edge = ce
        ce.recolher()
        ct.recolher()
        vez, avisou = 0, False
        while True:
            time.sleep(0.02)
            painel, no_jogo = self._mj_tecla(), self.painel_no_jogo_ligado()
            if not painel:
                for x in (ce, ct):
                    if x.aberta:
                        x.esconder()
                return
            try:
                agora, vez = time.monotonic(), vez + 1
                if not ce.aberta and not ct.aberta:        # fechado: escolhe por onde o próximo abre
                    novo = ct if no_jogo and tela.disponivel() else ce
                    if novo is not c:
                        novo.antes = c.antes               # tecla que já estava apertada não vale de novo
                        c = self._mj = novo
                c.passo(agora, voz_cao.tecla_foi_apertada(voz_cao.TECLAS[painel][0]))
                if c is ct and ct.recusou:              # por dentro do jogo não deu (navegador sem janela): abre já pela janela
                    ct.recusou, ce.antes = False, ct.antes
                    c = self._mj = ce
                    ce.mostrar()
                if c is ce and ce.aberta and no_jogo and not avisou and not tela.falhou and not tela.mod_vivo():
                    avisou = True                       # o jogo aberto ainda está com o mod de antes da atualização
                    avisar("para o painel abrir dentro do jogo, feche e abra o jogo uma vez (por enquanto ele abre numa janela por cima)")
                if vez % 12 == 5:                       # 4 vezes por segundo: o navegador sem janela
                    tela.poupar(no_jogo and tela.mod_vivo())
                    if no_jogo and self.em_reserva() and tela.disponivel() and not tela.pronta():
                        tela.aquecer()
            except Exception as e:
                print("painel no jogo:", repr(e))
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

    def mochila_jogo_pedido(self, acao=None, nome=None):
        """/api/mochila_jogo: a página pede para fechar, repassa a tecla, diz em que aba está, ou avisa que você começou
        ou parou de escrever. "fechou" diz se o painel está fechado depois do pedido."""
        c = getattr(self, "_mj", None)
        if not c or acao not in ("fechar", "tecla", "aba", "escrevendo", "parou"):
            return {"ok": False}
        if acao == "fechar":
            c.pedido = acao
        elif acao == "tecla":
            return {"ok": True, "fechou": c.tecla(time.monotonic())}
        elif acao == "aba":
            # a aba em que você parou fica com o app (o navegador sem janela é visitante: não guarda nada)
            if nome in ABAS and nome != self.cfg.get("painel_aba"):
                self.cfg["painel_aba"] = nome
                self.salvar_cfg_protecao()                # grava o config.json
        else:
            c.escrevendo = acao == "escrevendo"
        return {"ok": True}

    def mochila_jogo_sair(self):
        """O app vai fechar: nada fica para trás (janela escondida, painel no jogo, navegador sem janela)."""
        c, t = getattr(self, "_mj_edge", None), getattr(self, "_tela", None)
        try:
            if c and c.jan.existe(c.h):
                c.jan.fechar(c.h)
            if t:
                t.desligar()
        except Exception as e:
            print("painel no jogo:", e)
