"""Painel e mini-mapa DENTRO do jogo, como os cards (26/12 15h10, usuário: "Quero que coloque tudo dentro do jogo...
eu faria TUDO dentro do jogo sem precisar dar alt Tab ou ficar janela de navegador por cima. Como os cards e fichas
aparecem").

Como funciona:
- A página do app (a mesma do painel, /?mochila=1&tela=1, e a do mini-mapa, /?mini=1) é montada por um Edge/Chrome SEM
  janela (--headless), que só este programa enxerga, pelo protocolo de depuração do navegador (CDP) em 127.0.0.1.
- Cada vez que a página muda, o navegador manda uma foto dela (JPEG). A foto vai para cards\\ e o mod a mostra no jogo
  (Scripts\\painel_tela.lua), com o mouse solto, do jeito da lista de munição.
- O mouse, a roda e as teclas são lidos pelo Windows enquanto o painel está aberto e repassados à página. O jogo não
  recebe nada nesse tempo (modo "só interface" do próprio jogo).
- Medido no jogo em 26/12 (sonda_painel1): carregar um JPEG de 1950x1410 custa 9 ms ao jogo; o do mini-mapa, 1 ms.

Nada aqui mexe no jogo: só arquivos em cards\\ e o que o mod já sabia fazer (imagem no HUD e mouse solto).
"""
import base64
import ctypes
import json
import os
import queue
import shutil
import socket
import struct
import subprocess
import threading
import time
import urllib.request

FOTO_MAX = 2200                         # largura máxima da foto mandada ao jogo (mais que isso pesa e pouco se nota)
QUALIDADE = 82
ENTRE_FOTOS_S = 0.09                    # no máximo ~11 fotos por segundo
ENTRE_FOTOS_MINI_S = 0.5
ESPERA_MOD_S = 1.8                      # o mod lê os pedidos a cada 0,1 s
VIVO_S = 3                              # de quanto em quanto tempo o mod fica sabendo que o app continua aqui
ARQ_CMD, ARQ_ESTADO, ARQ_QUADRO, ARQ_MINI = "ptela_cmd.txt", "ptela_estado.txt", "ptela_quadro.txt", "ptela_mini.txt"
ARQ_MOD = "ptela_mod.txt"             # o script do mod regrava a cada 10 s enquanto o jogo roda
MOD_VIVO_S = 25
BATE_S = 3                              # de quanto em quanto tempo o arquivo do mini-mapa é regravado só para dizer "estou aqui"
OCIOSO_S = 180                          # sem jogo aberto por este tempo, o navegador sem janela é fechado
DE_NOVO_S = 90                          # depois de uma falha do navegador sem janela, quando tentar de novo


# ---------------------------------------------------------------- conversa com o navegador (WebSocket + CDP)
class Ws:
    """O mínimo de WebSocket para falar com o navegador na própria máquina (só biblioteca padrão)."""

    def __init__(self, url, espera=5):
        resto = url.split("://", 1)[1]
        onde, _, caminho = resto.partition("/")
        host, _, porta = onde.partition(":")
        self.s = socket.create_connection((host, int(porta or 80)), espera)
        chave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{caminho} HTTP/1.1\r\nHost: {onde}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        cab = b""
        while b"\r\n\r\n" not in cab:
            parte = self.s.recv(4096)
            if not parte:
                raise OSError("o navegador fechou a conexão")
            cab += parte
        if b" 101 " not in cab.split(b"\r\n", 1)[0]:
            raise OSError("o navegador recusou a conexão: " + cab[:80].decode("latin-1"))
        self.sobra = bytearray(cab.split(b"\r\n\r\n", 1)[1])
        self.s.settimeout(None)
        self.trava = threading.Lock()

    def _mandar(self, codigo, dados):
        n, mascara = len(dados), os.urandom(4)
        cab = bytes([0x80 | codigo]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536
                                        else bytes([0x80 | 127]) + struct.pack(">Q", n)) + mascara
        chave = int.from_bytes((mascara * (n // 4 + 1))[:n], "big") if n else 0
        corpo = (int.from_bytes(dados, "big") ^ chave).to_bytes(n, "big") if n else b""
        with self.trava:
            self.s.sendall(cab + corpo)

    def enviar(self, texto):
        self._mandar(1, texto.encode("utf-8"))

    def _ler(self, n):
        while len(self.sobra) < n:
            parte = self.s.recv(max(65536, n - len(self.sobra)))
            if not parte:
                raise OSError("conexão fechada")
            self.sobra += parte
        dados = bytes(self.sobra[:n])
        del self.sobra[:n]
        return dados

    def receber(self):
        """A próxima mensagem de texto, ou None se o navegador fechou."""
        partes = []
        while True:
            a, b = self._ler(2)
            fim, codigo, n = a & 0x80, a & 0x0F, b & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._ler(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._ler(8))[0]
            mascara = self._ler(4) if b & 0x80 else None
            dados = self._ler(n)
            if mascara:
                dados = bytes(c ^ mascara[i % 4] for i, c in enumerate(dados))
            if codigo == 8:
                return None
            if codigo == 9:
                self._mandar(10, dados)
                continue
            if codigo == 10:
                continue
            partes.append(dados)
            if fim:
                return b"".join(partes).decode("utf-8", "replace")

    def fechar(self):
        try:
            self.s.close()
        except OSError:
            pass


class Cdp:
    """Pedidos e avisos de uma página do navegador. Os avisos (fotos da tela) chegam em outra linha do programa."""

    def __init__(self, url_ws, ao_aviso):
        self.ws, self.ao_aviso = Ws(url_ws), ao_aviso
        self.n, self.espera, self.viva = 0, {}, True
        self.trava = threading.Lock()
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self):
        while True:
            try:
                t = self.ws.receber()
            except Exception:
                t = None
            if t is None:
                break
            try:
                m = json.loads(t)
            except ValueError:
                continue
            if "id" in m:
                with self.trava:
                    ev = self.espera.pop(m["id"], None)
                if ev:
                    ev[1].append(m.get("result") if "error" not in m else None)
                    ev[0].set()
            elif "method" in m:
                try:
                    self.ao_aviso(m["method"], m.get("params") or {})
                except Exception as e:
                    print("painel no jogo (aviso do navegador):", repr(e))
        self.viva = False
        with self.trava:
            presos, self.espera = list(self.espera.values()), {}
        for ev in presos:
            ev[0].set()

    def pedir(self, metodo, params=None, espera=4.0):
        """Faz o pedido e espera a resposta (None se falhou). espera=0: não espera."""
        if not self.viva:
            return None
        with self.trava:
            self.n += 1
            n = self.n
            ev = (threading.Event(), [])
            if espera:
                self.espera[n] = ev
        try:
            self.ws.enviar(json.dumps({"id": n, "method": metodo, "params": params or {}}))
        except OSError:
            self.viva = False
            return None
        if not espera:
            return {}
        if not ev[0].wait(espera):
            with self.trava:
                self.espera.pop(n, None)
            return None
        return ev[1][0] if ev[1] else None

    def fechar(self):
        self.viva = False
        self.ws.fechar()


# as conversas com o navegador são todas dentro do computador: nunca por proxy (o urllib usaria o do Windows, se houver)
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def navegadores(escondido=False):
    """Edge e Chrome instalados, na ordem de preferência. Para a janela do app o Edge vem antes (todo Windows tem).
    escondido: para o navegador sem janela o Chrome vem antes, porque o Edge entra sozinho na conta da Microsoft do
    Windows e começa a sincronizar favoritos e senhas no perfil novo (visto no PC do dono em 26/12)."""
    marcas = [("Microsoft", "Edge", "Application", "msedge.exe"), ("Google", "Chrome", "Application", "chrome.exe")]
    if escondido:
        marcas.reverse()
    achados = []
    for marca in marcas:
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            exe = base and os.path.join(base, *marca)
            if exe and os.path.isfile(exe) and exe not in achados:
                achados.append(exe)
    return achados


class Navegador:
    """Um Edge/Chrome sem janela, com perfil próprio, que só serve para montar as páginas mostradas no jogo."""

    def __init__(self, perfil, exes=None, extras=()):
        self.perfil, self.exes, self.extras = perfil, exes, tuple(extras)
        self.porta, self.proc = None, None
        self.erro = None                        # por que não ligou, para o registro
        self.geral = None                       # a conversa com o navegador em si (abrir e fechar páginas)
        self.usadas = set()
        self.vez = 0                            # qual dos navegadores instalados tentar (o seguinte, se um não ligar)

    def _porta_do_arquivo(self):
        try:
            with open(os.path.join(self.perfil, "DevToolsActivePort"), encoding="utf-8") as f:
                return int(f.readline().strip())
        except (OSError, ValueError):
            return None

    def _responde(self, porta):
        try:
            with _LOCAL.open(f"http://127.0.0.1:{porta}/json/version", timeout=1.5) as r:
                return r.status == 200
        except Exception as e:
            self.erro = repr(e)[:120]
            return False

    def ligar(self, espera=12):
        """Liga (ou reaproveita o que sobrou de antes de o app reiniciar). Devolve se está respondendo."""
        if self.porta and self._responde(self.porta):
            return True
        porta = self._porta_do_arquivo()
        if porta and self._responde(porta):
            self.porta = porta
            return True
        exes = self.exes if self.exes is not None else navegadores(escondido=True)
        if not exes:
            self.erro = "sem Edge nem Chrome"
            return False
        self.erro = None
        os.makedirs(self.perfil, exist_ok=True)
        try:
            os.remove(os.path.join(self.perfil, "DevToolsActivePort"))
        except OSError:
            pass
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        # --guest: modo visitante. Sem conta, sem sincronizar, sem histórico; nada do que a página guarda fica no disco
        exe = exes[self.vez % len(exes)]
        try:
            self.proc = subprocess.Popen(
                [exe, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.perfil}", "--no-first-run",
                 "--no-default-browser-check", "--disable-component-update", "--mute-audio", "--disable-gpu", "--disable-sync",
                 "--disable-extensions", "--disable-background-networking", "--disable-renderer-backgrounding",
                 "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
                 "--disable-features=CalculateNativeWinOcclusion", "--guest", *self.extras, "about:blank"],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            self.erro = repr(e)[:120]
            return False
        # o programa lançado pode sair logo e deixar outro no lugar (o Edge faz isso; visto no PC do dono em 26/12):
        # quem diz que ligou é a porta respondendo, não o processo que foi lançado
        fim = time.monotonic() + espera
        porta = None
        while time.monotonic() < fim:
            time.sleep(0.15)
            porta = self._porta_do_arquivo()
            if porta and self._responde(porta):
                self.porta = porta
                return True
        self.erro = (f"a porta {porta} não respondeu ({self.erro})" if porta else "o navegador não abriu a porta de conversa") \
            + f" [{os.path.basename(exe)}]"
        self.vez += 1                                         # da próxima vez, o outro navegador (se houver)
        return False

    def _json(self, caminho, metodo="GET"):
        pedido = urllib.request.Request(f"http://127.0.0.1:{self.porta}{caminho}", method=metodo)
        with _LOCAL.open(pedido, timeout=4) as r:
            return json.loads(r.read().decode("utf-8"))

    def qual(self):
        """Nome e versão do navegador ligado, para o registro."""
        try:
            return self._json("/json/version").get("Browser") or "?"
        except Exception:
            return "?"

    def _geral(self):
        if not (self.geral and self.geral.viva):
            self.geral = Cdp(self._json("/json/version")["webSocketDebuggerUrl"], lambda *_: None)
        return self.geral

    def paginas(self):
        """As páginas abertas agora: [{targetId, browserContextId, url}]."""
        r = self._geral().pedir("Target.getTargets") or {}
        return [a for a in r.get("targetInfos") or [] if a.get("type") == "page"]

    def _conversa(self, alvo):
        return f"ws://127.0.0.1:{self.porta}/devtools/page/{alvo}"

    def nova_pagina(self):
        """Uma página em branco e o endereço da conversa com ela. A primeira é a que o navegador abriu ao ligar. No modo
        visitante o navegador recusa criar página pelo protocolo (/json/new e Target.createTarget): as outras são
        abertas de dentro da primeira (window.open sem dono), e ficam no mesmo visitante."""
        abertas = self.paginas()
        livres = [a for a in abertas if a["targetId"] not in self.usadas]
        if not livres:
            if not abertas:
                raise OSError("o navegador ficou sem nenhuma página")
            marca = f"about:blank#hs3-{time.monotonic_ns()}"
            dona = Cdp(self._conversa(abertas[0]["targetId"]), lambda *_: None)
            try:
                dona.pedir("Runtime.evaluate", {"expression": f"window.open('{marca}', '_blank', 'noopener')", "userGesture": True})
            finally:
                dona.fechar()
            fim = time.monotonic() + 4
            while not livres and time.monotonic() < fim:
                time.sleep(0.05)
                livres = [a for a in self.paginas() if a.get("url") == marca]
            if not livres:
                raise OSError("o navegador não abriu a página")
        alvo = livres[0]["targetId"]
        self.usadas.add(alvo)
        return self._conversa(alvo)

    def fechar_paginas(self):
        """Fica só uma página (as que sobraram de antes de o app reiniciar têm a versão anterior do app; a que fica é
        carregada de novo por quem a pegar). Uma tem que ficar: fechada a última, o modo visitante acaba."""
        self.usadas = set()
        try:
            for a in self.paginas()[1:]:
                self._geral().pedir("Target.closeTarget", {"targetId": a["targetId"]})
        except Exception:
            pass

    def desligar(self):
        """Fecha o navegador sem janela, também o que foi reaproveitado de antes (esse não é filho deste programa)."""
        if self.porta:
            try:
                self._geral().pedir("Browser.close", espera=1.5)
            except Exception:
                pass
        if self.geral:
            self.geral.fechar()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.terminate()
                except OSError:
                    pass
        self.proc = self.porta = self.geral = None
        self.usadas = set()


def fechar_sobra(perfil):
    """Fecha o navegador sem janela que ficou de uma versão anterior (outro perfil) e apaga a pasta dele."""
    try:
        nav = Navegador(perfil, exes=[])
        porta = nav._porta_do_arquivo()
        if porta and nav._responde(porta):
            nav.porta = porta
            nav.desligar()
            time.sleep(2)
        shutil.rmtree(perfil, True)
    except Exception as e:
        print("painel no jogo (perfil antigo):", repr(e))


class Pagina:
    """Uma página do app montada sem janela: tamanho, fotos a cada mudança, mouse e teclas. As fotos saem do tamanho da
    página (larg x alt); quem aumenta a letra é a própria página (zoom), como já fazia em 4K."""

    def __init__(self, nav, url, larg, alt, ao_foto, entre_fotos=ENTRE_FOTOS_S):
        self.ao_foto, self.entre_fotos = ao_foto, entre_fotos
        self.filmando, self.ultima_foto, self.botoes = False, 0, 0
        self.medida = None
        self.igual = None                       # a última foto entregue: o navegador repete a mesma com a página parada
        self.fila = queue.Queue(maxsize=2)
        self.endereco = nav.nova_pagina()
        self.cdp = Cdp(self.endereco, self._aviso)
        threading.Thread(target=self._fotos, daemon=True).start()
        self.cdp.pedir("Page.enable")
        self.tamanho(larg, alt)
        self.cdp.pedir("Emulation.setFocusEmulationEnabled", {"enabled": True})
        r = self.cdp.pedir("Page.navigate", {"url": url}, espera=10)
        if not r or r.get("errorText"):
            self.cdp.fechar()
            raise OSError(f"a página não carregou ({(r or {}).get('errorText') or 'sem resposta'})")

    def viva(self):
        return self.cdp.viva

    def tamanho(self, larg, alt):
        if self.medida == (larg, alt):
            return
        self.medida = (larg, alt)
        self.cdp.pedir("Emulation.setDeviceMetricsOverride", {"width": larg, "height": alt, "deviceScaleFactor": 1, "mobile": False})

    def filmar(self, sim):
        if sim == self.filmando:
            return
        self.filmando = sim
        if sim:
            self.igual = None                             # a primeira foto vale, mesmo igual à de antes
            self.cdp.pedir("Page.startScreencast", {"format": "jpeg", "quality": QUALIDADE, "everyNthFrame": 1})
        else:
            self.cdp.pedir("Page.stopScreencast")

    def _aviso(self, metodo, p):
        """Chamado pela linha que lê o navegador: só anota. Quem espera e grava é a linha das fotos (se esta esperasse,
        as respostas aos outros pedidos ficariam presas atrás da espera)."""
        if metodo == "Page.screencastFrame":
            try:
                self.fila.put_nowait(p)
            except queue.Full:
                self.cdp.pedir("Page.screencastFrameAck", {"sessionId": p.get("sessionId")}, espera=0)
        elif metodo == "Page.javascriptDialogOpening":
            self.cdp.pedir("Page.handleJavaScriptDialog", {"accept": False}, espera=0)

    def _fotos(self):
        while self.cdp.viva:
            try:
                p = self.fila.get(timeout=1)
            except queue.Empty:
                continue
            falta = self.entre_fotos - (time.monotonic() - self.ultima_foto)
            if falta > 0:
                time.sleep(falta)                 # a próxima foto só vem depois do "recebi": é o freio
            self.ultima_foto = time.monotonic()
            try:
                dados = base64.b64decode(p.get("data") or "") if self.filmando else b""
                if dados and dados != self.igual:
                    self.igual = dados
                    self.ao_foto(dados)
            except Exception as e:
                print("painel no jogo (foto):", repr(e))
            finally:
                self.cdp.pedir("Page.screencastFrameAck", {"sessionId": p.get("sessionId")}, espera=0)

    def js(self, expressao, espera=4.0):
        r = self.cdp.pedir("Runtime.evaluate", {"expression": expressao, "returnByValue": True, "awaitPromise": False}, espera=espera)
        return ((r or {}).get("result") or {}).get("value") if espera else None

    def mouse(self, tipo, x, y, botao="none", dy=0):
        """tipo: mover, apertar, soltar, roda. x e y em px da página."""
        p = {"x": x, "y": y, "button": botao, "buttons": self.botoes, "modifiers": 0}
        if tipo == "apertar":
            self.botoes |= {"left": 1, "right": 2, "middle": 4}.get(botao, 0)
            p.update(type="mousePressed", buttons=self.botoes, clickCount=1)
        elif tipo == "soltar":
            self.botoes &= ~{"left": 1, "right": 2, "middle": 4}.get(botao, 0)
            p.update(type="mouseReleased", buttons=self.botoes, clickCount=1)
        elif tipo == "roda":
            p.update(type="mouseWheel", deltaX=0, deltaY=dy)
        else:
            p.update(type="mouseMoved", button="left" if self.botoes & 1 else "none")
        self.cdp.pedir("Input.dispatchMouseEvent", p, espera=0)

    def tecla(self, vk, nome, texto=""):
        """Uma tecla inteira (desce e sobe). texto: a letra que ela escreve, se escreve."""
        base = {"windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "key": nome if not texto else texto, "code": nome}
        self.cdp.pedir("Input.dispatchKeyEvent", dict(base, type="keyDown" if texto else "rawKeyDown", **({"text": texto} if texto else {})), espera=0)
        self.cdp.pedir("Input.dispatchKeyEvent", dict(base, type="keyUp"), espera=0)

    def fechar(self):
        self.cdp.fechar()


# ---------------------------------------------------------------- mouse, roda e teclas, lidos pelo Windows
TECLAS_NOME = {8: "Backspace", 9: "Tab", 13: "Enter", 27: "Escape", 33: "PageUp", 34: "PageDown", 35: "End", 36: "Home",
               37: "ArrowLeft", 38: "ArrowUp", 39: "ArrowRight", 40: "ArrowDown", 46: "Delete"}


class Entrada:
    """Enquanto o painel está aberto, conta o que o mouse e o teclado fazem, para o app repassar à página.
    Jeito de fábrica: "entrada crua" do Windows (WM_INPUT numa janela invisível só de mensagens). O Windows entrega uma
    cópia do que o mouse e o teclado fazem, sem ninguém ficar esperando por nós: o mouse do computador nunca trava por
    causa do app. Se o Windows recusar o registro, usa ganchos (WH_MOUSE_LL / WH_KEYBOARD_LL), que só anotam."""

    def __init__(self):
        self.fila, self.trava = [], threading.Lock()
        self.linha, self.id_linha, self.ligada = None, None, False
        self.jeito = None
        self.engole_esc = lambda: False           # o Esc é só do painel agora? (painel aberto e o jogo na frente)
        self.esc_preso = False

    def ligar(self):
        if self.ligada or os.name != "nt":
            return
        if self.linha and self.linha.is_alive():
            self.linha.join(0.6)                  # a da vez anterior ainda está desfazendo o registro
        self.ligada = True
        self.linha = threading.Thread(target=self._rodar, daemon=True)
        self.linha.start()

    def desligar(self):
        if not self.ligada:
            return
        self.ligada = False
        if self.id_linha:
            ctypes.windll.user32.PostThreadMessageW(self.id_linha, 0x0012, 0, 0)      # WM_QUIT
        with self.trava:
            self.fila = []

    def colher(self):
        with self.trava:
            f, self.fila = self.fila, []
        return f

    def _dizer(self, jeito):
        if jeito != self.jeito:
            self.jeito = jeito
            print("painel no jogo: mouse e teclado lidos por", "entrada crua do Windows" if jeito == "crua" else "ganchos do Windows")

    def janela_na_frente(self):
        return ctypes.windll.user32.GetForegroundWindow() if os.name == "nt" else None

    def _por(self, tipo, x, y, botao="left", dy=0):
        with self.trava:
            if tipo == "mover" and self.fila and self.fila[-1][0] == "mover":
                self.fila[-1] = ("mover", x, y, "none", 0)           # só a última posição interessa
            else:
                self.fila.append((tipo, x, y, botao, dy))

    def _rodar(self):
        minha = threading.current_thread()
        try:
            u = ctypes.WinDLL("user32", use_last_error=True)
            self.id_linha = ctypes.WinDLL("kernel32").GetCurrentThreadId()
            try:
                u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
                u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))      # as posições do mouse em pixels de verdade
            except Exception:
                pass
            if not self._crua(u):
                self._ganchos(u)
        except Exception as e:
            print("painel no jogo (mouse e teclado):", repr(e))
        finally:
            if self.linha is minha:
                self.id_linha = None

    def _gancho_esc(self, u):
        """Prende o Esc enquanto o painel está aberto: sem isso o jogo também o recebe e abre o menu de pausa por cima
        do painel (visto no jogo em 26/12). Um gancho só do teclado, que só segura essa tecla; as outras passam direto.
        Devolve (gancho, função guardada) para quem chamou soltar depois."""
        from ctypes import wintypes

        class Tecla(ctypes.Structure):
            _fields_ = [("vk", wintypes.DWORD), ("scan", wintypes.DWORD), ("flags", wintypes.DWORD), ("hora", wintypes.DWORD),
                        ("extra", ctypes.c_void_p)]
        tipo = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        u.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        u.CallNextHookEx.restype = ctypes.c_ssize_t
        u.SetWindowsHookExW.argtypes = [ctypes.c_int, tipo, wintypes.HINSTANCE, wintypes.DWORD]
        u.SetWindowsHookExW.restype = wintypes.HHOOK
        u.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]

        def do_teclado(n, w, l):
            try:
                if n == 0:
                    t = ctypes.cast(l, ctypes.POINTER(Tecla)).contents
                    if t.vk == 27 and self.engole_esc():
                        if w in (0x0100, 0x0104):
                            self._por("tecla", 27, t.scan, "", 0)
                        return 1                                    # o jogo não fica sabendo
            except Exception:
                pass
            return u.CallNextHookEx(None, n, w, l)
        f = tipo(do_teclado)
        g = u.SetWindowsHookExW(13, f, None, 0)
        self.esc_preso = bool(g)
        return g, f

    def _crua(self, u):
        """Entrada crua. Devolve False se o Windows não aceitou (aí quem chamou usa os ganchos)."""
        from ctypes import wintypes
        LRESULT = ctypes.c_ssize_t
        PROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class Classe(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", PROC), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE),
                        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE), ("lpszMenuName", wintypes.LPCWSTR),
                        ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HANDLE)]

        class Aparelho(ctypes.Structure):
            _fields_ = [("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT), ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND)]

        class Cabeca(ctypes.Structure):
            _fields_ = [("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD), ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM)]

        class MouseCerto(ctypes.Structure):                              # 2 bytes de folga depois de usFlags: os botões começam em 4
            _fields_ = [("usFlags", wintypes.USHORT), ("_folga", wintypes.USHORT), ("usButtonFlags", wintypes.USHORT), ("usButtonData", wintypes.USHORT),
                        ("ulRawButtons", wintypes.ULONG), ("lLastX", wintypes.LONG), ("lLastY", wintypes.LONG), ("ulExtra", wintypes.ULONG)]

        class Teclado(ctypes.Structure):
            _fields_ = [("MakeCode", wintypes.USHORT), ("Flags", wintypes.USHORT), ("Reserved", wintypes.USHORT), ("VKey", wintypes.USHORT),
                        ("Message", wintypes.UINT), ("Extra", wintypes.ULONG)]
        u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.DefWindowProcW.restype = LRESULT
        u.GetRawInputData.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
        u.GetRawInputData.restype = wintypes.UINT
        u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, wintypes.HWND, wintypes.HANDLE, wintypes.HINSTANCE, ctypes.c_void_p]
        u.CreateWindowExW.restype = wintypes.HWND
        u.DestroyWindow.argtypes = [wintypes.HWND]
        u.RegisterClassExW.argtypes = [ctypes.POINTER(Classe)]
        u.RegisterClassExW.restype = wintypes.ATOM
        u.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
        u.RegisterRawInputDevices.argtypes = [ctypes.POINTER(Aparelho), wintypes.UINT, wintypes.UINT]
        tam_cabeca = ctypes.sizeof(Cabeca)
        buf = ctypes.create_string_buffer(256)
        ponto = wintypes.POINT()

        def proc(h, msg, w, l):
            if msg == 0x00FF:                                           # WM_INPUT
                try:
                    n = wintypes.UINT(256)
                    lido = u.GetRawInputData(wintypes.HANDLE(l), 0x10000003, buf, ctypes.byref(n), tam_cabeca)
                    if 0 < lido <= 256:
                        cab = Cabeca.from_buffer(buf)
                        if cab.dwType == 0:                             # mouse
                            m = MouseCerto.from_buffer(buf, tam_cabeca)
                            u.GetCursorPos(ctypes.byref(ponto))
                            b = m.usButtonFlags
                            if m.lLastX or m.lLastY or not b:
                                self._por("mover", ponto.x, ponto.y, "none")
                            for bit, tipo, botao in ((0x1, "apertar", "left"), (0x2, "soltar", "left"), (0x4, "apertar", "right"), (0x8, "soltar", "right")):
                                if b & bit:
                                    self._por(tipo, ponto.x, ponto.y, botao)
                            if b & 0x400:
                                self._por("roda", ponto.x, ponto.y, "left", ctypes.c_short(m.usButtonData).value)
                        elif cab.dwType == 1:                           # teclado
                            t = Teclado.from_buffer(buf, tam_cabeca)
                            if not t.Flags & 1 and t.VKey < 255 and not (t.VKey == 27 and self.esc_preso):      # tecla desceu
                                self._por("tecla", t.VKey, t.MakeCode, "", 0)
                except Exception:
                    pass
            return u.DefWindowProcW(h, msg, w, l)
        guardada = PROC(proc)
        nome = "HS3CompanionEntrada"
        modulo = ctypes.WinDLL("kernel32").GetModuleHandleW
        modulo.restype = wintypes.HINSTANCE
        inst = modulo(None)
        classe = Classe(cbSize=ctypes.sizeof(Classe), lpfnWndProc=guardada, hInstance=inst, lpszClassName=nome)
        u.UnregisterClassW(nome, inst)                                  # sobra de uma vez anterior
        if not u.RegisterClassExW(ctypes.byref(classe)):
            return False
        janela = u.CreateWindowExW(0, nome, nome, 0, 0, 0, 0, 0, wintypes.HWND(-3), None, inst, None)      # -3: só de mensagens
        if not janela:
            u.UnregisterClassW(nome, inst)
            return False
        try:
            INPUTSINK, REMOVE = 0x100, 0x1
            pedidos = (Aparelho * 2)(Aparelho(1, 2, INPUTSINK, janela), Aparelho(1, 6, INPUTSINK, janela))
            if not u.RegisterRawInputDevices(pedidos, 2, ctypes.sizeof(Aparelho)):
                return False
            self._dizer("crua")
            esc, guardada_esc = self._gancho_esc(u)
            msg = wintypes.MSG()
            try:
                while self.ligada and u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    u.DispatchMessageW(ctypes.byref(msg))
            finally:
                self.esc_preso = False
                if esc:
                    u.UnhookWindowsHookEx(esc)
                del guardada_esc
            return True
        finally:
            # nota: tirar o registro vale para o programa todo; ninguém mais no app usa entrada crua
            tirar = (Aparelho * 2)(Aparelho(1, 2, REMOVE, None), Aparelho(1, 6, REMOVE, None))
            u.RegisterRawInputDevices(tirar, 2, ctypes.sizeof(Aparelho))
            u.DestroyWindow(janela)
            u.UnregisterClassW(nome, inst)

    def _ganchos(self, u):
        from ctypes import wintypes

        class Mouse(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("dados", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("hora", wintypes.DWORD), ("extra", ctypes.c_void_p)]

        class Tecla(ctypes.Structure):
            _fields_ = [("vk", wintypes.DWORD), ("scan", wintypes.DWORD), ("flags", wintypes.DWORD), ("hora", wintypes.DWORD),
                        ("extra", ctypes.c_void_p)]
        tipo = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        u.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        u.CallNextHookEx.restype = ctypes.c_ssize_t
        u.SetWindowsHookExW.argtypes = [ctypes.c_int, tipo, wintypes.HINSTANCE, wintypes.DWORD]
        u.SetWindowsHookExW.restype = wintypes.HHOOK
        u.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        nomes = {0x0200: "mover", 0x0201: "apertar", 0x0202: "soltar", 0x0204: "apertar", 0x0205: "soltar", 0x020A: "roda"}

        def do_mouse(n, w, l):
            if n == 0 and w in nomes:
                m = ctypes.cast(l, ctypes.POINTER(Mouse)).contents
                dy = ctypes.c_short(m.dados >> 16).value if w == 0x020A else 0
                self._por(nomes[w], m.x, m.y, "none" if w == 0x0200 else "right" if w in (0x0204, 0x0205) else "left", dy)
            return u.CallNextHookEx(None, n, w, l)

        def do_teclado(n, w, l):
            if n == 0:
                t = ctypes.cast(l, ctypes.POINTER(Tecla)).contents
                if w in (0x0100, 0x0104):                                         # tecla desceu
                    self._por("tecla", t.vk, t.scan, "", 0)
                if t.vk == 27 and self.engole_esc():
                    return 1                                                      # o Esc é só do painel
            return u.CallNextHookEx(None, n, w, l)
        f1, f2 = tipo(do_mouse), tipo(do_teclado)
        g1, g2 = u.SetWindowsHookExW(14, f1, None, 0), u.SetWindowsHookExW(13, f2, None, 0)
        self._dizer("ganchos")
        msg = wintypes.MSG()
        try:
            while self.ligada and u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            for g in (g1, g2):
                if g:
                    u.UnhookWindowsHookEx(g)


def letra_da_tecla(vk, scan):
    """A letra que a tecla escreve agora (com Shift e Caps Lock), ou "" se não escreve. Sem acentos compostos."""
    if os.name != "nt":
        return ""
    u = ctypes.windll.user32
    if u.GetAsyncKeyState(0x11) & 0x8000 or u.GetAsyncKeyState(0x12) & 0x8000:      # Ctrl ou Alt: não é escrita
        return ""
    estado = (ctypes.c_ubyte * 256)()
    if u.GetAsyncKeyState(0x10) & 0x8000:
        estado[0x10] = 0x80
    if u.GetKeyState(0x14) & 1:
        estado[0x14] = 1
    buf = ctypes.create_unicode_buffer(8)
    n = u.ToUnicode(vk, scan, estado, buf, 8, 4)          # 4: não mexe no estado do teclado do Windows
    return buf.value[:1] if n == 1 and buf.value >= " " else ""


def area_do_jogo(hwnd):
    """(x, y, largura, altura) da área de desenho da janela do jogo, em pixels de verdade da tela."""
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    antes = None
    try:
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        antes = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass
    try:
        r, p = wintypes.RECT(), wintypes.POINT(0, 0)
        if not u.GetClientRect(wintypes.HWND(hwnd), ctypes.byref(r)) or not u.ClientToScreen(wintypes.HWND(hwnd), ctypes.byref(p)):
            return None
        return (p.x, p.y, r.right - r.left, r.bottom - r.top) if r.right > r.left and r.bottom > r.top else None
    finally:
        if antes:
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(antes))


# ---------------------------------------------------------------- o painel e o mini-mapa no jogo
def lugar_painel(larg, alt, aba):
    """(x, y, largura, altura) do painel na tela do jogo: o mapa quase do tamanho do jogo; o resto no meio."""
    pl, pa = (0.96, 0.95) if aba == "mapa" else (0.70, 0.90)
    w, h = min(larg, max(1000, round(larg * pl))), min(alt, max(700, round(alt * pa)))
    return (larg - w) // 2, (alt - h) // 2, w, h


def medida_pagina(w, h):
    """(largura, altura) da página, que é o tamanho da foto: o do lugar no jogo, até FOTO_MAX de largura."""
    f = min(1.0, FOTO_MAX / w)
    return max(400, round(w * f)), max(300, round(h * f))


class Tela:
    """O painel (e o mini-mapa) desenhado dentro do jogo. Testável: pasta de cards, navegador e relógio vêm de fora."""

    def __init__(self, url_app, pasta_cards, avisar, perfil, exes=None, entrada=None, area=area_do_jogo, extras=()):
        self.url_app, self.pasta_cards, self.avisar, self.area = url_app.rstrip("/"), pasta_cards, avisar, area
        self.nav = Navegador(perfil, exes, extras)
        self.entrada = entrada or Entrada()
        self.trava = threading.RLock()
        self.pag = self.pag_mini = None
        self.aquecendo = False
        self.aberta = self.filma = False
        self.seq, self.n_foto, self.aba = 0, 0, "painel"
        self.lugar = self.jogo = None           # (x, y, w, h) do painel na tela do jogo; (x, y, w, h) da tela do jogo
        self.falhou = None                      # motivo, se não dá para usar (sem navegador)
        self.relogio = time.time                # o dos arquivos (testes trocam)
        self.vivo_visto, self.sem_memoria = (-9, False), False
        self.tentar_em = 0
        self.ocioso_desde = None
        self.aba_guardada = lambda: None        # a aba do painel em que o jogador parou (o app guarda; o visitante não)
        self.sem_foto = 0                       # vezes seguidas em que a página não mandou foto
        self.vivo_em = 0
        self.linha_entrada = None
        self.escrevendo = lambda: False
        self.fechar_pedido = None               # quem fecha de verdade é o controle (clique fora do painel)
        self.mini = {"n": 0, "bate": 0, "quer": False, "canto": "se", "lado": 0, "ult": 0}

    # ---- arquivos trocados com o mod
    def _pasta(self):
        p = self.pasta_cards()
        return p if p and os.path.isdir(p) else None

    def _gravar(self, nome, dados):
        pasta = self._pasta()
        if not pasta:
            return False
        tmp = os.path.join(pasta, nome + ".tmp")
        try:
            with open(tmp, "wb") as f:
                f.write(dados if isinstance(dados, bytes) else dados.encode("utf-8"))
            os.replace(tmp, os.path.join(pasta, nome))
            return True
        except OSError:
            return False

    def _estado_mod(self):
        pasta = self._pasta()
        try:
            with open(os.path.join(pasta, ARQ_ESTADO), encoding="utf-8") as f:
                return f.read().split()
        except (OSError, TypeError):
            return []

    def mod_vivo(self):
        """O jogo aberto está rodando o script do painel? Depois de atualizar o app, só ao fechar e abrir o jogo."""
        agora = time.monotonic()
        if agora - self.vivo_visto[0] < 0.5 and not self.sem_memoria:      # perguntado 50 vezes por segundo: o disco, 2
            return self.vivo_visto[1]
        pasta = self._pasta()
        try:
            vivo = bool(pasta) and self.relogio() - os.path.getmtime(os.path.join(pasta, ARQ_MOD)) < MOD_VIVO_S
        except OSError:
            vivo = False
        self.vivo_visto = (agora, vivo)
        return vivo

    def disponivel(self):
        if self.falhou and time.monotonic() >= self.tentar_em:      # o que deu errado pode ter passado: tenta de novo
            self.falhou = None
        return not self.falhou and self.mod_vivo()

    def _falhar(self, motivo):
        self.falhou, self.tentar_em = motivo, time.monotonic() + DE_NOVO_S
        print("painel no jogo:", motivo)
        self._largar()                          # a próxima tentativa começa do zero

    def _largar(self):
        """Fecha as páginas e o navegador sem janela. Voltam sozinhos quando forem precisos."""
        with self.trava:
            paginas, self.pag, self.pag_mini = (self.pag, self.pag_mini), None, None
            self.mini.update(quer=False, n=0, lado=0)
        for p in paginas:
            if p:
                p.fechar()
        try:
            self.nav.desligar()
        except Exception as e:
            print("painel no jogo (fechar o navegador):", repr(e))

    def poupar(self, preciso):
        """Chamado algumas vezes por segundo. Sem jogo aberto (ou com o painel dentro do jogo desligado) por OCIOSO_S, o
        navegador sem janela é fechado: não fica gastando memória com o app aberto à toa."""
        if preciso or self.aberta or self.aquecendo:
            self.ocioso_desde = None
            return
        agora = time.monotonic()
        if self.ocioso_desde is None:
            self.ocioso_desde = agora
        if agora - self.ocioso_desde >= OCIOSO_S and (self.pag or self.nav.porta):
            self._gravar(ARQ_MINI, "0")
            self._largar()
            print("painel no jogo: navegador sem janela fechado (sem jogo há alguns minutos)")

    # ---- navegador sem janela
    def aquecer(self):
        """Liga o navegador e carrega as páginas, sem prender ninguém (a primeira vez leva alguns segundos)."""
        with self.trava:
            if self.aquecendo or self.falhou or (self.pag and self.pag.viva()):
                return
            self.aquecendo = True
        threading.Thread(target=self._aquecer, daemon=True).start()

    def _aquecer(self):
        try:
            t0 = time.monotonic()
            if not self.nav.ligar():
                return self._falhar(f"o navegador sem janela não ligou: {self.nav.erro}")
            self.nav.fechar_paginas()
            pag = Pagina(self.nav, self.url_app + "/?mochila=1&tela=1", *medida_pagina(2688, 1944), self._foto)
            mini = Pagina(self.nav, self.url_app + "/?mini=1", 475, 475, self._foto_mini, ENTRE_FOTOS_MINI_S)
            with self.trava:
                self.pag, self.pag_mini = pag, mini
            print(f"painel no jogo: navegador sem janela pronto em {time.monotonic() - t0:.1f} s (porta {self.nav.porta}, {self.nav.qual()})")
        except Exception as e:
            self._falhar(f"as páginas do navegador sem janela não abriram: {e!r}"[:200])
        finally:
            self.aquecendo = False

    def pronta(self):
        return bool(self.pag and self.pag.viva())

    # ---- painel
    def abrir(self, aba, hwnd_jogo):
        """Mostra o painel no jogo. True: o mod mostrou. None: agora não (menu do jogo aberto, tela de abate, o jogo
        demorou). False: por aqui não dá (sem o script no jogo, sem navegador): quem chamou usa a janela de antes."""
        if not self.disponivel():
            return False
        if not self.pronta():
            self.aquecer()
            fim = time.monotonic() + 8
            while time.monotonic() < fim and not self.pronta() and not self.falhou:
                time.sleep(0.1)
            if not self.pronta():
                return False
        jogo = self.area(hwnd_jogo)
        if not jogo:
            return False
        t0 = time.monotonic()
        with self.trava:
            self.seq += 1
            seq, self.aba, self.jogo = self.seq, aba, jogo
            self.lugar = lugar_painel(jogo[2], jogo[3], aba)
            self.pag.tamanho(*medida_pagina(self.lugar[2], self.lugar[3]))
            self.n_foto, self.filma = 0, True
        guardada = self.aba_guardada() or ""
        guardada = guardada if guardada.isalpha() and len(guardada) <= 20 else ""
        self.pag.js(f"window.njAcordar && njAcordar('{aba}', true, '{guardada}')")
        time.sleep(0.12)                                  # a página troca de aba e se redesenha
        self.pag.filmar(False)
        self.pag.filmar(True)                             # a primeira foto vem na hora
        fim = time.monotonic() + 2.5
        while time.monotonic() < fim and not self.n_foto:
            time.sleep(0.02)
        if not self.n_foto:
            self._parar_pagina()
            self.sem_foto += 1
            if self.sem_foto >= 2:                            # não é um soluço: por aqui não vai dar (fica a janela)
                self._falhar("o navegador sem janela não mandou a imagem do painel")
            return False
        self.sem_foto = 0
        t1 = time.monotonic()
        try:
            os.remove(os.path.join(self._pasta(), ARQ_ESTADO))
        except OSError:
            pass
        self._gravar(ARQ_CMD, f"abrir\t{seq}\tptela_{self.n_foto % 4}.jpg\t{self.lugar[2]}\t{self.lugar[3]}")
        fim = time.monotonic() + ESPERA_MOD_S
        resposta = []
        while time.monotonic() < fim:
            time.sleep(0.05)
            resposta = self._estado_mod()
            if len(resposta) >= 2 and resposta[1] == str(seq):
                break
        if len(resposta) < 2 or resposta[1] != str(seq) or resposta[0] != "aberta":
            self._parar_pagina()                                       # recusada (menu do jogo, tela de abate) ou o jogo travou um instante
            self._gravar(ARQ_CMD, f"fechar\t{seq}")                    # se o pedido ainda for lido, não abre atrasado
            return None
        with self.trava:
            self.aberta, self.vivo_em = True, time.monotonic()
        self.hwnd_jogo = hwnd_jogo
        if hasattr(self.entrada, "janela_na_frente"):
            self.entrada.engole_esc = lambda: self.aberta and self.entrada.janela_na_frente() == self.hwnd_jogo
        self.aberta_em = time.monotonic()
        print(f"painel no jogo: aberto ({aba}) em {self.aberta_em - t0:.2f} s (foto da página em {t1 - t0:.2f} s, jogo em {self.aberta_em - t1:.2f} s), "
              f"jogo {jogo[2]}x{jogo[3]} em {jogo[0]},{jogo[1]}, painel {self.lugar[2]}x{self.lugar[3]}, foto {'x'.join(map(str, self.pag.medida or ()))}")
        self.entrada.ligar()
        if not (self.linha_entrada and self.linha_entrada.is_alive()):
            self.linha_entrada = threading.Thread(target=self._repassar, daemon=True)
            self.linha_entrada.start()
        return True

    def _parar_pagina(self):
        self.filma = False
        if self.pag and self.pag.viva():
            self.pag.filmar(False)
            self.pag.js("window.njDormir && njDormir()", espera=0)

    def ir(self, aba, trocar=True):
        """Com o painel aberto, passa do mapa para o resto ou o contrário: o tamanho no jogo muda junto. trocar=False:
        a página já trocou de aba sozinha (clique numa aba), só falta o tamanho."""
        with self.trava:
            if not self.aberta or not self.jogo:
                return
            self.aba = aba
            self.lugar = lugar_painel(self.jogo[2], self.jogo[3], aba)
            self.pag.tamanho(*medida_pagina(self.lugar[2], self.lugar[3]))
        self.pag.js(f"window.njAcordar && njAcordar('{aba}', {'true' if trocar else 'false'})", espera=0)

    def fechar(self):
        with self.trava:
            era, self.aberta = self.aberta, False
            seq = self.seq
        self.entrada.desligar()
        if not era:
            return
        self._parar_pagina()
        self._gravar(ARQ_CMD, f"fechar\t{seq}")
        print(f"painel no jogo: fechado depois de {time.monotonic() - getattr(self, 'aberta_em', 0):.0f} s, {self.n_foto} fotos")

    def viva(self):
        """Com o painel aberto: o mod continua mostrando? (ele fecha sozinho na tela de abate, por exemplo)"""
        if not self.aberta:
            return False
        if not self.pronta():
            return False
        e = self._estado_mod()
        if len(e) >= 2 and e[0] == "fechada" and e[1] == str(self.seq):
            return False
        agora = time.monotonic()
        if agora - self.vivo_em >= VIVO_S:
            self.vivo_em = agora
            self._gravar(ARQ_CMD, f"vivo\t{self.seq}")
        return True

    def _foto(self, jpeg):
        with self.trava:
            if not self.filma or not jpeg:
                return
            self.n_foto += 1
            n, seq, lugar = self.n_foto, self.seq, self.lugar
        nome = f"ptela_{n % 4}.jpg"
        if self._gravar(nome, jpeg):
            self._gravar(ARQ_QUADRO, f"{seq}\t{n}\t{nome}\t{lugar[2]}\t{lugar[3]}")

    def _repassar(self):
        """Mouse, roda e teclas do Windows para a página, enquanto o painel está aberto."""
        while self.aberta:
            time.sleep(0.012)
            eventos = self.entrada.colher()
            with self.trava:
                lugar, jogo, pag = self.lugar, self.jogo, self.pag
            if not eventos or not lugar or not jogo or not pag:
                continue
            larg, alt = medida_pagina(lugar[2], lugar[3])
            for tipo, a, b, botao, dy in eventos:
                if not self.aberta:
                    break
                if tipo == "tecla":
                    self._tecla(pag, a, b)
                    continue
                x, y = (a - jogo[0] - lugar[0]) * larg / lugar[2], (b - jogo[1] - lugar[1]) * alt / lugar[3]
                dentro = 0 <= x < larg and 0 <= y < alt
                if tipo == "apertar" and not dentro:
                    if self.fechar_pedido:
                        self.fechar_pedido()               # clicou fora do painel: volta ao jogo
                    continue
                if tipo == "roda":
                    if dentro:
                        pag.mouse("roda", x, y, dy=-dy)
                elif dentro or pag.botoes:                 # arrastando, o mouse pode sair do painel
                    pag.mouse(tipo, min(max(x, 0), larg - 1), min(max(y, 0), alt - 1), botao)

    def _tecla(self, pag, vk, scan):
        if vk == 27:
            return pag.tecla(27, "Escape")
        if not self.escrevendo():
            if vk in (33, 34, 35, 36, 38, 40):             # rolar pelo teclado vale sempre
                pag.tecla(vk, TECLAS_NOME[vk])
            return
        if vk in TECLAS_NOME:
            return pag.tecla(vk, TECLAS_NOME[vk], "\r" if vk == 13 else "")
        letra = letra_da_tecla(vk, scan)
        if letra:
            pag.tecla(vk, letra, letra)

    # ---- mini-mapa
    def passo_mini(self, quer, canto="se", tam_fracao=0.22, hwnd_jogo=None):
        """Chamado algumas vezes por segundo: liga, desliga e mantém o mini-mapa do jogo."""
        m = self.mini
        if quer and self.disponivel() and not self.pronta():
            self.aquecer()
        quer = bool(quer and self.pronta() and self.pag_mini and self.pag_mini.viva() and self.disponivel())
        agora = time.monotonic()
        if not quer:
            if m["quer"]:
                m["quer"] = False
                self.pag_mini and self.pag_mini.viva() and self.pag_mini.filmar(False)
                self._gravar(ARQ_MINI, "0")
            return
        jogo = self.area(hwnd_jogo) if hwnd_jogo else None
        lado = max(200, round(jogo[3] * tam_fracao)) if jogo else (m["lado"] or 475)
        if lado != m["lado"] or canto != m["canto"] or not m["quer"]:
            m["lado"], m["canto"], m["quer"] = lado, canto, True
            self.pag_mini.tamanho(lado, lado)
            self.pag_mini.filmar(True)
            m["ult"] = 0
        if agora - m["ult"] >= BATE_S:                      # o mod precisa ver que o app continua aqui
            m["ult"], m["bate"] = agora, m["bate"] + 1
            self._linha_mini()

    def _linha_mini(self):
        m = self.mini
        if m["n"]:
            self._gravar(ARQ_MINI, f"{m['n']}\tpmini_{m['n'] % 3}.jpg\t{m['canto']}\t{m['lado']}\t{m['bate']}")

    def _foto_mini(self, jpeg):
        m = self.mini
        if not m["quer"] or not jpeg:
            return
        n = m["n"] + 1
        if self._gravar(f"pmini_{n % 3}.jpg", jpeg):
            m["n"] = n
            self._linha_mini()

    def desligar(self):
        """O app vai fechar: nada fica no jogo nem na memória."""
        try:
            self.fechar()
            self._gravar(ARQ_MINI, "0")
            self._largar()
        except Exception as e:
            print("painel no jogo (desligar):", repr(e))
