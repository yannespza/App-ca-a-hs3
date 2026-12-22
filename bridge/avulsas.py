"""Pedidos de moradores nos contratos (21/12/2026; o usuário escolheu "missões avulsas" entre os usos da chave do Gemini).

O contrato continua sendo criado e conferido pelo app, como sempre: espécie, quantidade, regra e pagamento não mudam.
O Gemini só escreve QUEM da região fez o pedido e POR QUÊ, em uma ou duas frases, para o contrato ter uma pequena
história. Os moradores são uma lista fixa por reserva (os mesmos nomes voltam, e nenhum é da história "A Linhagem").

- Um pedido ao Gemini serve para todas as ofertas novas de uma vez.
- Sem chave, sem internet ou sem cota: o contrato aparece como antes, só com a fala de quem contrata.
- O texto que não passa na conferência (morador de fora da lista, número, nome da história) é descartado.
"""
import json
import re
import threading
import time
import urllib.error
import urllib.request

import ameaca
import gemini_uso
import narrador

URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
MODELOS = ("gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.5-flash")
TOTAL_S = 30
NOVA_TENTATIVA_S = 900          # falhou: só tenta de novo depois disso
MAX_POR_PEDIDO = 8

MORADORES = {
    "Colorado": [("Dona Marta", "dona da pousada da estrada"), ("Hank", "apicultor do vale"), ("Ruth", "professora da escola"),
                 ("Abe", "dono do posto de gasolina"), ("Irmã Clara", "da cozinha comunitária"), ("Seu Otto", "criador de ovelhas"),
                 ("Josie", "veterinária da região"), ("Bill Corvo", "guia de pesca do lago"), ("Nora", "dona do armazém"),
                 ("Velho Sam", "marceneiro")],
    "Texas": [("Seu Ramiro", "vaqueiro do rancho vizinho"), ("Lupe", "cozinheira da cantina"), ("Doc Hayes", "veterinário da região"),
              ("Dona Estela", "dona da venda da estrada"), ("Chico", "cercador"), ("Rosa", "criadora de cabras"),
              ("Padre Anselmo", "da capela"), ("Tom Barril", "dono do bar"), ("Inês", "professora da escola rural"),
              ("Zeca Poeira", "tratorista")],
}
MORADORES_PADRAO = [("Dona Marta", "dona da pousada"), ("Hank", "apicultor"), ("Ruth", "professora"), ("Abe", "dono do posto"),
                    ("Josie", "veterinária"), ("Nora", "dona do armazém"), ("Seu Otto", "criador de ovelhas"), ("Velho Sam", "marceneiro")]
# 22/12: a voz de cada morador no card de contrato cumprido (sempre a mesma) e o jeito de falar
VOZ_MORADOR = {
    "Dona Marta": ("Gacrux", "innkeeper, older woman, warm and motherly"), "Hank": ("Achird", "beekeeper, gentle and slow"),
    "Ruth": ("Kore", "school teacher, clear and kind"), "Abe": ("Zubenelgenubi", "gas station owner, easygoing"),
    "Irmã Clara": ("Vindemiatrix", "nun who runs a community kitchen, soft and cheerful"),
    "Seu Otto": ("Schedar", "old sheep farmer, dry and tired"), "Josie": ("Sulafat", "country vet, young woman, practical"),
    "Bill Corvo": ("Rasalgethi", "fishing guide, low voice, unhurried"), "Nora": ("Aoede", "shopkeeper, lively woman"),
    "Velho Sam": ("Alnilam", "old carpenter, hoarse and calm"),
    "Seu Ramiro": ("Sadaltager", "old cowboy, steady and respectful"), "Lupe": ("Autonoe", "cantina cook, lively and warm woman"),
    "Doc Hayes": ("Zubenelgenubi", "country vet, calm man"), "Dona Estela": ("Gacrux", "roadside store owner, older woman, firm and kind"),
    "Chico": ("Sadachbia", "fence worker, cheerful young man"), "Rosa": ("Leda", "goat farmer, young woman, direct"),
    "Padre Anselmo": ("Enceladus", "village priest, soft and slow"), "Tom Barril": ("Fenrir", "bar owner, loud and jolly"),
    "Inês": ("Despina", "rural school teacher, gentle woman"), "Zeca Poeira": ("Achird", "tractor driver, laid back"),
}
for _n, (_v, _j) in VOZ_MORADOR.items():
    narrador.VOZES["m:" + _n], narrador.NOMES["m:" + _n] = _v, _n
    narrador.ESTILOS["m:" + _n] = f"{_j}; Brazilian Portuguese, countryside, thanking someone for a favor"

# nomes e coisas da história: não entram em pedido avulso (não contradizer nem adiantar nada)
PROIBIDO = re.compile(r"\b(walter|penway|cole|trapper|linhagem|xerife|capataz|earl)\b", re.I)

SISTEMA = """Você escreve pequenas histórias para contratos de caça de um jogo, em português do Brasil.
Para cada contrato da lista, escolha UM morador da lista de moradores e escreva o MOTIVO do pedido dele: uma ou duas
frases curtas (até 200 caracteres), em terceira pessoa, simples e concretas, com cara de vida de interior.
Regras:
1. O motivo combina com o objetivo e com a fala de quem contrata. Não mude nem acrescente regra, espécie, lugar ou prazo.
2. Sem números, sem valores e sem nome de arma.
3. Não cite ninguém fora da lista de moradores. Não comece com o nome do morador (ele já aparece antes do texto).
4. Varie os moradores e os motivos: comida, festa, prejuízo na criação, curiosidade, promessa, aposta, conserto, remédio caseiro.
5. Caçar bicho fraco ou contar animais também tem motivo de morador (o bando perto da cerca, a horta, a estrada).
6. Contrato com "ameaca": true: o motivo é o predador rondando a área do morador e assustando a criação ou as pessoas; diga
   "por perto" ou "aqui perto", sem nome de lugar. Contrato com "ameaca": false: não diga que o bicho ronda, ataca ou ameaça
   algum lugar, porque ele vale em qualquer canto da reserva.
7. AGRADECIMENTO: o que esse morador diz ao caçador quando o serviço termina: uma frase falada, em primeira pessoa, até 120
   caracteres, ligada ao motivo, com o gênero certo (obrigado ou obrigada). Sem números e sem prometer pagamento."""


def moradores_de(reserva):
    return MORADORES.get(str(reserva or ""), MORADORES_PADRAO)


def conferir(item, ids, lista):
    """Um item da resposta → {"quem", "motivo"} ou None se não serve."""
    if not isinstance(item, dict) or item.get("id") not in ids:
        return None
    nome = str(item.get("morador") or "").strip()
    oficio = dict(lista).get(nome)
    motivo = " ".join(str(item.get("motivo") or "").split())
    if not oficio or not 20 <= len(motivo) <= 260:
        return None
    if re.search(r"\d", motivo) or PROIBIDO.search(motivo):
        return None
    if motivo[-1] not in ".!?…":
        motivo += "."
    saida = {"quem": f"{nome}, {oficio}", "motivo": motivo}
    # 22/12: o agradecimento que não serve só some (o card usa uma frase pronta); o pedido continua valendo
    ob = " ".join(str(item.get("agradecimento") or "").split()).strip("“”\"")
    if 10 <= len(ob) <= 180 and not re.search(r"\d", ob) and not PROIBIDO.search(ob):
        saida["obrigado"] = ob if ob[-1] in ".!?…" else ob + "."
    return saida


def pedir_motivos(chave, contratos, reserva, abrir=urllib.request.urlopen, total=TOTAL_S):
    """contratos: [{"id", "titulo", "objetivo", "fala", "contratante"}] → ({id: {"quem", "motivo"}}, erro | None)."""
    if not chave or not contratos:
        return {}, "sem chave"
    lista = moradores_de(reserva)
    ids = {c["id"] for c in contratos}
    esquema = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "id": {"type": "STRING", "enum": sorted(ids)}, "morador": {"type": "STRING", "enum": [n for n, _ in lista]},
        "motivo": {"type": "STRING"}, "agradecimento": {"type": "STRING"}}, "required": ["id", "morador", "motivo", "agradecimento"]}}
    texto = ("RESERVA: " + str(reserva or "reserva de caça") + "\nMORADORES: " + "; ".join(f"{n} ({o})" for n, o in lista)
             + "\nCONTRATOS: " + json.dumps(contratos, ensure_ascii=False))
    inicio, ultimo = time.time(), "sem resposta"
    tentativas = [(m, p) for m in MODELOS for p in ((True, False) if "lite" in m else (False,))]
    while tentativas:
        modelo, pensar = tentativas.pop(0)
        resta = total - (time.time() - inicio)
        if resta < 3:
            break
        cfg = {"responseMimeType": "application/json", "responseSchema": esquema, "temperature": 1.0, "maxOutputTokens": 2000}
        if pensar:
            cfg["thinkingConfig"] = {"thinkingLevel": "minimal"}
        corpo = {"systemInstruction": {"parts": [{"text": SISTEMA}]}, "contents": [{"role": "user", "parts": [{"text": texto}]}],
                 "generationConfig": cfg}
        req = urllib.request.Request(URL.format(modelo=modelo), data=json.dumps(corpo).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": chave})
        try:
            with abrir(req, timeout=min(20, resta)) as r:
                resp = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                txt = e.read().decode("utf-8", "replace")
            except Exception:
                txt = ""
            ultimo = f"erro {e.code}"
            if e.code == 429:
                gemini_uso.registrar("contratos", modelo, "cota_dia" if "PerDay" in txt else "cota_minuto")
            elif e.code in (500, 502, 503, 504):
                gemini_uso.registrar("contratos", modelo, "cheio")
            else:
                gemini_uso.registrar("contratos", modelo, "erro")
            if e.code == 400 and pensar and "thinking" in txt.lower():
                continue
            if e.code in (401, 403):
                return {}, ultimo
            tentativas = [t for t in tentativas if t[0] != modelo]
            continue
        except (urllib.error.URLError, OSError, ValueError) as e:
            if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError) or "timed out" in str(e):
                gemini_uso.registrar("contratos", modelo, "mudo")
            ultimo = f"sem resposta ({e!r})"[:120]
            tentativas = [t for t in tentativas if t[0] != modelo]
            continue
        gemini_uso.registrar("contratos", modelo, "ok")
        bruto = "".join(p.get("text") or "" for c in (resp.get("candidates") or [])[:1]
                        for p in ((c.get("content") or {}).get("parts") or []) if not p.get("thought"))
        try:
            itens = json.loads(bruto)
        except ValueError:
            return {}, "resposta estranha"
        saida = {}
        for it in itens if isinstance(itens, list) else []:
            ok = conferir(it, ids, lista)
            if ok and it["id"] not in saida:
                saida[it["id"]] = ok
        return saida, None
    return {}, ultimo


# ---------------------------------------------------------------- parte do app (mixin do Companion)
class Avulsas:
    def avulsas_ligado(self):
        return self.cfg.get("gemini_contratos", True) is not False and bool(str(self.cfg.get("gemini_chave") or "").strip())

    @staticmethod
    def avulsa_serve(m):
        """Contrato que ganha pedido de morador: os comuns do app. Os de hora marcada (espreita do Earl, veterano urgente)
        já têm a história deles, que é o animal visto agora."""
        return (isinstance(m, dict) and m.get("status") in ("oferta", "ativa") and m.get("origem") == "local"
                and not m.get("tocaia_earl") and not m.get("prazo_min") and not m.get("urgente") and not m.get("pedido"))

    def avulsas_cuidar(self):
        """Chamada no ciclo do app: se há oferta sem pedido de morador, pede os textos em segundo plano (um pedido para todas)."""
        if not self.avulsas_ligado() or getattr(self, "_avulsas_rodando", False):
            return
        agora = time.time()
        if agora < getattr(self, "_avulsas_espera", 0):
            return
        reserva = self.reserva()
        faltam = [m for m in self.dados.get("missoes") or []
                  if self.avulsa_serve(m) and not (m["status"] == "oferta" and ameaca.serve(m) and not m.get("ameaca"))
                  and agora - (m.get("pedido_tentou") or 0) > NOVA_TENTATIVA_S][:MAX_POR_PEDIDO]
        if not faltam or not reserva:
            self._avulsas_espera = agora + 20
            return
        import missoes
        nomes_ag = {"guarda": "o guarda-florestal", "acougueiro": "o açougueiro", "atirador": "o atirador esportivo",
                    "adestrador": "o adestrador de cães"}
        pedido = []
        for m in faltam:
            m["pedido_tentou"] = agora
            try:
                ag = missoes.agente_de(m)
            except Exception:
                ag = None
            pedido.append({"id": m["id"], "titulo": m.get("titulo"), "objetivo": m.get("descricao"), "fala": m.get("fala"),
                           "ameaca": bool(m.get("ameaca")), "contratante": nomes_ag.get(ag) or "Earl, o caçador velho da sede"})
        chave = str(self.cfg.get("gemini_chave") or "").strip()
        self._avulsas_rodando = True
        self._avulsas_ultimo = None

        def rodar():
            try:
                achados, erro = pedir_motivos(chave, pedido, reserva)
                self._avulsas_ultimo = {"pedidos": len(pedido), "achados": achados, "erro": erro}
                if erro:
                    print("pedidos de moradores:", erro)
                    self._avulsas_espera = time.time() + 300
                if achados:
                    with self.lock:
                        n = 0
                        for m in self.dados.get("missoes") or []:
                            if m.get("id") in achados and self.avulsa_serve(m):
                                m["pedido"] = achados[m["id"]]
                                n += 1
                        if n:
                            self.salvar_pendente = True
                            self._snap = None
                    print(f"pedidos de moradores: {len(achados)} de {len(pedido)} contratos ganharam história")
            except Exception as e:
                print("pedidos de moradores:", repr(e))
            finally:
                self._avulsas_rodando = False
        threading.Thread(target=rodar, daemon=True).start()
