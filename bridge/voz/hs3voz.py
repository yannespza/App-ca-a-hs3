"""Conversar com o Earl por voz (02/12). Programa à parte do app (HS3Voz.exe), baixado quando você liga a opção.

Segure a tecla (N, que o jogo não usa) com o jogo na frente: bipe, você fala, solta: outro bipe. O Whisper (offline,
modelo "small") passa a fala para texto; o app do PC responde com os dados do jogo (como o chat do Earl) e a resposta
sai falada pela voz do Windows. O celular mostra a transcrição.

Fica na pasta AppData\\Local\\HS3Companion\\voz. O modelo de voz (~480 MB) é baixado uma vez na primeira vez que abre.
Fecha sozinho quando o app do PC fecha.
"""
import ctypes
import json
import os
import re
import sys
import threading
import time
import queue
import urllib.request
import winsound

APP = "http://127.0.0.1:" + (sys.argv[1] if len(sys.argv) > 1 else "8765")
PASTA = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DADOS = os.path.join(os.environ.get("LOCALAPPDATA") or PASTA, "HS3Companion", "voz")
MODELOS = os.path.join(DADOS, "modelos")
STATUS = os.path.join(DADOS, "status.json")
TAXA = 16000
if sys.stdout is None or sys.stderr is None:     # sem console (--noconsole): tudo vai para voz.log
    os.makedirs(DADOS, exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(DADOS, "voz.log"), "a", encoding="utf-8", buffering=1)
FILA_FALA = queue.Queue()      # a voz do Windows (COM) só é usada na linha principal: as respostas entram aqui

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def status(estado, msg=""):
    try:
        os.makedirs(DADOS, exist_ok=True)
        with open(STATUS + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"estado": estado, "msg": msg, "ts": time.time(), "pid": os.getpid()}, f, ensure_ascii=False)
        os.replace(STATUS + ".tmp", STATUS)
    except OSError:
        pass
    print(estado, msg, flush=True)


def api(caminho, corpo=None, timeout=20):
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(APP + caminho, data=dados, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def so_uma_vez():
    kernel32.CreateMutexW(None, False, "HS3Companion_Voz")
    return kernel32.GetLastError() != 183          # ERROR_ALREADY_EXISTS


def jogo_na_frente():
    """A janela da frente é do jogo (processo HS3*)? Assim a tecla não dispara quando você digita em outro lugar."""
    h = user32.GetForegroundWindow()
    if not h:
        return False
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    hp = kernel32.OpenProcess(0x1000, False, pid.value)
    if not hp:
        return False
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = ctypes.c_ulong(520)
        if not kernel32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n)):
            return False
        return os.path.basename(buf.value).lower().startswith("hs3")
    finally:
        kernel32.CloseHandle(hp)


class Fala:
    """Voz do Windows (SAPI), em português; de preferência masculina (o Earl)."""
    def __init__(self):
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        self.v = win32com.client.Dispatch("SAPI.SpVoice")
        escolha, pt = None, None
        vozes = self.v.GetVoices()
        for i in range(vozes.Count):
            d = vozes.Item(i).GetDescription()
            if "portug" in d.lower() or "brasil" in d.lower() or "brazil" in d.lower():
                pt = pt or vozes.Item(i)
                if "daniel" in d.lower():
                    escolha = vozes.Item(i)
        if escolha or pt:
            self.v.Voice = escolha or pt
        self.v.Rate = 2                       # um pouco mais rápido que o normal

    def falar(self, texto):
        self.v.Speak(texto, 1 | 2)            # assíncrono e cortando o que estiver falando

    def parar(self):
        self.v.Speak("", 1 | 2)


def carregar_modelo():
    from faster_whisper import WhisperModel
    os.makedirs(MODELOS, exist_ok=True)
    pronto = os.path.join(MODELOS, "pronto_small.txt")
    if not os.path.exists(pronto):
        status("baixando", "Baixando o modelo de voz (~480 MB, só na primeira vez)…")
    m = WhisperModel("small", device="cpu", compute_type="int8", download_root=MODELOS, cpu_threads=4)
    open(pronto, "w").close()
    return m


def main():
    if not so_uma_vez():
        return
    status("abrindo", "Abrindo a voz do Earl…")
    try:
        import numpy as np
        import sounddevice as sd
        modelo = carregar_modelo()
        fala = Fala()
    except Exception as e:
        status("erro", f"Não deu para abrir a voz: {e}")
        time.sleep(5)
        return
    cfg = {"vk": 0x4E, "tecla": "N", "prompt": ""}
    falhas, ultimo_cfg = 0, 0
    status("pronto", "Segure N no jogo e fale com o Earl.")
    gravando, blocos, inicio = False, [], 0
    stream = None

    def recebe(indata, frames, t, st):
        blocos.append(indata.copy())

    while True:
        agora = time.time()
        if agora - ultimo_cfg > 10:
            ultimo_cfg = agora
            try:
                c = api("/api/voz_config", timeout=5)
                if not c.get("ligado"):
                    status("parado", "Voz desligada nos Ajustes.")
                    return
                cfg.update(c)
                falhas = 0
            except Exception:
                falhas += 1
                if falhas >= 6:            # o app do PC fechou: fecha junto
                    return
        try:
            while True:
                fala.falar(FILA_FALA.get_nowait())
        except queue.Empty:
            pass
        apertada = bool(user32.GetAsyncKeyState(int(cfg["vk"])) & 0x8000)
        if apertada and not gravando and jogo_na_frente():
            gravando, inicio = True, agora
            blocos.clear()
            try:
                fala.parar()
            except Exception:
                pass
            winsound.Beep(1046, 80)
            try:
                stream = sd.InputStream(samplerate=TAXA, channels=1, dtype="float32", callback=recebe)
                stream.start()
            except Exception as e:
                gravando = False
                status("erro", f"Microfone: {e}")
        elif not apertada and gravando:
            gravando = False
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
            winsound.Beep(784, 80)
            if agora - inicio < 0.4 or not blocos:
                continue
            audio = np.concatenate(blocos)[:, 0]
            threading.Thread(target=responder, args=(modelo, audio, cfg.get("prompt") or ""), daemon=True).start()
        time.sleep(0.03)


_ocupado = threading.Lock()


def aviso(texto):
    """Frase curta (não entendi, erro): a janela do app no PC fala; sem ela, a voz do Windows."""
    try:
        r = api("/api/voz_aviso", {"texto": texto}, timeout=10)
        if r.get("falar_pc"):
            return
        texto = r.get("fala") or texto
    except Exception:
        pass
    FILA_FALA.put(texto)


def responder(modelo, audio, prompt):
    if not _ocupado.acquire(blocking=False):
        return
    try:
        segs, _ = modelo.transcribe(audio, language="pt", beam_size=1, initial_prompt=prompt or None,
                                    condition_on_previous_text=False, vad_filter=False)
        texto = " ".join(s.text.strip() for s in segs).strip()
        texto = re.sub(r"^\s*(earl|ei earl|e aí earl)[,!.]?\s*", "", texto, flags=re.I)
        if len(texto) < 3:
            aviso("Não entendi. Fala de novo.")
            return
        r = api("/api/chat", {"texto": texto, "voz": True}, timeout=30)
        if not r.get("falar_pc"):      # a janela do app no PC fala com a voz masculina dos avisos; sem ela, a do Windows
            FILA_FALA.put(r.get("fala") or r.get("resposta") or "Não sei.")
    except Exception as e:
        print("resposta:", e, flush=True)
        aviso("Deu um problema aqui, tenta de novo.")
    finally:
        _ocupado.release()


if __name__ == "__main__":
    main()
