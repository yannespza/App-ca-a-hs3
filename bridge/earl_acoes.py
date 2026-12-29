"""O Earl faz, não só responde (22/12/2026 8h49; o usuário escolheu "ações por voz" e pediu: "trocar a arma de algum slot para
rifle, espingarda com uma munição pra tal animal, ele muda só aquilo", "montar a mochila da missão se eu pedir", "armas, itens,
equipamentos, chamariz, tudo").

O Gemini só ESCOLHE a ação e os nomes que ouviu; quem acha o item, monta o plano e fala com o jogo é o app, pelos mesmos
caminhos dos botões da Mochila.

- Só muda o que foi pedido: um espaço por ordem. O resto da mochila não é tocado.
- Primeiro o que o caçador já tem. Comprar só depois de um "sim" dito numa OUTRA fala (o Gemini não confirma sozinho).
- "Desfaz" volta a mochila para como estava antes da última troca.
- Depois da troca o app relê a mochila; se não entrou, o Earl avisa.
"""
import re
import threading
import time
import unicodedata
import uuid

import earl_animais
import extras

CONFIRMA_S = 120               # o "sim" vale por este tempo
TIPOS_ARMA = {"rifle": "Rifle", "espingarda": "Espingarda", "arco": "Arco", "besta": "Besta"}
PAPEIS = {"luneta": "Mira", "mira": "Mira", "silenciador": "Silenciador", "freio de boca": "Freio de boca", "bipe": "Bipé"}


def _p(tipo, desc, enum=None):
    d = {"type": tipo, "description": desc}
    if enum:
        d["enum"] = enum
    return d


def _f(nome, desc, props=None, obrig=()):
    d = {"name": nome, "description": desc}
    if props:
        d["parameters"] = {"type": "OBJECT", "properties": props}
        if obrig:
            d["parameters"]["required"] = list(obrig)
    return d


ESPACO_ARMA = _p("INTEGER", "Espaço da arma: 1 ou 2. Só se o jogador disser qual.")
ESPECIE = _p("STRING", "Animal que o jogador quer caçar, com o nome que está nos dados do app.")
# 28/12: o que descreve UM animal, igual na busca e no pino
DESCRICAO = {
    "especie": _p("STRING", "Espécie, com o nome que está nos dados do app. \"veado\" sozinho vale para todos os veados."),
    "sexo": _p("STRING", "Se ele pedir só macho ou só fêmea.", ["macho", "femea"]),
    "idade": _p("STRING", "Faixa de idade do jogo que ele pediu. \"jovem\" é a faixa jovem, não adulto jovem.", earl_animais.IDADES),
    "ou_mais_velho": _p("BOOLEAN", "true se vale a faixa pedida e as mais velhas (\"adulto ou mais\")."),
    "peso": _p("NUMBER", "Peso em kg quando ele disser um peso só (\"um de 68 quilos\"), sem mínimo nem máximo."),
    "peso_min": _p("NUMBER", "Peso mínimo em kg (\"no mínimo 48\", \"mais de 48\")."),
    "peso_max": _p("NUMBER", "Peso máximo em kg (\"até 48\", \"menos de 48\")."),
    "genetica_min": _p("NUMBER", "Genética mínima, de 0 a 100."),
    "ordem": _p("STRING", "Qual escolher quando houver vários. Sem pedido, mais perto.", ["mais perto", "mais pesado", "mais velho", "melhor genética", "melhor troféu"]),
    "medalha": _p("STRING", "Medalha mínima do troféu, se ele pedir (\"um que dê ouro\").", ["bronze", "prata", "ouro", "platina"]),
}
FUNCOES = [
    _f("trocar_arma", "Troca a arma de UM espaço da mochila. Use para 'troca a arma do 1 para espingarda com munição para faisão', "
       "'põe um rifle para uapiti no espaço 2', 'quero a Model 870'.",
       {"espaco": ESPACO_ARMA, "tipo": _p("STRING", "Tipo de arma pedido.", list(TIPOS_ARMA)),
        "modelo": _p("STRING", "Modelo, calibre ou mecanismo, se o jogador disser (ex.: X-Bolt, .270, alavanca)."),
        "especie": ESPECIE, "municao": _p("STRING", "Munição pedida pelo nome, se ele disser.")}),
    _f("trocar_municao", "Troca só a munição de uma arma que já está na mochila.",
       {"espaco": ESPACO_ARMA, "especie": ESPECIE, "municao": _p("STRING", "Munição pedida pelo nome, se ele disser.")}),
    _f("trocar_acessorio", "Põe ou tira um acessório (luneta, silenciador, freio de boca, bipé) de uma arma da mochila.",
       {"espaco": ESPACO_ARMA, "acessorio": _p("STRING", "Qual acessório.", ["luneta", "silenciador", "freio de boca", "bipe"]),
        "tirar": _p("BOOLEAN", "true para tirar, false para pôr."), "modelo": _p("STRING", "Modelo ou aumento, se ele disser.")},
       ("acessorio",)),
    _f("por_item", "Põe UM item na mochila: chamador, chamariz, isca, spray de cheiro, telêmetro, binóculo, esconderijo ou outro.",
       {"item": _p("STRING", "Nome ou tipo do item (ex.: chamador, chamariz, telêmetro, Lone Howler)."), "especie": ESPECIE,
        "espaco": _p("INTEGER", "Espaço de 3 a 8, só se o jogador disser.")}, ("item",)),
    _f("tirar_item", "Tira UM item ou arma da mochila.",
       {"espaco": _p("INTEGER", "Espaço de 1 a 8, se ele disser."), "item": _p("STRING", "Nome do item, se ele disser.")}),
    _f("montar_mochila_da_missao", "Monta a mochila da missão atual da história: arma, munição, acessórios, chamador e chamariz."),
    _f("vestir_roupa_da_missao", "Veste a roupa que a missão atual da história pede."),
    _f("montar_mochila_para_animal", "Monta a mochila inteira para um animal. Só quando ele pedir a mochila, não uma arma.",
       {"especie": ESPECIE}, ("especie",)),
    _f("desfazer_mochila", "Volta a mochila para como estava antes da última troca."),
    _f("aceitar_contrato", "Aceita um contrato que está em oferta.", {"id": _p("STRING", "O id do contrato nos dados do app.")}, ("id",)),
    _f("procurar_animal", "Procura na reserva um animal pelo que o jogador descreveu e diz onde ele está. Use em TODA pergunta de onde está, se tem, "
       "quantos tem ou qual é o maior, o mais velho ou o de melhor genética: 'onde acho um veado macho jovem?', 'tem uapiti com mais de 300 quilos?'.",
       DESCRICAO),
    _f("marcar_no_mapa", "Põe o pino do mapa num animal: no que você acabou de citar (mande o id dele) ou no que o jogador descrever.",
       dict({"id": _p("STRING", "O id do animal que você acabou de citar ('marca esse', 'marca ele').")}, **DESCRICAO)),
    _f("tirar_pino", "Tira o pino do mapa."),
    _f("confirmar", "O jogador respondeu SIM a uma compra ou taxa que você acabou de perguntar."),
    _f("cancelar", "O jogador respondeu NÃO a uma compra ou taxa que você acabou de perguntar."),
]
NOMES = {f["name"] for f in FUNCOES}

REGRA = """
12. Você também FAZ coisas no jogo, com as funções. Só chame uma função quando o jogador der uma ordem clara para trocar, pôr,
   tirar, montar, vestir, aceitar, marcar ou desfazer. Pergunta ("que arma eu uso?", "o que tenho na mochila?") não é ordem: só
   responda. Se o áudio não estiver claro, peça para repetir; nunca adivinhe uma ordem.
   Preencha TUDO o que ele disse: se falou o animal, mande "especie"; se falou o número do espaço, mande "espaco". Ex.: "troca a
   arma do espaço 1 para rifle com munição para uapiti" = trocar_arma com espaco 1, tipo rifle, especie Uapiti.
   Mude só o que ele pediu: uma troca de arma é "trocar_arma", não monte a mochila inteira. Duas ordens na mesma fala = duas funções.
   Espaços 1 e 2 são armas; de 3 a 8 são os outros itens. Se ele não disser o espaço, não invente: deixe sem.
   Depois da função, diga só o que vier em "falar", com as suas palavras, em uma ou duas frases, sem mudar nomes nem números. Nunca
   diga que fez algo se a função não respondeu com "ok": true. Se vier "precisa_confirmar", faça a pergunta e espere a resposta
   dele; só na fala seguinte, se ele disser que sim, chame "confirmar".
13. Animal específico: "procurar_animal" é a única função para PERGUNTA, e você sempre chama ela antes de dizer onde está, se tem,
   quantos tem ou qual é o maior. Mande tudo o que ele descreveu (espécie, sexo, idade, peso, genética). Se ele completar a
   descrição na fala seguinte ("tem que ser macho e jovem"), chame de novo juntando com o que ele já tinha dito. Responda com o que
   vier em "falar". Se não tiver nenhum assim, diga isso; não ofereça outro que não serve no lugar.
   Quando ele disser "marca esse", use "marcar_no_mapa" com o id do animal que você acabou de citar."""


def _todas_props():
    r = {}
    for f in FUNCOES:
        for k, v in ((f.get("parameters") or {}).get("properties") or {}).items():
            r.setdefault(k, {x: v[x] for x in ("type", "enum") if x in v})
    return r


# para a pergunta sem conexão ao vivo: a ação vem num campo da resposta em JSON
ESQUEMA_ACAO = {"type": "OBJECT", "nullable": True, "properties": dict(
    {"funcao": {"type": "STRING", "enum": sorted(NOMES)}}, **_todas_props()), "required": ["funcao"]}
REGRA_JSON = ("\nFUNÇÕES (só com ordem clara): ponha no campo \"acao\" a funcao e os dados dela; sem ordem, não mande \"acao\".\n"
              + "\n".join(f"- {f['name']}: {f['description']} Dados: {', '.join((f.get('parameters') or {}).get('properties') or {}) or 'nenhum'}."
                          for f in FUNCOES))


# ---------------------------------------------------------------- nomes falados → itens do jogo
VAZIAS = {"de", "da", "do", "das", "dos", "a", "o", "as", "os", "para", "pra", "com", "um", "uma", "e", "em", "no", "na", "cal",
          "calibre", "municao", "arma"}


def limpar(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def palavras(t):
    out = []
    for w in limpar(t).split():
        if w in VAZIAS:
            continue
        out.append(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def nota(pedido, texto):
    """0 a 1: quanto do que foi pedido está no texto."""
    ps, alvo = palavras(pedido), palavras(texto)
    if not ps:
        return 0.0
    junto = "".join(alvo)
    ok = sum(1 for w in ps if w in alvo or (len(w) >= 3 and (w in junto or any(a.startswith(w) or (len(a) >= 4 and w.startswith(a)) for a in alvo))))
    return ok / len(ps)


def melhores(pedido, lista, texto, minimo=0.6):
    """Os itens da lista que melhor casam com o pedido (todos os empatados)."""
    notas = [(nota(pedido, texto(x)), x) for x in lista]
    topo = max((n for n, _ in notas), default=0)
    if topo < minimo:
        return []
    achados = [x for n, x in notas if n >= topo - 1e-9]
    exatos = [x for x in achados if palavras(texto(x)) == palavras(pedido)]
    return exatos or achados


def e_lista(nomes):
    nomes = list(dict.fromkeys(nomes))
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " ou " + nomes[-1] if nomes else ""


NUMEROS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
           "primeiro": 1, "segundo": 2, "terceiro": 3, "quarto": 4, "quinto": 5, "sexto": 6, "setimo": 7, "oitavo": 8}
_N = r"([1-8]|" + "|".join(NUMEROS) + r")\b"
_ESPACO = re.compile(r"\b(?:espaco|slot|lugar|posicao|numero) (?:numero )?" + _N + r"|\b(?:no|do|pro|ao) " + _N
                     + r"|\b" + _N + r" (?:espaco|slot|lugar)")


def espaco_da_fala(fala):
    """O número do espaço que o jogador disse; None se não disse ou se falou de mais de um."""
    achados = {int(NUMEROS.get(x, x)) for m in _ESPACO.finditer(limpar(fala)) for x in m.groups() if x}
    return achados.pop() if len(achados) == 1 else None


def tipo_da_fala(texto):
    """"Rifle de ferrolho" → "rifle"; None se não for um tipo de arma."""
    ach = [t for t in TIPOS_ARMA if re.search(rf"\b{t}s?\b", limpar(texto))]
    return ach[0] if len(ach) == 1 else None


def idade_da_fala(fala):
    """"um veado macho jovem" → "jovem"; None se não falou de idade ou falou de mais de uma."""
    f = re.sub(r"\b(filhote|jove|adulto|maduro|veterano)(?:ns|m|s)?\b", lambda m: "jovem" if m.group(1) == "jove" else m.group(1), limpar(fala))
    ach = [i for i in earl_animais.IDADES if re.search(rf"\b{i}\b", f)]
    ach = [i for i in ach if not any(i != j and i in j for j in ach)]         # "adulto jovem" não é "jovem" nem "adulto"
    return ach[0] if len(ach) == 1 else None


class Recado(Exception):
    """A ação não pode ser feita: o texto é o que o Earl diz."""


def _ok_id(x):
    return bool(x) and bool(re.fullmatch(r"[\w:.\-]+", str(x)))


# ---------------------------------------------------------------- parte do app (mixin do Companion)
class EarlAcoes:
    def earl_acoes_ligadas(self):
        return self.cfg.get("earl_acoes", True) is not False

    def _ea_especie_da_fala(self, fala):
        """O animal que o jogador disse, com o nome do app; None se não disse nenhum (ou disse mais de um)."""
        from especies import nome_especie
        nomes = {nome_especie(a["tag"]) or a["tag"] for a in self._ea_dados().get("animais") or [] if a.get("tag") and not a["tag"].endswith(".Hub")}
        f = f" {limpar(fala)} "
        ditos = [n for n in nomes if re.search(rf" {re.escape(limpar(n))}s? ", f)]
        ditos = [n for n in ditos if not any(n != m and limpar(n) in limpar(m) for m in ditos)]     # o nome mais completo
        if ditos:
            return ditos[0] if len(ditos) == 1 else None
        for m in re.finditer(r" (?:para|pra|pro) (?:o |a |um |uma )?", f):     # nome incompleto ("pra veado"): _ea_especie pergunta qual
            trecho = re.split(r" (?:no|na|do|da|e|com|em|ou) ", f[m.end():] + " ")[0].strip()
            if trecho and melhores(trecho, list(nomes), lambda n: n, 0.99):
                return trecho
        curtos = {limpar(n).split()[0] for n in nomes} & {x for w in f.split() for x in (w, w.rstrip("s"))}     # "marca o uapiti mais perto"
        return curtos.pop() if len(curtos) == 1 else None

    def _ea_completar(self, nome, args, fala, sozinha):
        """22/12 9h49: o Gemini escolhe a ação certa, mas às vezes deixa de fora o animal ou o espaço que o jogador disse. O que
        faltou vem da própria fala; o que ele preencheu não muda. Com duas ações na mesma fala, o espaço não é adivinhado."""
        antes = dict(args)
        if args.get("tipo") and limpar(args["tipo"]) not in TIPOS_ARMA:
            t = tipo_da_fala(args["tipo"])
            if t:
                args["tipo"] = t
            elif nome == "trocar_arma" and not args.get("modelo"):
                args["modelo"] = args.pop("tipo")
        if fala:
            if args.get("espaco") is None and sozinha and (nome in ("trocar_arma", "trocar_municao", "trocar_acessorio", "por_item")
                                                          or (nome == "tirar_item" and not args.get("item"))):
                n = espaco_da_fala(fala)
                if n and (nome == "tirar_item" or (n >= 3) == (nome == "por_item")):
                    args["espaco"] = n
            if nome in ("procurar_animal", "marcar_no_mapa") and not args.get("idade") and not args.get("id"):
                i = idade_da_fala(fala)
                if i:
                    args["idade"] = i
            if not args.get("especie") and not args.get("id") and (nome in ("trocar_arma", "montar_mochila_para_animal", "marcar_no_mapa", "procurar_animal")
                                            or (nome == "trocar_municao" and not args.get("municao"))):
                e = self._ea_especie_da_fala(fala)
                if e:
                    args["especie"] = e
        if nome == "marcar_no_mapa" and not args.get("id"):
            id_ = self._ea_citado_serve(args, fala)
            if id_:
                args["id"] = id_
        if args != antes:
            print(f"Earl ação: completada pela fala: {antes} → {args}")
        return args

    def earl_executar(self, nome, args, vez, fala="", sozinha=True):
        """Uma função pedida pelo Gemini → dict com "ok" e "falar". vez = número da fala do jogador (a compra só é confirmada
        em outra fala). A mesma ordem repetida na mesma fala não é feita duas vezes. fala = o que o jogador disse; sozinha = foi
        a única ação pedida."""
        args = {k: v for k, v in (args or {}).items() if v not in (None, "")}
        chave = (vez, nome, repr(sorted(args.items())))
        feitas = self.__dict__.setdefault("_earl_feitas", {})
        if chave in feitas:
            return feitas[chave]
        t0 = time.time()
        try:
            if not self.earl_acoes_ligadas():
                raise Recado("As ações por voz estão desligadas em Ajustes, em Voz e Earl.")
            if nome not in NOMES:
                raise Recado("Isso eu não sei fazer.")
            with self.__dict__.setdefault("_earl_acao_trava", threading.RLock()):
                self._earl_vez = vez
                args = self._ea_completar(nome, args, fala, sozinha)
                r = getattr(self, "_acao_" + nome)(args)
        except Recado as e:
            r = {"ok": False, "falar": str(e)}
        except Exception as e:
            print(f"Earl ação {nome}:", repr(e))
            r = {"ok": False, "falar": "Não consegui fazer isso agora."}
        for k in [k for k in feitas if k[0] != vez]:
            feitas.pop(k, None)
        feitas[chave] = r
        self._earl_ctx = None
        print(f"Earl ação: {nome} {args} → {'ok' if r.get('ok') else 'não'} em {time.time() - t0:.1f} s: {r.get('falar')}")
        return r

    # --- leitura
    def _ea_na_reserva(self):
        if not self.em_reserva():
            raise Recado("Só consigo mexer nisso com você dentro da reserva.")

    def _ea_lida(self):
        self._ea_na_reserva()
        lida = self._lida_mochila()
        if not lida or not lida.get("itens"):
            raise Recado("Ainda não li a sua mochila no jogo. Peça de novo em alguns segundos.")
        return lida

    def _ea_dados(self):
        d = self.cache.json(self.caminho("jogo_dados.json"), None)
        if not d:
            raise Recado("Ainda não li a lista de itens do jogo.")
        return d

    def _ea_espacos(self):
        """{n: {tipo, idx, item, id, nome}} como a mochila está ou vai ficar com as trocas que ainda estão entrando."""
        sl = {s["n"]: dict(s) for s in extras.slots_mochila(self._ea_dados(), self._ea_lida(), self.equipamento())}
        prev = getattr(self, "_ea_previsto", None)
        if prev and time.time() < prev["ate"]:
            for n, it in prev["muda"].items():
                if n in sl:
                    sl[n].update(item=(it or {}).get("item"), id=(it or {}).get("id"), nome=(it or {}).get("nome"))
        return sl

    def _ea_arsenal(self):
        """Todas as armas do jogo com as munições e os acessórios que aceitam: o que é seu, onde está e o preço."""
        dados, lida, equip = self._ea_dados(), self._ea_lida(), self.equipamento()
        itens = [c for c in dados.get("itens") or [] if not c.get("desativado")]
        por_id = {c.get("id"): c for c in itens}
        posse = extras.Posse(equip, itens, {i.get("item") for i in lida.get("itens") or []})
        muns = [{"id": c["id"], "nome": c.get("nome") or c["id"], "calibre": extras.calibres_item(c)[0], "tem": posse.tem(c), "preco": c.get("preco") or 0,
                 "moeda": c.get("moeda"), "dlc": extras.DLC.get(c["id"])}
                for c in itens if str(c.get("tipo") or "").endswith("Attachments.Ammo") and extras.calibres_item(c)]
        acs = [c for c in itens if str(c.get("tipo") or "").startswith(extras.PREFIXO_ACESSORIO) and not c["tipo"].endswith(".Ammo") and c.get("compat")]
        seus, venda = [c for c in acs if posse.tem(c)], [c for c in acs if not posse.tem(c) and not extras.DLC.get(c["id"])]
        onde = {s["item"]: n for n, s in self._ea_espacos().items() if s.get("item")}
        mont = lida.get("municao") if isinstance(lida.get("municao"), dict) else {}
        out, vistos = [], set()
        for c in itens:
            t = str(c.get("tipo") or "")
            if not t.startswith("Inventory.Weapon") or c.get("item") in vistos:
                continue
            vistos.add(c.get("item"))
            cals = extras.calibres_item(c)
            montados = (mont.get(c["id"]) or mont.get(c["id"].replace("_StoreItem", "_StoreAsset"))) if c.get("item") in onde else None
            montados = montados if isinstance(montados, list) else None
            out.append({"id": c["id"], "item": c.get("item"), "nome": c.get("nome") or c["id"], "tipo": extras._nome_tipo_arma(t), "subtipo": extras._sub_loja(t),
                        "tem": posse.tem(c), "slot": onde.get(c.get("item")), "preco": c.get("preco") or 0, "moeda": c.get("moeda"), "dlc": extras.DLC.get(c["id"]),
                        "municoes": [m for m in muns if any(extras._casa_cal(m["calibre"], x) for x in cals)],
                        "municao_atual": next((x for x in montados or [] if str((por_id.get(x) or {}).get("tipo") or "").endswith("Attachments.Ammo")), None),
                        "acessorios": extras.acessorios_da_arma(c, montados, seus, {"tipos": set(), "dist_min": 0}, por_id, venda),
                        "lidos": montados is not None})
        return out

    def _ea_especie(self, texto):
        """Nome falado → (tag, nome) da espécie, primeiro as da reserva em que você está."""
        from especies import nome_especie
        if not texto:
            raise Recado("Qual animal?")
        reserva = (self.nivel() or "").lower().split("_")[0]
        aqui, fora = {}, {}
        for a in self._ea_dados().get("animais") or []:
            t = a.get("tag") or ""
            if not t or t.endswith(".Hub"):
                continue
            nome = nome_especie(t) or t
            (aqui if reserva and any(reserva in str(m).lower() for m in a.get("mapas") or []) else fora).setdefault(nome, t)
        for grupo in (aqui, fora):
            ach = melhores(texto, list(grupo), lambda n: n)
            if len(ach) == 1:
                return grupo[ach[0]], ach[0]
            if ach:
                raise Recado(f"Qual deles: {e_lista(ach[:5])}?")
        raise Recado(f"Não achei esse animal ({texto}) na lista do jogo.")

    def _ea_creditos(self):
        return ((self.estado or {}).get("moedas") or {}).get("Currency.Credits") or 0

    # --- envio
    def _ea_comprar(self, faltam, fazer):
        """faltam = itens da loja a comprar. Guarda o pedido e devolve a pergunta; só compra com o "sim" numa outra fala."""
        for x in faltam:
            if x.get("dlc"):
                raise Recado(f"{x['nome']} vem de um pacote pago à parte, e você não tem.")
            if "Credits" not in str(x.get("moeda") or "Currency.Credits"):
                raise Recado(f"{x['nome']} se compra com pontos de campo. Essa compra é só na loja do jogo.")
        custo = int(sum(x.get("preco") or 0 for x in faltam))
        nomes = " e ".join(x["nome"] for x in faltam)
        if custo > self._ea_creditos():
            raise Recado(f"Você não tem {nomes}. Custa {custo} e você está com {int(self._ea_creditos())} créditos.")
        return self._ea_perguntar(f"Você ainda não tem {nomes}. Custa {custo} créditos. Compro?", fazer)

    def _ea_perguntar(self, texto, fazer):
        self._ea_pendente = {"vez": self._earl_vez, "ts": time.time(), "fazer": fazer}
        return {"ok": False, "precisa_confirmar": True, "falar": texto}

    def _ea_enviar(self, linhas, muda, compras=()):
        """Manda as trocas ao jogo. muda = {espaço: item que fica lá (ou None)}. → segundos até ficar pronto."""
        linhas = [l for l in linhas if all(_ok_id(x) for x in l.split()[2:])]
        if not linhas:
            return 0
        foto = self.foto_setup()
        if foto:
            self.dados["setup_anterior"] = foto
            self.salvar_pendente = True
        agora = time.time()
        fila = max(0.0, getattr(self, "_mochila_fila_ate", 0) - agora)       # troca anterior ainda entrando: espera a vez
        demora = fila + (3 if compras else 0)
        cmds = [f"comprar {x['id']} {uuid.uuid4().hex[:6]}" for x in compras if _ok_id(x.get("id"))]

        def mandar():
            if self._enviar_fases(linhas) is None:
                print("Earl ação: o jogo não respondeu às trocas")
        if cmds:
            if fila:
                threading.Timer(fila, lambda: self.enviar_comando(cmds)).start()
            elif not self.enviar_comando(cmds):
                raise Recado("O jogo não está respondendo.")
        if demora:
            threading.Timer(demora, mandar).start()
            total = demora + len(linhas) + 6
        else:
            total = self._enviar_fases(linhas)
            if total is None:
                raise Recado("O jogo não está respondendo.")
            total += 2
        self._mochila_fila_ate = max(getattr(self, "_mochila_fila_ate", 0), agora + total + 1)
        prev = getattr(self, "_ea_previsto", None)
        base = dict(prev["muda"]) if prev and agora < prev["ate"] else {}
        base.update(muda)
        self._ea_previsto = {"muda": base, "ate": agora + total + 10}
        self._hist_kit = None
        if muda:
            threading.Timer(total + 3, lambda: self._ea_conferir(muda)).start()
        return int(round(total))

    def _ea_conferir(self, muda):
        """Relê a mochila e confere se o que foi pedido entrou; se não, o Earl avisa."""
        try:
            if not self.em_reserva():
                return
            t0 = time.time()
            self.enviar_comando(["mochila ler", "mochila armas"])
            lida = None
            while time.time() - t0 < 10:
                time.sleep(0.5)
                j = self.cache.json(self.caminho("mochila.json"), None) or {}
                if (j.get("ts") or 0) >= t0 - 1:
                    lida = j
                    break
            if not lida:
                return
            prev = getattr(self, "_ea_previsto", None) or {"muda": {}}
            if any(prev["muda"].get(n, "x") != it for n, it in muda.items()):
                return                                       # já veio outra ordem para o mesmo espaço
            sl = {s["n"]: s.get("item") for s in extras.slots_mochila(self._ea_dados(), self._lida_mochila(pedir=False), self.equipamento())}
            norm = lambda x: None if not x or str(x).endswith("None") else x       # noqa: E731
            erradas = [n for n, it in muda.items() if norm(sl.get(n)) != norm((it or {}).get("item"))]
            print("Earl ação: conferida;", "tudo certo" if not erradas else f"não entrou nos espaços {erradas}: {[sl.get(n) for n in erradas]}")
            if erradas:
                txt = f"A troca do espaço {erradas[0]} não entrou no jogo. Peça de novo."
                self.aviso_tecla = {"ts": time.time(), "texto": txt, "falar": not self.earl_falar_aviso(txt)}
        except Exception as e:
            print("Earl ação (conferir):", repr(e))

    # --- armas
    def _ea_escolher_municao(self, a, args, tag, kit):
        """A munição para a arma: a pedida pelo nome; senão a mais forte para a espécie; senão a que já está ou uma sua."""
        muns = a["municoes"]
        if tag:
            certas = {m["id"] for x in kit["armas"] if x["id"] == a["id"] for m in x["municoes"]}
            muns = [m for m in muns if m["id"] in certas]
        if args.get("municao"):
            ach = melhores(args["municao"], a["municoes"], lambda m: m["nome"] + " " + (extras.nome_calibre(m["calibre"]) or ""))
            if not ach:
                raise Recado(f"Não achei munição {args['municao']} para a {a['nome']}.")
            if tag:
                boas = [m for m in ach if m in muns]
                if not boas:
                    raise Recado(f"{ach[0]['nome']} não é permitida para {kit.get('nome')}.")
                ach = boas
            pedido = set(palavras(args["municao"]))              # "chumbo para aves cal. 20" não é o "médio": palavra a mais perde
            return min(ach, key=lambda m: (len(set(palavras(m["nome"])) - pedido), not m["tem"], m["preco"]))
        if tag:
            forca = [(extras._forca(m["calibre"], tag, self._ea_dist(tag)), m) for m in muns]
            forca = [(f, m) for f, m in forca if f is not None]
            seus = [x for x in forca if x[1]["tem"]] or [x for x in forca if not x[1]["dlc"]]
            if seus:
                return min(seus, key=lambda x: (x[0], x[1]["preco"]))[1]
            return next((m for m in muns if m["tem"]), None)
        return (next((m for m in muns if m["id"] == a["municao_atual"]), None) or next((m for m in muns if m["tem"]), None)
                or min((m for m in muns if not m["dlc"]), key=lambda m: m["preco"], default=None))

    @staticmethod
    def _ea_dist(tag):
        import balistica
        if "Bird." in tag:
            return 30
        return {"pequeno": 50}.get(balistica.porte(tag), 100)

    def _ea_filtrar_armas(self, armas, args, tag, kit):
        if args.get("tipo"):
            quer = TIPOS_ARMA.get(limpar(args["tipo"]))
            if quer:
                armas = [a for a in armas if a["tipo"] == quer]
        if tag:
            servem = {a["id"] for a in kit["armas"] if a["municoes"]}
            armas = [a for a in armas if a["id"] in servem]
        if args.get("modelo"):
            armas = melhores(args["modelo"], armas, lambda a: " ".join([a["nome"], a["subtipo"]] + [m["nome"] for m in a["municoes"]]))
            nome = melhores(args["modelo"], armas, lambda a: a["nome"], 0.99)       # nome inteiro ganha de calibre parecido
            armas = nome or armas
        if args.get("municao"):
            armas = [a for a in armas if melhores(args["municao"], a["municoes"], lambda m: m["nome"] + " " + (extras.nome_calibre(m["calibre"]) or ""))]
        return armas

    def _acao_trocar_arma(self, args):
        from especies import grupo_de
        esp = self._ea_espacos()
        n = args.get("espaco")
        if n is not None and int(n) not in (1, 2):
            raise Recado("Arma só entra no espaço 1 ou no 2.")
        tag = nome_esp = kit = None
        if args.get("especie"):
            tag, nome_esp = self._ea_especie(args["especie"])
            kit = self.dados_kit(tag)
            if not kit.get("pronto"):
                raise Recado("Ainda não li a lista de itens do jogo.")
        if not any(args.get(k) for k in ("tipo", "modelo", "especie", "municao")):
            raise Recado("Qual arma você quer: rifle, espingarda, arco ou besta? E para qual animal?")
        arsenal = self._ea_arsenal()
        if args.get("modelo") and not args.get("municao"):    # "rifle .270": o calibre pedido é a munição, não só a arma que o aceita
            if not melhores(args["modelo"], arsenal, lambda a: a["nome"] + " " + a["subtipo"], 0.99) and \
                    melhores(args["modelo"], [m for a in arsenal for m in a["municoes"]], lambda m: m["nome"], 0.99):
                args = dict(args, municao=args["modelo"])
                args.pop("modelo")
        todas = self._ea_filtrar_armas(arsenal, args, tag, kit)
        para = f" para {nome_esp}" if nome_esp else ""
        oque = args.get("modelo") or " ".join(x for x in (args.get("tipo") or "arma", args.get("municao")) if x)
        if not todas:
            raise Recado(f"Não achei {oque} que sirva{para}." if tag else f"Não achei essa arma ({oque}).")
        suas = [a for a in todas if a["tem"]]
        nomeada = bool(args.get("modelo")) and len({a["id"] for a in suas or todas}) == 1
        # a arma do outro espaço só muda de lugar se foi pedida pelo nome
        if n is not None and not nomeada:
            outras = [a for a in suas if a["slot"] in (None, int(n))]
            if suas and not outras and not args.get("modelo"):
                raise Recado(f"A sua {suas[0]['nome']}, que serve{para}, já está no espaço {suas[0]['slot']}.")
            suas = outras or suas
        if args.get("modelo") and len(suas) > 1 and not tag:
            raise Recado(f"Qual delas: {e_lista([a['nome'] for a in suas[:4]])}?")

        def ordem(a):
            m = self._ea_escolher_municao(a, args, tag, kit)
            f = extras._forca(m["calibre"], tag, self._ea_dist(tag)) if tag and m else None
            return (m is None, not (m or {}).get("tem"), f or (9, 0), a["slot"] is None, a["preco"] or 0), m
        grupo = suas or [a for a in todas if not a["dlc"]] or todas
        if not suas:                                          # a comprar: a mais barata que o dinheiro alcança
            a, mun = min(((a, ordem(a)[1]) for a in grupo), key=lambda x: (x[1] is None, x[0]["preco"] or 0))
        else:
            a, mun = min(((a, ordem(a)) for a in grupo), key=lambda x: x[1][0])
            mun = mun[1]
        if n is None:
            igual = [k for k in (1, 2) if next((x for x in self._ea_tipo_no_espaco(esp.get(k))), None) == a["tipo"]]
            vazio = [k for k in (1, 2) if esp.get(k) and not esp[k].get("item")]
            grande = bool(tag) and extras.classe_mochila(tag, grupo_de(tag)[0]) == "grande"
            n = a["slot"] or (vazio or igual or [2 if grande else 1])[0]
        return self._ea_por_arma(int(n), a, mun, nome_esp)

    def _ea_tipo_no_espaco(self, s):
        c = next((c for c in self._ea_dados().get("itens") or [] if s and s.get("item") and c.get("item") == s["item"]), None)
        return [extras._nome_tipo_arma(c.get("tipo"))] if c else []

    def _ea_por_arma(self, n, a, mun, nome_esp):
        esp = self._ea_espacos()
        dest = esp.get(n)
        if not dest:
            raise Recado(f"A sua mochila não tem o espaço {n}.")
        faltam = ([a] if not a["tem"] else []) + ([mun] if mun and not mun["tem"] else [])

        def fazer():
            linhas, muda, sai = [], {}, dest.get("nome") if dest.get("item") and dest["item"] != a["item"] else None
            if a["slot"] != n:
                if a["slot"]:                                 # estava no outro espaço: as duas trocam de lugar
                    linhas.append(f"mochila tirar {a['item']}")
                    muda[a["slot"]] = None
                linhas.append(f"mochila por {a['item']} Inventory.Weapon {dest['idx']}")
                muda[n] = {"item": a["item"], "id": a["id"], "nome": a["nome"]}
                if a["slot"] and dest.get("item"):
                    linhas.append(f"mochila por {dest['item']} Inventory.Weapon {esp[a['slot']]['idx']}")
                    muda[a["slot"]] = {"item": dest["item"], "id": dest.get("id"), "nome": dest.get("nome")}
                    sai = None
            trocou_mun = bool(mun) and mun["id"] != a["municao_atual"]
            if trocou_mun:
                linhas.append(f"mochila municao {a['id']} {mun['id']}")
            com = f" com {mun['nome']}" if mun else ""
            if not linhas:
                return {"ok": True, "falar": f"Já está assim: {a['nome']}{com} no espaço {n}."}
            seg = self._ea_enviar(linhas, muda, faltam)
            extra = f" Sai a {sai}." if sai and not (a["slot"] and a["slot"] != n) else ""
            if a["slot"] and a["slot"] != n and dest.get("item"):
                extra = f" A {dest['nome']} vai para o espaço {a['slot']}."
            return {"ok": True, "segundos": seg, "falar": f"Espaço {n}: {a['nome']}{com}{' para ' + nome_esp if nome_esp else ''}.{extra} Pronto em uns {seg} segundos."}
        return self._ea_comprar(faltam, fazer) if faltam else fazer()

    def _ea_arma_da_mochila(self, args, serve=None):
        """A arma de que se fala: a do espaço dito, ou a única da mochila que serve."""
        nas = [a for a in self._ea_arsenal() if a["slot"] in (1, 2)]
        if not nas:
            raise Recado("Não há arma na sua mochila.")
        if args.get("espaco") is not None:
            a = next((a for a in nas if a["slot"] == int(args["espaco"])), None)
            if not a:
                raise Recado(f"Não há arma no espaço {args['espaco']}.")
            return a
        boas = [a for a in nas if serve is None or serve(a)]
        if len(boas) == 1:
            return boas[0]
        if not boas:
            return None
        raise Recado("Em qual arma: " + e_lista([f"{a['nome']}, no espaço {a['slot']}," for a in sorted(boas, key=lambda x: x["slot"])]).rstrip(",") + "?")

    def _acao_trocar_municao(self, args):
        tag = nome_esp = kit = None
        if args.get("especie"):
            tag, nome_esp = self._ea_especie(args["especie"])
            kit = self.dados_kit(tag)
        elif not args.get("municao"):
            raise Recado("Qual munição, ou para qual animal?")

        def serve(a):
            return a in self._ea_filtrar_armas([a], {"municao": args.get("municao")}, tag, kit)
        a = self._ea_arma_da_mochila(args, serve)
        if a is None or not serve(a):
            raise Recado((f"A {a['nome']} não tem" if a else "Nenhuma arma da mochila tem") + " munição que sirva"
                         + (f" para {nome_esp}." if nome_esp else " assim."))
        mun = self._ea_escolher_municao(a, args, tag, kit)
        if not mun:
            raise Recado(f"Não achei munição para a {a['nome']}.")
        return self._ea_por_arma(a["slot"], a, mun, nome_esp)

    def _acao_trocar_acessorio(self, args):
        tipo = PAPEIS.get(limpar(args.get("acessorio")))
        if not tipo:
            raise Recado("Qual acessório: luneta, silenciador, freio de boca ou bipé?")
        nome_t = {"Mira": "luneta", "Silenciador": "silenciador", "Freio de boca": "freio de boca", "Bipé": "bipé"}[tipo]
        tirar = args.get("tirar") is True
        do_tipo = lambda o: o["tipo"] == tipo                 # noqa: E731

        def serve(a):
            return any(any(do_tipo(o) and (o["atual"] if tirar else True) for o in e["opcoes"]) for e in a["acessorios"])
        a = self._ea_arma_da_mochila(args, serve)
        if a is None or not serve(a):
            raise Recado((f"A {a['nome']}" if a else "Nenhuma arma da mochila") + ((f" não está com {nome_t}." if tirar else f" não aceita {nome_t}.") if a else (f" está com {nome_t}." if tirar else f" aceita {nome_t}.")))
        if not a["lidos"]:
            raise Recado("Ainda não li os acessórios dessa arma. Peça de novo em alguns segundos.")
        enc = next(e for e in a["acessorios"] if any(do_tipo(o) and (o["atual"] or not tirar) for o in e["opcoes"]))
        if tirar:
            seg = self._ea_enviar([f"mochila tirar_acessorio {a['id']} {enc['atual']}"], {})
            return {"ok": True, "segundos": seg, "falar": f"Tirando {enc['atual_nome']} da {a['nome']}."}
        ops = [o for o in enc["opcoes"] if do_tipo(o)]
        if args.get("modelo"):
            ops = melhores(args["modelo"], ops, lambda o: o["nome"])
            if not ops:
                raise Recado(f"Não achei {nome_t} {args['modelo']} que caiba na {a['nome']}.")
        meus = [o for o in ops if not o["comprar"]]
        atual = next((o for o in meus if o["atual"]), None)
        if atual and not args.get("modelo"):
            return {"ok": True, "falar": f"A {a['nome']} já está com {atual['nome']}."}
        o = max(meus, key=lambda o: extras._zoom_max(o["nome"])) if meus else min(ops, key=lambda o: o["preco"])
        if o["atual"]:
            return {"ok": True, "falar": f"A {a['nome']} já está com {o['nome']}."}

        def fazer():
            seg = self._ea_enviar([f"mochila acessorio {a['id']} {o['id']}"], {}, [] if meus else [o])
            sai = f" Sai {enc['atual_nome']}." if enc.get("atual_nome") else ""
            return {"ok": True, "segundos": seg, "falar": f"{o['nome']} na {a['nome']}, espaço {a['slot']}.{sai}"}
        return fazer() if meus else self._ea_comprar([o], fazer)

    # --- outros itens
    def _ea_objetos(self):
        dados, lida = self._ea_dados(), self._ea_lida()
        itens = [c for c in dados.get("itens") or [] if not c.get("desativado") and str(c.get("tipo") or "").startswith("Inventory.Objects")]
        posse = extras.Posse(self.equipamento(), dados.get("itens") or [], {i.get("item") for i in lida.get("itens") or []})
        onde = {s["item"]: n for n, s in self._ea_espacos().items() if s.get("item")}
        return [{"id": c["id"], "item": c.get("item"), "nome": c.get("nome") or c["id"], "sub": extras._sub_loja(c.get("tipo")), "tem": posse.tem(c),
                 "slot": onde.get(c.get("item")), "preco": c.get("preco") or 0, "moeda": c.get("moeda"), "dlc": extras.DLC.get(c["id"])} for c in itens]

    def _acao_por_item(self, args):
        pedido = str(args.get("item") or "")
        objs = self._ea_objetos()
        tag = nome_esp = None
        if args.get("especie"):
            tag, nome_esp = self._ea_especie(args["especie"])
            servem = {o["item"] for o in self.dados_kit(tag).get("objetos") or []}
            da_esp = [o for o in objs if o["item"] in servem]
            achados = melhores(pedido, da_esp, lambda o: o["nome"] + " " + o["sub"])
            if not achados and da_esp and re.search(r"chama|isca|item", limpar(pedido)):
                raise Recado(f"Não achei {pedido} para {nome_esp}. Para ele existe {e_lista([o['nome'] for o in da_esp[:4]])}.")
        else:
            achados = melhores(pedido, objs, lambda o: o["nome"] + " " + o["sub"])
        if not achados and not tag:                          # "chamariz de pato": o nome da loja não traz o animal
            bicho = self._ea_especie_da_fala(pedido)
            resto = re.split(r" (?:de|do|da|para|pra|pro) ", limpar(pedido))[0]
            if bicho and resto != limpar(pedido):
                return self._acao_por_item(dict(args, item=resto, especie=bicho))
        para = f" para {nome_esp}" if nome_esp else ""
        if not achados:
            raise Recado(f"Não achei {pedido}{para} na lista do jogo.")
        ja = next((o for o in achados if o["slot"]), None)
        n = int(args["espaco"]) if args.get("espaco") is not None else None
        if n is not None and not 3 <= n <= 8:
            raise Recado("Esse tipo de item fica nos espaços de 3 a 8.")
        if ja and n in (None, ja["slot"]):
            return {"ok": True, "falar": f"{ja['nome']} já está no espaço {ja['slot']}."}
        meus = [o for o in achados if o["tem"]]
        grupo = [ja] if ja else meus or [o for o in achados if not o["dlc"]] or achados
        nomes = list(dict.fromkeys(o["nome"] for o in grupo))
        if len(nomes) > 1 and not tag:
            raise Recado(f"Qual deles: {e_lista(nomes[:5])}?")
        o = min(grupo, key=lambda x: x["preco"])
        esp = self._ea_espacos()
        if n is None:
            livres = [k for k, s in esp.items() if s["tipo"] == "Inventory.Objects" and not s.get("item")]
            if not livres:
                cheios = [f"{k}, {s['nome']}" for k, s in sorted(esp.items()) if s["tipo"] == "Inventory.Objects"]
                raise Recado(f"Não há espaço livre para {o['nome']}. Diga em qual pôr: " + "; ".join(cheios) + ".")
            n = min(livres)
        dest = esp.get(n)
        if not dest:
            raise Recado(f"A sua mochila não tem o espaço {n}.")

        def fazer():
            linhas, muda = [], {}
            if o["slot"]:
                linhas.append(f"mochila tirar {o['item']}")
                muda[o["slot"]] = None
            linhas.append(f"mochila por {o['item']} Inventory.Objects {dest['idx']}")
            muda[n] = {"item": o["item"], "id": o["id"], "nome": o["nome"]}
            sai = f" Sai {dest['nome']}." if dest.get("item") else ""
            seg = self._ea_enviar(linhas, muda, [] if o["tem"] else [o])
            return {"ok": True, "segundos": seg, "falar": f"{o['nome']} no espaço {n}.{sai} Pronto em uns {seg} segundos."}
        return fazer() if o["tem"] else self._ea_comprar([o], fazer)

    def _acao_tirar_item(self, args):
        cheios = {n: s for n, s in self._ea_espacos().items() if s.get("item")}
        if args.get("espaco") is not None:
            n = int(args["espaco"])
            if n not in cheios:
                raise Recado(f"O espaço {n} já está vazio.")
        elif args.get("item"):
            sub = {c.get("item"): extras._sub_loja(c.get("tipo")) for c in self._ea_dados().get("itens") or []}
            ach = melhores(args["item"], list(cheios), lambda k: f"{cheios[k]['nome']} {sub.get(cheios[k]['item'], '')}")
            if not ach:
                raise Recado(f"Não achei {args['item']} na sua mochila.")
            if len(ach) > 1:
                raise Recado("Qual deles: " + e_lista([f"{cheios[k]['nome']} do espaço {k}" for k in ach]) + "?")
            n = ach[0]
        else:
            raise Recado("Tirar o quê?")
        s = cheios[n]
        seg = self._ea_enviar([f"mochila tirar {s['item']}"], {n: None})
        return {"ok": True, "segundos": seg, "falar": f"Tirando {s['nome']} do espaço {n}."}

    # --- mochila inteira
    def _acao_montar_mochila_da_missao(self, args):
        import historia
        self._ea_lida()
        m = historia.missao_ativa(self.dados)
        if not m:
            raise Recado("Não há missão da história em andamento.")
        kit = self.historia_kit(m)
        if not kit.get("pronto") or not kit.get("lida"):
            raise Recado("Ainda não li a sua mochila no jogo. Peça de novo em alguns segundos.")
        arma, objs = kit.get("arma"), [o for o in kit.get("objetos") or [] if o.get("item") and not o.get("slot")]
        if not arma and not objs:
            return {"ok": True, "falar": "Esta missão não pede arma nem item especial. Pode ir com o que tem."}
        cat = {c["id"]: c for c in self._ea_dados().get("itens") or [] if c.get("id")}
        faltam = []
        for x in ([arma, kit.get("municao")] if arma else []) + objs:
            if x and not x.get("tem"):
                c = cat.get(x["id"]) or {}
                faltam.append({"id": x["id"], "nome": x["nome"], "preco": x.get("preco") or c.get("preco") or 0, "moeda": c.get("moeda"), "dlc": extras.DLC.get(x["id"])})
        esp = self._ea_espacos()
        n = None
        if arma:
            tipo = next((extras._nome_tipo_arma(c.get("tipo")) for c in [cat.get(arma["id"]) or {}]), None)
            vazio = [k for k in (1, 2) if esp.get(k) and not esp[k].get("item")]
            igual = [k for k in (1, 2) if tipo in self._ea_tipo_no_espaco(esp.get(k))]
            n = arma.get("slot") or (vazio or igual or [1])[0]
        livres = [k for k, s in sorted(esp.items()) if s["tipo"] == "Inventory.Objects" and not s.get("item")]
        cabem, sobram = list(zip(objs, livres)), objs[len(livres):]

        def fazer():
            partes, seg = [], 0
            if arma:
                r = self.historia_acao({"acao": "mochila", "espaco": n})
                if not r.get("ok"):
                    raise Recado(r.get("erro") or "Não consegui montar a arma da missão.")
                seg = int(r.get("segundos") or 0)
                partes.append(f"{arma['nome']} com {(kit.get('municao') or {}).get('nome')} no espaço {n}")

            def resto():
                for o, k in cabem:
                    r2 = self.historia_acao({"acao": "objeto", "id": o["id"], "espaco": k})
                    print(f"Earl ação: {o['nome']} no espaço {k}:", r2.get("erro") or "ok")
                    time.sleep(int(r2.get("segundos") or 2))
            if cabem:
                threading.Timer(seg + 1 if seg else 0, resto).start()
                partes += [f"{o['nome']} no espaço {k}" for o, k in cabem]
            total = seg + 4 * len(cabem)
            falar = "Mochila da missão: " + ", ".join(partes) + "." if partes else ""
            if sobram:
                falar += f" Não há espaço livre para {e_lista([o['nome'] for o in sobram])}: diga qual item tirar."
            if (kit.get("roupa") or {}).get("vestida") is False:
                falar += " Esta missão também pede roupa. Se quiser, eu visto."
            return {"ok": True, "segundos": total, "falar": falar.strip()}
        return self._ea_comprar(faltam, fazer) if faltam else fazer()

    def _acao_vestir_roupa_da_missao(self, args):
        import historia
        self._ea_na_reserva()
        m = historia.missao_ativa(self.dados)
        rp = (self.historia_kit(m) if m else {}).get("roupa")
        if not rp:
            raise Recado("A missão de agora não pede roupa.")
        if rp.get("vestida"):
            return {"ok": True, "falar": "Você já está com a roupa da missão."}

        def fazer():
            r = self.historia_acao({"acao": "roupa"})
            if not r.get("ok"):
                raise Recado(r.get("erro") or "Não consegui trocar a roupa.")
            if r.get("comprou"):                              # o jogo leva uns segundos para entregar a peça
                threading.Timer(8, lambda: self.historia_acao({"acao": "roupa"})).start()
            return {"ok": True, "falar": "Vestindo " + " e ".join(p["nome"] for p in rp["pecas"]) + ". Leva uns " + ("20" if r.get("comprou") else "10") + " segundos."}
        faltam = [{"id": p["id"], "nome": p["nome"], "preco": p.get("preco") or 0} for p in rp["pecas"] if not p["tem"]]
        return self._ea_comprar(faltam, fazer) if faltam else fazer()

    def _acao_montar_mochila_para_animal(self, args):
        self._ea_lida()
        tag, nome = self._ea_especie(args.get("especie"))
        prev = self.acao_mochila({"acao": "kit_previa", "tag": tag})
        if not prev.get("ok"):
            raise Recado(prev.get("erro") or "Não consegui montar agora.")
        if not prev.get("armas") and not prev.get("resumo"):
            raise Recado(f"Você não tem arma com munição que sirva para {nome}.")
        r = self.acao_mochila({"acao": "kit_auto", "tag": tag})
        if not r.get("ok"):
            raise Recado(r.get("erro") or "Não consegui montar agora.")
        if r.get("nada"):
            return {"ok": True, "falar": f"A sua mochila já está pronta para {nome}."}
        entra = [f"{x['entra']}" for x in prev.get("resumo") or [] if x.get("entra") and x["entra"] != "nada"]
        return {"ok": True, "segundos": r.get("segundos"), "falar": f"Montando para {nome}: {', '.join(entra[:5])}. Pronto em uns {r.get('segundos')} segundos."}

    def _acao_desfazer_mochila(self, args):
        self._ea_lida()
        if time.time() < getattr(self, "_mochila_fila_ate", 0):
            raise Recado("A última troca ainda está entrando. Peça para desfazer em alguns segundos.")
        r = self.acao_mochila({"acao": "setup_voltar"})
        if not r.get("ok"):
            raise Recado(r.get("erro") or "Não consegui desfazer.")
        self._ea_previsto = None
        return {"ok": True, "falar": "A mochila já está como antes." if r.get("nada") else f"Voltando a mochila para como estava. Uns {r.get('segundos')} segundos."}

    # --- contratos e mapa
    def _acao_aceitar_contrato(self, args):
        ofertas = [m for m in self.dados.get("missoes") or [] if m.get("status") == "oferta" and (not m.get("reserva") or m["reserva"] == self.reserva())]
        m = next((x for x in ofertas if str(x["id"]) == str(args.get("id"))), None)
        if not m:
            ach = melhores(args.get("id"), ofertas, lambda x: f"{x.get('titulo')} {x.get('descricao')}")
            if len(ach) > 1:
                raise Recado(f"Qual deles: {e_lista([x['titulo'] for x in ach[:4]])}?")
            m = ach[0] if ach else None
        if not m:
            raise Recado("Não achei esse contrato entre as ofertas.")

        def fazer():
            r = self.acao_missao("aceitar", m["id"])
            if not r.get("ok"):
                raise Recado(r.get("erro") or "Não consegui aceitar o contrato.")
            return {"ok": True, "falar": f"Contrato aceito: {m['titulo']}. {m.get('descricao') or ''}".strip()}
        taxa = int(m.get("taxa") or 0)
        if taxa and not m.get("taxa_paga"):
            if taxa > self._ea_creditos():
                raise Recado(f"Esse contrato cobra taxa de {taxa} créditos e você está com {int(self._ea_creditos())}.")
            return self._ea_perguntar(f"O contrato {m['titulo']} cobra uma taxa de {taxa} créditos para começar. Aceito mesmo assim?", fazer)
        return fazer()

    def _ea_especies(self, texto):
        """Nome falado → ([tags], [nomes]) das espécies da reserva. "veado" vale para todos os veados daqui: numa pergunta não
        é preciso escolher um."""
        try:
            tag, nome = self._ea_especie(texto)
            return [tag], [nome]
        except Recado:
            from especies import nome_especie
            reserva = (self.nivel() or "").lower().split("_")[0]
            aqui = {a["tag"]: nome_especie(a["tag"]) or a["tag"] for a in self._ea_dados().get("animais") or [] if a.get("tag")
                    and not a["tag"].endswith(".Hub") and reserva and any(reserva in str(m).lower() for m in a.get("mapas") or [])}
            ach = set(melhores(texto, list(dict.fromkeys(aqui.values())), lambda n: n)) if texto else set()
            if not ach:
                raise
            return [t for t, n in aqui.items() if n in ach], sorted(ach)

    def _ea_filtro(self, args):
        """O que o jogador descreveu → o filtro de earl_animais.procurar."""
        num = lambda k: float(args[k]) if isinstance(args.get(k), (int, float)) and args[k] > 0 else None      # noqa: E731
        cit = getattr(self, "_ea_citado", None)
        if args.get("especie"):
            tags, nomes = self._ea_especies(args["especie"])
        elif cit and time.time() - cit["ts"] < earl_animais.CITADO_S:             # "e macho, tem?": a espécie é a da conversa
            tags, nomes = cit["tags"], cit["nomes"]
        else:
            raise Recado("Qual animal?")
        f = {"tags": tags, "nomes": nomes, "sexo": {"macho": 0, "femea": 1}.get(limpar(args.get("sexo")))}
        idade = next((i for i, n in enumerate(earl_animais.IDADES) if limpar(args.get("idade")) == n), None)
        if idade is not None:
            f["idades"] = set(range(idade, len(earl_animais.IDADES))) if args.get("ou_mais_velho") is True else {idade}
        f["peso_min"], f["peso_max"] = num("peso_min"), num("peso_max")
        if num("peso") and f["peso_min"] is None and f["peso_max"] is None:       # "um de 68 quilos": 10% para cada lado
            f.update(peso=num("peso"), peso_min=num("peso") * 0.9, peso_max=num("peso") * 1.1)
        g = num("genetica_min")
        f["genetica_min"] = g * 100 if g is not None and g <= 1 else g
        f["medalha_min"] = {"bronze": 1, "prata": 2, "ouro": 3, "platina": 4}.get(limpar(args.get("medalha")))
        f["ordem"] = args.get("ordem") if args.get("ordem") != "mais perto" else None
        return {k: v for k, v in f.items() if v is not None}

    def _ea_citar(self, a, tags, nomes):
        self._ea_citado = {"id": a["id"] if a else None, "tag": a["especie"] if a else None, "sexo": a.get("sexo") if a else None,
                           "k": a.get("k") if a else None, "tags": tags, "nomes": nomes, "ts": time.time()}

    def _ea_citado_serve(self, args, fala):
        """O id do animal citado há pouco, quando a ordem de marcar é sobre ele; None se ele pediu outro."""
        cit = getattr(self, "_ea_citado", None)
        if not cit or not cit.get("id") or time.time() - cit["ts"] > earl_animais.CITADO_S or re.search(r"mais (perto|proxim)", limpar(fala)):
            return None
        if any(args.get(k) is not None for k in ("peso", "peso_min", "peso_max", "genetica_min", "ordem", "ou_mais_velho", "medalha")):
            return None
        if args.get("sexo") and {"macho": 0, "femea": 1}.get(limpar(args["sexo"])) != cit["sexo"]:
            return None
        if args.get("idade") and (cit["k"] is None or earl_animais.IDADES[cit["k"]] != limpar(args["idade"])):
            return None
        if args.get("especie"):
            try:
                if cit["tag"] not in self._ea_especies(args["especie"])[0]:
                    return None
            except Recado:
                return None
        return cit["id"]

    def _acao_procurar_animal(self, args):
        self._ea_na_reserva()
        if not self._earl_eu():
            raise Recado("Ainda não li a sua posição no jogo.")
        f = self._ea_filtro(args)
        r = earl_animais.procurar(self, f)
        self._ea_citar(r.pop("achado", None), f["tags"], f["nomes"])
        return r

    def _acao_marcar_no_mapa(self, args):
        import painel
        from especies import nome_especie
        self._ea_na_reserva()
        eu = self._earl_eu()
        if not eu:
            raise Recado("Ainda não li a sua posição no jogo.")
        dist = lambda p: ((p["x"] - eu["x"]) ** 2 + (p["y"] - eu["y"]) ** 2) ** 0.5 / 100          # noqa: E731
        if args.get("id"):                                   # 28/12: "marca esse" = o animal que o Earl acabou de citar
            b = earl_animais.por_id(self, args["id"])
            if b and isinstance(b.get("x"), (int, float)):
                return self._ea_por_pino(b, eu, [b["especie"]], [nome_especie(b["especie"]) or b["especie"]])
            if not args.get("especie"):
                raise Recado("Perdi esse animal de vista. Descreve ele de novo que eu procuro.")
        f = self._ea_filtro(args)
        r = earl_animais.procurar(self, f)
        if r.get("achado"):
            return self._ea_por_pino(r["achado"], eu, f["tags"], f["nomes"])
        if set(f) - {"tags", "nomes", "ordem"}:              # pediu um animal certo: não marca outro no lugar
            raise Recado(r["falar"])
        zonas = [z for z in (self.zonas_ro() or []) if z.get("especie") in f["tags"] and isinstance(z.get("x"), (int, float))]
        if not zonas:
            raise Recado(r["falar"])
        b = min(zonas, key=dist)
        nome = nome_especie(b["especie"]) or b["especie"]
        self.pino(b["x"], b["y"], nome)
        return {"ok": True, "falar": f"Pino no mapa: {nome} a {int(dist(b))} metros, {painel._rumo_nome(painel._rumo_bussola(eu, b))} "
                "(a zona mais perto, sem bicho visto)."}

    def _ea_por_pino(self, a, eu, tags, nomes):
        """Pino no animal achado; quem é ele vai junto, para o Earl não marcar um e falar de outro."""
        d = earl_animais.ficha(self, a, eu)
        self.pino(a["x"], a["y"], d["especie"])
        self._ea_citar(a, tags, nomes)
        det = earl_animais._detalhes(d, {"nomes": [d["especie"]]})
        return {"ok": True, "falar": f"Pino no mapa: {d['especie']}{' ' + det if det else ''}, a {d['distancia_m']} metros, {d['direcao']} "
                f"({'visto agora' if a['fonte'] == 'visto' else 'por onde deve andar'}).", "animal": d}

    def _acao_tirar_pino(self, args):
        if not self.dados.get("pino_app") and not (self.estado or {}).get("pino_jogo"):
            return {"ok": True, "falar": "Não há pino no mapa."}
        with self.lock:
            self.remover_pino()
        return {"ok": True, "falar": "Tirei o pino do mapa."}

    # --- sim e não
    def _acao_confirmar(self, args):
        p = getattr(self, "_ea_pendente", None)
        if not p or time.time() - p["ts"] > CONFIRMA_S:
            self._ea_pendente = None
            raise Recado("Não há nada esperando a sua confirmação. Peça de novo.")
        if p["vez"] == self._earl_vez:
            raise Recado("Pergunte ao jogador e espere ele responder.")
        self._ea_pendente = None
        return p["fazer"]()

    def _acao_cancelar(self, args):
        tinha, self._ea_pendente = getattr(self, "_ea_pendente", None), None
        return {"ok": True, "falar": "Tudo bem, não compro." if tinha else "Certo, não mexo em nada."}

    # --- o que o Earl precisa ver para entender a ordem
    def earl_mochila_espacos(self):
        lida = self._lida_mochila(pedir=False)
        dados = self.cache.json(self.caminho("jogo_dados.json"), None)
        if not lida or not lida.get("itens") or not dados:
            return None
        nomes = {c.get("id"): c for c in dados.get("itens") or []}
        mont = lida.get("municao") if isinstance(lida.get("municao"), dict) else {}
        out = []
        for s in extras.slots_mochila(dados, lida, self.equipamento()):
            d = {"espaco": s["n"], "item": s.get("nome") or "vazio"}
            if s.get("item") and s["tipo"] == "Inventory.Weapon":
                ids = mont.get(s.get("id")) or mont.get(str(s.get("id")).replace("_StoreItem", "_StoreAsset")) or []
                for x in ids if isinstance(ids, list) else []:
                    c = nomes.get(x) or {}
                    if str(c.get("tipo") or "").endswith("Attachments.Ammo"):
                        d["municao"] = c.get("nome")
                    elif c.get("nome"):
                        d.setdefault("acessorios", []).append(c["nome"])
            out.append(d)
        return out

    def earl_contratos(self):
        """As ofertas e os contratos ativos do app (para "aceita o contrato do lobo")."""
        out = []
        for m in self.dados.get("missoes") or []:
            if m.get("status") not in ("oferta", "ativa") or (m.get("reserva") and m["reserva"] != self.reserva()):
                continue
            d = {"id": m["id"], "situacao": "em oferta" if m["status"] == "oferta" else "aceito", "titulo": m.get("titulo"), "objetivo": m.get("descricao"),
                 "paga": m.get("creditos")}
            if m.get("taxa") and not m.get("taxa_paga"):
                d["taxa"] = m["taxa"]
            if m["status"] == "ativa" and m.get("meta"):
                d["feito"] = f"{m.get('progresso') or 0} de {m['meta']}"
            out.append(d)
        return out[:16] or None

