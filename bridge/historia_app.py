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
import math
import os
import re
import shutil
import statistics
import time
import uuid

import censo
import compat
import historia
import historia_roteiro as R
import populacao
from especies import grupo_de, nome_especie

COPIA_RE = re.compile(r"^historia_copia_\d{4}-\d{2}-\d{2}_\d{6}$")
PARTE_TOP, PARTE_CALCA = "Cosmetics.Character.Clothing.Top", "Cosmetics.Character.Clothing.Bottom"
ADIANTAMENTO_MAX = 5000
# 17/12 15h18 (versão 3): o grande do lago e o herdeiro são animais de verdade do save
LAGO = {"x": -63000.0, "y": -406600.0}     # onde vive o bando de uapitis do lago (Área de Pesca do Reservatório Elk Park)
LAGO_RAIO_M = 2500                         # os bandos com território a até 2,5 km do lago concorrem juntos: o maior macho deles é o grande
LAGO_A_CADA_S = 20
LAGO_ESPERA_S = 90                         # na reserva, espera a leitura dos bandos antes de escolher sem saber onde o bando vive
MEDALHA_PT = {1: "bronze", 2: "prata", 3: "ouro", 4: "platina"}


def _tipo_ok(arma_txt, subtipo):
    """A arma do kit é do tipo que a missão pede? ("Rifle de ferrolho .270 Win" só aceita ferrolho; "Espingarda
    calibre 12" aceita qualquer espingarda; "Rifle .22 LR" qualquer rifle)."""
    t, s = (arma_txt or "").lower(), (subtipo or "").lower()
    if not t or not s:
        return True
    for chave in ("rifle de ferrolho", "rifle semiautomático", "rifle de alavanca", "arco recurvo", "arco composto", "besta"):
        if t.startswith(chave) or (chave == "rifle de alavanca" and "rifle de alavanca" in t):
            return s.startswith(chave)
    if t.startswith("espingarda"):
        return s.startswith("espingarda")
    if t.startswith("rifle"):
        return s.startswith("rifle")
    return True


ACESSORIO = "Cosmetics.Weapons.Attachments."
ENCAIXE_NOME = {"Scope": "Mira", "FrontBarrel": "Ponta do cano", "UnderBarrel": "Bipé"}
CALIBRE_FORTE = ("300.Win", "338", "30-06", "270.WSM", "45-70", "7mm")


def _zoom(nome):
    z = re.search(r"(\d+(?:[.,_]\d+)?)\s*-\s*(\d+)\s*x", str(nome or ""))
    return int(z.group(2)) if z else 1


def plano_acessorios(m, compat_arma, acessorios, comprados, montados=None):
    """20/12 22h44 (usuário: "sugira tbm se vai caçar de luneta, silenciador, ponta de cano... e especifique qual pra
    montar a mochila. Pode ser o combo de tudo junto ou só 2, ou 1 deles. De acordo com o objetivo da missão").
    Para cada encaixe que a arma aceita: o acessório exato (id da loja) ou "" (sem nada), com o motivo.
    - Mira: espingarda e arco sem mira; tiro de 100 m ou mais com o maior aumento; rastro e tiro perto com pouco
      aumento; o resto com aumento médio (o mais perto de 9x).
    - Ponta do cano: silenciador quando a missão pede animal sem alerta ou mais de um animal (não espanta o grupo);
      freio de boca nos calibres fortes; senão nada.
    - Bipé: só para tiro (ou marcação) de 100 m ou mais.
    Entre os que servem: primeiro os que você já tem; entre eles, o melhor (mais caro) do tipo."""
    ex = set(m.get("extras") or [])
    arma_txt = str(m.get("arma_txt") or "").lower()
    espingarda = arma_txt.startswith("espingarda")
    arco = arma_txt.startswith("arco")
    longe = bool(ex & {"dist_100", "marca_100"})
    perto = "dist_30" in ex or m.get("tipo") == "rastro"
    grupo = int(m.get("meta") or 1) > 1
    cal = str(m.get("calibre_kit") or m.get("calibre") or "")
    montados = montados or {}
    aceita = [t for t in compat_arma or [] if t.startswith(ACESSORIO) and not t.endswith(".Ammo")]
    saida = []
    for enc, nome_enc in ENCAIXE_NOME.items():
        base = ACESSORIO + enc
        if not any(t == base or t.startswith(base + ".") for t in aceita):
            continue
        quer, motivo, criterio = None, "", None
        if enc == "Scope":
            if arco:
                continue                                   # mira de pinos do arco: fica a que está
            if espingarda:
                motivo = "espingarda é de mira aberta"
            elif longe:
                quer, criterio, motivo = "Scope", lambda c: (_zoom(c.get("nome")), c.get("preco") or 0), "tiro de 100 m ou mais: o maior aumento"
            elif perto:
                quer, criterio, motivo = "Scope", lambda c: (-_zoom(c.get("nome")), c.get("preco") or 0), "tiro perto: pouco aumento e visão larga"
            else:
                quer, criterio, motivo = "Scope", lambda c: (-abs(_zoom(c.get("nome")) - 9), c.get("preco") or 0), "aumento médio: serve do perto ao longe"
        elif enc == "FrontBarrel":
            if "sem_alerta" in ex or grupo:
                quer, motivo = "Suppressor", ("abafa o tiro: não espanta o grupo" if grupo else "abafa o tiro: o animal não entra em alerta")
            elif not espingarda and any(k in cal for k in CALIBRE_FORTE):
                quer, motivo = "MuzzleBrake", "segura o coice do calibre forte: você vê o impacto"
            else:
                motivo = "sem nada na ponta do cano"
        else:
            if longe and not espingarda:
                quer, motivo = "Bipod", "apoio firme para o tiro longo"
            else:
                motivo = "sem bipé: mais leve para andar"
        if not quer:
            atual = montados.get(base)
            saida.append({"encaixe": base, "nome_encaixe": nome_enc, "id": "", "nome": "Nada", "tem": True, "preco": 0,
                          "motivo": motivo, "tirar": atual or None})
            continue
        ops = [c for c in acessorios if str(c.get("tipo") or "").startswith(base) and (quer == "Scope" or str(c.get("tipo") or "").rsplit(".", 1)[-1] == quer)
               and not c.get("desativado") and not str(c.get("tipo") or "").endswith(".Ammo")
               and (c.get("id") in comprados or (c.get("preco") or 0) > 0)]
        if quer == "Scope":
            ops = [c for c in ops if _zoom(c.get("nome")) > 1 or "reflex" in str(c.get("nome") or "").lower()]
        if not ops:
            continue
        crit = criterio or (lambda c: c.get("preco") or 0)
        meus = [c for c in ops if c.get("id") in comprados]
        esc = max(meus or ops, key=crit)
        saida.append({"encaixe": base, "nome_encaixe": nome_enc, "id": esc["id"], "nome": esc.get("nome") or esc["id"],
                      "tem": esc["id"] in comprados, "preco": esc.get("preco") or 0, "motivo": motivo,
                      "montado": montados.get(base) == esc["id"]})
    return saida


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
                f.write(prefixo_leia + "\nPara voltar a este ponto pelo app: Ajustes > Carreira > História: voltar para a cópia (com o jogo fechado).\n"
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

    # 20/12 (usuário: "colocar os cards da história dentro do jogo como faz com a ficha. Sempre que finalizar uma
    # missão, aparece o card do app na tela do jogo. Centralizada na tela mesmo. Uns 15 s pra testar")
    HIST_CARD_S = 15
    HIST_CARD_ALT = 760          # altura máxima do card na tela (pixels da imagem)

    def historia_cards_jogo(self, mid=None):
        """Os cards do fim da missão (a última cumprida, se mid for None): a tela "Missão cumprida" e, depois, a missão
        nova (ou a decisão que ficou esperando), com os mesmos dados da aba História. [(tipo, dados)]."""
        h = self.dados.get("historia") or {}
        feitas = h.get("feitas") or {}
        if mid is None:
            mid = max(feitas, key=lambda k: feitas[k].get("em") or 0, default=None)
        if not mid or mid not in feitas:
            return []
        cards = []
        t = historia._tela(h, "desc" + mid)
        if t:
            cards.append(("descoberta", t))
        p = self.historia_painel() or {}
        if p.get("decisao"):
            cards.append(("decisao", p["decisao"]))
        elif p.get("missao") and p["missao"].get("id") != mid:
            cards.append(("missao", p["missao"]))
        return cards

    def historia_card_jogo(self, mid=None, segundos=None):
        """Os cards do fim da missão no meio da tela do jogo. Só no PC com o mod; Ajustes pode desligar."""
        if self.cfg.get("historia_card_jogo", True) is False:
            return False
        try:
            cards = self.historia_cards_jogo(mid)
        except Exception as e:
            print("cards da história no jogo:", repr(e))
            return False
        # 21/12 17h: com a narração ligada e o áudio já guardado, o card fica na tela enquanto a voz lê (nunca espera a voz)
        wavs, tempos = (None, None) if segundos else self.narracao_dos_cards(cards)
        ok = bool(cards) and self.card_centro_jogo(cards, tempos or segundos)
        if ok:
            print("cards da história no jogo:", ", ".join(t for t, _ in cards) + (" (com voz)" if wavs else ""))
            if wavs:
                self.narracao_tocar(wavs, tempos, card=self._hcard_seq if self.narracao_mod_avisa() else None)
        return ok

    def card_centro_jogo(self, cards, segundos=None):
        """Desenha os cards [(tipo, dados)] e avisa o mod (cards\\historia_pronto.txt = seq, depois arquivo e segundos de
        cada card, um atrás do outro). Só no PC com o mod."""
        if os.name != "nt" or not self.cfg.get("pasta_mod") or not cards:
            return False
        try:
            import historia_png
            from caminhos import WEB_DIR
            pasta = self.caminho("cards")
            os.makedirs(pasta, exist_ok=True)
            self._hcard_seq = getattr(self, "_hcard_seq", int(time.time()) % 100000) + 1
            partes = []
            for n, (tipo, dd) in enumerate(cards):
                img = {"descoberta": historia_png.desenhar_descoberta, "missao": historia_png.desenhar_missao,
                       "decisao": historia_png.desenhar_decisao}[tipo](dd, WEB_DIR)
                fator = min(0.75, self.HIST_CARD_ALT / img.height)     # cabe na tela de 1080p, no meio, com folga
                img = img.resize((round(img.width * fator), round(img.height * fator)), historia_png.Image.LANCZOS)
                nome = f"historia_{self._hcard_seq}_{n}.png"
                img.save(os.path.join(pasta, nome))
                seg = segundos[n] if isinstance(segundos, (list, tuple)) else segundos      # um tempo por card ou o mesmo
                partes += [nome, str(int(seg or self.HIST_CARD_S))]
            tmp = os.path.join(pasta, "historia_pronto.tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write("\t".join([str(self._hcard_seq)] + partes))
            os.replace(tmp, os.path.join(pasta, "historia_pronto.txt"))
            for velho in os.listdir(pasta):
                if velho.startswith("historia_") and velho.endswith(".png") and not velho.startswith(f"historia_{self._hcard_seq}_"):
                    try:
                        if time.time() - os.path.getmtime(os.path.join(pasta, velho)) > 300:
                            os.remove(os.path.join(pasta, velho))
                    except OSError:
                        pass
            return True
        except Exception as e:
            print("card no meio da tela do jogo:", repr(e))
            return False

    def historia_pegadas_rapidas(self, ligar):
        """19/12 (usuário: "linkar com o jogo o momento em que registra a leitura da pegada"): pegadas_missao.txt = "1"
        enquanto houver missão de pegadas da história; aí o mod lê o contador do jogo logo depois de cada aviso de
        pegada, em vez de esperar a leitura de cada minuto. Grava só quando muda."""
        if getattr(self, "_hist_peg", None) == ligar:
            return
        try:
            with open(self.caminho("pegadas_missao.txt"), "w", encoding="utf-8") as f:
                f.write("1" if ligar else "0")
            self._hist_peg = ligar
        except OSError:
            pass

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

    # ------------------------------------------------------------ o grande do lago e o herdeiro (animais de verdade do save)
    def _historia_machos(self, pop, especie, chave=None):
        """Machos vivos da espécie no censo do save (só os do bando `chave`, se vier), fora os que você já abateu.
        Cada um sai com "_classe" (0 filhote … 5 veterano; None sem régua)."""
        import painel
        maior = populacao._maiores(pop)
        abatidos = {str(x.get("id")) for x in self.dados.get("abates") or []}
        out = []
        for b in pop["animais"].values():
            if b.get("sexo") != 0 or not historia._casa(b.get("especie"), especie) or str(b.get("id")) in abatidos:
                continue
            if chave and painel._chave_bando(b) != chave:
                continue
            out.append(dict(b, _classe=populacao.classe_idx(b.get("idade_dias"), b.get("especie"), maior.get(b.get("especie")))))
        return out

    def _historia_bandos_lago(self, pop, especie):
        """Bandos da espécie do mais perto do lago ao mais longe: [(chave do bando no censo, centro {x, y, zonas})].
        Só responde com o caçador na reserva: as áreas do mapa e a leitura dos bandos são da reserva em que ele está.
        Liga o bando do censo ao bando do mapa pelo que o app já aprendeu e pela leitura ao vivo (simulacao.bandos_vivos)."""
        import painel
        import simulacao
        centros = painel.centros_bandos(self)
        da_esp = {g: c for g, c in centros.items() if historia._casa(c.get("especie"), especie)}
        por_g = {}
        try:
            for g, v in simulacao.bandos_vivos(self, pop, centros).items():
                if g in da_esp and v.get("chave"):
                    por_g[g] = v["chave"]
        except Exception as e:
            print("história: bandos ao vivo:", repr(e))
        for chave, votos in ((self.dados.get("bando_zonas") or {}).get(self.nivel() or "") or {}).items():
            g = painel._g_aprendido(votos)
            if g in da_esp:
                por_g[g] = chave                    # o que já foi aprendido vale mais que a leitura de agora
        ordem = sorted(por_g, key=lambda g: math.hypot(da_esp[g]["x"] - LAGO["x"], da_esp[g]["y"] - LAGO["y"]))
        return [(por_g[g], da_esp[g]) for g in ordem]

    def _historia_info(self, b):
        """O que a aba mostra do animal escolhido: classe de idade e troféu estimado (potencial × pontos máximos)."""
        info = {"classe": populacao.CLASSES[b["_classe"]] if isinstance(b.get("_classe"), int) else None,
                "potencial": b.get("potencial"), "pontos_est": None, "medalha_est": None}
        try:
            e = self.dados_especie_jogo(b.get("especie")) or {}
            med, mx = censo.medalhas_do_sexo(e, 0)
            if isinstance(mx, (int, float)) and isinstance(b.get("potencial"), (int, float)):
                info["pontos_est"] = round(b["potencial"] * mx)
                info["medalha_est"] = MEDALHA_PT.get(censo.nivel_medalha(med, b["potencial"] * mx))
        except Exception as e:
            print("história: troféu estimado:", repr(e))
        return info

    def historia_lago(self, h, m, a):
        """Missões "o_grande" e "o_herdeiro": escolhe no censo do save os dois animais e confere se continuam vivos.
        O grande = o macho adulto de maior potencial entre os bandos de uapitis que vivem a até 2,5 km do lago (17/12,
        usuário: "se tiver um animal platina, seria lindo abater": no save dele o bando colado no lago só tinha macho de
        prata, e a 1 km havia um de ouro); o bando dele passa a ser "o bando do lago". O herdeiro = o melhor macho novo
        do mesmo bando. Sumiu do save ou foi abatido fora da missão: escolhe de novo, do mesmo jeito, e avisa.
        Sem censo, não escolhe (vale qualquer macho: historia.alvo_lago devolve None). Só leitura: nada muda no jogo."""
        pop = self.pop_aqui(m["nivel"])
        if not pop or not pop.get("animais"):
            return
        esp = m["especie"]
        lg = dict(h.get("lago") or {})
        quer_herdeiro = bool((m.get("cond") or {}).get("o_herdeiro"))
        vivos = {str(b["id"]): b for b in self._historia_machos(pop, esp)}
        ok_g = lg.get("grande") is not None and str(lg["grande"]) in vivos
        ok_h = not quer_herdeiro or (lg.get("herdeiro") is not None and str(lg["herdeiro"]) in vivos) or lg.get("sem_herdeiro")
        if ok_g and ok_h:
            return
        aqui = self.em_reserva() and self.nivel() == m["nivel"]
        adulto = lambda b: (b.get("_classe") if isinstance(b.get("_classe"), int) else 3) >= 3
        novo_ = lambda b: (b.get("_classe") if isinstance(b.get("_classe"), int) else 3) in (1, 2)
        forca = lambda b: (b.get("potencial") or 0, b.get("chifre") or 0)
        chave, centro = lg.get("chave"), None
        if not ok_g:
            grupos = []                                      # grupos de [(chave, centro)] por ordem de escolha; no grupo ganha o maior macho
            if aqui:                                         # os bandos perto do lago concorrem juntos; depois, um a um, do mais perto ao mais longe
                bl = self._historia_bandos_lago(pop, esp)
                perto = [x for x in bl if math.hypot(x[1]["x"] - LAGO["x"], x[1]["y"] - LAGO["y"]) / 100 <= LAGO_RAIO_M]
                grupos += ([perto] if perto else []) + [[x] for x in bl if x not in perto]
            if not grupos and chave and self._historia_machos(pop, esp, chave):
                grupos.append([(chave, None)])               # sem saber onde os bandos vivem: o próximo maior do bando de antes
            escolha = None
            # o herdeiro que você poupou não vira o grande enquanto houver outro macho (na história ele segue à frente do bando)
            poupado = str(lg.get("herdeiro")) if historia.opcao(h, 4) == "A" and lg.get("herdeiro") is not None else None
            # adulto; senão adulto jovem; senão o que houver; por último, até o herdeiro poupado
            for passo, sem_poupado in ((adulto, True), (lambda b: (b.get("_classe") or 0) >= 2, True), (lambda b: True, True), (lambda b: True, False)):
                for grupo in grupos:
                    ms = [(b, ch, ce) for ch, ce in grupo for b in self._historia_machos(pop, esp, ch)
                          if passo(b) and not (sem_poupado and str(b["id"]) == poupado)]
                    if ms:
                        escolha = max(ms, key=lambda t: forca(t[0]))
                        break
                if escolha:
                    break
            if not escolha:
                # não deu para saber onde os bandos vivem (fora da reserva, ou a leitura ainda não chegou): espera um pouco
                # na reserva e então escolhe o melhor macho adulto da reserva inteira (o círculo fica o do roteiro)
                if not aqui:
                    return
                a.setdefault("lago_desde", time.time())
                if time.time() - a["lago_desde"] < LAGO_ESPERA_S:
                    return
                ms = [b for b in vivos.values() if adulto(b)] or list(vivos.values())
                if not ms:
                    a["solto"] = sorted(set(a.get("solto") or []) | {"o_grande", "o_herdeiro"})   # não há macho no save: vale qualquer um
                    return
                import painel
                g = max(ms, key=forca)
                escolha = (g, painel._chave_bando(g), None)
            g, chave, centro = escolha
            trocou = lg.get("grande") is not None
            lg.update(grande=g["id"], grande_info=self._historia_info(g), chave=chave)
            lg.pop("sem_herdeiro", None)
            if centro:
                raio = max([1200] + [math.hypot(z["x"] - centro["x"], z["y"] - centro["y"]) / 100 + 150 for z in centro.get("zonas") or []])
                lg["circulo"] = {"x": round(centro["x"], -2), "y": round(centro["y"], -2), "raio_m": int(min(raio, 2500))}
            if trocou:
                lg["grande_trocou"] = time.time()
                if (m.get("cond") or {}).get("o_grande"):
                    a.pop("longe", None)
                    historia._avisar(h, "História: o grande do lago não está mais vivo. O maior macho que ficou perto do lago passa a ser o grande.")
            print(f"história: o grande do lago é o {g['id']} (bando {chave}, potencial {g.get('potencial')})")
            if lg.get("herdeiro") is not None and str(lg["herdeiro"]) == str(g["id"]):
                lg["herdeiro"] = None
        if quer_herdeiro and not (lg.get("herdeiro") is not None and str(lg["herdeiro"]) in vivos and str(lg["herdeiro"]) != str(lg["grande"])):
            outros = [b for b in self._historia_machos(pop, esp, lg.get("chave")) if str(b["id"]) != str(lg["grande"]) and (b.get("_classe") or 1) >= 1]
            novos = [b for b in outros if novo_(b)] or outros
            if novos:
                hd = max(novos, key=forca)
                if lg.get("herdeiro") is not None:
                    lg["herdeiro_trocou"] = time.time()
                    historia._avisar(h, "História: o herdeiro não está mais no bando. O melhor macho novo que ficou passa a ser o herdeiro.")
                lg.update(herdeiro=hd["id"], herdeiro_info=self._historia_info(hd))
                print(f"história: o herdeiro é o {hd['id']} (bando {lg.get('chave')}, potencial {hd.get('potencial')})")
            else:
                lg.update(herdeiro=None, herdeiro_info=None, sem_herdeiro=True)   # o bando só tem o grande: vale qualquer macho
                a["solto"] = sorted(set(a.get("solto") or []) | {"o_herdeiro"})
        h["lago"] = lg
        self._hist_kit = None
        self.salvar_pendente = True

    def historia_ensaio(self):
        """Conferência, só leitura e só no PC (/api/historia_ensaio): quem o app escolheria AGORA como o grande do lago e
        o herdeiro, num rascunho que não toca na história em andamento; e o que o jogo diz sobre estrutura de caça."""
        import simulacao
        h, a = {"iniciada": 1, "escolhas": [], "lago": None}, {"solto": [], "lago_desde": 0}
        m = historia.resolver(historia.MISSAO["10.6"], h)
        guardado = (getattr(self, "_hist_kit", None), self.salvar_pendente)
        try:
            self.historia_lago(h, m, a)
        finally:
            self._hist_kit, self.salvar_pendente = guardado
        pop = self.pop_aqui(m["nivel"])
        return {"lago": h.get("lago"), "solto": a.get("solto"), "em_reserva": bool(self.em_reserva()), "nivel": self.nivel(),
                "censo": len((pop or {}).get("animais") or {}), "bichos_ao_vivo": len(simulacao.bichos(self) or {}),
                "estrutura": (self.estado or {}).get("estrutura"), "na_estrutura": getattr(self, "na_estrutura", None)}

    def historia_perto(self, a):
        """12.7: o grande já foi marcado de longe. Distância de agora entre o caçador e ele (pelo que o jogo mostra perto)."""
        alvo, pos = str((a.get("longe") or {}).get("id")), (self.estado or {}).get("pos")
        if not isinstance(pos, dict):
            return
        an = self.cache.json(self.caminho("animais.json"), None) or {}
        if time.time() - (an.get("ts") or 0) > 30:
            return
        b = next((x for x in an.get("animais") or [] if str(x.get("id")) == alvo and isinstance(x.get("x"), (int, float))), None)
        if b:
            historia.avaliar_perto(self.dados, alvo, math.hypot(b["x"] - pos["x"], b["y"] - pos["y"]) / 100)

    def _historia_arma_escolhida(self, m, serve, cal):
        """20/12 (usuário: "a sugestão de armas da missão, dê o modelo exato da arma e munição e vá alternando entre elas.
        Assim faz com que o jogador conheça a maioria das armas do jogo, sempre de acordo com a espécie e dentro da
        permissão da arma e munição"). Entre as armas do tipo e do calibre da missão: primeiro as que você ainda não
        usou na história, e entre elas uma diferente a cada missão (pelo número da missão); a munição também varia.
        A escolha fica guardada na missão aberta e não muda depois (nem ao comprar ou trocar de arma)."""
        if not serve:
            return None
        h = self.dados.get("historia") or {}
        a_atv = h.get("ativa") or {}
        aberta = a_atv.get("id") == m["id"]
        guard = a_atv.get("kit_escolha") if aberta else None
        if guard:
            for a, mus in serve:
                if a["id"] == guard.get("arma"):
                    mu = next((x for x in mus if x["id"] == guard.get("municao")), None)
                    if mu:
                        return a, mu
        usadas = {str(f.get("arma") or "") for f in (h.get("feitas") or {}).values() if f.get("arma")}
        giro = int(hashlib.md5(m["id"].encode()).hexdigest()[:6], 16)
        novas = [p for p in serve if str(p[0].get("item") or "") not in usadas]
        grupo = sorted(novas or serve, key=lambda p: p[0].get("nome") or "")
        a, mus = grupo[giro % len(grupo)]
        certas = [x for x in mus if x.get("calibre") == cal] or mus
        certas = sorted(certas, key=lambda x: x.get("nome") or "")
        mu = certas[(giro // 7) % len(certas)]
        if aberta:
            a_atv["kit_escolha"] = {"arma": a["id"], "municao": mu["id"]}
            self.salvar_pendente = True
        return a, mu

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
                        if not _tipo_ok(m.get("arma_txt"), a.get("subtipo")) or (a.get("dlc") and not a.get("tem")):
                            continue
                        mu = [x for x in a.get("municoes") or [] if str(x.get("calibre") or "").startswith(m.get("calibre") or cal)]
                        if mu:
                            serve.append((a, mu))
                    esc = self._historia_arma_escolhida(m, serve, cal)
                    if esc:
                        a, mu = esc
                        r["arma"] = {"id": a["id"], "nome": a["nome"], "tem": bool(a.get("tem")), "slot": a.get("slot"), "preco": a.get("preco")}
                        r["municao"] = {"id": mu["id"], "nome": mu["nome"], "tem": bool(mu.get("tem"))}
                        try:
                            cat = {c.get("id"): c for c in self.catalogo() if isinstance(c, dict)}
                            comprados = {x.get("id") for x in self.equipamento().get("comprados") or []}
                            acs = [c for c in cat.values() if str(c.get("tipo") or "").startswith(ACESSORIO)]
                            mont = {e.get("encaixe"): e.get("atual") for e in a.get("acessorios") or [] if e.get("atual")}
                            r["acessorios"] = plano_acessorios(m, (cat.get(a["id"]) or {}).get("compat"), acs, comprados, mont)
                        except Exception as e:
                            print("história: acessórios da missão:", repr(e))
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
        p["narracao"] = self.narracao_ligada()
        p["volume_narracao"] = self.voz_volume("narracao")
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
                # 20/12: mira, ponta do cano e bipé da missão vão junto. Acessório da loja só entra se o dinheiro der.
                cred = ((self.estado or {}).get("moedas") or {}).get("Currency.Credits") or 0
                sobra = cred - (0 if kit["arma"]["tem"] else (kit["arma"].get("preco") or 0))
                acs, fora = {}, []
                for x in kit.get("acessorios") or []:
                    if x["id"] == "":
                        if x.get("tirar"):
                            acs[x["encaixe"]] = ""
                        continue
                    if x.get("montado"):
                        continue
                    if not x["tem"]:
                        if x["preco"] > sobra:
                            fora.append(x["nome"])
                            continue
                        sobra -= x["preco"]
                    acs[x["encaixe"]] = x["id"]
                res = self.aplicar_sugestao(m["especie"], {"tipo": "arma", "arma": kit["arma"]["id"], "espaco": corpo.get("espaco"),
                                                           "municao": kit["municao"]["id"], "acessorios_missao": acs})
                if fora and res.get("ok"):
                    res["msg"] = "Sem créditos para " + ", ".join(fora) + ": monte depois, quando tiver o dinheiro."
                return res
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
        if not isinstance(self.dados.get("historia"), dict):
            return self.historia_pegadas_rapidas(False)
        h = historia.estado(self.dados)          # jornada da versão antiga da história volta para a capa aqui
        if not h.get("iniciada"):
            return self.historia_pegadas_rapidas(False)
        agora = time.time()
        m, a = historia.missao_ativa(self.dados), h.get("ativa")
        if m and a:
            if not a.get("preparada"):
                self.historia_preparar(m, a)
            cond = m.get("cond") or {}
            if (cond.get("o_grande") or cond.get("o_herdeiro")) and agora - getattr(self, "_hist_lago_em", 0) > LAGO_A_CADA_S:
                self._hist_lago_em = agora
                try:
                    self.historia_lago(h, m, a)
                except Exception as e:
                    print("história: o grande do lago:", repr(e))
            if a.get("longe") and self.em_reserva():
                self.historia_perto(a)
                m, a = historia.missao_ativa(self.dados), h.get("ativa")     # chegou perto: a missão pode ter fechado
        if m and a:
            cond = m.get("cond") or {}
            mao = self.cache.json(self.caminho("arma_mao.json"), None)
            # 19/12 (melhoria 4): arma_mao.json só é gravado quando o item da mão MUDA; o chamador que já estava na mão
            # ao abrir a missão também vale enquanto o jogo está numa reserva (antes só valia trocado nos últimos 30 s)
            if isinstance(mao, dict) and "Caller" in str(mao.get("classe") or "") and (
                    agora - (mao.get("ts") or 0) < 30 or self.em_reserva()):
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
                # 20/12: extra "com cão em campo" no rastro = o cão estava com você quando a missão fechou
                h.setdefault("agora", {})["cao"] = bool((self.estado or {}).get("cao"))
                total = self.historia_pegadas(m)
                if total is not None:
                    historia.avaliar_pegadas(self.dados, total)
        self.historia_pegadas_rapidas(bool(m and a and m["tipo"] == "rastro" and not h.get("pausada")))
        av = h.pop("aviso", None)
        if av and agora - (av.get("ts") or 0) < 120:
            card_meio = av.get("tipo") == "historia_ok" and self.historia_card_jogo()
            self.avisar(av["texto"], titulo="A Linhagem" if av.get("tipo") == "historia_ok" else None, sub="História",
                        tipo="historia", card=av.get("tipo") == "historia_ok" and not card_meio)
        a = h.get("ativa") or {}
        assin = (len(h.get("feitas") or {}), a.get("id"), len(a.get("contados") or []), a.get("pegadas"), len(a.get("marcados") or {}),
                 a.get("recomecos"), len(h.get("quase") or []), len(h.get("caminho") or []), h.get("pausada"), a.get("ajuda"),
                 len(a.get("chamadores") or []), len(a.get("chamarizes") or []), len(h.get("escolhas") or []), h.get("final"), h.get("divida"),
                 a.get("preparada"), tuple(x.get("status") for x in h.get("pagamentos") or []), len(h.get("lidos") or []),
                 (h.get("lago") or {}).get("grande"), (h.get("lago") or {}).get("herdeiro"), bool(a.get("longe")), tuple(a.get("solto") or []))
        self.narracao_preparar()
        if assin != getattr(self, "_hist_assin", None):
            if getattr(self, "_hist_assin", None) is not None:
                self.salvar_pendente = True
                self._snap = None
            self._hist_assin = assin
