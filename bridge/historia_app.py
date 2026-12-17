"""17/12 (usuário: modo história "A Linhagem"): a parte da história que conversa com o jogo e com a página.
As regras ficam em historia.py (sem jogo); aqui estão a cópia de segurança e a volta para ela, o kit da missão
(arma, munição, chamador, chamariz, roupa), as pegadas lidas do jogo, os avisos e os dados da aba.

Pedidos do usuário que mandam aqui:
- INICIAR HISTÓRIA só guarda uma cópia de segurança do save (o jogo tem 1 espaço de save só) e a história é jogada no
  save ativo. Fora do botão "Voltar para a cópia" (aprovado em 17/12 11h18), o app NÃO troca, apaga nem devolve save.
- "Voltar para a cópia" só com o jogo fechado, só no PC, guardando antes o save em uso; troca os arquivos inteiros.
- Os botões de mochila só mexem no espaço que o caçador escolher (a mesma rotina da Mochila do app).
- O botão de roupa veste só a parte de cima e a calça; não mexe na mochila.
"""
import hashlib
import json
import os
import re
import shutil
import statistics
import time
import uuid

import compat
import historia
import historia_roteiro as R
import populacao
from especies import grupo_de, nome_especie

COPIA_RE = re.compile(r"^historia_copia_\d{4}-\d{2}-\d{2}_\d{6}$")
PARTE_TOP, PARTE_CALCA = "Cosmetics.Character.Clothing.Top", "Cosmetics.Character.Clothing.Bottom"
ADIANTAMENTO_MAX = 5000


def _sha(arq):
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


class HistoriaApp:
    SAVE_PARADO_S = 20          # o jogo terminou de gravar (a mesma espera da cópia diária)

    # ------------------------------------------------------------ cópia de segurança
    def historia_pasta_save(self):
        return os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "SaveGames")

    def _historia_saves(self, base):
        saves = []
        for conta in sorted(os.listdir(base)):
            d = os.path.join(base, conta)
            if os.path.isdir(d):
                saves += [(conta, n) for n in sorted(os.listdir(d)) if n.lower().endswith(".sav")]
        return saves

    def _historia_copiar(self, pasta, prefixo_leia):
        """Copia os .sav do jogo e os dados da carreira do app para `pasta` e confere arquivo por arquivo."""
        base = self.historia_pasta_save()
        if not os.path.isdir(base):
            return {"ok": False, "erro": "Não achei a pasta de save do jogo neste computador. Abra o jogo uma vez e tente de novo."}
        saves = self._historia_saves(base)
        if not saves:
            return {"ok": False, "erro": "Não achei nenhum save do jogo para copiar."}
        agora = time.time()
        novo = max(os.path.getmtime(os.path.join(base, c, n)) for c, n in saves)
        if agora - novo < self.SAVE_PARADO_S:
            return {"ok": False, "erro": "O jogo está gravando o save agora. Espere uns 30 segundos e toque de novo."}
        try:
            for conta, nome in saves:
                os.makedirs(os.path.join(pasta, conta), exist_ok=True)
                shutil.copy2(os.path.join(base, conta, nome), os.path.join(pasta, conta, nome))
            self.salvar_dados_agora()
            for arq in self.arquivos_carreira():
                if os.path.isfile(arq):
                    shutil.copy2(arq, os.path.join(pasta, os.path.basename(arq)))
            for conta, nome in saves:                # relê e compara: cópia que não confere não vale
                a, b = os.path.join(base, conta, nome), os.path.join(pasta, conta, nome)
                if os.path.getsize(a) != os.path.getsize(b) or (os.path.getmtime(a) <= novo and _sha(a) != _sha(b)):
                    raise OSError(f"{nome} não conferiu")
            with open(os.path.join(pasta, "LEIA.txt"), "w", encoding="utf-8") as f:
                f.write(prefixo_leia + "\nPara voltar a este ponto pelo app: Ajustes > História > Voltar para a cópia (com o jogo fechado).\n"
                        "À mão: feche o jogo e copie os .sav da pasta com números para\n"
                        "%LOCALAPPDATA%\\HS3\\Saved\\SaveGames\\<a mesma pasta com números>.\n")
        except OSError as e:
            shutil.rmtree(pasta, ignore_errors=True)
            return {"ok": False, "erro": f"Não consegui guardar a cópia de segurança ({e})."}
        return {"ok": True, "pasta": pasta, "arquivos": len(saves)}

    def historia_copia(self):
        """Cópia feita pelo botão INICIAR HISTÓRIA: pasta própria, fora da limpeza das cópias automáticas."""
        pasta = os.path.join(self.pasta_carreira(), "historia_copia_" + time.strftime("%Y-%m-%d_%H%M%S"))
        r = self._historia_copiar(pasta, "Cópia de segurança feita pelo Painel do Caçador ao iniciar a história \"A Linhagem\".")
        if r.get("ok"):
            print(f"história: cópia de segurança com {r['arquivos']} saves em {pasta}")
        elif "guardar" in r.get("erro", ""):
            r["erro"] += " A história não foi iniciada."
        return r

    def historia_copias(self):
        """Cópias de segurança da história desta carreira, da mais nova para a mais velha."""
        saida = []
        try:
            nomes = sorted((n for n in os.listdir(self.pasta_carreira()) if COPIA_RE.match(n)), reverse=True)
        except OSError:
            nomes = []
        for n in nomes:
            p = os.path.join(self.pasta_carreira(), n)
            try:
                savs = sum(1 for c in os.listdir(p) if os.path.isdir(os.path.join(p, c)) for x in os.listdir(os.path.join(p, c)) if x.lower().endswith(".sav"))
            except OSError:
                savs = 0
            if savs:
                d = n[len("historia_copia_"):]
                saida.append({"id": n, "quando": f"{d[8:10]}/{d[5:7]}/{d[0:4]} às {d[11:13]}h{d[13:15]}", "arquivos": savs})
        return saida

    def historia_voltar(self, id_):
        """Botão "Voltar para a cópia" (Ajustes): devolve o save do jogo e os dados do app ao ponto da cópia.
        Só com o jogo fechado. Antes de trocar, guarda o que está em uso em historia_antes_de_voltar_<data>."""
        if not COPIA_RE.match(str(id_ or "")) or id_ not in {c["id"] for c in self.historia_copias()}:
            return {"ok": False, "erro": "Cópia não encontrada."}
        if compat.jogo_rodando():
            return {"ok": False, "erro": "Feche o jogo primeiro. Com o jogo aberto ele grava por cima do save."}
        origem, base = os.path.join(self.pasta_carreira(), id_), self.historia_pasta_save()
        if not os.path.isdir(base):
            return {"ok": False, "erro": "Não achei a pasta de save do jogo neste computador."}
        guarda = os.path.join(self.pasta_carreira(), "historia_antes_de_voltar_" + time.strftime("%Y-%m-%d_%H%M%S"))
        g = self._historia_copiar(guarda, "Save e dados do app que estavam em uso quando você voltou para uma cópia da história.")
        if not g.get("ok"):
            return {"ok": False, "erro": "Não mexi em nada: " + g.get("erro", "não deu para guardar o save em uso.")}
        trocados = []
        try:
            for conta in sorted(os.listdir(origem)):
                d = os.path.join(origem, conta)
                if not os.path.isdir(d):
                    continue
                os.makedirs(os.path.join(base, conta), exist_ok=True)
                for nome in sorted(os.listdir(d)):
                    if nome.lower().endswith(".sav"):
                        # copyfile, e não copy2: o save devolvido fica com a data de AGORA. Com a data antiga a
                        # nuvem da Steam pode achar que a cópia dela é a mais nova e gravar por cima na próxima abertura.
                        shutil.copyfile(os.path.join(d, nome), os.path.join(base, conta, nome))
                        if _sha(os.path.join(d, nome)) != _sha(os.path.join(base, conta, nome)):
                            raise OSError(f"{nome} não conferiu")
                        trocados.append(nome)
            with self.lock:
                for arq in self.arquivos_carreira():
                    copia = os.path.join(origem, os.path.basename(arq))
                    if os.path.isfile(copia):
                        shutil.copy2(copia, arq)
                self.dados = self._abrir_dados()
                # os eventos do jogo desde a cópia são da linha do tempo que ficou para trás: sem pular para o fim do
                # arquivo o app leria todos de novo e registraria abates que o save devolvido não tem mais
                try:
                    self.dados["eventos_offset"] = os.path.getsize(self.caminho("events.jsonl"))
                except OSError:
                    pass
                self._snap = None
                self._hist_assin = self._hist_kit = None
                self.salvar_pendente = False
        except OSError as e:
            print("história: voltar para a cópia falhou:", e)
            return {"ok": False, "erro": f"Parou no meio ({e}). O save que estava em uso está guardado em {guarda}."}
        print(f"história: voltou para {id_} ({len(trocados)} saves); o que estava em uso ficou em {guarda}")
        return {"ok": True, "arquivos": len(trocados), "guardado": guarda}

    # ------------------------------------------------------------ dados para as regras
    def historia_pegadas(self, m):
        """Pegadas da espécie da missão que o jogo já contou nessa reserva (carreira.json do mod), ou None sem leitura."""
        d = self.carreira_jogo()
        if not isinstance(d, dict) or not isinstance(d.get("mapas"), dict):
            return None
        for caminho, v in d["mapas"].items():
            if str(caminho).rstrip("/").endswith("/" + m["nivel"]) and isinstance(v, dict):
                return sum(int(n or 0) for t, n in (v.get("pegadas") or {}).items() if historia._casa(t, m["especie"]))
        return 0

    def historia_ctx(self):
        nomes = {}

        def nome_arma(id_):
            if not nomes:
                try:
                    for c in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("itens") or []:
                        chave = (c.get("item") or "").split(":")[-1]
                        if chave and c.get("nome"):
                            nomes[chave] = c["nome"]
                except Exception:
                    pass
                nomes.setdefault("", "")
            id_ = str(id_ or "")
            return nomes.get(id_) or id_.replace("ID_", "").replace("_", " ")

        def janela(nivel, especie):
            try:
                hs = self.horarios_especies(nivel)
            except Exception:
                return None
            for t, v in (hs or {}).items():
                if historia._casa(t, especie) and isinstance(v, dict):
                    return [x for x in v.get("comer") or [] if isinstance(x, (list, tuple)) and len(x) == 2]
            return None

        return {"nome_arma": nome_arma, "nome_especie": lambda t: nome_especie(t) or "", "janela": janela, "grupo": lambda t: grupo_de(t)[0],
                "hora": (self.estado or {}).get("hora") if self.em_reserva() else None, "nivel": self.nivel() if self.em_reserva() else None}

    def _historia_catalogo(self):
        cat = self.catalogo()
        return {c.get("id"): c for c in cat if isinstance(c, dict)} if isinstance(cat, list) else {}

    def historia_roupa_vestida(self):
        """{"top": nome, "calca": nome} da roupa que o caçador veste (save do jogo; ou a última troca feita pelo botão)."""
        eq = self.equipamento()
        pecas = {p.get("tipo"): p.get("item") for p in eq.get("roupa") or [] if isinstance(p, dict)}
        rv = self.cache.json(self.caminho("roupa_vestida.json"), None)
        if isinstance(rv, dict) and rv.get("ok") and (rv.get("ts") or 0) >= (eq.get("ts") or 0) and isinstance(rv.get("vestido"), list):
            for p in rv["vestido"]:
                pecas[p.get("tipo")] = p.get("item")
        por_item = {c.get("item"): c.get("nome") for c in self._historia_catalogo().values() if c.get("item")}
        return {"top": por_item.get(pecas.get(PARTE_TOP)) or "", "calca": por_item.get(pecas.get(PARTE_CALCA)) or ""}

    def historia_preparar(self, m, a):
        """Ao abrir a missão: o que depende do save do caçador. Peso pedido (mediana dos abates dele da espécie, com 3
        ou mais), exigência menor com o agente em nível baixo e, se o censo não tem macho adulto da espécie, sem essa exigência."""
        c = m.get("cond") or {}
        if c.get("peso_regra"):
            pesos = [x.get("peso_kg") for x in self.dados.get("abates") or [] if historia._casa(x.get("especie"), m["especie"])
                     and isinstance(x.get("peso_kg"), (int, float)) and x["peso_kg"] > 0]
            if len(pesos) >= 3:
                a["peso_min"] = round(statistics.median(pesos) * 2) / 2
        if c.get("dist_min"):
            tag = R.AGENTES[m["agente"]]["vendedor"]
            reps = [int(r.get("valor") or 0) for r in (self.estado or {}).get("reputacao") or []
                    if str(r.get("mapa") or "").endswith(m["nivel"]) and r.get("vendedor") == tag]
            if reps and max(reps) // 200 <= 1:
                a["dist_fator"] = 0.75
        if c.get("macho_adulto"):
            pop = self.pop_aqui(m["nivel"])
            if pop and pop.get("animais"):
                maior = populacao._maiores(pop).get(m["especie"])
                da_especie = [b for b in pop["animais"].values() if historia._casa(b.get("especie"), m["especie"])]
                if da_especie and not any(b.get("sexo") == 0 and populacao.faixa(b.get("idade_dias"), maior) != "jovem" for b in da_especie):
                    a["solto"] = ["macho_adulto"]
        a["preparada"] = True

    def historia_kit(self, m):
        """O que a missão pede e o que o caçador já tem: arma e munição, chamador, chamariz e roupa. Guardado por 10 s."""
        c = getattr(self, "_hist_kit", None)
        chave = m["id"] + m.get("variante", "A")
        if c and c[0] == chave and time.time() - c[1] < 10:
            return c[2]
        cond = m.get("cond") or {}
        r = {"pronto": False, "arma_txt": m.get("arma_txt"), "arma": None, "municao": None, "objetos": [], "roupa": None, "espacos": [], "espacos_obj": []}
        cal = m.get("calibre_kit") or m.get("calibre")
        try:
            kit = self.dados_kit(m["especie"])
            if kit.get("pronto"):
                r.update(pronto=True, lida=bool(kit.get("lida")), em_reserva=bool(kit.get("em_reserva")),
                         espacos=[{"n": s["n"], "nome": s.get("nome")} for s in kit.get("slots") or [] if s.get("tipo") == "Inventory.Weapon"],
                         espacos_obj=[{"n": s["n"], "nome": s.get("nome")} for s in kit.get("slots") or [] if s.get("tipo") == "Inventory.Objects"])
                if cal:
                    serve = []
                    for a in kit.get("armas") or []:
                        if cond.get("arma") and cond["arma"].lower() not in str(a.get("item") or "").replace("_", "").lower():
                            continue
                        mu = [x for x in a.get("municoes") or [] if str(x.get("calibre") or "").startswith(m.get("calibre") or cal)]
                        if mu:
                            serve.append((a, sorted(mu, key=lambda x: (x.get("calibre") != cal, not x.get("tem")))[0]))
                    # a que já está na mochila; depois a que você tem; depois a mais barata da loja
                    serve.sort(key=lambda p: (p[0].get("slot") is None, not p[0].get("tem"), p[0].get("preco") or 0))
                    if serve:
                        a, mu = serve[0]
                        r["arma"] = {"id": a["id"], "nome": a["nome"], "tem": bool(a.get("tem")), "slot": a.get("slot"), "preco": a.get("preco")}
                        r["municao"] = {"id": mu["id"], "nome": mu["nome"], "tem": bool(mu.get("tem"))}
                objs = {o.get("id"): o for o in kit.get("objetos") or []}
                for tipo, tabela, k in (("Chamador", R.CHAMADORES, cond.get("chamador")), ("Chamariz", R.CHAMARIZES, cond.get("chamariz"))):
                    if not k:
                        continue
                    _, nome, loja = tabela[k]
                    o = objs.get(loja) or {}
                    r["objetos"].append({"tipo": tipo, "id": loja, "item": o.get("item"), "nome": o.get("nome") or nome, "tem": bool(o.get("tem")),
                                         "slot": o.get("slot"), "preco": o.get("preco"), "na_lista": bool(o)})
        except Exception as e:
            print("história: kit da missão:", repr(e))
        if cond.get("roupa"):
            try:
                rp = R.ROUPAS[cond["roupa"]]
                cat = self._historia_catalogo()
                comprados = {b.get("id") for b in self.equipamento().get("comprados") or []}
                vest = self.historia_roupa_vestida()
                pecas = []
                for parte, k in (("top", PARTE_TOP), ("calca", PARTE_CALCA)):
                    opcoes = [x for x in cat.values() if x.get("parte") == k and rp["padrao"] in str(x.get("nome") or "").lower() and not x.get("dlc")]
                    tenho = sorted((x for x in opcoes if x.get("id") in comprados or x.get("padrao")), key=lambda x: x.get("preco") or 0)
                    x = (tenho or [cat.get(rp[parte])] or [None])[0] or {}
                    pecas.append({"parte": parte, "id": x.get("id") or rp[parte], "item": x.get("item"), "nome": x.get("nome") or rp[parte],
                                  "tem": bool(tenho), "preco": x.get("preco"), "vestida": rp["padrao"] in vest[parte].lower()})
                r["roupa"] = {"conjunto": cond["roupa"], "pecas": pecas, "vestida": all(p["vestida"] for p in pecas),
                              "falta": sum(p["preco"] or 0 for p in pecas if not p["tem"]), "catalogo": bool(cat)}
            except Exception as e:
                print("história: roupa da missão:", repr(e))
        self._hist_kit = (chave, time.time(), r)
        return r

    # ------------------------------------------------------------ página
    def historia_painel(self):
        p = historia.painel(self.dados, self.historia_ctx())
        ms = p.get("missao")
        if ms:
            m = historia.missao_atual(self.dados["historia"])
            ms["kit"] = self.historia_kit(m)
            ms["mapa"] = os.path.isfile(self.caminho(f"mapa_{m['nivel']}.png"))
            ms["mundo"] = self.historia_mundo(m["nivel"])
        p["jogo"] = {"em_reserva": bool(self.em_reserva()), "nivel": self.nivel(), "mod_parado": bool(getattr(self, "mod_sem_carregar", False)),
                     "creditos": ((self.estado or {}).get("moedas") or {}).get("Currency.Credits")}
        p["copia"] = bool((self.dados.get("historia") or {}).get("copia"))
        return p

    def historia_mundo(self, nivel):
        try:
            with open(self.caminho(f"mapa_{nivel}.json"), "r", encoding="utf-8") as f:
                return (json.load(f) or {}).get("tamanho_mundo") or 1224000
        except Exception:
            return 1224000

    def _historia_adiantar(self, h, preco, nome):
        """Adiantamento do Earl: falta dinheiro para um item que a missão exige. Ele paga a diferença e desconta das
        próximas missões da história. Devolve a resposta para a página, ou None se não precisa de adiantamento."""
        cred = ((self.estado or {}).get("moedas") or {}).get("Currency.Credits") or 0
        falta = int((preco or 0) - cred)
        if falta <= 0:
            return None
        if int(h.get("divida") or 0) + falta > ADIANTAMENTO_MAX:
            return {"ok": False, "erro": f"Faltam ${falta} para comprar {nome}, e o Earl já adiantou o que podia. Junte o dinheiro caçando."}
        if not self.enviar_comando([f"add_credits {falta} adi{uuid.uuid4().hex[:6]}"]):
            return {"ok": False, "erro": "O jogo não está respondendo."}
        h["divida"] = int(h.get("divida") or 0) + falta
        self.salvar_pendente = True
        return {"ok": True, "adiantamento": falta,
                "msg": f"O Earl adiantou ${falta} para {nome}. Ele desconta das próximas missões. Toque de novo em alguns segundos para comprar."}

    def historia_acao(self, corpo):
        corpo = corpo or {}
        acao = corpo.get("acao")
        h = historia.estado(self.dados)
        if acao == "iniciar":
            if h["iniciada"]:
                return {"ok": True}
            c = corpo.get("_copia") or self.historia_copia()      # o servidor já fez a cópia fora do cadeado
            if not c.get("ok"):
                return c
            historia.iniciar(self.dados, dia=self.dados.get("dia_jogo", 0), copia=c["pasta"])
            self.salvar_pendente = True
            return {"ok": True, "copia": c["pasta"], "arquivos": c["arquivos"]}
        if acao == "recomecar":
            if not h["iniciada"]:
                return {"ok": False, "erro": "A história ainda não foi iniciada."}
            historia.recomecar(self.dados)
            self._hist_kit = None
            self.salvar_pendente = True
            return {"ok": True}
        if not h["iniciada"]:
            return {"ok": False, "erro": "A história ainda não foi iniciada."}
        m = historia.missao_atual(h)
        r = {"ok": True}
        if acao in ("pausar", "retomar"):
            historia.pausar(self.dados, acao == "pausar")
        elif acao == "ajuda":
            historia.ajuda(self.dados, bool(corpo.get("ligar")))
        elif acao == "lido":
            # 17/12 13h08: botão das telas de texto (prólogo, abertura e fechamento de capítulo)
            if not historia.marcar_lido(self.dados, str(corpo.get("chave") or "")):
                return {"ok": False, "erro": "Essa página já foi lida."}
        elif acao == "decidir":
            try:
                n = int(corpo.get("n"))
            except (TypeError, ValueError):
                n = None
            if str(historia.tela_pendente(h) or "").startswith("fecha"):
                return {"ok": False, "erro": "Leia o fim do capítulo antes de decidir."}
            if not historia.decidir(self.dados, n, corpo.get("opcao")):
                return {"ok": False, "erro": "Essa decisão não está aberta agora."}
        elif acao == "campo":
            if not historia.fechar_campo(self.dados):
                return {"ok": False, "erro": "Marque o animal no binóculo primeiro."}
        elif acao in ("mochila", "objeto"):
            kit = self.historia_kit(m) if m else None
            if not kit or not kit.get("pronto"):
                return {"ok": False, "erro": "A lista de itens ainda não foi lida do jogo. Entre numa reserva e espere alguns segundos."}
            self._hist_kit = None
            if acao == "mochila":
                if not kit.get("arma"):
                    return {"ok": False, "erro": "Esta missão não pede arma."}
                if not kit["arma"]["tem"]:
                    adi = self._historia_adiantar(h, kit["arma"].get("preco"), kit["arma"]["nome"])
                    if adi:
                        return adi
                return self.aplicar_sugestao(m["especie"], {"tipo": "arma", "arma": kit["arma"]["id"], "espaco": corpo.get("espaco"),
                                                            "municao": kit["municao"]["id"]})
            o = next((x for x in kit["objetos"] if x["id"] == corpo.get("id")), None)
            if not o or not o.get("item"):
                return {"ok": False, "erro": "Esse item não apareceu na lista do jogo. Compre na loja do jogo e ponha na mochila por lá."}
            if not o["tem"]:
                adi = self._historia_adiantar(h, o.get("preco"), o["nome"])
                if adi:
                    return adi
            return self.aplicar_sugestao(m["especie"], {"tipo": "objeto", "item": o["item"], "espaco": corpo.get("espaco")})
        elif acao == "roupa":
            kit = self.historia_kit(m) if m else None
            rp = (kit or {}).get("roupa")
            if not rp:
                return {"ok": False, "erro": "Esta missão não pede roupa."}
            if not self.em_reserva():
                return {"ok": False, "erro": "Entre numa reserva no jogo para trocar de roupa."}
            self._hist_kit = None
            faltam = [p for p in rp["pecas"] if not p["tem"]]
            if faltam:                                   # compra primeiro (uma peça por toque não: as duas juntas)
                adi = self._historia_adiantar(h, sum(p.get("preco") or 0 for p in faltam), "a roupa da missão")
                if adi:
                    return adi
                if not self.enviar_comando([f"comprar {p['id']} {uuid.uuid4().hex[:6]}" for p in faltam]):
                    return {"ok": False, "erro": "O jogo não está respondendo."}
                return {"ok": True, "comprou": len(faltam), "msg": "Roupa comprada. Toque de novo em alguns segundos para vestir."}
            if any(not re.fullmatch(r"HS3ClothingDataAsset:[\w\-]+", str(p.get("item") or "")) for p in rp["pecas"]):
                return {"ok": False, "erro": "Não achei essas peças na loja do jogo."}
            partes = {"top": PARTE_TOP, "calca": PARTE_CALCA}
            linha = "vestir " + " ".join(f"{partes[p['parte']]}={p['item']}" for p in rp["pecas"]) + " " + uuid.uuid4().hex[:6]
            if not self.enviar_comando([linha]):
                return {"ok": False, "erro": "O jogo não está respondendo."}
            return {"ok": True, "msg": "Trocando de roupa no jogo. Leva uns 10 segundos."}
        else:
            return {"ok": False, "erro": "Pedido desconhecido."}
        self._snap = None
        self._hist_kit = None
        self.salvar_pendente = True
        return r

    # ------------------------------------------------------------ ciclo
    def cuidar_historia(self):
        """Passo do ciclo: prepara a missão que abriu, anota chamador, chamariz e roupa, lê as pegadas da missão de
        rastro, solta os avisos da história e manda gravar quando algo mudou."""
        h = self.dados.get("historia")
        if not isinstance(h, dict) or not h.get("iniciada"):
            return
        agora = time.time()
        m, a = historia.missao_ativa(self.dados), h.get("ativa")
        if m and a:
            if not a.get("preparada"):
                self.historia_preparar(m, a)
            cond = m.get("cond") or {}
            mao = self.cache.json(self.caminho("arma_mao.json"), None)
            if isinstance(mao, dict) and "Caller" in str(mao.get("classe") or "") and agora - (mao.get("ts") or 0) < 30:
                h.setdefault("agora", {})["chamador_ts"] = agora
                if mao["classe"] not in a.setdefault("chamadores", []):
                    a["chamadores"].append(mao["classe"])
            if cond.get("chamariz") and self.em_reserva():
                vistos = a.setdefault("chamarizes", [])
                for it in self.equipamento().get("mochila") or []:           # o chamariz na mochila já vale
                    nome = str(it.get("item") or "").split(":")[-1]
                    if "Decoy" in nome and nome not in vistos:
                        vistos.append(nome)
                if agora - getattr(self, "_hist_chamariz_pedido", 0) > 20:   # e os que estão postos no chão (leitura do mod)
                    self._hist_chamariz_pedido = agora
                    self.enviar_comando(["chamarizes"])
                ch = self.cache.json(self.caminho("chamarizes.json"), None)
                if isinstance(ch, dict) and isinstance(ch.get("lista"), list) and agora - (ch.get("ts") or 0) < 120:
                    for e in ch["lista"]:
                        if isinstance(e, dict) and e.get("classe") and e["classe"] not in vistos:
                            vistos.append(e["classe"])
                del vistos[:-20]
            if cond.get("roupa") and agora - getattr(self, "_hist_roupa_em", 0) > 5:
                self._hist_roupa_em = agora
                h.setdefault("agora", {})["roupa"] = self.historia_roupa_vestida()
            if m["tipo"] == "rastro" and self.em_reserva():
                total = self.historia_pegadas(m)
                if total is not None:
                    historia.avaliar_pegadas(self.dados, total)
        av = h.pop("aviso", None)
        if av and agora - (av.get("ts") or 0) < 120:
            self.avisar(av["texto"], titulo="A Linhagem" if av.get("tipo") == "historia_ok" else None, sub="História",
                        tipo="historia", card=av.get("tipo") == "historia_ok")
        a = h.get("ativa") or {}
        assin = (len(h.get("feitas") or {}), a.get("id"), len(a.get("contados") or []), a.get("pegadas"), len(a.get("marcados") or {}),
                 a.get("recomecos"), len(h.get("quase") or []), len(h.get("caminho") or []), h.get("pausada"), a.get("ajuda"),
                 len(a.get("chamadores") or []), len(a.get("chamarizes") or []), len(h.get("escolhas") or []), h.get("final"), h.get("divida"),
                 a.get("preparada"), tuple(x.get("status") for x in h.get("pagamentos") or []), len(h.get("lidos") or []))
        if assin != getattr(self, "_hist_assin", None):
            if getattr(self, "_hist_assin", None) is not None:
                self.salvar_pendente = True
                self._snap = None
            self._hist_assin = assin
