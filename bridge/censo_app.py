"""Censo da reserva pelo save do jogo e painel de Manejo (cotas, defesos, bandos, ano de manejo).
Saiu de companion.py em 03/12/2026 (divisão do arquivo grande, sem mudar o que o app faz). A classe Companion
herda estes métodos (CensoManejo)."""
import os
import threading
import time

import ano_jogo
import censo
import controle
import extras
import manejo
import missoes
import populacao
import dia_reserva
from especies import distancia_m, grupo_de, nome_especie

CENSO_SUJO = [False]


class CensoManejo:
    def vigiar_populacao(self):
        """Relê o save quando o jogo grava (só leitura, fora do jogo). Roda numa thread: leva ~1 s."""
        if getattr(self, "_pop_lendo", False) or time.time() - getattr(self, "_pop_visto", 0) < 20:
            return
        self._pop_visto = time.time()
        slot = self.cfg.get("slot_atual")
        try:
            arq = populacao.achar_save(slot)
            mt = os.path.getmtime(arq) if arq else None
        except Exception:
            return
        if not arq or (arq, mt) == getattr(self, "_pop_chave", None):
            return
        self._pop_lendo = True

        def ler():
            try:
                t = time.time()
                r = populacao.ler(arq)
                with self.lock:
                    if self.cfg.get("slot_atual") != slot:
                        return             # trocou de save enquanto lia: a próxima leitura é da carreira nova
                    self.populacao = r
                    self._pop_chave = (arq, mt)
                    self._mb_cache = None
                    self.registrar_censo(r)
                    try:
                        self.registrar_anos(r)              # 18/12: ano dos bichos de cada reserva
                    except Exception as e_:
                        print("ano das reservas:", repr(e_))
                    self.conferir_recordes_tiro()       # 13/12: recordes de tiro (tiros do save)
                    self.avisar_velhice()
                    try:
                        self.conferir_taxidermia_save()
                    except Exception as e_:
                        print("taxidermia pelo save:", repr(e_))
                    try:
                        self.aprender_zonas_save()
                    except Exception as e_:
                        print("zonas do save:", repr(e_))
                partes = ", ".join(f"{k} {len(v['animais'])}" for k, v in r.items())
                print(f"censo: {partes} ({time.time() - t:.1f} s)")
            except PermissionError:
                pass                            # 22/12: o jogo ainda estava gravando o save (relato de 14/12): relê em 20 s
            except Exception as e:
                print("censo:", e)
                self._pop_chave = (arq, mt)     # não tenta de novo o mesmo arquivo
            finally:
                self._pop_lendo = False
        threading.Thread(target=ler, daemon=True).start()

    def conferir_taxidermia_save(self):
        """08/12 20h14 (usuário: "abati e empalhei e não finaliza a missão"): a missão urgente do veterano fecha quando
        o save mostra o alvo num estande da Sala de troféus. Antes dependia só do aviso do mod (contagem de troféus a
        cada ~45 s), que pode não ver a taxidermia (contagem feita só depois dela). Dentro do lock."""
        for m in self.dados.get("missoes") or []:
            alvo = (m.get("cond") or {}).get("alvo_id")
            if (m.get("status") != "ativa" or not (m.get("cond") or {}).get("taxidermia")
                    or f"abate_confirmado:{alvo}" not in (m.get("contados") or [])
                    or any(str(k).startswith("empalhado:") for k in m.get("contados") or [])):
                continue
            # 08/12 22h08 (usuário: "a missão deve acabar quando clicar no botão de taxidermizar em vez de vender; empalhar
            # não é funcional, não tem tanto espaço no casarão"): vale o botão Taxidermia na tela do abate, visto no save
            # como mais um da espécie mandado para a taxidermia. O alvo num estande também vale.
            base = m.get("taxid_base") or {}
            agora_n = populacao.TAXIDERMIA_SAVE.get(base.get("especie")) if base.get("especie") else None
            escolheu = isinstance(base.get("n"), int) and isinstance(agora_n, int) and agora_n > base["n"]
            if not escolheu and alvo not in populacao.EMPALHADOS_SAVE:
                continue
            feitas = self.avaliar_evento({"tipo": "empalhado", "id": f"save{alvo}", "ts": time.time()}, m.get("reserva"))
            self.salvar_pendente = True
            print(f"taxidermia pelo save: alvo {alvo} ({'botão Taxidermia' if escolheu else 'no estande'}); missões concluídas: {len(feitas)}")

    def avisar_velhice(self):
        """08/12 (pedido: "aviso de troféu que vai morrer de velho"): um aviso por dia do jogo e por reserva, só texto
        (regra dos avisos de 03/12: sem voz), com os machos de troféu acima de ouro, pelagem rara ou potencial 80%+
        da reserva em que você está que têm até 1 dia do jogo de vida."""
        try:
            pop = self.pop_aqui()
            if not pop or not self.em_reserva():
                return
            chave = f"{self.nivel()}:{self.dados.get('dia_jogo', 0)}"
            if self.dados.get("velhice_avisada") == chave:
                return
            fim = [t for t in censo.velhice(pop, nome_especie, self.medalhas_especie, ate_dias_jogo=1.0)
                   if t["acima_ouro"] or t["pelagem_rara"] or t["pot"] >= 0.8]
            if not fim:
                return
            self.dados["velhice_avisada"] = chave
            self.salvar_pendente = True
            nomes = ", ".join(f"{t['especie_nome'].lower()} {round(t['pot'] * 100)}%" for t in fim[:3])
            n = len(fim)
            self.avisar(f"{n} macho{'s' if n > 1 else ''} de troféu morre{'m' if n > 1 else ''} de velho em até 1 dia do jogo: {nomes}"
                        f"{' e mais ' + str(n - 3) if n > 3 else ''}. Veja em Manejo, no censo: \"Vão morrer de velho\".",
                        titulo="Troféus no fim da vida", sub=f"{n} na reserva", icone="trilha", falar=False, tipo="velhice")
        except Exception as e:
            print("aviso de velhice:", repr(e))

    # ------------------------------------------------------------ 18/12: ano dos bichos de cada reserva
    def registrar_anos(self, pops):
        """A cada save lido: guarda as viradas de ano de cada reserva (dados["anos_reserva"]), a previsão da próxima
        virada (quem muda de classe) e avisa, só no app, quando uma virada acabou de acontecer na reserva em que você
        está. Dentro do lock."""
        reg = self.dados.setdefault("anos_reserva", {})
        prev = getattr(self, "_previsao_virada", None)
        if not isinstance(prev, dict):
            prev = self._previsao_virada = {}
        for reserva, pop in (pops or {}).items():
            ano = (pop or {}).get("ano")
            if not ano:
                continue
            novas = ano_jogo.registrar(reg, reserva, ano)
            try:
                populacao._maiores(pop)
                prev[reserva] = ano_jogo.previsao_virada(pop, populacao.classe_idx)
            except Exception as e:
                print("previsão da virada:", repr(e))
            if novas:
                self.salvar_pendente = True
                if reserva == self.nivel() and self.em_reserva():
                    n = novas[-1]["ano"]
                    txt = (f"Começou o ano {n} dos bichos nesta reserva: todos ficaram 1 ano mais velhos e muitos mudaram de classe de idade."
                           if len(novas) == 1 else
                           f"Passaram {len(novas)} anos dos bichos nesta reserva (agora é o ano {n}): todos ficaram {len(novas)} anos mais velhos.")
                    self.avisar(txt, titulo="Virada do ano", sub=f"Ano {n}", card=False, tipo="virada")
        if reg:
            self.salvar_pendente = True

    def avisar_virada_proxima(self):
        """Uma vez por ano e por reserva, quando faltam 3 h do jogo ou menos (~45 min reais) para a virada na reserva
        em que você está: quantos bichos mudam de classe e quantos machos bons viram adultos. Só no app (sem card no
        jogo e sem voz). Dentro do lock."""
        try:
            nv = self.nivel()
            if not nv or not self.em_reserva():
                return
            i = self.ano_reserva(nv)
            if not i or i["virou_agora"] or i["falta_h"] > 3:
                return
            chave = f"{nv}:{i['ano']}"
            if self.dados.get("virada_avisada") == chave:
                return
            self.dados["virada_avisada"] = chave
            self.salvar_pendente = True
            pv = (getattr(self, "_previsao_virada", None) or {}).get(nv) or {}
            partes = []
            if pv.get("mudam"):
                partes.append(f"{pv['mudam']} bichos mudam de classe de idade")
            if pv.get("machos_bons_adultos"):
                partes.append(f"{pv['machos_bons_adultos']} machos de potencial 60%+ viram adultos")
            if pv.get("viram_veteranos"):
                partes.append(f"{pv['viram_veteranos']} viram veteranos")
            quando = f"{i['falta_h']:.0f} h do jogo" if i["falta_h"] >= 1.5 else f"{i['falta_h'] * 60:.0f} min do jogo"
            txt = (f"Em {quando} (~{i['falta_min_reais']} min reais) vira o ano {i['ano'] + 1} dos bichos nesta reserva"
                   + (": " + ", ".join(partes) + "." if partes else ".") + " Veja em Animais › Manejo › Abates × reserva.")
            self.avisar(txt, titulo="Virada do ano chegando", sub=f"Ano {i['ano'] + 1}", card=False, tipo="virada")
        except Exception as e:
            print("aviso da virada:", repr(e))

    def ano_reserva(self, nivel):
        """Ano N, dia N, fração e quanto falta para a virada de uma reserva (ano_jogo.info). A hora ao vivo do mod só
        vale para a reserva em que você está."""
        pop = (getattr(self, "populacao", None) or {}).get(nivel) or {}
        hora = (self.estado or {}).get("hora") if nivel == self.nivel() and self.em_reserva() else None
        import painel
        return ano_jogo.info(pop.get("ano"), hora, painel.HORA_JOGO_S)

    def anos_info(self):
        """{reserva: ano da reserva + viradas vistas pelo app + previsão da próxima virada} para a tela."""
        out = {}
        reg = self.dados.get("anos_reserva") or {}
        prev = getattr(self, "_previsao_virada", None) or {}
        for nv in (getattr(self, "populacao", None) or {}):
            i = self.ano_reserva(nv)
            if not i:
                continue
            r = reg.get(nv) or {}
            i["viradas_vistas"] = (r.get("viradas") or [])[-12:][::-1]
            pv = prev.get(nv)
            if pv:
                i["previsao"] = {k: pv[k] for k in ("mudam", "machos_bons_adultos", "viram_veteranos")}
                i["previsao"]["por_especie"] = [{"especie": e, "nome": nome_especie(e) or e, "n": n} for e, n in pv["por_especie"][:6]]
            out[nv] = i
        return out

    def aprender_zonas_save(self):
        """08/12 07h40 (estudo do save com o jogo fechado): cada bicho do save traz o NÚMERO da zona em que o jogo o pôs
        (populacao: "zona_idx"), mas o save não traz onde fica cada número. A cada save lido com o jogo aberto, o app
        junta os dois: bicho com número de zona + a posição dele agora (leitura da reserva) dentro de uma zona da
        espécie (até 120 m) = um voto "número N é a zona H". Só leitura; nada é usado ainda para decidir espreita:
        primeiro juntar votos e conferir. Guarda em dados["zonas_save"][reserva] = {"votos": {N: {hash: n}},
        "fora": {N: n}, "leituras": n}. Devolve quantos votos entraram."""
        import painel
        nv = self.nivel()
        pop = (getattr(self, "populacao", None) or {}).get(nv) if nv else None
        if not isinstance(pop, dict) or not pop.get("animais") or not self.em_reserva():
            return 0
        vivos = {str(a.get("id")): a for a in painel._vivos_tocaia(self) if isinstance(a.get("x"), (int, float))}
        if not vivos:
            return 0
        zonas = [z for z in self.zonas_ro() if z.get("hash") is not None and z.get("tipo") != "Roaming"]
        por_esp = {}
        tab = self.dados.setdefault("zonas_save", {}).setdefault(nv, {})
        votos, fora = tab.setdefault("votos", {}), tab.setdefault("fora", {})
        n = 0
        for id_, a in pop["animais"].items():
            zi, v = a.get("zona_idx"), vivos.get(str(id_))
            if zi is None or v is None:
                continue
            esp = a.get("especie")
            if esp not in por_esp:
                por_esp[esp] = [z for z in zonas if painel._mesma(z.get("especie"), esp)]
            perto = min(por_esp[esp], key=lambda z: painel._dist(v, z), default=None)
            if perto is not None and painel._dist(v, perto) < 120:
                vz = votos.setdefault(str(zi), {})
                vz[str(perto["hash"])] = vz.get(str(perto["hash"]), 0) + 1
                n += 1
            else:
                fora[str(zi)] = fora.get(str(zi), 0) + 1
        tab["leituras"] = tab.get("leituras", 0) + 1
        self.salvar_pendente = True
        print(f"zonas do save ({nv}): {n} votos nesta leitura; {len(votos)} números de zona com voto")
        return n

    def registrar_censo(self, r):
        """Compara o save novo com o anterior: mortes (abate ou natural), animais novos e a foto do dia."""
        reg = self.dados.setdefault("censo", {})
        dia = self.dados.get("dia_jogo", 0)
        # save novo (outro jogo): quase nenhum animal em comum com o censo anterior. Não registra nada
        # (viraria uma "mortandade" com alertas, defesos e multas) e avisa para começar do zero no app.
        for res, pop in r.items():
            velho = set((reg.get(res) or {}).get("ultimo") or {})
            novo = {str(i) for i in pop["animais"]}
            if len(velho) > 50 and len(novo) > 50 and len(velho & novo) < 0.3 * min(len(velho), len(novo)):
                # não deveria acontecer (cada jogo tem a sua carreira, pela data de criação do save); por segurança não registra
                print(f"censo {res}: save com outros animais (só {len(velho & novo)} em comum); censo desta leitura ignorado")
                return
        for res, pop in r.items():
            ids = {a.get("id") for a in self.dados.get("abates") or [] if a.get("reserva") in (None, res)}
            ev = censo.registrar(reg, res, pop, dia, ids)
            censo.reclassificar(reg.get(res), ids)
            if ev:
                mortes = sum(1 for e in ev if e["tipo"] == "morte")
                print(f"censo {res}: {mortes} mortes, {len(ev) - mortes} novos")
                self.avisar_renovacao(res, ev)
            # o ano de manejo começa com a população do censo (base das cotas)
            ano = (self.dados.get("ano_manejo") or {}).get(res)
            if ano and not ano.get("censo_ini"):
                ano["censo_ini"] = censo.base_cotas(pop)
            try:
                rs = self._resumo_censo(res, pop)
                df = self.dados.setdefault("defeso", {}).setdefault(res, {})
                for t in censo.novos_defesos(rs.get("alertas"), df, dia):
                    print("defeso:", nome_especie(t), "até o dia", df[t]["ate"])
            except Exception as e:
                print("censo defeso:", e)
        self.atualizar_fatores()
        CENSO_SUJO[0] = True
        self.salvar_pendente = True

    def avisar_renovacao(self, res, ev):
        """12/12 (usuário: "quero sim" o aviso de quantos animais nasceram): renovação da população (o ano do jogo virou:
        entraram animais novos e os velhos morreram). Só texto, como os outros avisos (regra de 03/12)."""
        try:
            rv = censo.renovacoes(None, nome_especie, eventos=ev)
            if not rv:
                return
            g = rv[0]
            nomes = lambda l: ", ".join(f"{x['n']} {x['especie_nome'].lower()}" for x in l[:4]) + (
                f" e mais {sum(x['n'] for x in l[4:])}" if len(l) > 4 else "")
            texto = f"Chegaram {g['novos']} animais novos: {nomes(g['novos_especies'])}."
            if g["naturais"]:
                texto += f" Morreram de velhice {g['naturais']}: {nomes(g['naturais_especies'])}."
            texto += " Veja em Manejo, no censo: \"Renovações da população\"."
            reserva = extras.nome_mapa(res) or res
            self.avisar(texto, titulo="Renovação da população", sub=reserva, icone="trilha", falar=False, tipo="renovacao")
            print(f"renovação {res}: +{g['novos']} / -{g['naturais']}")
        except Exception as e:
            print("aviso de renovação:", repr(e))

    def _resumo_censo(self, res, pop):
        r = populacao.resumo(pop, nome_especie, lambda t: grupo_de(t)[0])
        r["alertas"] = censo.alertas((self.dados.get("censo") or {}).get(res), nome_especie, lambda t: grupo_de(t)[0], missoes.PREDADORES)
        return r

    def atualizar_fatores(self):
        """Preço da licença e da carne pela população da reserva atual."""
        try:
            nv = self.nivel()
            pop = self.pop_aqui(nv)
            if not pop:
                extras.FATOR_LICENCA.clear()
                self.fator_carne = {}
                return
            fs = censo.fatores(self._resumo_censo(nv, pop), (self.dados.get("defeso") or {}).get(nv),
                               self.dados.get("dia_jogo", 0), missoes.PREDADORES)
            extras.FATOR_LICENCA.clear()
            extras.FATOR_LICENCA.update({t: (v[0], v[2]) for t, v in fs.items()})
            carne = {}
            for t, v in fs.items():
                g = grupo_de(t)[0]
                carne[g] = (v[1], v[2]) if g not in carne or abs(v[1] - 1) > abs(carne[g][0] - 1) else carne[g]
            self.fator_carne = carne
            self.fatores_censo = {t: {"licenca": v[0], "carne": v[1], "motivo": v[2], "especie_nome": nome_especie(t)} for t, v in fs.items()}
        except Exception as e:
            print("fatores censo:", e)

    def zona_provavel(self, m):
        """Onde procurar o alvo de um contrato do censo: a última marcação de alguém do mesmo bando;
        se ninguém do bando foi marcado, a zona da espécie mais perto de você."""
        c = m.get("cond") or {}
        esp = c.get("especie") or c.get("sem_abate")
        if not esp or c.get("sem_abate"):
            return None
        nv = self.nivel()
        pop = self.pop_aqui(nv)
        ids = set()
        if pop and c.get("alvo_id") is not None:
            ids = {b["id"] for b in (populacao.bando_de(pop, c["alvo_id"], esp) or [])}
        elif pop and c.get("lendario"):
            maior = populacao._maiores(pop)
            for a in pop["animais"].values():
                if a["especie"] == esp and censo.e_lendario(a, self.medalhas_especie(esp, a.get("sexo")), populacao.faixa(a["idade_dias"], maior.get(esp))):
                    ids |= {b["id"] for b in (populacao.bando_de(pop, a["id"], esp) or [])}
        vistos = [x for x in self.dados.get("avistamentos") or []
                  if x.get("reserva") == nv and x.get("pos") and x.get("id") in ids]
        if vistos:
            p = max(vistos, key=lambda x: x.get("ts") or 0)["pos"]
            return {"x": p["x"], "y": p["y"], "z": p.get("z", 0), "rotulo": "onde o bando foi visto"}
        eu = (self.estado or {}).get("pos")
        zs = [z for z in self.zonas() if z.get("especie") == esp]
        if not zs:
            return None
        z = min(zs, key=lambda z: (distancia_m(eu, {"x": z["x"], "y": z["y"], "z": (eu or {}).get("z", 0)}) or 0) if eu else 0)
        return {"x": z["x"], "y": z["y"], "z": (eu or {}).get("z", 0), "rotulo": "zona da espécie mais perto"}

    def avist_do(self, id_, nv=None):
        """Avistamentos de um animal na reserva (índice por id, refeito só quando a lista muda:
        a tela pede a ficha de ~40 animais por segundo e a lista tem até 4.000 avistamentos)."""
        av = self.dados.get("avistamentos") or []
        nv = nv or self.nivel()
        chave = (id(av), len(av), av[-1].get("ts") if av else None, nv)
        if getattr(self, "_idx_av", (None,))[0] != chave:
            idx = {}
            for x in av:
                if x.get("reserva") == nv:
                    idx.setdefault(str(x.get("id")), []).append(x)
            self._idx_av = (chave, idx)
        return self._idx_av[1].get(str(id_), [])

    def crescimento(self, a, id_):
        """Genética do mesmo animal em marcações de dias diferentes: quanto cresceu e se já chegou ao potencial."""
        try:
            nv = self.nivel()
            vs = [x for x in self.avist_do(id_, nv) if isinstance(x.get("genetica"), (int, float))]
            g, pot = a.get("genetica"), a.get("potencial")
            if not isinstance(g, (int, float)):
                return a
            r = {}
            if vs:
                v0 = min(vs, key=lambda x: (x.get("dia") or 0, x.get("ts") or 0))
                if (self.dados.get("dia_jogo", 0) - (v0.get("dia") or 0)) >= 1 and g - v0["genetica"] >= 0.005:
                    r.update(antes=v0["genetica"], dia=v0.get("dia"), agora=g)
            if isinstance(pot, (int, float)) and pot > 0 and g >= pot - 0.01:
                r["auge"] = True
            if r:
                a["crescimento"] = r
        except Exception as e:
            print("crescimento:", e)
        return a

    def dilema_contrato(self, a, id_):
        """Animal marcado PROTEGER que é alvo de um contrato ativo: a ficha mostra os dois lados (pagamento x multa)."""
        tag = a.get("manejo") or {}
        if tag.get("papel") != "proteger" or not str(id_).isdigit():
            return
        m = next((m for m in self.dados.get("missoes") or [] if m.get("status") == "ativa"
                  and str((m.get("cond") or {}).get("alvo_id")) == str(id_)), None)
        if not m:
            return
        quem = m.get("agente_nome") or "o cliente"
        extra = (f'Alvo do contrato "{m.get("titulo") or "Contrato"}" ({quem}): paga ${m.get("creditos") or 0:,} e +{m.get("reputacao") or 0} de reputação. '
                 f"Abater custa multa de $300 do fiscal e -3 na nota de manejo. Você decide.").replace(",", ".")
        a["manejo"] = dict(tag, motivo=(((tag.get("motivo") or "").rstrip(".") + ". ") if tag.get("motivo") else "") + extra, contrato=m.get("id"))

    def enriquecer_censo(self, a, id_, esp):
        """Ficha: bando, linhagem, "já visto", PROCURADO e DEFESO (pelo censo)."""
        pop = self.pop_aqui()
        if not pop:
            return a
        try:
            info = censo.info_animal(pop, id_, esp, self.avist_do(id_))
            if info:
                try:                       # 16/12 (lista das 13h, item 1): família pela linha da mãe
                    import marcos
                    fam = marcos.familia(self, self.nivel(), id_)
                    if fam:
                        info["familia"] = marcos.familia_resumo(fam)
                except Exception as e:
                    print("família:", repr(e))
                a["censo"] = info
            tom = self.tom_pelo_vivo(pop, id_)
            if tom:
                a["pelo_tom"] = tom
            df = censo.defeso_ativo((self.dados.get("defeso") or {}).get(self.nivel()), esp, self.dados.get("dia_jogo", 0))
            if df:
                a["manejo"] = {"papel": "defeso", "motivo": f"espécie fechada até o dia {dia_reserva.dia(df['ate'])}: {df['motivo']}", "fonte": "censo"}
            elif str(id_).isdigit() and int(id_) in censo.procurados(pop) and (a.get("manejo") or {}).get("papel") == "abater":
                a["manejo"] = dict(a["manejo"], papel="procurado")
            # 30/12 (dono): com a cota do ano gasta a multa é pesada; a ficha avisa antes do tiro
            mc = self.multa_cota(id_, esp, (a.get("manejo") or {}).get("papel")) if self.cfg.get("fiscal_manejo", True) else None
            if mc:
                antes = (a.get("manejo") or {}).get("motivo")
                a["manejo"] = {"papel": "cota", "fonte": "censo", "motivo": f"Abater dá multa de ${mc['valor']:,} do fiscal".replace(",", ".")
                               + f" ({mc['motivo']})." + (f" Este é {antes}." if antes and antes.startswith("o melhor") else "")}
        except Exception as e:
            print("ficha censo:", e)
        return a

    def tom_pelo_vivo(self, pop, id_):
        """13/12 (lista dos animais, item 8): o tom do pelo do bicho comparado com os da mesma espécie na reserva
        (saturação da cor guardada no save; é sorteada, não segue a genética)."""
        try:
            b = pop["animais"].get(int(id_))
        except (TypeError, ValueError):
            return None
        if not b or b.get("pelo") is None:
            return None
        cache = getattr(self, "_pelo_vivo", None)
        if not cache or cache[0] is not pop:
            por = {}
            for x in pop["animais"].values():
                if x.get("pelo") is not None:
                    por.setdefault(x.get("especie"), []).append(x["pelo"])
            cache = (pop, {k: sorted(v) for k, v in por.items()})
            self._pelo_vivo = cache
        lista = cache[1].get(b.get("especie")) or []
        if len(lista) < 10:
            return None
        import bisect
        p = bisect.bisect_left(lista, b["pelo"]) / len(lista)
        return ("bem mais vivo que o normal" if p >= 0.9 else "mais vivo que o normal" if p >= 0.75
                else "bem mais apagado que o normal" if p <= 0.1 else "mais apagado que o normal" if p <= 0.25 else "comum")

    def censo(self, nivel=None):
        pop = self.pop_aqui(nivel)
        if not pop:
            return None
        nv = nivel or self.nivel()
        r = populacao.resumo(pop, nome_especie, lambda t: grupo_de(t)[0])
        r["reserva"] = nv
        reg = (self.dados.get("censo") or {}).get(nv)
        try:
            r["alertas"] = censo.alertas(reg, nome_especie, lambda t: grupo_de(t)[0], missoes.PREDADORES)
            ef = {e["especie"]: e["delta"] for e in censo.efeito(reg, nome_especie)}
            for e in r["especies"]:
                e["delta_pot"] = ef.get(e["especie"])
            r["lendarios_vivos"] = [a for a in (censo.trofeus(pop, nome_especie, self.medalhas_especie) or {}).get("lendarios", [])]
            # 08/12: bons machos que morrem de velho em até 2 dias do jogo, com a posição de agora quando o app tem
            vel = censo.velhice(pop, nome_especie, self.medalhas_especie)[:12]
            if vel and nv == self.nivel():
                try:
                    import painel
                    onde = {str(a.get("id")): a for a in painel._vivos_tocaia(self)}
                except Exception:
                    onde = {}
                for t in vel:
                    v = onde.get(str(t["id"]))
                    if v and isinstance(v.get("x"), (int, float)):
                        t["x"], t["y"] = v["x"], v["y"]
            r["velhice"] = vel
            r["renovacoes"] = censo.renovacoes(reg, nome_especie)[:6]   # 12/12: animais novos e mortes de velhice
            pl = censo.plano(pop, nome_especie)
            r["procurados"] = sorted(({"id": t["id"], "pot": t["pot"], "bando": t["bando"], "especie": e["especie"],
                                       "especie_nome": e["especie_nome"]} for e in pl for t in e["abater"]), key=lambda x: x["pot"])[:6]
        except Exception as e:
            print("censo alertas:", e)
            r.setdefault("alertas", [])
        return r

    def cotas_mistas(self, pop, censo_ini, abates_ano, avist, abates, inicio, fim):
        """Cota pelo censo para as espécies que o save conta; pelos avistamentos para as outras (aves, bichos pequenos)."""
        fb = manejo.cotas(avist, abates, inicio, fim, nome_especie)
        if not (pop or censo_ini):
            return fb
        cc = [x for x in censo.cotas(pop, censo_ini, [a for a in abates_ano if not controle.do_plano(a)], nome_especie) if x["contados"] > 0]
        tem = {x["tag"] for x in cc}
        tudo = cc + [x for x in fb if x["tag"] not in tem]
        tudo.sort(key=lambda x: (x["situacao"] != "estourou", -x["feitos"], -x["cota"], x["nome"] or ""))
        return tudo

    def manejo_censo(self, nv):
        """Do censo, o Manejo mostra (03/12, limpeza): histórico (gráfico e linha do total), plano por bando e defeso."""
        pop = self.pop_aqui(nv)
        reg = (self.dados.get("censo") or {}).get(nv)
        dia_ = self.dados.get("dia_jogo", 0)
        return {"historico": censo.historico(reg, nome_especie),
                "plano": censo.plano(pop, nome_especie) if pop else [],
                "defesos": [{"especie_nome": nome_especie(t), **v} for t, v in ((self.dados.get("defeso") or {}).get(nv) or {}).items()
                            if v["ate"] >= dia_],
                "fotos": len((reg or {}).get("fotos", []))}

    def manejo_bandos(self):
        """Bandos desta reserva (pelos animais marcados), etiquetas abater/proteger e saúde. Cache de 5 s."""
        c = getattr(self, "_mb_cache", None)
        chave = (self.nivel(), len(self.dados.get("marcados") or {}), len(self.dados.get("abates") or []))
        if c and c[0] == chave and time.time() - c[1] < 5:
            return c[2]
        abatidos = {str(a.get("id")) for a in (self.dados.get("abates") or [])[-500:]}
        try:
            # animais: o último avistamento de cada um nos últimos 10 dias do jogo (tem posição, genética e sexo)
            dia = self.dados.get("dia_jogo", 0)
            vistos = {}
            for a in self.dados.get("avistamentos") or []:
                if a.get("reserva") == self.nivel() and a.get("id") is not None and dia - (a.get("dia") or 0) <= 10:
                    vistos[str(a["id"])] = dict(a, especie_nome=nome_especie(a.get("especie")))
            for k, m in (self.dados.get("marcados") or {}).items():
                if k in vistos and m.get("pos"):
                    vistos[k]["pos"] = m["pos"]
            bs = manejo.bandos(vistos, self.zonas(), self.nivel(), distancia_m, abatidos)
        except Exception as e:
            print("bandos:", e)
            bs = {}
        tags = manejo.etiquetas(bs)
        sd = manejo.saude(bs, (self.dados.get("saude_bandos") or {}).get(self.nivel() or "", {}), self.dados.get("dia_jogo", 0))
        r = {"bandos": bs, "etiquetas": tags, "saude": sd}
        self._mb_cache = (chave, time.time(), r)
        return r

    def cuidar_ano_manejo(self):
        """Foto diária da saúde dos bandos e, na virada do ano de manejo (30 dias do jogo), o relatório com bônus."""
        nv = self.nivel() if self.em_reserva() else None
        if not nv:
            return
        d, dia = self.dados, self.dados.get("dia_jogo", 0)
        sd = self.manejo_bandos()["saude"]
        hist = d.setdefault("saude_bandos", {}).setdefault(nv, {})
        manejo.anotar_saude(hist, sd, dia)
        anos = d.setdefault("ano_manejo", {})
        reg = anos.get(nv)
        if not reg:
            # o primeiro ano de manejo começa hoje (o que foi caçado antes não entra na cota nem na nota)
            anos[nv] = {"numero": 1, "inicio": dia, "fim": dia + manejo.ANO_DIAS - 1, "saude_ini": sd,
                        "censo_ini": censo.base_cotas(self.pop_aqui(nv))}
            self.salvar_pendente = True
            return
        if dia <= reg["fim"]:
            return
        # fechou o ano: relatório do ano que passou
        avist = [a for a in d.get("avistamentos") or [] if a.get("reserva") == nv]
        abates = [a for a in d.get("abates") or [] if a.get("reserva") == nv and reg["inicio"] <= (a.get("dia_jogo") or 0) <= reg["fim"]]
        pop = self.pop_aqui(nv)
        cot = self.cotas_mistas(pop, reg.get("censo_ini"), abates, avist, abates, reg["inicio"], reg["fim"])
        carc = sum(1 for c in d.get("carcacas_recolhidas") or [] if c.get("reserva") == nv and reg["inicio"] <= (c.get("dia_jogo") or 0) <= reg["fim"])
        rel = manejo.relatorio(reg, nv, cot, abates, carc, reg.get("saude_ini"), sd)
        rel["ts"] = time.time()
        try:
            creg = (d.get("censo") or {}).get(nv)
            rel["censo"] = censo.resumo_ano(creg, reg["inicio"], reg["fim"], nome_especie)
            if rel["censo"]:
                dp = rel["censo"]["pot_fim"] - rel["censo"]["pot_ini"]
                extra = int(max(-500, min(1000, dp * 20000)) // 10 * 10)   # +$200 por ponto de potencial médio ganho
                rel["bonus_genetica"] = extra
                rel["bonus"] = int(max(0, min(4000, rel["bonus"] + extra)))
        except Exception as e:
            print("relatório censo:", e)
        if rel["bonus"] > 0 and self.enviar_comando([f"add_credits {rel['bonus']} rel{self._ref_carreira()}{nv}_{reg['numero']}"]):   # 04/12: única por carreira e ano
            rel["pago"] = True
        d.setdefault("relatorios_manejo", []).append(rel)
        del d["relatorios_manejo"][:-12]
        prox = {"numero": reg["numero"] + 1, "inicio": reg["fim"] + 1, "fim": reg["fim"] + manejo.ANO_DIAS, "saude_ini": sd,
                "censo_ini": censo.base_cotas(self.pop_aqui(nv))}
        while dia > prox["fim"]:
            prox.update(numero=prox["numero"] + 1, inicio=prox["fim"] + 1, fim=prox["fim"] + manejo.ANO_DIAS)
        anos[nv] = prox
        self.salvar_pendente = True

    def manejo_ao_vivo(self, nv):
        """06/12 (usuário): pela simulação lida na memória do jogo, quem sumiu (provável morte, antes de o save
        mostrar) e que predadores estão encostando nos bandos agora."""
        import simulacao
        aqui = nv == self.nivel() and self.em_reserva()
        pos = (self.estado or {}).get("pos") if aqui else None

        def distancia_m(a, b):            # no plano (a simulação não tem altura)
            return ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 / 100
        mortes = []
        for m in simulacao.mortes_recentes(self, nv, 15):
            mortes.append({**m, "especie_nome": nome_especie(m.get("especie")),
                           "predador_nome": nome_especie(m.get("predador")) if m.get("predador") else None,
                           "dist": round(distancia_m(pos, m)) if isinstance(pos, dict) and pos.get("x") is not None else None})
        preds = []
        if aqui:
            for o in simulacao.predadores_nos_bandos(self)[:10]:
                preds.append({**o, "predador_nome": nome_especie(o["predador"]), "presa_nome": nome_especie(o["presa"]),
                              "de_voce": round(distancia_m(pos, o)) if isinstance(pos, dict) and pos.get("x") is not None else None})
        return {"ligado": simulacao.ligado(self), "lendo": bool(simulacao.bichos(self)) if aqui else False,
                "mortes": mortes, "predadores": preds}

    def dados_manejo(self):
        with self.lock:
            nv = self.nivel() if self.em_reserva() else None
            if not nv:
                nv = next((a.get("reserva") for a in reversed(self.dados.get("avistamentos") or []) if a.get("reserva")), None)
            p = manejo.painel(self.dados, nv, nome_especie, grupo_de)
            p["cansadas"] = self.zonas_cansadas() if nv == self.nivel() else []
            p["cacar_hoje"] = manejo.o_que_cacar(p["especies"], p["plano"], getattr(self, "licencas_alerta", []))
            tags = {c["tag"] for c in p["cacar_hoje"]} or None
            p["agora"] = self.proximos_movimentos(tags) or self.proximos_movimentos()
            p["saude"] = self.manejo_bandos()["saude"] if nv == self.nivel() else []
            try:
                p["censo"] = self.censo(nv)
            except Exception as e:
                print("censo painel:", e)
                p["censo"] = None
            dj = self.dados.get("dia_jogo", 0)
            ano = (self.dados.get("ano_manejo") or {}).get(nv) or {"numero": 1, "inicio": dj, "fim": dj + manejo.ANO_DIAS - 1}
            avist = [a for a in self.dados.get("avistamentos") or [] if a.get("reserva") == nv]
            abs_ = [a for a in self.dados.get("abates") or [] if a.get("reserva") == nv]
            p["ano"] = {"numero": ano["numero"], "inicio": ano["inicio"], "fim": ano["fim"], "dia": self.dados.get("dia_jogo", 0),
                        "nota": sum(((a.get("nota_manejo") or {}).get("pontos") or 0) for a in abs_ if ano["inicio"] <= (a.get("dia_jogo") or 0) <= ano["fim"]),
                        "carcacas": sum(1 for c in self.dados.get("carcacas_recolhidas") or [] if c.get("reserva") == nv and ano["inicio"] <= (c.get("dia_jogo") or 0) <= ano["fim"])}
            abs_ano = [a for a in abs_ if ano["inicio"] <= (a.get("dia_jogo") or 0) <= ano["fim"]]
            pop = self.pop_aqui(nv)
            p["cotas"] = self.cotas_mistas(pop, ano.get("censo_ini"), abs_ano, avist, abs_, ano["inicio"], ano["fim"])
            try:
                p["censo_extra"] = self.manejo_censo(nv)
            except Exception as e:
                print("manejo censo:", e)
                p["censo_extra"] = None
            try:
                p["ao_vivo"] = self.manejo_ao_vivo(nv)
            except Exception as e:
                print("manejo ao vivo:", e)
                p["ao_vivo"] = None
            p["fiscal"] = self.cfg.get("fiscal_manejo", True)
            p["multas"] = [{"especie_nome": nome_especie(a.get("especie")), "ts": a.get("ts"), **a["multa_fiscal"]}
                           for a in reversed(abs_[-60:]) if a.get("multa_fiscal")][:6]
            p["relatorios"] = [r for r in reversed(self.dados.get("relatorios_manejo") or []) if r.get("reserva") == nv][:5]
            p["notas"] = [{"especie_nome": a.get("especie_nome"), "ts": a.get("ts"), **a["nota_manejo"]}
                          for a in reversed(abs_[-40:]) if a.get("nota_manejo")][:8]
            return p

    def medalhas_especie(self, esp, sexo=0):
        """(pontos do ouro, pontos acima do ouro, pontos máximos) da espécie, do jogo_dados.json; None se não houver.
        29/12: a fêmea tem régua própria no jogo (órix: ouro do macho 133, da fêmea 157)."""
        cache = self.__dict__.setdefault("_med_esp", {})
        k_ = (esp, 1 if sexo == 1 else 0)
        if k_ not in cache:
            faixas, maximo = censo.medalhas_do_sexo(self.dados_especie_jogo(esp) or {}, sexo)
            med = {k.split(".")[-1]: v for k, v in faixas.items()}
            acima = med.get("Diamond") or med.get("Platinum")
            cache[k_] = (med.get("Gold"), acima, maximo) if med.get("Gold") and acima and maximo else None
        return cache[k_]

    def vigiar_queda(self, x, y, z, sempre=False):
        """Depois de um teleporte: vigia a queda por 40 s (abaixo do chão, ou caindo do céu: ver cuidar_posicao).
        07/12: também sem altura conhecida (sempre=True), para pegar a queda do céu."""
        if z is not None or sempre:
            self._vigia = {"x": x, "y": y, "z": z, "ate": time.time() + 40, "n": 0, "ultimo": time.time(), "z_ant": None}
