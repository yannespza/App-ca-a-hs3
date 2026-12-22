"""Narração da história pelo Gemini (21/12/2026; o usuário escolheu "narração da história" entre os usos da chave).

As telas de texto da história (prólogo, abertura e fim de capítulo, "o que você descobriu") e a missão aberta são lidas em
voz alta, com uma voz para o narrador e outra para cada personagem. Quem fala é um modelo de voz do Gemini (TTS), com a
chave que o usuário já pôs em Ajustes › Pergunte ao Earl.

- Cada texto gasta a chave UMA vez: o áudio fica guardado no PC (pasta narracao, fora do OneDrive) e é reaproveitado.
- Sem chave, sem internet ou sem cota: não há voz e tudo segue como antes (o card e a tela aparecem do mesmo jeito).
- A voz nunca atrasa o card do jogo: se o áudio ainda não estiver pronto, o card sai sem voz e o áudio fica para o "Ouvir".
"""
import base64
import hashlib
import io
import json
import os
import threading
import time
import urllib.error
import urllib.request
import wave

import gemini_uso

URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
# O melhor primeiro (o áudio fica guardado, então vale a qualidade); a cota grátis é por modelo: sem cota em um, vai o outro.
MODELOS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview")
MODELOS_LEVES = MODELOS[1:] + MODELOS[:1]      # agradecimento dos contratos: a cota do melhor fica para a história
ESPERA_S = 70                  # um pedido de voz (texto longo leva mais)
TOTAL_S = 150
CACHE_MB = 100                 # a pasta de áudios não passa disso: os mais antigos saem
VERSAO_VOZ = 1                 # mudou voz ou jeito de falar: os áudios guardados deixam de valer
TAXA = 24000

# Uma voz por personagem. O Earl usa a mesma voz das respostas faladas dele (earl_live.VOZ).
VOZES = {"narrador": "Algieba", "earl": "Charon", "guarda": "Orus", "acougueiro": "Algenib", "atirador": "Puck",
         "adestrador": "Umbriel", "walter": "Iapetus"}
ESTILOS = {
    "narrador": "Brazilian Portuguese narrator of a quiet mystery in the mountains: warm, unhurried, low voice, short pauses between sentences",
    "earl": "old hunter from the mountains, Brazilian Portuguese: gruff, calm, few words, tired but kind",
    "guarda": "park ranger, Brazilian Portuguese: firm, dry, measured, says only what is needed",
    "acougueiro": "village butcher, Brazilian Portuguese: rough, talkative, a bit sly",
    "atirador": "sport shooter who bets on everything, Brazilian Portuguese: cocky, amused, teasing",
    "adestrador": "dog handler, Brazilian Portuguese: quiet, patient, speaks slowly",
    "walter": "a man reading his own old hunting notebook, Brazilian Portuguese: soft, thoughtful, intimate",
}
NOMES = {"narrador": "Narrador", "earl": "Earl", "guarda": "Guarda", "acougueiro": "Açougueiro", "atirador": "Atirador",
         "adestrador": "Adestrador", "walter": "Walter"}


# ---------------------------------------------------------------- roteiro de fala (texto → quem fala o quê)
def _junta(*partes):
    return " ".join(str(p).strip() for p in partes if p and str(p).strip())


def _ponto(txt):
    txt = str(txt or "").strip()
    return txt if not txt or txt[-1] in ".!?…:" else txt + "."


def roteiro_tela(t):
    """Tela de texto da aba História (historia._tela) → [(quem, texto)]. A página do caderno é lida na voz do Walter."""
    if not t:
        return []
    tipo = t.get("tipo")
    if tipo == "descoberta":
        cab = _junta("Missão cumprida.", _ponto(t.get("titulo")))
    elif tipo == "abertura":
        cab = _junta(f"Capítulo {t.get('cap')}.", _ponto(t.get("titulo")), _ponto(t.get("sub")))
    elif tipo == "fechamento":
        cab = _junta(f"Fim do capítulo {t.get('cap')}.", _ponto(t.get("titulo")))
    else:
        cab = _ponto(t.get("titulo"))
    falas = [("narrador", _junta(cab, *[_ponto(p) for p in t.get("texto") or []]))]
    pag = t.get("pagina")
    if pag and pag.get("texto"):
        falas.append(("narrador", _ponto(str(pag.get("titulo") or "Página").rstrip(".") + " do caderno")))
        falas.append(("walter", _junta(*[_ponto(p) for p in pag["texto"]])))
    return [(q, x) for q, x in falas if x]


def roteiro_missao(m):
    """A missão aberta (historia.painel()["missao"]) → o narrador conta o motivo e o personagem faz o pedido com a voz dele."""
    if not m:
        return []
    quem = m.get("agente") if m.get("agente") in VOZES else "narrador"
    falas = [("narrador", _junta(f"Capítulo {m.get('cap')}, missão {m.get('n')}.", _ponto(m.get("titulo")), _ponto(m.get("motivo")))),
             (quem, _ponto(m.get("fala")))]
    return [(q, x) for q, x in falas if x]


def roteiro_decisao(d):
    if not d:
        return []
    return [("narrador", _junta("Uma decisão.", _ponto(d.get("titulo")), _ponto(d.get("texto")),
                                "Primeira opção:", _ponto(d.get("A")), "Segunda opção:", _ponto(d.get("B"))))]


def chave_cache(falas, vozes=None):
    v = dict(VOZES, **(vozes or {}))
    base = json.dumps([VERSAO_VOZ] + [[q, v.get(q), ESTILOS.get(q), x] for q, x in falas], ensure_ascii=False)
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:20]


# ---------------------------------------------------------------- pedido de voz
def _blocos(falas):
    """Um pedido aceita no máximo 2 vozes: junta as falas seguidas enquanto couber."""
    blocos, atual = [], []
    for q, x in falas:
        if atual and len({a for a, _ in atual} | {q}) > 2:
            blocos.append(atual)
            atual = []
        atual.append((q, x))
    if atual:
        blocos.append(atual)
    return blocos


def _config_voz(quem, vozes, simples=False):
    nome = vozes.get(quem) or vozes["narrador"]
    return {"voice": nome} if simples else {"prebuiltVoiceConfig": {"voiceName": nome}}


def corpo_pedido(bloco, modelo, vozes=None, formato=0):
    """O corpo do pedido. Modelos 3.8: cada fala é uma parte, com quem fala e o jeito (speech_metadata). Os anteriores:
    um texto só ("Nome: fala"). formato 1 = jeito alternativo de dizer a voz de quem fala sozinho."""
    vozes = dict(VOZES, **(vozes or {}))
    quem = list(dict.fromkeys(q for q, _ in bloco))
    novo = "3.8" in modelo
    if len(quem) > 1:
        fala = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": NOMES.get(q, q), "voiceConfig": _config_voz(q, vozes)} for q in quem]}}
    else:
        fala = {"voiceConfig": _config_voz(quem[0], vozes, simples=formato == 1)}
    if novo:
        partes = []
        for q, x in bloco:
            meta = {"style": ESTILOS.get(q) or ESTILOS["narrador"]}
            if len(quem) > 1:
                meta["speaker"] = NOMES.get(q, q)
            partes.append({"text": x, "speech_metadata": meta})
    elif len(quem) > 1:
        partes = [{"text": "Leia este diálogo em português do Brasil, com calma:\n" + "\n".join(f"{NOMES.get(q, q)}: {x}" for q, x in bloco)}]
    else:
        partes = [{"text": " ".join(x for _, x in bloco)}]
    return {"contents": [{"role": "user", "parts": partes}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": fala}}


def audio_da_resposta(resp):
    """Resposta do Gemini → (PCM 16 bits mono, taxa) ou None. Aceita WAV (com cabeçalho) e PCM cru (audio/L16;rate=24000)."""
    for c in (resp.get("candidates") or [])[:1]:
        for p in ((c.get("content") or {}).get("parts") or []):
            d = p.get("inlineData") or p.get("inline_data")
            if not d or not d.get("data"):
                continue
            bruto = base64.b64decode(d["data"])
            if bruto[:4] == b"RIFF":
                with wave.open(io.BytesIO(bruto), "rb") as w:
                    if w.getsampwidth() != 2:
                        return None
                    pcm, taxa, canais = w.readframes(w.getnframes()), w.getframerate(), w.getnchannels()
                if canais == 2:                              # fica só com um lado
                    pcm = b"".join(pcm[i:i + 2] for i in range(0, len(pcm), 4))
                return pcm, taxa
            mime = str(d.get("mimeType") or d.get("mime_type") or "").lower()
            taxa = TAXA
            if "rate=" in mime:
                try:
                    taxa = int(mime.split("rate=")[1].split(";")[0])
                except ValueError:
                    pass
            return bruto, taxa
    return None


def wav_de_pcm(pcm, taxa=TAXA):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(pcm)
    return buf.getvalue()


def pcm_de_wav(wav):
    with wave.open(io.BytesIO(wav), "rb") as w:
        return w.readframes(w.getnframes()), w.getframerate()


def duracao_wav(wav):
    try:
        pcm, taxa = pcm_de_wav(wav)
        return len(pcm) / 2.0 / taxa
    except Exception:
        return 0.0


def _pedir(chave, bloco, modelos, vozes, abrir, fim, detalhe):
    """Um bloco (até 2 vozes) → (pcm, taxa, modelo) ou (None, None, erro)."""
    ultimo = "sem resposta"
    tentativas = [(m, f) for m in modelos for f in (0, 1)]
    while tentativas:
        modelo, formato = tentativas.pop(0)
        resta = fim - time.time()
        if resta < 3:
            break
        corpo = corpo_pedido(bloco, modelo, vozes, formato)
        req = urllib.request.Request(URL.format(modelo=modelo), data=json.dumps(corpo).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": chave})
        t0 = time.time()
        try:
            with abrir(req, timeout=min(ESPERA_S, resta)) as r:
                resp = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                txt = e.read().decode("utf-8", "replace")
            except Exception:
                txt = ""
            ultimo = f"erro {e.code}"
            detalhe.append({"modelo": modelo, "formato": formato, "erro": e.code, "texto": txt[:1500]})
            if e.code == 429:
                print(f"narração: {modelo} sem cota:", " ".join(txt.split())[:700])
                gemini_uso.registrar("narracao", modelo, "cota_dia" if "PerDay" in txt else "cota_minuto")
                ultimo = "A cota de voz do dia acabou" if "PerDay" in txt else "Muitos pedidos de voz seguidos"
            elif e.code in (500, 502, 503, 504):
                gemini_uso.registrar("narracao", modelo, "cheio")
            else:
                gemini_uso.registrar("narracao", modelo, "erro")
            if e.code in (401, 403):
                return None, None, "A chave do Gemini foi recusada"
            if e.code == 400 and formato == 0 and len({q for q, _ in bloco}) == 1:
                continue                                    # tenta o outro jeito de dizer a voz, no mesmo modelo
            tentativas = [t for t in tentativas if t[0] != modelo]
            continue
        except (urllib.error.URLError, OSError, ValueError) as e:
            mudo = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError) or "timed out" in str(e)
            if mudo:
                gemini_uso.registrar("narracao", modelo, "mudo")
            detalhe.append({"modelo": modelo, "formato": formato, "erro": "mudo" if mudo else repr(e)[:160]})
            ultimo = "o Gemini não respondeu a tempo" if mudo else "sem internet"
            tentativas = [t for t in tentativas if t[0] != modelo]
            continue
        som = audio_da_resposta(resp)
        if not som or len(som[0]) < 2000:
            gemini_uso.registrar("narracao", modelo, "erro")
            detalhe.append({"modelo": modelo, "formato": formato, "erro": "sem áudio", "texto": json.dumps(resp)[:300]})
            ultimo = "o Gemini respondeu sem áudio"
            tentativas = [t for t in tentativas if t[0] != modelo]
            continue
        gemini_uso.registrar("narracao", modelo, "ok")
        detalhe.append({"modelo": modelo, "formato": formato, "segundos": round(time.time() - t0, 1),
                        "audio_s": round(len(som[0]) / 2.0 / som[1], 1)})
        return som[0], som[1], modelo
    return None, None, ultimo


def sintetizar(chave, falas, abrir=urllib.request.urlopen, modelos=MODELOS, vozes=None, total=TOTAL_S, detalhe=None):
    """[(quem, texto)] → (WAV em bytes, modelo, None) ou (None, None, erro). Os blocos saem do mesmo modelo, para a voz
    não mudar no meio."""
    detalhe = detalhe if detalhe is not None else []
    if not chave:
        return None, None, "sem chave"
    falas = [(q, x) for q, x in falas or [] if x]
    if not falas:
        return None, None, "sem texto"
    fim = time.time() + total
    try:                                                     # modelo que já avisou hoje que a cota do dia acabou vai por último
        sem_cota = set(gemini_uso.resumo().get("esgotados") or [])
    except Exception:
        sem_cota = set()
    modelos = [m for m in modelos if m not in sem_cota] + [m for m in modelos if m in sem_cota]
    pcm_todo, taxa_toda, usado = b"", None, None
    for bloco in _blocos(falas):
        pcm, taxa, modelo = _pedir(chave, bloco, (usado,) if usado else modelos, vozes, abrir, fim, detalhe)
        if pcm is None:
            return None, None, modelo
        if taxa_toda and taxa != taxa_toda:
            return None, None, "áudios em taxas diferentes"
        if pcm_todo:
            pcm_todo += b"\x00\x00" * int(taxa * 0.35)        # um respiro entre os blocos
        pcm_todo, taxa_toda, usado = pcm_todo + pcm, taxa, modelo
    return wav_de_pcm(pcm_todo, taxa_toda), usado, None


def volume(wav):
    """(duração em s, pico de 0 a 1, parte do tempo com som) de um WAV, para conferir que não veio silêncio."""
    import array
    pcm, taxa = pcm_de_wav(wav)
    a = array.array("h")
    a.frombytes(pcm[:len(pcm) // 2 * 2])
    if not a:
        return 0.0, 0.0, 0.0
    passo = max(1, len(a) // 20000)
    amostra = a[::passo]
    pico = max(abs(x) for x in amostra) / 32768.0
    com_som = sum(1 for x in amostra if abs(x) > 600) / float(len(amostra))
    return round(len(a) / float(taxa), 1), round(pico, 2), round(com_som, 2)


# ---------------------------------------------------------------- parte do app (mixin do Companion)
class Narrador:
    NARRA_CARD_MIN_S = 15         # o card do jogo fica pelo menos isso
    NARRA_CARD_MAX_S = 75
    NARRA_NOVA_TENTATIVA_S = 600  # falhou (sem cota, sem internet): só tenta o mesmo texto de novo depois disso

    def narracao_ligada(self):
        return self.cfg.get("narracao_historia", True) is not False and bool(str(self.cfg.get("gemini_chave") or "").strip())

    def narracao_pasta(self):
        from caminhos import BASE_DIR
        raiz = os.environ.get("LOCALAPPDATA") if os.name == "nt" else None
        pasta = os.path.join(raiz, "HS3Companion", "narracao") if raiz else os.path.join(BASE_DIR, "narracao")
        os.makedirs(pasta, exist_ok=True)
        return pasta

    def _narracao_arquivo(self, falas):
        return os.path.join(self.narracao_pasta(), chave_cache(falas) + ".wav")

    def narracao_guardada(self, falas):
        """O WAV já guardado deste texto, ou None. Não gasta a chave."""
        if not falas:
            return None
        arq = self._narracao_arquivo(falas)
        try:
            with open(arq, "rb") as fh:
                wav = fh.read()
            os.utime(arq, None)                              # usado agora: fica por último na fila de limpeza
            return wav if duracao_wav(wav) > 0.3 else None
        except OSError:
            return None

    def narracao_falhou(self, falas):
        """Este texto falhou há pouco (sem cota, sem internet)? Não insiste por enquanto."""
        f = getattr(self, "_narra_falhas", {}).get(chave_cache(falas))
        return bool(f) and time.time() - f[0] < self.NARRA_NOVA_TENTATIVA_S

    def narracao_wav(self, falas, detalhe=None, ligada=None, modelos=MODELOS):
        """O WAV do texto: o guardado ou, se não houver, pede ao Gemini e guarda. → (wav | None, erro | None).
        ligada: quem chama já conferiu a chave própria dele (contratos); None = a da narração da história."""
        if not falas:
            return None, "sem texto"
        wav = self.narracao_guardada(falas)
        if wav:
            return wav, None
        if not (self.narracao_ligada() if ligada is None else ligada):
            return None, "Ligue a narração e ponha a chave do Gemini em Ajustes › Voz e Earl."
        k = chave_cache(falas)
        if not hasattr(self, "_narra_travas"):
            self._narra_travas, self._narra_falhas, self._narra_trava = {}, {}, threading.Lock()
        with self._narra_trava:
            trava = self._narra_travas.setdefault(k, threading.Lock())
        with trava:                                          # dois pedidos do mesmo texto: o segundo espera e usa o guardado
            wav = self.narracao_guardada(falas)
            if wav:
                return wav, None
            falha = self._narra_falhas.get(k)
            if falha and time.time() - falha[0] < self.NARRA_NOVA_TENTATIVA_S and detalhe is None:
                return None, falha[1]
            t0 = time.time()
            wav, modelo, erro = sintetizar(str(self.cfg.get("gemini_chave") or "").strip(), falas, modelos=modelos, detalhe=detalhe)
            if not wav:
                self._narra_falhas[k] = (time.time(), erro)
                print("narração:", erro)
                return None, erro
            self._narra_falhas.pop(k, None)
            arq = self._narracao_arquivo(falas)
            try:
                with open(arq + ".tmp", "wb") as fh:
                    fh.write(wav)
                os.replace(arq + ".tmp", arq)
            except OSError as e:
                print("narração: não guardou o áudio:", e)
            print(f"narração: {sum(len(x) for _, x in falas)} letras → {duracao_wav(wav):.0f} s de voz em {time.time() - t0:.1f} s ({modelo})")
            self._narracao_limpar()
            return wav, None

    def _narracao_limpar(self):
        try:
            pasta = self.narracao_pasta()
            arqs = [(os.path.getmtime(os.path.join(pasta, n)), os.path.getsize(os.path.join(pasta, n)), os.path.join(pasta, n))
                    for n in os.listdir(pasta) if n.endswith(".wav")]
            total = sum(t for _, t, _ in arqs)
            for _, tam, arq in sorted(arqs):
                if total <= CACHE_MB * 1024 * 1024:
                    break
                os.remove(arq)
                total -= tam
        except OSError:
            pass

    # --- o que ler
    def narracao_falas(self, chave):
        """As falas de uma tela ("prologo", "abre3", "fecha3", "desc1.2"), da missão aberta ("missao") ou da decisão
        ("decisao"). Só do que o jogador já alcançou (o resto ainda não aconteceu para ele)."""
        import historia
        h = self.dados.get("historia") or {}
        if not h.get("iniciada"):
            return []
        chave = str(chave or "")
        if chave in ("missao", "decisao"):
            p = self.historia_painel() or {}
            return roteiro_missao(p.get("missao")) if chave == "missao" else roteiro_decisao(p.get("decisao"))
        if chave != historia.tela_pendente(h) and chave not in (h.get("lidos") or []):
            return []
        return roteiro_tela(historia._tela(h, chave))

    def narracao_proximas(self):
        """O que deve ficar pronto de antemão: o que a missão aberta revela quando for cumprida e a missão seguinte (os dois
        cards que aparecem no jogo). A missão aberta em si fica para o botão Ouvir: a cota grátis de voz é de poucos pedidos
        por dia em cada modelo (21/12: o melhor recusou depois de 7)."""
        import historia
        h = self.dados.get("historia") or {}
        a = (h.get("ativa") or {}).get("id")
        if not h.get("iniciada") or not a or a not in historia.MISSAO:
            return []
        saida = []
        m = historia.resolver(historia.MISSAO[a], h)
        if m.get("descoberta"):
            saida.append(roteiro_tela({"tipo": "descoberta", "titulo": m["titulo"],
                                       "texto": historia._paragrafos(m["descoberta"], h)}))
        i = historia.ORDEM.index(a)
        if i + 1 < len(historia.ORDEM):
            prox = historia.resolver(historia.MISSAO[historia.ORDEM[i + 1]], h)
            if prox["cap"] == m["cap"]:                      # a de outro capítulo vem depois de telas e, às vezes, de decisão
                saida.append(roteiro_missao(dict(prox, agente_nome=historia.nome_agente(prox))))
        return [f for f in saida if f]

    def narracao_preparar(self):
        """Chamada a cada ciclo da história: quando a missão aberta muda, deixa os áudios dela prontos (em segundo plano)."""
        if not self.narracao_ligada() or os.name != "nt":
            return
        h = self.dados.get("historia") or {}
        a = (h.get("ativa") or {}).get("id")
        if not a or h.get("pausada") or getattr(self, "_narra_preparada", None) == a:
            return
        self._narra_preparada = a
        try:
            listas = self.narracao_proximas()
        except Exception as e:
            print("narração (preparar):", repr(e))
            return
        faltam = [f for f in listas if not self.narracao_guardada(f)]
        if not faltam:
            return

        def rodar():
            for f in faltam:
                wav, erro = self.narracao_wav(f)
                if not wav:
                    break                                    # sem cota ou sem internet: não insiste nos outros agora
        threading.Thread(target=rodar, daemon=True).start()

    # --- tocar no PC
    def _narra_na_tela(self):
        """(seq, nº do card) do último card da história que o mod pôs na tela. None se este mod não avisa."""
        try:
            with open(os.path.join(self.caminho("cards"), "historia_na_tela.txt"), encoding="utf-8") as fh:
                linha = fh.read()
            if not linha.endswith("\n"):                     # ainda sendo gravado
                return None
            sq, n = linha.strip().split("\t")
            return int(sq), int(n)
        except (OSError, ValueError):
            return None

    def narracao_mod_avisa(self):
        """O mod que está rodando avisa quando o card entra na tela? (o arquivo nasce ao abrir o jogo com o mod novo)"""
        return self._narra_na_tela() is not None

    def _narra_tempo_card(self, seq, n, segundos):
        """Diz ao mod quantos segundos o card fica na tela, contados de quando apareceu."""
        try:
            arq = os.path.join(self.caminho("cards"), "historia_tempo.txt")
            with open(arq + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
                fh.write(f"{seq}\t{n}\t{int(segundos + 0.999)}\n")
            os.replace(arq + ".tmp", arq)
        except OSError as e:
            print("narração (tempo do card):", repr(e))

    def _narra_esperar_card(self, seq, n, limite, vez):
        """Espera o card n entrar na tela. Devolve a hora em que ele foi visto, ou None (não apareceu ou foi trocado)."""
        fim = time.time() + limite
        while time.time() < fim and self._narra_vez == vez:
            v = self._narra_na_tela()
            if v and v[0] == seq:
                if v[1] == n:
                    return time.time()
                if v[1] > n:                                 # já passou deste
                    return None
            time.sleep(0.1)
        return None

    def _narra_esperar_earl(self, vez, limite=8):
        fim = time.time() + limite                           # o Earl avisando o abate termina primeiro
        lv = getattr(self, "_earl_live", None)
        while lv and self._narra_vez == vez and time.time() < fim and (lv.falando() if hasattr(lv, "falando") else False):
            time.sleep(0.1)

    def narracao_tocar(self, wavs, esperas=None, card=None, qual="narracao"):
        """Toca os WAVs em sequência no alto-falante do PC (um por card). Uma narração nova interrompe a anterior.
        card = número do pedido de cards: cada voz começa quando o card dela entra na tela do jogo, e o card sai 2 s
        depois do fim da voz. Sem card, esperas[i] = segundos do começo de um ao começo do seguinte."""
        if os.name != "nt" or not any(wavs):
            return False
        self._narra_vez = vez = getattr(self, "_narra_vez", 0) + 1

        def rodar():
            import earl_live
            alto = None
            try:
                if card is None:
                    self._narra_esperar_earl(vez)
                for i, wav in enumerate(wavs):
                    inicio = time.time()
                    if card is not None:
                        # o 1º espera a tela de abate fechar (o mod segura até 5 min); os outros vêm logo depois do anterior
                        visto = self._narra_esperar_card(card, i, 330 if i == 0 else 90, vez)
                        if self._narra_vez != vez:
                            break
                        if visto is None:
                            print(f"narração: o card {i + 1} não apareceu no jogo; fica sem voz")
                            continue
                        if wav:
                            self._narra_tempo_card(card, i, 8 + duracao_wav(wav) + 2)      # folga até saber quando começa
                            self._narra_esperar_earl(vez)
                            self._narra_tempo_card(card, i, time.time() - visto + duracao_wav(wav) + 2)
                            print(f"narração: voz do card {i + 1} começou {time.time() - visto:.1f} s depois de ele aparecer")
                    if wav and self._narra_vez == vez:
                        pcm, taxa = pcm_de_wav(wav)
                        if alto is None or alto.fmt.nSamplesPerSec != taxa:
                            if alto:
                                alto.fechar()
                            alto = earl_live.AltoFalante(taxa)
                        alto.tocar(earl_live.com_volume(pcm, self.voz_volume(qual)))
                        while alto.tocando() and self._narra_vez == vez:
                            time.sleep(0.1)
                        if self._narra_vez != vez:
                            alto.parar()
                    espera = 0 if card is not None else (esperas[i] if esperas and i < len(esperas) else 0) - (time.time() - inicio)
                    while espera > 0 and self._narra_vez == vez and i + 1 < len(wavs):
                        time.sleep(min(0.2, espera))
                        espera -= 0.2
            except Exception as e:
                print("narração (tocar):", repr(e))
            finally:
                if alto:
                    try:
                        alto.fechar()
                    except Exception:
                        pass
        threading.Thread(target=rodar, daemon=True).start()
        return True

    def narracao_amostra(self, segundos=5):
        """Os primeiros segundos do último áudio guardado (para ajustar o volume), ou None."""
        try:
            pasta = self.narracao_pasta()
            arqs = sorted((os.path.join(pasta, n) for n in os.listdir(pasta) if n.endswith(".wav")), key=os.path.getmtime)
            with open(arqs[-1], "rb") as fh:
                pcm, taxa = pcm_de_wav(fh.read())
            return wav_de_pcm(pcm[:int(segundos * taxa) * 2], taxa)
        except (OSError, IndexError, ValueError, EOFError, wave.Error):
            return None

    def narracao_parar(self):
        self._narra_vez = getattr(self, "_narra_vez", 0) + 1

    def narracao_dos_cards(self, cards):
        """Para os cards do jogo [(tipo, dados)]: o áudio já guardado de cada um (None = sem voz) e os segundos de cada
        card. O que faltar é pedido em segundo plano e fica para a próxima vez (o card não espera)."""
        if not self.narracao_ligada() or self.cfg.get("narracao_no_jogo", True) is False:
            return None, None
        feitos = {"descoberta": roteiro_tela, "missao": roteiro_missao, "decisao": roteiro_decisao}
        wavs, faltam = [], []
        for tipo, dd in cards:
            falas = feitos[tipo](dict(dd, tipo="descoberta") if tipo == "descoberta" else dd) if tipo in feitos else []
            wav = self.narracao_guardada(falas)
            wavs.append(wav)
            if falas and not wav:
                faltam.append(falas)
        if faltam:
            threading.Thread(target=lambda: [self.narracao_wav(f) for f in faltam], daemon=True).start()
        if not any(wavs):
            return None, None
        segundos = [int(min(self.NARRA_CARD_MAX_S, max(self.NARRA_CARD_MIN_S, duracao_wav(w) + 3))) if w else self.NARRA_CARD_MIN_S
                    for w in wavs]
        return wavs, segundos

    def narracao_teste(self, pedido):
        """Só para conferir no PC: pede a voz de um texto (sem guardar) e devolve os tempos, o volume e o que o Gemini
        respondeu em cada tentativa. pedido: {"falas": [[quem, texto]], "vozes": {...}, "modelo": "...", "tocar": bool}."""
        if pedido.get("chave"):                              # toca o áudio já guardado de uma tela ou da missão (não gasta a chave)
            with self.lock:
                falas = self.narracao_falas(pedido["chave"])
            wav = self.narracao_guardada(falas)
            if wav and pedido.get("tocar"):
                self.narracao_tocar([wav])
            return {"ok": bool(wav), "falas": len(falas), "audio_s": round(duracao_wav(wav), 1) if wav else None}
        falas = [(str(q), str(x)[:1500]) for q, x in (pedido.get("falas") or [])][:6]
        detalhe = []
        modelos = (str(pedido["modelo"]),) if pedido.get("modelo") else MODELOS
        t0 = time.time()
        wav, modelo, erro = sintetizar(str(self.cfg.get("gemini_chave") or "").strip(), falas, modelos=modelos,
                                       vozes=pedido.get("vozes") or None, detalhe=detalhe)
        r = {"ok": bool(wav), "erro": erro, "modelo": modelo, "segundos": round(time.time() - t0, 1), "tentativas": detalhe}
        if wav:
            r["audio_s"], r["pico"], r["com_som"] = volume(wav)
            r["bytes"] = len(wav)
            if pedido.get("arquivo"):                        # 22/12: guarda o áudio na pasta dev do mod, para ouvir fora do PC
                nome = "voz_" + "".join(c for c in str(pedido["arquivo"]) if c.isalnum())[:30] + ".wav"
                os.makedirs(self.caminho("dev"), exist_ok=True)
                with open(os.path.join(self.caminho("dev"), nome), "wb") as fh:
                    fh.write(wav)
                r["arquivo"] = nome
            if pedido.get("tocar"):
                self.narracao_tocar([wav])
            if pedido.get("ouvir") or pedido.get("cao"):
                import earl_ia
                chave = str(self.cfg.get("gemini_chave") or "").strip()
                if pedido.get("cao"):                        # o mesmo caminho da voz do cão quando o Windows não entende
                    t1 = time.time()
                    frases = list(self.voz_frases())
                    frase, e2 = earl_ia.entender_cao(chave, wav, frases)
                    r["cao"] = {"frase": frase, "erro": e2, "segundos": round(time.time() - t1, 1), "frases_na_lista": len(frases)}
                else:
                    rr, e2 = earl_ia.chamar_gemini(chave, "{}", audio_wav=wav, uso="teste")
                    r["ouviu"] = (rr or {}).get("pergunta") or e2
        return r
