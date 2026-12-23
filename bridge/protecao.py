"""Proteção contra anti-trapaça (23/12, pedido do usuário: gente com receio de ter a conta banida por usar mod).

Hoje o Hunting Simulator 3 é só de um jogador e não tem anti-trapaça. Se uma atualização trouxer um, o app não espera
ninguém perceber: desliga o mod (o dwmapi.dll da pasta do jogo muda de nome, então o UE4SS nem é carregado), para de ler a
memória do jogo, não deixa reinstalar nem religar o mod e avisa na tela.

O que ele procura:
  1. nomes de arquivos e pastas dos anti-trapaças conhecidos na pasta do jogo (EasyAntiCheat, BattlEye e outros);
  2. a marca "Valve Anti-Cheat" (VAC) na página do jogo na loja da Steam (o VAC não deixa arquivo na pasta do jogo).
Lê UMA vez, ao abrir o app, e só (pedido do usuário, 23/12 17h01). A instalação do mod também olha a pasta antes de copiar.
Limites: atualização do jogo com o app já aberto só é vista na próxima abertura do app, e ele não enxerga checagem feita só no servidor. Não é garantia contra banimento.
Não existe "ligar mesmo assim": alarme falso se corrige numa versão nova do app.
"""
import json
import os
import re
import threading
import time
import urllib.request

APPID = 2482760
CATEGORIA_VAC = 8                     # "Valve Anti-Cheat enabled" em store.steampowered.com/api/appdetails
URL_LOJA = f"https://store.steampowered.com/api/appdetails?appids={APPID}&filters=categories"
NIVEIS = 4                            # raiz (0) … HS3\Binaries\Win64 (3) e as pastas dentro dela (4)
PULAR = {"content", "ue4ss", "saved"}

CONHECIDOS = [(re.compile(p, re.I), nome) for p, nome in (
    (r"easy[-_ ]?anti[-_ ]?cheat|^start_protected_game|^eac(_|-)?(launcher|setup|eos)", "Easy Anti-Cheat"),
    (r"battl?eye|^be(service|client|launcher|daisy)|_be\.exe$", "BattlEye"),
    (r"^eaanti[-_ ]?cheat", "EA AntiCheat"),
    (r"gameguard|^nprotect|^npgg", "nProtect GameGuard"),
    (r"xigncode|^x3\.xem$", "XIGNCODE3"),
    (r"punkbuster|^pbsvc", "PunkBuster"),
    (r"anti[-_ ]?cheat[-_ ]?expert|^ace-(base|core|guard)|^sguard", "Anti-Cheat Expert"),
    (r"^vgk\.sys$|^vgc\.exe$", "Vanguard"),
    (r"anti[-_ ]?cheat", "um anti-trapaça"),          # nome desconhecido, mas que diz o que é: por último
)]
VAC = "Valve Anti-Cheat (VAC)"


def nome_conhecido(arquivo):
    return next((nome for rx, nome in CONHECIDOS if rx.search(arquivo)), None)


def raiz_busca(win64):
    """Pasta a olhar: a do jogo inteiro (…\\common\\HS3) no desenho normal; senão, só a Win64 (nunca a pasta dos outros jogos)."""
    win64 = os.path.normpath(win64)
    bins = os.path.dirname(win64)
    if os.path.basename(win64).lower() == "win64" and os.path.basename(bins).lower() == "binaries":
        jogo = os.path.dirname(bins)
        raiz = os.path.dirname(jogo)
        if os.path.basename(raiz).lower() not in ("common", "") and os.path.dirname(raiz) != raiz:
            return raiz
        return jogo
    return win64


def procurar(win64):
    """[{"nome", "arquivo"}] dos anti-trapaças achados na pasta do jogo (um por nome); [] se não há nenhum."""
    if not win64 or not os.path.isdir(win64):
        return []
    raiz = raiz_busca(win64)
    achados, fila = {}, [(raiz, 0)]
    while fila:
        pasta, nivel = fila.pop(0)
        try:
            with os.scandir(pasta) as itens:
                for it in itens:
                    nome = nome_conhecido(it.name)
                    if nome:
                        achados.setdefault(nome, os.path.relpath(it.path, raiz))
                    elif nivel < NIVEIS and it.name.lower() not in PULAR and it.is_dir(follow_symlinks=False):
                        fila.append((it.path, nivel + 1))
        except OSError:
            continue
    if len(achados) > 1:
        achados.pop("um anti-trapaça", None)
    return [{"nome": n, "arquivo": a} for n, a in achados.items()]


def vac_na_loja(resposta):
    """True/False pela resposta da loja da Steam; None se ela não disse nada (mudou, saiu do ar)."""
    try:
        d = resposta[str(APPID)]
        cats = d["data"]["categories"] if d.get("success") else None
        return any(int(c["id"]) == CATEGORIA_VAC for c in cats) if cats else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def perguntar_loja(contexto=None, abrir=urllib.request.urlopen):
    """Consulta a página do jogo na loja (nenhum dado do jogador vai junto). None sem internet."""
    try:
        req = urllib.request.Request(URL_LOJA, headers={"User-Agent": "HS3Companion"})
        with abrir(req, timeout=15, context=contexto) as r:
            return vac_na_loja(json.loads(r.read().decode("utf-8")))
    except Exception:
        return None


def desligar_dll(win64):
    """Tira o UE4SS do caminho. True se ele está fora (já estava ou saiu agora); False se o Windows não deixou."""
    dll = os.path.join(win64, "dwmapi.dll")
    if not os.path.exists(dll):
        return True
    try:
        os.replace(dll, dll + ".desligado")
        return True
    except OSError:
        return False


class Protecao:
    """Parte do Companion. O estado fica em cfg["protecao"] = {achados, desde, vac}."""

    def protecao_ativa(self):
        return bool((self.cfg.get("protecao") or {}).get("achados"))

    def protecao_nomes(self):
        return " e ".join(a["nome"] for a in (self.cfg.get("protecao") or {}).get("achados") or [])

    def protecao_info(self):
        p = self.cfg.get("protecao") or {}
        return {"ativa": self.protecao_ativa(), "nomes": self.protecao_nomes(), "achados": p.get("achados") or [],
                "desde": p.get("desde"), "conferido": getattr(self, "_protecao_visto", None), "loja": getattr(self, "_protecao_loja", None),
                "falta_desligar": bool(getattr(self, "_protecao_falta", False)),
                "saiu": bool(p.get("saiu")) and bool(self.cfg.get("mod_desligado"))}

    def protecao_erro(self):
        """Texto para quem tenta instalar ou ligar o mod com a proteção ativa."""
        return (f"O jogo agora tem {self.protecao_nomes()}. Usar o mod assim pode dar banimento, então o app não instala nem liga ele. "
                "Se você acha que é engano, use Ajustes › Ajuda › Erros e sugestões.")

    def conferir_protecao(self, vac=None):
        """Olha a pasta do jogo e aplica o resultado. vac: resposta nova da loja (None = vale a última conhecida)."""
        import instalador
        import memoria
        p = dict(self.cfg.get("protecao") or {})
        antes = json.dumps(p, sort_keys=True)
        if vac is not None:
            p["vac"] = vac
        w = instalador.win64_de(self.cfg.get("pasta_mod"))
        achados = procurar(w)
        if p.get("vac"):
            achados.append({"nome": VAC, "arquivo": "loja da Steam"})
        self._protecao_visto = time.time()
        tinha = bool(p.get("achados"))
        memoria.bloquear(bool(achados))
        mod_desligado = self.cfg.get("mod_desligado")
        if achados:
            fora = desligar_dll(w) if w else True
            self._protecao_falta = not fora
            p.update(achados=achados, saiu=False)
            if not tinha:
                p["desde"] = time.time()
                print("proteção: anti-trapaça no jogo:", "; ".join(f"{a['nome']} ({a['arquivo']})" for a in achados),
                      "- mod desligado" if fora else "- o mod sai quando o jogo fechar")
            if fora and w:
                mod_desligado = True
        else:
            self._protecao_falta = False
            if tinha:
                p.update(achados=[], saiu=True)
                print("proteção: o anti-trapaça saiu do jogo; o mod continua desligado até o jogador ligar")
        if json.dumps(p, sort_keys=True) != antes or mod_desligado != self.cfg.get("mod_desligado"):
            self.cfg["protecao"], self.cfg["mod_desligado"] = p, mod_desligado
            self.salvar_cfg_protecao()
        return achados

    def protecao_loja(self, contexto=None):
        """A pergunta à loja da Steam, uma vez por abertura do app. Sem resposta, vale a última conhecida."""
        try:
            vac = perguntar_loja(contexto)
            self._protecao_loja = vac is not None
            print("proteção: loja da Steam", "conferida (sem anti-trapaça)" if vac is False else "conferida: TEM VAC" if vac else "não respondeu")
            if vac is not None and vac != bool((self.cfg.get("protecao") or {}).get("vac")):
                self.conferir_protecao(vac)
        except Exception as e:
            print("proteção:", repr(e))

    def iniciar_protecao(self, contexto=None):
        """Numa linha à parte: a internet lenta não atrasa a abertura do app."""
        t = threading.Thread(target=self.protecao_loja, args=(contexto,), daemon=True, name="protecao")
        t.start()
        return t

    def protecao_terminar(self):
        """O jogo estava aberto e segurou o arquivo do mod: tira assim que ele fecha. Não lê a pasta de novo."""
        import instalador
        w = instalador.win64_de(self.cfg.get("pasta_mod"))
        if w and desligar_dll(w):
            self._protecao_falta = False
            self.cfg["mod_desligado"] = True
            self.salvar_cfg_protecao()
