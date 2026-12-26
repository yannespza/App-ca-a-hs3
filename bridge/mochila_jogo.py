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
TELA_CHEIA = "o painel do app não aparece com o jogo em tela cheia. Nas opções de vídeo do jogo, escolha Janela sem borda"


def lugar(ret, aba="painel"):
    """(x, y, largura, altura) no meio da janela do jogo (esquerda, topo, direita, baixo). O mapa ocupa quase tudo."""
    e, t, d, b = ret
    lj, aj = max(1, d - e), max(1, b - t)
    pl, pa = (0.96, 0.95) if aba == "mapa" else (0.70, 0.90)
    larg, alt = min(lj, max(round(lj * pl), 1000)), min(aj, max(round(aj * pa), 700))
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

        u.RegisterHotKey.argtypes, u.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT], [wintypes.HWND, ctypes.c_int]
        u.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        self.presa = None                 # a tecla que está presa agora (só a linha do laço mexe nisto)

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
        """O app reiniciou (atualização) com o painel aberto: a janela que sobrou por cima do jogo é escondida e reaproveitada."""
        self.h = self.jan.achar()
        if self.h:
            self.jan.esconder(self.h)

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

    def cuidar_mochila_jogo(self):
        ligado = any(self._mj_teclas()) and os.name == "nt"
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
        vez, vale_mapa, vk_jogo = 0, False, None
        while True:
            time.sleep(0.02)
            painel, mapa = self._mj_teclas()
            if not painel and not mapa:
                if c.aberta:
                    c.esconder()
                jan.prender(None)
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
        if not c or acao not in (None, "fechar", "mapa_jogo", "tecla", "aba", "escrevendo", "parou"):
            return {"ok": False}
        if acao in ("fechar", "mapa_jogo"):
            c.pedido = acao
        elif acao == "tecla" and qual in ("painel", "mapa"):
            return {"ok": True, **c.tecla(qual, time.monotonic())}
        elif acao == "aba" and qual in ("painel", "mapa"):
            c.aba = qual
        elif acao in ("escrevendo", "parou"):
            c.escrevendo = acao == "escrevendo"
        return {"ok": True, "aba": c.aba}

    def mochila_jogo_sair(self):
        """O app vai fechar: a janela escondida não pode ficar para trás."""
        c = getattr(self, "_mj", None)
        try:
            if c and c.jan.existe(c.h):
                c.jan.fechar(c.h)
        except Exception as e:
            print("painel no jogo:", e)
