"""Dicas para iniciantes (15/12/2026, pedido do usuário: "como a gente melhora as dicas do Earl? Se não tiver como,
vamos colocar no lugar DICAS PARA INICIANTES: armas iniciais, espécies, como dar o tiro, como usar os cães").

A conversa com o Earl era só por palavras-chave, com frases prontas (sem IA), e não podia contar onde estão os bichos
(regra de imersão de 03/12). Por isso virou um guia fixo, com o que o próprio jogo explica no Diário de campo
(dano, sentidos, licença, calibre, cães) e a nota da caçada medida nos abates. Duas partes usam os dados do jogo:
as armas que você tem (e o que cada uma pode caçar na reserva) e a próxima arma que mais abre espécies novas.
"""
import extras
from especies import nome_especie

RESERVAS = {"Texas_a": "Texas", "Colorado_BlockOut": "Colorado"}
PERIGOSOS = ("Bear", "Puma", "Cougar", "Wolf")       # atacam quem chega perto (Diário: "Ataques de animais")
AVE_OU_PEQUENO = ("Waterfowl", "UplandGame", "UplandBirds", "Birds", "Bird", "SmallGame")
NOME_MUNICAO = {"Bullet": "", "Shell": "", "Arrow": "flecha ", "Bolt": "virote "}

# O que cada tipo de cão faz (páginas "Cães" do Diário de campo do jogo)
CAES = {
    "Retriever": ("Labrador", "Busca a ave ou o bicho pequeno que caiu no mato fechado ou na água e traz até você. "
                              "Não caça por você: trabalha depois do tiro."),
    "BloodHound": ("Sabujo da Baviera", "Segue o sangue de um bicho ferido que fugiu. Leve o cão até uma mancha de "
                                        "sangue; se o bicho ainda estiver vivo, o tiro final é seu."),
    "Bayer": ("Coonhound e Foxhound", "Acuam bicho grande arisco e predador: cercam latindo e seguram o animal. "
                                      "O acuamento é pensado para 3 cães; você corre até lá e faz o tiro."),
    "Beagler": ("Beagle", "Tira coelho e lebre da toca ou do mato e corre atrás. Siga pelos latidos."),
    "Pointer": ("Braco", "Acha a ave escondida no chão e trava apontando para a moita. Fique pronto, mas às vezes "
                         "ele aponta a moita errada."),
}


def _reserva(c):
    n = c.nivel() if c.em_reserva() else None
    if n in RESERVAS:
        return n
    up = (c.dados.get("ultima_pos") or {})
    vistas = [(v.get("ts") or 0, k) for k, v in up.items() if k in RESERVAS and isinstance(v, dict)]
    return max(vistas)[1] if vistas else None


def _especies_da_reserva(dados, nivel):
    out = []
    for a in dados.get("animais") or []:
        if any(str(m).split("/")[-1] == nivel for m in a.get("mapas") or []):
            out.append(a)
    return out


def _linha(calibres, tag):
    return next((c for c in calibres if c.get("animal") == tag), None) or \
        next((c for c in calibres if extras._casa_tag(c.get("animal"), tag)), None)


def _municoes(arma, linha):
    """Munições da arma que valem para a espécie (nomes curtos: .243 Win, chumbo grosso cal. 12, flecha 450 gr)."""
    out = []
    for t in linha.get("compativeis") or []:
        if not extras.carga_serve(linha, t):
            continue
        for cal in extras.calibres_item(arma):
            if t == cal or t.startswith(cal + ".") or cal.startswith(t + "."):
                out.append(t)
                break
    return out


def _nomes_carga(dados):
    """{tag da carga: nome da munição no jogo} (ex.: Inventory.Ammo.Bullet.243.Win -> .243 Win)."""
    out = {}
    for i in dados.get("itens") or []:
        if (i.get("tipo") or "").endswith("Attachments.Ammo") and not i.get("desativado"):
            cal = extras.calibres_item(i)
            if cal and i.get("nome"):
                out.setdefault(cal[0], i["nome"])
    return out


def _nome_carga(t, nomes):
    if t in nomes:
        return nomes[t]
    filhos = sorted(n for k, n in nomes.items() if k.startswith(t + "."))
    return " ou ".join(filhos[:2]) if filhos else t.split("Ammo.")[-1]


def _armas(dados, equip):
    itens = dados.get("itens") or []
    posse = extras.Posse(equip, itens, {m.get("item") for m in (equip or {}).get("mochila", [])})
    armas = [i for i in itens if (i.get("tipo") or "").startswith("Inventory.Weapon") and not i.get("desativado")]
    return [a for a in armas if posse.tem(a)], [a for a in armas if not posse.tem(a)]


def _cobre(arma, especies, calibres):
    """{tag: [munições]} das espécies que a arma caça legalmente."""
    out = {}
    for e in especies:
        linha = _linha(calibres, e.get("tag"))
        if linha:
            m = _municoes(arma, linha)
            if m:
                out[e["tag"]] = m
    return out


def _nome(e):
    return e.get("titulo") or nome_especie(e.get("tag")) or e.get("tag")


def montar(c):
    nivel = _reserva(c)
    dados = c.cache.json(c.caminho("jogo_dados.json"), None) or {}
    calibres = c.tabela_calibres()
    equip = c.equipamento()
    nomes = _nomes_carga(dados)
    secoes = [{
        "id": "comeco", "titulo": "Antes do primeiro tiro",
        "itens": [
            "Compre a licença da espécie antes de atirar (computador do alojamento). Sem licença o abate não vale nada: "
            "sem pontos, sem dinheiro e sem troféu. Cada licença tem um número de usos e depois precisa comprar outra.",
            "Use o calibre certo. Pequeno demais (fere e não mata) ou grande demais (estraga o troféu) também anula o abate. "
            "Abaixo, em \"Suas armas\", o app mostra o que cada arma sua pode caçar.",
            "Treine no estande de tiro do clube e ajuste a zeragem da luneta para a distância em que você costuma atirar.",
            "Dinheiro curto? Faça contratos: o Açougueiro pede carne, o Guarda-florestal pede tarefas de conservação e "
            "o Atirador esportivo testa tiro e distância. O Earl, aqui no app, também tem contratos.",
            "Achou o bicho abatido? Chegue perto e use \"Ensacar\" para confirmar. Só depois de confirmar vem o dinheiro e a XP.",
        ]}]

    # --- suas armas
    especies = _especies_da_reserva(dados, nivel) if nivel else []
    nome_res = RESERVAS.get(nivel)
    tem, nao_tem = _armas(dados, equip) if dados else ([], [])
    if dados and especies and calibres:
        linhas = []
        coberto = set()
        na_mochila = {m.get("item") for m in (equip or {}).get("mochila", [])}
        por_especie = {}
        for a in sorted(tem, key=lambda x: (x.get("item") not in na_mochila, not x.get("padrao"), x.get("nome") or "")):
            cob = _cobre(a, especies, calibres)
            coberto |= set(cob)
            for t, m in cob.items():
                por_especie.setdefault(t, []).append((a, m))
            if cob:
                lista = sorted(cob.items(), key=lambda kv: _nome(next(e for e in especies if e["tag"] == kv[0])))
                linhas.append({"arma": a.get("nome"), "imagem": f"/api/img/{a['icone']}" if a.get("icone") else None,
                               "inicial": bool(a.get("padrao")), "mochila": a.get("item") in na_mochila,
                               "especies": [{"nome": _nome(next(e for e in especies if e["tag"] == t)),
                                             "municao": " ou ".join(dict.fromkeys(_nome_carga(x, nomes) for x in m))}
                                            for t, m in lista]})
        if len(linhas) > 5:
            # 15/12: com muitas armas a lista por arma fica enorme: por espécie, a primeira das suas (a da mochila
            # antes, depois as que vieram com o jogo) e quantas outras servem
            linhas = [{"arma": None, "especies": [
                {"nome": _nome(next(e for e in especies if e["tag"] == t)),
                 "municao": f"{op[0][0].get('nome')} com {' ou '.join(dict.fromkeys(_nome_carga(x, nomes) for x in op[0][1]))}"
                            + (f" (e mais {len(op) - 1} arma{'s' if len(op) > 2 else ''} sua{'s' if len(op) > 2 else ''})" if len(op) > 1 else "")}
                for t, op in sorted(por_especie.items(), key=lambda kv: _nome(next(e for e in especies if e["tag"] == kv[0])))]}]
        sem = sorted(_nome(e) for e in especies if e["tag"] not in coberto and _linha(calibres, e["tag"]))
        resumo = len(linhas) == 1 and linhas[0].get("arma") is None
        secoes.append({"id": "armas", "titulo": f"Suas armas no {nome_res}", "armas": linhas,
                       "itens": [("Para cada espécie, uma das suas armas (a da mochila primeiro) e quantas outras servem. "
                                  if resumo else "As que vieram com o jogo estão marcadas. ")
                                 + "Leve na mochila a arma da espécie que vai caçar e uma munição da lista: "
                                   "munição fora dela anula o abate."]
                       + ([f"Ainda sem arma que sirva: {', '.join(sem)}."] if sem else [])})
        # --- próxima compra: a que mais abre espécies novas por dólar
        cand = []
        for a in nao_tem:
            novas = [t for t in _cobre(a, especies, calibres) if t not in coberto]
            if novas and (a.get("preco") or 0) > 0:
                cand.append((len(novas) / a["preco"], a, novas))
        cand.sort(key=lambda x: -x[0])
        if cand:
            secoes.append({"id": "compra", "titulo": "Próxima arma para comprar", "itens": [
                f"{a.get('nome')} (${a['preco']:,}".replace(",", ".") + f"): abre {len(n)} espécie{'s' if len(n) > 1 else ''} "
                f"que você ainda não pode caçar: {', '.join(sorted(_nome(next(e for e in especies if e['tag'] == t)) for t in n))}."
                for _, a, n in cand[:2]]})
        # --- espécies para começar
        boas, perigo = [], []
        for e in especies:
            if e["tag"] not in coberto:
                continue
            (perigo if any(p in e["tag"] for p in PERIGOSOS) else boas).append(_nome(e))
        itens = []
        if boas:
            itens.append(f"Com as armas que você tem, comece por: {', '.join(sorted(set(boas)))}.")
        if perigo:
            itens.append(f"Deixe para depois: {', '.join(sorted(set(perigo)))}. Predador e bicho grande provocado atacam "
                         "e podem te derrubar.")
        itens += ["Bicho de manada (veado, queixada, javali) volta sempre às mesmas zonas de comer, beber e dormir. "
                  "Ache a zona e espere lá no horário dele.",
                  "Ave e bicho pequeno: espingarda com chumbo para aves e chegue perto. Pato pousa perto do chamariz."]
        secoes.append({"id": "especies", "titulo": f"Espécies para começar no {nome_res}", "itens": itens})
    else:
        secoes.append({"id": "armas", "titulo": "Suas armas", "itens": [
            "Entre numa reserva com o app aberto: o app lê as suas armas e mostra o que cada uma pode caçar."]})

    secoes.append({"id": "tiro", "titulo": "Como dar o tiro", "itens": [
        "Atire com o bicho de lado e parado. Mire logo atrás da pata da frente, na metade de baixo do peito: "
        "coração e pulmões.",
        "Evite tiro de frente, de trás, na cabeça e no meio do bando: fere, o bicho foge e a nota cai.",
        "A nota da caçada (até 170): coração 30, pulmão 20; um tiro só 30; bicho parado 10; cair em até uns 4 s 30; "
        "licença 25; calibre certo 20; bicho adulto 25 (filhote de 1 ano não pontua).",
        "Até a distância da zeragem a bala vai onde você mira; mais longe ela cai. Arco e besta são para tiro curto: "
        "chegue bem perto.",
        "Depois do tiro, veja como o bicho reage e siga o sangue. Examine o sangue para saber onde pegou. "
        "Espere um pouco antes de seguir: bicho ferido apressado corre mais longe.",
    ]})
    secoes.append({"id": "perto", "titulo": "Chegar perto sem ser notado", "itens": [
        "O bicho percebe você por três sentidos: visão (movimento), audição (passos e mato) e olfato (o vento leva o "
        "seu cheiro). Cada coisa que ele nota aumenta a ansiedade dele, até ele fugir.",
        "Ande com o vento batendo no seu rosto. Use o pó indicador de vento (ou o GPS) antes de começar a aproximação.",
        "Perto do bicho: agachado ou deitado, devagar, atrás de mato e morro. Correr faz barulho longe.",
        "Área assustada demora a ser usada de novo (pressão de caça). Se espantou, deixe a área descansar e vá para outra.",
        "Torres de observação dão vista ampla e, depois de descobertas, viram ponto de viagem rápida.",
        "Marque tudo no binóculo: o app guarda o bicho no mapa, com sexo, idade e genética.",
    ]})

    # --- cães
    caes_vistos = []
    nome_raca = {x.get("raca"): x.get("nome") for x in dados.get("caes") or []}
    for cao in c.caes_em_campo():
        raca = str(cao.get("raca") or "")
        tipo = raca.split(".")[2] if raca.startswith("Companion.Type.") and len(raca.split(".")) > 2 else None
        if tipo in CAES and tipo not in [t for t, _ in caes_vistos]:
            raca_nome = (nome_raca.get(raca) or CAES[tipo][0]).split(" - ")[0]
            caes_vistos.append((tipo, f"{cao.get('nome') or 'Seu cão'} ({raca_nome})"))
    itens = []
    for tipo, quem in caes_vistos:
        itens.append(f"{quem}: {CAES[tipo][1]}")
    itens += [f"{n}: {t}" for k, (n, t) in CAES.items() if k not in [t_ for t_, _ in caes_vistos]]
    itens += ["Os comandos ficam na roda do jogo. No app, toque no cão no mapa para os botões; com a voz do cão ligada "
              "em Ajustes › Voz e Earl, aperte N e fale o comando.",
              "Cão cansa: sem energia ele recusa comando. A energia volta em uns 10 minutos."]
    secoes.append({"id": "caes", "titulo": "Como usar os cães", "itens": itens})

    secoes.append({"id": "app", "titulo": "O que o app faz por você", "itens": [
        "Missões › Contratos do Earl › Ofertas: contratos com dinheiro e reputação.",
        "Animais › Diário › uma espécie › Montar a caçada na Mochila: balística, armas, munição, chamadores e licença dela.",
        "Mapa › Espreita: os bichos das suas missões já na zona, com a chegada e o ponto de espera contra o vento.",
        "Caçadas › Abates: a ficha de cada abate, com a nota item por item.",
    ]})
    return {"reserva": nome_res, "secoes": secoes}
