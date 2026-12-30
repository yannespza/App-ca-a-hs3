"""Escolher a munição na tela do jogo (26/12).

Usuário (26/12 07h34): "Eu seguro uma tecla por 1 segundo, a lista de munições aparece mas o mouse fica livre pra
escolher e clicar na opção. Como a tela de abate do jogo".

- Segurar a tecla por SEGURAR_S com a arma na mão: o app desenha a lista (as munições que são suas e servem nessa arma)
  e pede ao mod para mostrar (Scripts\\municao_tela.lua). O mod solta o mouse e o jogo fica sem receber entrada.
- Por isso o clique é lido aqui, direto do Windows, ao SOLTAR o botão (assim o clique não vira tiro ao fechar).
- Fecha: clique numa munição (troca), clique fora, botão direito, a mesma tecla de novo, Esc ou tecla de janela do jogo,
  sair da janela do jogo, ou LISTA_S parada.
A tecla fica no app (como a da luneta): trocar a tecla não pede reabrir o jogo. "" = desligada.
"""
import os
import re
import threading
import time
import unicodedata

import extras
import painel
import voz_cao
from especies import nome_especie

TECLA_PADRAO = "T"
SEGURAR_S = 1.0
RELER_S = 0.15                 # pouco depois de apertar, pede ao mod para reler a arma da mão (ele só lê a cada 2 s)
RESPOSTA_S = 1.5
LISTA_S = 18                   # menos que o LIMITE do mod (20 s)
VK_ESQ, VK_DIR = 0x01, 0x02
# Esc, Tab (GPS), M (mapa), J (diário), K (histórico), L (licenças), O (contratos), Q (mochila)
VK_JANELAS = (0x1B, 0x09, 0x4D, 0x4A, 0x4B, 0x4C, 0x4F, 0x51)
MOTIVOS = {"arma": "pegue a arma na mão e tente de novo", "menu": "feche a janela do jogo antes",
           "agora_nao": "agora não dá", "imagem": "não consegui mostrar a lista", "erro": "não consegui mostrar a lista"}


class Teclas:
    """O que as teclas pedem, sem Windows nem jogo no meio (testável). passo() devolve "mao", "abrir", "clique",
    "fechar" ou None."""

    def __init__(self):
        self.desde = None
        self.pediu_mao = self.pronto = False
        self.lista_aberta()

    def lista_aberta(self):
        """A lista acabou de abrir: o que já está apertado só vale depois de solto."""
        self.soltos = set()
        self.clicando = False

    def fechado(self, agora, tecla):
        if not tecla:
            self.desde, self.pediu_mao, self.pronto = None, False, False
            return None
        if self.desde is None:
            self.desde = agora
        if self.pronto:                        # já abriu (ou já avisou): só de novo depois de soltar
            return None
        if agora - self.desde >= SEGURAR_S:
            self.pronto = True
            return "abrir"
        if not self.pediu_mao and agora - self.desde >= RELER_S:
            self.pediu_mao = True
            return "mao"
        return None

    def aberto(self, tecla, esq, dir_, janelas):
        self.desde, self.pronto = self.desde or 0.0, True      # a tecla que fecha não abre outra lista em seguida
        if self.clicando and not esq:
            self.clicando = False              # um clique vale uma vez: a tela do comedouro continua aberta depois dele
            return "clique"
        for nome, ap in (("tecla", tecla), ("dir", dir_), ("janelas", janelas), ("esq", esq)):
            if not ap:
                self.soltos.add(nome)
            elif nome in self.soltos:
                if nome != "esq":
                    return "fechar"
                self.clicando = True
        return None


def opcoes(arma, itens, posse, montados, calibres, reserva):
    """As munições do jogador que servem na arma: [{"id", "nome", "atual", "especies", "outras"}], em ordem de nome.
    especies = as desta reserva; outras = as que a munição também aceita, de outras reservas."""
    cals = arma.get("calibres") or []
    out = []
    for c in itens:
        if not str(c.get("tipo") or "").endswith("Attachments.Ammo") or c.get("desativado"):
            continue
        cal = (extras.calibres_item(c) or [None])[0]
        if not any(extras._casa_cal(cal, x) for x in cals) or not posse.tem(c):
            continue
        aqui = _especies(cal, calibres, reserva)
        out.append({"id": c["id"], "nome": c.get("nome") or extras.nome_calibre(cal) or c["id"], "atual": c["id"] in montados,
                    "especies": aqui, "outras": [n for n in _especies(cal, calibres, None) if n not in aqui]})
    return sorted(out, key=lambda o: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", o["nome"].lower())])


def _especies(cal, calibres, reserva):
    """Nomes das espécies permitidas para a carga; com as da reserva conhecidas, só elas."""
    nomes = {nome_especie(l.get("animal")) for l in calibres or [] if not str(l.get("animal") or "").endswith(".Hub")
             and extras.carga_serve(l, cal) and (not reserva or any(extras._casa_tag(l.get("animal") or "", t) for t in reserva))}
    return sorted((n for n in nomes if n), key=lambda n: unicodedata.normalize("NFD", n).encode("ascii", "ignore").lower())


# ------------------------------------------------------------------ desenho
LARG, TOPO, LINHA, PE = 1200, 157, 123, 82       # na medida do HUD do jogo (tela 4K = 3840 x 2160)
LARGURAS, SOBE = (1200, 1500, 1800, 2200), 42    # 30/12: a lista alarga para caber todas as espécies; SOBE = cada linha a mais de texto
FUNDO, BORDA = (22, 15, 10, 226), (232, 214, 170, 150)
CREME, OURO, CINZA = (243, 239, 228, 255), (240, 217, 160, 255), (207, 200, 180, 255)
MARGEM = 45


def altura(n, linha=LINHA):
    return TOPO + n * linha + PE


def quebrar(d, texto, nomes, f, larg):
    """O texto e todos os nomes, em quantas linhas precisar (nenhum nome fica de fora nem é cortado ao meio)."""
    linhas, atual = [], texto
    for i, n in enumerate(nomes):
        t = n + ("," if i < len(nomes) - 1 else "")
        junto = f"{atual} {t}".strip()
        if atual and d.textlength(junto, font=f) > larg:
            linhas.append(atual)
            junto = t
        atual = junto
    return linhas + ([atual] if atual else [])


def linhas_especies(d, o, f, larg):
    """[(linha, é desta reserva?)] de uma munição. 30/12 (dono: "devem aparecer TODAS AS ESPECIES que a munição aceita")."""
    aqui = quebrar(d, "", o["especies"], f, larg) or ["nenhum animal desta reserva"]
    fora = quebrar(d, "Em outras reservas:", o.get("outras") or [], f, larg) if o.get("outras") else []
    return [(t, bool(o["especies"])) for t in aqui] + [(t, False) for t in fora]


def desenhar(nome_arma, ops, pasta_web):
    """(lista, destaque): a lista inteira e a faixa que acende a linha debaixo do mouse. As linhas têm todas a mesma altura (o mod
    acha a munição debaixo do mouse por ela), a da munição com mais espécies."""
    from PIL import Image, ImageDraw, ImageFont

    def f(nome, px):
        return ImageFont.truetype(os.path.join(pasta_web, "fontes", nome + "-normal.ttf"), px)

    f_tit, f_nome, f_sub = f("oswald-latin-700", 53), f("oswald-latin-500", 45), f("barlow-latin-500", 33)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    for larg in LARGURAS:                              # a mais estreita em que cada munição cabe em 2 linhas de espécies
        textos = [linhas_especies(d, o, f_sub, larg - 2 * MARGEM) for o in ops]
        mais = max(len(t) for t in textos)
        if mais <= 2:
            break
    linha = LINHA + (mais - 1) * SOBE + (10 if mais > 1 else 0)
    alt = altura(len(ops), linha)
    im = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, larg - 1, alt - 1), radius=18, fill=FUNDO, outline=BORDA, width=4)
    d.text((MARGEM, 21), "MUNIÇÃO", font=f_sub, fill=OURO)
    tit = nome_arma
    while tit and d.textlength(tit, font=f_tit) > larg - 2 * MARGEM:
        tit = tit[:-2].rstrip() + "…"
    d.text((MARGEM, 58), tit, font=f_tit, fill=CREME)
    for i, o in enumerate(ops):
        y = TOPO + i * linha
        d.line((MARGEM, y, larg - MARGEM, y), fill=(232, 214, 170, 60), width=2)
        d.text((MARGEM, y + 8), o["nome"], font=f_nome, fill=OURO if o["atual"] else CREME)
        if o["atual"]:
            lx = d.textlength("NA ARMA", font=f_sub)
            d.text((larg - MARGEM - lx, y + 19), "NA ARMA", font=f_sub, fill=OURO)
        for k, (t, daqui) in enumerate(textos[i]):
            d.text((MARGEM, y + 68 + k * SOBE), t, font=f_sub, fill=CREME if daqui else CINZA)
    y = TOPO + len(ops) * linha
    d.line((MARGEM, y, larg - MARGEM, y), fill=(232, 214, 170, 60), width=2)
    pe = "Clique para trocar · clique fora para fechar"
    d.text(((larg - d.textlength(pe, font=f_sub)) / 2, y + 19), pe, font=f_sub, fill=CINZA)
    faixa = Image.new("RGBA", (larg, linha), (0, 0, 0, 0))
    ImageDraw.Draw(faixa).rounded_rectangle((16, 4, larg - 17, linha - 4), radius=10, fill=(240, 217, 160, 46), outline=OURO, width=4)
    return im, faixa


# ------------------------------------------------------------------ no app
class MunicaoTela:
    def municao_tecla(self):
        t = self.cfg.get("municao_tecla", TECLA_PADRAO)
        return t if t in voz_cao.TECLAS else None              # "" = desligada

    def municao_teclas_info(self):
        return self.tecla_info("municao_tecla", self.municao_tecla())

    def _munt_tecla_vale(self):
        return voz_cao.tecla_que_vale(self.cfg, "municao_tecla", self.municao_tecla())

    def cuidar_municao_tela(self):
        ligado = bool(self._munt_tecla_vale()) and os.name == "nt"
        t = getattr(self, "_munt_thread", None)
        if ligado and not (t and t.is_alive()):
            self._munt_thread = threading.Thread(target=self._munt_laco, daemon=True)
            self._munt_thread.start()

    def _munt_laco(self):
        k, ap = Teclas(), voz_cao.tecla_apertada
        seq = None
        abriu = 0
        while True:
            time.sleep(0.02)
            nome = self._munt_tecla_vale()
            if not nome:
                if seq:
                    self._munt_mandar("fechar", seq)
                return
            try:
                agora, vk = time.monotonic(), voz_cao.TECLAS[nome][0]
                if not seq:
                    ac = k.fechado(agora, ap(vk))
                    if not ac or not self.em_reserva() or not voz_cao.jogo_na_frente():
                        continue
                    if ac == "mao":
                        self._munt_mandar("mao")
                        continue
                    r = self.municao_abrir()
                    if r.get("ok"):
                        seq, abriu = r["seq"], time.monotonic()
                        k.lista_aberta()
                    else:
                        self.aviso_tecla = {"ts": time.time(), "texto": f"Munição: {r.get('erro')}."}
                    continue
                esq, dir_ = (VK_DIR, VK_ESQ) if _botoes_trocados() else (VK_ESQ, VK_DIR)
                foi = voz_cao.tecla_foi_apertada            # toque rápido, entre duas leituras, também vale
                ac = k.aberto(foi(vk), foi(esq), foi(dir_), any([foi(v) for v in VK_JANELAS]))
                if not ac and (agora - abriu > LISTA_S or not voz_cao.jogo_na_frente()):
                    ac = "fechar"
                if ac:
                    self._munt_mandar(ac, seq)
                elif self._munt_estado(seq) != "fechada":       # o mod também fecha sozinho (tela de abate, erro)
                    continue
                seq = None
            except Exception as e:
                print("munição na tela:", e)
                if seq:
                    self._munt_mandar("fechar", seq)
                    seq = None
                time.sleep(1)

    def _munt_mandar(self, *campos):
        """Escreve cards\\munt_cmd.txt (troca de nome, para o mod nunca ler pela metade)."""
        arq = self.caminho(os.path.join("cards", "munt_cmd.txt"))
        for _ in range(20):
            try:
                os.makedirs(os.path.dirname(arq), exist_ok=True)
                with open(arq + ".tmp", "w", encoding="utf-8", newline="") as f:
                    f.write("\t".join(str(c) for c in campos))
                os.replace(arq + ".tmp", arq)
                return True
            except OSError:                    # o mod lendo agora
                time.sleep(0.01)
        return False

    def _munt_campos(self):
        try:
            with open(self.caminho(os.path.join("cards", "munt_estado.txt")), encoding="utf-8") as f:
                return f.read().split()
        except OSError:
            return []

    def _munt_estado(self, seq):
        """"aberta", "fechada" ou "recusada <motivo>" desta lista; None enquanto o mod não respondeu."""
        p = self._munt_campos()
        if len(p) < 2 or p[1] != str(seq):
            return None
        return " ".join([p[0]] + p[2:3]) if p[0] == "recusada" else p[0]

    def municao_opcoes(self):
        """(arma, opções) da arma que está na mão; ValueError com o motivo se não der."""
        item = painel.arma_na_mao(self)
        arma = next((a for a in painel.armas_mochila(self) if item and str(a.get("item") or "").split(":")[-1] == item), None)
        if not arma:
            raise ValueError("pegue a arma na mão")
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        montados = ((self.cache.json(self.caminho("armas.json"), None) or {}).get("municao") or {}).get(arma["id"]) or []
        t = self.__dict__.get("_mun_trocada", {}).get(self._nome_arma(arma["id"]))
        if t and time.time() - t["ts"] < 10:                   # trocou há pouco: o armas.json pode ser o de antes
            montados = [t["id"]]
        nivel = str(self.nivel() or "").lower().split("_")[0]
        daqui = {a.get("tag") for a in dados.get("animais") or [] if nivel and any(nivel in str(m).lower() for m in a.get("mapas") or [])}
        ops = opcoes(arma, dados.get("itens") or [], extras.Posse(self.equipamento(), dados.get("itens") or []), montados,
                     self.tabela_calibres(), daqui)
        if not ops:
            raise ValueError("você não tem munição para essa arma")
        if len(ops) == 1 and ops[0]["atual"]:
            raise ValueError("você só tem essa munição para essa arma")
        return arma, ops

    def municao_abrir(self):
        try:
            arma, ops = self.municao_opcoes()
        except ValueError as e:
            return {"ok": False, "erro": str(e)}
        from caminhos import WEB_DIR
        seq = self._munt_seq = max(getattr(self, "_munt_seq", 0) + 1, int(time.time()))
        # dois nomes que se alternam: o mod pode ainda estar com o arquivo anterior aberto
        lista, faixa = f"munt_lista_{seq % 2}.png", "munt_faixa.png"
        im, dest = desenhar(arma.get("nome") or "", ops, WEB_DIR)
        os.makedirs(self.caminho("cards"), exist_ok=True)
        im.save(self.caminho(os.path.join("cards", lista)), compress_level=1)
        dest.save(self.caminho(os.path.join("cards", faixa)), compress_level=1)
        item = str((self.cache.json(self.caminho("arma_mao.json"), None) or {}).get("item") or "")     # como o mod a vê
        atual = next((i + 1 for i, o in enumerate(ops) if o["atual"]), 0)
        if not self._munt_mandar("abrir", seq, arma["id"], item, lista, faixa, im.width, im.height, TOPO, dest.height, atual,
                                 ",".join(o["id"] for o in ops)):
            return {"ok": False, "erro": "o jogo não respondeu"}
        fim = time.monotonic() + RESPOSTA_S
        while time.monotonic() < fim:
            e = self._munt_estado(seq)
            if e:
                return {"ok": True, "seq": seq} if e != "fechada" and not e.startswith("recusada") else \
                    {"ok": False, "erro": MOTIVOS.get(e.partition(" ")[2], "não consegui mostrar a lista")}
            time.sleep(0.02)
        self._munt_mandar("fechar", seq)
        return {"ok": False, "erro": "o jogo não respondeu (feche e abra o jogo uma vez depois de atualizar o app)"}


def _botoes_trocados():
    """Canhoto no Windows: GetAsyncKeyState lê o botão físico, então o clique é o botão da direita."""
    _, user32, _ = voz_cao._win()
    return bool(user32.GetSystemMetrics(23))
