"""Progresso do caçador (09/12/2026, pedidos do usuário nas listas A, B e C):

- Ficha de cada cão (A4): o que cada cão fez (buscas, acuados, rastreios...) e conquistas por nome.
- Recordes pessoais (B6): maior troféu e maior peso de cada espécie, tiro mais longo de cada arma, primeira platina.
  Recorde novo vira aviso só em texto (sem card no jogo, sem voz).
- Nota de ética da caçada (B3): ao fechar a sessão, de 0 a 100, com o motivo de cada desconto; sequência de caçadas limpas.
- Diário da caçada (B5): relato curto em texto ao fechar a sessão, montado com frases prontas (sem IA, sem internet).
- Estatísticas por arma (C3): abates, distância média e máxima, tiro único, tiro vital, arma de confiança. Só números.
- Casarão (B1): sugestão, só no app: o que já está nos estandes e os troféus que merecem um lugar.
- Modo raiz (09/12 13h43, usuário): cada abate guarda se foi feito no modo raiz (modo imersão ligado) ou com as
  ajudas do app; o placar e os desafios mostram isso.
- Placar entre amigos (B2 + C1) e desafios (C2), no Supabase do projeto. 09/12 13h30 (usuário: "como os dados das
  pessoas ficariam expostos no Supabase, coloque uma opção de aceite"): NADA vai para a nuvem sem o aceite do jogador
  (cfg "placar_aceite"); sair apaga os dados dele do servidor. Vai só o apelido e os números do placar.

A classe Companion herda estes métodos (Progresso)."""
import threading
import time
import urllib.error

import missoes
import relatos

# ------------------------------------------------------------------ comum
MED_NOME = {1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}
LIGA_PONTOS = {1: 1, 2: 2, 3: 4, 4: 8}           # pontos de liga por medalha do troféu
TERMO_PLACAR = 1                                 # versão do texto do aceite (muda o texto, pede o aceite de novo)


def _valido(a):
    """Abate de verdade (não morte natural registrada)."""
    return isinstance(a, dict) and a.get("tipo", "abate") == "abate" and not a.get("natural")


def _tem_licenca(a):
    """O jogo dá 25 pontos de licença no abate com a licença da espécie; zero sem ela. Sem a pontuação: não sabe (vale)."""
    for it in ((a.get("pontuacao") or {}).get("caca") or []):
        if it.get("item") == "License":
            return (it.get("pts") or 0) > 0
    return True


def reserva_de(a):
    """09/12 17h09 (usuário: separar por reserva): a reserva do abate ('Colorado_BlockOut', 'Texas_a'); None fora delas
    (a sede/hub e abates sem reserva)."""
    r = a.get("reserva")
    return r if r and r not in ("None", "L_Hub") and "Hub" not in str(r) else None


def por_reserva(abates, fn):
    """{reserva: fn(abates daquela reserva)} só das reservas que têm abate."""
    grupos = {}
    for a in abates:
        r = reserva_de(a)
        if r:
            grupos.setdefault(r, []).append(a)
    return {r: fn(lst) for r, lst in sorted(grupos.items())}


def _mes(ts):
    return time.strftime("%Y-%m", time.localtime(ts or 0))


def tipo_cao(raca):
    partes = str(raca or "").split(".")
    return partes[2] if len(partes) > 2 and partes[0] == "Companion" and partes[1] == "Type" else None


# ------------------------------------------------------------------ nota de ética (B3)
def etica(abates, feridos_vivos=0):
    """Nota de 0 a 100 da caçada e os descontos. None sem abate (sessão só de observação não conta)."""
    abs_ = [a for a in abates if _valido(a)]
    if not abs_:
        return None
    nota, itens = 100, []

    def menos(v, txt):
        nonlocal nota
        nota -= v
        itens.append({"pts": -v, "texto": txt})
    for a in abs_:
        nome = a.get("especie_nome") or a.get("grupo_nome") or "animal"
        t = int(a.get("tiros") or 1)
        if t > 1:
            menos(min(15, 5 * (t - 1)), f"{nome}: {t} tiros")
        if a.get("vital") is False:
            menos(10, f"{nome}: tiro fora de órgão vital")
        s = a.get("segundos_ate_morte")
        if isinstance(s, (int, float)) and s > 30:
            menos(5, f"{nome}: levou {int(s)} s para morrer")
        if a.get("calibre_compativel") is False:
            menos(10, f"{nome}: calibre fora do indicado")
        if not _tem_licenca(a):
            menos(15, f"{nome}: sem licença")
        if a.get("multa_fiscal"):
            menos(20, f"{nome}: multa do fiscal")
    if feridos_vivos:
        menos(15 * int(feridos_vivos), f"{feridos_vivos} animal ferido que fugiu" if feridos_vivos == 1 else f"{feridos_vivos} animais feridos que fugiram")
    nota = max(0, nota)
    return {"nota": nota, "limpa": nota >= 90, "abates": len(abs_), "itens": itens[:12]}


# ------------------------------------------------------------------ diário da caçada (B5)
def _hora_txt(h):
    if not isinstance(h, (int, float)):
        return None
    hh, mm = int(h) % 24, int(round((h - int(h)) * 60)) % 60
    return f"{hh}h{mm:02d}"


def _periodo(h):
    if not isinstance(h, (int, float)):
        return ""
    h = h % 24
    return "de madrugada" if h < 5 else "ao amanhecer" if h < 8 else "de manhã" if h < 12 else "à tarde" if h < 17 else \
        "ao entardecer" if h < 19.5 else "à noite"


def diario(resumo, abates, reserva_nome=None, nota=None, recordes_novos=()):
    """Relato curto da caçada, em texto, com frases prontas. Nada de internet nem de IA."""
    abs_ = [a for a in abates if _valido(a)]
    lugar = f" no {reserva_nome}" if reserva_nome else ""
    minutos = int((resumo or {}).get("minutos") or 0)
    partes = []
    if not abs_:
        partes.append(f"Saí{lugar} por {minutos} minutos e voltei sem atirar.")
        av = (resumo or {}).get("avistados") or 0
        if av:
            partes.append(f"Marquei {av} {'animal' if av == 1 else 'animais'} no binóculo.")
    else:
        h0 = abs_[0].get("hora_jogo")
        partes.append(f"Caçada de {minutos} minutos{lugar}, começando {_periodo(h0)}." if h0 is not None
                      else f"Caçada de {minutos} minutos{lugar}.")
        if all(a.get("raiz") is True for a in abs_):
            partes.append("No modo raiz: sem os bichos no mapa do app.")
        melhor = max(abs_, key=lambda a: (a.get("pontos_trofeu") or 0, a.get("peso_kg") or 0))
        for a in abs_[:4]:
            nome = (a.get("especie_nome") or a.get("grupo_nome") or "animal").lower()
            sexo = (a.get("sexo_nome") or "").lower()
            sexo = f" {sexo}" if sexo in ("macho", "fêmea") else ""
            frase = f"Abati um {nome}{sexo}"
            if isinstance(a.get("distancia_m"), (int, float)):
                frase += f" a {round(a['distancia_m'])} m"
            if a.get("arma_nome"):
                frase += f" com o {a['arma_nome']}"
            hr = _hora_txt(a.get("hora_jogo"))
            if hr:
                frase += f", às {hr}"
            tiros = int(a.get("tiros") or 1)
            frase += ", num tiro só" if tiros == 1 else f", em {tiros} tiros"
            if a.get("vital"):
                orgs = [o for o in (a.get("orgaos_nome") or []) if o not in ("Carne", "Osso", "Costelas")]
                if orgs:
                    frase += f" ({orgs[0].lower()})"
            caes = [x["nome"] for x in missoes.caes_do_abate(a) if x.get("nome")]
            if caes:
                frase += f"; o {caes[0]} estava junto" if len(caes) == 1 else f"; {', '.join(caes[:-1])} e {caes[-1]} estavam junto"
            partes.append(frase + ".")
        if len(abs_) > 4:
            partes.append(f"E mais {len(abs_) - 4} {'abate' if len(abs_) - 4 == 1 else 'abates'}.")
        m = MED_NOME.get(melhor.get("medalha_nivel"))
        if melhor.get("pontos_trofeu"):
            pts = str(round(melhor["pontos_trofeu"], 1)).replace(".", ",")
            partes.append(f"O melhor foi o {(melhor.get('especie_nome') or 'animal').lower()}, com {pts} pontos{f' ({m})' if m else ''}.")
    for r in list(recordes_novos)[:2]:
        partes.append(f"Recorde novo: {r}.")
    if nota is not None:
        partes.append("Caçada limpa." if nota.get("limpa") else f"Nota de ética: {nota['nota']}.")
    cred = (resumo or {}).get("creditos")
    if isinstance(cred, (int, float)) and cred:
        partes.append(f"Saldo da caçada: {'+' if cred > 0 else '−'}${abs(int(cred)):,}".replace(",", ".") + ".")
    return " ".join(partes)


# ------------------------------------------------------------------ estatísticas por arma (C3)
def armas(abates, nomes=None, disparos=None):
    """nomes: {id da arma: nome da loja do jogo} (jogo_dados.json); sem ele, o nome técnico limpo.
    disparos: {id da arma: {"n": balas gastas, "desde": ts}} (13/12, contado pela munição da mochila)."""
    nomes = nomes or {}
    disparos = disparos or {}
    por = {}
    for a in abates:
        if not _valido(a) or not a.get("arma"):
            continue
        k = a["arma"]                      # 09/12: pela arma (abates antigos não têm o nome bonito)
        e = por.setdefault(k, {"arma": nomes.get(k) or a["arma"].replace("ID_", "").replace("_", " "), "abates": 0, "dist": [], "um_tiro": 0, "vital": 0, "com_vital": 0, "especies": set(), "abates_desde": 0, "id": k})
        e["abates"] += 1
        dp = disparos.get(k)
        if dp and (a.get("ts") or 0) >= (dp.get("desde") or 0):
            e["abates_desde"] += 1
        if a.get("arma_nome") and not nomes.get(k):
            e["arma"] = a["arma_nome"]
        if isinstance(a.get("distancia_m"), (int, float)) and a["distancia_m"] > 0:
            e["dist"].append(a["distancia_m"])
        if int(a.get("tiros") or 1) == 1:
            e["um_tiro"] += 1
        if a.get("vital") is not None:
            e["com_vital"] += 1
            e["vital"] += 1 if a.get("vital") else 0
        e["especies"].add(a.get("especie_nome") or a.get("grupo_nome"))
    saida = []
    for e in por.values():
        n = e["abates"]
        saida.append({"arma": e["arma"], "abates": n,
                      "dist_media": round(sum(e["dist"]) / len(e["dist"])) if e["dist"] else None,
                      "dist_max": round(max(e["dist"])) if e["dist"] else None,
                      "um_tiro_pct": round(100 * e["um_tiro"] / n),
                      "vital_pct": round(100 * e["vital"] / e["com_vital"]) if e["com_vital"] else None,
                      "especies": len([x for x in e["especies"] if x]),
                      **_balas(disparos.get(e["id"]), e["abates_desde"])})
    saida.sort(key=lambda e: -e["abates"])
    # arma de confiança: pelo menos 5 abates, a que mais acerta órgão vital (empate: mais abates)
    cands = [e for e in saida if e["abates"] >= 5 and e["vital_pct"] is not None]
    if cands:
        max(cands, key=lambda e: (e["vital_pct"], e["um_tiro_pct"], e["abates"]))["confianca"] = True
    return saida


def _balas(dp, abates):
    """Balas gastas por abate desde que o app começou a contar (lista da caçada, item 5)."""
    if not dp or not dp.get("n"):
        return {}
    return {"disparos": dp["n"], "disparos_desde": dp.get("desde"),
            "balas_por_abate": round(dp["n"] / abates, 1) if abates else None}


# ------------------------------------------------------------------ desafios (C2): regras do jogo
METRICAS = {"pontos": "pontos de troféu", "peso": "peso (kg)", "distancia": "distância do tiro (m)"}


def valor_desafio(a, regra):
    """Quanto o abate vale no desafio, ou None se não vale pelas regras do jogo: a espécie (e a reserva, o sexo e a
    arma, se o desafio pedir), com licença, calibre indicado pelo jogo e sem multa do fiscal."""
    if not _valido(a) or (a.get("especie") or a.get("especie_jogo")) != regra.get("especie"):
        return None
    if regra.get("reserva") and a.get("reserva") != regra["reserva"]:
        return None
    if regra.get("sexo") in ("macho", "fêmea") and not (a.get("sexo_nome") or "").lower().startswith(regra["sexo"]):
        return None
    if not _tem_licenca(a) or a.get("calibre_compativel") is False or a.get("multa_fiscal"):
        return None
    v = {"pontos": a.get("pontos_trofeu"), "peso": a.get("peso_kg"), "distancia": a.get("distancia_m")}.get(regra.get("metrica"))
    return round(float(v), 2) if isinstance(v, (int, float)) and v > 0 else None


TIROS_PELO_PONTO = {30: 1, 20: 2, 10: 3, 0: 4}      # NeededShots do jogo: 30 com 1 tiro, 20 com 2, 10 com 3, zero com 4+


def abate_do_save(x, nome_especie=None):
    """09/12 16h13 (usuário: "teria como puxar do save?"): um abate da carreira que só está no save (de antes do app)
    no formato dos abates do app. O save guarda espécie, sexo, idade, peso e a pontuação do jogo; NÃO guarda data, arma
    nem distância (esses abates ficam fora da liga do mês, do tiro mais longo e das estatísticas por arma).
    Pontos de troféu = soma dos itens do animal (conferido em 121 abates que estão nos dois: bateu em todos)."""
    p = x.get("pontuacao") or {}
    animal = p.get("animal") or []
    caca = {n: v for n, v, *_r in (p.get("caca") or [])}
    tiros = TIROS_PELO_PONTO.get(int(round(caca["NeededShots"]))) if "NeededShots" in caca else None
    area = str(x.get("area") or "")
    res = "Colorado_BlockOut" if "Colorado" in area else "Texas_a" if "Texas" in area else None
    nome = (nome_especie(x.get("especie")) if nome_especie else None) or x.get("especie")
    return {"tipo": "abate", "do_save": True, "id": x.get("id"), "ts": None, "especie": x.get("especie"), "especie_nome": nome,
            "sexo": x.get("sexo") if x.get("sexo") in (0, 1) else None,
            "sexo_nome": {0: "Macho", 1: "Fêmea"}.get(x.get("sexo")), "peso_kg": x.get("peso_kg"), "idade_dias": x.get("idade_dias"),
            "faixa_idade": x.get("faixa_idade"), "reserva": res, "potencial": x.get("potencial"),
            "pontos_trofeu": round(sum(v for _n, v in animal), 1) if animal else None,
            "tiros": tiros, "vital": (caca["ShotPlacement"] >= 20) if "ShotPlacement" in caca else None,
            "calibre_compativel": (caca["Caliber"] > 0) if "Caliber" in caca else None,
            "pontuacao": {"caca": [{"item": n, "pts": v} for n, v in caca.items()]}}



def tag_por_nome(nome):
    """Tag do jogo a partir do nome em português (o placar de versões antigas só manda o nome; a silhueta precisa da tag)."""
    if not nome:
        return None
    try:
        import especies
    except Exception:
        return None
    for t, n in especies.TITULOS_JOGO.items():
        if n == nome:
            return t
    for k, n in especies.NOMES_PT.items():
        if n == nome:
            return "Animals.Types." + k
    return None


def _por_tag_maior(linhas):
    """Completa a tag do maior troféu de cada linha do placar (geral, mês e cada reserva) quando ela não veio."""
    for x in linhas:
        for c in ("geral", "mensal"):
            nums = x.get(c) or {}
            for n in [nums, *((nums.get("por_reserva") or {}).values())]:
                m = n.get("maior") if isinstance(n, dict) else None
                if isinstance(m, dict) and not m.get("tag"):
                    m["tag"] = tag_por_nome(m.get("especie"))

class Progresso:
    CAO_ACOES = {5: "buscas", 16: "acuados", 19: "rastreios", 21: "procuras", 22: "tocadas", 23: "levantadas"}
    CAO_ACOES_NOME = {"buscas": "buscas", "acuados": "bichos acuados", "rastreios": "rastreios", "procuras": "procuras",
                      "tocadas": "caças tocadas", "levantadas": "caças levantadas", "abates": "abates com ele junto"}
    CAO_ACOES_UM = {"buscas": "busca", "acuados": "bicho acuado", "rastreios": "rastreio", "procuras": "procura",
                    "tocadas": "caça tocada", "levantadas": "caça levantada", "abates": "abate com ele junto"}
    CAO_MARCOS = (1, 10, 50, 100)

    # -------------------------------------------------------------- abates de antes do app (do save)
    def abates_so_no_save(self):
        """Os abates do save (carreira toda) que o histórico do app não tem, já no formato do app (abate_do_save)."""
        import populacao
        base = populacao.ABATES_SAVE
        cache = self.__dict__.get("_abates_so_save")
        n_app = len(self.dados.get("abates") or [])
        if cache and cache[0] is base and cache[1] == (len(base), n_app):
            return cache[2]
        ids_app = {a.get("id") for a in self.dados.get("abates") or []}
        try:
            from especies import nome_especie
        except Exception:
            nome_especie = None
        lst = []
        for x in base:
            if x.get("id") in ids_app or not x.get("especie"):
                continue
            a = abate_do_save(x, nome_especie)
            try:
                a["idade_classe"] = self.classe_idade(a)
            except Exception:
                pass
            lst.append(a)
        self.__dict__["_abates_so_save"] = (base, (len(base), n_app), lst)
        return lst

    def abates_carreira(self):
        """Histórico do app + os abates de antes do app que estão no save (sem data, arma nem distância)."""
        return list(self.dados.get("abates") or []) + self.abates_so_no_save()

    # 22/12: os abates do começo (o mod ainda não lia os pontos) têm a pontuação no save; sem isso o recorde saía errado
    # (carneiro 403029, 223,9 pts, ficava de fora e a ficha dizia que 182,4 era o recorde).
    def com_pontos(self, a):
        """O abate com os pontos de troféu: os dele ou, se faltarem, a soma dos itens do animal no save (cópia)."""
        if a.get("pontos_trofeu") or a.get("do_save"):
            return a
        animal = (self._pontos_save().get(a.get("id")) or {}).get("animal") or []
        pts = sum(x[1] or 0 for x in animal)
        return dict(a, pontos_trofeu=round(pts, 1)) if pts else a

    def recordes_por_especie(self):
        """{(espécie, reserva): {pontos, id, ts, peso_kg, n, do_save}}: o maior troféu da carreira, para a ficha do abate."""
        saida = {}
        for a in self.abates_carreira():
            e = a.get("especie_nome") or a.get("grupo_nome")
            if not _valido(a) or not e:
                continue
            a = self.com_pontos(a)
            p = a.get("pontos_trofeu")
            if not isinstance(p, (int, float)) or p <= 0:
                continue
            r = saida.setdefault((e, reserva_de(a)), {"pontos": 0, "n": 0})
            r["n"] += 1
            if p > r["pontos"]:
                r.update({"pontos": p, "id": a.get("id"), "ts": a.get("ts"), "peso_kg": a.get("peso_kg"), "do_save": bool(a.get("do_save"))})
        return saida

    # -------------------------------------------------------------- ficha de cada cão (A4)
    def contar_caes(self):
        """Chamado junto de vigiar_caes (a cada 2 s): conta quando um cão ENTRA num estado de trabalho."""
        ant = self.__dict__.setdefault("_cao_est_ant", {})
        fichas = self.dados.setdefault("caes_ficha", {})
        for c in self.caes_em_campo():
            nome, k = c.get("nome"), c.get("id") or c.get("nome")
            if not nome or not k:
                continue
            e = c.get("estado")
            antes = ant.get(k)
            ant[k] = e
            acao = self.CAO_ACOES.get(e)
            if acao:                                  # 22/12: quem trabalhou por último (companion.caes_no_abate)
                self.__dict__.setdefault("_cao_trabalhou", {})[nome] = time.time()
            if not acao or antes is None or antes == e:
                continue
            f = fichas.setdefault(nome, {"raca": c.get("raca"), "desde": time.time()})
            f["raca"] = c.get("raca") or f.get("raca")
            f[acao] = int(f.get(acao) or 0) + 1
            self.salvar_pendente = True
            if f[acao] in self.CAO_MARCOS:
                self.avisar(f"{nome}: {f[acao]} {self.CAO_ACOES_NOME[acao] if f[acao] > 1 else self.CAO_ACOES_UM[acao]}.",
                            titulo="Conquista do cão", icone="trilha", card=False)

    def fichas_caes(self):
        abates = [a for a in self.dados.get("abates") or [] if _valido(a)]
        fichas = dict(self.dados.get("caes_ficha") or {})
        por_nome = {}
        for a in abates:
            for x in missoes.caes_do_abate(a):
                n = x.get("nome")
                if not n:
                    continue
                p = por_nome.setdefault(n, {"abates": 0, "raca": x.get("raca"), "especies": {}})
                p["abates"] += 1
                e = a.get("especie_nome") or a.get("grupo_nome")
                if e:
                    p["especies"][e] = p["especies"].get(e, 0) + 1
        em_campo = {c.get("nome") for c in self.caes_em_campo()}
        saida = []
        for nome in sorted(set(fichas) | set(por_nome), key=lambda n: -(por_nome.get(n, {}).get("abates") or 0)):
            f, p = fichas.get(nome) or {}, por_nome.get(nome) or {}
            cont = {k: int(f.get(k) or 0) for k in self.CAO_ACOES.values()}
            cont["abates"] = p.get("abates", 0)
            conq = []
            for k, v in cont.items():
                if not v:
                    continue
                nome_ = self.CAO_ACOES_NOME[k]
                conq += [{"nome": f"{m} {nome_ if m > 1 else self.CAO_ACOES_UM[k]}", "feita": True} for m in self.CAO_MARCOS if v >= m]
                prox = next((m for m in self.CAO_MARCOS if m > v), None)
                if prox:
                    conq.append({"nome": f"{prox} {nome_}", "feita": False, "falta": prox - v})
            saida.append({"nome": nome, "raca": f.get("raca") or p.get("raca"), "tipo": tipo_cao(f.get("raca") or p.get("raca")),
                          "agora": nome in em_campo, "contadores": cont,
                          "especies": sorted(p.get("especies", {}).items(), key=lambda t: -t[1])[:5], "conquistas": conq})
        return saida

    # -------------------------------------------------------------- recordes (B6)
    def nivel_medalha(self, a):
        """A medalha do jogo (1 bronze … 4 platina): a que veio no abate ou, sem ela (abates de antes do app, do save),
        pelos pontos de troféu e a tabela de medalhas da espécie (jogo_dados.json)."""
        n = a.get("medalha_nivel")
        if isinstance(n, int) and n > 0:
            return n
        pts = a.get("pontos_trofeu")
        esp = a.get("especie") or a.get("especie_jogo")
        if not esp or not isinstance(pts, (int, float)):
            return None
        tab = self.__dict__.setdefault("_med_completa", {})
        femea = a.get("sexo") == 1 or a.get("sexo_nome") == "Fêmea"     # 16/12: a fêmea tem tabela própria (14/12)
        ch = (esp, femea)
        if ch not in tab:
            try:
                e = self.dados_especie_jogo(esp) or {}
                med = {k.split(".")[-1]: v for k, v in ((femea and e.get("medalhas_femea")) or e.get("medalhas") or {}).items()}
            except Exception:
                med = {}
            tab[ch] = [(4, med.get("Platinum") or med.get("Diamond")), (3, med.get("Gold")), (2, med.get("Silver")), (1, med.get("Bronze"))]
        for nivel, minimo in tab[ch]:
            if isinstance(minimo, (int, float)) and pts >= minimo:
                return nivel
        if not any(isinstance(m, (int, float)) for _n, m in tab[ch]):      # sem a tabela completa: só ouro/platina
            med = self.medalhas_especie(esp, 1 if femea else 0)
            if med:
                return 4 if pts >= med[1] else 3 if pts >= med[0] else None
        return None

    def nome_da_arma(self, id_):
        """22/12: o abate guarda o código do jogo (ID_Browning_BAR...); no texto vai o nome da loja."""
        for c in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []:
            if c.get("nome") and (c.get("item") or "").split(":")[-1] == id_:
                return c["nome"]
        return id_.replace("ID_", "").removesuffix("_C").replace("_", " ")

    def recordes_novos(self, ab, anteriores):
        """Os recordes que o abate quebrou (frases curtas). Sem histórico da espécie/arma, não é recorde."""
        if not _valido(ab):
            return []
        esp = ab.get("especie_nome") or ab.get("grupo_nome")
        msgs = []
        res = reserva_de(ab)          # 09/12 17h09: recorde da espécie naquela reserva
        try:
            import extras
            onde = f" no {extras.nome_mapa(res)}" if res else ""
        except Exception:
            onde = ""
        mesmos = [self.com_pontos(a) for a in anteriores if _valido(a) and (a.get("especie_nome") or a.get("grupo_nome")) == esp and reserva_de(a) == res]
        if mesmos:
            p = ab.get("pontos_trofeu")
            antes_p = max((a.get("pontos_trofeu") or 0 for a in mesmos), default=0)
            if isinstance(p, (int, float)) and p > antes_p > 0:
                msgs.append(f"maior {esp.lower()}{onde} em troféu ({str(round(p, 1)).replace('.', ',')} pts; antes {str(round(antes_p, 1)).replace('.', ',')})")
            kg = ab.get("peso_kg")
            antes_kg = max((a.get("peso_kg") or 0 for a in mesmos), default=0)
            if isinstance(kg, (int, float)) and kg > antes_kg > 0:
                msgs.append(f"{esp.lower()} mais pesado{onde} ({str(round(kg, 1)).replace('.', ',')} kg)")
        if self.nivel_medalha(ab) == 4 and not any(self.nivel_medalha(a) == 4 for a in mesmos):
            msgs.append(f"primeira platina de {esp.lower()}{onde}")
        arma = ab.get("arma_nome") or ab.get("arma")
        d = ab.get("distancia_m")
        if arma and isinstance(d, (int, float)):
            da = [a.get("distancia_m") or 0 for a in anteriores if _valido(a) and (a.get("arma_nome") or a.get("arma")) == arma]
            if da and d > max(da) > 0:
                msgs.append(f"tiro mais longo com o {self.nome_da_arma(arma)} ({round(d)} m)")
        return msgs

    def progresso_abate(self, ab):
        """Depois de guardar o abate: recordes novos (aviso só em texto) e o placar a enviar de novo."""
        anteriores = self.dados["abates"][:-1] if self.dados["abates"] and self.dados["abates"][-1] is ab else self.dados["abates"]
        msgs = self.recordes_novos(ab, list(anteriores) + self.abates_so_no_save())
        if msgs:
            ab["recordes"] = msgs
            se = getattr(self, "sessao", None)
            if se is not None:
                se.setdefault("recordes", []).extend(msgs)
            self.avisar("Recorde: " + "; ".join(msgs) + ".", titulo="Recorde pessoal", icone="trilha", card=False)
        self._placar_mudou = True

    def recordes_pessoais(self):
        abs_ = [self.com_pontos(a) for a in self.abates_carreira() if _valido(a)]
        esp = {}
        for a in abs_:
            e = a.get("especie_nome") or a.get("grupo_nome")
            if not e:
                continue
            res = reserva_de(a)                   # 09/12 17h09: um recorde por espécie em cada reserva
            r = esp.setdefault((e, res), {"especie": e, "tag": a.get("especie") or a.get("especie_jogo"), "grupo": a.get("grupo"),
                                   "reserva": res, "abates": 0, "pontos": None, "pontos_ts": None, "peso": None,
                                   "peso_ts": None, "platina_ts": None, "platina": False, "medalha": None,
                                   "pontos_save": False, "peso_save": False})
            r["abates"] += 1
            p, kg, n = a.get("pontos_trofeu"), a.get("peso_kg"), self.nivel_medalha(a)
            if isinstance(p, (int, float)) and p > (r["pontos"] or 0):
                r["pontos"], r["pontos_ts"], r["medalha"], r["pontos_save"] = round(p, 1), a.get("ts"), MED_NOME.get(n), bool(a.get("do_save"))
            if isinstance(kg, (int, float)) and kg > (r["peso"] or 0):
                r["peso"], r["peso_ts"], r["peso_save"] = round(kg, 1), a.get("ts"), bool(a.get("do_save"))
            if n == 4:
                r["platina"] = True
                if a.get("ts") and (not r["platina_ts"] or a["ts"] < r["platina_ts"]):
                    r["platina_ts"] = a["ts"]
        return sorted(esp.values(), key=lambda r: (-(r["pontos"] or 0), r["especie"], r["reserva"] or ""))

    # -------------------------------------------------------------- sessão: nota de ética e diário (B3, B5)
    def fechar_sessao_progresso(self, r, se):
        """Chamado ao fechar a sessão (com o resumo r): nota de ética, sequência de caçadas limpas e o diário."""
        abs_ = self.dados["abates"][se.get("abates_ini", len(self.dados["abates"])):]
        nota = etica(abs_, ((r or {}).get("precisao") or {}).get("feridos_vivos") or 0)
        if nota:
            r["etica"] = nota
            seq = self.dados.get("etica_seq") or {"atual": 0, "melhor": 0}
            seq["atual"] = seq["atual"] + 1 if nota["limpa"] else 0
            seq["melhor"] = max(seq["melhor"], seq["atual"])
            self.dados["etica_seq"] = seq
            if nota["limpa"] and seq["atual"] in (3, 10, 25):
                self.avisar(f"{seq['atual']} caçadas limpas seguidas.", titulo="Conquista", icone="trilha", card=False)
        res = se.get("reserva")
        try:
            import extras
            nome_res = extras.nome_mapa(res) if res else None
        except Exception:
            nome_res = None
        texto = diario(r, abs_, nome_res, nota, se.get("recordes") or ())
        d = self.dados.setdefault("diario_cacadas", [])
        d.append({"ts": se.get("visto") or time.time(), "inicio": se.get("inicio"), "reserva": res, "texto": texto,
                  "nota": (nota or {}).get("nota"), "limpa": (nota or {}).get("limpa"), "abates": len([a for a in abs_ if _valido(a)])})
        del d[:-120]
        self._placar_mudou = True

    def progresso_pagina(self):
        """Tudo da aba Recordes, do Diário, da ficha dos cães e do casarão de uma vez (só leitura, dados locais)."""
        nomes = {}
        for c in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []:
            ch = (c.get("item") or "").split(":")[-1]
            if ch and c.get("nome"):
                nomes[ch] = c["nome"]
        return {"recordes": self.recordes_pessoais(), "armas": armas(self.dados.get("abates") or [], nomes, self.dados.get("disparos")),
                "diario": self.diario_lista(), "etica_seq": self.dados.get("etica_seq") or {"atual": 0, "melhor": 0},
                "caes": self.fichas_caes(), "casarao": self.casarao(), "imersao": self.cfg.get("imersao") is True,
                "especies_desafio": self.especies_desafio(), "metricas": METRICAS, "recordes_tiro": self.recordes_tiro()}

    def diario_lista(self):
        return list(reversed(self.dados.get("diario_cacadas") or []))[:60]

    # -------------------------------------------------------------- casarão (B1): sugestão, só no app
    def casarao(self):
        import populacao
        abs_ = [a for a in self.abates_carreira() if _valido(a) and a.get("id") is not None]
        no_estande = set(populacao.EMPALHADOS_SAVE)
        melhor_esp = {}
        for a in abs_:
            e = a.get("especie_nome") or a.get("grupo_nome")
            if e and (a.get("pontos_trofeu") or 0) > (melhor_esp.get(e, {}).get("pontos_trofeu") or 0):
                melhor_esp[e] = a
        urg = {str((m.get("cond") or {}).get("alvo_id")) for m in self.dados.get("missoes") or [] if m.get("urgente")}

        def item(a, motivos=None):
            return {"id": a.get("id"), "especie": a.get("especie_nome") or a.get("grupo_nome"), "tag": a.get("especie") or a.get("especie_jogo"),
                    "grupo": a.get("grupo"), "sexo": a.get("sexo_nome"),
                    "pontos": round(a["pontos_trofeu"], 1) if isinstance(a.get("pontos_trofeu"), (int, float)) else None,
                    "medalha": MED_NOME.get(self.nivel_medalha(a)), "classe": a.get("idade_classe"), "ts": a.get("ts"),
                    "reserva": a.get("reserva"), "acao": a.get("acao_nome"), "motivos": motivos or []}
        expostos = [item(a) for a in abs_ if a["id"] in no_estande]
        cands = []
        for a in abs_:
            if a["id"] in no_estande or (a.get("acao_nome") or "").startswith("Vendido") or a.get("acao_nome") == "Descartado":
                continue
            mot, peso = [], 0
            n = self.nivel_medalha(a)
            if n == 4:
                mot.append("platina")
                peso += 100
            elif n == 3:
                mot.append("ouro")
                peso += 40
            if a.get("lendario"):
                mot.append("pelagem rara")
                peso += 60
            if a.get("idade_classe") == "Veterano":
                mot.append("veterano")
                peso += 20
            e = a.get("especie_nome") or a.get("grupo_nome")
            if melhor_esp.get(e) is a:
                mot.append(f"o seu maior {str(e).lower()}")
                peso += 30
            if str(a.get("id")) in urg:
                mot.append("missão urgente do Earl")
                peso += 50
            if peso >= 50:
                cands.append((peso, a, mot))
        cands.sort(key=lambda t: (-t[0], -(t[1].get("pontos_trofeu") or 0)))
        trocas = []
        for e, melhor in melhor_esp.items():
            exp = [a for a in abs_ if a["id"] in no_estande and (a.get("especie_nome") or a.get("grupo_nome")) == e]
            if exp and melhor["id"] not in no_estande and all((x.get("pontos_trofeu") or 0) < (melhor.get("pontos_trofeu") or 0) for x in exp):
                pior = min(exp, key=lambda x: x.get("pontos_trofeu") or 0)
                trocas.append({"especie": e, "exposto": item(pior), "melhor": item(melhor)})
        return {"expostos": sorted(expostos, key=lambda x: -(x["pontos"] or 0)), "sugestoes": [item(a, m) for _p, a, m in cands[:10]],
                "trocas": trocas[:6], "save_lido": bool(populacao.ABATES_SAVE)}

    # -------------------------------------------------------------- placar (B2 + C1) e desafios (C2)
    def placar_ativo(self):
        a = self.cfg.get("placar_aceite") or {}
        return bool(a.get("ts")) and a.get("termo") == TERMO_PLACAR and bool(self.cfg.get("placar_apelido"))

    def _numeros_placar(self, abates):
        abs_ = [a for a in abates if _valido(a)]
        meds = [self.nivel_medalha(a) for a in abs_]
        maior = max(abs_, key=lambda a: a.get("pontos_trofeu") or 0, default=None)
        dist = [a.get("distancia_m") for a in abs_ if isinstance(a.get("distancia_m"), (int, float))]
        limpos = sum(1 for a in abs_ if int(a.get("tiros") or 1) == 1 and a.get("vital"))
        raiz = [a for a in abs_ if a.get("raiz") is True]
        return {"pontos": sum(LIGA_PONTOS.get(n, 0) for n in meds) + limpos - 3 * sum(1 for a in abs_ if a.get("multa_fiscal")),
                "abates": len(abs_), "raiz": len(raiz),
                "pontos_raiz": sum(LIGA_PONTOS.get(self.nivel_medalha(a), 0) for a in raiz)
                + sum(1 for a in raiz if int(a.get("tiros") or 1) == 1 and a.get("vital")), "platinas": meds.count(4), "ouros": meds.count(3),
                "veteranos": sum(1 for a in abs_ if a.get("idade_classe") == "Veterano"), "limpos": limpos,
                "especies": len({a.get("especie_nome") or a.get("grupo_nome") for a in abs_}),
                "maior": {"especie": maior.get("especie_nome") or maior.get("grupo_nome"), "tag": maior.get("especie") or maior.get("especie_jogo"),
                          "pontos": round(maior["pontos_trofeu"], 1)}
                if maior and maior.get("pontos_trofeu") else None,
                "tiro_max": round(max(dist)) if dist else None}

    def numeros_placar(self):
        abates = self.dados.get("abates") or []
        mes = _mes(time.time())
        carreira = self.abates_carreira()
        geral = self._numeros_placar(carreira)     # 09/12 16h13: com os abates de antes do app (save)
        geral["do_save"] = len(self.abates_so_no_save())
        geral["por_reserva"] = por_reserva(carreira, self._numeros_placar)       # 09/12 17h09: separado por reserva
        seq = self.dados.get("etica_seq") or {}
        notas = [x.get("nota") for x in (self.dados.get("diario_cacadas") or [])[-20:] if isinstance(x.get("nota"), (int, float))]
        geral["etica_media"] = round(sum(notas) / len(notas)) if notas else None
        geral["limpas_seguidas"] = seq.get("melhor") or 0
        do_mes = [a for a in abates if _mes(a.get("ts")) == mes]
        mensal = self._numeros_placar(do_mes)
        mensal["por_reserva"] = por_reserva(do_mes, self._numeros_placar)
        return mes, geral, mensal

    def placar_aceitar(self, apelido, aceito):
        apelido = " ".join(str(apelido or "").split())[:24]
        if not aceito:
            return {"ok": False, "erro": "Para entrar no placar é preciso aceitar."}
        if len(apelido) < 2:
            return {"ok": False, "erro": "Escolha um apelido com pelo menos 2 letras."}
        self.cfg["placar_apelido"] = apelido
        self.cfg["placar_aceite"] = {"ts": time.time(), "termo": TERMO_PLACAR}
        self._salvar_cfg()
        self._placar_enviado = None
        threading.Thread(target=self.placar_enviar, kwargs={"forcar": True}, daemon=True).start()
        return {"ok": True}

    def placar_sair(self):
        inst, tok = relatos.identidade(self.cfg, self._salvar_cfg)
        try:
            # os desafios lançados por ele levam o apelido: saem antes (só o criador pode apagar o dele)
            for d in relatos._post("/rpc/hs3_desafios_ler", {"p_instalacao": inst}) or []:
                if isinstance(d, dict) and d.get("meu"):
                    relatos._post("/rpc/hs3_desafio_apagar", {"p_instalacao": inst, "p_token": tok, "p_desafio": d["id"]})
            relatos._post("/rpc/hs3_placar_sair", {"p_instalacao": inst, "p_token": tok})
        except Exception:
            return {"ok": False, "erro": "Sem internet agora: não deu para apagar os seus dados do placar. Tente de novo."}
        self.cfg.pop("placar_aceite", None)
        self._salvar_cfg()
        self._placar_cache = None
        return {"ok": True}

    def placar_enviar(self, forcar=False):
        """Manda os números (no máximo a cada 10 min, ou logo depois de um abate) e as marcas dos desafios abertos.
        Só com o aceite do jogador. Roda numa linha à parte (rede)."""
        if not self.placar_ativo():
            return
        agora = time.time()
        desde = agora - (getattr(self, "_placar_env_em", 0) or 0)
        mudou = getattr(self, "_placar_mudou", True)
        if not forcar and not ((mudou and desde >= 90) or desde >= 1800):
            return
        self._placar_env_em, self._placar_mudou = agora, False
        inst, tok = relatos.identidade(self.cfg, self._salvar_cfg)
        mes, geral, mensal = self.numeros_placar()
        try:
            r = relatos._post("/rpc/hs3_placar_enviar", {"p_instalacao": inst, "p_token": tok, "p_apelido": self.cfg["placar_apelido"],
                                                          "p_geral": geral, "p_mes": mes, "p_mensal": mensal, "p_versao": str(getattr(self, "VERSAO_APP", "?"))})
            if r not in ("ok", "cedo"):
                print("placar:", r)
            self.desafios_enviar(inst, tok)
        except Exception as e:
            print("placar: sem envio", repr(e)[:120])
            self._placar_mudou = True

    def placar(self):
        if not self.placar_ativo():
            return {"ok": True, "ativo": False, "apelido_sugerido": self.cfg.get("placar_apelido") or (self.estado or {}).get("jogador") or ""}
        c = getattr(self, "_placar_cache", None)
        if c and time.time() - c[0] < 60:
            return c[1]
        inst, _tok = relatos.identidade(self.cfg, self._salvar_cfg)
        mes = _mes(time.time())
        try:
            linhas = relatos._post("/rpc/hs3_placar_ler", {"p_instalacao": inst, "p_mes": mes}) or []
        except Exception:
            return {"ok": False, "ativo": True, "erro": "Sem internet agora: o placar volta quando a conexão voltar."}
        def tabela(campo, res=None):
            t = []
            for x in linhas:
                nums = x.get(campo) or {}
                if res:
                    nums = (nums.get("por_reserva") or {}).get(res) or {}
                if nums:
                    t.append({"apelido": x["apelido"], "eu": x.get("eu"), **{k: v for k, v in nums.items() if k != "por_reserva"}})
            return sorted(t, key=lambda x: (-(x.get("pontos") or 0), -(x.get("platinas") or 0), -(x.get("abates") or 0)))
        _por_tag_maior(linhas)
        reservas = sorted({r for x in linhas for c in ("geral", "mensal") for r in ((x.get(c) or {}).get("por_reserva") or {})})
        r = {"ok": True, "ativo": True, "apelido": self.cfg.get("placar_apelido"), "mes": mes,
             "liga": tabela("mensal"), "geral": tabela("geral"), "jogadores": len(linhas), "reservas": reservas,
             "por_reserva": {res: {"liga": tabela("mensal", res), "geral": tabela("geral", res)} for res in reservas}}
        self._placar_cache = (time.time(), r)
        return r

    # desafios
    def desafios(self):
        if not self.placar_ativo():
            return {"ok": True, "ativo": False, "lista": []}
        inst, _tok = relatos.identidade(self.cfg, self._salvar_cfg)
        try:
            lst = relatos._post("/rpc/hs3_desafios_ler", {"p_instalacao": inst}) or []
        except Exception:
            return {"ok": False, "ativo": True, "erro": "Sem internet agora.", "lista": []}
        agora = time.time()
        lst = [d for d in lst if isinstance(d, dict)] if isinstance(lst, list) else []
        for d in lst:
            d["aberto"] = _ts(d.get("fim")) > agora
            d["metrica_nome"] = METRICAS.get((d.get("regra") or {}).get("metrica"))
            d["minha"] = self._melhor_no_desafio(d)
        return {"ok": True, "ativo": True, "lista": lst}

    def _melhor_no_desafio(self, d):
        regra, ini, fim = d.get("regra") or {}, _ts(d.get("inicio")), _ts(d.get("fim"))
        melhor = None
        for a in self.dados.get("abates") or []:
            if not (ini <= (a.get("ts") or 0) <= fim):
                continue
            v = valor_desafio(a, regra)
            if v is not None and (melhor is None or v > melhor["valor"]):
                melhor = {"valor": v, "especie": a.get("especie_nome"), "sexo": a.get("sexo_nome"), "ts": a.get("ts"),
                          "medalha": MED_NOME.get(self.nivel_medalha(a)), "raiz": a.get("raiz") is True}
        return melhor

    def desafios_enviar(self, inst, tok):
        try:
            lst = relatos._post("/rpc/hs3_desafios_ler", {"p_instalacao": inst}) or []
        except Exception:
            return
        feitos = self.dados.setdefault("desafios_enviados", {})
        agora = time.time()
        for d in lst if isinstance(lst, list) else []:
            if not isinstance(d, dict) or _ts(d.get("fim")) < agora:
                continue
            m = self._melhor_no_desafio(d)
            if m and m["valor"] > (feitos.get(d["id"]) or 0):
                try:
                    if relatos._post("/rpc/hs3_desafio_entrar", {"p_instalacao": inst, "p_token": tok, "p_desafio": d["id"],
                                                                "p_valor": m["valor"], "p_detalhe": {k: m[k] for k in ("especie", "sexo", "medalha", "raiz")}}):
                        feitos[d["id"]] = m["valor"]
                        self.salvar_pendente = True
                except Exception as e:
                    print("desafio:", repr(e)[:120])

    def desafio_criar(self, corpo):
        if not self.placar_ativo():
            return {"ok": False, "erro": "Entre no placar primeiro (aba Placar)."}
        esp = str(corpo.get("especie") or "")
        met = corpo.get("metrica")
        if met not in METRICAS:
            return {"ok": False, "erro": "Escolha o que vale: pontos de troféu, peso ou distância do tiro."}
        especies = {e["tag"]: e for e in self.especies_desafio()}
        if esp not in especies:
            return {"ok": False, "erro": "Escolha uma espécie do jogo."}
        res = corpo.get("reserva") or None
        if res and res not in especies[esp]["reservas"]:
            return {"ok": False, "erro": "Essa espécie não vive nessa reserva."}
        sexo = corpo.get("sexo") if corpo.get("sexo") in ("macho", "fêmea") else None
        try:
            dias = max(1, min(14, int(corpo.get("dias") or 7)))
        except (TypeError, ValueError):
            dias = 7
        nome = especies[esp]["nome"]
        try:
            import extras
            nome_res = extras.nome_mapa(res) if res else None
        except Exception:
            nome_res = res
        titulo = {"pontos": f"Maior troféu de {nome.lower()}", "peso": f"{nome} mais pesado",
                  "distancia": f"Tiro mais longo em {nome.lower()}"}[met] + (f" ({sexo})" if sexo else "") + (f" no {nome_res}" if nome_res else "")
        regra = {"especie": esp, "especie_nome": nome, "metrica": met, "reserva": res, "reserva_nome": nome_res, "sexo": sexo,
                 "regras": "licença, calibre indicado pelo jogo e sem multa do fiscal"}
        inst, tok = relatos.identidade(self.cfg, self._salvar_cfg)
        try:
            novo = relatos._post("/rpc/hs3_desafio_criar", {"p_instalacao": inst, "p_token": tok, "p_titulo": titulo,
                                                           "p_regra": regra, "p_dias": dias})
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")
            for k in ("no máximo 3 desafios", "entre no placar", "prazo", "regra inválida"):
                if k in msg:
                    return {"ok": False, "erro": {"no máximo 3 desafios": "Você já tem 3 desafios abertos.",
                                                  "entre no placar": "Entre no placar primeiro.", "prazo": "O prazo vai de 1 a 14 dias.",
                                                  "regra inválida": "Regra inválida."}[k]}
            return {"ok": False, "erro": f"O servidor recusou ({e.code})."}
        except Exception:
            return {"ok": False, "erro": "Sem internet agora."}
        return {"ok": True, "id": novo, "titulo": titulo}

    def desafio_apagar(self, id_):
        inst, tok = relatos.identidade(self.cfg, self._salvar_cfg)
        try:
            return {"ok": bool(relatos._post("/rpc/hs3_desafio_apagar", {"p_instalacao": inst, "p_token": tok, "p_desafio": id_}))}
        except Exception:
            return {"ok": False, "erro": "Sem internet agora."}

    def especies_desafio(self):
        """Espécies do jogo que valem para desafio (as que têm medalha de troféu), com as reservas onde vivem."""
        c = getattr(self, "_esp_desafio", None)
        if c is not None:
            return c
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        # 09/12: só as reservas que existem no seu jogo (o jogo já traz arquivos do Alasca, sem mapa jogável): as que têm
        # mapa exportado pelo mod ou abate seu
        jogaveis = {a.get("reserva") for a in self.dados.get("abates") or [] if a.get("reserva")}
        try:
            import os
            jogaveis |= {n[5:-5] for n in os.listdir(self.caminho("")) if n.startswith("mapa_") and n.endswith(".json")}
        except Exception:
            pass
        saida = []
        for e in dados.get("especies") or []:
            tag = e.get("tag") or e.get("especie") or e.get("id")
            if not tag or not str(tag).startswith("Animals.Types.") or not isinstance(e.get("medalhas"), dict) or not e["medalhas"]:
                continue
            try:
                from especies import nome_especie
                nome = nome_especie(tag) or e.get("nome") or tag
            except Exception:
                nome = e.get("nome") or tag
            # reservas: a pasta do mapa de cada licença ('/HS3DefaultMaps/Maps/Colorado/Colorado' → Colorado) casada com
            # o nível que o jogo usa (Colorado_BlockOut, Texas_a)
            pastas = {str(li.get("mapa")).rstrip("/").split("/")[-2].lower() for li in (e.get("licencas") or [])
                      if isinstance(li, dict) and str(li.get("mapa") or "").count("/") >= 2}
            res = sorted(n for n in jogaveis if any(str(n).lower().startswith(p_) for p_ in pastas))
            fim = str(tag).split(".")[-1].lower()            # variedade de uma reserva só (….Colorado, ….Texas)
            if any(str(n).lower().startswith(fim) for n in res):
                res = [n for n in res if str(n).lower().startswith(fim)]
            if not res:
                continue
            saida.append({"tag": tag, "nome": nome, "reservas": res})
        # o mesmo nome em duas variedades (carneiro-selvagem do Texas e do Colorado): diz qual
        vistos = {}
        for x in saida:
            vistos[x["nome"]] = vistos.get(x["nome"], 0) + 1
        for x in saida:
            if vistos[x["nome"]] > 1:
                x["nome"] += f" ({x['tag'].split('.')[-1]})"
        saida.sort(key=lambda x: x["nome"])
        self._esp_desafio = saida
        return saida


def _ts(v):
    """timestamptz do Supabase ('2026-12-09T16:00:00.123+00:00') → segundos."""
    if isinstance(v, (int, float)):
        return float(v)
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0
