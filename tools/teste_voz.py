"""Testes dos comandos do cão por voz (bridge/voz_cao.py): frases, assobio e a opção nos Ajustes.
O reconhecedor do Windows e o microfone só existem no PC do usuário; aqui vale a parte que não depende deles.
python tools/teste_voz.py"""
import array
import math
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "bridge"))

import voz_cao  # noqa: E402

falhas = 0


def confere(cond, nome):
    global falhas
    print(("ok   " if cond else "FALHA ") + nome)
    if not cond:
        falhas += 1


# ---- frases (09/12: palavras por tipo de cão)
confere(voz_cao.tipo_do_cao("Companion.Type.Retriever.Labrador.Black") == "Retriever", "Labrador = tipo Retriever")
confere(voz_cao.tipo_do_cao("Companion.Type.Bayer.CoonHound.b") == "Bayer", "Coonhound = tipo Bayer (acuar)")
confere(voz_cao.tipo_do_cao("Companion.Type.Bayer.AmericanFoxHound") == "Bayer", "Foxhound = tipo Bayer (acuar)")
confere(voz_cao.tipo_do_cao("Companion.Type.Pointer.Oska") == "Pointer", "Braco de pelo longo = Pointer")
confere(voz_cao.tipo_do_cao("Companion.Type.BloodHound") == "BloodHound", "Bávaro = BloodHound")
confere(voz_cao.tipo_do_cao("Companion.Type.Beagler.Beagle") == "Beagler", "Beagle = Beagler")
confere(voz_cao.tipo_do_cao(None) is None and voz_cao.tipo_do_cao("lixo") is None, "sem cão ou raça estranha: sem tipo")

lab = voz_cao.montar_frases([], {}, "Retriever")
coon = voz_cao.montar_frases([], {}, "Bayer")
braco = voz_cao.montar_frases([], {}, "Pointer")
bav = voz_cao.montar_frases([], {}, "BloodHound")
bea = voz_cao.montar_frases([], {}, "Beagler")
for nome, fr in (("Labrador", lab), ("Coonhound", coon), ("Braco", braco), ("Bávaro", bav), ("Beagle", bea)):
    confere(voz_cao.acao_da_frase("Vem", fr) == "Callback", f"{nome}: \"vem\" chama")
    confere(voz_cao.acao_da_frase("fica", fr) == "Stay", f"{nome}: \"fica\" = fica")
    confere(voz_cao.acao_da_frase("vai lá", fr) == "mira", f"{nome}: \"vai lá\" = onde você mira")
    confere(voz_cao.acao_da_frase("junto", fr) == "Heel", f"{nome}: \"junto\" = junto")
confere(voz_cao.acao_da_frase("PEGA", coon) == "Baying", "Coonhound: \"PEGA\" = acuar (pedido do usuário)")
confere(voz_cao.acao_da_frase("pega pega", coon) == "Baying", "Coonhound: \"pega pega\" = acuar")
confere(voz_cao.acao_da_frase("pega pega pega", coon) == "Baying", "Coonhound: \"pega pega pega\" = acuar")
confere(voz_cao.acao_da_frase("pega ele", coon) == "Baying", "Coonhound: \"pega ele\" = acuar")
confere(voz_cao.acao_da_frase("pega", lab) == "Retrieve", "Labrador: \"pega\" continua buscar")
confere(voz_cao.acao_da_frase("busca", lab) == "Retrieve", "Labrador: \"busca\" = traz")
confere(voz_cao.acao_da_frase("cheira isso", lab) == "Trail", "Labrador: \"cheira isso\" = rastrear")
confere(voz_cao.acao_da_frase("procura", braco) == "Search", "Braco: \"procura\" = procurar e apontar")
confere(voz_cao.acao_da_frase("aponta", braco) == "Search", "Braco: \"aponta\" = procurar e apontar")
confere(voz_cao.acao_da_frase("procura", bav) == "Trail", "Bávaro: \"procura\" = rastrear sangue")
confere(voz_cao.acao_da_frase("cheira isso", bav) == "Trail", "Bávaro: \"cheira isso\" = rastrear sangue")
confere(voz_cao.acao_da_frase("toca", bea) == "Beagle", "Beagle: \"toca\" = tocar a caça")
confere(voz_cao.acao_da_frase("levanta a caça", bea) == "Beagle", "Beagle: \"levanta a caça\" = tocar a caça")
confere(voz_cao.acao_da_frase("persegue", bea) == "Beagle" and voz_cao.acao_da_frase("perseguir", bea) == "Beagle", "Beagle: \"persegue\" = PERSEGUIR do jogo")
confere(voz_cao.acao_da_frase("pega", bea) is None, "Beagle: \"pega\" não manda nada (não é dele)")
confere(voz_cao.acao_da_frase("examina", lab) == "Follow", "\"examina\" = EXAMINE do jogo (Follow)")
confere(voz_cao.acao_da_frase("segue", lab) is None, "\"segue\" saiu (o Follow do jogo é examinar, não seguir)")
confere(voz_cao.acao_da_frase("muito bem", coon) == "Treat", "\"muito bem\" = carinho")
sem = voz_cao.montar_frases([], {}, None)
confere(voz_cao.acao_da_frase("pega", sem) == "Retrieve", "sem tipo: \"pega\" = buscar (como antes)")
confere(voz_cao.acao_da_frase("abacaxi", lab) is None, "palavra fora da lista não manda nada")
confere(voz_cao.acao_da_frase("", lab) is None, "texto vazio não manda nada")
# 10/12 (usuário: "falo VEM e ele dá o comando Lá"): "vai" e "lá" sozinhos saíram; longe só com certeza boa
confere(voz_cao.acao_da_frase("vai", lab) is None and voz_cao.acao_da_frase("lá", lab) is None, "\"vai\" e \"lá\" sozinhos não mandam o cão longe")
confere(voz_cao.acao_da_frase("vai lá", coon) == "mira" and voz_cao.acao_da_frase("pega lá", coon) == "Baying", "\"vai lá\" e \"pega lá\" continuam")
confere(not voz_cao.certeza_basta("Low", "mira"), "\"vai lá\" com certeza baixa não vale")
confere(voz_cao.certeza_basta("Medium", "mira") and voz_cao.certeza_basta("High", "mira"), "\"vai lá\" com certeza boa vale")
confere(voz_cao.certeza_basta("Low", "Baying") and voz_cao.certeza_basta("Low", "Callback"), "\"pega\" e \"vem\" com certeza baixa continuam valendo")
confere(not voz_cao.certeza_basta("Rejected", "Callback"), "Rejected nunca vale")
fut = voz_cao.montar_frases(["Callback", "Sit"], {"Sit": "Senta"}, "Retriever")
confere(voz_cao.acao_da_frase("senta", fut) == "Sit", "comando que vier no futuro ganha palavra pelo nome (\"senta\")")
# 09/12: até 3 cães de raças diferentes: valem os especiais de todos
dois = voz_cao.montar_frases([], {}, ["Retriever", "Bayer"])
confere(voz_cao.acao_da_frase("pega pega", dois) == "Baying", "Labrador + Coonhound: \"pega pega\" = acuar")
confere(voz_cao.acao_da_frase("busca", dois) == "Retrieve", "Labrador + Coonhound: \"busca\" = buscar")
tres = voz_cao.montar_frases([], {}, ["Pointer", "BloodHound", "Beagler"])
confere(voz_cao.acao_da_frase("procura", tres) == "Search", "Braco + Bávaro: \"procura\" fica com o Braco")
confere(voz_cao.acao_da_frase("cheira isso", tres) == "Trail", "Braco + Bávaro: \"cheira isso\" = rastrear")
confere(voz_cao.acao_da_frase("toca", tres) == "Beagle", "com Beagle junto: \"toca\" = tocar a caça")
pal = voz_cao.palavras_por_acao(coon)
confere("pega pega" in pal.get("Baying", []), "Ajustes mostram as palavras de cada comando")
confere(all(isinstance(f, str) and f for f in coon), "todas as frases são texto")


# ---- assobio
TAXA = 16000


def tom(freq, seg, amp=8000, ruido=0):
    return array.array("h", [int(max(-32767, min(32767, amp * math.sin(2 * math.pi * freq * i / TAXA)
                                                   + random.uniform(-ruido, ruido)))) for i in range(int(TAXA * seg))])


def em_blocos(a, n=1024):
    return [a[i:i + n] for i in range(0, len(a), n)]


def detecta(amostras):
    d = voz_cao.Assobio()
    for b in em_blocos(amostras):
        d.alimentar(b)
    return d.achou


random.seed(9)
confere(detecta(tom(1800, 0.6)), "assobio limpo de 1.800 Hz por 0,6 s é reconhecido")
confere(detecta(tom(1200, 0.6, ruido=1500)), "assobio de 1.200 Hz com chiado de fundo é reconhecido")
confere(not detecta(tom(1800, 0.15)), "bipe curto (0,15 s) não conta")
confere(not detecta(array.array("h", [0] * TAXA)), "silêncio não conta")
confere(not detecta(array.array("h", [int(random.uniform(-9000, 9000)) for _ in range(TAXA)])), "chiado (vento, \"sss\") não conta")
fala = array.array("h", [int(4000 * math.sin(2 * math.pi * (140 + 40 * math.sin(i / 900)) * i / TAXA)
                            + 2500 * math.sin(2 * math.pi * 280 * i / TAXA) + 1500 * math.sin(2 * math.pi * 520 * i / TAXA))
                        for i in range(TAXA)])
confere(not detecta(fala), "voz grave (fala) não conta como assobio")
confere(not detecta(tom(1800, 0.6, amp=200)), "assobio fraco demais (longe do microfone) não conta")


# ---- PowerShell: o script tem o que o reconhecedor do Windows precisa
s = voz_cao.SCRIPT_PS
for trecho in ("SpeechRecognitionListConstraint", "pt-BR", "CompileConstraintsAsync", "RecognizeAsync",
               "voz_cao_frases.json", "voz_cao_parar_$id.flag", "-LiteralPath $parar", "ReadLine()"):
    confere(trecho in s, f"script do PowerShell usa {trecho}")
# 09/12 20h: a lista do reconhecedor chega como objeto COM sem "Add"; o script chama o Add pela interface
confere("PoeRestricao $r $lista" in s and "GetMethod('Add')" in s, "script põe a lista no reconhecedor pela interface (sem depender do Add direto)")
confere(all(s.count(a) == s.count(f) for a, f in ("{}", "()", "[]")), "script com chaves, parênteses e colchetes fechados")
confere("[$passo]" in s, "erro de montagem diz em que passo parou")
# 09/12 20h13: cada tentativa diz por que não virou comando
confere("não respondeu" in voz_cao.motivo_voz(None, "", 2.0), "sem resposta do Windows diz isso")
confere("Privacidade" in voz_cao.motivo_voz({"tipo": "nada", "msg": "0x80045509"}, "", 2.0), "bloqueio de privacidade vira dica de onde ligar")
confere("microfone" in voz_cao.motivo_voz({"tipo": "ouviu", "status": "MicrophoneUnavailable"}, "", 2.0), "sem microfone diz isso")
confere("sem certeza" in voz_cao.motivo_voz({"tipo": "ouviu", "status": "Success", "confianca": "Rejected"}, "vem", 2.0), "fala recusada mostra o que ouviu")
confere("Low" in voz_cao.CERTEZA_OK and "Rejected" not in voz_cao.CERTEZA_OK, "certeza baixa vale (pega, pega pega); recusada não")
confere("BabbleTimeout" in s and "function Cancela" in s and "Cancela $op" in s, "escuta tem limite para barulho e é cortada de verdade ao soltar o N")
confere(s.count("tipo = 'renovado'") == 2 and "'renovar'" in s, "reconhecedor novo depois de cada escuta e quando fica parado")
_r = voz_cao.Reconhecedor.__new__(voz_cao.Reconhecedor)
_r.pronto, _r.montado, _r.usado, _mand = True, 0, 0, []
_r.vivo = lambda: True
_r.mandar = lambda l: _mand.append(l)
_r.renovar_se_parado()
_r.renovar_se_parado()
confere(_mand == ["renovar"], "parado há mais de 20 s: pede um reconhecedor novo uma vez só")
confere(voz_cao.VozCao._voz_trava.acquire(blocking=False) and (voz_cao.VozCao._voz_trava.release() or True), "trava de uma escuta por vez existe")
confere("restricoes = (ContaRestricoes $rec)" in s and "ms = [int]" in s, "script conta as listas de palavras e mede o tempo da escuta")


# ---- mixin fora do Windows: não abre nada
class Falso(voz_cao.VozCao):
    CAO_NOMES_PROVAVEIS = {}

    def __init__(self, ligado):
        self.cfg = {"voz_cao": ligado}

    def comandos_cao_jogo(self):
        return []


class ComCaes(Falso):
    def __init__(self):
        super().__init__(True)
        self.estado = {"cao": {"raca": "Companion.Type.Retriever.Labrador"},
                       "caes": [{"raca": "Companion.Type.Retriever.Labrador"}, {"raca": "Companion.Type.Bayer.CoonHound"},
                                {"raca": "Companion.Type.Retriever.Golden"}]}


confere(ComCaes().voz_tipo_cao() == ["Retriever", "Bayer"], "três cães: tipos sem repetir")
confere(voz_cao.acao_da_frase("pega", ComCaes().voz_frases()) == "Baying", "com Coonhound em campo \"pega\" = acuar")
f = Falso(True)
f.cuidar_voz_cao()
confere(os.name == "nt" or getattr(f, "_voz_thread", None) is None, "fora do Windows a voz não abre nada")
confere(Falso(False).voz_cao_status() == {"ligado": False}, "desligada: status só diz desligada")
confere(Falso(True).voz_cao_status()["ligado"] is True, "ligada: status mostra a situação")

# 10/12: tecla da voz escolhida pelo usuário, com as livres do jogo
oc = voz_cao.teclas_ocupadas(voz_cao.TECLAS_JOGO_PADRAO)
confere("N" not in oc and oc.get("F") == "lanterna" and oc.get("C") == "roda do cão", "jogo de fábrica: N livre, F lanterna, C roda do cão")
confere(oc.get("1") == "arma 1" and oc.get("F9", "").startswith("foto"), "números do jogo e teclas do mod contam como ocupadas")
livres = voz_cao.teclas_livres(oc)
confere(livres[0] == "N" and not set(livres) & set(oc), "sugestões só com teclas livres, N primeiro")
import tempfile
with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
    tf.write("IA_Flashlight = N,Gamepad_DPad_Up\nIA_Move = W,S,A,D,Gamepad_Left2D\n")
ac, do_jogo = voz_cao.ler_teclas_jogo(tf.name)
os.remove(tf.name)
oc2 = voz_cao.teclas_ocupadas(ac)
confere(do_jogo and oc2.get("N") == "lanterna" and "N" not in voz_cao.teclas_livres(oc2), "N trocada para lanterna no jogo: sai das livres")
confere(voz_cao.ler_teclas_jogo("nao_existe.txt")[1] is False, "sem o arquivo do mod: usa a lista de fábrica")
with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as _tn:
    _tn.write("IA_Interact = nil,nil\nIA_OpenCompanionOrderMenu = nil,nil\n")
_acn, _lidas = voz_cao.ler_teclas_jogo(_tn.name)
confere(_lidas is False and _acn.get("IA_OpenCompanionOrderMenu") == ["C"], "19/12: leitura do mod só com nil: usa a lista de fábrica")
# 19/12: escolher a tecla apertando
def _simula(roteiro):
    """roteiro: lista de conjuntos de VK apertados, um por leitura (15 ms)."""
    passo = {"i": 0}
    def apertada(vk):
        return vk in roteiro[min(passo["i"], len(roteiro) - 1)]
    def dormir(_s):
        passo["i"] += 1
    relogio = lambda: passo["i"] * 0.015
    return voz_cao.detectar_tecla(1.0, apertada=apertada, dormir=dormir, relogio=relogio)
confere(_simula([set(), set(), {0x05}]) == "Mouse4", "detectar: botão lateral do mouse")
confere(_simula([{0x47}, {0x47}, set(), {0x47}]) == "G", "detectar: tecla já apertada no começo só vale depois de soltar")
confere(_simula([{0x47}] * 200) is None, "detectar: tecla presa o tempo todo não escolhe; tempo esgota")
confere(_simula([set(), {0x1B}]) == "", "detectar: Esc cancela")
confere(_simula([{0x01}, {0x02}, set()] + [set()] * 100) is None, "detectar: clique esquerdo/direito não escolhe nada")
confere(voz_cao.TECLAS["Mouse3"][0] == 0x04 and voz_cao.tecla_da_config("Mouse4") == "Mouse4", "botões do mouse na lista da tecla da voz")
confere(voz_cao.tecla_da_config("Mouse4") == "Mouse4" and voz_cao.tecla_da_config("xyz") == "N", "tecla inválida volta para N")
st = Falso(True).voz_cao_status()
confere(st["tecla"] == "N" and st["tecla_ocupada"] is None and st["teclas_livres"], "status traz a tecla e as livres")
g = Falso(True); g.cfg["voz_cao_tecla"] = "F"
confere(g.voz_cao_status()["tecla_ocupada"] == "lanterna", "tecla F: avisa que é a lanterna do jogo")

# 10/12: tecla da luneta (luneta.py)
import luneta
tipos = {"D_Bushnell_Prime_4-16x50_StoreItem": "Cosmetics.Weapons.Attachments.Scope.Type.Normal",
         "D_Bipod_a_StoreItem": "Cosmetics.Weapons.Attachments.UnderBarrel.Bipod", "D_Ammo_308_StoreItem": "Cosmetics.Weapons.Attachments.Ammo"}
mont = ["D_Bipod_a_StoreItem", "D_Bushnell_Prime_4-16x50_StoreItem", "D_Ammo_308_StoreItem"]
confere(luneta.decidir("A", mont, None, tipos.get) == ("tirar", "D_Bushnell_Prime_4-16x50_StoreItem"), "luneta montada: tira")
confere(luneta.decidir("A", ["D_Bipod_a_StoreItem"], "D_Bushnell_Prime_4-16x50_StoreItem", tipos.get) == ("por", "D_Bushnell_Prime_4-16x50_StoreItem"),
        "sem luneta e com uma guardada: põe de volta")
confere(luneta.decidir("A", ["D_Ammo_308_StoreItem"], None, tipos.get)[0] is None, "sem luneta e nada guardado: avisa")
g2 = Falso(True); g2.cfg["luneta_tecla"] = "H"
confere(g2.voz_cao_status()["teclas"][[k["k"] for k in g2.voz_cao_status()["teclas"]].index("H")]["ocupada"] == "luneta (app)"
        and "H" not in g2.voz_cao_status()["teclas_livres"], "tecla da luneta não aparece como livre para a voz")

# 29/12: Windows e Gemini ao mesmo tempo (registro de 28/12: ordem de 4 a 8 s quando o Windows ficava calado)
import json  # noqa: E402
import time  # noqa: E402
import earl_ia  # noqa: E402


class Win:
    """Reconhecedor do Windows de mentira: responde `r` depois de `s` segundos (None: fica calado)."""
    def __init__(self, s=None, texto="", conf="Medium"):
        self.t0, self.s, self.parou = time.time(), s, False
        self.r = {"tipo": "ouviu", "texto": texto, "confianca": conf}

    def resposta(self, _id):
        if self.s is not None and time.time() - self.t0 >= self.s:
            self.s = None
            return self.r

    def parar_escuta(self, _id):
        self.parou = True


class Voz(Falso):
    def __init__(self, frase=None, s=0.4):
        super().__init__(True)
        self.frase, self.s, self.chamou = frase, s, 0

    def _voz_gemini(self, gravado, texto, acao):
        self.chamou += 1
        time.sleep(self.s)
        return ("Heel" if self.frase else None), (f"{self.frase} (Gemini)" if self.frase else texto), {"frase": self.frase}


def decide(v, w, assobiou=False, gravado=(1,)):
    t = time.time()
    if w:
        w.t0 = t
    r = v._voz_decidir(w, "x", assobiou, list(gravado))
    return r, time.time() - t


v = Voz("junto"); r, s = decide(v, Win(0.3, "vem"))
confere(r[1] == "Callback" and v.chamou == 0 and s < 0.6, f"o Windows entendeu: na hora, sem Gemini ({s:.1f} s)")
v = Voz("junto"); w = Win(None); r, s = decide(v, w)
confere(r[1] == "Heel" and "Gemini" in r[2] and s < 1.6 and w.parou, f"Windows calado: o Gemini responde sem esperar os 2,5 s ({s:.1f} s)")
v = Voz("junto"); r, s = decide(v, Win(0.2, "sei lá", "Rejected"))
confere(r[1] == "Heel" and s < 0.9, f"Windows recusou: o Gemini entra na hora ({s:.1f} s)")
v = Voz("junto", s=3); r, s = decide(v, Win(1.4, "fica"))
confere(r[1] == "Stay" and s < 1.7, f"Gemini demorando e o Windows respondeu: vale o Windows ({s:.1f} s)")
v = Voz(None); r, s = decide(v, Win(2.0, "vem"))
confere(r[1] == "Callback", "o Gemini não entendeu, mas o Windows ainda podia: espera por ele")
v = Voz(None); r, s = decide(v, Win(0.2, "vai lá", "Low"))
confere(r[1] is None and v.chamou == 1, "\"vai lá\" sem certeza continua não mandando o cão longe")
v = Voz("junto"); r, s = decide(v, Win(None), assobiou=True)
confere(r[1] == "Callback" and v.chamou == 0 and s < 0.5, "assobio: chama o cão na hora, sem Gemini")
v = Voz(None); r, s = decide(v, Win(None))
confere(r[1] is None and s < 2.8, f"ninguém entendeu: desiste ({s:.1f} s)")
v = Voz("junto"); r, s = decide(v, None)
confere(r[1] == "Heel" and s < 0.7, "reconhecedor do Windows fora do ar: vai direto ao Gemini")


class Resp:
    def __init__(self, frase):
        self.b = json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps({"frase": frase})}]}}]}).encode()

    def read(self):
        return self.b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


pedidos = []


def abrir(atrasos):
    def f(req, timeout=None):
        i = len(pedidos)
        pedidos.append(req.full_url)
        x = atrasos[min(i, len(atrasos) - 1)]
        if x is None or x > timeout:
            time.sleep(min(timeout, 6))
            raise TimeoutError("The read operation timed out")
        time.sleep(x)
        return Resp("junto")
    return f


t = time.time(); r = earl_ia.entender_cao("K", b"wav", ["junto", "vem"], abrir=abrir([0.2])); s = time.time() - t
confere(r == ("junto", None) and len(pedidos) == 1 and s < 0.5, "Gemini respondendo: um pedido só")
pedidos.clear(); t = time.time(); r = earl_ia.entender_cao("K", b"wav", ["junto", "vem"], abrir=abrir([None, 0.3])); s = time.time() - t
confere(r == ("junto", None) and len(set(pedidos)) == 2 and s < 2.4, f"primeiro modelo mudo (2 de 8 em 28/12): o outro responde ({s:.1f} s)")
pedidos.clear(); t = time.time(); r = earl_ia.entender_cao("K", b"wav", ["junto", "vem"], abrir=abrir([None, None]), total=2.6); s = time.time() - t
confere(r[0] is None and r[1] and s < 3.0, f"os dois mudos: desiste no tempo certo ({s:.1f} s)")


def sem_net(req, timeout=None):
    pedidos.append(1)
    raise earl_ia.urllib.error.URLError("sem rede")


pedidos.clear(); t = time.time(); r = earl_ia.entender_cao("K", b"wav", ["junto"], abrir=sem_net)
confere(r[0] is None and len(pedidos) == 1 and time.time() - t < 0.5, "sem internet: desiste na hora, sem insistir")

print()
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
