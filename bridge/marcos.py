"""Lista de ideias de 16/12/2026, itens 1, 3 e 4 (escolhidos pelo usuário às 12h10). Tudo só no app, nada novo no jogo.

1. Jornal da reserva: uma "gazeta" por dia do jogo em cada reserva, com manchetes montadas dos dados que o app já
   guarda (abates, eventos do censo do save, contratos do jogo entregues, boletim da manhã). Frases prontas, sem IA.
3. Coleção da caça grande: para cada espécie de caça grande e predador das reservas do jogador, a grade
   macho/fêmea × bronze/prata/ouro/platina, mais as pelagens raras que o jogo tem para a espécie. Conta também os
   abates de antes do app (do save), com a medalha pela tabela do sexo do animal.
4. Linha do tempo da carreira: os marcos em ordem (antes do app, 1º abate de cada espécie, 1ª medalha de cada nível,
   1ª platina de cada espécie, pelagens raras, recordes, abates nº 50/100/150..., cães novos, primeira caçada em cada
   reserva, contratos do jogo entregues, missões urgentes cumpridas, sequência de caçadas limpas e patente nova).

Funções soltas que recebem o Companion (c), como em painel.py. Chamar com c.lock na mão."""
import time
import zlib

import censo as censo_mod
import extras
from especies import grupo_de, nome_especie

MED_NOME = {1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}
MED_TITULO = {1: "Bronze", 2: "Prata", 3: "Ouro", 4: "Platina"}
MED_CHAVE = {1: "Bronze", 2: "Silver", 3: "Gold", 4: "Platinum"}
PELAGEM_NUM = {1: "Albino", 2: "Melanistic", 3: "Piebald"}
PELAGEM_PT = {"Albino": "Albino", "Melanistic": "Melânico", "Piebald": "Malhado"}
SEXO_PT = {0: "macho", 1: "fêmea"}
GRANDES = ("Animals.HuntType.Big", "Animals.HuntType.Predators")
PEQUENOS = ("Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel")
RESERVAS = {"Colorado_BlockOut": "Colorado", "Texas_a": "Texas"}


def _mesma(a, b):
    return bool(a and b) and (a == b or a.startswith(b + ".") or b.startswith(a + "."))


def _valido(a):
    return isinstance(a, dict) and a.get("tipo", "abate") == "abate" and not a.get("natural")


def _pequeno(t):
    return any(k in str(t or "") for k in PEQUENOS)


def _num(v, casas=1):
    if not isinstance(v, (int, float)):
        return "–"
    s = f"{v:,.{casas}f}" if casas else f"{round(v):,}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _sexo(a):
    s = a.get("sexo")
    if s in (0, 1):
        return s
    return {"Macho": 0, "Fêmea": 1}.get(a.get("sexo_nome"))


def _min(t):
    """Só a primeira letra minúscula (mantém "Montanhas Rochosas" e "Texas")."""
    t = str(t or "")
    return t[:1].lower() + t[1:]


def _nome(a):
    return a.get("especie_nome") or nome_especie(a.get("especie")) or a.get("grupo_nome") or "animal"


def _escolha(chave, opcoes):
    """Variação fixa por chave (a mesma edição sempre sai com a mesma frase)."""
    return opcoes[zlib.crc32(str(chave).encode()) % len(opcoes)]


def _jogo(c):
    return c.cache.json(c.caminho("jogo_dados.json"), None) or {}


def _especies_jogo(c):
    return {e.get("tag"): e for e in _jogo(c).get("especies") or [] if e.get("tag")}


def _tabela(e, sexo):
    """[(nível, mínimo)] da tabela de medalhas do jogo para o sexo (fêmea tem tabela própria em muitas espécies)."""
    med = (e.get("medalhas_femea") if sexo == 1 else None) or e.get("medalhas") or {}
    med = {k.split(".")[-1]: v for k, v in med.items()}
    return [(n, med.get(MED_CHAVE[n]) if n < 4 else (med.get("Platinum") or med.get("Diamond"))) for n in (1, 2, 3, 4)]


def medalha(c, a, esp_jogo=None):
    """A medalha do abate: a que veio no abate (já pelo sexo certo) ou, sem ela, pela tabela do jogo do sexo do animal."""
    n = a.get("medalha_nivel")
    if isinstance(n, int) and n > 0:
        return n
    if n == 0:                       # o jogo disse "sem medalha"
        return None
    pts = a.get("pontos_trofeu")
    if not isinstance(pts, (int, float)):
        return None
    esp_jogo = esp_jogo if esp_jogo is not None else _especies_jogo(c)
    e = esp_jogo.get(a.get("especie")) or next((v for t, v in esp_jogo.items() if _mesma(t, a.get("especie"))), None)
    if not e:
        try:
            return c.nivel_medalha(a)
        except Exception:
            return None
    melhor = None
    for nivel, minimo in _tabela(e, _sexo(a)):
        if isinstance(minimo, (int, float)) and pts >= minimo:
            melhor = nivel
    return melhor


def _abates(c):
    try:
        return [a for a in c.abates_carreira() if _valido(a)]
    except Exception:
        return [a for a in c.dados.get("abates") or [] if _valido(a)]


# ================================================================== 3. Coleção da caça grande
def _pelagens_possiveis(tag):
    try:
        import cacapequena
        p = cacapequena.pelagens_jogo() or {}
    except Exception:
        return []
    e = p.get(tag) or next((v for t, v in p.items() if _mesma(t, tag) and not t.endswith(".Hub")), None)
    if not e:
        return []
    tipos = set()
    for sx in ("macho", "femea"):
        for fx in (e.get(sx) or {}).values():
            tipos.update(fx.get("pelagens") or [])
    return [t for t in ("Albino", "Melanistic", "Piebald") if t in tipos]


def colecao(c):
    """A grade da coleção (só caça grande e predadores das reservas do jogador). Cada célula: feita ou não, com o
    melhor abate (pontos, data, se foi antes do app)."""
    jd = _jogo(c)
    esp_jogo = _especies_jogo(c)
    tipos = {t: e.get("tipo_caca") for t, e in esp_jogo.items()}
    por_tag = {}
    for an in jd.get("animais") or []:          # o Diário do jogo: a mesma espécie aparece uma vez por reserva
        tag = an.get("tag") or ""
        if not tag or tag.endswith(".Hub") or _pequeno(tag):
            continue
        reservas = sorted({extras.nome_mapa(m) for m in an.get("mapas") or []} & set(RESERVAS.values()))   # só Colorado e Texas
        if not reservas:
            continue
        tipo = tipos.get(tag) or next((v for t, v in tipos.items() if _mesma(t, tag)), None)
        if tipo not in GRANDES:
            continue
        if tag in por_tag:
            por_tag[tag]["reservas"].update(reservas)
        else:
            por_tag[tag] = {"an": an, "reservas": set(reservas), "tipo": tipo}
    abates = _abates(c)
    linhas, feitas, total = [], 0, 0
    for tag, info in por_tag.items():
        e = esp_jogo.get(tag) or next((v for t, v in esp_jogo.items() if _mesma(t, tag)), {}) or {}
        meus = [a for a in abates if _mesma(a.get("especie") or a.get("especie_jogo"), tag)]
        celulas = {}
        for sx in (0, 1):                # célula = a medalha exata daquele sexo (ouro não marca a prata)
            tab = dict(_tabela(e, sx)) if e else {}
            for n in (1, 2, 3, 4):
                if e and not isinstance(tab.get(n), (int, float)):
                    continue
                celulas[f"{sx}{n}"] = None
        for a in meus:
            sx = _sexo(a)
            n = medalha(c, a, esp_jogo)
            if sx is None or not n:
                continue
            ch = f"{sx}{n}"
            if ch not in celulas:
                continue
            atual = celulas[ch]
            pts = a.get("pontos_trofeu")
            if atual is None or (pts or 0) > (atual.get("pts") or 0):
                celulas[ch] = {"pts": round(pts, 1) if isinstance(pts, (int, float)) else None, "ts": a.get("ts"),
                               "antes_do_app": bool(a.get("do_save")), "id": a.get("id")}
        pel = {}
        for t in _pelagens_possiveis(tag):
            achou = [a for a in meus if PELAGEM_NUM.get(a.get("lendario")) == t]
            pel[t] = {"nome": PELAGEM_PT[t], "feita": bool(achou), "ts": min((a.get("ts") or 0 for a in achou), default=None) or None}
        n_cel = len(celulas) + len(pel)
        n_feitas = sum(1 for v in celulas.values() if v) + sum(1 for v in pel.values() if v["feita"])
        feitas += n_feitas
        total += n_cel
        linhas.append({"tag": tag, "nome": nome_especie(tag) or info["an"].get("titulo") or tag, "grupo": grupo_de(tag)[0],
                       "imagem": info["an"].get("imagem"), "reservas": sorted(info["reservas"]),
                       "predador": info["tipo"] == "Animals.HuntType.Predators",
                       "celulas": celulas, "pelagens": pel, "feitas": n_feitas, "total": n_cel, "abates": len(meus),
                       "melhor_pts": max((a["pontos_trofeu"] for a in meus if isinstance(a.get("pontos_trofeu"), (int, float))), default=None)})
    linhas.sort(key=lambda x: (x["predador"], x["reservas"][0] if x["reservas"] else "", x["nome"]))
    return {"especies": linhas, "feitas": feitas, "total": total, "faltam": total - feitas,
            "platinas": sum(1 for x in linhas for k, v in x["celulas"].items() if k.endswith("4") and v),
            "completas": sum(1 for x in linhas if x["total"] and x["feitas"] == x["total"]),
            "medalhas": MED_NOME}


# ================================================================== 4. Linha do tempo da carreira
def registrar(c):
    """Passo do ciclo: guarda o que só dá para saber na hora (a patente nova). Confere no máximo 1 vez por minuto."""
    agora = time.time()
    if agora - c.__dict__.get("_marcos_visto", 0) < 60:
        return
    c.__dict__["_marcos_visto"] = agora
    try:
        pat = (c.estado_cache_patente() or {}).get("patente")
    except Exception:
        pat = None
    try:
        guardar_maes(c)                       # lista das 13h, item 1: mãe e pai de cada bicho, para a família depois
    except Exception as e:
        print("guardar mães:", repr(e))
    if not pat:
        return
    lst = c.dados.setdefault("marcos_patente", [])
    if not lst or lst[-1].get("patente") != pat:
        lst.append({"ts": time.time(), "patente": pat, "primeira_leitura": not lst})
        del lst[:-60]
        c.salvar_pendente = True


def linha_do_tempo(c):
    abates = _abates(c)
    esp_jogo = _especies_jogo(c)
    antes = [a for a in abates if a.get("do_save")]
    do_app = sorted((a for a in abates if not a.get("do_save") and a.get("ts")), key=lambda a: a["ts"])
    marcos = []

    def poe(ts, tipo, titulo, texto="", **extra):
        marcos.append(dict({"ts": ts, "tipo": tipo, "titulo": titulo, "texto": texto}, **extra))

    # --- antes do app (o save não guarda a data: um bloco só, no começo)
    if antes:
        esp = {}
        for a in antes:
            esp[_nome(a)] = esp.get(_nome(a), 0) + 1
        melhor = max(antes, key=lambda a: a.get("pontos_trofeu") or 0)
        meds = [medalha(c, a, esp_jogo) for a in antes]
        top = sorted(esp.items(), key=lambda t: -t[1])[:3]
        txt = (f"{len(antes)} abates de {len(esp)} espécies antes de o app começar a contar. Mais caçadas: "
               + ", ".join(f"{_min(n)} ({q})" for n, q in top) + ".")
        if melhor.get("pontos_trofeu"):
            mm = medalha(c, melhor, esp_jogo)
            txt += f" O maior foi um {_min(_nome(melhor))} de {_num(melhor['pontos_trofeu'])} pts{f' ({MED_NOME[mm]})' if mm else ''}."
        poe(None, "antes", "Antes do app", txt, abates=len(antes), platinas=sum(1 for m in meds if m == 4),
            ouros=sum(1 for m in meds if m == 3), tag=melhor.get("especie"))

    ja_especie = {a.get("especie") for a in antes}
    ja_medalha = {medalha(c, a, esp_jogo) for a in antes}
    ja_platina_esp = {a.get("especie") for a in antes if medalha(c, a, esp_jogo) == 4}
    ja_reserva = set()
    n_total = len(antes)
    for i, a in enumerate(do_app):
        ts, esp, nome = a["ts"], a.get("especie"), _nome(a)
        res = RESERVAS.get(a.get("reserva"))
        n = medalha(c, a, esp_jogo)
        sx = SEXO_PT.get(_sexo(a), "")
        pts = a.get("pontos_trofeu")
        detalhe = f"{nome} {sx}".strip() + (f", {_num(pts)} pts" if isinstance(pts, (int, float)) else "") + \
            (f", a {_num(a.get('distancia_m'), 0)} m" if a.get("distancia_m") else "") + (f", no {res}" if res else "")
        base = {"tag": esp, "grupo": a.get("grupo"), "reserva": a.get("reserva"), "id": a.get("id"), "medalha": MED_NOME.get(n)}
        n_total += 1
        if i == 0:
            poe(ts, "inicio", "Primeiro abate com o app", detalhe + ".", **base)
        if res and res not in ja_reserva:
            ja_reserva.add(res)
            if i:
                poe(ts, "reserva", f"Primeira caçada no {res} com o app", detalhe + ".", **base)
        if esp and esp not in ja_especie:
            ja_especie.add(esp)
            poe(ts, "especie", f"Primeiro abate de {_min(nome)}" + (f" no {res}" if res else ""), detalhe + ".", **base)
        if n and n not in ja_medalha and n >= 3:
            ja_medalha.add(n)
            poe(ts, "medalha", f"Primeiro {MED_NOME[n]} da carreira" if n == 3 else "Primeira platina da carreira", detalhe + ".", **base)
        elif n == 4 and esp not in ja_platina_esp:
            poe(ts, "platina", f"Primeira platina de {_min(nome)}" + (f" no {res}" if res else ""), detalhe + ".", **base)
        if n == 4:
            ja_platina_esp.add(esp)
            ja_medalha.add(4)
        if a.get("lendario") in PELAGEM_NUM:
            pel = PELAGEM_PT[PELAGEM_NUM[a["lendario"]]]
            poe(ts, "pelagem", f"Pelagem rara ({pel.lower()}): {_min(nome)}", detalhe + ".", **base)
        for r in a.get("recordes") or []:
            poe(ts, "recorde", "Recorde: " + r, detalhe + ".", **base)
        if n_total % 50 == 0:
            poe(ts, "conta", f"Abate nº {n_total} da carreira", detalhe + ".", **base)

    racas = [x for x in _jogo(c).get("caes") or [] if x.get("raca") and x.get("nome")]
    for nome, f in (c.dados.get("caes_ficha") or {}).items():
        if f.get("desde"):
            r = str(f.get("raca") or "")
            achou = sorted((x for x in racas if r == x["raca"] or r.startswith(x["raca"] + ".")), key=lambda x: -len(x["raca"]))
            raca = achou[0]["nome"] if achou else None
            foto = None
            if achou:                 # 16/12 (usuário): sempre a foto oficial do cão no jogo, nunca um desenho genérico
                try:
                    foto = c.foto_cao_jogo(achou[0])
                except Exception:
                    foto = None
            poe(f["desde"], "cao", f"{nome} entrou para a matilha", "Começou a caçar com você" + (f" ({raca})." if raca else "."),
                cao=f.get("raca"), cao_img=foto)

    feitos = sorted((x for x in c.dados.get("contratos_jogo_feitos") or [] if x.get("ts")), key=lambda x: x["ts"])
    for i, x in enumerate(feitos, 1):
        if i in (1, 10, 25, 50, 100, 200, 300, 500):
            poe(x["ts"], "contrato", "Primeiro contrato do jogo entregue" if i == 1 else f"{i} contratos do jogo entregues",
                f"“{x.get('titulo') or 'Contrato'}” para o {extras_vendedor(x.get('vendedor'))}" + (f", no {x['reserva']}" if x.get("reserva") else "") + ".",
                agente=VENDEDOR_TAG.get(str(x.get("vendedor") or "").split(".")[-1]))

    for m in c.dados.get("missoes") or []:
        if m.get("status") == "paga" and m.get("urgente") and (m.get("pago_em") or m.get("concluida_em")):
            txt = (m.get("descricao") or m.get("titulo") or "").strip().split(". ")[0].rstrip(".") + "."
            poe(m.get("pago_em") or m.get("concluida_em"), "urgente", "Missão urgente do Earl cumprida", txt)

    seq, marcas = 0, (3, 10, 25, 50)
    for d in sorted(c.dados.get("diario_cacadas") or [], key=lambda d: d.get("ts") or 0):
        if d.get("limpa"):
            seq += 1
            if seq in marcas:
                poe(d.get("ts"), "etica", f"{seq} caçadas limpas seguidas", "Sem ferido perdido, sem tiro fora do vital e com licença e calibre certos.")
        elif d.get("abates"):
            seq = 0

    for p in c.dados.get("marcos_patente") or []:
        if not p.get("primeira_leitura"):
            poe(p.get("ts"), "patente", f"Patente nova: {p.get('patente')}", "A soma da reputação com os agentes subiu de patente.")

    marcos.sort(key=lambda m: (m["ts"] is not None, m["ts"] or 0))
    tipos = {}
    for m in marcos:
        tipos[m["tipo"]] = tipos.get(m["tipo"], 0) + 1
    return {"marcos": marcos, "tipos": tipos, "total": len(marcos), "abates": n_total}


VENDEDOR_PT = {"Butcher": "açougueiro", "Guarda-florestal": "guarda-florestal", "Ranger": "guarda-florestal",
               "SportsShooter": "atirador esportivo", "DogHandler": "adestrador"}


VENDEDOR_TAG = {"Butcher": "NPC.Vendor.Butcher", "Açougueiro": "NPC.Vendor.Butcher", "Guarda-florestal": "NPC.Vendor.Ranger",
                "Ranger": "NPC.Vendor.Ranger", "SportsShooter": "NPC.Vendor.SportsShooter", "Atirador esportivo": "NPC.Vendor.SportsShooter",
                "DogHandler": "NPC.Vendor.DogHandler", "Adestrador": "NPC.Vendor.DogHandler"}


def extras_vendedor(v):
    v = str(v or "").split(".")[-1]
    return VENDEDOR_PT.get(v, v.lower() or "agente")


# ================================================================== 1. Jornal da reserva
def _contratos_por_dia(c):
    out = {}
    nomes = {v: k for k, v in RESERVAS.items()}
    for x in c.dados.get("contratos_jogo_feitos") or []:
        res = nomes.get(x.get("reserva")) or x.get("reserva")
        if res and x.get("dia") is not None:
            out.setdefault((res, x["dia"]), []).append(x)
    return out


def _ano_txt(a):
    """Anos do jogo, arredondados para o ano mais perto (12,4 → "12 anos")."""
    n = int(round(a))
    return "1 ano" if n == 1 else f"{n} anos"


def _eventos_censo(c):
    """{(reserva, dia): {"novos": [...], "velhice": [...]}} dos eventos do censo que o app guarda a cada leitura do save."""
    ids_abate = {a.get("id") for a in c.dados.get("abates") or []}
    out = {}
    for res, reg in ((c.dados.get("censo") or {}).items()):
        for e in (reg or {}).get("eventos") or []:
            if e.get("dia") is None or _pequeno(e.get("especie")):
                continue
            k = (res, e["dia"])
            if e.get("tipo") == "novo":
                out.setdefault(k, {"novos": [], "velhice": []})["novos"].append(e)
            elif e.get("tipo") == "morte" and e.get("causa") == "natural" and e.get("id") not in ids_abate:
                out.setdefault(k, {"novos": [], "velhice": []})["velhice"].append(e)
    return out


def _boletins(c):
    out = {}
    for b in c.dados.get("boletins") or []:
        if b.get("reserva") and b.get("dia") is not None:
            out[(b["reserva"], b["dia"])] = b
    return out


def _frase_abate(a, n):
    sx = SEXO_PT.get(_sexo(a))
    txt = f"{_nome(a)}{(' ' + sx) if sx else ''}"
    if a.get("distancia_m"):
        txt += f" a {_num(a['distancia_m'], 0)} m"
    if a.get("hora_jogo") is not None:
        h = int(a["hora_jogo"]) % 24
        txt += f", às {h}h{int(round((a['hora_jogo'] - int(a['hora_jogo'])) * 60)) % 60:02d}"
    if isinstance(a.get("pontos_trofeu"), (int, float)):
        txt += f" · {_num(a['pontos_trofeu'])} pts"
    if n:
        txt += f" ({MED_NOME[n]})"
    if (a.get("tiros") or 1) == 1 and a.get("vital"):
        txt += " · um tiro só"
    return txt


def jornal(c, limite=40):
    """As edições, da mais nova para a mais velha. Uma edição = (reserva, dia do jogo) com algo para contar."""
    esp_jogo = _especies_jogo(c)
    try:        # 19/12: mortes antigas (antes de 13/12) não guardaram a idade: vale a vida média da espécie no save
        vida_esp = {nome_especie(k) or "?": v["media"] for k, v in censo_mod.vida_por_especie(getattr(c, "populacao", None)).items()}
    except Exception:
        vida_esp = {}
    ab_dia = {}
    for a in c.dados.get("abates") or []:
        if _valido(a) and a.get("reserva") in RESERVAS and a.get("dia_jogo") is not None:
            ab_dia.setdefault((a["reserva"], a["dia_jogo"]), []).append(a)
    censo = _eventos_censo(c)
    contratos = _contratos_por_dia(c)
    bol = _boletins(c)
    chaves = {k for k in set(ab_dia) | set(censo) | set(contratos) if k[0] in RESERVAS}
    cacador = ""
    try:
        import painel
        cacador = painel.primeiro_nome(c)
    except Exception:
        pass
    quem = cacador or "O caçador"
    edicoes = []
    numero = 0
    for res, dia in sorted(chaves, key=lambda k: (k[1], k[0])):
        abs_ = sorted(ab_dia.get((res, dia)) or [], key=lambda a: a.get("ts") or 0)
        ev = censo.get((res, dia)) or {"novos": [], "velhice": []}
        con = contratos.get((res, dia)) or []
        b = bol.get((res, dia + 1)) or bol.get((res, dia)) or {}
        if not abs_ and not con and len(ev["novos"]) + len(ev["velhice"]) < 3:
            continue                                     # dia sem nada de interesse não vira edição
        numero += 1
        meds = {id(a): medalha(c, a, esp_jogo) for a in abs_}
        ts = [a.get("ts") for a in abs_ if a.get("ts")] + [x.get("ts") for x in con if x.get("ts")] + \
             [e.get("ts") for e in ev["novos"] + ev["velhice"] if e.get("ts")]
        k = f"{res}{dia}"
        # ---- manchete
        manchete, sub, foto = None, "", None
        especial = [a for a in abs_ if meds[id(a)] == 4 or a.get("lendario") in PELAGEM_NUM or a.get("recordes")]
        melhor = max(abs_, key=lambda a: (meds[id(a)] or 0, a.get("pontos_trofeu") or 0)) if abs_ else None
        velho_top = max(ev["velhice"], key=lambda e: e.get("pot") or 0) if ev["velhice"] else None
        if especial:
            a = max(especial, key=lambda a: (meds[id(a)] or 0, a.get("pontos_trofeu") or 0))
            nome = _min(_nome(a))
            if a.get("lendario") in PELAGEM_NUM:
                pel = PELAGEM_PT[PELAGEM_NUM[a["lendario"]]].lower()
                manchete = _escolha(k, [f"Raridade! {quem} abate {nome} {pel}", f"{nome.capitalize()} {pel} cai diante de {quem}"])
            elif meds[id(a)] == 4:
                manchete = _escolha(k, [f"Platina! {quem} abate {nome} de {_num(a.get('pontos_trofeu'))} pts",
                                        f"{quem} leva {nome} de platina para casa"])
            else:
                manchete = _escolha(k, [f"Recorde: {quem} supera a própria marca com {nome}", f"Novo recorde no {RESERVAS[res]}: {nome}"])
            sub, foto = _frase_abate(a, meds[id(a)]), a
        elif velho_top and (velho_top.get("pot") or 0) >= 0.8:
            nome = _min(nome_especie(velho_top.get("especie")) or "animal")
            sx = SEXO_PT.get(velho_top.get("sexo"), "")
            manchete = _escolha(k, [f"Morre de velhice {nome} {sx} de {round((velho_top.get('pot') or 0) * 100)}%",
                                    f"O troféu que escapou: {nome} de {round((velho_top.get('pot') or 0) * 100)}% morre de velho"])
            sub = "Potencial de troféu que ninguém colheu. A reserva perde um dos seus melhores."
            foto = {"especie": velho_top.get("especie")}
        elif melhor:
            nome = _min(_nome(melhor))
            n = meds[id(melhor)]
            if len(abs_) >= 3:
                manchete = _escolha(k, [f"Dia cheio: {len(abs_)} abates no {RESERVAS[res]}", f"{quem} volta com {len(abs_)} animais"])
            else:
                manchete = _escolha(k, [f"{quem} abate {nome}" + (f" de {MED_NOME[n]}" if n else ""),
                                        f"{nome.capitalize()} é a caça do dia"])
            sub, foto = _frase_abate(melhor, n), melhor
        elif con:
            manchete = f"{len(con)} contrato{'s' if len(con) > 1 else ''} entregue{'s' if len(con) > 1 else ''} no {RESERVAS[res]}"
            sub = "; ".join(f"“{x.get('titulo')}”" for x in con[:3])
        else:
            n_nov, n_vel = len(ev["novos"]), len(ev["velhice"])
            manchete = (f"Reserva recebe {n_nov} animais novos" if n_nov >= n_vel else f"{n_vel} animais morrem de velhice")
            sub = "Movimento na população lido do save do jogo."
        # ---- seções
        secoes = []
        if abs_:
            limpos = sum(1 for a in abs_ if (a.get("tiros") or 1) == 1 and a.get("vital"))
            secoes.append({"titulo": "Caçadas do dia", "itens": [_frase_abate(a, meds[id(a)]) for a in abs_],
                           "rodape": f"{limpos} de {len(abs_)} num tiro só no vital." if len(abs_) > 1 else ""})
        if ev["velhice"]:
            por = {}
            for e in ev["velhice"]:
                por[nome_especie(e.get("especie")) or "?"] = por.get(nome_especie(e.get("especie")) or "?", 0) + 1
            ordem = sorted(por.items(), key=lambda t: -t[1])
            # 19/12 23h14 (usuário: "no jornal, os que morrem de velhice, colocar quantos anos tinha quando morreu")
            anos = {}
            for e in ev["velhice"]:
                ia = censo_mod.idade_morte(e)
                if ia is not None:
                    anos.setdefault(nome_especie(e.get("especie")) or "?", []).append(ia)

            def _anos(n):
                v = anos.get(n)
                if not v:
                    return f", cerca de {_ano_txt(vida_esp[n])}" if vida_esp.get(n) else ""
                a, b = int(round(min(v))), int(round(max(v)))
                return f", com {_ano_txt(a)}" if a == b else f", de {a} a {b} anos"
            itens = [f"{n}: {q}{_anos(n)}" for n, q in ordem[:6]] + ([f"e mais {sum(q for _n, q in ordem[6:])} de outras espécies"] if len(ordem) > 6 else [])
            if velho_top and velho_top.get("pot"):
                ia = censo_mod.idade_morte(velho_top)
                itens.append(f"O mais promissor: {_min(nome_especie(velho_top.get('especie')))} "
                             f"{SEXO_PT.get(velho_top.get('sexo'), '')} de {round(velho_top['pot'] * 100)}%"
                             + (f", com {_ano_txt(ia)}." if ia is not None else "."))
            secoes.append({"titulo": "Obituário", "itens": itens, "rodape": "Morreram de velhice (o save do jogo deixou de ter o animal sem abate)."})
        if ev["novos"]:
            por = {}
            for e in ev["novos"]:
                por[nome_especie(e.get("especie")) or "?"] = por.get(nome_especie(e.get("especie")) or "?", 0) + 1
            top = max(ev["novos"], key=lambda e: e.get("pot") or 0)
            itens = [f"{n}: {q}" for n, q in sorted(por.items(), key=lambda t: -t[1])[:6]]
            if top.get("pot"):
                itens.append(f"Promessa: {_min(nome_especie(top.get('especie')))} {SEXO_PT.get(top.get('sexo'), '')} "
                             f"de {round(top['pot'] * 100)}% de potencial.")
            secoes.append({"titulo": "Chegadas", "itens": itens, "rodape": f"{len(ev['novos'])} animais novos na reserva."})
        if con:
            secoes.append({"titulo": "Contratos entregues",
                           "itens": [f"“{x.get('titulo')}”, para o {extras_vendedor(x.get('vendedor'))}"
                                     + (f" · ${_num(x.get('creditos'), 0)}" if x.get("creditos") else "") for x in con], "rodape": ""})
        if b.get("alertas"):
            secoes.append({"titulo": "Nota do guarda-florestal", "itens": list(b["alertas"])[:3], "rodape": ""})
        if b.get("procura"):
            secoes.append({"titulo": "Classificados", "itens": [f"Açougue procura: {p.get('nome')}" for p in b["procura"][:3]], "rodape": ""})
        edicoes.append({"numero": numero, "reserva": res, "reserva_nome": RESERVAS[res], "dia": dia,
                        "ts": min(ts) if ts else None, "manchete": manchete, "sub": sub,
                        "foto": {"tag": foto.get("especie"), "grupo": foto.get("grupo") or grupo_de(foto.get("especie"))[0]} if foto else None,
                        "secoes": secoes, "abates": len(abs_)})
    edicoes.sort(key=lambda e: (e["dia"], e["numero"]), reverse=True)
    return {"edicoes": edicoes[:limite], "total": len(edicoes), "cacador": cacador}


# ================================================================== lista das 13h, item 1: árvore da família
# 16/12 (usuário: "somente se os dados forem reais e corretos"; depois "teria como identificar o macho como pai?
# pesquise bem a fundo"). Conferido em 8 cópias do save do usuário (1.913 animais); ver docs/descobertas-tecnicas-hs3.md:
# - MÃE (byte 21 do registro do bicho): real. Sempre fêmea, da mesma espécie e bando, pelo menos 1 ano mais velha.
# - "PAI" (byte 25): é o LÍDER do bando na hora do nascimento (o registro 0x42 do bando guarda o id do líder; em 59
#   de 63 ninhadas nascidas entre dois saves o "pai" é ele). O jogo não confere o sexo: em órix e nilgó o líder é
#   sempre fêmea. Por isso o app só mostra PAI quando esse líder é MACHO ADULTO do mesmo bando ("macho dominante");
#   quando é fêmea, não há pai gravado em lugar nenhum e o app não mostra nada (decisão do usuário, 16/12 13h24).
# - O potencial não é herdado de ninguém (correlação ~0 com a mãe e com o líder): nada de "dinastias".
PAI_DIF_MIN = 365                      # o pai precisa ser pelo menos 1 ano mais velho que o filhote


def _pai_valido(a, pai):
    """O líder gravado no filhote vale como pai? Só macho, da mesma espécie e bando, 1 ano ou mais mais velho."""
    return bool(pai and pai.get("sexo") == 0 and pai.get("especie") == a.get("especie")
                and pai.get("bando") == a.get("bando")
                and (pai.get("idade_dias") or 0) - (a.get("idade_dias") or 0) >= PAI_DIF_MIN)


def _anotar(reg_m, reg_p, animais):
    """Anota a mãe de cada bicho e o pai (só o que passa em _pai_valido). Devolve True se mudou algo."""
    mudou = False
    for a in animais.values():
        k = str(a["id"])
        if a.get("mae") is not None and reg_m.get(k) != a["mae"]:
            reg_m[k] = a["mae"]
            mudou = True
        if a.get("pai") is not None and k not in reg_p and _pai_valido(a, animais.get(a["pai"])):
            reg_p[k] = a["pai"]
            mudou = True
    return mudou


def guardar_maes(c):
    """Guarda quem é a mãe e o pai (macho dominante) de cada bicho já visto no save: o save só tem os vivos, e a
    família de um bicho abatido ou morto de velho precisa disso depois. {reserva: {id: mãe}} e {reserva: {id: pai}}
    (só ids; ~2 mil por reserva). Na 1ª vez lê também as cópias do save que o app guarda (até ~2 semanas atrás)."""
    maes, pais = c.dados.setdefault("maes", {}), c.dados.setdefault("pais", {})
    mudou = False
    for nv in RESERVAS:
        pop = c.pop_aqui(nv)
        if pop:
            mudou = _anotar(maes.setdefault(nv, {}), pais.setdefault(nv, {}), pop["animais"]) or mudou
    if not c.dados.get("familia_copias") and any(c.pop_aqui(nv) for nv in RESERVAS):
        c.dados["familia_copias"] = True
        try:
            mudou = _familia_das_copias(c, maes, pais) or mudou
        except Exception as e:
            print("família das cópias do save:", repr(e))
        mudou = True
    if mudou:
        c.salvar_pendente = True


def _familia_das_copias(c, maes, pais):
    """Uma vez só: lê as cópias antigas do save desta carreira (copias_do_save/saveslot_N) para saber a mãe e o pai
    dos bichos que já morreram. Só leitura; não usa populacao.ler para não trocar os abates/tiros do save atual."""
    import glob
    import os
    import populacao
    from caminhos import BASE_DIR
    atual = next((c.pop_aqui(nv).get("arquivo") for nv in RESERVAS if c.pop_aqui(nv)), None)
    if not atual:
        return False
    slot = os.path.splitext(os.path.basename(atual))[0]
    criado = populacao.criacao(atual)
    mudou = False
    for arq in sorted(glob.glob(os.path.join(BASE_DIR, "copias_do_save", slot, slot + "_*.sav")))[-40:]:
        try:
            if criado and populacao.criacao(arq) != criado:
                continue                                   # cópia de outro jogo (save recomeçado no mesmo slot)
            with open(arq, "rb") as f:
                raw = populacao.descomprimir(f.read())
            for nv, bloco in populacao._blocos_ecosim(raw):
                r = populacao._ler_bloco(bloco)
                if nv not in RESERVAS or not r or r == "formato":
                    continue
                mudou = _anotar(maes.setdefault(nv, {}), pais.setdefault(nv, {}), {a["id"]: a for a in r[0]}) or mudou
        except Exception as e:
            print("cópia do save (família):", os.path.basename(arq), repr(e))
    return mudou


def _estado_animal(c, nv, aid, pop, abates, mortes):
    a = (pop or {}).get("animais", {}).get(aid) if pop else None
    if a:
        try:
            import populacao
            cl = populacao.classe(a.get("idade_dias"), a["especie"], populacao._maiores(pop).get(a["especie"]))
        except Exception:
            cl = None
        return {"id": aid, "estado": "vivo", "sexo": a.get("sexo"), "pot": a.get("potencial"), "classe": cl}
    ab = abates.get(aid)
    if ab:
        return {"id": aid, "estado": "abatido", "sexo": _sexo(ab), "pot": ab.get("potencial"), "dia": ab.get("dia_jogo"),
                "ts": ab.get("ts"), "antes_do_app": bool(ab.get("do_save")), "pts": ab.get("pontos_trofeu"),
                "medalha": MED_NOME.get(medalha(c, ab))}
    mo = mortes.get(aid)
    if mo:
        return {"id": aid, "estado": "velhice", "sexo": mo.get("sexo"), "pot": mo.get("pot"), "dia": mo.get("dia")}
    return {"id": aid, "estado": "sumiu"}


def familia(c, nv, aid):
    """A família do bicho: mãe, avó e bisavó (linha da mãe); pai (o macho dominante do bando quando ele nasceu, só
    quando o save aponta um macho adulto); irmãos por parte de mãe e por parte de pai; filhos e netos.
    Cada parente: vivo (com potencial e classe), abatido por você (dia/medalha), morto de velhice (dia) ou "sumiu"
    (saiu do save sem o app saber como: antes do app, predador ou velhice antes da 1ª leitura)."""
    try:
        aid = int(aid)
    except (TypeError, ValueError):
        return None
    pop = c.pop_aqui(nv)
    animais = (pop or {}).get("animais") or {}
    maes = {int(k): v for k, v in ((c.dados.get("maes") or {}).get(nv) or {}).items()}
    pais = {int(k): v for k, v in ((c.dados.get("pais") or {}).get(nv) or {}).items()}
    abates = {}
    for a in _abates(c):
        if a.get("id") is not None and (a.get("reserva") == nv or not a.get("reserva")):
            abates[a["id"]] = a
    mortes = {e["id"]: e for e in (((c.dados.get("censo") or {}).get(nv) or {}).get("eventos") or [])
              if e.get("tipo") == "morte" and e.get("causa") == "natural" and e.get("id") is not None}
    for a in animais.values():
        if a.get("mae") is not None:
            maes[a["id"]] = a["mae"]
        pid = a.get("pai")
        if a["id"] in pais or pid is None:
            continue
        if _pai_valido(a, animais.get(pid)):
            pais[a["id"]] = pid
        elif pid not in animais:                    # líder que já morreu: vale se o app sabe que era macho da espécie
            m = abates.get(pid) or mortes.get(pid)
            if m and _sexo(m) == 0 and m.get("especie") == a.get("especie"):
                pais[a["id"]] = pid

    def est(i):
        return _estado_animal(c, nv, i, pop, abates, mortes)
    if aid not in maes and aid not in animais and aid not in abates:
        return None
    linha = []
    m, vistos = maes.get(aid), {aid}
    for _ in range(3):                              # mãe, avó, bisavó
        if m is None or m in vistos:
            break
        vistos.add(m)
        linha.append(est(m))
        m = maes.get(m)
    filhos_de = {}                                  # de mãe ou de pai
    for reg in (maes, pais):
        for f, p in reg.items():
            filhos_de.setdefault(p, []).append(f)
    mae, pai = maes.get(aid), pais.get(aid)
    irmaos = [est(i) for i in filhos_de.get(mae, []) if i != aid] if mae is not None else []
    da_mae = set(filhos_de.get(mae, [])) if mae is not None else set()
    irmaos_pai = [est(i) for i in filhos_de.get(pai, []) if i != aid and i not in da_mae] if pai is not None else []
    filhos = [est(i) for i in filhos_de.get(aid, [])]
    netos = [est(n) for f in filhos_de.get(aid, []) for n in filhos_de.get(f, [])]

    def conta(lst):
        r = {"vivo": 0, "abatido": 0, "velhice": 0, "sumiu": 0}
        for x in lst:
            r[x["estado"]] += 1
        return r
    return {"id": aid, "reserva": nv, "linha_mae": linha, "pai": est(pai) if pai is not None else None,
            "irmaos": irmaos, "irmaos_pai": irmaos_pai, "filhos": filhos, "netos": netos,
            "contagem": {"irmaos": conta(irmaos), "irmaos_pai": conta(irmaos_pai), "filhos": conta(filhos),
                         "netos": conta(netos)},
            "eu": est(aid)}


def familia_resumo(f):
    """Para a ficha do binóculo: só o essencial (mãe, avó, pai e as contagens)."""
    return {"mae": f["linha_mae"][0] if f["linha_mae"] else None, "avo": f["linha_mae"][1] if len(f["linha_mae"]) > 1 else None,
            "pai": f.get("pai"), "contagem": f["contagem"], "id": f["id"]}
