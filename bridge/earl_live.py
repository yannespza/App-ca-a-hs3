"""21/12 9h01 (usuário: "Faça a mesma coisa do app do engenheiro, se ele perder a conexão, religue pra sempre estar
disponível na hora. E as respostas serem sempre bem rápidas.")

Earl ao vivo: uma conexão aberta o tempo todo com o Gemini Live (WebSocket), como o app do engenheiro do AMS2. Segurou a
tecla: o áudio vai sendo enviado enquanto você fala; soltou: o Earl responde com a voz dele (fala do próprio Gemini,
voz "Charon"), que começa a tocar assim que chega. Caiu a conexão (ou o Google pediu para trocar, "goAway"): liga de
novo sozinho, continuando a mesma conversa (sessionResumption). Só biblioteca padrão (WebSocket escrito aqui).
"""
import array
import base64
import json
import os
import random
import socket
import ssl
import struct
import threading
import time

import gemini_uso

HOST = "generativelanguage.googleapis.com"
CAMINHO = "/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key="
# o do engenheiro (já funcionando com a chave do usuário) primeiro; o estável de reserva
MODELOS_LIVE = ("gemini-3.1-flash-live-preview", "gemini-3.8-live")
VOZ = "Charon"
TAXA_SAIDA = 24000


MARCA_RECADO = "[RECADO DO APP]"
# 21/12 14h42 (teste no jogo): com a tecla apertada e ninguém falando, o Earl disse em voz alta "AVISO DO APP PARA FALAR:"
# e inventou um aviso de urso. Fala que começa assim numa pergunta é cortada e não é guardada.
FALA_PROIBIDA = ("aviso do app", "recado do app", "dados do app")


def fala_proibida(texto):
    t = "".join(c for c in str(texto or "").lower() if c.isalnum() or c == " ").strip()
    return any(t.startswith(m) for m in FALA_PROIBIDA)


class Fechado(Exception):
    pass


def _ctx_ssl():
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


class WS:
    """WebSocket (cliente) mínimo: TLS, handshake, frames de texto/binário, ping/pong e fechamento."""

    def __init__(self, host, caminho, timeout=15):
        bruto = socket.create_connection((host, 443), timeout=timeout)
        self.s = _ctx_ssl().wrap_socket(bruto, server_hostname=host)
        chave = base64.b64encode(os.urandom(16)).decode()
        pedido = (f"GET {caminho} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\nUser-Agent: HS3Companion\r\n\r\n")
        self.s.sendall(pedido.encode())
        cab = b""
        while b"\r\n\r\n" not in cab:
            pedaco = self.s.recv(4096)
            if not pedaco:
                raise Fechado("o servidor fechou no aperto de mão")
            cab += pedaco
            if len(cab) > 65536:
                raise Fechado("resposta do aperto de mão grande demais")
        cab, self.sobra = cab.split(b"\r\n\r\n", 1)
        linha = cab.split(b"\r\n", 1)[0].decode("latin-1")
        if " 101 " not in linha + " ":
            raise Fechado(f"o servidor recusou a conexão ({linha.strip()})")
        self.trava = threading.Lock()
        self.s.settimeout(None)

    def _ler(self, n):
        out = b""
        if self.sobra:
            out, self.sobra = self.sobra[:n], self.sobra[n:]
        while len(out) < n:
            p = self.s.recv(n - len(out))
            if not p:
                raise Fechado("conexão caiu")
            out += p
        return out

    def enviar(self, dados, op=1):
        if isinstance(dados, str):
            dados = dados.encode("utf-8")
        n = len(dados)
        cab = bytes([0x80 | op])
        if n < 126:
            cab += bytes([0x80 | n])
        elif n < 65536:
            cab += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            cab += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mascara = os.urandom(4)
        if n:
            m = (mascara * (n // 4 + 1))[:n]
            dados = (int.from_bytes(dados, "big") ^ int.from_bytes(m, "big")).to_bytes(n, "big")
        with self.trava:
            self.s.sendall(cab + mascara + dados)

    def receber(self):
        """Próxima mensagem (bytes). Responde ping sozinho. Fechado no fim."""
        partes = []
        while True:
            b1, b2 = self._ler(2)
            op, fim = b1 & 0x0F, b1 & 0x80
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._ler(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._ler(8))[0]
            masc = self._ler(4) if b2 & 0x80 else None
            dados = self._ler(n) if n else b""
            if masc:
                dados = bytes(c ^ masc[i % 4] for i, c in enumerate(dados))
            if op == 8:
                cod = struct.unpack(">H", dados[:2])[0] if len(dados) >= 2 else None
                try:
                    self.enviar(dados[:2], op=8)
                except Exception:
                    pass
                raise Fechado(f"fechada pelo servidor ({cod}: {dados[2:].decode('utf-8', 'replace')})")
            if op == 9:
                self.enviar(dados, op=10)
                continue
            if op == 10:
                continue
            partes.append(dados)
            if fim:
                return b"".join(partes)

    def fechar(self):
        try:
            self.enviar(struct.pack(">H", 1000), op=8)
        except Exception:
            pass
        try:
            self.s.close()
        except Exception:
            pass


VOLUME_PADRAO = 60                 # 21/12 19h37 (usuário: "Tá muito alto"): 100 = o som como vem do Gemini
AMOSTRA_BYTES = TAXA_SAIDA * 2 * 5  # 5 s da última fala, para o botão Ouvir dos Ajustes


def volume_pct(v):
    """O volume guardado na configuração → 0 a 100 (sem valor ou valor estranho = padrão)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return VOLUME_PADRAO
    return int(max(0, min(100, v)))


def com_volume(pcm, pct):
    """PCM 16 bits com o volume pedido. A curva é ao quadrado: o ouvido percebe 50 % como perto da metade."""
    pct = volume_pct(pct)
    if pct >= 100 or not pcm:
        return pcm
    ganho = (pct / 100.0) ** 2
    fim = len(pcm) // 2 * 2
    a = array.array("h")
    a.frombytes(pcm[:fim])
    return array.array("h", [int(x * ganho) for x in a]).tobytes() + pcm[fim:]


class AltoFalante:
    """Toca PCM 16 bits mono pelo winmm (waveOut), pedaço por pedaço, assim que chega."""

    def __init__(self, taxa=TAXA_SAIDA):
        import ctypes
        from ctypes import wintypes
        self.ct = ctypes
        # 21/12 19h27: ligação própria com o winmm. Com a compartilhada (ctypes.windll), abrir um 2º alto-falante (a narração)
        # trocava os tipos do 1º, e a voz do Earl ficava muda até a conexão ser refeita.
        w = self.w = ctypes.WinDLL("winmm")

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD), ("nSamplesPerSec", wintypes.DWORD),
                        ("nAvgBytesPerSec", wintypes.DWORD), ("nBlockAlign", wintypes.WORD),
                        ("wBitsPerSample", wintypes.WORD), ("cbSize", wintypes.WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                        ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t), ("dwFlags", wintypes.DWORD),
                        ("dwLoops", wintypes.DWORD), ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]
        self.WAVEHDR = WAVEHDR
        w.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.UINT, ctypes.POINTER(WAVEFORMATEX),
                                  ctypes.c_size_t, ctypes.c_size_t, wintypes.DWORD]
        for nome in ("waveOutPrepareHeader", "waveOutUnprepareHeader", "waveOutWrite"):
            getattr(w, nome).argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), wintypes.UINT]
        for nome in ("waveOutReset", "waveOutClose"):
            getattr(w, nome).argtypes = [ctypes.c_void_p]
        self.fmt = WAVEFORMATEX(1, 1, taxa, taxa * 2, 2, 16, 0)
        self.h = ctypes.c_void_p()
        r = w.waveOutOpen(ctypes.byref(self.h), 0xFFFFFFFF, ctypes.byref(self.fmt), 0, 0, 0)
        if r != 0:
            raise OSError(f"alto-falante não abriu (winmm {r})")
        self.fila = []
        self.trava = threading.Lock()

    def _limpar(self):
        ct = self.ct
        resta = []
        for hdr, buf in self.fila:
            if hdr.dwFlags & 1:                                   # WHDR_DONE
                self.w.waveOutUnprepareHeader(self.h, ct.byref(hdr), ct.sizeof(hdr))
            else:
                resta.append((hdr, buf))
        self.fila = resta

    def tocar(self, pcm):
        if not pcm:
            return
        ct = self.ct
        with self.trava:
            self._limpar()
            buf = ct.create_string_buffer(pcm, len(pcm))
            hdr = self.WAVEHDR()
            hdr.lpData = ct.cast(buf, ct.c_void_p)
            hdr.dwBufferLength = len(pcm)
            self.w.waveOutPrepareHeader(self.h, ct.byref(hdr), ct.sizeof(hdr))
            self.w.waveOutWrite(self.h, ct.byref(hdr), ct.sizeof(hdr))
            self.fila.append((hdr, buf))

    def tocando(self):
        with self.trava:
            self._limpar()
            return bool(self.fila)

    def parar(self):
        with self.trava:
            try:
                self.w.waveOutReset(self.h)
            except Exception:
                pass
            self._limpar()

    def fechar(self):
        self.parar()
        try:
            self.w.waveOutClose(self.h)
        except Exception:
            pass


class EarlLive:
    """Sessão do Gemini Live sempre ligada. Use pronto(), pergunta_voz_* e pergunta_texto(). Chama ao_responder(pergunta,
    resposta, origem) no fim de cada resposta."""
    vez = 0                                      # número da fala do jogador (a compra só é confirmada em outra fala)
    funcoes = ()
    ao_agir = None

    def __init__(self, chave, sistema, ao_responder, log=print, tocar=True, modelos=MODELOS_LIVE, voz=VOZ,
                 funcoes=None, ao_agir=None):
        self.chave, self.sistema, self.ao_responder, self.log = chave, sistema, ao_responder, log
        self.tocar_voz, self.modelos, self.voz = tocar, list(modelos), voz
        self.ws = None
        self._pronto = threading.Event()
        self.parar_ = False
        self.handle = None
        self.modelo_i = 0
        self.erro = None
        self.alto = None
        self.volume = lambda: VOLUME_PADRAO      # quem cria a sessão liga ao controle dos Ajustes
        self.amostra = b""
        self.funcoes = funcoes or []             # 22/12: ações que o Earl pode fazer (earl_acoes.FUNCOES)
        self.ao_agir = ao_agir                   # ao_agir(nome, args, vez, fala, sozinha) → dict da resposta
        self._turno = {"pergunta": "", "resposta": "", "origem": None, "fim": threading.Event(), "inicio": 0}
        self._trava = threading.Lock()
        self.ultimo_ping = time.time()
        self.conectado_em = None
        self.trocar = False
        self.manter = "vazio"            # o que mantém a sessão acordada: "vazio", "audio" ou "nada" (Ajustes avançados)
        self.ao_cortar = lambda origem: None     # chamado quando uma resposta é cortada (o app avisa o caçador)
        self.quedas = []                 # horas das últimas quedas (para o registro não encher e para medir)
        self.thread = threading.Thread(target=self._laco, daemon=True)
        self.thread.start()

    # --- estado
    def pronto(self):
        return self._pronto.is_set() and self.ws is not None

    def modelo(self):
        return self.modelos[self.modelo_i % len(self.modelos)]

    def falando(self):
        """Há resposta do Earl em andamento ou ainda saindo pelo alto-falante (a narração da história espera)."""
        t = self._turno
        try:
            return bool(t.get("origem") and not t["fim"].is_set()) or bool(self.alto and self.alto.tocando())
        except Exception:
            return False

    def parar(self):
        self.parar_ = True
        self._pronto.clear()
        if self.ws:
            self.ws.fechar()
        if self.alto:
            self.alto.fechar()
            self.alto = None

    # --- conexão (religa sozinha)
    def _laco(self):
        espera = 1
        while not self.parar_:
            t0 = time.time()
            try:
                self._conectar()
                self._ler()
            except Exception as e:
                self.erro = str(e)
                durou = time.time() - t0
                self.quedas = (self.quedas + [time.time()])[-20:]
                self.log(f"Earl ao vivo: {e} (durou {durou:.0f} s)")
                txt = str(e).lower()
                if "quota" in txt or "exceeded" in txt or "resource_exhausted" in txt or "resource exhausted" in txt:
                    gemini_uso.registrar_ao_vivo("cota")
                if self.manter != "nada" and durou < 45 and ("invalid" in txt or "1007" in txt or "precondition" in txt):
                    self.manter = "nada"                # o servidor não gostou: volta a só religar
                    self.log("Earl ao vivo: sem manutenção da sessão daqui em diante")
                if self.handle and "1008" in txt and "expired" in txt:
                    # 02/01/2027: a conversa guardada venceu no Google, e religar com ela caía em 1 s, sem parar (1.168 vezes na noite de
                    # 31/12, com o Earl mudo até fechar o app). Começa uma conversa nova
                    self.handle, espera = None, 0
                    self.log("Earl ao vivo: a conversa guardada venceu; começando outra")
                elif durou > 30:
                    espera = 0                          # caiu depois de um bom tempo ligada: religa na hora
                if time.time() - t0 < 5 and ("model" in txt or "not found" in txt or "not supported" in txt):
                    self.modelo_i += 1                  # o modelo não aceitou: tenta o próximo
                    self.handle = None
            finally:
                self._pronto.clear()
                if self.ws:
                    self.ws.fechar()
                self.ws = None
                self._fim_turno(cortado=True)
            if self.parar_:
                break
            if self.trocar:                             # goAway: liga de novo na hora
                self.trocar = False
                continue
            if espera:
                time.sleep(espera + random.random())
            espera = min(max(espera, 1) * 2, 30)

    def _conectar(self):
        self.ws = WS(HOST, CAMINHO + self.chave)
        setup = {"model": "models/" + self.modelo(),
                 "generationConfig": {"responseModalities": ["AUDIO"],
                                      "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voz}},
                                                       "languageCode": "pt-BR"}},
                 "systemInstruction": {"parts": [{"text": self.sistema}]},
                 "realtimeInputConfig": {"automaticActivityDetection": {"disabled": True}},
                 "inputAudioTranscription": {}, "outputAudioTranscription": {},
                 "contextWindowCompression": {"slidingWindow": {}},
                 "sessionResumption": {"handle": self.handle} if self.handle else {}}
        if self.funcoes and self.ao_agir:
            setup["tools"] = [{"functionDeclarations": self.funcoes}]
        self.ws.enviar(json.dumps({"setup": setup}))
        threading.Thread(target=self._vigia, args=(self.ws,), daemon=True).start()

    def _vigia(self, ws):
        """A cada 20 s: um ping (conexão morta é descoberta antes de você precisar dela) e, parado, um instante de
        silêncio (21/12 9h50: sem nada chegando, o Google fechava a sessão por inatividade a cada minuto e meio)."""
        jeitos = {"audio": json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(bytes(3200)).decode("ascii"),
                                                                    "mimeType": "audio/pcm;rate=16000"}}}),
                  "vazio": json.dumps({"clientContent": {"turns": [], "turnComplete": False}})}
        while not self.parar_ and self.ws is ws:
            time.sleep(20)
            if self.ws is not ws:
                break
            if self._turno["origem"] and time.time() - self._turno["inicio"] > 45:
                self._fim_turno(cortado=True)           # turno que nunca fechou não prende a sessão
            try:
                ws.enviar(b"hs3", op=9)
                if jeitos.get(self.manter) and self._pronto.is_set() and not self._turno["origem"]:
                    ws.enviar(jeitos[self.manter])
            except Exception:
                try:
                    ws.s.close()
                except Exception:
                    pass
                break

    def _ler(self):
        while not self.parar_:
            bruto = self.ws.receber()
            try:
                m = json.loads(bruto.decode("utf-8"))
            except ValueError:
                continue
            if "setupComplete" in m:
                self.erro = None
                self.conectado_em = time.time()
                self._pronto.set()
                gemini_uso.registrar_ao_vivo("conexao")
                self.log(f"Earl ao vivo: conectado ({self.modelo()})")
            sr = m.get("sessionResumptionUpdate")
            if sr and sr.get("resumable") and sr.get("newHandle"):
                self.handle = sr["newHandle"]
            if "goAway" in m:
                self.log("Earl ao vivo: o Google pediu para trocar a conexão; ligando de novo")
                self.trocar = True
                if not self._turno["origem"]:
                    raise Fechado("troca de conexão (goAway)")
            if m.get("toolCall"):
                self._agir(m["toolCall"])
            sc = m.get("serverContent")
            if sc:
                self._conteudo(sc)

    def _agir(self, tc):
        """O Earl pediu uma ação: faz fora da leitura da conexão e devolve o resultado (ele só fala depois disso)."""
        t, ws = self._turno, self.ws
        chamadas = tc.get("functionCalls") or []
        t["agindo"] = t.get("agindo", 0) + 1
        t["gerou"] = None                               # a resposta de verdade ainda vem: o turno não fecha agora

        def rodar():
            respostas = []
            fim = time.time() + 0.8                      # a escrita do que foi dito às vezes chega um instante depois da ação
            while t.get("origem") == "tecla" and not t["pergunta"].strip() and time.time() < fim:
                time.sleep(0.05)
            for c in chamadas:
                if t.get("origem") in ("tecla", "app") and self.ao_agir:
                    try:
                        r = self.ao_agir(c.get("name"), c.get("args") or {}, t.get("vez"), t["pergunta"], len(chamadas) == 1)
                    except Exception as e:
                        self.log(f"Earl ao vivo: ação {c.get('name')}: {e!r}")
                        r = {"ok": False, "falar": "Não consegui fazer isso agora."}
                    if r.get("falar"):
                        t.setdefault("fez", []).append(r["falar"])
                else:
                    r = {"ok": False, "falar": "Sem ordem do jogador: não faça nada."}
                respostas.append({"id": c.get("id"), "name": c.get("name"), "response": {k: v for k, v in r.items() if v is not None}})
            t["agindo"] -= 1
            try:
                ws.enviar(json.dumps({"toolResponse": {"functionResponses": respostas}}))
            except Exception as e:
                self.log(f"Earl ao vivo: resposta da ação não foi enviada: {e!r}")
        threading.Thread(target=rodar, daemon=True).start()

    def _conteudo(self, sc):
        t = self._turno
        if sc.get("interrupted") and self.alto:
            self.alto.parar()
        for p in ((sc.get("modelTurn") or {}).get("parts") or []):
            d = p.get("inlineData") or {}
            if d.get("data") and not t.get("som") and t["origem"]:
                t["som"] = time.time() - t["inicio"]
            if d.get("data") and str(d.get("mimeType", "")).startswith("audio/") and self.tocar_voz and not t.get("cortada"):
                try:
                    if self.alto is None:
                        self.alto = AltoFalante()
                    pcm = base64.b64decode(d["data"])
                    if not t.get("amostrou"):
                        t["amostrou"], self.amostra = True, b""
                    if len(self.amostra) < AMOSTRA_BYTES:
                        self.amostra += pcm
                    self.alto.tocar(com_volume(pcm, self.volume()))
                except Exception as e:
                    self.log(f"Earl ao vivo: som: {e}")
        if (sc.get("inputTranscription") or {}).get("text"):
            t["pergunta"] += sc["inputTranscription"]["text"]
        if (sc.get("outputTranscription") or {}).get("text"):
            t["resposta"] += sc["outputTranscription"]["text"]
            if t["origem"] and not t.get("cortada") and fala_proibida(t["resposta"]):
                t["cortada"] = True                     # leu a etiqueta em voz alta (e, na pergunta, inventou): cala
                self.log(f"Earl ao vivo: fala cortada ({t['origem']}): {t['resposta'][:80]!r}")
                if self.alto:
                    self.alto.parar()
        if sc.get("generationComplete") and t["origem"] and not t.get("gerou") and not t.get("agindo"):
            # 21/12 10h: às vezes o "turnComplete" não vem; 4 s depois de a resposta estar pronta o turno fecha sozinho
            t["gerou"] = time.time() - t["inicio"]
            threading.Timer(4.0, lambda tt=t, g=t["gerou"]: self._fim_turno() if self._turno is tt and tt["origem"] and tt.get("gerou") == g
                            and not tt.get("agindo") else None).start()
        if sc.get("turnComplete"):
            if t.get("agindo"):
                return                                  # ainda fazendo o que foi pedido: a fala vem depois
            if t["origem"] and not (t.get("som") or t["resposta"] or t.get("gerou")):
                return                                  # aviso atrasado da resposta anterior: não fecha a pergunta nova
            self._fim_turno()
            if self.trocar:
                raise Fechado("troca de conexão (goAway)")

    def _fim_turno(self, cortado=False):
        t = self._turno
        if not t["origem"]:
            return
        perg, resp, orig = t["pergunta"].strip(), t["resposta"].strip(), t["origem"]
        self.log(f"Earl ao vivo: começou a falar em {t.get('som') or 0:.1f} s; resposta pronta em {t.get('gerou') or 0:.1f} s; "
                 f"turno fechado em {time.time() - t['inicio']:.1f} s"
                 + (" (cortada)" if cortado else ""))
        if resp or t.get("som"):
            gemini_uso.registrar_ao_vivo("fala")
        if t.get("cortada"):
            t["som"] = None                             # para o aviso cair na voz do Windows (earl_falar_aviso)
        t["origem"] = None
        t["fim"].set()
        if t.get("cortada"):
            if orig != "aviso":
                try:
                    self.ao_cortar(orig)
                except Exception as e:
                    self.log(f"Earl ao vivo: aviso de fala cortada: {e}")
            return
        if resp:
            try:
                self.ao_responder(perg, resp, orig)
            except Exception as e:
                self.log(f"Earl ao vivo: guardar resposta: {e}")

    def _novo_turno(self, origem, pergunta=""):
        if self.alto:
            self.alto.parar()                           # perguntou de novo: corta a fala anterior
        if origem != "aviso":
            self.vez += 1
        self._turno = {"pergunta": pergunta, "resposta": "", "origem": origem, "fim": threading.Event(), "inicio": time.time(), "som": None, "gerou": None,
                       "cortada": False, "vez": self.vez}
        return self._turno

    def _dados(self, contexto_txt, extra=None):
        turns = [{"role": "user", "parts": [{"text": "DADOS DO APP (JSON atualizado agora; não responda a esta mensagem, "
                                                     "use na próxima pergunta):\n" + contexto_txt}]}]
        if extra:
            turns.append({"role": "user", "parts": [{"text": extra}]})
        return {"clientContent": {"turns": turns, "turnComplete": bool(extra)}}

    # --- aviso do app dito pelo Earl (21/12)
    def aviso(self, texto):
        """Manda o aviso para o Earl dizer com as palavras dele. → o turno (para esperar o fim) ou None se está ocupado."""
        with self._trava:
            if self._turno["origem"] or not self.pronto():
                return None
            t = self._novo_turno("aviso", texto)
            self.ws.enviar(json.dumps({"clientContent": {"turns": [{"role": "user", "parts": [
                {"text": MARCA_RECADO + " " + texto}]}], "turnComplete": True}}))
            return t

    # --- perguntar pela voz (tecla)
    def voz_inicio(self, contexto_txt):
        with self._trava:
            self._novo_turno("tecla")
            self.ws.enviar(json.dumps(self._dados(contexto_txt)))
            self.ws.enviar(json.dumps({"realtimeInput": {"activityStart": {}}}))

    def voz_audio(self, pcm):
        if pcm:
            self.ws.enviar(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(pcm).decode("ascii"),
                                                                   "mimeType": "audio/pcm;rate=16000"}}}))

    def voz_fim(self):
        self._turno["inicio"] = time.time()
        self.ws.enviar(json.dumps({"realtimeInput": {"activityEnd": {}}}))

    # --- perguntar por escrito (app)
    def texto(self, contexto_txt, pergunta, esperar=25, origem="app", mostrar=None):
        """mostrar: o que fica guardado como pergunta na conversa (o toque de "comenta o tiro" manda um texto comprido)."""
        with self._trava:
            t = self._novo_turno(origem, mostrar or pergunta)
            self.ws.enviar(json.dumps(self._dados(contexto_txt, "PERGUNTA DO JOGADOR: " + pergunta)))
        if not t["fim"].wait(esperar) and self._turno is t:
            self._fim_turno(cortado=True)               # não fechou sozinho: fecha aqui para a sessão não ficar presa
        return None if t.get("cortada") else (t["resposta"].strip() or None)
