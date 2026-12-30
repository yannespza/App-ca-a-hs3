"""Gerador de contratos do Velho Earl, sem IA.

Cada contrato combina um ALVO (uma espécie da reserva, qualquer animal, espécies diferentes, marcar no binóculo
ou ir até lugares do mapa) com até três CONDIÇÕES (distância, um tiro só, tipo de arma, genética, sem torre,
atraído por chamariz, sem ser percebido, calibre certo, macho/fêmea). Tudo o que vai no contrato pode ser
conferido pelos eventos que o mod manda (abate, marcação, posição), então o progresso conta sozinho.
"""
import math
import random
import re
import time
import uuid

NPC = {
    "id": "earl",
    "nome": "Earl Whitaker",
    "apelido": "Velho Earl",
    "funcao": "Guia de caça e contratador da região",
    "retrato": "/img/npc_earl.png",
    "frase": "O vento não mente. Quem mente é caçador apressado.",
}

# o jogo junta o estado com outras marcas (bits acima de 4096). Contam só os 12 bits de baixo:
# fugindo 8, espreitando 16, atacando 32, investida 64, investigando 1024, acuado 2048 = percebeu você
ESTADOS_ALERTA = 8 | 16 | 32 | 64 | 1024 | 2048


def nao_percebeu(estado):
    """O animal ainda não tinha percebido você quando levou o primeiro tiro?"""
    if not isinstance(estado, int) or estado < 0:
        return False
    base = estado & 4095
    return not (base & ESTADOS_ALERTA) and bool(base & (1 | 2 | 4 | 128 | 256 | 512))

# dificuldade (créditos por animal) de cada grupo
VALOR_GRUPO = {"pato": 220, "ganso": 260, "peru": 380, "faisao": 220, "codorna": 180, "pomba": 160, "antilope": 650,
               "felino": 900, "roedor": 150, "cervo": 450, "alce": 800, "antilocapra": 520, "porco": 380, "coiote": 420,
               "lobo": 850, "raposa": 380, "coelho": 160, "urso": 1100, "carneiro": 700, "bisao": 1000, "outro": 350}
AVES = {"pato", "ganso", "peru", "faisao", "codorna", "pomba"}
PEQUENOS = AVES | {"roedor", "coelho"}
# 30/12 17h40 e 18h36 (dono): missão sem luneta só para animais médios e grandes
MEDIOS_GRANDES = {"alce", "urso", "cervo", "carneiro", "porco", "antilope", "antilocapra", "bisao", "lobo"}

# ------------------------------------------------------------------ textos
TITULOS_GRUPO = [
    "Praga de {g}", "Controle de {g}", "{G} no milharal", "Encomenda do açougue: {g}", "Pedido do fazendeiro",
    "Superpopulação de {g}", "Censo e controle: {g}", "{G} na cerca nova", "Mesa farta", "Carne para o inverno",
    "O fazendeiro não dorme", "Estrago na plantação", "Rastro fresco de {g}", "Problema na represa",
    "A cooperativa paga bem", "Equilíbrio da reserva", "Pedido do restaurante da vila", "Abate de manejo",
    "{G} demais, pasto de menos", "Trabalho de guarda-caça",
]
TITULOS_QUALQUER = [
    "Câmara fria vazia", "Dia de caça", "Carne para o posto", "Caçada livre", "Despensa do acampamento",
    "Feira de domingo", "Encomenda variada", "Saindo para o mato", "O que aparecer", "Sorte de principiante",
]
TITULOS_VARIEDADE = ["Coleção do museu", "Variedade é tudo", "Bicho de todo tipo", "Inventário da reserva", "Catálogo vivo"]
TITULOS_COND = {
    "longa": ["Tiro de elite", "Olho de águia", "Lá do outro lado do vale", "Precisão a distância", "Mão firme, mira longa",
              "Atirador de cumeeira", "Vento e queda", "O tiro da sua vida"],
    "media": ["Olho de lince", "Distância de respeito", "Tiro medido", "Nem perto, nem longe"],
    "curta": ["Distância segura", "Sem encostar no bicho", "Espaço de respeito", "Tiro com folga"],
    "um_tiro": ["Um tiro, um abate", "Sem segunda chance", "Bala única", "Tiro certeiro", "Primeira e última"],
    "arco": ["Caçada à moda antiga", "Corda e flecha", "Silêncio do arco", "Arqueiro do mato"],
    "espingarda": ["Chumbo no ar", "Trabalho de espingarda", "Cano duplo"],
    "rifle": ["Rifle no ombro", "Ferrolho afiado"],
    "curta_arma": ["Arma de cinto", "Revólver de fazendeiro"],
    "genetica": ["Troféu de colecionador", "Só o melhor", "Cabeça de parede", "Linhagem nobre", "Peça de museu"],
    "sem_torre": ["Pé-ante-pé", "Sem escada", "No chão, como antigamente", "Caçador de chão"],
    "torre": ["Lá de cima", "Vista da torre", "Paciência no alto", "Olho de gavião"],
    "esconderijo": ["Escondido no mato", "Quieto na espera", "Dentro da moita", "Paciência de esconderijo"],
    "atrair": ["Chamando o bicho", "Conversa de chamariz", "Vem pra mim", "Isca e paciência", "Canto de sereia"],
    "nao_detectado": ["Fantasma do mato", "Sombra no capim", "Ninguém te viu", "Vento na cara"],
    "calibre": ["Arma certa, abate limpo", "Calibre de respeito", "Ética em primeiro lugar"],
    "macho": ["O dono do território", "Atrás do macho", "Chefe da manada"],
    "femea": ["Controle de fêmeas", "Manejo de matrizes"],
}
TITULOS_MARCAR = ["Censo da fauna", "Olhos de binóculo", "Contagem de primavera", "Relatório para o guarda", "Quem anda por aí",
                  "Levantamento de campo", "Pesquisa da universidade", "Mapa de bichos"]
TITULOS_VISITAR = ["Conferir o lugar", "Reconhecimento", "Volta de inspeção", "Ronda do guarda", "Trilha de reconhecimento",
                   "Visita de rotina", "Lugar esquecido"]

FALAS_ABRE = [
    "Escuta aqui.", "Senta aí que eu explico.", "Tenho um serviço pra você.", "Recado do posto:",
    "Não é trabalho pra qualquer um.", "Pega o café que esse é dos bons.", "Ouvi dizer que você anda acertando os tiros.",
    "Chegou um pedido hoje cedo.", "Vou ser direto.", "Coisa rápida, mas bem paga.", "O telefone do posto não parou hoje.",
    "Lembrei de você na hora.", "Tem dinheiro na mesa.", "Isso aqui é sério.", "Bom dia, parceiro.",
]
FALAS_GRUPO = [
    "Tem {g} demais derrubando cerca na propriedade do Miller.", "O pessoal da vila reclamou de {g} comendo a horta.",
    "A população de {g} cresceu demais esse ano e o pasto não aguenta.", "O açougue da cidade encomendou {g}.",
    "Um fazendeiro me ligou desesperado com {g} no milharal.", "Tem {g} espantando o gado lá perto do rio.",
    "A associação quer equilibrar o número de {g} antes do inverno.", "Encomenda de carne de {g} pra festa da paróquia.",
    "Achei rastro fresco de {g} perto da estrada de terra.", "O veterinário pediu pra controlar a população de {g} por causa de doença.",
]
FALAS_QUALQUER = [
    "A câmara fria do posto está vazia.", "Os hóspedes do rancho querem carne de caça no jantar.",
    "É fim de mês e a despensa está pelada.", "Quero ver como você se vira sem eu escolher o bicho.",
    "Qualquer animal serve, desde que o tiro seja limpo.", "Tem feira no domingo e a banca de defumados está vazia.",
]
FALAS_COND = {
    "longa": ["Quero ver tiro longo: confira o vento, a queda da bala e respire antes de apertar.", "De longe, sem o bicho desconfiar.",
              "Leve uma luneta boa e o bipé. Paciência vale mais que pressa."],
    "media": ["Tiro de caçador que sabe o que faz: nada de chegar perto demais.", "Uma distância honesta, longe o bastante pro bicho não desconfiar."],
    "curta": ["Não precisa colar no bicho: atire com uma folga de distância.", "Nada de encostar: chegue só até a distância combinada."],
    "um_tiro": ["Um tiro só. Bicho ferido correndo no mato não é caça, é vergonha.", "Sem segundo disparo, entendeu?"],
    "arco": ["Deixa o rifle no carro: é no arco.", "Flecha só. Isso separa os caçadores dos atiradores."],
    "espingarda": ["Vai de espingarda, chumbo certo pra espécie.", "Espingarda no ombro e olho vivo."],
    "rifle": ["Rifle, e nada de improviso.", "Leve o rifle de confiança."],
    "curta_arma": ["Só com arma curta. Coisa de caçador experiente.", "Revólver ou pistola, nada de ombro."],
    "genetica": ["Não atire no primeiro que aparecer: use o binóculo e escolha um bicho de boa genética.",
                 "O cliente é exigente: só bicho de genética alta."],
    "sem_torre": ["Nada de torre ou espera. No chão, pé-ante-pé.", "Quero você andando, não sentado em escada."],
    "torre": ["Sobe numa torre e espera o bicho passar. Lá de cima ele não te sente.", "Torre de caça e paciência: deixa o bicho vir."],
    "esconderijo": ["Entra num esconderijo e fica quieto até o bicho chegar.", "Do esconderijo, sem pressa. Quem se mexe espanta."],
    "atrair": ["Use o chamador ou a isca de cheiro e espere o bicho vir até você.", "Bicho que vem até você é bicho que não te viu."],
    "nao_detectado": ["O animal não pode nem desconfiar que você está lá.", "Se ele te notar, não vale. Vento contra e devagar."],
    "calibre": ["Calibre certo pra espécie, senão é crueldade.", "Confira a tabela de calibres antes de sair."],
    "macho": ["Quero o macho: confirme no binóculo antes de atirar.", "Só macho. Marque com o binóculo pra ter certeza."],
    "femea": ["Desta vez são fêmeas: confirme no binóculo antes do tiro.", "Fêmea, e marque com o binóculo antes."],
}
FALAS_FECHA = ["Volta inteiro.", "Não me decepciona.", "Conto com você.", "Boa caçada.", "Vai com calma.", "Depois me conta como foi.",
               "O pagamento é bom.", "Cuidado com o vento.", ""]
FALAS_MARCAR = ["A universidade quer saber o que anda pela reserva. Marca os bichos no binóculo pra mim.",
                "Preciso de um censo da fauna. Binóculo no olho e anota tudo.", "O guarda pediu uma contagem. Não precisa atirar em nada.",
                "Quero saber quem está circulando por aqui antes da temporada abrir."]
FALAS_VISITAR = ["Tem um lugar que ninguém do posto foi conferir ainda. Dá uma passada lá.",
                 "Faz tempo que ninguém aparece por aqueles lados. Vai lá e me diz como está.",
                 "Preciso de olhos naquela área. Uma volta rápida resolve.", "Faz a ronda e confere se está tudo em ordem."]

DESC_COND = {
    "um_tiro": "com um único tiro", "arco": "usando arco ou besta", "espingarda": "usando espingarda", "rifle": "usando rifle",
    "curta_arma": "usando arma curta", "sem_torre": "sem estar em torre ou espera", "torre": "atirando de dentro de uma torre de caça",
    "esconderijo": "atirando de dentro de um esconderijo", "atrair": "atraído por chamador ou isca de cheiro",
    "nao_detectado": "sem que ele perceba você", "calibre": "com o calibre certo para a espécie",
    "macho": "macho (marque no binóculo antes)", "femea": "fêmea (marque no binóculo antes)",
}
MULT = {"longa": 1.7, "media": 1.25, "curta": 1.3, "um_tiro": 1.3, "arco": 1.6, "espingarda": 1.1, "rifle": 1.0, "curta_arma": 1.6,
        "sem_torre": 1.2, "torre": 1.15, "esconderijo": 1.25, "atrair": 1.35, "nao_detectado": 1.4, "calibre": 1.1, "macho": 1.2, "femea": 1.1}
# só distância mínima (sem limite máximo): "a X m ou mais"
FAIXAS = {"curta": [20, 25, 30, 35], "media": [60, 80, 100, 120, 150], "longa": [200, 250, 300, 350]}


def plural(nome, n=2):
    """'coelho' -> 'coelhos', 'bisão' -> 'bisões', 'veado-mula' -> 'veados-mula'."""
    if n == 1 or not nome:
        return nome
    cab, sep, resto = nome.partition("-")
    if cab.lower() == "cão":                        # 26/12 (missão da história: "3 cões-da-pradaria")
        cab = cab[:-2] + "ães"
    elif cab.endswith("ão"):
        cab = cab[:-2] + "ões"
    elif cab.endswith(("r", "z")):
        cab += "es"
    elif cab.endswith("m"):
        cab = cab[:-1] + "ns"
    elif cab.endswith("l") and not cab.endswith(("il",)):
        cab = cab[:-1] + "is"
    elif not cab.endswith("s"):
        cab += "s"
    return cab + sep + resto


def _g(nome):
    """'Pato / marreca' -> 'pato' (texto mais natural nos contratos)."""
    return nome.split(" / ")[0].lower()


def _arma_tipo(tipo):
    t = tipo or ""
    if "Bow" in t or "Crossbow" in t or "CrossBow" in t:
        return "arco"
    if "Shotgun" in t:
        return "espingarda"
    if "Handgun" in t or "Pistol" in t or "Revolver" in t:
        return "curta_arma"
    return "rifle"


def gerar(dados, pois, nome_grupo, grupos_reserva, cap, quantos=1):
    """Gera `quantos` contratos variados, sem repetir títulos já oferecidos agora.
    cap = extras.capacidade(): grupos que você consegue caçar com as armas e munição que tem, e com que tipo de arma."""
    if isinstance(cap, (list, tuple)):          # chamada antiga: só a lista de tipos de arma
        cap = {"grupos": {g: {"armas": list(cap), "atrair": True} for g in grupos_reserva}, "telemetro": True}
    grupos = [g for g in grupos_reserva if g in cap["grupos"]]
    usados = {m["titulo"] for m in dados.get("missoes", []) if m.get("status") in ("oferta", "ativa")}
    saida = []
    for _ in range(quantos * 8):
        if len(saida) >= quantos:
            break
        m = _um(grupos, pois, nome_grupo, cap)
        sorteio = random.random()
        nv = int(cap.get("nivel") or 0)
        faltam = {g: n for g, n in (cap.get("zonas_faltando") or {}).items() if n > 0 and g in grupos}
        if grupos and sorteio < 0.10:      # de vez em quando: descarte de genética fraca
            m = descarte(random.choice(grupos), nome_grupo, nv)
        elif faltam and sorteio < 0.16:    # reconhecimento de zonas não descobertas
            g = random.choice(list(faltam))
            m = reconhecimento(g, nome_grupo, faltam[g], nv)
        elif cap.get("corredor") and sorteio < 0.20:     # predadores perto dos bandos
            m = corredor(nome_grupo, nv)
        elif grupos and sorteio < 0.24:    # campanha em 3 etapas
            m = campanha(random.choice([g for g in grupos if g not in PREDADORES] or grupos), nome_grupo, nv)
        elif sorteio < 0.28 and cap.get("orgaos") and [g for g in grupos if g not in AVES]:   # abate limpo (mamíferos)
            m = abate_limpo(random.choice([g for g in grupos if g not in AVES]), nome_grupo, nv)
        elif cap.get("caes_tipos") and sorteio < 0.31:   # 09/12 (usuário: "missões com cão, mas não tão frequentes")
            m = missao_cao(grupos, nome_grupo, cap["caes_tipos"], nv, adestrador=bool(cap.get("adestrador"))) or m
        elif grupos and sorteio < 0.28 + 0.10 + 0.04 * nv:   # especiais: mais comuns com o nível
            abatidos = {str(a.get("id")) for a in dados.get("abates", [])}
            av = cap.get("avistamentos") or []
            m = especial(grupos, nome_grupo, cap, av, abatidos) or m
        if grupos and random.random() < 0.40:      # no estilo de um agente do jogo, na dificuldade do seu nível com ele
            m = estilo_agente(grupos, nome_grupo, cap) or m
        elif m and cap.get("nivel"):
            m["creditos"] = int(round(m["creditos"] * (1 + 0.1 * min(5, cap["nivel"])) / 10) * 10)   # mais difícil, paga mais
        if m and m["titulo"] not in usados:
            usados.add(m["titulo"])
            saida.append(m)
    return saida


def _um(grupos, pois, nome_grupo, cap):
    # sem arma+munição para nada da reserva (jogo novo): só censo no binóculo e reconhecimento
    caca = 1 if grupos else 0
    # progresso: com mais reputação, observar/visitar fica raro e os contratos ficam mais difíceis
    nv = max(0, min(5, int(cap.get("nivel") or 0)))
    leve = max(0.15, 1 - nv * 0.17)
    forma = random.choices(["grupo", "qualquer", "variedade", "marcar", "marcar_grupo", "visitar"],
                           weights=[50 * caca, 16 * caca, (7 + 3 * nv) * caca if len(grupos) > 1 else 0,
                                    10 * leve if caca else 10, 7 * leve if caca else 7, (7 * leve if caca else 7) if pois else 0])[0]
    if forma in ("marcar", "marcar_grupo"):
        return _marcar(grupos if forma == "marcar_grupo" and grupos else None, nome_grupo)
    if forma == "visitar":
        return _visitar(pois) if pois else _marcar(None, nome_grupo)
    grupo = random.choice(grupos) if forma == "grupo" else None
    # tipos de arma que você consegue usar nesse alvo (arma sua + munição sua permitida)
    if grupo:
        armas_tipos = cap["grupos"][grupo]["armas"]
        pode_atrair = cap["grupos"][grupo]["atrair"]
    else:
        armas_tipos = sorted({t for g in grupos for t in cap["grupos"][g]["armas"]})
        pode_atrair = any(cap["grupos"][g]["atrair"] for g in grupos)
    pequeno = grupo in PEQUENOS
    meta = random.choice([1, 1, 2, 2, 3, 4, 5] if pequeno else [1, 1, 1, 2, 2, 3])
    if forma == "variedade":
        meta = random.choice([2, 3, 3, 4])

    # condições: 0 a 3, sem combinações impossíveis
    cond, chaves = {}, []
    n = random.choices([0, 1, 2, 3], weights=[max(2, 18 - 4 * nv), max(15, 45 - 4 * nv), 28 + 4 * nv, 9 + 4 * nv])[0]
    if nv >= 3 and random.random() < 0.4:
        meta += 1
    opcoes = ["dist", "um_tiro", "arma", "genetica", "sem_torre", "atrair", "nao_detectado", "calibre", "sexo", "estrutura"]
    random.shuffle(opcoes)
    for o in opcoes:
        if len(chaves) >= n:
            break
        if o == "dist":
            arma = cond.get("arma")
            faixas = ["curta", "media"] if arma in ("arco", "curta_arma") or pequeno or "rifle" not in armas_tipos else ["curta", "media", "longa", "longa"]
            if arma == "espingarda" or grupo in AVES:      # chumbo não vai longe
                faixas = ["curta"]
            f = random.choice(faixas)
            cond["dist_min"] = random.choice(FAIXAS[f])
            chaves.append(f)
        elif o == "arma":
            tipos = [t for t in armas_tipos if t != "rifle" or not pequeno] or list(armas_tipos)
            if "longa" in chaves:
                tipos = [t for t in tipos if t == "rifle"]
            if not tipos or len(armas_tipos) < 2:      # com um tipo só, exigir o tipo não acrescenta nada
                continue
            t = random.choice(tipos)
            if grupo in AVES and t not in ("espingarda", "arco"):
                continue
            cond["arma"] = t
            chaves.append(t)
        elif o == "genetica":
            cond["genetica"] = random.choice([0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8])
            chaves.append("genetica")
        elif o == "sexo":
            if not grupo or grupo in AVES:
                continue
            s = random.choice(["macho", "macho", "femea"])
            cond["sexo"] = s
            chaves.append(s)
        elif o == "atrair" and not pode_atrair:
            continue
        elif o == "estrutura":
            if cond.get("sem_torre"):
                continue
            e = "esconderijo" if grupo in AVES else random.choice(["torre", "esconderijo"])
            cond[e] = True
            chaves.append(e)
        elif o == "sem_torre" and (cond.get("torre") or cond.get("esconderijo")):
            continue
        elif o in ("um_tiro", "sem_torre", "atrair", "nao_detectado", "calibre"):
            cond[o] = True
            chaves.append(o)
    if forma == "variedade":
        cond["variedade"] = True

    # texto
    nome = _g(nome_grupo(grupo)) if grupo else None
    if forma == "variedade":
        alvo = f"{meta} animais de espécies diferentes"
    elif grupo:
        alvo = f"{meta} {plural(nome, meta)}"
    else:
        alvo = "1 animal de qualquer espécie" if meta == 1 else f"{meta} animais de qualquer espécie"
    if cond.get("sexo") and forma != "variedade":
        alvo += " " + ({"macho": "macho", "femea": "fêmea"}[cond["sexo"]] if meta == 1 else
                       {"macho": "machos", "femea": "fêmeas"}[cond["sexo"]]) + " (confirme no binóculo antes)"
    varios = meta > 1
    partes = []
    if "dist_min" in cond:
        partes.append(f"a {cond['dist_min']} m ou mais")
    if "genetica" in cond:
        partes.append(f"com genética de {int(cond['genetica'] * 100)}% ou mais")
    for c in chaves:
        if c in ("macho", "femea"):
            continue
        if c == "nao_detectado":
            partes.append("sem que os animais percebam você" if varios else "sem que o animal perceba você")
        elif c == "atrair":
            partes.append("atraídos por chamador ou isca de cheiro" if varios else "atraído por chamador ou isca de cheiro")
        elif c in DESC_COND:
            partes.append(DESC_COND[c])
    descricao = f"Abata e recolha {alvo}" + (", " + ", ".join(partes) if partes else "") + "."

    if chaves and random.random() < 0.65:
        titulo = random.choice(TITULOS_COND[random.choice(chaves)])
    elif forma == "variedade":
        titulo = random.choice(TITULOS_VARIEDADE)
    elif grupo:
        titulo = random.choice(TITULOS_GRUPO).format(g=nome, G=nome[:1].upper() + nome[1:])
    else:
        titulo = random.choice(TITULOS_QUALQUER)
    fala = " ".join(x for x in [
        random.choice(FALAS_ABRE),
        random.choice(FALAS_GRUPO).format(g=nome) if grupo else random.choice(FALAS_QUALQUER),
        *(random.choice(FALAS_COND[c]) for c in chaves[:2]),
        random.choice(FALAS_FECHA)] if x)

    valor = VALOR_GRUPO.get(grupo or "outro", 350) * meta
    for c in chaves:
        valor *= MULT.get(c, 1.15)
    if "genetica" in cond:
        valor *= 1 + (cond["genetica"] - 0.4) * 2
    valor = int(round(max(200, min(6000, valor)) / 50) * 50)
    m = _base(titulo, fala, descricao, meta, valor)
    m.update({"tipo": "combo", "grupo": grupo, "cond": cond})
    if "dist_min" in cond:
        m["dist_min"] = cond["dist_min"]
    return m


def _marcar(grupos, nome_grupo):
    grupo = random.choice(grupos) if grupos else None
    meta = random.choice([2, 3, 4] if grupo else [4, 5, 6, 8, 10])
    alvo = f"{meta} {plural(_g(nome_grupo(grupo)), meta)} diferentes" if grupo else f"{meta} animais diferentes"
    m = _base(random.choice(TITULOS_MARCAR), random.choice(FALAS_ABRE) + " " + random.choice(FALAS_MARCAR),
              f"Marque {alvo} com o binóculo.", meta, int(round((110 if not grupo else 160) * meta / 10) * 10))
    m.update({"tipo": "combo", "grupo": grupo, "cond": {"marcar": True}})
    return m


def _visitar(pois):
    cand = [p for p in pois if p.get("categoria") in ("lugar", "torre", "acampamento", "estrutura")
            and p.get("nome") and "_" not in p["nome"] and "Contract" not in p["nome"] and "Zone" not in p["nome"]]
    contagem = {}
    for p in cand:
        contagem[p["nome"]] = contagem.get(p["nome"], 0) + 1
    cand = [p for p in cand if contagem[p["nome"]] == 1]      # "Estrutura de caça" repetido não diz onde ir
    novos = [p for p in cand if not p.get("descoberto")]
    cand = novos or cand
    if not cand:
        return None
    n = random.choice([1, 1, 2, 3]) if len(cand) >= 3 else 1
    locais = random.sample(cand, n)
    nomes = ", ".join(p["nome"] for p in locais)
    desc = f"Vá até: {nomes}." if n == 1 else f"Passe por estes {n} lugares: {nomes}."
    m = _base(random.choice(TITULOS_VISITAR), random.choice(FALAS_ABRE) + " " + random.choice(FALAS_VISITAR), desc, n, 450 * n + 150)
    m.update({"tipo": "combo", "cond": {"visitar": True},
              "locais": [{"x": p["x"], "y": p["y"], "z": p.get("z", 0), "nome": p["nome"], "hash": p["hash"]} for p in locais]})
    m["local"] = m["locais"][0]
    return m


def sem_rapaz(texto):
    """02/12 (regra do usuário): o Earl não começa a fala com "Rapaz", e o "rapaz"/"garoto" no meio da frase sai.
    22/12 (revisão): a limpeza só existia numa função que nada mais chamava, e a carcaça saía com "Rapaz, achamos..."."""
    t = (texto or "").strip()
    t = re.sub(r"^\s*(rapaz|garoto)\s*,\s*", "", t, flags=re.I)
    t = re.sub(r",\s*(rapaz|garoto)\b", "", t, flags=re.I)
    t = re.sub(r"\b(rapaz|garoto)\s*,\s*", "", t, flags=re.I)
    return t[:1].upper() + t[1:]


def _base(titulo, fala, descricao, meta, creditos):
    return {"titulo": titulo[:60], "fala": sem_rapaz(fala)[:500], "descricao": descricao, "meta": max(1, int(meta)),
            "creditos": int(creditos), "reputacao": max(5, min(100, int(creditos) // 30)),
            "id": uuid.uuid4().hex[:8], "status": "oferta", "progresso": 0, "contados": [], "criada": time.time(), "origem": "local"}


def _na_area(pos, area, folga=0):
    """Dentro do círculo, medido no mapa. 22/12: a conta com a altura (centro em z = 0) encolhia o círculo no Colorado,
    onde o chão fica a uns -540 m: o censo de bando (400 m) nunca contava."""
    return bool(pos) and math.hypot(pos["x"] - area["x"], pos["y"] - area["y"]) / 100 <= area.get("raio_m", 400) + folga


def conta(m, evento, dentro, arma_tipo_de):
    """True se o evento conta para o contrato `combo` m."""
    c = m.get("cond") or {}
    tipo = evento.get("tipo")
    if c.get("carcaca") is not None:
        return tipo in ("abate_confirmado", "carcaca_recolhida") and str(evento.get("id")) == str(c["carcaca"])
    if c.get("sem_abate"):
        # "deixe crescer": cada dia do jogo sem abater a espécie conta; abater a espécie zera a contagem
        if tipo == "dia":
            return True
        if tipo == "abate_confirmado" and evento.get("especie") == c["sem_abate"]:
            m["contados"], m["progresso"] = [], 0
            m["recomecou"] = (m.get("recomecou") or 0) + 1
        return False
    if c.get("marcar"):
        if c.get("area"):     # censo de um bando: só vale animal da espécie dentro da área do bando
            return (tipo == "marcado" and evento.get("especie") == c.get("especie")
                    and _na_area(evento.get("pos"), c["area"]))
        if tipo != "marcado" or (m.get("grupo") and evento.get("grupo") != m["grupo"]):
            return False
        return not c.get("comedouro") or no_comedouro(m, evento)
    if c.get("zonas"):
        return tipo == "zona_descoberta" and (not m.get("grupo") or evento.get("grupo") == m["grupo"])
    if c.get("visitar"):
        if tipo != "posicao":
            return False
        feitos = set(m.get("visitados") or [])
        for i, loc in enumerate(m.get("locais") or [m.get("local")]):
            if loc and i not in feitos and _chegou(evento.get("pos"), loc, dentro):
                m.setdefault("visitados", []).append(i)
                proximo = next((l for j, l in enumerate(m.get("locais") or []) if j not in m["visitados"]), None)
                if proximo:
                    m["local"] = proximo
                evento["id"] = f"local{i}"
                return True
        return False
    if c.get("taxidermia") and tipo == "empalhado":
        # missão urgente do veterano: a taxidermia conta depois do abate do alvo (o jogo não diz qual animal foi)
        return any(str(k).startswith("abate_confirmado:") for k in (m.get("contados") or []))
    if tipo != "abate_confirmado":
        return False
    if m.get("grupo") and evento.get("grupo") != m["grupo"]:
        return False
    if c.get("pequeno") and evento.get("grupo") not in PEQUENOS:        # 14/12: contratos de caça pequena
        return False
    if c.get("conhecido") and (evento.get("visitas") or 0) < 2:
        return False
    if c.get("especie") and evento.get("especie") != c["especie"]:
        return False
    if c.get("lendario") and (evento.get("medalha_nivel") or 0) < 4:      # 07/12: lendário = troféu acima de ouro
        return False
    if c.get("variedade") and evento.get("grupo") in set(m.get("grupos_feitos") or []):
        return False
    d = evento.get("distancia_m") or 0
    if "dist_min" in c and d < c["dist_min"]:      # sem limite máximo
        return False
    if c.get("um_tiro") and (evento.get("tiros") or 1) > 1:
        return False
    if c.get("arma") and arma_tipo_de(evento.get("arma")) != c["arma"]:
        return False
    if "genetica_max" in c and (evento.get("potencial") or evento.get("genetica") or 1) > c["genetica_max"]:
        return False
    if "genetica" in c and (evento.get("genetica") or 0) < c["genetica"]:
        return False
    if c.get("sem_torre") and evento.get("torre") is not False:
        return False
    if c.get("predador") and evento.get("grupo") not in PREDADORES:
        return False
    if c.get("perto_de") and not _na_area(evento.get("pos"), c["perto_de"]):
        return False
    if c.get("longe_cansada") and evento.get("longe_cansada") is not True:
        return False
    if c.get("torre") and evento.get("estrutura_tipo") != "torre":
        return False
    if c.get("esconderijo") and evento.get("estrutura_tipo") != "esconderijo":
        return False
    if c.get("atrair") and evento.get("atraido") is not True:
        return False
    if c.get("nao_detectado") and not nao_percebeu(evento.get("estado_animal")):
        return False
    if c.get("calibre") and evento.get("calibre_compativel") is not True:
        return False
    if c.get("sexo"):
        s = (evento.get("sexo_nome") or "").lower()
        if not s.startswith("macho" if c["sexo"] == "macho" else "fêmea"):
            return False
    # ---- contratos especiais
    if "dist_max" in c and (d <= 0 or d > c["dist_max"]):
        return False
    if c.get("sem_chamariz") and evento.get("atraido") is True:
        return False
    if "janela" in c:
        h = evento.get("hora_jogo")
        ini, fim = c["janela"]
        if not isinstance(h, (int, float)) or not ((ini <= h < fim) if ini < fim else (h >= ini or h < fim)):
            return False
    if "morte_max_s" in c:
        t = evento.get("segundos_ate_morte")
        if t is None or t > c["morte_max_s"]:
            return False
    if c.get("em_movimento") and (evento.get("vel_animal") or 0) < 2:
        return False
    if c.get("alvo_id") is not None and str(evento.get("id")) != str(c["alvo_id"]):
        return False
    if c.get("sem_luneta") and evento.get("tem_luneta") is not False:
        return False
    if c.get("semana"):
        feitos = list(m.get("grupos_feitos") or [])
        faltam_esp = c.get("especies_min", 1) - len(set(feitos))
        vagas = m.get("meta", 1) - len(m.get("contados") or [])
        if evento.get("grupo") in feitos and vagas <= faltam_esp:
            return False                      # as vagas que sobram precisam ser de espécies novas
        m.setdefault("grupos_feitos", []).append(evento.get("grupo"))
        return True
    if c.get("cao_tipo") and not any(_tipo_cao(x.get("raca")) == c["cao_tipo"] for x in caes_do_abate(evento)):
        # 09/12: missão com cão: o cão daquele tipo tinha que estar junto no abate (22/12: qualquer um dos que estão em campo)
        m["sem_cao"] = {"id": evento.get("id"), "caes": [x.get("nome") for x in caes_do_abate(evento) if x.get("nome")]}
        return False
    if c.get("vital") and not acertou_vital(evento.get("orgaos")):
        return False
    if not conta_agente(c, evento):
        return False
    am = m.get("ameaca")
    if am:                                    # 22/12: predador rondando só vale na área da ameaça (ameaca.py)
        correu = min(400, evento.get("correu_m") or 0)
        ronda = dict(am["ponto"], raio_m=400) if am.get("ponto") else None      # 30/12: vale também no lugar da ronda
        if not _na_area(evento.get("pos"), am, correu) and not (ronda and _na_area(evento.get("pos"), ronda, correu)):
            p = evento.get("pos")
            if p:
                m["fora_area"] = {"id": evento.get("id"), "raio_m": am["raio_m"],
                                  "m": round(math.hypot(p["x"] - am["x"], p["y"] - am["y"]) / 100)}
            return False
    if "perto_presa_m" in c:
        if evento.get("grupo") not in PREDADORES:
            return False
        dz = evento.get("perto_presa_m")
        if dz is None or dz > c["perto_presa_m"]:
            return False
    if c.get("mesmo_dia"):
        dia = evento.get("dia_jogo")
        if m.get("dia_ref") is None or dia != m["dia_ref"]:
            # virou o dia: recomeça (o que valia era tudo no mesmo dia do jogo)
            m["dia_ref"], m["contados"], m["grupos_feitos"] = dia, [], []
    if c.get("lagoa_nova"):
        # pela posição da lagoa (até 300 m), não pelo nome: o centro dela muda um pouco quando o app descobre mais um
        # ponto de pato, e o segundo pato da mesma lagoa nova tem de valer
        lg = evento.get("lagoa_xy")
        ja = bool(lg) and any(math.hypot(lg[0] - x, lg[1] - y) <= 30000 for x, y in m.get("lagoas_novas") or [])
        if not lg or (evento.get("lagoa_nova") is not True and not ja):
            return False
        if not ja:
            m.setdefault("lagoas_novas", []).append([lg[0], lg[1]])
    if c.get("colonias_diferentes"):
        col = evento.get("colonia")
        if not col or col in (m.get("colonias_feitas") or []):
            return False
        m.setdefault("colonias_feitas", []).append(col)
    if c.get("comedouro") and not no_comedouro(m, evento):
        return False
    if c.get("variedade"):
        m.setdefault("grupos_feitos", []).append(evento.get("grupo"))
    return True


# ------------------------------------------------------------------ contratos especiais do Earl
def especial(grupos, nome_grupo, cap, avistamentos=None, abatidos=()):
    """Um contrato especial (mais difícil, paga mais). Devolve None se não houver como montar."""
    if not grupos:
        return None
    nv = int(cap.get("nivel") or 0)
    caca = [g for g in grupos if g not in AVES] or grupos
    aves = [g for g in grupos if g in AVES]
    opcoes = ["mira", "triplice", "madrugada", "longe", "perto", "corte"] + (["voo"] if aves else []) + (["fugitivo"] if avistamentos else [])
    tipo = random.choice(opcoes)
    g = random.choice(caca)
    nome = _g(nome_grupo(g))
    if tipo == "fugitivo":
        vivos = [a for a in avistamentos if (a.get("potencial") or 0) >= 0.8 and str(a.get("id")) not in abatidos]
        if not vivos:
            tipo = "longe"
        else:
            a = max(vivos, key=lambda x: x.get("potencial") or 0)
            nome_esp = a.get("especie_nome") or "animal"
            m = _base("Troféu fugitivo", f"Aquele {nome_esp.lower()} de potencial {int(a['potencial'] * 100)}% que você marcou ainda está solto por aí. "
                      "Cliente graúdo quer ele. Volte onde viu e termine o serviço.",
                      f"Abata o {nome_esp.lower()} que você marcou (potencial {int(a['potencial'] * 100)}%). Última vez visto no ponto marcado.",
                      1, 2200 + 300 * nv)
            m.update({"tipo": "combo", "cond": {"alvo_id": a.get("id")}, "vendedor": "NPC.Vendor.SportsShooter", "especial": "fugitivo"})
            if a.get("pos"):
                m["local"] = {"x": a["pos"]["x"], "y": a["pos"]["y"], "z": a["pos"].get("z", 0), "nome": "Último lugar visto", "raio_m": 150}
            return m
    if tipo == "mira" and not any(x in MEDIOS_GRANDES for x in caca):
        tipo = "longe"
    if tipo == "mira":
        g = random.choice([x for x in caca if x in MEDIOS_GRANDES])
        nome = _g(nome_grupo(g))
        m = _base("Caça tradicional", "Tem cliente que não acredita mais em caçador sem luneta. Vamos provar que você é dos antigos.",
                  f"Abata 1 {nome} com rifle ou espingarda sem luneta (mira aberta).", 1, 900 + 150 * nv)
        m.update({"tipo": "combo", "grupo": g, "cond": {"sem_luneta": True}, "vendedor": "NPC.Vendor.SportsShooter", "especial": "mira"})
    elif tipo == "triplice":
        n = 3
        m = _base("Tríplice da reserva", "Três espécies diferentes no mesmo dia, do amanhecer até a noite. Se o dia virar, recomeça do zero.",
                  f"Abata {n} espécies diferentes no mesmo dia do jogo (sem passar a noite).", n, 2400 + 300 * nv)
        m.update({"tipo": "combo", "cond": {"variedade": True, "mesmo_dia": True}, "vendedor": "NPC.Vendor.Butcher", "especial": "triplice"})
    elif tipo == "madrugada":
        janela = random.choice([(4.5, 6.5), (20.0, 23.5)])
        txt = "entre 4h30 e 6h30" if janela[0] < 12 else "depois das 20h"
        m = _base("Turno da madrugada" if janela[0] < 12 else "Turno da noite",
                  "Bicho esperto anda quando ninguém está olhando. Pouca luz, muita paciência.",
                  f"Abata 1 {nome} {txt} (hora do jogo).", 1, 1100 + 150 * nv)
        m.update({"tipo": "combo", "grupo": g, "cond": {"janela": list(janela)}, "vendedor": "NPC.Vendor.SportsShooter", "especial": "madrugada"})
    elif tipo == "longe":
        dist = (250 if nv < 3 else 300) if g in MEDIOS_GRANDES else 80 if g in PEQUENOS else 220 if nv < 3 else 250
        m = _base("Tiro de precisão extrema", "Esse é pra quem sabe ler vento e queda de bala.",
                  f"Abata 1 {nome} a {dist} m ou mais.", 1, 1500 + 200 * nv)
        m.update({"tipo": "combo", "grupo": g, "cond": {"dist_min": dist}, "vendedor": "NPC.Vendor.SportsShooter", "especial": "longe"})
    elif tipo == "perto":
        m = _base("Aproximação fantasma", "Chegue perto sem chamariz e sem o bicho perceber. Silêncio e vento no rosto.",
                  f"Abata 1 {nome} a menos de 25 m, sem chamariz e sem o animal perceber você.", 1, 1600 + 200 * nv)
        m.update({"tipo": "combo", "grupo": g, "cond": {"dist_max": 25, "sem_chamariz": True, "nao_detectado": True},
                  "vendedor": "NPC.Vendor.SportsShooter", "especial": "perto"})
    elif tipo == "corte":
        m = _base("Corte de primeira", "Cliente exigente: quer carne sem estrago. Tiro no lugar certo, calibre certo, bicho caindo na hora.",
                  f"Abata 1 {nome} com calibre adequado e que morra em até 5 segundos depois do tiro.", 1, 1300 + 150 * nv)
        m.update({"tipo": "combo", "grupo": g, "cond": {"calibre": True, "morte_max_s": 5}, "vendedor": "NPC.Vendor.Butcher", "especial": "corte"})
    else:  # voo
        ga = random.choice(aves)
        na = _g(nome_grupo(ga))
        m = _base("Ave em voo", "Ave parada qualquer um acerta. Quero ver no voo.",
                  f"Abata 2 {plural(na, 2)} em movimento (voando ou correndo).", 2, 900 + 150 * nv)
        m.update({"tipo": "combo", "grupo": ga, "cond": {"em_movimento": True}, "vendedor": "NPC.Vendor.SportsShooter", "especial": "voo"})
    m["reputacao"] = int(m["reputacao"] * 1.5)
    return m


def carcaca(id_animal, especie_nome, centro, raio_m=50):
    """Controle: recolher a carcaça de um animal que morreu de causa natural (missão rápida do Guarda-florestal)."""
    nome = especie_nome or "animal"
    m = _base(f"Carcaça de {nome.lower()}",
              f"Achamos um(a) {nome.lower()} morto(a) por causas naturais. Vá até a área marcada, ache a carcaça e recolha antes que atraia predadores.",
              f"Recolha a carcaça de {nome.lower()} dentro da área marcada no mapa.", 1, 120)
    m.update({"tipo": "combo", "cond": {"carcaca": id_animal}, "vendedor": "NPC.Vendor.Ranger", "rapida": True,
              "local": {"x": centro[0], "y": centro[1], "z": centro[2], "nome": f"Área da carcaça (~{raio_m} m)", "raio_m": raio_m}})
    m["reputacao"] = 15
    return m


AGENTE_NOME = {"NPC.Vendor.SportsShooter": "Atirador esportivo", "NPC.Vendor.Ranger": "Guarda-florestal",
               "NPC.Vendor.Butcher": "Açougueiro", "NPC.Vendor.DogHandler": "Adestrador de cães"}


def agente_de(m, regra_antiga=False):
    """Agente do jogo que recebe a reputação do contrato do Earl (mostrado no cartão antes de aceitar).
    29/12: a missão "Com o cão" já nasce com o Adestrador de cães em `vendedor` (missao_cao), quando a reserva tem um.
    07/12 21h34 (usuário concordou): controle de população vai para o Guarda-florestal, não para o Açougueiro:
    predador (ninguém compra carne de lobo) e espécie que o censo diz que está sobrando ("sobrando" na oferta).
    Contratos de antes disso guardam o agente da regra antiga (fixar_agentes), para não mudar o que já foi mostrado."""
    v = m.get("vendedor")
    if v in AGENTE_NOME:
        return v
    c = m.get("cond") or {}
    if c.get("marcar") or c.get("visitar") or c.get("carcaca") is not None:
        return "NPC.Vendor.Ranger"                 # censo, reconhecimento, manejo
    tiro = ("dist_min", "um_tiro", "arma", "calibre", "nao_detectado", "genetica", "sexo")
    if any(k in c for k in tiro):
        return "NPC.Vendor.SportsShooter"          # tiro, distância, troféu, equipamento
    if not regra_antiga and (m.get("grupo") in PREDADORES or m.get("sobrando")):
        return "NPC.Vendor.Ranger"                 # controle de população
    return "NPC.Vendor.Butcher"                    # abate simples, várias espécies, atrair: carne


def fixar_agentes(missoes_lista):
    """Uma vez: contratos que já existiam ficam com o agente que mostravam (regra antiga)."""
    for m in missoes_lista or []:
        if isinstance(m, dict) and m.get("vendedor") not in AGENTE_NOME:
            m["vendedor"] = agente_de(m, regra_antiga=True)


PREDADORES = ("coiote", "lobo", "raposa", "felino", "urso")
AVES = ("pato", "ganso", "faisao", "codorna", "pomba", "peru")

ORGAOS = [("heart", "Coração"), ("lung", "Pulmão"), ("brain", "Cérebro"), ("spin", "Coluna"), ("neck", "Pescoço"),
          ("liver", "Fígado"), ("kidney", "Rim"), ("stomach", "Estômago"), ("intestin", "Intestino"), ("bowel", "Intestino"),
          ("artery", "Artéria"), ("aorta", "Artéria"), ("bone", "Osso"), ("muscle", "Músculo"), ("flesh", "Carne"), ("rib", "Costelas"), ("leg", "Perna"),
          ("head", "Cabeça"), ("jaw", "Mandíbula"), ("guts", "Vísceras"), ("skull", "Crânio")]
VITAIS = ("heart", "lung", "brain", "spin", "artery", "aorta")


def nome_orgao(tag):
    t = (tag or "").lower()
    return next((n for k, n in ORGAOS if k in t), (tag or "").split(".")[-1])


def acertou_vital(orgaos):
    return any(any(v in (o or "").lower() for v in VITAIS) for o in orgaos or [])


# ------------------------------------------------------------------ 09/12: missões do Earl com cão (raras)
# O que cada tipo de cão faz na caça (Advanced Dogs, 9/12) e em que bicho a missão faz sentido
CAO_MISSAO = {
    "Retriever": {"grupos": AVES, "cao": "um Labrador", "faz": "buscar a ave abatida",
                  "fala": "Ave caída no mato ou na água é ave perdida sem um bom cão de busca. Leve o seu Labrador e deixe ele trabalhar."},
    "Bayer": {"grupos": {"urso", "felino", "porco", "lobo", "coiote"}, "cao": "um Coonhound ou um Foxhound", "faz": "acuar o bicho",
              "fala": "Bicho bravo a gente não persegue sozinho. Solte o cão, deixe ele acuar e chegue com calma para o tiro."},
    "BloodHound": {"grupos": {"cervo", "alce", "carneiro", "antilocapra", "antilope", "bisao", "urso"}, "cao": "o Bávaro",
                   "faz": "seguir o rastro de sangue",
                   "fala": "Animal ferido não pode ficar no mato. Com o Bávaro junto, nenhum se perde: ele segue o sangue até o fim."},
    "Pointer": {"grupos": {"faisao", "codorna", "peru", "pomba"}, "cao": "um Braco", "faz": "achar e apontar a ave",
                "fala": "Ave escondida no capim só aparece com um cão de aponte. Deixe o Braco procurar e fique pronto quando ele travar."},
    "Beagler": {"grupos": {"coelho", "raposa"}, "cao": "um Beagle", "faz": "tocar a caça na sua direção",
                "fala": "Coelho e raposa correm em círculo. Solte o Beagle, ele levanta o bicho e traz de volta para perto de você."},
}


def _tipo_cao(raca):
    partes = str(raca or "").split(".")
    return partes[2] if len(partes) > 2 and partes[0] == "Companion" and partes[1] == "Type" else None


def caes_do_abate(ev):
    """Os cães que estavam junto no abate. 22/12: são até 3 em campo e o abate guardava só o primeiro da lista: com o
    Labrador na frente, o contrato de acuar não contou mesmo com o Coonhound acuando o urso. Abate antigo só tem `cao`."""
    ev = ev or {}
    return [x for x in (ev.get("caes") or [ev.get("cao")]) if isinstance(x, dict) and (x.get("nome") or x.get("raca"))]


def missao_cao(grupos, nome_grupo, tipos, nivel=0, adestrador=False):
    """09/12 (usuário: "missões do Earl com cão, mas não tão frequentes"): abater com o cão do tipo certo junto.
    Só sai quando um cão daquele tipo está com você e há na reserva um bicho que combina com ele.
    29/12 (usuário: "Earl não manda pontos para a adestradora de cães?"): com `adestrador` (a reserva tem esse agente),
    a reputação vai para o Adestrador de cães. Sem ele, e nos contratos de antes, vale o agente de sempre (agente_de)."""
    op = [(t, g) for t in tipos if t in CAO_MISSAO for g in grupos if g in CAO_MISSAO[t]["grupos"]]
    if not op:
        return None
    t, g = random.choice(op)
    info = CAO_MISSAO[t]
    nome = _g(nome_grupo(g))
    meta = 1 if g not in PEQUENOS else random.choice([2, 3])
    m = _base(f"Com o cão: {nome}"[:60], info["fala"],
              f"Abata {meta} {plural(nome, meta)} com {info['cao']} junto ({info['faz']}).",
              meta, (VALOR_GRUPO.get(g, 350) * 1.6 + 250) * meta + 120 * nivel)
    m.update({"tipo": "combo", "grupo": g, "cond": {"cao_tipo": t}, "com_cao": True})
    if adestrador:
        m["vendedor"] = "NPC.Vendor.DogHandler"
    return m


# ------------------------------------------------------------------ contratos com comedouro
# 30/12 16h03 (dono: "Crie algumas missões do Earl com comedouros tbm"). Vale o bicho abatido (ou marcado) a até COMEDOURO_M de um
# comedouro montado por você, do modelo que chama aquela espécie (comedouros.py diz qual em evento["comedouros"]).
COMEDOURO_M = 80
COMEDOURO_GRUPOS = {"milho": ("cervo", "alce"), "urso": ("urso",), "lobo": ("lobo",), "porco": ("porco",),
                    "antilope": ("antilope", "antilocapra", "carneiro"), "felino": ("felino", "coiote", "raposa")}
COMEDOURO_NOME = {"milho": "Uapiti e veados", "urso": "Urso", "lobo": "Lobos", "porco": "Javali e queixada",
                  "antilope": "Antílopes e carneiros", "felino": "Felinos, coiote e raposa"}
COMEDOURO_ALVO = {"porco": ("javali ou queixada", "javalis ou queixadas"), "antilope": ("nilgai ou órix", "nilgais ou órix"), "felino": ("lince ou puma", "linces ou pumas")}
COMEDOURO_TIPOS = {      # tipo: (título, fala, multiplicador do pagamento)
    "espera": ("Mesa posta: {g}", "Monte o comedouro, escolha de que lado o vento sopra e espere. Quem tem pressa come sozinho.", 1.2),
    "longe": ("De longe, na mesa: {g}", "Comedouro montado, agora se afaste. Quero o tiro de quem confia na mira, não de quem encosta no bicho.", 1.6),
    "limpo": ("Prato limpo: {g}", "Bicho parado, comendo, na distância que você escolheu: não tem desculpa pra segundo tiro.", 1.6),
    "macho": ("O maior da mesa: {g}", "Vai chegar o bando inteiro. Segure o dedo, passe o binóculo em cada um e leve só o macho.", 1.5),
    "fantasma": ("Convidado sem saber: {g}", "Se algum levantar a cabeça e olhar pra você, acabou o jantar. Vento no rosto e nada de pressa.", 1.6),
    "tarde": ("Jantar das seis: {g}", "Esse aí só aparece quando a luz cai. Deixe a isca pronta antes e já esteja no lugar.", 1.5),
    "dois": ("Dois pratos", "Quero ver se você sabe escolher a isca certa. Dois comedouros diferentes, dois bichos diferentes.", 1.4),
    "contagem": ("Contagem na mesa: {g}", "Hoje ninguém atira. Monte o comedouro, espere o bando e me diga quantos vieram.", 1.0),
}


def modelo_do_grupo(grupo):
    return next((k for k, gs in COMEDOURO_GRUPOS.items() if grupo in gs), None)


def contrato_comedouro(grupos, nome_grupo, nivel=0, cap=None, tipo=None):
    """Um contrato do Earl que se cumpre com um comedouro (None = nada na reserva que venha a um)."""
    serve = [g for g in grupos if modelo_do_grupo(g)]
    if not serve:
        return None
    nv = max(0, min(5, int(nivel or 0)))
    armas = ((cap or {}).get("grupos") or {})
    rifle = [g for g in serve if not armas or "rifle" in (armas.get(g) or {}).get("armas", [])]
    predadores = [g for g in serve if g in PREDADORES]
    modelos = {modelo_do_grupo(g) for g in serve}
    pode = [t for t in COMEDOURO_TIPOS if not (t == "longe" and not rifle) and not (t == "tarde" and not predadores)
            and not (t == "dois" and len(modelos) < 2)]
    t = tipo if tipo in pode else random.choice(pode)
    g = random.choice(rifle if t == "longe" else predadores if t == "tarde" else serve)
    nome, modelo = _g(nome_grupo(g)), modelo_do_grupo(g)
    um, varios = COMEDOURO_ALVO.get(g) or (nome, plural(nome, 2))
    titulo, fala, mult = COMEDOURO_TIPOS[t]
    perto = f"a até {COMEDOURO_M} m de um comedouro seu"
    onde = f"{perto} (tecla F3, modelo “{COMEDOURO_NOME[modelo]}”)"
    cond, meta = {"comedouro": COMEDOURO_M}, 1
    if t == "dois":
        g, meta = None, 2
        cond.update({"variedade": True, "comedouros_diferentes": True})
        desc = f"Abata e recolha 2 animais de espécies diferentes, cada um {perto} de modelo diferente (tecla F3)."
    elif t == "contagem":
        meta = random.choice([2, 3, 3]) if g not in PREDADORES else 1
        cond["marcar"] = True
        desc = f"Marque com o binóculo {meta} {varios if meta > 1 else um}{' diferentes' if meta > 1 else ''} {onde}. Não precisa atirar."
    else:
        if t == "espera" and g not in PREDADORES:
            meta = random.choice([1, 2, 2]) + (1 if nv >= 3 else 0)
        alvo = f"{meta} {varios if meta > 1 else um}"
        extra = ""
        if t == "longe":
            cond["dist_min"] = random.choice([120, 150] if nv < 3 else [150, 180, 200])
            extra = f", com você a {cond['dist_min']} m ou mais do animal"
        elif t == "limpo":
            cond.update({"um_tiro": True, "vital": True})
            extra = ", com um único tiro que acerte órgão vital (coração, pulmão, cérebro ou coluna)"
        elif t == "macho":
            cond["sexo"] = "macho"
            alvo += " macho (confirme no binóculo antes)"
        elif t == "fantasma":
            cond["nao_detectado"] = True
            extra = ", sem que ele perceba você"
        elif t == "tarde":
            cond["janela"] = [17, 22]
            extra = ", entre 17h e 22h (hora do jogo)"
        desc = f"Abata e recolha {alvo} {onde}{extra}."
    if t == "contagem":
        valor = 200 * meta + 350
    else:
        valor = (VALOR_GRUPO.get(g or "cervo", 350) * meta * mult + 250) * (1 + 0.1 * nv)      # 250: metade do preço do comedouro
    m = _base(titulo.format(g=nome), f"{random.choice(FALAS_ABRE)} {fala}", desc, meta, int(round(min(6000, valor) / 50) * 50))
    m.update({"tipo": "combo", "grupo": g, "cond": cond, "com_comedouro": modelo if t != "dois" else True})
    return m


def no_comedouro(m, evento):
    """O bicho do evento estava junto de um comedouro que serve para o contrato? Anota por que não (o app avisa)."""
    c = m["cond"]
    raio = c["comedouro"] + min(300, evento.get("correu_m") or 0)              # ferido corre: vale onde ele estava
    quer = modelo_do_grupo(evento.get("grupo"))
    usados = set(m.get("comedouros_usados") or []) if c.get("comedouros_diferentes") else set()
    todos = [x for x in evento.get("comedouros") or [] if isinstance(x, dict)]
    ok = [x for x in todos if x.get("modelo") == quer and (x.get("m") or 0) <= raio and quer not in usados]
    if ok:
        if c.get("comedouros_diferentes"):
            m.setdefault("comedouros_usados", []).append(quer)
        return True
    if evento.get("tipo") == "abate_confirmado":
        certos = [x["m"] for x in todos if x.get("modelo") == quer]
        m["sem_comedouro"] = {"id": evento.get("id"), "m": min(certos, default=None), "modelo": quer, "repetido": quer in usados}
    return False


def abate_limpo(grupo, nome_grupo, nivel=0):
    """Abate limpo: um tiro só, em órgão vital (coração, pulmão, cérebro ou coluna), o que o jogo mostra ao recolher."""
    nome = _g(nome_grupo(grupo)) if grupo else "animais"
    meta = 1 if nivel < 2 else 2
    m = _base(f"Abate limpo: {nome}"[:60],
              "Bicho sofrendo eu não aceito. Quero um tiro só, no lugar certo: coração, pulmão ou cabeça. "
              "Na ficha do animal, quando você recolher, o jogo mostra o que a bala pegou.",
              f"Abata {meta} {plural(nome, meta)} com um único tiro que acerte órgão vital (coração, pulmão, cérebro ou coluna).",
              meta, 700 + 250 * meta + 100 * nivel)
    m.update({"tipo": "combo", "grupo": grupo, "cond": {"um_tiro": True, "vital": True}})
    return m


def reconhecimento(grupo, nome_grupo, faltam, nivel=0):
    """Reconhecimento: achar zonas de necessidade ainda não descobertas de uma espécie (Guarda-florestal)."""
    nome = _g(nome_grupo(grupo))
    meta = max(1, min(faltam, 2 + (nivel >= 3)))
    m = _base(f"Reconhecimento: zonas de {nome}"[:60],
              f"Preciso saber por onde os {nome} andam. Tem área deles que ninguém mapeou ainda. Ande pela reserva, "
              f"ache onde comem, bebem ou descansam e me traga a localização.",
              f"Descubra {meta} {'zona' if meta == 1 else 'zonas'} de necessidade de {nome} que você ainda não tinha achado.",
              meta, 450 + 200 * meta + 80 * nivel)
    m.update({"tipo": "combo", "grupo": grupo, "cond": {"zonas": True}, "vendedor": "NPC.Vendor.Ranger"})
    return m


def corredor(nome_grupo, nivel=0):
    """Limpeza de corredor: abater predadores perto das zonas dos bandos de presa (Guarda-florestal)."""
    meta = 1 if nivel < 3 else 2
    m = _base("Limpeza de corredor",
              "Os predadores estão rondando os bandos perto das zonas onde eles comem e bebem. Tire alguns de lá "
              "antes que espantem tudo.",
              f"Abata {meta} {'predador' if meta == 1 else 'predadores'} (coiote, lobo, raposa, felino ou urso).",
              meta, 900 + 300 * meta + 100 * nivel)
    m.update({"tipo": "combo", "cond": {"predador": True}, "vendedor": "NPC.Vendor.Ranger"})
    return m


def campanha(grupo, nome_grupo, nivel=0):
    """Campanha de manejo em 3 etapas: censo → descarte → colheita. Paga tudo no fim."""
    nome = _g(nome_grupo(grupo))
    censo = 3 + (nivel >= 3)
    etapas = [
        {"cond": {"marcar": True}, "meta": censo,
         "descricao": f"Etapa 1 de 3 · censo: marque {censo} {plural(nome, censo)} diferentes no binóculo."},
        {"cond": {"genetica_max": 0.45}, "meta": 1,
         "descricao": f"Etapa 2 de 3 · descarte: abata 1 {nome} com potencial genético de 45% ou menos."},
        {"cond": {"sexo": "macho", "genetica": 0.6}, "meta": 1,
         "descricao": f"Etapa 3 de 3 · colheita: abata 1 {nome} macho com genética de 60% ou mais."},
    ]
    m = _base(f"Campanha de manejo: {nome}"[:60],
              f"Vamos fazer direito com os {nome}: primeiro contar, depois tirar o fraco, por fim colher o melhor. "
              f"Três etapas, pago tudo no final.", etapas[0]["descricao"], etapas[0]["meta"], 2600 + 400 * nivel)
    m.update({"tipo": "combo", "grupo": grupo, "cond": etapas[0]["cond"], "etapas": etapas, "etapa": 0,
              "vendedor": "NPC.Vendor.Ranger"})
    m["reputacao"] = 60 + 10 * nivel
    return m


def proxima_etapa(m):
    """Contrato em etapas: passa para a próxima (True) ou diz que acabou (False)."""
    et = m.get("etapas")
    if not et or m.get("etapa", 0) >= len(et) - 1:
        return False
    m["etapa"] = m.get("etapa", 0) + 1
    e = et[m["etapa"]]
    m.update({"cond": e["cond"], "meta": e["meta"], "descricao": e["descricao"], "progresso": 0,
              "contados": [], "etapa_desde": time.time()})
    return True


def descarte(grupo, nome_grupo, nivel=0):
    """Controle: abater animais de genética fraca de um grupo (no jogo isso melhora a população da reserva)."""
    nome = _g(nome_grupo(grupo)) if grupo else "animais"
    meta = 2 if nivel < 3 else 3
    teto = 0.45 if nivel < 3 else 0.40
    m = _base(random.choice(["Descarte de genética fraca", "Limpeza do bando", "Seleção no campo"]) + f": {nome}"[:60],
              f"O Guarda pediu ajuda com os {nome}. Tem bicho fraco demais segurando o bando. Confira no binóculo e "
              f"tire só os de potencial baixo. Deixe os bons crescerem.",
              f"Abata {meta} {plural(nome, meta)} com potencial genético de {int(teto * 100)}% ou menos (confira no binóculo).",
              meta, 500 + 150 * nivel)
    m.update({"tipo": "combo", "grupo": grupo, "cond": {"genetica_max": teto}, "vendedor": "NPC.Vendor.Ranger"})
    return m


def plano_abate(item, nome_grupo, nivel=0):
    """Contrato do Guarda-florestal tirado do plano de abate da semana (painel Manejo)."""
    if not item or item.get("restam", 0) <= 0 or item.get("perfil") in ("defeso", "nenhum"):
        return None
    nome = _g(nome_grupo(item["grupo"]))
    meta = min(item["restam"], 2)
    cond, extra = {}, ""
    if item.get("sexo"):
        cond["sexo"] = item["sexo"]
        extra += " " + ({"macho": "macho", "femea": "fêmea"}[item["sexo"]] if meta == 1 else {"macho": "machos", "femea": "fêmeas"}[item["sexo"]])
        extra += " (confirme no binóculo)"
    if item.get("genetica_max"):
        cond["genetica_max"] = item["genetica_max"]
        extra += f" com potencial genético de {int(item['genetica_max'] * 100)}% ou menos"
    m = _base(f"Plano de abate: {nome}"[:60],
              f"Fechei a conta do censo da semana. {item.get('texto', '')} Siga o plano que a reserva agradece.",
              f"Abata {meta} {plural(nome, meta)}{extra}.", meta, 650 + 300 * meta + 100 * nivel)
    m.update({"tipo": "combo", "grupo": item["grupo"], "cond": cond, "vendedor": "NPC.Vendor.Ranger", "plano": True})
    return m


def rodizio(zonas_cansadas, nivel=0):
    """Rodízio de área: abater longe das zonas que estão descansando (Guarda-florestal)."""
    if not zonas_cansadas:
        return None
    meta = 1 + (nivel >= 3)
    m = _base("Rodízio de área",
              "Você bateu demais naquela área e os bichos estão ressabiados. Deixa ela descansar e vai caçar em outro canto.",
              f"Abata {meta} {'animal' if meta == 1 else 'animais'} a mais de 500 m das zonas marcadas como cansadas no mapa.",
              meta, 700 + 250 * meta + 100 * nivel)
    m.update({"tipo": "combo", "cond": {"longe_cansada": True}, "vendedor": "NPC.Vendor.Ranger"})
    return m


def desafio_semanal(grupos, nome_grupo, nivel, dia):
    """Desafio da semana: vários abates de espécies diferentes em 7 dias do jogo. Paga bem."""
    if not grupos:
        return None
    esp = min(len(grupos), 3 + (nivel >= 3))
    meta = esp + 3
    m = _base("Desafio da semana",
              "Essa é das grandes. Tenho clientes de fora querendo variedade. Você tem uma semana inteira do jogo: "
              "traga carne e troféu de bichos diferentes. Cumpriu, eu pago dobrado.",
              f"Em até 7 dias do jogo: abata {meta} animais de pelo menos {esp} espécies diferentes.",
              meta, 4000 + 1000 * nivel)
    m.update({"tipo": "combo", "cond": {"semana": True, "especies_min": esp}, "desafio": True, "prazo_dia": dia + 7,
              "vendedor": "NPC.Vendor.Butcher"})
    m["reputacao"] = 100 + 20 * nivel
    return m


def censo_bando(sd, nivel=0):
    """Censo (Guarda-florestal): marcar no binóculo os animais de um bando pouco conhecido."""
    if not sd:
        return None
    meta = 3 + (nivel >= 3)
    nome = sd.get("especie_nome") or "animal"
    m = _base(f"Censo do bando de {nome.lower()}"[:60],
              "Preciso saber quem tem nesse bando antes de decidir quem sai. Vai lá, olha cada um no binóculo e me passa a ficha.",
              f"Marque no binóculo {meta} {plural(nome.lower(), meta)} diferentes na área do bando (círculo no mapa).",
              meta, 450 + 150 * meta + 80 * nivel)
    m.update({"tipo": "combo", "cond": {"marcar": True, "especie": sd["especie"],
                                        "area": {"x": sd["x"], "y": sd["y"], "z": 0, "raio_m": 400}},
              "vendedor": "NPC.Vendor.Ranger",
              "local": {"x": sd["x"], "y": sd["y"], "z": 0, "nome": f"Bando de {nome.lower()} (~400 m)", "raio_m": 400}})
    return m


def controle_predadores(sd_fraco, nivel=0):
    """Controle de predadores perto de um bando fraco (Guarda-florestal)."""
    if not sd_fraco:
        return None
    nome = (sd_fraco.get("especie_nome") or "bando").lower()
    m = _base("Controle de predadores",
              f"O bando de {nome} está fraco e os predadores estão rondando. Tire um predador de perto deles e dê um respiro pro bando.",
              f"Abata 1 predador (lobo, coiote, raposa, puma ou urso) a até 800 m do bando de {nome} (círculo no mapa).",
              1, 1200 + 200 * nivel)
    m.update({"tipo": "combo", "cond": {"predador": True, "perto_de": {"x": sd_fraco["x"], "y": sd_fraco["y"], "z": 0, "raio_m": 800}},
              "vendedor": "NPC.Vendor.Ranger",
              "local": {"x": sd_fraco["x"], "y": sd_fraco["y"], "z": 0, "nome": f"Bando de {nome} (~800 m)", "raio_m": 800}})
    return m


def contratos_censo(censo, nivel=0):
    """Contratos do Guarda-florestal tirados do censo da reserva (o save do jogo: todos os animais, não só os vistos).
    - excesso de machos numa espécie -> abater machos dela;
    - espécie com potencial médio baixo -> abater machos fracos dela;
    - muitos predadores para a caça -> abater o predador mais numeroso."""
    if not censo or not censo.get("especies"):
        return []
    saida = []
    linhas = [e for e in censo["especies"] if e.get("grupo") and e["total"] >= 8]
    for e in linhas:
        nome = (e.get("especie_nome") or "animal").lower()
        if e["grupo"] in AVES:
            continue
        if e.get("razao_sexo") and e["razao_sexo"] >= 0.9 and e["machos"] >= 8 and e["grupo"] not in PREDADORES:
            meta = 2 if nivel < 3 else 3
            x = _base(f"Controle de população: {nome}"[:60],
                      f"Fechei o censo da reserva: {nome} tem {e['machos']} machos para {e['femeas']} fêmeas. "
                      f"Macho demais briga e não deixa o bando crescer. Tire alguns pra mim.",
                      f"Abata {meta} machos de {nome} (confira no binóculo).",
                      meta, 700 + 250 * meta + 100 * nivel)
            x.update({"tipo": "combo", "grupo": e["grupo"], "cond": {"sexo": "macho", "especie": e["especie"]},
                      "vendedor": "NPC.Vendor.Ranger", "censo": True})
            saida.append(x)
        if e.get("pot_medio") is not None and e["pot_medio"] < 0.42 and e["machos"] >= 6 and e["grupo"] not in PREDADORES:
            teto = 0.40
            x = _base(f"Melhorar a genética: {nome}"[:60],
                      f"O censo mostrou que o potencial médio de {nome} está em {int(e['pot_medio'] * 100)}%. "
                      f"Tire os machos fracos e deixe os bons cobrirem as fêmeas.",
                      f"Abata 2 machos de {nome} com potencial de {int(teto * 100)}% ou menos (confira no binóculo).",
                      2, 1100 + 150 * nivel)
            x.update({"tipo": "combo", "grupo": e["grupo"], "cond": {"sexo": "macho", "especie": e["especie"], "genetica_max": teto},
                      "vendedor": "NPC.Vendor.Ranger", "censo": True})
            saida.append(x)
    # procurado: o pior macho de um bando (o binóculo mostra PROCURADO quando você marca ele)
    for a in (censo.get("procurados") or [])[:1]:
        e = next((x for x in censo["especies"] if x["especie"] == a["especie"]), None)
        if not e or not e.get("grupo") or e["grupo"] in AVES:
            continue
        nome = (a.get("especie_nome") or "animal").lower()
        x = _base(f"Procurado: {nome} do bando {a['bando']}"[:60],
                  f"Tem um macho de {nome} de potencial {int(a['pot'] * 100)}% segurando o bando {a['bando']}. "
                  f"Quando achar, o binóculo vai mostrar PROCURADO. É esse que eu quero.",
                  f"Abata o macho de {nome} marcado como PROCURADO no binóculo (potencial {int(a['pot'] * 100)}%).", 1, 1400 + 200 * nivel)
        x.update({"tipo": "combo", "grupo": e["grupo"], "cond": {"alvo_id": a["id"], "especie": a["especie"]},
                  "vendedor": "NPC.Vendor.Ranger", "censo": True})
        saida.append(x)
    # lendário vivo na reserva: contrato especial (some quando ele morrer)
    for a in (censo.get("lendarios_vivos") or [])[:2]:
        e = next((x for x in censo["especies"] if x["especie"] == a["especie"]), None)
        if not e or not e.get("grupo"):
            continue
        nome = (a.get("especie_nome") or "animal").lower()
        # 07/12 (usuário): lendário = troféu ACIMA DE OURO (não a pelagem rara)
        x = _base(f"Caça ao lendário: {nome}"[:60],
                  f"O censo achou um {nome} lendário vivo nesta reserva: troféu acima de ouro (cerca de {a.get('pontos_est')} pts). "
                  f"Bicho assim aparece uma vez na vida. Traga ele.",
                  f"Abata um {nome} com troféu acima de ouro.", 1, 3500 + 300 * nivel)
        x.update({"tipo": "combo", "grupo": e["grupo"], "cond": {"especie": a["especie"], "lendario": True, "medalha_min": 4},
                  "vendedor": "NPC.Vendor.Ranger", "censo": True})
        saida.append(x)
    # espécies em queda: deixe crescer (sem abater por 3 dias) e recuperação (tirar predadores)
    queda = [a for a in (censo.get("alertas") or []) if a.get("tipo") == "queda"]
    fracas = [e for e in censo["especies"] if e.get("grupo") and e.get("pot_medio") is not None and e["pot_medio"] < 0.40
              and e["grupo"] not in PREDADORES and e["grupo"] not in AVES and e["total"] >= 8]
    alvos_cresca = [(next((e for e in censo["especies"] if e["especie"] == a["especie"]), None), a["texto"]) for a in queda]
    alvos_cresca += [(e, f"o potencial médio está em {int(e['pot_medio'] * 100)}%") for e in fracas[:1]]
    for e, porque in alvos_cresca[:2]:
        if not e or not e.get("grupo"):
            continue
        nome = (e.get("especie_nome") or "animal").lower()
        dias = 3
        x = _base(f"Deixe crescer: {nome}"[:60],
                  f"Pelo censo, {porque}. Dê um tempo para os bandos de {nome} se recuperarem.",
                  f"Passe {dias} dias do jogo sem abater {nome} (abater um zera a contagem).", dias, 600 + 250 * dias + 100 * nivel)
        x.update({"tipo": "combo", "grupo": e["grupo"], "cond": {"sem_abate": e["especie"]},
                  "vendedor": "NPC.Vendor.Ranger", "censo": True})
        saida.append(x)
    pred_ = [e for e in censo["especies"] if e.get("grupo") in PREDADORES]
    if queda and pred_:
        p = max(pred_, key=lambda e: e["total"])
        nome_q = queda[0].get("especie_nome", "").lower()
        nome = (p.get("especie_nome") or "predador").lower()
        x = _base(f"Recuperação: {nome_q}"[:60],
                  f"{queda[0]['texto']}. Os predadores estão pesando. Comece pelos de {nome}.",
                  f"Abata 2 exemplares de {nome}.", 2, 1200 + 150 * nivel)
        x.update({"tipo": "combo", "grupo": p["grupo"], "cond": {"especie": p["especie"]},
                  "vendedor": "NPC.Vendor.Ranger", "censo": True})
        saida.append(x)
    pred = [e for e in censo["especies"] if e.get("grupo") in PREDADORES]
    caca = sum(e["total"] for e in censo["especies"] if e.get("grupo") not in PREDADORES and e.get("grupo") not in AVES)
    npred = sum(e["total"] for e in pred)
    if pred and caca and npred / caca >= 0.12:
        e = max(pred, key=lambda e: e["total"])
        nome = (e.get("especie_nome") or "predador").lower()
        meta = 2
        x = _base(f"Pressão de predadores: {nome}"[:60],
                  f"Pelo censo, são {npred} predadores para {caca} animais de caça, e {e['total']} deles são de {nome}. "
                  f"Está pesado pros bandos. Diminua essa pressão.",
                  f"Abata {meta} exemplares de {nome}.", meta, 1000 + 300 * meta + 150 * nivel)
        x.update({"tipo": "combo", "grupo": e["grupo"], "cond": {"especie": e["especie"]},
                  "vendedor": "NPC.Vendor.Ranger", "censo": True})
        saida.append(x)
    return saida


# ------------------------------------------------------------------ contratos do Earl no estilo dos agentes (01/12)
# Estudo dos 181 contratos do jogo (tools/dados/contratos_jogo_export.json, doc contratos-agentes-hs3.md):
# cada agente tem um tema e 3 dificuldades. O Earl copia o tema, e a dificuldade segue o SEU nível com aquele
# agente na reserva (0-1 fácil, 2-3 médio, 4-5 difícil). Paga mais que o jogo e, como o jogo, cobra uma taxa para aceitar.
DIFICULDADE = {  # nome, condições, taxa para aceitar, pagamento base, reputação
    "facil": ("Fácil", 1, 25, 420, 15),
    "medio": ("Médio", 2, 120, 950, 35),
    "dificil": ("Difícil", 3, 380, 1750, 70),
}
# peso que o jogo pede nos contratos de carne (kg); o app usa como "peso mínimo" do grupo
PESO_REF = {"alce": 290, "urso": 110, "cervo": 70, "carneiro": 82, "porco": 100, "antilope": 200, "peru": 7, "coelho": 0.95,
            "roedor": 0.5, "pato": 1.2, "ganso": 4.5, "bisao": 700, "lobo": 45, "felino": 12, "coiote": 14, "antilocapra": 50,
            "raposa": 6, "faisao": 1.1, "codorna": 0.2, "pomba": 0.12}
ESTILOS = {
    "acougueiro": {"tag": "NPC.Vendor.Butcher", "nome": "o açougueiro",
                   "conds": ["peso", "medalha", "torre", "um_tiro", "quantidade"],
                   "titulos": ["Carne de primeira", "Peça para o balcão", "Encomenda do açougue", "Mesa do domingo", "Corte nobre"],
                   "fala": "O açougueiro da vila me pediu carne boa, e ele é exigente."},
    "guarda": {"tag": "NPC.Vendor.Ranger", "nome": "o guarda-florestal",
               "conds": ["jovem", "maduro", "genetica_max", "atrair", "zona", "femea"],
               "titulos": ["Manejo do guarda", "Equilíbrio da reserva", "Ordem do guarda", "Controle da população", "Seleção de campo"],
               "fala": "O guarda quer ajuda com o manejo da reserva: é o bicho certo, no lugar certo."},
    "atirador": {"tag": "NPC.Vendor.SportsShooter", "nome": "o atirador esportivo",
                 "conds": ["dist", "orgao", "movendo", "sem_luneta", "um_tiro", "deitado", "de_cima"],
                 "titulos": ["Desafio do atirador", "Tiro de campeonato", "Prova de pontaria", "Mão de ferro", "Aposta do clube de tiro"],
                 "fala": "O pessoal do clube de tiro apostou que você não faz essa."},
}
DESC_AGENTE = {
    "torre": "atirando de uma torre de caça", "um_tiro": "com um único tiro", "atrair": "atraído por chamador ou isca",
    "sem_luneta": "com rifle de mira aberta (sem luneta)", "movendo": "com o animal em movimento",
    "deitado": "atirando deitado", "de_cima": "atirando de pelo menos 8 m acima do animal",
    "jovem": "jovem (filhote ou jovem)", "maduro": "maduro (adulto maduro ou veterano)", "femea": "fêmea (confirme no binóculo)",
}
ZONA_PT = {"Eating": "numa área de alimentação", "Drinking": "numa área de bebida", "Sleeping": "numa área de descanso"}
ORGAO_PT = {"Animals.Organs.Lungs": "no pulmão", "Animals.Organs.Heart": "no coração", "Animals.Organs.Brain": "no cérebro"}


def dificuldade_do_nivel(nv):
    return "facil" if nv <= 1 else "medio" if nv <= 3 else "dificil"


def limitar_sem_luneta(m):
    """30/12 18h36 (dono: "com luneta a mais de 200 m; deixe as sem luneta para animais maiores"): a missão de mira aberta já oferecida ou
    aceita para felino, coiote ou raposa vira tiro de 200 m com luneta, sem perder o que já foi feito. Caça miúda fica: é de espingarda."""
    c, g = m.get("cond") or {}, m.get("grupo")
    if not c.get("sem_luneta") or g in MEDIOS_GRANDES or g in PEQUENOS:
        return False
    del c["sem_luneta"]
    d = str(m.get("descricao") or "")
    for t in (", " + DESC_AGENTE["sem_luneta"], " com rifle ou espingarda sem luneta (mira aberta)"):
        d = d.replace(t, "")
    if c.get("dist_min"):
        d = d.replace(f", a {c['dist_min']} m ou mais", "")
    c["dist_min"] = m["dist_min"] = max(200, c.get("dist_min") or 0)
    m["descricao"] = d.rstrip(". ") + f", a {c['dist_min']} m ou mais (pode usar luneta)."
    if m.get("especial") == "mira":
        m.update(titulo="Tiro longo", fala="Bicho desse tamanho pede luneta e mão firme. Quero ver você acertar de longe.")
    return True


def estilo_agente(grupos, nome_grupo, cap, estilo=None):
    """Um contrato do Earl no estilo de um agente do jogo, na dificuldade do seu nível com ele."""
    niveis = cap.get("agentes_nivel") or {}
    if not grupos:
        return None
    estilo = estilo or random.choice(list(ESTILOS))
    e = ESTILOS[estilo]
    nv = max(0, min(5, int(niveis.get(e["tag"], cap.get("nivel") or 0))))
    dif = dificuldade_do_nivel(nv)
    rot, n_cond, taxa, base, rep = DIFICULDADE[dif]
    # difícil: bicho grande; fácil: qualquer grupo que você consegue caçar
    pesados = [g for g in grupos if VALOR_GRUPO.get(g, 0) >= 650]
    grupo = random.choice(pesados if dif == "dificil" and pesados else grupos)
    nome = _g(nome_grupo(grupo))
    pequeno = grupo in PEQUENOS
    cond, partes = {}, []
    opcoes = list(e["conds"])
    random.shuffle(opcoes)
    meta = 1
    for o in opcoes:
        if len(partes) >= n_cond:
            break
        if o == "peso":
            ref = PESO_REF.get(grupo)
            if not ref:
                continue
            kg = ref * {"facil": 0.8, "medio": 1.0, "dificil": 1.15}[dif]
            kg = round(kg, 2) if ref < 3 else int(round(kg))
            cond["peso_min"] = kg
            partes.append(f"com {str(kg).replace('.', ',')} kg ou mais")
        elif o == "medalha":
            if dif == "facil":
                continue
            cond["medalha_min"] = 3 if dif == "dificil" else 2
            partes.append("com medalha de " + ("ouro" if cond["medalha_min"] == 3 else "prata") + " ou melhor")
        elif o == "quantidade":
            meta = {"facil": 2, "medio": 3, "dificil": 4}[dif] + (2 if pequeno else 0)
        elif o == "torre":
            if grupo in AVES:
                continue
            cond["torre"] = True
            partes.append(DESC_AGENTE["torre"])
        elif o in ("um_tiro", "atrair", "sem_luneta", "movendo", "deitado", "de_cima"):
            if o == "sem_luneta" and (grupo not in MEDIOS_GRANDES or "rifle" not in (cap["grupos"].get(grupo) or {}).get("armas", [])):
                continue
            if o == "atrair" and not (cap["grupos"].get(grupo) or {}).get("atrair"):
                continue
            if o == "de_cima" and grupo in AVES:
                continue
            cond[{"movendo": "em_movimento"}.get(o, o)] = True
            partes.append(DESC_AGENTE[o])
        elif o in ("jovem", "maduro"):
            if grupo in AVES or "idade" in cond:
                continue
            cond["idade"] = o
            partes.append(DESC_AGENTE[o])
        elif o == "femea":
            if grupo in AVES or cond.get("sexo"):
                continue
            cond["sexo"] = "femea"
            partes.append(DESC_AGENTE["femea"])
        elif o == "genetica_max":
            cond["genetica_max"] = 0.45 if dif != "dificil" else 0.40
            partes.append(f"de genética fraca (até {int(cond['genetica_max'] * 100)}%)")
        elif o == "zona":
            z = random.choice(list(ZONA_PT))
            cond["zona_tipo"] = z
            partes.append(ZONA_PT[z])
        elif o == "dist":
            if pequeno or grupo in AVES:
                cond["dist_min"] = {"facil": 40, "medio": 60, "dificil": 80}[dif]
            else:
                # 30/12 18h36: felino, coiote e raposa são alvos pequenos: de 200 a 250 m
                cond["dist_min"] = ({"facil": 150, "medio": 250, "dificil": 350} if grupo in MEDIOS_GRANDES else {"facil": 200, "medio": 220, "dificil": 250})[dif]
            partes.append(f"a {cond['dist_min']} m ou mais")
        elif o == "orgao":
            if grupo in AVES or pequeno:
                continue
            org = {"facil": "Animals.Organs.Lungs", "medio": random.choice(["Animals.Organs.Lungs", "Animals.Organs.Heart"]),
                   "dificil": random.choice(["Animals.Organs.Heart", "Animals.Organs.Brain"])}[dif]
            cond["orgao"] = org
            partes.append("com o tiro " + ORGAO_PT[org])
    if not partes and meta == 1:
        return None
    if meta == 1 and dif != "facil" and random.random() < 0.4:
        meta = 2
    alvo = f"{meta} {plural(nome, meta)}" if meta > 1 else f"1 {nome}"
    descricao = f"Abata e recolha {alvo}" + (", " + ", ".join(partes) if partes else "") + "."
    valor = base * (VALOR_GRUPO.get(grupo, 350) / 450) ** 0.5 * (1 + 0.35 * (meta - 1)) * (1 + 0.08 * nv)
    valor = int(round(max(250, min(9000, valor)) / 50) * 50)
    titulo = random.choice(e["titulos"])
    fala = f"{random.choice(FALAS_ABRE)} {e['fala']} {random.choice(FALAS_FECHA)}".strip()
    m = _base(titulo, fala, descricao, meta, valor)
    m.update({"tipo": "combo", "grupo": grupo, "cond": cond, "vendedor": e["tag"], "estilo": estilo,
              "dificuldade": rot, "nivel_agente": nv, "taxa": taxa, "reputacao": rep + 3 * nv})
    if "dist_min" in cond:
        m["dist_min"] = cond["dist_min"]
    return m


def conta_agente(c, evento):
    """Condições novas dos contratos no estilo dos agentes. True = passou em todas."""
    if "peso_min" in c and (evento.get("peso_kg") or 0) < c["peso_min"]:
        return False
    if "medalha_min" in c and (evento.get("medalha_nivel") or 0) < c["medalha_min"]:
        return False
    if c.get("idade"):
        f = evento.get("faixa_idade")
        if not isinstance(f, int) or (c["idade"] == "jovem" and f > 1) or (c["idade"] == "maduro" and f < 4):
            return False
    if c.get("orgao") and c["orgao"] not in (evento.get("orgaos") or []):
        return False
    if c.get("deitado") and evento.get("postura") != 2:
        return False
    if c.get("de_cima") and (evento.get("de_cima_m") or 0) < 8:
        return False
    if c.get("zona_tipo") and evento.get("zona_tipo") != c["zona_tipo"]:
        return False
    return True


# ------------------------------------------------------------------ 02/12: missão de tocaia do Earl
# 02/12 (usuário: "aumente o raio da tocaia pra eu poder me posicionar melhor"): círculo do ponto sugerido
RAIO_TOCAIA_M = 100
# 02/12 21h48 (usuário): missão urgente do veterano só com potencial de 85% para cima (antes 75%, lendário ou top 3)
VETERANO_MIN = 0.85

TITULOS_TOCAIA = {
    "trofeu": ["Espreita do veterano", "O velho da zona", "Troféu de espreita", "Paciência paga", "O rei da encosta"],
    "descarte": ["Espreita de manejo", "Limpando o bando", "Seleção do bando", "Serviço de guarda-caça"],
    "predador": ["Espreita no predador", "Caçador caçado", "Protegendo o rebanho", "Vigia da zona"],
}


def tocaia_earl(tipo, info, animal, pl, nome_esp, grupo, faixa, classe_nome, dia):
    """Missão de tocaia montada a partir de um alvo lido no jogo (censo do save + animal ao vivo) e do plano da
    tocaia. Vale só aquele animal (id), abatido de qualquer lugar: o ponto da tocaia é sugestão (02/12)."""
    pot = int(round((info.get("potencial") or 0) * 100))
    sexo = "macho" if info.get("sexo") == 0 else "fêmea"
    idade = (classe_nome or faixa or "").lower()
    z = pl["zona"]
    zona_txt = f"zona de {(z.get('tipo_nome') or '').lower()}"
    vis = (pl["espera"].get("visao") or {}).get("texto", "")
    base = VALOR_GRUPO.get(grupo, 350)
    if tipo == "trofeu":
        cred = base * (2.2 + (info.get("potencial") or 0) * 2 + (0.8 if info.get("lendario") else 0))
        fala = (f"Tem um {nome_esp.lower()} {sexo} {idade}, potencial {pot}%, rondando a {zona_txt} aqui perto. "
                "Já passou da idade de cruzar: é troféu honesto. Fique no ponto que eu marquei, vento no rosto, e espere ele.")
        desc = f"Abata o {nome_esp.lower()} {sexo} {idade} (potencial {pot}%). O ponto da espreita é a sugestão do Earl."
    elif tipo == "descarte":
        cred = base * 1.6
        fala = (f"No bando da {zona_txt} tem um {nome_esp.lower()} {sexo} {idade} de genética fraca (potencial {pot}%). "
                "O pior macho do bando sai, os bons ficam. Espreita marcada, é só esperar.")
        desc = f"Abata o {nome_esp.lower()} {sexo} de potencial {pot}% (o pior do bando). O ponto da espreita é a sugestão do Earl."
    else:
        cred = base * 1.8
        fala = (f"Um {nome_esp.lower()} {sexo} anda pela {zona_txt} e está comendo o lucro da cooperativa. "
                "Fique de espreita no ponto marcado e resolva isso.")
        desc = f"Abata o {nome_esp.lower()} {sexo} {idade}. O ponto da espreita é a sugestão do Earl."
    m = _base(random.choice(TITULOS_TOCAIA[tipo]), fala, desc, 1, round(cred / 10) * 10)
    # 02/12 (usuário): o ponto da tocaia é SUGESTÃO, não obrigação. Vale abater o animal de qualquer lugar.
    m.update({"tipo": "combo", "cond": {"alvo_id": animal["id"]}, "tocaia_earl": tipo, "prazo_min": 45,
              "vendedor": "NPC.Vendor.SportsShooter" if tipo == "trofeu" else "NPC.Vendor.Ranger",
              "tocaia": {"especie": animal["especie"], "zona": {"x": z["x"], "y": z["y"]}},
              "alvo": {"id": animal["id"], "especie": animal["especie"], "sexo": sexo, "idade": idade, "potencial": pot,
                       "chifre": info.get("chifre"), "lendario": bool(info.get("lendario"))},
              "local": {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da espreita", "raio_m": RAIO_TOCAIA_M}})
    m["aviso"] = (f"O Earl tem um serviço de espreita: {nome_esp.lower()} {sexo} {idade}"
                  + (f", potencial {pot}%" if tipo != "predador" else "") + f", na {zona_txt}. Ponto com visão {vis}. "
                  "Veja nos contratos.")
    return m


def veterano_urgente(info, nome_esp, grupo, onde, pl, dia, preco_taxidermia=None, pontos_est=None):
    """02/12 (usuário): troféu que virou veterano pode morrer de velhice a qualquer hora. Missão URGENTE do Earl:
    abater aquele animal (id) e empalhar. `onde` diz de onde vem a posição (visto agora / última vez / bando)."""
    pot = int(round((info.get("potencial") or 0) * 100))
    sexo = "macho" if info.get("sexo") == 0 else "fêmea"
    lend = " de pelagem rara" if info.get("lendario") else ""        # 07/12: lendário = troféu acima de ouro
    base = VALOR_GRUPO.get(grupo, 350)
    cred = base * (3.0 + (info.get("potencial") or 0) * 3 + (1.0 if info.get("lendario") else 0))
    if preco_taxidermia:
        cred += preco_taxidermia                 # o Earl paga a taxidermia
    if pl:
        z = pl["zona"]
        lugar = ("onde ele está agora, fora das zonas (o app segue ele)" if z.get("vivo")
                 else f"zona de {(z.get('tipo_nome') or '').lower()}, onde ele está agora")
    else:
        lugar = None
    # 09/12 (usuário): só sai com troféu estimado acima de ouro; a fala diz isso
    trof = f", troféu estimado em ~{round(pontos_est)} pontos (acima de ouro)," if isinstance(pontos_est, (int, float)) else ""
    fala = (f"Urgente: aquele {nome_esp.lower()} {sexo}{lend} de potencial {pot}%{trof} ficou veterano. Mais uns dias e ele morre de "
            "velhice no mato, e um troféu desses não pode virar comida de urubu. Vá atrás dele, abata e, na tela do abate, escolha Taxidermia em vez de vender. "
            + (f"Marquei uma espreita na {lugar}." if lugar else
               (f"Ele foi visto {onde}, mas ainda não dá para saber para qual zona vai: quando o jogo mostrar ele andando para uma, eu marco a espreita lá."
                if onde else "Ninguém sabe por onde ele anda: quando ele aparecer perto de você e andar para uma zona, eu marco a espreita.")))
    m = _base(f"URGENTE: o veterano de {pot}%", fala,
              f"Abata o {nome_esp.lower()} {sexo} veterano de potencial {pot}% e escolha Taxidermia na tela do abate (não venda). O ponto da espreita é sugestão.",
              2, round(cred / 10) * 10)
    m.update({"tipo": "combo", "cond": {"alvo_id": info["id"], "taxidermia": True}, "tocaia_earl": "veterano", "urgente": True,
              "prazo_dia": dia + 3, "vendedor": "NPC.Vendor.SportsShooter",
              "alvo": {"id": info["id"], "especie": info["especie"], "sexo": sexo, "idade": "veterano", "potencial": pot,
                       "chifre": info.get("chifre"), "lendario": bool(info.get("lendario")),
                       "pontos_est": round(pontos_est) if isinstance(pontos_est, (int, float)) else None}})
    if pl:
        m["tocaia"] = {"especie": info["especie"], "zona": {"x": pl["zona"]["x"], "y": pl["zona"]["y"]}}
        m["local"] = {"x": pl["espera"]["x"], "y": pl["espera"]["y"], "z": 0, "nome": "Ponto sugerido da espreita", "raio_m": RAIO_TOCAIA_M}
    m["aviso"] = (f"Missão urgente do Earl: o {nome_esp.lower()} {sexo} de potencial {pot}%{trof} ficou veterano e pode morrer de velhice. "
                  "Abata e escolha Taxidermia na tela do abate. Veja nos contratos.")
    return m




# ------------------------------------------------------------------ 14/12: contratos do Earl só de caça pequena
# (lista da caça pequena, item 7). Usam as colônias e lagoas da aba "Caça pequena" (cacapequena.py): o abate traz
# "colonia", "lagoa", "lagoa_nova" e "visitas" (quantas vezes você já tinha encontrado aquele bicho).
FALAS_PEQUENO = {
    "colonias": ["Os fazendeiros reclamam dos buracos no pasto. Não quero acabar com uma colônia só: tira um de cada.",
                 "Quero saber como estão as colônias. Um de cada uma, pra eu ver o tamanho e a saúde deles."],
    "lagoa_nova": ["Tem lagoa nessa reserva que você nunca trabalhou. Vai numa nova e me traz pato de lá.",
                   "Pato de lagoa diferente tem gosto diferente, juro. Escolhe uma onde você ainda não caçou."],
    "conhecido": ["Aquele bicho que você já viu e sempre escapa... hoje é o dia dele.",
                  "Bicho pequeno também tem manha. Pega um que você já conhece de outras vezes."],
    "manha": ["De manhã cedo o bicho pequeno está todo fora. Aproveita e enche a bolsa antes das dez.",
              "A cozinha do clube quer caça pequena fresca pro almoço. Tudo na mesma manhã."],
    "ronda": ["Quero um relatório das colônias. Passa por elas e me diz como estão.",
              "O guarda pediu uma ronda pelas tocas. Vai lá dar uma olhada."],
}
TITULOS_PEQUENO = {
    "colonias": ["Uma de cada colônia", "Ronda das tocas", "Controle de colônias"],
    "lagoa_nova": ["Lagoa nova", "Água desconhecida", "Pato de outra lagoa"],
    "conhecido": ["Velho conhecido", "Esse eu já vi", "O que sempre escapa"],
    "manha": ["Bolsa da manhã", "Caça pequena ao amanhecer", "Almoço do clube"],
    "ronda": ["Inspeção das tocas", "Relatório das colônias", "Volta pelas colônias"],
}


def _chegou(pos, loc, dentro):
    """Chegou ao lugar da visita? Lugar "plano" (colônia: o app não sabe a altura do chão ali) mede só no mapa."""
    if loc.get("plano"):
        if not pos:
            return False
        return math.hypot(pos["x"] - loc["x"], pos["y"] - loc["y"]) / 100.0 <= loc.get("raio_m", 60)
    return dentro(pos, loc)


def contrato_pequeno(colonias, lagoas, grupos, nome_grupo, nivel=0, tipo=None):
    """Um contrato do Earl só de caça pequena, ou None se não dá para montar nenhum com o que o app conhece."""
    nv = max(0, min(5, int(nivel or 0)))
    peq = [g for g in grupos if g in PEQUENOS]
    col_por = {}
    for c in colonias or []:
        g = (c.get("grupo_ic") or "")
        if g in grupos and c.get("tipo") == "toca":
            col_por.setdefault(g, []).append(c)
    opcoes = []
    if any(len(v) >= 2 for v in col_por.values()):
        opcoes.append("colonias")
    if "pato" in grupos and len(lagoas or []) >= 2:
        opcoes.append("lagoa_nova")
    if peq:
        opcoes += ["conhecido", "manha"]
    if len(colonias or []) >= 2:
        opcoes.append("ronda")
    if tipo:
        opcoes = [o for o in opcoes if o == tipo]
    if not opcoes:
        return None
    t = random.choice(opcoes)
    fala = " ".join([random.choice(FALAS_ABRE), random.choice(FALAS_PEQUENO[t]), random.choice(FALAS_FECHA)])
    titulo = random.choice(TITULOS_PEQUENO[t])
    if t == "colonias":
        g = random.choice([g for g, v in col_por.items() if len(v) >= 2])
        meta = min(len(col_por[g]), random.choice([2, 2, 3]) + (1 if nv >= 3 else 0))
        nome = _g(nome_grupo(g))
        m = _base(titulo, fala, f"Abata e recolha {meta} {plural(nome, meta)} de colônias diferentes (um por colônia; veja a aba Caça pequena).",
                  meta, VALOR_GRUPO.get(g, 200) * meta * 1.4)
        m.update({"tipo": "combo", "grupo": g, "cond": {"colonias_diferentes": True}})
    elif t == "lagoa_nova":
        meta = random.choice([1, 2, 2]) + (1 if nv >= 3 else 0)
        m = _base(titulo, fala, f"Abata e recolha {meta} {plural('pato', meta)} numa lagoa onde você ainda não abateu nenhum (aba Caça pequena › Lagoas).",
                  meta, VALOR_GRUPO["pato"] * meta * 1.5)
        m.update({"tipo": "combo", "grupo": "pato", "cond": {"lagoa_nova": True}})
    elif t == "conhecido":
        m = _base(titulo, fala, "Abata e recolha 1 bicho pequeno que você já encontrou antes (a ficha dele no mapa diz \"já visto\").",
                  1, 600 + 100 * nv)
        m.update({"tipo": "combo", "grupo": None, "cond": {"pequeno": True, "conhecido": True}})
    elif t == "manha":
        meta = random.choice([3, 3, 4, 5]) + (1 if nv >= 3 else 0)
        m = _base(titulo, fala, f"Abata e recolha {meta} bichos pequenos (aves, coelhos, lebres ou cães-da-pradaria) na mesma manhã do jogo, entre 5h e 10h.",
                  meta, 170 * meta * 1.5)
        m.update({"tipo": "combo", "grupo": None, "cond": {"pequeno": True, "janela": [5, 10], "mesmo_dia": True}})
    else:
        # uma colônia qualquer e as vizinhas mais perto dela (a reserva tem quilômetros: sorteio solto dava uma em cada canto)
        n = min(len(colonias), random.choice([2, 3, 3]))
        base = random.choice(colonias)
        locais = sorted(colonias, key=lambda c: math.hypot(c["x"] - base["x"], c["y"] - base["y"]))[:n]

        def nome(c):
            return f"colônia de {_g(c.get('especie_nome') or 'caça pequena')}" + (f" perto de {c['lugar']}" if c.get("lugar") else f" (grupo {c.get('grupo')})")
        m = _base(titulo, fala, f"Passe por estes {n} lugares: {', '.join(nome(c) for c in locais)}.", n, 350 * n + 150)
        # "plano": a visita vale chegando a 100 m no mapa (sem altura: o app não conhece o chão de cada colônia)
        m.update({"tipo": "combo", "cond": {"visitar": True},
                  "locais": [{"x": c["x"], "y": c["y"], "z": 0, "nome": nome(c), "hash": c["chave"], "plano": True, "raio_m": 100}
                             for c in locais]})
        m["local"] = m["locais"][0]
    m["creditos"] = int(round(m["creditos"] / 50) * 50)
    m["caca_pequena"] = True
    return m
