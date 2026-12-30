"""Manejo › "Controle populacional" (30/12/2026 20h20, dono: "quantos animais tem de cada espécie, o que deve ser abatido, o que pode ser
abatido, e o que deve ser preservado... uma aba bem mais específica pra isso").

Por mapa e por espécie do censo (o save do jogo), cada animal cai em um lugar só:
  deve       o pior macho adulto de cada bando (o mesmo que a ficha marca ABATER) e, se a espécie passou do normal, o que sobra;
             com a espécie abaixo do normal nada é obrigatório: o pior macho do bando passa para "pode" e é o único que sai;
  pode       quantos ainda saem sem prejuízo: 15% dos machos adultos e 5% das fêmeas adultas por ano de manejo, menos o que já saiu
             (abate que era do plano não gasta essa conta);
  preservar  o resto, com o motivo: melhor macho, jovem, pelagem rara, poucas fêmeas, espécie fechada ou em queda.
"Normal" é o meio (mediana) das contagens que o app guardou, uma por dia. Até 10% para mais ou para menos é normal.
Com a cota do ano gasta, abater fora do plano dá multa pesada, que cresce a cada animal (multa_cota; 30/12 20h42, dono: "podia ter multa pesada").
O jogo repõe animais na virada do ano dos bichos; por isso o plano muda sozinho a cada leitura do save.
"""
import statistics

import censo
import populacao
from especies import grupo_de, nome_especie

FOLGA = 0.10                     # até 10% do normal, para mais ou para menos, está normal
MULTAS = (1000, 2000, 3000)       # 1º, 2º e do 3º animal em diante acima da cota do ano
MIN_FOTOS = 5                    # com menos contagens que isso ainda não há "normal"
MOTIVOS = {"macho": "melhores machos dos bandos", "raro": "pelagem rara", "jovem": "jovens, ainda crescendo", "femea": "fêmeas (a espécie tem poucas)",
           "queda": "a espécie está abaixo do normal", "fechada": "a espécie está fechada", "resto": "mantêm o tamanho da população"}


def normal(reg, especie):
    v = [f["especies"][especie][0] for f in (reg or {}).get("fotos", []) if especie in f.get("especies", {})]
    return round(statistics.median(v)) if len(v) >= MIN_FOTOS else None


def situacao(total, alvo, fechada):
    if fechada:
        return "fechada"
    if not alvo:
        return "normal"
    return "acima" if total > alvo * (1 + FOLGA) and total - alvo >= 2 else "abaixo" if total < alvo * (1 - FOLGA) and alvo - total >= 2 else "normal"


def do_plano(ab):
    """Abate que o plano mandava fazer (não gasta a cota): marcado na hora do abate ou, nos antigos, pela nota de manejo."""
    return bool(ab.get("do_plano")) or any("pior macho do bando" in m for m in (ab.get("nota_manejo") or {}).get("motivos") or [])


def _ficha(a, maior, motivo):
    v = censo.vida_restante(a)
    return {"id": a["id"], "sexo": a["sexo"], "classe": populacao.classe(a["idade_dias"], a["especie"], maior), "pot": a["potencial"],
            "bando": a["bando"], "raro": bool(a.get("lendario")), "fim": bool(v and v["dias"] <= 365), "motivo": motivo}


def especie(t, bichos, plano, alvo, cota, feitos, fechada, poucas=False):
    """Divide os animais de uma espécie. poucas = poucas fêmeas, pela conta do fiscal (ele multa quem abate uma). plano = item de censo.plano dela; cota/feitos = do ano de manejo, sem os abates do plano."""
    maior = max((a["idade_dias"] or 0 for a in bichos), default=0) if plano is None else plano.get("_maior")
    total, machos = len(bichos), sum(1 for a in bichos if a["sexo"] == 0)
    femeas = total - machos
    sit = situacao(total, alvo, fechada)
    abater = {x["id"] for x in (plano or {}).get("abater", [])}
    proteger = {x["id"] for x in (plano or {}).get("proteger", [])}
    adultos_m = [a for a in bichos if a["sexo"] == 0 and populacao.faixa(a["idade_dias"], maior) != "jovem"]
    if not proteger and adultos_m:                       # solitários (urso, raposa, linces): o melhor da reserva fica
        proteger = {max(adultos_m, key=lambda a: a["potencial"])["id"]}
    deve, piores, livres, motivos = [], [], [], {}
    guardados = []

    def guarda(a, m):
        motivos[m] = motivos.get(m, 0) + 1
        guardados.append((a, m))
    for a in bichos:
        if fechada:
            guarda(a, "macho" if a["id"] in proteger else "fechada")
        elif a["id"] in abater:
            (piores if sit == "abaixo" else deve).append(_ficha(a, maior, "o pior macho adulto do bando"))
        elif a["id"] in proteger:
            guarda(a, "macho")
        elif a.get("lendario"):
            guarda(a, "raro")
        elif populacao.faixa(a["idade_dias"], maior) == "jovem":
            guarda(a, "jovem")
        elif a["sexo"] == 1 and poucas:
            guarda(a, "femea")
        else:
            livres.append(a)
    # quem sai primeiro: quem morre de velho até a próxima virada; depois o de menor potencial
    livres.sort(key=lambda a: (not _ficha(a, maior, "")["fim"], a["potencial"]))
    extra = max(0, total - (alvo or total) - len(deve)) if sit == "acima" else 0
    deve += [_ficha(a, maior, "há animais demais desta espécie") for a in livres[:extra]]
    livres = livres[extra:]
    n = 0 if sit in ("abaixo", "fechada") else min(len(livres), max(0, cota - feitos))
    pode = [_ficha(a, maior, "no fim da vida: morre até a próxima virada do ano" if _ficha(a, maior, "")["fim"] else "adulto de potencial baixo") for a in livres[:n]]
    pode += sorted(piores, key=lambda f: f["pot"])
    for a in livres[n:]:
        guarda(a, "queda" if sit == "abaixo" else "resto")
    melhores = sorted((_ficha(a, maior, MOTIVOS[m]) for a, m in guardados if m in ("macho", "raro")), key=lambda f: -f["pot"])
    deve.sort(key=lambda f: f["pot"])
    return {"tag": t, "total": total, "machos": machos, "femeas": femeas, "normal": alvo, "situacao": sit, "cota": cota, "feitos": feitos,
            "deve": deve, "pode": pode, "preservar": len(guardados), "melhores": melhores[:12],
            "motivos": [{"n": motivos[m], "texto": MOTIVOS[m]} for m in MOTIVOS if motivos.get(m)]}


class Controle:
    def _controle(self, nv):
        """O plano da reserva inteira, guardado até o save, os abates ou o dia mudarem. Dentro do lock."""
        pop = self.pop_aqui(nv)
        if not pop or not pop.get("animais"):
            return None
        d = self.dados
        chave = (nv, pop.get("mtime"), len(d.get("abates") or []), d.get("dia_jogo", 0), len(((d.get("censo") or {}).get(nv) or {}).get("fotos", [])))
        c = self.__dict__.setdefault("_controle_cache", {})
        if (c.get(nv) or (None,))[0] == chave:
            return c[nv][1]
        self.calibrar_regua()
        reg, dia = (d.get("censo") or {}).get(nv), d.get("dia_jogo", 0)
        ano = (d.get("ano_manejo") or {}).get(nv) or {"inicio": dia, "fim": dia + 29}
        mortos = {str(a.get("id")) for a in d.get("abates") or [] if a.get("reserva") == nv}
        no_ano = [a for a in d.get("abates") or [] if a.get("reserva") == nv and a.get("especie") and ano["inicio"] <= (a.get("dia_jogo") or 0) <= ano["fim"]]
        cotas = {x["tag"]: x for x in censo.cotas(pop, ano.get("censo_ini"), [a for a in no_ano if not do_plano(a)], nome_especie)}
        maiores = populacao._maiores(pop)
        plano = {e["especie"]: dict(e, _maior=maiores.get(e["especie"])) for e in censo.plano(pop, nome_especie)}
        por = {}
        for a in pop["animais"].values():      # os abatidos desde o último save já saem da conta
            if str(a["id"]) not in mortos and not any(k in a["especie"] for k in ("Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel")):
                por.setdefault(a["especie"], []).append(a)
        saida = []
        for t, bichos in por.items():
            co = cotas.get(t) or {}
            e = especie(t, bichos, plano.get(t), normal(reg, t), co.get("cota") or 0, co.get("feitos") or 0,
                        bool(censo.defeso_ativo((d.get("defeso") or {}).get(nv), t, dia)),
                        bool(censo.infracao(pop, {"sexo": 1, "especie": t}, None)))
            e.update(nome=nome_especie(t) or t, grupo=grupo_de(t)[0], abatidos_ano=sum(1 for a in no_ano if a["especie"] == t), bandos=len({a["bando"] for a in bichos}))
            saida.append(e)
        saida.sort(key=lambda e: (-len(e["deve"]), -len(e["pode"]), -e["total"]))
        c[nv] = (chave, saida)
        # quem já esteve no plano nesta sessão: o save pode tirar o bicho morto da conta antes de o abate chegar ao app
        self.__dict__.setdefault("_plano_visto", {}).setdefault(nv, set()).update(
            str(f["id"]) for e in saida for f in e["deve"] + (e["pode"] if e["situacao"] == "abaixo" else []))
        return saida

    def no_plano(self, id_, nv=None):
        """O animal está (ou esteve, nesta sessão) entre os que o plano manda ou deixa tirar sem gastar a cota."""
        nv = nv or self.nivel()
        self._controle(nv)
        return str(id_) in (self.__dict__.get("_plano_visto") or {}).get(nv, ())

    def encomendado(self, id_, esp):
        """Um contrato aceito (ou missão da história em andamento) pede o abate deste bicho: o fiscal não cobra a cota."""
        h = self.dados.get("historia") or {}
        if h.get("iniciada") and not h.get("pausada") and h.get("ativa"):
            return True
        for m in self.dados.get("missoes") or []:
            c = m.get("cond") or {}
            if m.get("status") != "ativa" or any(c.get(k) for k in ("sem_abate", "marcar", "visitar", "zonas", "carcaca")):
                continue
            if c.get("alvo_id") is not None:
                if str(c["alvo_id"]) == str(id_):
                    return True
            elif c.get("especie"):
                if c["especie"] == esp:
                    return True
            elif m.get("grupo") and m["grupo"] == grupo_de(esp)[0]:
                return True
        return False

    def multa_cota(self, id_, esp, papel=None):
        """{"valor", "motivo"} se abater este animal agora passa da cota do ano. None quando pode, quando o plano manda ou quando
        um contrato aceito pede. Vale para as espécies do censo; aves e bichos pequenos não têm contagem de verdade."""
        e = next((x for x in self._controle(self.nivel()) or [] if x["tag"] == esp), None)
        if not e or not e["cota"] or e["feitos"] < e["cota"] or papel in ("abater", "procurado") or self.no_plano(id_) or self.encomendado(id_, esp):
            return None
        n = e["feitos"] - e["cota"]
        return {"valor": MULTAS[min(n, len(MULTAS) - 1)], "motivo": f"cota do ano estourada: {e['feitos'] + 1} abates para uma cota de {e['cota']}", "cota": True}

    def controle_populacional(self, nivel=None):
        """A tela. Funciona para qualquer mapa já lido no save, mesmo com você em outro."""
        mapas = [r for r, p in (getattr(self, "populacao", None) or {}).items() if p and p.get("animais") and r in (self.dados.get("censo") or {})]
        aqui = self.nivel() if self.em_reserva() else None
        nv = nivel if nivel in mapas else self.nivel() if self.nivel() in mapas else mapas[0] if mapas else None
        ab = [{"id": r, "nome": self._nome_mapa(r), "total": len(self.populacao[r]["animais"])} for r in mapas]
        es = self._controle(nv) if nv else None
        if not es:
            return {"ok": False, "reservas": ab, "reserva": nv, "erro": "O app lê os animais no save do jogo. Aparece quando o jogo salvar (a cada poucos minutos, com você na reserva)."}
        dia = self.dados.get("dia_jogo", 0)
        ano = (self.dados.get("ano_manejo") or {}).get(nv) or {}
        series = {h["especie"]: h["pontos"][-40:] for h in censo.historico((self.dados.get("censo") or {}).get(nv), nome_especie)}
        onde = {}
        if nv == aqui and not self.imersao():
            import painel
            try:
                onde = {str(a.get("id")): a for a in painel._vivos_tocaia(self)}
            except Exception as e:
                print("controle populacional, posições:", repr(e))
        especies = []
        for e in es:
            multa = MULTAS[min(max(0, e["feitos"] - e["cota"]), len(MULTAS) - 1)] if e["cota"] and self.cfg.get("fiscal_manejo", True) else None
            e = dict(e, multa=multa, serie=[[p[0], p[1]] for p in series.get(e["tag"], [])])
            for k in ("deve", "pode"):
                e[k] = [dict(f, **({"x": onde[str(f["id"])]["x"], "y": onde[str(f["id"])]["y"]} if isinstance((onde.get(str(f["id"])) or {}).get("x"), (int, float)) else {}))
                        for f in e[k]]
            especies.append(e)
        avist = [a for a in self.dados.get("avistamentos") or [] if a.get("reserva") == nv]
        abates = [a for a in self.dados.get("abates") or [] if a.get("reserva") == nv]
        tem = {e["tag"] for e in es}
        miudos = [x for x in self.cotas_mistas(self.pop_aqui(nv), ano.get("censo_ini"), [], avist, abates, ano.get("inicio", dia), ano.get("fim", dia))
                  if x["tag"] not in tem and x.get("fonte") != "censo"]
        return {"ok": True, "reservas": ab, "reserva": nv, "aqui": nv == aqui, "lido_em": self.pop_aqui(nv).get("mtime"), "especies": especies,
                "totais": {"vivos": sum(e["total"] for e in es), "deve": sum(len(e["deve"]) for e in es), "pode": sum(len(e["pode"]) for e in es),
                           "preservar": sum(e["preservar"] for e in es), "abatidos_ano": sum(e["abatidos_ano"] for e in es)},
                "miudos": [{"tag": x["tag"], "nome": x["nome"], "grupo": grupo_de(x["tag"])[0], "contados": x["contados"], "cota": x["cota"], "feitos": x["feitos"]} for x in miudos],
                "ano": {"numero": ano.get("numero", 1), "fim": ano.get("fim"), "dia": dia}}
