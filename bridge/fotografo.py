"""Fotógrafo da ficha: um Edge (ou Chrome) sem janela, sempre aberto, que tira a "foto" da ficha do animal
em ~0,2 s pelo protocolo de depuração do navegador (DevTools). A foto vai para dentro do jogo (Scripts\\card.lua).

Sem bibliotecas de fora: o websocket é feito à mão (só o que o DevTools precisa).
"""
import base64
import json
import os
import socket
import struct
import subprocess
import threading
import time
import urllib.request


class _WS:
    def __init__(self, url, timeout=10):
        assert url.startswith("ws://")
        resto = url[5:]
        hostporta, caminho = resto.split("/", 1)
        host, porta = hostporta.split(":")
        self.s = socket.create_connection((host, int(porta)), timeout=timeout)
        chave = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET /{caminho} HTTP/1.1\r\nHost: {hostporta}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.s.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            parte = self.s.recv(4096)
            if not parte:
                raise ConnectionError("websocket fechado no aperto de mão")
            resp += parte
        if b" 101 " not in resp.split(b"\r\n", 1)[0]:
            raise ConnectionError("websocket recusado")
        self.buf = resp.split(b"\r\n\r\n", 1)[1]

    def enviar(self, texto):
        dados = texto.encode("utf-8")
        cab = bytearray([0x81])
        n = len(dados)
        if n < 126:
            cab.append(0x80 | n)
        elif n < 65536:
            cab.append(0x80 | 126); cab += struct.pack(">H", n)
        else:
            cab.append(0x80 | 127); cab += struct.pack(">Q", n)
        mascara = os.urandom(4)
        cab += mascara
        self.s.sendall(bytes(cab) + bytes(b ^ mascara[i % 4] for i, b in enumerate(dados)))

    def _ler(self, n):
        while len(self.buf) < n:
            parte = self.s.recv(65536)
            if not parte:
                raise ConnectionError("websocket fechado")
            self.buf += parte
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def receber(self):
        partes = []
        while True:
            b1, b2 = self._ler(2)
            fim, op = b1 & 0x80, b1 & 0x0F
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._ler(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._ler(8))[0]
            if b2 & 0x80:
                m = self._ler(4); dados = bytes(b ^ m[i % 4] for i, b in enumerate(self._ler(n)))
            else:
                dados = self._ler(n)
            if op == 8:
                raise ConnectionError("websocket fechado pelo navegador")
            if op == 9:           # ping -> pong
                continue
            partes.append(dados)
            if fim:
                return b"".join(partes).decode("utf-8", "replace")

    def fechar(self):
        try:
            self.s.close()
        except OSError:
            pass


class Fotografo:
    PORTA_DEBUG = 9337

    def __init__(self, exe, perfil, url_base, env=None):
        self.exe, self.perfil, self.url_base, self.env = exe, perfil, url_base, env
        self.proc, self.ws, self.n = None, None, 0
        self.lock = threading.Lock()

    def _abrir(self):
        self.fechar()
        self.proc = subprocess.Popen(
            [self.exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--no-first-run",
             "--no-default-browser-check", "--no-proxy-server", f"--user-data-dir={self.perfil}", f"--remote-debugging-port={self.PORTA_DEBUG}",
             "--remote-allow-origins=*", "--force-device-scale-factor=1", "--window-size=900,1100",
             "--default-background-color=00000000"] + ([] if os.name == "nt" else ["--no-sandbox", "--disable-dev-shm-usage"] + os.environ.get("HS3_CHROME_EXTRA", "").split())
            + [f"{self.url_base}/cartao?id=carregando"],
            env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        url = None
        for _ in range(130):
            time.sleep(0.15)
            try:
                sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 127.0.0.1 nunca por proxy
                with sem_proxy.open(f"http://127.0.0.1:{self.PORTA_DEBUG}/json", timeout=1) as r:
                    alvos = json.loads(r.read().decode())
                url = next((a["webSocketDebuggerUrl"] for a in alvos if a.get("type") == "page" and "/cartao" in (a.get("url") or "")), None)
                if url:
                    break
            except Exception:
                pass
        if not url:
            raise RuntimeError("navegador do fotógrafo não respondeu")
        self.ws = _WS(url)
        self._cmd("Emulation.setDefaultBackgroundColorOverride", {"color": {"r": 0, "g": 0, "b": 0, "a": 0}})
        self._cmd("Runtime.enable", {})
        # espera a página da ficha terminar de carregar (scripts e fontes)
        for _ in range(60):
            r = self._cmd("Runtime.evaluate", {"expression": "typeof fichaAnimal === 'function' && document.readyState === 'complete'",
                                               "returnByValue": True})
            if (r.get("result") or {}).get("value") is True:
                break
            time.sleep(0.1)

    def _cmd(self, metodo, params, espera=10):
        self.n += 1
        meu = self.n
        self.ws.enviar(json.dumps({"id": meu, "method": metodo, "params": params}))
        limite = time.time() + espera
        while time.time() < limite:
            msg = json.loads(self.ws.receber())
            if msg.get("id") == meu:
                if "error" in msg:
                    raise RuntimeError(f"{metodo}: {msg['error']}")
                return msg.get("result") or {}
        raise TimeoutError(metodo)

    def foto(self, animal, destino):
        """Desenha a ficha do animal (dict igual ao do mapa) e salva PNG com fundo transparente. True se deu certo."""
        with self.lock:
            for tentativa in range(2):
                try:
                    if not self.ws or not self.proc or self.proc.poll() is not None:
                        self._abrir()
                    js = ("(async () => { const a = " + json.dumps(animal, ensure_ascii=False) + ";"
                          " document.getElementById('c').innerHTML = a.carregando ? fichaCarregando() : fichaAnimal(a);"
                          " await document.fonts.ready; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));"
                          " const r = document.querySelector('#c').getBoundingClientRect();"
                          " return JSON.stringify({x: r.x, y: r.y, w: r.width, h: r.height}); })()")
                    res = self._cmd("Runtime.evaluate", {"expression": js, "awaitPromise": True, "returnByValue": True})
                    if "exceptionDetails" in res:
                        raise RuntimeError("ficha: " + json.dumps(res["exceptionDetails"])[:300])
                    v = res["result"].get("value")
                    caixa = json.loads(v) if isinstance(v, str) else v
                    img = self._cmd("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True, "clip": {
                        "x": caixa["x"], "y": caixa["y"], "width": caixa["w"], "height": caixa["h"], "scale": 1}})
                    tmp = destino + ".tmp"
                    with open(tmp, "wb") as f:
                        f.write(base64.b64decode(img["data"]))
                    os.replace(tmp, destino)       # o mod nunca lê arquivo pela metade
                    return True
                except Exception as e:
                    print("fotógrafo:", e)
                    self.fechar()
            return False

    def fechar(self):
        if self.ws:
            self.ws.fechar()
        self.ws = None
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(5)
            except Exception:
                try:
                    self.proc.kill()
                except OSError:
                    pass
        self.proc = None
