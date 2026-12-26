"""Painel do app por cima do jogo (26/12): Mapa, Mochila, Loja, Caminhonete, contratos do Earl e História, em abas.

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
- 26/12 09h50 (usuário: "substituir o mapa do jogo pelo mapa do app com todas as funcionalidades. Apertando a tecla M
  mesmo"): a tecla do mapa abre a mesma janela na aba Mapa, quase do tamanho do jogo. O M também abre o mapa do jogo, então
  o app pega a tecla para si (RegisterHotKey) só enquanto o jogo está na frente, você está na reserva e o mouse está preso
  no jogo. Com um menu do jogo aberto (ou o mapa dele), na Sede e na tela inicial, o M continua sendo do jogo. O botão
  "Mapa do jogo" abre o original.
- Precisa do jogo em Janela sem borda: em tela cheia exclusiva nada aparece por cima.
- 26/12 11h26 (usuário, lista de 26/12: "Faça tudo e use telas que temos com as abas. Assim não precisa de teclas novas"):
  o painel ganhou as 5 abas do app e os Ajustes; a janela é recortada no tamanho da página (no jogo, isso tirou o
  título e os botões do Edge, mas a faixa da barra continua); e um mini-mapa fica no alto do jogo enquanto você anda
  (classe Mini): outra janela do app (/?mini=1), pequena, que não pega mouse nem teclado, com a barra de título para
  cima da borda da tela. Liga e desliga em Ajustes; nenhuma tecla.
"""
import os
import threading
import time

import voz_cao

TECLA_PADRAO, TECLA_MAPA = "Y", "M"
TITULO = "Painel no jogo"            # título da página em modo jogo: é como a janela é achada
ESPERA_ABRIR_S = 10
MESMO_TOQUE_S = 0.4                  # o mesmo toque chega pelo teclado e pela página
FORA_S = 0.3                         # outra janela na frente por esse tempo: a mochila se esconde
MINI_TITULO = "Mini-mapa HS3"         # título da página /?mini=1
MINI_TAM = {"p": 0.17, "m": 0.22, "g": 0.28}       # lado do mini-mapa, em fração da altura do jogo
MINI_CANTOS = ("sd", "se")                         # no alto, à direita ou à esquerda (embaixo a barra do Edge ficaria à vista)
MINI_ESPERA_S = 0.4                  # o jogo tem que ficar esse tempo "andando" para o mini-mapa aparecer
TELA_CHEIA = "o painel do app não aparece com o jogo em tela cheia. Nas opções de vídeo do jogo, escolha Janela sem borda"


def lugar(ret, aba="painel"):
    """(x, y, largura, altura) no meio da janela do jogo (esquerda, topo, direita, baixo). O mapa ocupa quase tudo."""
    e, t, d, b = ret
    lj, aj = max(1, d - e), max(1, b - t)
    pl, pa = (0.96, 0.95) if aba == "mapa" else (0.70, 0.90)
    larg, alt = min(lj, max(round(lj * pl), 1000)), min(aj, max(round(aj * pa), 700))
    return e + (lj - larg) // 2, t + (aj - alt) // 2, larg, alt


def lugar_mini(ret, canto="sd", tam="m"):
    """(x, y, lado) do mini-mapa: encostado no alto da janela do jogo, com uma margem do lado."""
    e, t, d, b = ret
    lj, aj = max(1, d - e), max(1, b - t)
    lado = min(lj, aj, max(160, round(aj * MINI_TAM.get(tam, MINI_TAM["m"]))))
    mx = round(lj * 0.012)
    return (e + mx if canto == "se" else d - lado - mx), t, lado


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

        u.RegisterHotKey.argtypes, u.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT], [wintypes.HWND, ctypes.c_int]
        u.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        self.presa = None                 # a tecla que está presa agora (só a linha do laço mexe nisto)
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
        self.mini_medida = {}             # janela do mini-mapa -> (lado, dx, dy, largura, altura, largura da página)

    def prender(self, vk):
        """Pega a tecla para o app: enquanto presa, ela não chega ao jogo nem a outro programa. None solta. Vale também
        com Shift, Ctrl e Alt apertados (correr, agachar e olhar em volta)."""
        if vk == self.presa:
            return
        if self.presa is not None:
            for m in range(8):
                self.u.UnregisterHotKey(None, 0x3A0 + m)
        self.presa = vk
        if vk is not None and not self.u.RegisterHotKey(None, 0x3A0, 0x4000, vk):       # 0x4000: segurar não repete
            print("mapa no jogo: outro programa já usa essa tecla; o mapa do jogo abre junto")
        if vk is not None:
            for m in range(1, 8):
                self.u.RegisterHotKey(None, 0x3A0 + m, 0x4000 | m, vk)

    def presa_apertada(self):
        """Chegou um toque da tecla presa desde a última consulta?"""
        msg, veio = self.wt.MSG(), False
        while self.u.PeekMessageW(self.ct.byref(msg), None, 0x0312, 0x0312, 1):
            veio = True
        return veio

    def mouse_solto(self):
        """O ponteiro do mouse está à vista: o jogo tem um menu, o mapa ou outra tela aberta."""
        class Info(self.ct.Structure):
            _fields_ = [("tam", self.wt.DWORD), ("flags", self.wt.DWORD), ("cursor", self.wt.HANDLE), ("pos", self.wt.POINT)]
        i = Info(self.ct.sizeof(Info), 0, None, self.wt.POINT())
        return bool(self.u.GetCursorInfo(self.ct.byref(i)) and i.flags & 1 and i.cursor)

    def apertar(self, vk):
        cod = self.u.MapVirtualKeyW(vk, 0)
        self.u.keybd_event(vk, cod, 0, 0)
        time.sleep(0.06)
        self.u.keybd_event(vk, cod, 2, 0)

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

    def medir(self, h):
        """(dx, dy, largura, altura) da página dentro da janela, nas medidas de quem chama; None se não achar."""
        f = self.conteudo(h)
        j, c = self._ret(h), f and self._ret(f)
        if not j or not c or not pagina_dentro(j, c):
            return None
        return c[0] - j[0], c[1] - j[1], c[2] - c[0], c[3] - c[1]

    def recortar(self, h, fx=1.0, fy=1.0, canto=0.0):
        """Só a página fica à vista: a barra de título e as bordas do Edge somem (26/12, lista do usuário, item 6). fx e
        fy: a fração da página, a partir do canto de cima, que fica (o mini-mapa pode ser menor que a menor janela que o
        Edge aceita); canto: o arredondado, em fração do lado. As contas são em pixels de verdade, valha o que valer a
        escala do Windows para este programa."""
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
            larg, alt = round((c[2] - c[0]) * min(1.0, fx)), round((c[3] - c[1]) * min(1.0, fy))
            r = round(min(larg, alt) * canto)
            rg = self.g.CreateRoundRectRgn(e, t, e + larg + 1, t + alt + 1, 2 * r, 2 * r) if r else self.g.CreateRectRgn(e, t, e + larg, t + alt)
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
        chave = (larg, alt, 1.0, 1.0, 0)
        if self.recorte.get(h) == chave and self.tem_recorte(h):
            return
        self.recorte[h] = chave if self.recortar(h) else None

    def mostrar(self, h, x, y, larg, alt):
        if self.recorte.get(h) != (larg, alt, 1.0, 1.0, 0):                      # tamanho novo: o recorte de antes não serve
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

    # ---- mini-mapa: uma janela que não pega mouse nem teclado
    def vidro(self, h, alfa=238):
        """Esconde a janela e a deixa "de vidro": os cliques passam para o jogo, ela nunca fica com o teclado e não
        aparece na barra de tarefas. Devolve se o Windows aceitou."""
        self.u.ShowWindow(h, 0)
        quer = 0x80000 | 0x20 | 0x08000000 | 0x80          # em camadas, transparente ao mouse, nunca ativa, sem botão na barra
        self.u.SetWindowLongPtrW(h, -20, self.u.GetWindowLongPtrW(h, -20) | quer)
        self.u.SetLayeredWindowAttributes(h, 0, alfa, 2)
        self.u.SetWindowPos(h, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)     # o estilo novo passa a valer
        return self.e_vidro(h)

    def e_vidro(self, h):
        return self.u.GetWindowLongPtrW(h, -20) & 0x08000020 == 0x08000020

    def mostrar_mini(self, h, x, y, lado, direita=True):
        """Põe o mini-mapa no lugar sem tirar o teclado do jogo: a página fica com lado x lado e o canto de cima em
        (x, y). A barra de título do Edge fica para cima da borda da tela: recortar a janela não some com ela (26/12, no
        jogo: a barra continuava à vista). Devolve False se não deu para medir a página."""
        sem_foco, em_cima = 0x0010, self.wt.HWND(-1)
        g = self.mini_medida.get(h)
        if not g or g[0] != lado:
            self.sem_recorte(h)                                                  # o que uma versão anterior tenha deixado
            # ainda escondida. A janela cresce o que a barra e as bordas comem, para a página ficar quadrada. Recém-criada
            # em outro monitor, o Windows muda o tamanho dela ao trocar de tela (26/12, no jogo: o mini-mapa saiu pela
            # metade): mede a janela e a página juntas e pede de novo até a página ficar do tamanho certo
            larg, alt = lado, lado
            for _ in range(4):
                self.u.SetWindowPos(h, em_cima, x, y, larg, alt, sem_foco)
                m, j = self._medir_parada(h), self._ret(h)
                if not m or not j:
                    return False
                if abs(m[2] - lado) <= 2 and abs(m[3] - lado) <= 2:
                    break
                larg, alt = lado + (j[2] - j[0] - m[2]), lado + (j[3] - j[1] - m[3])
            g = self.mini_medida[h] = (lado, m[0], m[1], j[2] - j[0], j[3] - j[1], m[2])
        _, dx, dy, larg, alt, pagina = g
        if direita and pagina > lado:                                            # o Edge não deixou tão pequena: encosta na margem da direita
            x += lado - pagina
        self.u.SetWindowPos(h, em_cima, x - dx, y - dy, larg, alt, sem_foco)
        self.u.ShowWindow(h, 4)                                                  # mostra sem ativar
        return True

    def _medir_parada(self, h):
        """A medida da página depois que a janela parou de mudar de tamanho (mudar de monitor muda a escala)."""
        antes = None
        for _ in range(12):
            time.sleep(0.05)
            r = self._ret(h)
            if r and r == antes:
                m = self.medir(h)
                if m:
                    return m
            antes = r
        return None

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
    """Quando mostrar e quando esconder (testável: jan e abrir vêm de fora). Duas teclas, a mesma janela: "painel"
    (Mochila, contratos, História) e "mapa". A tecla da aba que está à vista fecha; a da outra troca de aba."""

    def __init__(self, jan, abrir, pode, jogo_na_frente, avisar):
        self.jan, self.abrir_pagina, self.pode, self.jogo_na_frente, self.avisar = jan, abrir, pode, jogo_na_frente, avisar
        self.h = self.jogo = None
        self.aberta = self.visto = self.escrevendo = False
        self.aba = "painel"
        self.antes = {"painel": True, "mapa": True}     # tecla já apertada ao começar não conta
        self.ultima = {}                  # quando cada tecla foi atendida: a página e o app veem o mesmo toque
        self.fora = None
        self.pedido = None
        self.solta_ate = 0                # até quando a tecla do mapa é do jogo
        self.abrir_mapa_jogo = None
        self.trava = threading.RLock()    # a página responde por outra linha do programa

    def passo(self, agora, tecla, mapa=False, vk_mapa_jogo=None, mapa_vale=True):
        """mapa_vale: a tecla do mapa é do app neste instante. O que conta é a hora em que ela desceu: no toque que fecha o
        mapa do jogo ela ainda era do jogo (26/12, no jogo: o do app abria em seguida)."""
        with self.trava:
            self._passo(agora, tecla, mapa, vk_mapa_jogo, mapa_vale)

    def _passo(self, agora, tecla, mapa, vk_mapa_jogo, mapa_vale):
        apertou = [q for q, t in (("painel", tecla), ("mapa", mapa)) if t and not self.antes[q]]
        self.antes = {"painel": tecla, "mapa": mapa}
        pedido, self.pedido = self.pedido, None
        if self.abrir_mapa_jogo and agora >= self.abrir_mapa_jogo:
            self.abrir_mapa_jogo = None
            if vk_mapa_jogo and self.jogo_na_frente():
                self.jan.apertar(vk_mapa_jogo)
            return
        if "mapa" in apertou and (agora < self.solta_ate or not (mapa_vale or self.aberta)):
            apertou.remove("mapa")
        if not self.aberta:
            # a página fechou por este mesmo toque antes de o app o ver: não abre de novo
            apertou = [q for q in apertou if agora - self.ultima.get(q, -9) >= MESMO_TOQUE_S]
            if apertou and self.jogo_na_frente() and self.pode():
                self.ultima[apertou[0]] = agora
                self.mostrar(apertou[0])
            return
        if not self.jan.existe(self.h):               # fechou no X
            return self.esconder()
        if pedido == "fechar":
            return self.esconder()
        if pedido == "mapa_jogo":
            self.esconder()
            self.abrir_mapa_jogo, self.solta_ate = agora + 0.3, agora + 1.2
            return
        frente = self.jan.frente()
        if frente == self.h:
            self.visto, self.fora = True, None
            if apertou and not self.escrevendo:
                self.tecla(apertou[0], agora)
            return
        if apertou and frente == self.jogo:           # a janela não pegou a frente: a tecla ainda fecha
            return self.esconder()
        if self.visto:
            self.fora = self.fora or agora
            if agora - self.fora >= FORA_S:           # clicou no jogo ou foi para outra janela
                self.esconder(voltar=False)

    def tecla(self, qual, agora):
        """Uma das duas teclas, com a janela na frente. Devolve à página o que ela deve mostrar."""
        with self.trava:
            if not self.aberta:
                return {"fechou": True}
            if agora - self.ultima.get(qual, -9) < MESMO_TOQUE_S:
                return {"aba": self.aba}
            self.ultima[qual] = agora
            if qual == self.aba:
                self.esconder()
                return {"fechou": True}
            self.aba = qual
            return {"aba": qual}

    def mostrar(self, aba="painel"):
        if self.jan.tela_cheia():
            return self.avisar(TELA_CHEIA)
        self.jogo, self.aba = self.jan.frente(), aba
        if not self.jan.existe(self.h):
            self.h = self.jan.achar()
        if not self.h:
            self.h = self.abrir_pagina()
        if not self.h:
            self.solta_ate = time.monotonic() + 60    # sem a janela, o M volta a ser do jogo
            return self.avisar("não consegui abrir o painel do app no jogo (ele precisa do Edge ou do Chrome)")
        self.jan.mostrar(self.h, *lugar(self.jan.retangulo(self.jogo), aba))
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


class Mini:
    """O mini-mapa no canto do jogo (testável: jan e abrir vêm de fora). Aparece enquanto você anda na reserva; some com
    o painel aberto, com um menu ou o mapa do jogo na tela e com outra janela na frente."""

    def __init__(self, jan, abrir, avisar):
        self.jan, self.abrir_pagina, self.avisar = jan, abrir, avisar
        self.h = None
        self.visivel = False
        self.onde = None                  # (x, y, lado) em que está
        self.quer_desde = None
        self.pedida_em = None             # quando a janela foi pedida ao Edge
        self.tentar_em = 0
        self.falhas = 0
        self.desistiu = False

    def passo(self, agora, quer, jogo=None, canto="sd", tam="m"):
        if self.desistiu:
            return
        if self.pedida_em is not None:                 # a janela está nascendo: assim que aparece é escondida
            return self._nasceu(agora, jogo)
        if not quer:
            self.quer_desde = None
            return self.esconder()
        if self.quer_desde is None:
            self.quer_desde = agora
        if agora - self.quer_desde < MINI_ESPERA_S:
            return
        if not self.jan.existe(self.h):
            self.h, self.visivel, self.onde = self.jan.achar(MINI_TITULO), False, None
            if self.h and not self.jan.vidro(self.h):
                return self._desistir("o Windows não deixou a janela do mini-mapa sem mouse")
        if not self.h:
            if agora < self.tentar_em:
                return
            if not self.abrir_pagina():
                return self._desistir("o mini-mapa precisa do Edge ou do Chrome")
            self.pedida_em, self.jogo = agora, jogo
            return
        alvo = lugar_mini(self.jan.retangulo(jogo), canto, tam) if jogo else self.onde
        if not alvo or (self.visivel and alvo == self.onde):
            return
        if not self.jan.e_vidro(self.h) and not self.jan.vidro(self.h):
            return self._desistir("o Windows não deixou a janela do mini-mapa sem mouse")
        if not self.jan.mostrar_mini(self.h, *alvo, direita=canto != "se"):   # sem medir a página não dá para esconder a barra: melhor não mostrar
            self.jan.esconder(self.h)
            self.falhas += 1
            self.quer_desde = agora + 5 * self.falhas
            if self.falhas >= 4:
                self._desistir("não consegui ajustar a janela do mini-mapa")
            return
        self.visivel, self.onde, self.falhas = True, alvo, 0

    def _nasceu(self, agora, jogo):
        h = self.jan.achar(MINI_TITULO, "mini=1")
        if not h:
            if agora - self.pedida_em > ESPERA_ABRIR_S:
                self.pedida_em, self.falhas = None, self.falhas + 1
                self.tentar_em = agora + 60 * self.falhas
                if self.falhas >= 3:
                    self._desistir("a janela do mini-mapa não abriu")
            return
        self.pedida_em, self.h, self.visivel, self.onde = None, h, False, None
        try:
            ok = self.jan.vidro(h)
        except Exception as e:
            print("mini-mapa:", repr(e))
            ok = False
        jogo = jogo or getattr(self, "jogo", None)
        if self.jan.existe(jogo) and self.jan.frente() != jogo:       # ao nascer ela pegou o teclado: devolve ao jogo
            self.jan.trazer(jogo)
        if not ok:
            return self._desistir("o Windows não deixou a janela do mini-mapa sem mouse")
        self.quer_desde = agora + 1.5                  # a página ainda está carregando

    def _desistir(self, motivo):
        self.desistiu = True
        self.fechar()
        self.avisar("mini-mapa desligado até abrir o app de novo: " + motivo)

    def esconder(self):
        if self.visivel and self.jan.existe(self.h):
            self.jan.esconder(self.h)
        self.visivel = False

    def recolher(self):
        """O app reiniciou: a janela que sobrou é fechada (a página dela é a da versão anterior)."""
        h = self.jan.achar(MINI_TITULO)
        if h:
            self.jan.esconder(h)
            self.jan.fechar(h)
        self.h = None

    def fechar(self):
        if self.jan.existe(self.h):
            self.jan.fechar(self.h)
        self.h, self.visivel = None, False


class MochilaJogo:
    def mochila_tecla(self):
        t = self.cfg.get("mochila_tecla", TECLA_PADRAO)
        return t if t in voz_cao.TECLAS else None              # "" = desligada

    def mochila_teclas_info(self):
        return self.tecla_info("mochila_tecla", self.mochila_tecla())

    def mapa_tecla(self):
        t = self.cfg.get("mapa_tecla", TECLA_MAPA)
        return t if t in voz_cao.TECLAS else None

    def mapa_teclas_info(self):
        """Como as outras, mas a tecla do mapa do jogo não é "ocupada": o app fica no lugar dele."""
        i = self.tecla_info("mapa_tecla", self.mapa_tecla())
        do_jogo = self._tecla_mapa_jogo()
        for k in i["teclas"]:
            if k["k"] == do_jogo:
                k["ocupada"] = None
        if i["tecla"] == do_jogo:
            i["ocupada"] = None
        if do_jogo:
            i["livres"] = [do_jogo] + [k for k in i["livres"] if k != do_jogo]
        return i

    def _tecla_mapa_jogo(self):
        """A tecla que abre o mapa do jogo (M de fábrica), pelo nome do app."""
        ues = voz_cao.ler_teclas_jogo(self.caminho("teclas_jogo.txt"))[0].get("IA_Shortcut_Map") or []
        return next((n for n, v in voz_cao.TECLAS.items() if v[1] in ues), None)

    def _mj_teclas(self):
        """(tecla do painel, tecla do mapa) que valem agora; None na que está desligada ou repetida."""
        return (voz_cao.tecla_que_vale(self.cfg, "mochila_tecla", self.mochila_tecla()),
                voz_cao.tecla_que_vale(self.cfg, "mapa_tecla", self.mapa_tecla()))

    def minimapa_ligado(self):
        return bool(self.cfg.get("minimapa", True))

    def cuidar_mochila_jogo(self):
        ligado = (any(self._mj_teclas()) or (self.minimapa_ligado() and not getattr(self, "_mini_desistiu", False))) and os.name == "nt"
        t = getattr(self, "_mj_thread", None)
        if ligado and not (t and t.is_alive()):
            self._mj_thread = threading.Thread(target=self._mj_laco, daemon=True)
            self._mj_thread.start()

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
        c = self._mj = Controle(jan, lambda: self._mj_abrir_pagina(jan), self.em_reserva, voz_cao.jogo_na_frente, avisar)
        c.recolher()
        mini = self._mini = Mini(jan, lambda: abrir_janela_so_app(self, "/?mini=1"), avisar)
        mini.desistiu = getattr(self, "_mini_desistiu", False)      # vale até fechar o app ou religar o mini-mapa em Ajustes
        mini.recolher()
        vez, vale_mapa, vk_jogo = 0, False, None
        while True:
            time.sleep(0.02)
            painel, mapa = self._mj_teclas()
            self._mini_desistiu = mini.desistiu
            com_mini = self.minimapa_ligado() and not mini.desistiu
            if not painel and not mapa and not com_mini:
                if c.aberta:
                    c.esconder()
                jan.prender(None)
                mini.fechar()
                return
            try:
                agora, vez = time.monotonic(), vez + 1
                vk = voz_cao.TECLAS[mapa][0] if mapa else None
                if vez % 5 == 1:                        # a cada 0,1 s: o M é do app ou do jogo agora?
                    vale_mapa = bool(mapa and not c.aberta and agora >= c.solta_ate and voz_cao.jogo_na_frente()
                                     and self.em_reserva() and not jan.mouse_solto() and not jan.tela_cheia())
                    if vez % 250 == 1:
                        n = self._tecla_mapa_jogo()
                        vk_jogo = voz_cao.TECLAS[n][0] if n else None
                jan.prender(vk if vale_mapa and not c.aberta and agora >= c.solta_ate and vk > 6 else None)     # botão do mouse não prende
                foi = voz_cao.tecla_foi_apertada
                m = bool(vk and (foi(vk) | jan.presa_apertada()))
                c.passo(agora, bool(painel and foi(voz_cao.TECLAS[painel][0])), m, vk_jogo, vale_mapa)
                if vez % 10 == 3 or mini.pedida_em is not None or (c.aberta and mini.visivel):      # a cada 0,2 s; nascendo ou com o painel abrindo, na hora
                    na_frente = voz_cao.jogo_na_frente()
                    quer = bool(com_mini and na_frente and not c.aberta and self.em_reserva() and not jan.mouse_solto() and not jan.tela_cheia())
                    if not com_mini and mini.h:
                        mini.fechar()
                    try:
                        mini.passo(agora, quer, jan.frente() if na_frente else None, self.cfg.get("minimapa_canto", "sd"), self.cfg.get("minimapa_tamanho", "m"))
                    except Exception as e:               # qualquer erro: a janela é fechada na hora e o mini-mapa se desliga
                        print("mini-mapa:", repr(e))
                        mini.pedida_em = None
                        try:
                            mini._desistir("erro ao cuidar da janela")
                        except Exception:
                            mini.desistiu = True
            except Exception as e:
                print("painel no jogo:", e)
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

    def mochila_jogo_pedido(self, acao=None, qual=None):
        """/api/mochila_jogo: a página pede para fechar ou para abrir o mapa do jogo, repassa uma das teclas, diz em que aba
        está, ou avisa que você começou ou parou de escrever. Devolve a aba que vale."""
        c = getattr(self, "_mj", None)
        if not c or acao not in (None, "fechar", "mapa_jogo", "tecla", "aba", "escrevendo", "parou", "ir"):
            return {"ok": False}
        if acao == "ir":                  # o app manda o painel mostrar uma aba (a página vê em /api/estado: painel_ir)
            if not isinstance(qual, str) or not qual or len(qual) > 40:
                return {"ok": False}
            self._mj_ir = {"aba": qual, "n": int(time.time() * 1000)}
            return {"ok": True, "aba": c.aba}
        if acao in ("fechar", "mapa_jogo"):
            c.pedido = acao
        elif acao == "tecla" and qual in ("painel", "mapa"):
            return {"ok": True, **c.tecla(qual, time.monotonic())}
        elif acao == "aba" and qual in ("painel", "mapa"):
            c.aba = qual
        elif acao in ("escrevendo", "parou"):
            c.escrevendo = acao == "escrevendo"
        return {"ok": True, "aba": c.aba}

    def mini_mapa_religar(self):
        """Ligaram o mini-mapa em Ajustes: ele tenta de novo, mesmo que tenha desistido antes."""
        self._mini_desistiu = False
        m = getattr(self, "_mini", None)
        if m:
            m.desistiu, m.falhas, m.tentar_em = False, 0, 0

    def mochila_jogo_sair(self):
        """O app vai fechar: as janelas escondidas não podem ficar para trás."""
        c, m = getattr(self, "_mj", None), getattr(self, "_mini", None)
        try:
            if c and c.jan.existe(c.h):
                c.jan.fechar(c.h)
            if m:
                m.fechar()
        except Exception as e:
            print("painel no jogo:", e)


def abrir_janela_so_app(app, caminho):
    """Abre a página numa janela do Edge/Chrome, pequena; sem eles não abre nada (nunca uma aba do navegador)."""
    return bool(app.abrir_janela_app(caminho, so_app=True, extras=("--window-size=420,420",)))
