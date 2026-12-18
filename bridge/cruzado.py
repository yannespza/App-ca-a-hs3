"""Manejo › "Abates × reserva" (13/12, pedido do usuário): cruza os animais que você abateu com os que ainda estão na
reserva, mais os que entraram (renovação da população) e os que morreram de velhice, com o dia do jogo de cada evento
e a idade atual estimada de quem está vivo. Por mapa. SEM localização (nada de posição, zona ou bando no mapa).

Fontes: o censo do save (populacao, vivos com idade em dias já com o ano do jogo somado), os eventos do censo que o app
guarda a cada leitura do save (censo_hs3.json: "novo" e "morte" natural, com o dia do jogo do app) e os abates da
carreira (os do app, com o dia do jogo, e os de antes do app que só o save tem, sem dia).
"""
import populacao
from especies import grupo_de, nome_especie

SEXO = {0: "Macho", 1: "Fêmea"}
# caça pequena: o jogo cria na hora (não fica no censo); entradas e saídas dela no save não são nascimento nem velhice
PEQUENOS = ("Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel")


def _pequeno(t):
    return any(k in str(t) for k in PEQUENOS)


def _media(v):
    v = [x for x in v if isinstance(x, (int, float))]
    return round(sum(v) / len(v), 4) if v else None


class Cruzado:
    def _cruzado_base(self, nv):
        """Tudo da reserva por espécie: vivos, novos, mortos de velhice, abatidos (listas completas)."""
        pop = self.pop_aqui(nv)
        if not pop:
            return None
        self.calibrar_regua()
        maiores = populacao._maiores(pop)
        reg = ((self.dados.get("censo") or {}).get(nv)) or {}
        eventos = reg.get("eventos") or []
        novos_dia = {}
        mortes = []
        for e in eventos:
            if e.get("tipo") == "novo":
                novos_dia[e["id"]] = e.get("dia")
            elif e.get("tipo") == "morte" and e.get("causa") == "natural":
                mortes.append(e)
        abates = [a for a in self.abates_carreira() if a.get("reserva") == nv and a.get("especie")]
        do_save = {x.get("id"): x for x in populacao.ABATES_SAVE}       # o save completa potencial e idade dos abates do app
        ids_abate = {a.get("id") for a in abates}
        por = {}

        def linha(t):
            return por.setdefault(t, {"tag": t, "vivos": [], "novos": [], "velhice": [], "abatidos": []})

        for a in pop["animais"].values():
            if _pequeno(a["especie"]):
                continue
            classe = populacao.classe(a.get("idade_dias"), a["especie"], maiores.get(a["especie"]))
            item = {"id": a["id"], "sexo": SEXO.get(a.get("sexo")), "idade": a.get("idade_dias"), "classe": classe,
                    "pot": a.get("potencial"), "lendario": bool(a.get("lendario"))}
            if a["id"] in novos_dia:
                item["entrou_dia"] = novos_dia[a["id"]]
                linha(a["especie"])["novos"].append(item)
            linha(a["especie"])["vivos"].append(item)
        vistos_mortos = set()
        for e in mortes:
            if e["id"] in ids_abate or e["id"] in vistos_mortos or _pequeno(e.get("especie")):
                continue
            vistos_mortos.add(e["id"])
            linha(e["especie"])["velhice"].append({"id": e["id"], "sexo": SEXO.get(e.get("sexo")), "pot": e.get("pot"),
                                                   "dia": e.get("dia"), "idade": e.get("idade"),
                                                   "classe": populacao.classe(e.get("idade"), e["especie"], maiores.get(e["especie"])) if e.get("idade") else None,
                                                   "entrou_dia": novos_dia.get(e["id"])})
        for a in abates:
            sv = do_save.get(a.get("id")) or {}
            if sv:
                a = dict(a)
                for k_app, k_save in (("potencial", "potencial"), ("idade_dias", "idade_dias"), ("peso_kg", "peso_kg"), ("genetica", "genetica")):
                    if a.get(k_app) is None and sv.get(k_save) is not None:
                        a[k_app] = sv[k_save]
                if a.get("faixa_idade") is None:
                    a["faixa_idade"] = sv.get("faixa_idade")
                if a.get("pontos_trofeu") is None and (sv.get("pontuacao") or {}).get("animal"):
                    a["pontos_trofeu"] = round(sum(v for _n, v in sv["pontuacao"]["animal"]), 1)
            linha(a["especie"])["abatidos"].append({
                "id": a.get("id"), "sexo": a.get("sexo_nome") if a.get("sexo_nome") in ("Macho", "Fêmea") else SEXO.get(a.get("sexo")),
                "pot": a.get("potencial"), "gen": a.get("genetica"), "dia": a.get("dia_jogo"), "ts": a.get("ts"), "idade": a.get("idade_dias"),
                "classe": a.get("idade_classe") or self.classe_idade(a), "pontos": a.get("pontos_trofeu"),
                "peso": a.get("peso_kg"), "antes_do_app": bool(a.get("do_save")), "entrou_dia": novos_dia.get(a.get("id"))})
        return por

    def manejo_cruzado(self, nivel=None, especie=None):
        """Resumo por espécie de uma reserva; com `especie`, a lista de animais dela (sem posição)."""
        reservas = sorted(r for r in (getattr(self, "populacao", None) or {}) if r and "Hub" not in r)
        nv = nivel if nivel in reservas else (self.nivel() if self.nivel() in reservas else (reservas[0] if reservas else None))
        saida = {"ok": True, "reservas": [{"id": r, "nome": self._nome_mapa(r)} for r in reservas], "reserva": nv,
                 "dia": self.dados.get("dia_jogo", 0)}
        if not nv:
            return dict(saida, ok=False, erro="O app ainda não leu o save do jogo.")
        try:                                             # 18/12: ano dos bichos desta reserva (sem os campos que mudam a cada segundo)
            a = (self.anos_info() or {}).get(nv)
            if a:
                saida["ano"] = dict({k: a[k] for k in ("ano", "dia", "viradas_vistas", "previsao") if k in a},
                                    fracao=round(a["fracao"], 2), falta_h=round(a["falta_h"], 1), falta_min_reais=a["falta_min_reais"] // 5 * 5,
                                    aqui=nv == self.nivel() and self.em_reserva())
        except Exception as e:
            print("ano no manejo:", repr(e))
        por = self._cruzado_base(nv)
        if por is None:
            return dict(saida, ok=False, erro="Sem o censo desta reserva ainda.")
        if especie:
            e = por.get(especie)
            if not e:
                return dict(saida, ok=False, erro="Espécie sem dados nesta reserva.")
            ordem = lambda x: (-(x.get("pot") or 0))
            return dict(saida, especie=especie, especie_nome=nome_especie(especie) or especie, serie=self.serie_manejo(nv, especie),
                        vivos=sorted(e["vivos"], key=ordem), velhice=sorted(e["velhice"], key=lambda x: -(x.get("dia") or 0)),
                        abatidos=sorted(e["abatidos"], key=lambda x: (-(x.get("dia") or -1), -(x.get("pot") or 0))))
        lst = []
        for t, e in por.items():
            v, ab, ve = e["vivos"], e["abatidos"], e["velhice"]
            melhor_ab = max((x["pot"] for x in ab if isinstance(x.get("pot"), (int, float))), default=None)
            machos_ab = [x for x in ab if x.get("sexo") == "Macho"]
            classes = {}
            for x in v:
                if x.get("classe"):
                    classes[x["classe"]] = classes.get(x["classe"], 0) + 1
            dias_ab = [x["dia"] for x in ab if isinstance(x.get("dia"), int)]
            lst.append({
                "tag": t, "nome": nome_especie(t) or t, "grupo": grupo_de(t)[0], "no_censo": not _pequeno(t),
                "vivos": len(v), "machos": sum(1 for x in v if x["sexo"] == "Macho"), "femeas": sum(1 for x in v if x["sexo"] == "Fêmea"),
                "idade_media": round(_media([x["idade"] for x in v]) or 0) or None, "pot_medio": _media([x["pot"] for x in v]),
                "pot_max_vivo": max((x["pot"] for x in v if isinstance(x.get("pot"), (int, float))), default=None),
                "classes": classes, "lendarios": sum(1 for x in v if x.get("lendario")),
                "novos": len(e["novos"]), "velhice": len(ve), "ultimo_velhice": max((x["dia"] for x in ve if isinstance(x.get("dia"), int)), default=None),
                "abatidos": len(ab), "machos_abatidos": len(machos_ab), "pot_medio_abatidos": _media([x["pot"] for x in ab]),
                "idade_media_abatidos": round(_media([x["idade"] for x in ab]) or 0) or None,
                "melhor_abatido": melhor_ab, "ultimo_abate_dia": max(dias_ab) if dias_ab else None,
                "vivos_melhores": sum(1 for x in v if melhor_ab is not None and (x.get("pot") or 0) > melhor_ab),
                "parcela_abatida": round(len(ab) / (len(ab) + len(v)), 3) if v else None,
            })
        lst.sort(key=lambda x: (not x["no_censo"], -(x["vivos"] + x["abatidos"])))
        tot = {k: sum(x[k] for x in lst) for k in ("vivos", "novos", "velhice", "abatidos")}
        return dict(saida, especies=lst, totais=tot, lideres_abatidos=self.lideres_abatidos_lista(nv))

    def _nome_mapa(self, r):
        try:
            import extras
            return extras.nome_mapa(r) or r
        except Exception:
            return r
