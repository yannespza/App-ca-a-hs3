"""21/12 (usuário: "Então faça isso, só perguntas ao Earl por enquanto ... Ele deve aceitar qualquer tipo de pergunta que
o app já lê. Onde está tal animal, qual arma me sugere, no modo história, se eu perguntar algo sobre a história, ele
responde de acordo com o Roteiro, mas sem entregar muita coisa que não avançou ainda na história, se o tiro foi bom.
Ele só responde se perguntado. Coloque a opção de escolher a tecla em ajustes e podendo clicar na tecla pra reconhecer
no app. Ou botão do mouse.")

Pergunte ao Earl: o caçador segura a tecla, fala, solta. O app manda o áudio e o que ele já sabe do jogo (animais,
zonas, horários, armas, tiros, a história até onde você chegou) para o Gemini, com a chave do próprio usuário.
O Earl responde falando (voz do Windows no PC). Pelo app dá para perguntar por escrito.
Nada sai sozinho: só responde quando perguntado. Sem chave, sem internet ou sem cota, o app diz o motivo e segue.
"""
import array
import base64
import io
import json
import os
import queue
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
import wave

import earl_live
import earl_acoes
import earl_animais
import gemini_uso
import populacao
import voz_cao
import dia_reserva

URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
# 21/12: o "latest" aponta para uma prévia que vive cheia (503 "high demand"); vão primeiro os estáveis. A cota grátis é
# por modelo: sem cota em um, tenta o seguinte.
# 21/12 8h45: com a cota grátis os "flash" davam 503 (cheio) ou ficavam 60 s mudos; o "lite" respondia em 5 a 15 s. Ordem:
# o estável mais novo, o lite, e os outros de reserva. Cada tentativa espera no máximo ESPERA_S, e o total TOTAL_S.
# 21/12 8h53: no teste com a chave do usuário o "lite" respondeu bem e em 4 a 8 s; o 3.8-flash dava 503 ou ficava mudo 25 s.
# Vai o lite primeiro (é resposta falada: rapidez conta mais), os flash de reserva.
MODELOS = ("gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash", "gemini-flash-latest")
ESPERA_S = 25
TOTAL_S = 55
MAX_FALA_S = 20
MIN_FALA_S = 0.4
TOQUE_S = 0.35                 # tecla solta antes disso não é pergunta (nem chega a ser enviada)
PERGUNTA_TIRO = "Comenta o meu último tiro."
CONTEXTO_S = 20                # o contexto é refeito no máximo a cada 20 s (pergunta seguida usa o mesmo)
HISTORICO = 30

SISTEMA = """Você é Earl, um caçador velho e experiente que acompanha o jogador no jogo Hunting Simulator 3.
Responda SEMPRE em português do Brasil, falando como Earl: direto, calmo, com jeito de quem viveu no mato.
Regras:
1. Use SÓ os DADOS DO APP enviados junto. Nunca invente animal, lugar, distância, número, arma ou fato da história.
   Se o dado não estiver lá, diga com franqueza que não sabe ou que o app ainda não leu isso (por exemplo: entre na
   reserva com o jogo aberto).
2. Responda só o que foi perguntado, em no máximo 3 frases curtas (até uns 350 caracteres). Sem listas e sem emojis.
3. Distâncias em metros e direções pela bússola (norte, nordeste...), do jeito que vêm nos dados. Quando a posição
   vier marcada como estimativa ou aproximada, diga que é por onde o bicho deve andar, não que você o viu.
   Idade: o jogo tem seis faixas, da mais nova para a mais velha: Filhote, Jovem, Adulto jovem, Adulto, Adulto maduro e
   Veterano. A de cada animal está em "idade"; quanto dura e quanto pesa cada faixa na espécie está em "faixas_de_idade".
   Nunca deduza a idade pelo peso, nem chame de jovem quem é "Adulto jovem". Exceção: contrato ou missão que pede "jovem"
   aceita Filhote ou Jovem, e a que pede "maduro" aceita Adulto maduro ou Veterano.
4. Arma: indique pelo nome exato, só entre as que aparecem para a espécie, preferindo as que o jogador tem e as
   marcadas como indicadas, com a munição certa.
5. Tiro: julgue pelo que os dados dizem (órgãos, sangramento, se morre, distância, segundos até cair). Diga se foi bom
   e o que melhorar. O último tiro é sempre "ultimo_tiro_em_detalhe", mesmo que o animal ainda não tenha sido recolhido.
   Se o jogador falar de um tiro em outra espécie, que não está nos dados, diga só que esse acerto ainda não apareceu para
   você e peça para perguntar de novo em alguns segundos; não fale de outro animal no lugar.
6. História ("A Linhagem"): fale só do que está em "historia". Isso é tudo o que o jogador já viveu. O que não está lá
   ainda não aconteceu: não adiante, não sugira e não confirme nada sobre o que vem pela frente; se perguntarem,
   desconverse como Earl faria ("isso a gente vê quando chegar lá").
7. Nunca comece a resposta com "Rapaz". Pode chamar o jogador pelo primeiro nome de vez em quando.
   Termine quando a informação acabar. Nunca use jeito de rádio nem fecho de confirmação: nada de "cópia", "copiado",
   "câmbio", "entendido?", "na escuta", "certo?", "mantenha o foco" ou despedida no fim.
8. No campo "pergunta", escreva o que o jogador perguntou (transcreva o áudio, em português). Se o áudio estiver
   vazio ou não der para entender, ponha "pergunta" vazia e peça, como Earl, para ele repetir."""

SISTEMA_LIVE = SISTEMA.split("\n8.")[0] + """
8. Antes de cada pergunta chega uma mensagem "DADOS DO APP" com tudo atualizado. Não responda a ela; use os dados
   mais recentes para responder a pergunta que vem em seguida (falada ou escrita).
9. Você fala ao lado do caçador, no meio da caçada, em voz baixa: frases curtas, sem rodeio, só o que importa. A última
   frase é a última informação (veja a regra 7: sem "cópia", "copiado", "câmbio" nem pergunta de confirmação).
10. Mensagem escrita que começa com "[RECADO DO APP]" não é pergunta: diga ao caçador a informação que vem nela, do seu
   jeito de Earl, em uma ou duas frases curtas, mudando as palavras de uma vez para outra. Mantenha exatamente todos os
   números, nomes, distâncias, direções e o vento; não acrescente nem tire informação, não dê dica e não comente nem julgue (nada de "o tiro foi
   bom"): só o recado.
   Nunca diga em voz alta "recado do app", "aviso do app" nem nada entre colchetes.
11. Só dê recado quando uma mensagem "[RECADO DO APP]" acabou de chegar. Numa pergunta falada, nunca invente recado, aviso
   ou alerta por conta própria. Se o áudio vier vazio, só com barulho ou sem pergunta que dê para entender, diga apenas
   que não ouviu direito e peça para repetir, em uma frase."""

# 21/12 17h36 (usuário: "Pode tirar cópia, copiado, etc"): o que sobrar disso no texto sai antes de guardar ou mostrar
_RADIO = re.compile(r"(?:\s*(?:c[óo]pia|copiado|copiou|c[âa]mbio|na escuta|entendido|mantenha o foco|c[âa]mbio e desligo)\s*[?.!…]*)+\s*$", re.I)


def sem_radio(txt):
    """Tira do fim da resposta os fechos de rádio ("Cópia?", "Copiado.", "Câmbio."). No meio da frase, nada muda."""
    txt = str(txt or "").strip()
    limpo = _RADIO.sub("", txt).rstrip(" ,;:-")
    if not limpo:
        return txt
    return limpo if limpo[-1] in ".!?…" else limpo + "."


ESQUEMA = {"type": "OBJECT", "properties": {"pergunta": {"type": "STRING"}, "resposta": {"type": "STRING"}},
           "required": ["pergunta", "resposta"]}

ZONA_PT = {"Eating": "comer", "Drinking": "beber", "Sleeping": "dormir", "Roaming": "passagem"}
COMPORTAMENTO_PT = {"Eating": "comendo", "Walking": "andando", "Running": "correndo", "Resting": "descansando", "Sleeping": "dormindo",
                    "Drinking": "bebendo", "Idle": "parado", "Fleeing": "fugindo", "Alert": "em alerta"}


def wav_de(blocos, taxa=voz_cao.Microfone.TAXA):
    """Blocos array('h') do microfone → arquivo WAV (16 bits, mono) em bytes."""
    pcm = array.array("h")
    for b in blocos:
        pcm.extend(b)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(pcm.tobytes())
    return buf.getvalue(), len(pcm) / float(taxa)


def marcar_erro(uso, modelo, codigo, corpo):
    """21/12: conta no gemini_uso o pedido que voltou com erro."""
    txt = str(corpo or "")
    if codigo == 429:
        gemini_uso.registrar(uso, modelo, "cota_dia" if "PerDay" in txt else "cota_minuto")
    elif codigo in (500, 502, 503, 504):
        gemini_uso.registrar(uso, modelo, "cheio")
    else:
        gemini_uso.registrar(uso, modelo, "erro")


def erro_amigavel(codigo, corpo):
    """Erro da API → frase para o caçador. (None se dá para tentar o outro modelo.)"""
    txt = str(corpo or "")
    if codigo == 429:
        return None                  # a cota é por modelo: tenta o seguinte
    if codigo in (400, 401, 403) and ("API key" in txt or "API_KEY" in txt or "PERMISSION_DENIED" in txt):
        return "O Gemini recusou a chave. Confira a chave em Ajustes › Voz e Earl."
    if codigo in (404, 500, 502, 503, 504):
        return None
    return f"O Gemini respondeu com erro {codigo}."


def chamar_gemini(chave, contexto_txt, pergunta=None, audio_wav=None, modelos=MODELOS, abrir=urllib.request.urlopen, timeout=ESPERA_S,
                  total=TOTAL_S, uso="pergunta", acoes=False):
    """Uma pergunta (texto ou áudio WAV) com os dados do app. → (dict {pergunta, resposta, modelo} | None, erro | None)."""
    if not chave:
        return None, "Falta a chave do Gemini em Ajustes › Voz e Earl."
    partes = [{"text": "DADOS DO APP (JSON):\n" + contexto_txt}]
    if audio_wav:
        partes.append({"text": "A pergunta do jogador está no áudio a seguir."})
        partes.append({"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(audio_wav).decode("ascii")}})
    else:
        partes.append({"text": "PERGUNTA DO JOGADOR: " + str(pergunta or "")})
    ultimo = "O Gemini não respondeu."
    inicio = time.time()
    for modelo in modelos:
        for pensar in (True, False):
            resta = total - (time.time() - inicio)
            if resta < 3:
                return None, ultimo
            esquema = dict(ESQUEMA, properties=dict(ESQUEMA["properties"], acao=earl_acoes.ESQUEMA_ACAO)) if acoes else ESQUEMA
            cfg = {"responseMimeType": "application/json", "responseSchema": esquema, "temperature": 0.6, "maxOutputTokens": 2048}
            if pensar:
                # resposta rápida (é voz); o 3.8-flash não aceita "minimal" (21/12)
                cfg["thinkingConfig"] = {"thinkingLevel": "minimal" if "lite" in modelo else "low"}
            corpo = {"system_instruction": {"parts": [{"text": SISTEMA + (earl_acoes.REGRA + earl_acoes.REGRA_JSON if acoes else "")}]}, "contents": [{"role": "user", "parts": partes}],
                     "generationConfig": cfg}
            req = urllib.request.Request(URL.format(modelo=modelo), data=json.dumps(corpo).encode("utf-8"), method="POST",
                                         headers={"Content-Type": "application/json", "x-goog-api-key": chave})
            t0 = time.time()
            try:
                with abrir(req, timeout=min(timeout, resta)) as r:
                    resp = json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                try:
                    txt = e.read().decode("utf-8", "replace")
                except Exception:
                    txt = ""
                print(f"Earl: {modelo}{' (pensando)' if pensar else ''} erro {e.code} em {time.time() - t0:.1f} s: {txt[:200]!r}")
                marcar_erro(uso, modelo, e.code, txt)
                if e.code == 400 and pensar and "thinking" in txt.lower():
                    continue                                    # modelo sem esse ajuste: tenta sem ele
                amigo = erro_amigavel(e.code, txt)
                if amigo:
                    return None, amigo
                if e.code == 429 and "PerDay" in txt:
                    ultimo = "A cota grátis do Gemini de hoje acabou. Ela volta às 5h (horário de Brasília)."
                elif e.code == 429:
                    ultimo = "Muitas perguntas seguidas para a cota grátis do Gemini: espere um minuto."
                else:
                    ultimo = f"O Gemini está sem resposta agora (erro {e.code})."
                break                                           # tenta o próximo modelo
            except TimeoutError as e:
                print(f"Earl: {modelo} sem resposta em {time.time() - t0:.1f} s: {e!r}")
                gemini_uso.registrar(uso, modelo, "mudo")
                ultimo = "O Gemini demorou demais para responder. Tente de novo."
                break                                           # mudo: tenta o próximo modelo
            except (urllib.error.URLError, OSError) as e:
                if isinstance(getattr(e, "reason", None), TimeoutError) or "timed out" in str(e):
                    print(f"Earl: {modelo} sem resposta em {time.time() - t0:.1f} s: {e!r}")
                    gemini_uso.registrar(uso, modelo, "mudo")
                    ultimo = "O Gemini demorou demais para responder. Tente de novo."
                    break
                print(f"Earl: {modelo} sem conexão em {time.time() - t0:.1f} s: {e!r}")
                return None, f"Sem conexão com o Gemini ({getattr(e, 'reason', e)})."
            except ValueError:
                gemini_uso.registrar(uso, modelo, "erro")
                ultimo = "O Gemini mandou uma resposta que o app não entendeu."
                break
            gemini_uso.registrar(uso, modelo, "ok")
            texto = "".join(p.get("text") or "" for c in (resp.get("candidates") or [])[:1]
                            for p in ((c.get("content") or {}).get("parts") or []) if not p.get("thought"))
            try:
                d = json.loads(texto)
            except ValueError:
                d = {"pergunta": pergunta or "", "resposta": texto.strip()}
            if not isinstance(d, dict) or not str(d.get("resposta") or "").strip():
                ultimo = "O Gemini não mandou resposta."
                break
            r = {"pergunta": str(d.get("pergunta") or pergunta or "").strip(), "resposta": str(d["resposta"]).strip(), "modelo": modelo}
            if acoes and isinstance(d.get("acao"), dict) and d["acao"].get("funcao"):
                r["acao"] = d["acao"]
            return r, None
    return None, ultimo


CAO_MODELOS = MODELOS[:2]      # os "lite": é o mais rápido que a cota grátis tem
CAO_TOTAL_S = 4.0              # ordem ao cão que chega tarde não serve: passou disso, desiste (29/12: era 5)
CAO_RESERVA_S = 1.6            # o primeiro modelo costuma responder em 1,2 a 1,5 s: passou disso, o outro entra junto


def entender_cao(chave, audio_wav, frases, abrir=urllib.request.urlopen, total=CAO_TOTAL_S):
    """21/12 (usuário: "tudo que for voz" com o Gemini, com alternativa sem chave): o Windows não entendeu a ordem ao cão
    (ex.: "pega pega" com a voz fina ou abafada). O áudio vai para o Gemini, que só escolhe uma das frases da lista.
    → (frase | None, erro | None). Só é chamado quando o Windows falhou: não gasta a cota à toa."""
    if not chave or not audio_wav or not frases:
        return None, "sem chave"
    lista = sorted(set(frases))
    esquema = {"type": "OBJECT", "properties": {"frase": {"type": "STRING", "enum": lista + ["nenhuma"]}}, "required": ["frase"]}
    instr = ("O áudio é uma ordem curta, em português do Brasil, que um caçador grita para o cão de caça. Diga qual destas "
             "frases ele falou (palavras repetidas, como 'pega pega', contam como a mesma ordem). Se for só barulho, silêncio "
             "ou outra coisa, responda 'nenhuma'. Frases: " + ", ".join(lista))
    partes = [{"text": instr}, {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(audio_wav).decode("ascii")}}]
    saidas = queue.Queue()

    def pedir(modelo):
        saidas.put((modelo,) + _cao_um_modelo(chave, partes, esquema, lista, modelo, abrir, inicio + total))

    # 29/12: 2 de 8 pedidos ficaram sem resposta por 5 s, e o outro modelo nem era tentado. Agora ele entra na corrida
    # quando o primeiro falha ou passa de CAO_RESERVA_S; vale a primeira resposta boa
    inicio, ultimo, fila, correndo = time.time(), "sem resposta", list(CAO_MODELOS), 0
    while True:
        passou = time.time() - inicio
        if fila and total - passou >= 1 and (correndo == 0 or passou >= CAO_RESERVA_S):
            correndo += 1
            threading.Thread(target=pedir, args=(fila.pop(0),), daemon=True, name="gemini-cao").start()
        elif correndo == 0 or passou >= total:
            return None, ultimo
        ate = (inicio + CAO_RESERVA_S) if fila and passou < CAO_RESERVA_S else (inicio + total)
        try:
            _m, frase, erro, desistir = saidas.get(timeout=max(0.01, ate - time.time()))
        except queue.Empty:
            continue
        correndo -= 1
        if erro is None or desistir:
            return frase, erro
        ultimo = erro


def _cao_um_modelo(chave, partes, esquema, lista, modelo, abrir, ate):
    """Um pedido a um modelo → (frase | None, erro | None, desistir). desistir: o outro modelo daria no mesmo."""
    for pensar in (True, False):
        resta = ate - time.time()
        if resta < 0.5:
            break
        cfg = {"responseMimeType": "application/json", "responseSchema": esquema, "temperature": 0, "maxOutputTokens": 64}
        if pensar:
            cfg["thinkingConfig"] = {"thinkingLevel": "minimal"}
        corpo = {"contents": [{"role": "user", "parts": partes}], "generationConfig": cfg}
        req = urllib.request.Request(URL.format(modelo=modelo), data=json.dumps(corpo).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": chave})
        try:
            with abrir(req, timeout=resta) as r:
                resp = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                txt = e.read().decode("utf-8", "replace")
            except Exception:
                txt = ""
            marcar_erro("cao", modelo, e.code, txt)
            if e.code == 400 and pensar and "thinking" in txt.lower():
                continue                                # modelo sem esse ajuste: o mesmo, sem ele
            return None, f"erro {e.code}", e.code in (400, 401, 403)     # cheio ou sem cota: vale tentar o outro lite
        except (urllib.error.URLError, OSError, ValueError) as e:
            mudo = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError) or "timed out" in str(e)
            if mudo:
                gemini_uso.registrar("cao", modelo, "mudo")
            return None, f"sem resposta ({e!r})"[:120], not mudo         # sem internet: o outro também não vai
        except Exception as e:
            return None, f"sem resposta ({e!r})"[:120], False
        gemini_uso.registrar("cao", modelo, "ok")
        texto = "".join(p.get("text") or "" for c in (resp.get("candidates") or [])[:1]
                        for p in ((c.get("content") or {}).get("parts") or []) if not p.get("thought"))
        try:
            frase = str(json.loads(texto).get("frase") or "")
        except (ValueError, AttributeError):
            return None, "resposta estranha", False
        return (frase if frase in lista else None), None, False
    return None, "sem resposta", False


SCRIPT_FALA = r"""
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding $false
$t = [Console]::In.ReadToEnd()
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'pt-BR' } | Select-Object -First 1
if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }
$s.Rate = 0
$s.Volume = VOLUME
$s.Speak($t)
"""


def falar_pc(texto, volume=100):
    """Fala a resposta no PC pela voz do Windows (português, se instalada). Não trava o app."""
    if os.name != "nt" or not texto:
        return
    try:
        p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", SCRIPT_FALA.replace("VOLUME", str(int(volume)))],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        p.stdin.write(texto.encode("utf-8"))
        p.stdin.close()
    except Exception as e:
        print("Earl (voz no PC):", e)


def _hora(h):
    if not isinstance(h, (int, float)):
        return None
    h = h % 24
    return f"{int(h):02d}:{int(round((h % 1) * 60)) % 60:02d}"


def _faixas(lista):
    try:
        return ", ".join(f"{_hora(a)}–{_hora(b)}" for a, b in lista or [])
    except Exception:
        return ""


# ---------------------------------------------------------------- parte do app (mixin do Companion)
class EarlIA:
    _earl_trava = threading.Lock()

    def voz_volume(self, qual):
        """21/12 19h37 (usuário: "Coloque um medidor de volume nos ajustes"): 0 a 100. qual: "earl" ou "narracao"."""
        import earl_live
        return earl_live.volume_pct(self.cfg.get("volume_narracao" if qual == "narracao" else "volume_earl"))

    def voz_ouvir_volume(self, qual):
        """Botão Ouvir dos Ajustes: toca no PC uns 5 s de uma fala já feita, no volume escolhido. Não gasta a chave."""
        import narrador
        qual = "narracao" if qual == "narracao" else "earl"
        lv = getattr(self, "_earl_live", None)
        wav = narrador.wav_de_pcm(lv.amostra) if qual == "earl" and lv and len(lv.amostra) > 24000 else self.narracao_amostra()
        if wav:
            self.narracao_tocar([wav], qual=qual)
        else:
            threading.Thread(target=falar_pc, args=("Assim está bom o volume da minha voz?", self.voz_volume(qual)), daemon=True).start()
        return {"ok": True, "volume": self.voz_volume(qual)}

    # --- ajustes
    def earl_tecla(self):
        t = self.cfg.get("earl_tecla")
        if t in voz_cao.TECLAS:
            return t
        return None

    def earl_status(self):
        acoes, do_jogo = voz_cao.ler_teclas_jogo(self.caminho("teclas_jogo.txt"))
        ocup = voz_cao.ocupadas_com_app(self.cfg, acoes, "earl_tecla")
        t = self.earl_tecla()
        ch = str(self.cfg.get("gemini_chave") or "")
        return {"ligado": self.cfg.get("earl_ia") is True, "tecla": t or "", "rotulo": voz_cao.TECLAS[t][2] if t else "",
                "ocupada": ocup.get(t) if t else None, "livres": voz_cao.teclas_livres(ocup), "lidas_do_jogo": do_jogo,
                "teclas": [{"k": k, "rotulo": v[2], "ocupada": ocup.get(k)} for k, v in voz_cao.TECLAS.items()],
                "chave": bool(ch), "chave_fim": ch[-4:] if len(ch) >= 8 else "", "voz_pc": self.cfg.get("earl_voz_pc", True) is not False,
                "ao_vivo_ligado": self.cfg.get("earl_ao_vivo", True) is not False,
                "avisos_voz": self.cfg.get("earl_avisos_voz", True) is not False,
                "voz_cao_gemini": self.cfg.get("gemini_voz_cao", True) is not False,
                "narracao": self.cfg.get("narracao_historia", True) is not False,
                "acoes": self.earl_acoes_ligadas(),
                "contrato_voz": self.cfg.get("contrato_voz", True) is not False,
                "contratos_gemini": self.cfg.get("gemini_contratos", True) is not False,
                "narracao_no_jogo": self.cfg.get("narracao_no_jogo", True) is not False,
                "volume": self.voz_volume("earl"), "volume_narracao": self.voz_volume("narracao"),
                "uso": gemini_uso.resumo(),
                "ocupado": bool(getattr(self, "_earl_pensando", False)),
                "ao_vivo": self._earl_live_info(),
                "conversa": list((self.dados.get("earl_conversa") or [])[-8:])[::-1]}

    # --- os dados que vão junto com a pergunta
    def earl_contexto(self):
        c = getattr(self, "_earl_ctx", None)
        marca = self._earl_marca_tiro()
        if c and time.time() - c[0] < CONTEXTO_S and c[2] == marca:      # 21/12 19h13: tiro novo não espera os 20 s
            return c[1]
        ctx = {}
        for nome, fn in (("agora", self._earl_agora), ("animais_perto", self._earl_perto), ("especies", self._earl_especies),
                         ("mochila", self._earl_mochila), ("tiros", self._earl_tiros), ("historia", self._earl_historia),
                         ("contratos", self.earl_contratos if self.earl_acoes_ligadas() else lambda: None)):
            try:
                v = fn()
                if v:
                    ctx[nome] = v
            except Exception as e:
                print(f"Earl: contexto {nome}:", repr(e))
        conv = (self.dados.get("earl_conversa") or [])[-3:]
        if conv:
            ctx["conversa_anterior"] = [{"pergunta": x.get("pergunta"), "resposta": sem_radio(x.get("resposta"))} for x in conv]
        txt = json.dumps(ctx, ensure_ascii=False, separators=(",", ":"))
        self._earl_ctx = (time.time(), txt, marca)
        ult = (ctx.get("tiros") or {}).get("ultimo_tiro_em_detalhe") or {}
        print("Earl: último tiro nos dados:", ult.get("especie"), "|", ult.get("resultado"), "|", ult.get("quando") or ult.get("hora_do_jogo"))
        return txt

    def _earl_eu(self):
        return (self.estado or {}).get("pos") if self.em_reserva() else None

    def _earl_agora(self):
        import carreira
        import extras
        import painel
        st = self.estado or {}
        nv = self.nivel()
        r = {"no_jogo": bool(self.conectado()) if hasattr(self, "conectado") else None, "na_reserva": bool(self.em_reserva()),
             "jogador": str(st.get("jogador") or "").split("_")[0] or None}
        if nv:
            r["reserva"] = extras.nome_mapa(nv) if hasattr(extras, "nome_mapa") else nv
        if self.em_reserva():
            r["hora_do_jogo"] = _hora(st.get("hora"))
            cl = (st.get("clima") or {}).get("atual")
            if cl:
                r["clima"] = carreira.nome_clima(cl)[0]
            vp = painel._vento_para(self)
            if vp is not None:
                r["vento"] = {"sopra_para": painel._rumo_nome(vp), "vem_de": painel._rumo_nome(vp + 180)}
            cao = st.get("cao") or {}
            if cao.get("raca"):
                r["cao"] = (" e ".join(str(x["nome"]) for x in st.get("caes") or [] if isinstance(x, dict) and x.get("nome"))
                            or str(cao.get("nome") or "") or str(cao["raca"]).split(".")[-2])
        cred = (st.get("moedas") or {}).get("Currency.Credits")
        if cred is not None:
            r["creditos"] = cred
        return r

    def _earl_perto(self):
        eu = self._earl_eu()
        return earl_animais.perto(self, eu) if eu else None

    def _earl_especies(self):
        import painel
        from especies import nome_especie
        nv = self.nivel()
        if not nv:
            return None
        eu = self._earl_eu()
        zonas = self.zonas_ro() if hasattr(self, "zonas_ro") else self.zonas()
        horarios = self.horarios_especies(nv) or {}
        tags = sorted({z.get("especie") for z in zonas if z.get("especie")} | set(horarios))
        try:
            vivos = painel._vivos_tocaia(self) if eu else []
        except Exception:
            vivos = []
        try:
            cen = {e.get("especie"): e for e in (self.censo(nv) or {}).get("especies") or []}
        except Exception:
            cen = {}
        try:
            self.calibrar_regua()
            maiores = populacao._maiores(self.pop_aqui(nv)) if self.pop_aqui(nv) else {}
        except Exception as e:
            print("Earl (faixas de idade):", repr(e))
            maiores = {}
        out = []
        for tag in tags:
            e = {"especie": nome_especie(tag) or tag}
            ce = cen.get(tag) or {}
            for k_de, k_para in (("total", "total_na_reserva"), ("machos", "machos"), ("femeas", "femeas")):
                if isinstance(ce.get(k_de), (int, float)):
                    e[k_para] = ce[k_de]
            fx = earl_animais.faixas_texto(self, tag, maiores.get(tag))       # 28/12: "certifique que ele saiba as faixas de idade"
            if fx:
                e["faixas_de_idade"] = fx
            hz = horarios.get(tag) or {}
            if hz:
                e["horarios_do_jogo"] = {k: _faixas(hz.get(k)) for k in ("comer", "dormir") if hz.get(k)}
                if hz.get("periodo"):
                    e["periodo"] = hz["periodo"]
            if eu:
                def dist(p):
                    return ((p["x"] - eu["x"]) ** 2 + (p["y"] - eu["y"]) ** 2) ** 0.5 / 100
                bichos = sorted(((dist(v), v) for v in vivos if v.get("especie") == tag and isinstance(v.get("x"), (int, float))),
                                key=lambda t: t[0])
                if bichos:
                    d, v = bichos[0]
                    e["mais_perto"] = {"distancia_m": int(d), "direcao": painel._rumo_nome(painel._rumo_bussola(eu, v)),
                                       "fonte": "estimativa da simulação do app" if v.get("fonte") == "simulacao" else "visto agora pelo jogo"}
                    e["ate_1km"] = sum(1 for d_, _ in bichos if d_ <= 1000)
                zs = sorted(((dist(z), z) for z in zonas if z.get("especie") == tag), key=lambda t: t[0])
                pz, vistos = [], set()
                for d, z in zs:
                    tp = ZONA_PT.get(z.get("tipo"), z.get("tipo"))
                    if tp in vistos:
                        continue
                    vistos.add(tp)
                    pz.append({"tipo": tp, "distancia_m": int(d), "direcao": painel._rumo_nome(painel._rumo_bussola(eu, z))})
                if pz:
                    e["zonas_mais_perto"] = pz
            e["armas"] = self._earl_armas(tag)
            out.append(e)
        return out

    def _earl_armas(self, tag):
        try:
            k = self.dados_kit(tag)
        except Exception:
            return None
        if not k.get("pronto"):
            return None
        out = []
        for a in k.get("armas") or []:
            muns = [m["nome"] for m in a.get("municoes") or [] if m.get("tem")]
            if a.get("tem") and muns:
                out.append({"arma": a["nome"], "tipo": a.get("subtipo") or a.get("tipo"), "municoes_que_tem": muns[:3],
                            "na_mochila": bool(a.get("slot")), "indicada": bool(a.get("indicada"))})
        loja = [{"arma": a["nome"], "tipo": a.get("subtipo") or a.get("tipo"), "preco": a.get("preco"), "na_loja": True}
                for a in k.get("armas") or [] if not a.get("tem") and a.get("indicada") and not a.get("dlc")][:2]
        out.sort(key=lambda x: (not x["na_mochila"], not x["indicada"]))
        return (out[:4] + loja) or None

    def _earl_mochila(self):
        if self.earl_acoes_ligadas():                # 22/12: com o número do espaço, para "troca a arma do 2"
            r = self.earl_mochila_espacos()
            if r:
                return r
        lida = self._lida_mochila(pedir=False) if hasattr(self, "_lida_mochila") else None
        if not lida or not lida.get("itens"):
            return None
        cat = {c.get("item"): c for c in self.catalogo() if isinstance(c, dict)}
        itens = []
        for i in lida["itens"]:
            if i.get("tipo") not in ("Inventory.Weapon", "Inventory.Objects") or not i.get("item"):
                continue
            c = cat.get(i["item"]) or {}
            itens.append(c.get("nome") or i["item"])
        return itens or None

    def _earl_tiros(self):
        import missoes
        from especies import nome_especie
        r = {}
        ab = []
        for a in (self.dados.get("abates") or [])[-3:][::-1]:
            ab.append({"especie": a.get("especie_nome") or nome_especie(a.get("especie")), "sexo": a.get("sexo_nome"),
                       "distancia_m": a.get("distancia_m"), "tiros": a.get("tiros"),
                       "onde_pegou": [missoes.nome_orgao(o) for o in a.get("orgaos") or [] if "Flesh" not in o],
                       "segundos_ate_cair": a.get("segundos_ate_morte"), "pontos_trofeu": a.get("pontos_trofeu"),
                       "medalha": a.get("medalha"), "arma": a.get("arma_nome") or a.get("arma"), "municao": a.get("municao_nome") or a.get("municao"),
                       "calibre_certo": a.get("calibre_compativel"), "dia_do_jogo": dia_reserva.dia(a.get("dia_jogo"), a.get("reserva")), "hora_do_jogo": _hora(a.get("hora_jogo"))})
        if ab:
            r["ultimos_abates"] = ab
        abertos = [a for a in self._earl_nao_recolhidos() if a.get("vivo") or a.get("morto") or a.get("vivo") is False][:3]
        if abertos:
            r["acertados_e_nao_recolhidos"] = [self._earl_alvejado(a) for a in abertos]
        try:                                # 21/12 17h11: tudo do tiro mais recente, para "como foi o meu tiro?"
            ult = self.earl_tiro_para_comentar()
            if ult:
                r["ultimo_tiro_em_detalhe"] = ult
        except Exception as e:
            print("Earl (último tiro):", repr(e))
        return r or None

    def _earl_historia(self):
        import historia
        h = self.dados.get("historia") or {}
        if not h.get("iniciada"):
            return None
        out = {"nome": "A Linhagem"}
        lidas = []
        for ch in h.get("lidos") or []:
            if ch.startswith("desc"):
                continue
            try:
                t = historia._tela(h, ch)
            except Exception:
                t = None
            if t:
                lidas.append({"titulo": t.get("titulo"), "texto": " ".join(t.get("texto") or [])[:1500]})
        if lidas:
            out["telas_ja_lidas"] = lidas[-6:]
        feitas = sorted((h.get("feitas") or {}).items(), key=lambda kv: kv[1].get("em") or 0)
        cumpridas = []
        for n, (mid, f) in enumerate(feitas):
            m = historia.resolver(historia.MISSAO.get(mid), h)
            if not m:
                continue
            item = {"missao": f"{m['cap']}.{m['n']}", "titulo": m.get("titulo"), "medalha": f.get("medalha")}
            if n >= len(feitas) - 8:
                item["o_que_descobriu"] = " ".join(m.get("descoberta") or [])[:900]
            cumpridas.append(item)
        if cumpridas:
            out["missoes_cumpridas"] = cumpridas
        esc = [{"decisao": e.get("titulo"), "escolheu": e.get("texto")} for e in h.get("escolhas") or []]
        if esc:
            out["decisoes_tomadas"] = esc
        p = historia.painel(self.dados, self.historia_ctx())
        ms = p.get("missao")
        if ms:
            out["missao_atual"] = {"capitulo": ms.get("cap"), "titulo": ms.get("titulo"), "quem_pede": ms.get("agente_nome"),
                                   "fala": ms.get("fala"), "motivo": ms.get("motivo"), "especie": ms.get("especie_nome"),
                                   "reserva": ms.get("reserva"), "lugar": ms.get("lugar"),
                                   "objetivos": [o.get("txt") + (f" ({o['prog']})" if o.get("prog") else "") for o in ms.get("objetivos") or []],
                                   "extras": [x.get("txt") for x in ms.get("extras") or []], "arma_pedida": ms.get("arma_txt")}
            try:
                kit = self.historia_kit(historia.missao_atual(h)) or {}
                if kit.get("arma"):
                    out["missao_atual"]["kit"] = {"arma": kit["arma"]["nome"], "municao": (kit.get("municao") or {}).get("nome"),
                                                  "montar": [f"{x['nome_encaixe']}: {x['nome']}" for x in kit.get("acessorios") or []]}
            except Exception:
                pass
        if p.get("decisao"):
            out["decisao_esperando"] = {"titulo": p["decisao"].get("titulo"), "texto": p["decisao"].get("texto")}
        out["capitulo_atual"] = p.get("capitulo")
        return out

    def earl_teste(self):
        """Ajustes › Pergunte ao Earl › Testar: uma pergunta curtinha, sem os dados do jogo, e o tamanho dos dados."""
        t0 = time.time()
        ctx = self.earl_contexto()
        t_ctx = time.time() - t0
        t1 = time.time()
        r, erro = chamar_gemini(str(self.cfg.get("gemini_chave") or "").strip(), "{}", pergunta="Diga só: tudo certo.", uso="teste")
        info = {"ok": not erro, "erro": erro, "modelo": (r or {}).get("modelo"), "resposta": (r or {}).get("resposta"),
                "segundos": round(time.time() - t1, 1), "dados_letras": len(ctx), "dados_segundos": round(t_ctx, 2)}
        try:
            req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                         headers={"x-goog-api-key": str(self.cfg.get("gemini_chave") or "").strip()})
            with urllib.request.urlopen(req, timeout=20) as rr:
                ms = json.loads(rr.read().decode("utf-8")).get("models") or []
            info["modelos"] = [m.get("name", "").replace("models/", "") for m in ms
                               if "flash" in m.get("name", "") and "generateContent" in (m.get("supportedGenerationMethods") or [])]
        except Exception as e:
            info["modelos_erro"] = repr(e)
        info["ao_vivo"] = self._earl_live_info()
        print("Earl (teste):", {k: v for k, v in info.items() if k != "resposta"})
        return info

    # --- perguntar
    # 21/12 19h13 (usuário: "perguntei ao Earl como foi o tiro e ele não tinha o registro... Só foi saber na hora de
    # recolher"): o alvejados.json tem o tiro em segundos, mas só o animal ferido e vivo era aceito; o que já tinha caído
    # e estava no chão ficava de fora. E o arquivo não traz "ts": quem diz a ordem dos tiros é "hora" (relógio do jogo).
    def _earl_marca_tiro(self):
        """Muda quando há acerto novo, quando o alvejado cai ou quando um animal é recolhido."""
        try:
            alv = tuple(sorted((k, a.get("tiros") or 0, a.get("vivo"), bool(a.get("morto"))) for k, a in (self.alvejados() or {}).items()))
        except Exception:
            alv = ()
        ab = (self.dados.get("abates") or [])[-1:]
        return str((alv, ab[0].get("id") if ab else None, ab[0].get("ts") if ab else None))

    def _earl_ticks_agora(self):
        """O relógio do jogo na mesma conta do alvejados.json (100 ns desde o ano 1). None fora do jogo."""
        import datetime
        st = self.estado or {}
        try:
            ano, mes, dia = st["data"][:3]
            return ((datetime.date(int(ano), int(mes), int(dia)).toordinal() - 1) * 86400 + float(st["hora"]) * 3600) * 1e7
        except Exception:
            return None

    def _earl_alvejado(self, a):
        """Um animal que levou tiro e ainda não foi recolhido, com tudo o que dá para saber dele antes disso."""
        import missoes
        import painel
        from especies import nome_especie
        id_ = str(a.get("id"))
        pop = (self.pop_aqui() or {}).get("animais") or {}
        censo_ = (pop.get(int(id_)) if id_.isdigit() else None) or {}
        marc = (self.dados.get("marcados") or {}).get(id_) or {}
        todos = (self.cache.json(self.caminho("animais.json"), None) or {}).get("animais") or []
        perto = next((x for x in todos if str(x.get("id")) == id_), None) or {}
        pega = lambda c: next((f[c] for f in (a, marc, perto, censo_) if f.get(c) is not None), None)      # noqa: E731
        esp, sexo, peso = pega("especie"), pega("sexo"), pega("peso_kg")
        caiu = bool(a.get("morto")) or a.get("vivo") is False
        prog = self.prognostico_ferido(a.get("sangue"), bool(a.get("na_hora"))) or {}
        d = {"resultado": "caiu morto, ainda no chão: falta recolher" if caiu else "ferido, ainda vivo" if a.get("vivo")
             else "acertou; o app não sabe se já caiu (longe demais para ver)",
             "especie": (nome_especie(esp) or esp) if esp else None,
             "sexo": "macho" if sexo == 0 else "fêmea" if sexo == 1 else None,
             "peso_kg": round(peso) if isinstance(peso, (int, float)) else None,
             "tiros_que_levou": a.get("tiros"),
             "onde_pegou": [missoes.nome_orgao(o) for o in a.get("orgaos") or [] if "Flesh" not in o] or ["só carne"],
             "pegou_orgao_vital": bool(missoes.acertou_vital(a.get("orgaos"))),
             "atirou_de_torre": True if a.get("torre") else None}
        if not caiu:
            d.update({"sangramento_pct_do_que_mata": prog.get("pct"), "morre_do_ferimento": prog.get("morre"),
                      "segundos_ate_morrer": prog.get("segundos")})
        agora = self._earl_ticks_agora()
        if agora and a.get("hora"):
            h = (agora - a["hora"]) / 1e7 / 3600
            if h >= -0.05:
                d["quando"] = "agora há pouco" if h < 0.5 else f"há {h:.0f} h do jogo" if 1.5 <= h < 24 else \
                    "há cerca de 1 h do jogo" if h < 1.5 else f"há {h / 24:.0f} dia(s) do jogo"
        pos, ori = a.get("pos") or perto, a.get("origem") or {}
        num = lambda p: isinstance(p.get("x"), (int, float)) and isinstance(p.get("y"), (int, float))      # noqa: E731
        metros = lambda p, q: int(((p["x"] - q["x"]) ** 2 + (p["y"] - q["y"]) ** 2) ** 0.5 / 100)          # noqa: E731
        if caiu and num(pos) and num(ori):
            d["distancia_aproximada_do_tiro_m"] = metros(pos, ori)     # até onde caiu; a exata só vem ao recolher
        eu = self._earl_eu()
        # quem desligou "mostrar abatidos" quer achar pelo rastro: o Earl não entrega onde o animal caiu
        if eu and num(pos) and (not caiu or self.cfg.get("mostrar_abatidos", True)):
            d["onde_esta_agora"] = {"distancia_m": metros(pos, eu), "direcao": painel._rumo_nome(painel._rumo_bussola(eu, pos)),
                                    "fazendo": None if caiu else COMPORTAMENTO_PT.get(perto.get("comp"), perto.get("comp"))}
            d["onde_esta_agora"] = {k: v for k, v in d["onde_esta_agora"].items() if v is not None}
        return {k: v for k, v in d.items() if v is not None}

    def _earl_nao_recolhidos(self):
        """Os alvejados ainda não recolhidos, do tiro mais novo para o mais antigo."""
        abatidos = {str(x.get("id")): x.get("tiro_ticks") or 0 for x in (self.dados.get("abates") or [])[-400:]}
        lista = [a for k, a in (self.alvejados() or {}).items() if k not in abatidos]
        return sorted(lista, key=lambda x: -(x.get("hora") or 0))

    def earl_tiro_para_comentar(self):
        """O tiro mais recente (abatido, caído no chão ou ferido) com tudo o que o app sabe dele. None sem tiro."""
        import missoes
        from especies import nome_especie
        ab = (self.dados.get("abates") or [])[-1:]
        novos = self._earl_nao_recolhidos()[:1]
        if novos and (not ab or (novos[0].get("hora") or 0) > (ab[0].get("tiro_ticks") or 0)):
            return self._earl_alvejado(novos[0])
        if not ab:
            return None
        a = ab[0]
        nm = a.get("nota_manejo") or {}
        d = {"resultado": "abatido", "especie": a.get("especie_nome") or nome_especie(a.get("especie")), "sexo": a.get("sexo_nome"),
             "peso_kg": round(a["peso_kg"]) if isinstance(a.get("peso_kg"), (int, float)) else None,
             "distancia_m": a.get("distancia_m"), "tiros": a.get("tiros"),
             "onde_pegou": a.get("orgaos_nome") or [missoes.nome_orgao(o) for o in a.get("orgaos") or []],
             "pegou_orgao_vital": a.get("vital"), "segundos_ate_cair": a.get("segundos_ate_morte"),
             "arma": a.get("arma_nome") or a.get("arma"), "calibre_certo_para_a_especie": a.get("calibre_compativel"),
             "com_luneta": a.get("tem_luneta"), "atirou_de": a.get("estrutura_tipo"),
             "altura_acima_do_animal_m": a.get("de_cima_m"), "animal_veio_atraido": a.get("atraido"),
             "pontos_de_trofeu": a.get("pontos_trofeu"), "medalha": {1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}.get(a.get("medalha_nivel")),
             "manejo_da_reserva": nm.get("motivos"), "hora_do_jogo": _hora(a.get("hora_jogo")), "clima": a.get("clima")}
        return {k: v for k, v in d.items() if v is not None}

    def earl_comentar_tiro(self, origem="tecla"):
        """21/12 16h35 (usuário escolheu "Earl comenta o tiro"): toque curto na tecla do Earl. Ele diz se o último tiro foi
        bom, por quê e o que mudar. Sem tiro nenhum, o app responde sozinho (não gasta a chave)."""
        tiro = self.earl_tiro_para_comentar()
        if not tiro:
            self._earl_mostrar(PERGUNTA_TIRO, "Ainda não vi nenhum tiro seu para comentar.")
            return {"ok": True, "resposta": "Ainda não vi nenhum tiro seu para comentar.", "sem_tiro": True}
        texto = (PERGUNTA_TIRO + " Foi bom? Por quê? O que eu faço diferente no próximo? Fale só deste tiro, em até 3 frases. "
                 "DADOS DESTE TIRO: " + json.dumps(tiro, ensure_ascii=False, separators=(",", ":")))
        return self.earl_perguntar(texto=texto, origem=origem, mostrar=PERGUNTA_TIRO)

    def earl_perguntar(self, texto=None, audio=None, origem="app", mostrar=None):
        """Faz a pergunta (texto ou áudio WAV). Mostra no jogo, fala e guarda na conversa. → dict para a tela.
        mostrar: o que fica na conversa no lugar do texto mandado (o "comenta o tiro" manda os dados do tiro junto)."""
        if self.cfg.get("earl_ia") is not True:
            return {"ok": False, "erro": "Ligue o Pergunte ao Earl em Ajustes › Voz e Earl."}
        if not texto and not audio:
            return {"ok": False, "erro": "Escreva a pergunta."}
        self._earl_uso = time.time()
        lv = self._earl_live_pronto() if texto and not audio else None
        if lv:
            t0 = time.time()
            try:
                resp = lv.texto(self.earl_contexto(), texto, origem=origem, mostrar=mostrar)
            except Exception as e:
                resp = None
                print("Earl ao vivo (texto):", repr(e))
            if not resp and lv._turno.get("fez"):      # já fez o que foi pedido, só não falou: não pede de novo (faria duas vezes)
                resp = " ".join(lv._turno["fez"])
                self._earl_mostrar(texto, resp)
            if resp:
                print(f"Earl ao vivo: pergunta escrita respondida em {time.time() - t0:.1f} s")
                return {"ok": True, "pergunta": mostrar or texto, "resposta": sem_radio(resp), "origem": origem, "modelo": "ao vivo", "ts": time.time()}
        if not self._earl_trava.acquire(blocking=False):
            return {"ok": False, "erro": "O Earl ainda está respondendo a pergunta anterior."}
        self._earl_pensando = True
        try:
            t0 = time.time()
            ctx = self.earl_contexto()
            t1 = time.time()
            r, erro = chamar_gemini(str(self.cfg.get("gemini_chave") or "").strip(), ctx, pergunta=texto, audio_wav=audio,
                                    acoes=self.earl_acoes_ligadas())
            print(f"Earl: dados {len(ctx)} letras em {t1 - t0:.1f} s; Gemini {time.time() - t1:.1f} s"
                  + (f" ({r['modelo']})" if r else ""))
        finally:
            self._earl_pensando = False
            self._earl_trava.release()
        if erro:
            print("Earl:", erro)
            if origem == "tecla":
                self._earl_mostrar("", erro, erro=True)     # perguntou pela tecla: ouve o motivo
            return {"ok": False, "erro": erro}
        if r.get("acao"):                  # sem conexão ao vivo: a ação veio escrita na resposta; quem diz o que aconteceu é o app
            ac = dict(r["acao"])
            self._earl_vez_escrita = getattr(self, "_earl_vez_escrita", 0) + 1
            feito = self.earl_executar(ac.pop("funcao"), ac, f"e{self._earl_vez_escrita}", texto or r.get("pergunta") or "")
            r["resposta"] = feito.get("falar") or r["resposta"]
        item = {"ts": time.time(), "pergunta": mostrar or r["pergunta"] or (texto or ""), "resposta": sem_radio(r["resposta"]), "origem": origem,
                "modelo": r["modelo"]}
        with self.lock:
            conv = self.dados.setdefault("earl_conversa", [])
            conv.append(item)
            del conv[:-HISTORICO]
            self.salvar_pendente = True
        self._earl_ctx = None              # a conversa nova entra no próximo contexto
        self._earl_mostrar(item["pergunta"], item["resposta"])
        return {"ok": True, **item}

    def _earl_mostrar(self, pergunta, resposta, erro=False):
        """21/12 8h25 (usuário: "não precisa de card na tela. Com a resposta.. somente a voz"): a resposta (ou o motivo de
        não ter resposta) sai falada no PC, sem card; o celular fala também, se a fala dele estiver ligada."""
        self.aviso_tecla = {"ts": time.time(), "texto": ("Earl: " if not erro else "") + resposta, "falar": True}
        if self.cfg.get("earl_voz_pc", True) is not False:
            threading.Thread(target=falar_pc, args=(resposta, self.voz_volume("earl")), daemon=True).start()

    # --- a tecla
    def _earl_live_info(self):
        lv = getattr(self, "_earl_live", None)
        if not lv:
            return None
        return {"pronto": lv.pronto(), "erro": lv.erro, "modelo": lv.modelo(), "quedas_10min": sum(1 for q in lv.quedas if time.time() - q < 600),
                "manter": lv.manter}

    def _earl_live_cuidar(self):
        """Mantém a conexão ao vivo aberta (como o app do engenheiro) enquanto o Earl está ligado com chave."""
        chave = str(self.cfg.get("gemini_chave") or "").strip()
        # 21/12 9h50: ligada com o jogo aberto (é quando a tecla vale) e por 5 min depois de uma pergunta escrita;
        # com o PC parado o dia todo ela só ficava caindo e religando
        em_uso = bool(self.conectado()) or time.time() - getattr(self, "_earl_uso", 0) < 300
        quer = (self.cfg.get("earl_ia") is True and bool(chave) and os.name == "nt"
                and self.cfg.get("earl_ao_vivo", True) is not False and em_uso)
        lv = getattr(self, "_earl_live", None)
        tocar = self.cfg.get("earl_voz_pc", True) is not False
        if lv and (not quer or lv.chave != chave or bool(lv.funcoes) != self.earl_acoes_ligadas()):
            lv.parar()
            self._earl_live = lv = None
        if quer and not lv:
            acoes = self.earl_acoes_ligadas()
            self._earl_live = earl_live.EarlLive(chave, SISTEMA_LIVE + (earl_acoes.REGRA if acoes else ""), self._earl_live_respondeu, tocar=tocar,
                                                 funcoes=earl_acoes.FUNCOES if acoes else None, ao_agir=self.earl_executar if acoes else None)
            self._earl_live.ao_cortar = self._earl_live_cortou
            self._earl_live.volume = lambda: self.voz_volume("earl")
        elif lv:
            lv.tocar_voz = tocar
        if lv and self.cfg.get("earl_manter") in ("vazio", "audio", "nada") and lv.manter != self.cfg["earl_manter"]:
            lv.manter = self.cfg["earl_manter"]

    def _earl_live_respondeu(self, pergunta, resposta, origem):
        if origem == "aviso":                    # aviso falado: não é conversa (o texto já saiu no app)
            print("Earl ao vivo (aviso):", resposta)
            return
        if sem_radio(resposta) != str(resposta or "").strip():
            print("Earl ao vivo: ainda falou fecho de rádio:", str(resposta)[-50:])      # na voz não dá para cortar: só a regra evita
        item = {"ts": time.time(), "pergunta": pergunta, "resposta": sem_radio(resposta), "origem": origem, "modelo": "ao vivo"}
        with self.lock:
            conv = self.dados.setdefault("earl_conversa", [])
            conv.append(item)
            del conv[:-HISTORICO]
            self.salvar_pendente = True
        self._earl_ctx = None
        lv = getattr(self, "_earl_live", None)
        falou_pc = bool(lv and lv.tocar_voz)
        self.aviso_tecla = {"ts": time.time(), "texto": "Earl: " + resposta, "falar": not falou_pc}

    def earl_falar_aviso(self, texto):
        """21/12 (usuário: "tudo que for voz" pelo Gemini; o que é só escrito fica como hoje): os avisos que já saíam
        falados (espreita, missão urgente, alvo abatido) saem com a voz do Earl, pela conexão ao vivo que já está aberta,
        com as palavras dele. → True se o PC vai falar (aí o app não fala de novo). Sem chave, sem conexão ou com o Earl
        respondendo uma pergunta: False, e o aviso sai como sempre saiu."""
        if (not texto or self.cfg.get("earl_avisos_voz", True) is False or self.cfg.get("avisos_falados", True) is False
                or self.cfg.get("earl_ia") is not True or self.cfg.get("earl_voz_pc", True) is False):
            return False
        lv = self._earl_live_pronto()
        if not lv or not lv.tocar_voz or lv._turno.get("origem"):
            return False

        def vai():
            try:
                fim = time.time() + 15                  # o Earl ainda está terminando de falar: espera a vez
                while lv.alto and lv.alto.tocando() and time.time() < fim:
                    time.sleep(0.2)
                t = lv.aviso(texto)
                if t is None or not t["fim"].wait(20) or not t.get("som"):
                    print("Earl ao vivo (aviso): não falou; vai a voz do Windows")
                    falar_pc(texto, self.voz_volume("earl"))
            except Exception as e:
                print("Earl ao vivo (aviso):", repr(e))
                falar_pc(texto, self.voz_volume("earl"))
        threading.Thread(target=vai, daemon=True).start()
        return True

    def _earl_live_cortou(self, origem):
        """21/12 14h42: a resposta ao vivo foi cortada (o Earl leu etiqueta do app em vez de responder). Na tecla, o caçador
        ouve que precisa repetir; na pergunta escrita o app já cai no jeito sem conexão ao vivo."""
        if origem == "tecla":
            self.aviso_tecla = {"ts": time.time(), "texto": "O Earl não ouviu direito. Segure a tecla e pergunte de novo.", "falar": False}
            if self.cfg.get("earl_voz_pc", True) is not False:
                threading.Thread(target=falar_pc, args=("Não ouvi direito. Repete aí.", self.voz_volume("earl")), daemon=True).start()

    def earl_teste_aviso(self, texto):
        """Teste: o Earl diz o recado pela conexão ao vivo. → o que ele falou (transcrição), se foi cortado e os tempos."""
        self._earl_uso = time.time()
        lv = self._earl_live_pronto()
        if not lv:
            return {"ok": False, "erro": "A conexão ao vivo não está ligada (abra o jogo ou faça uma pergunta escrita antes)."}
        t = lv.aviso(texto)
        if t is None:
            return {"ok": False, "erro": "O Earl está ocupado com outra fala."}
        fechou = t["fim"].wait(25)
        return {"ok": bool(fechou and t.get("som") and not t.get("cortada")), "falou": t["resposta"].strip(),
                "cortada": bool(t.get("cortada")), "comecou_s": t.get("som"), "pronta_s": t.get("gerou")}

    def _earl_live_pronto(self):
        lv = getattr(self, "_earl_live", None)
        return lv if lv and lv.pronto() else None

    def cuidar_earl(self):
        try:
            self._earl_live_cuidar()
        except Exception as e:
            print("Earl ao vivo (ligar):", repr(e))
        ligado = self.cfg.get("earl_ia") is True and bool(self.earl_tecla()) and os.name == "nt"
        t = getattr(self, "_earl_thread", None)
        if ligado and not (t and t.is_alive()):
            self._earl_parar = False
            self._earl_thread = threading.Thread(target=self._earl_laco, daemon=True)
            self._earl_thread.start()
        elif not ligado and t and t.is_alive():
            self._earl_parar = True

    def _earl_laco(self):
        while not getattr(self, "_earl_parar", False):
            tecla = self.earl_tecla()
            if not tecla or not (voz_cao.tecla_apertada(voz_cao.TECLAS[tecla][0]) and self.em_reserva() and voz_cao.jogo_na_frente()):
                time.sleep(0.03)
                continue
            try:
                self._earl_ouvir(voz_cao.TECLAS[tecla][0])
            except Exception as e:
                print("Earl (tecla):", repr(e))
            while voz_cao.tecla_apertada(voz_cao.TECLAS[tecla][0]):
                time.sleep(0.03)

    def _earl_toque(self):
        """Tecla solta cedo demais para ser pergunta: só o bipe grave. (21/12 17h11, usuário: "O botão do Earl pode ser um
        só. Assim eu pergunto direto pra ele o que quero saber": o toque curto deixou de comentar o tiro.)"""
        voz_cao.bipe(330, 120)

    def _earl_ouvir(self, vk):
        self._earl_uso = time.time()
        lv = self._earl_live_pronto()
        fim = time.time() + 1.5
        while not lv and getattr(self, "_earl_live", None) and time.time() < fim:    # religando: espera um instante
            time.sleep(0.05)
            lv = self._earl_live_pronto()
        if lv:
            try:
                return self._earl_ouvir_ao_vivo(lv, vk)
            except Exception as e:
                print("Earl ao vivo (tecla):", repr(e))
                return
        if getattr(self, "_earl_pensando", False):
            voz_cao.bipe(330, 120)
            return
        voz_cao.bipe(880)
        blocos, inicio = [], time.time()
        mic = voz_cao.Microfone()
        mic.abrir()
        try:
            while voz_cao.tecla_apertada(vk) and time.time() - inicio < MAX_FALA_S:
                blocos += mic.ler()
                time.sleep(0.02)
            time.sleep(0.15)
            blocos += mic.ler()
        finally:
            mic.fechar()
        wav, seg = wav_de(blocos)
        if time.time() - inicio < TOQUE_S + 0.15:          # (0,15 s é a espera do fim da gravação)
            return self._earl_toque()
        if seg < MIN_FALA_S:
            voz_cao.bipe(330, 120)
            return
        voz_cao.bipe(660)
        voz_cao.bipe(990)
        threading.Thread(target=self.earl_perguntar, kwargs={"audio": wav, "origem": "tecla"}, daemon=True).start()

    def _earl_ouvir_ao_vivo(self, lv, vk):
        """Ao vivo: os dados vão na hora, a fala vai sendo enviada enquanto a tecla está apertada (de 100 em 100 ms)."""
        voz_cao.bipe(880)
        inicio = time.time()
        mic = voz_cao.Microfone()
        mic.abrir()                                        # o microfone abre já: os dados do app são montados depois
        total, junto, comecou = 0, bytearray(), False
        try:
            while voz_cao.tecla_apertada(vk) and time.time() - inicio < MAX_FALA_S:
                for b in mic.ler():
                    junto += b.tobytes()
                if not comecou and time.time() - inicio >= TOQUE_S:
                    lv.voz_inicio(self.earl_contexto())    # passou do toque curto: é pergunta falada
                    comecou = True
                if comecou and len(junto) >= 3200:         # 100 ms de áudio a 16 kHz
                    lv.voz_audio(bytes(junto))
                    total += len(junto)
                    junto = bytearray()
                time.sleep(0.02)
            if comecou:
                time.sleep(0.15)
                for b in mic.ler():
                    junto += b.tobytes()
                lv.voz_audio(bytes(junto))
                total += len(junto)
        finally:
            mic.fechar()
            if comecou:
                lv.voz_fim()
        if not comecou:
            return self._earl_toque()
        if total / 32000.0 < MIN_FALA_S:
            voz_cao.bipe(330, 120)
            return
        voz_cao.bipe(990)
