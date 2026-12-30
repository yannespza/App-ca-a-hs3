"""Cards do app dentro do jogo: ficha do animal, cards de som e de indício, tocaia e barracas no mapa do jogo.
Saiu de companion.py em 03/12/2026 (divisão do arquivo grande, sem mudar o que o app faz). A classe Companion
herda estes métodos (CardsJogo)."""
import glob
import hashlib
import json
import math
import os
import re
import threading
import time

import censo
import compat
import earl_animais
import genetica
import manejo
import missoes
import painel
import extras
import populacao
from caminhos import WEB_DIR
from especies import SEXO, TITULOS_JOGO, direcao, distancia_m, grupo_de, nome_especie, nome_pelagem


# 10/12 11h21 (usuário: "vamos testar aumentar: 300 m pra chamar animal, 200 m pra acuar e trazer"). Metros.
# Fábrica lida do jogo em 10/12 11h17 (sonda_acuar, DA_CompanionSettings).
CAO_ALCANCE_FABRICA = {"faro": 80, "ouvido": 250, "visao": 55, "trabalho": 80, "acuar": 100, "trazer": 40}
# trabalho (OperationalRange) = até onde o cão atende o comando. Teste 11h51: com 200 m os 3 cães vieram sozinhos de
# 184 m e não ouviram de 255 m; o usuário pediu 300 m para chamar.
# 12h07 (usuário: "valores menos extrapolados: acuar e trazer no máximo a uns 150 m do animal alvo; o comando deve
# servir tanto pra me escutar quanto pra alcançar o animal"): tudo a 150 m. O ouvido fica nos 250 m de fábrica (já
# passa de 150 m).
CAO_ALCANCE_MAIOR = {"faro": 150, "ouvido": 250, "visao": 150, "trabalho": 150, "acuar": 150, "trazer": 150}

# 30/12 (dono: "as duas então; escolha por mapa; as do Colorado camuflada, as do Texas deserto"). reserva → (pedaço do nome do mapa no
# jogo, lona de fábrica). As imagens ficam em mod/HS3Discovery/icones/barraca_lona_*.
BARRACA_LONAS = ("deserto", "camuflada", "verde")
BARRACA_FABRICA = {"Colorado": ("Colorado", "camuflada"), "Texas": ("Texas", "deserto"), "Polônia": ("Poland", "camuflada")}


class CardsJogo:
    # --- card do app dentro do jogo (o mod troca a arte do card "Animal avistado" por esta imagem)
    def card_no_jogo_ligado(self):
        ruins = compat.ruins(self.dados.get("compat"))
        return (os.name == "nt" and self.cfg.get("card_no_jogo", True) is True and bool(self.cfg.get("pasta_mod"))
                and not ({"card", "binoculo"} & ruins))

    def escrever_barracas_jogo(self):
        """Barracas do app no mapa do jogo, com a viagem rápida do jogo (Scripts\\barracas.lua lê barracas_jogo.txt)."""
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        if not self.em_reserva() and getattr(self, "_barracas_jogo", None):
            return          # 30/12 17h10: um atraso do app não tira as barracas do jogo (a lista já diz de que reserva é)
        bs = [b for b in self.barracas() if not b.get("pendente")] if self.em_reserva() else []
        # 08/12 06h50 (usuário: "barracas não guardam posição em lugares altos; teleporte para dentro da terra, desmaio"):
        # a viagem pelo MAPA DO JOGO chegava em 4 pontos a 10 m da barraca, na altura dela + 2,5 m; em morro o chão ali
        # é mais alto e você nascia dentro da terra. O 6º campo leva a chegada exata (onde você ficou de pé), a mesma
        # do botão "Ir" do app; barracas.lua põe os 4 pontos nela.
        def chegada(b):
            ch = b.get("chegada") if isinstance(b.get("chegada"), dict) else None
            if not (ch and ch.get("z")):
                return ""
            z = self.altura_segura(ch["x"], ch["y"], ch["z"], "barraca no mapa do jogo")     # nunca abaixo do terreno medido
            return f"\t{ch['x']:.1f},{ch['y']:.1f},{z:.1f}"
        corpo = "".join(f"{b['id']}\t{b['x']:.1f}\t{b['y']:.1f}\t{b.get('z') or 0:.1f}\t{' '.join(str(b.get('nome') or 'Barraca').split())}"
                        f"{chegada(b)}\n" for b in bs)
        versao = hashlib.md5((nivel + corpo).encode("utf-8")).hexdigest()[:10]
        texto = f"#versao {versao} {nivel}\n{corpo}"
        if texto == getattr(self, "_barracas_jogo", None):
            return
        with open(os.path.join(pasta, "barracas_jogo.txt"), "w", encoding="utf-8") as f:
            f.write(texto)
        self._barracas_jogo = texto

    def escrever_emboscada_jogo(self, forcar=False):
        """02/12: a tocaia do app no mapa do jogo (Scripts\\barracas.lua lê emboscada_jogo.txt): o ponto de espera,
        a zona e pontos da rota que ainda falta andar. Sem viagem rápida. Os pontos da rota ficam em distâncias fixas
        ao longo do caminho (não andam com você); os que ficaram para trás somem."""
        pasta, nivel = self.cfg.get("pasta_mod"), self.nivel()
        if not pasta or not nivel:
            return
        e = getattr(self, "emboscada_ativa", None)
        pos = (self.estado or {}).get("pos")
        # 02/12 (monitoramento, indo de carro): longe do ponto (> 400 m) a rota muda a cada desvio da estrada; o mapa
        # do jogo só é regravado a cada 45 s (perto, a cada 8 s)
        intervalo = 8
        if e and isinstance(pos, dict) and isinstance(e.get("espera"), dict):
            if math.hypot(pos["x"] - e["espera"]["x"], pos["y"] - e["espera"]["y"]) / 100 > 400:
                intervalo = 45
        if not forcar and time.time() - getattr(self, "_emb_jogo_em", 0) < intervalo:
            return
        self._emb_jogo_em = time.time()
        linhas = []
        if (e and self.cfg.get("emboscada_no_jogo", True) is not False and self.em_reserva()
                and e.get("nivel") in (None, nivel) and isinstance(pos, dict)):
            # altura fixa enquanto há tocaia (no mapa ela não importa; mudar com o seu passo regravava tudo)
            zm = getattr(self, "_emb_z_mapa", None)
            if not zm or zm[0] != (nivel, e.get("criada")):
                zm = self._emb_z_mapa = ((nivel, e.get("criada")), round((pos.get("z") or 0) / 1000) * 1000)
            z = zm[1]
            esp, zona = e["espera"], e["zona"]
            linhas.append(("emb_alvo", esp["x"], esp["y"], z, "Espreita: espere aqui", "alvo"))
            linhas.append(("emb_zona", zona["x"], zona["y"], z, ("Bando agora" if zona.get("vivo") else f"Zona de {zona.get('tipo_nome') or 'animais'}") + f" ({e.get('especie_nome') or ''})".replace(" ()", ""), "zona"))
            rota = [p for p in e.get("rota") or [] if isinstance(p, dict) and "x" in p]
            d = lambda a, b: math.hypot(a["x"] - b["x"], a["y"] - b["y"]) / 100
            if len(rota) >= 2:
                # onde você está na rota (em metros desde o começo dela): o que ficou para trás não aparece
                ja, acum = 0.0, 0.0
                melhor = math.inf
                for i in range(1, len(rota)):
                    a_, b_ = rota[i - 1], rota[i]
                    L = d(a_, b_)
                    if L > 0:
                        t = max(0.0, min(1.0, ((pos["x"] - a_["x"]) * (b_["x"] - a_["x"]) + (pos["y"] - a_["y"]) * (b_["y"] - a_["y"])) / (L * 100) ** 2))
                        q = {"x": a_["x"] + (b_["x"] - a_["x"]) * t, "y": a_["y"] + (b_["y"] - a_["y"]) * t}
                        if d(q, pos) < melhor:
                            melhor, ja = d(q, pos), acum + L * t
                    acum += L
                # 02/12 (monitoramento): a rota é refeita a partir de onde você está, e as marcas contadas do começo
                # mudavam todas de lugar a cada 8 s (o mod regravava 20 itens no mapa do jogo sem parar). Agora as
                # marcas são contadas do ponto de espera para trás (a ponta da rota não muda) e a posição vai em passos
                # de 5 m; o nome da marca é a distância até o ponto de espera.
                total = acum
                marcas = []
                k = 1
                while total - 110.0 * k > ja + 30 and len(marcas) < 20:
                    marcas.append(total - 110.0 * k)
                    k += 1
                marcas.sort()
                acum, mi = 0.0, 0
                for i in range(1, len(rota)):
                    a_, b_ = rota[i - 1], rota[i]
                    L = d(a_, b_)
                    while L > 0 and mi < len(marcas) and marcas[mi] <= acum + L:
                        t = (marcas[mi] - acum) / L
                        q = {"x": a_["x"] + (b_["x"] - a_["x"]) * t, "y": a_["y"] + (b_["y"] - a_["y"]) * t}
                        if d(q, esp) > 50:
                            falta_m = int(round((total - marcas[mi]) / 110.0)) * 110
                            linhas.append((f"emb_r{falta_m}", round(q["x"] / 500) * 500, round(q["y"] / 500) * 500,
                                           round(z / 1000) * 1000, "Rota da espreita", "rota"))
                        mi += 1
                    acum += L
        # 04/12: paradas do modo rota (andar automático), numeradas (ícones emb_parada1..9.png)
        if self.em_reserva() and self.modo_rota():
            zp = round(((pos or {}).get("z") or 0) / 1000) * 1000 if isinstance(pos, dict) else 0
            for p in self.paradas():
                linhas.append((f"par{p['n']}", p["x"], p["y"], p.get("z") or zp, f"Rota: parada {p['n']}", f"parada{p['n']}"))
        corpo = "".join(f"{i}\t{x:.1f}\t{y:.1f}\t{zz:.1f}\t{' '.join(str(nm).split())}\t{t}\n" for i, x, y, zz, nm, t in linhas)
        versao = hashlib.md5((nivel + corpo).encode("utf-8")).hexdigest()[:10]
        texto = f"#versao {versao} {nivel}\n{corpo}"
        if texto == getattr(self, "_emboscada_jogo", None):
            return
        with open(os.path.join(pasta, "emboscada_jogo.txt"), "w", encoding="utf-8") as f:
            f.write(texto)
        self._emboscada_jogo = texto

    def situacoes_ligadas(self):
        ruins = compat.ruins(self.dados.get("compat"))
        return (os.name == "nt" and self.cfg.get("cards_situacao", True) is True and bool(self.cfg.get("pasta_mod"))
                and not ({"card", "situacoes"} & ruins))

    def abate_card_ligado(self):
        """Canal de aviso no jogo (antigo card de abate; hoje o aviso do carro): ligado junto com os cards de situação."""
        return self.situacoes_ligadas()

    MEDALHAS = {1: ("Bronze", (150, 98, 52)), 2: ("Prata", (140, 150, 160)), 3: ("Ouro", (196, 150, 30)), 4: ("Platina", (90, 170, 200))}

    def dados_especie_jogo(self, esp):
        """Entrada da espécie no jogo_dados.json (faixas de medalha, pontos máximos, preço da taxidermia)."""
        dados = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
        esp = esp or ""
        for e in dados.get("especies", []):
            t = e.get("tag") or ""
            if t and (t == esp or esp.startswith(t + ".") or t.startswith(esp + ".")):
                return e
        return None

    def taxidermia_possivel(self, a, id_, esp):
        """Ficha do avistamento (02/12): "Possível taxidermia" para o animal que pode dar troféu de ouro.
        Estimativa: nos seus abates, os pontos de troféu batem com genética × pontos máximos da espécie em aves,
        lobo e urso; em cervos e carneiros machos a idade soma mais (sai acima disso). Por isso vale também quem
        está entre os 3 melhores machos adultos da espécie na reserva pelo censo. É estimativa, não a medalha."""
        e = self.dados_especie_jogo(esp) or {}
        med, mx = censo.medalhas_do_sexo(e, a.get("sexo"))
        ouro = next((v for k, v in med.items() if k.split(".")[-1] == "Gold"), None)
        gen = a.get("genetica")
        motivo = None
        if isinstance(gen, (int, float)) and isinstance(mx, (int, float)) and isinstance(ouro, (int, float)) and ouro > 0:
            est = genetica.pontos(esp, a.get("sexo"), gen, mx)       # 29/12: reta dos abates
            if est >= ouro:
                diam = next((v for k, v in med.items() if k.split(".")[-1] in ("Platinum", "Diamond")), None)
                motivo = f"pode dar {'platina' if isinstance(diam, (int, float)) and est >= diam else 'ouro'} (cerca de {est:.0f} pts; ouro a partir de {ouro:.0f})"
        if not motivo:
            try:
                dq = censo.destaque(self.pop_aqui(), id_, esp)
                if dq and dq.get("posicao") and dq["posicao"] <= 3 and (dq.get("de") or 0) >= 3:
                    motivo = f"um dos 3 melhores machos da reserva ({dq['posicao']}º de {dq['de']})"
            except Exception:
                pass
        if not motivo:
            return None
        preco = e.get("preco_taxidermia")
        return {"motivo": motivo, "preco": preco if isinstance(preco, (int, float)) and preco > 0 else None}

    # ---- ficha do app na tela de abate do jogo (22/12; pedido do usuário, opção B)
    FATAL_ORDEM = ("Heart", "Brain", "Artery", "Spine", "Lungs", "Liver", "Stomach", "Guts")
    FATAL_LADO = {"Left": " esquerdo", "Right": " direito"}

    def painel_abate_ligado(self):
        return os.name == "nt" and self.cfg.get("painel_abate", True) is not False and bool(self.cfg.get("pasta_mod"))

    def painel_abate_dados(self, ab):
        """O que a ficha da tela de abate mostra (painel_abate_png). Só o que se sabe na hora do abate: o save com cada
        tiro chega minutos depois. A nota e a medalha ficam de fora (o jogo mostra em "Revelar pontuação")."""
        num = lambda v, c=0: f"{v:,.{c}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
        ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        esp = ab.get("especie") or ab.get("especie_jogo")
        p = {"nome": ab.get("especie_nome") or nome_especie(esp) or ab.get("grupo_nome") or "Animal",
             "sexo": ab.get("sexo_nome") if ab.get("sexo_nome") in ("Macho", "Fêmea") else None, "classe": self.classe_idade(ab)}
        if p["sexo"] == "Fêmea" and p["classe"]:           # "Fêmea adulta", não "Fêmea adulto"
            p["classe"] = re.sub(r"(adult|madur|velh|idos|veteran)o\b", r"\1a", p["classe"], flags=re.I)
        if ok(ab.get("idade_dias")):
            anos = ab["idade_dias"] / 365
            p["idade"] = f"{num(anos, 1)} ano{'s' if anos >= 2 else ''}"
        if ok(ab.get("peso_kg")) and ab["peso_kg"] > 0:
            p["peso"] = f"{num(ab['peso_kg'], 1 if ab['peso_kg'] >= 10 else 2)} kg"
        tags = [str(o) for o in ab.get("orgaos") or []]
        tag = next((t for q in self.FATAL_ORDEM for t in tags if f".{q}" in t), None) or next(iter(tags), None)
        if tag:
            lado = self.FATAL_LADO.get(tag.split(".")[-1], "") if ".Lungs" in tag else ""
            p["fatal"] = missoes.nome_orgao(tag) + lado
            nome = "tagicon_" + tag.replace(".", "_") + ".png"
            arq = next((c for c in (self.caminho(os.path.join("img", nome)), self.caminho(os.path.join("img", nome.rsplit("_", 1)[0] + ".png")))
                        if os.path.isfile(c)), None)
            p["fatal_img"] = arq
        cal = ab.get("calibre")
        vento = ab.get("vento_ms")
        p["numeros"] = [("Distância", num(ab["distancia_m"]), "m") if ok(ab.get("distancia_m")) else None,
                        ("Vento", num(vento * 3.6), "km/h") if ok(vento) else None,
                        ("Calibre", extras.nome_calibre(cal), "") if cal and cal != "None" else None]
        arma = str(ab.get("arma") or "")
        if arma:
            jd = self.cache.json(self.caminho("jogo_dados.json"), None) or {}
            p["arma"] = next((c["nome"] for c in jd.get("itens") or [] if (c.get("item") or "").split(":")[-1] == arma and c.get("nome")),
                             arma.replace("ID_", "", 1).replace("_", " "))
        p["genetica"], p["potencial"] = ab.get("genetica"), ab.get("potencial")
        ci = ab.get("censo_info") or {}
        if ci.get("n"):
            p["bando"] = str(ci["n"])
            p["bando_sub"] = ", ".join(f"{ci.get(k) or 0} {a if ci.get(k) == 1 else b}" for k, a, b in
                                       (("machos", "macho", "machos"), ("femeas", "fêmea", "fêmeas")))
        s = ab.get("segundos_ate_morte")                 # relógio do jogo: 4 vezes mais rápido
        if ok(s) and s < 1:
            p["depois"] = "caiu na hora"
        elif ok(s) and s < 3600:
            t = f"{max(1, round(s / 4))} s" if s < 360 else f"{round(s / 240)} min"
            c = ab.get("correu_m")
            p["depois"], p["depois_sub"] = (f"{num(c)} m", f"em {t}") if ok(c) and c >= 1 else (t, "até morrer")
        pel = nome_pelagem(ab.get("lendario"))
        if pel != "Comum":
            p["dica"] = f"{pel}: vale empalhar" if pel != "Rara" else "Pelagem rara: vale empalhar"
        else:
            try:
                tx = self.taxidermia_possivel(ab, str(ab.get("id")), esp)
                if tx:                                   # sem falar em ouro/pontos, para não adiantar a medalha
                    p["dica"] = "Um dos 3 melhores machos da reserva: vale empalhar" if tx["motivo"].startswith("um dos") else "Genética de troféu: vale empalhar"
            except Exception as e:
                print("ficha da tela de abate, taxidermia:", repr(e))
        return p

    def desenhar_painel_abate(self, ab):
        """Desenha a ficha e avisa o mod em cards\\painel_abate.txt = "<id do animal>\\t<arquivo>"."""
        import painel_abate_png
        img = painel_abate_png.desenhar(self.painel_abate_dados(ab), WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        nome = f"painel_abate_{ab.get('id')}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "painel_abate.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{ab.get('id')}\t{nome}")
        os.replace(tmp, os.path.join(pasta, "painel_abate.txt"))
        for velho in glob.glob(os.path.join(pasta, "painel_abate_*.png")):
            if os.path.basename(velho) != nome:
                try:
                    os.remove(velho)
                except OSError:
                    pass
        return nome

    # Card de aviso no jogo pelo canal do antigo card de abate (cards\\abate_pronto.txt): hoje só o aviso do carro (F8).
    AVISOS_HIST_MAX = 3000       # 03/12: histórico de avisos (os de bandos ficam todos)

    def guardar_aviso(self, texto, titulo=None, tipo=None):
        """03/12 (usuário: "crie um histórico permanente desses avisos para não se perderem"): todo aviso do app fica
        guardado na carreira (dados["avisos_hist"]), com a hora real, o dia e a hora do jogo e a reserva."""
        try:
            t = f"{titulo or ''} {texto or ''}".lower()
            tipo = tipo or ("bandos" if "bando" in t and "aprendi" in t else "tocaia" if "tocaia" in t or "alvo" in t
                            or "veterano" in t else "geral")
            h = (self.estado or {}).get("hora")
            lista = self.dados.setdefault("avisos_hist", [])
            lista.append({"ts": round(time.time()), "dia": self.dados.get("dia_jogo"), "hora": round(h, 2) if isinstance(h, (int, float)) else None,
                          "reserva": self.nivel(), "titulo": titulo, "texto": texto, "tipo": tipo})
            if len(lista) > self.AVISOS_HIST_MAX:
                outros = [i for i, a in enumerate(lista) if a.get("tipo") != "bandos"]
                for i in reversed(outros[:len(lista) - self.AVISOS_HIST_MAX]):
                    del lista[i]
            self.salvar_pendente = True
        except Exception as e:
            print("histórico de avisos:", e)

    def avisar(self, texto, titulo=None, sub=None, icone="trilha", linhas=None, falar=False, card=True, tipo=None):
        """Aviso do app: toast no app e card de aviso no jogo (card=False: sem o card no jogo).
        03/12 (regras do usuário para os avisos sonoros): de fábrica é SÓ TEXTO, sem voz nem som. Voz (falar=True) só
        em: oferta da missão urgente do veterano (85%+), resumo da zona ao aceitar essa missão, resumo ao chegar no
        círculo da tocaia (vento e se o bicho ainda vai para lá ou se algo o assustou), fim da tocaia e (06/12) o aviso
        das câmeras quando o bicho chega perto da zona (lado, sem distância)."""
        som = bool(falar)
        if falar:
            # 21/12: com a chave do Gemini e a conexão ao vivo, quem fala é o Earl (no PC); sem isso, como sempre foi
            try:
                if getattr(self, "earl_falar_aviso", None) and self.earl_falar_aviso(texto):
                    falar = False
            except Exception as e:
                print("aviso na voz do Earl:", repr(e))
        self.aviso_tecla = {"ts": time.time(), "texto": texto, "falar": bool(falar), "silencio": not som}
        self.guardar_aviso(texto, titulo, tipo)
        self._aviso_card_em = time.time()
        if titulo and card and self.situacoes_ligadas():
            try:
                self.desenhar_abate(None, None, {
                    "categoria": "abate", "tipo": "abate", "icone": icone, "cor": (150, 110, 60), "titulo": titulo,
                    "especie_nome": sub or "", "silhueta": (None, None), "linhas": linhas or [("Aviso", texto)]})
            except Exception as e:
                print("card de aviso:", e)

    # Os cards de abate e de troféu saíram em 02/12 (pedido do usuário); "vale empalhar" foi para a ficha do avistamento.
    def desenhar_abate(self, id_, a, s):
        import situacao_png
        img = situacao_png.desenhar(s, WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        self._abc_seq = getattr(self, "_abc_seq", int(time.time()) % 100000) + 1
        nome = f"abate_{self._abc_seq}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "abate_pronto.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{self._abc_seq}\t{nome}")
        os.replace(tmp, os.path.join(pasta, "abate_pronto.txt"))
        for velho in glob.glob(os.path.join(pasta, "abate_*.png")):
            if os.path.basename(velho) != nome and time.time() - os.path.getmtime(velho) > 120:
                try:
                    os.remove(velho)
                except OSError:
                    pass
        print("card de aviso pronto")

    def escrever_flag_card(self):
        try:
            with open(self.caminho("card_jogo.txt"), "w", encoding="utf-8") as f:
                # tipos desligados vão como "-som", "-rastro", "-zona": o mod deixa o aviso do jogo aparecer (02/12)
                off = "".join(f" -{t}" for t in ("som", "rastro", "zona") if self.cfg.get(f"card_tipo_{t}", True) is False)
                f.write(("1" if self.card_no_jogo_ligado() else "0") + ("s" if self.situacoes_ligadas() else "-")
                        + ("a" if self.abate_card_ligado() else "-") + ("p" if self.painel_abate_ligado() else "-") + off)
        except OSError:
            pass
        try:
            with open(self.caminho("barraca3d.txt"), "w", encoding="utf-8") as f:
                # 08/12: barraca 3D desligada se o autoteste da versão nova do jogo reprovar o que ela usa
                f.write("1" if self.barraca_fisica() and "barraca3d" not in compat.ruins(self.dados.get("compat")) else "0")
                f.write("".join(f" {BARRACA_FABRICA[m][0]}={lona}" for m, lona in self.barraca_lonas().items()))
        except OSError:
            pass
        try:
            # 08/12: pouso seguro do teleporte (Scripts\\pouso.lua lê a cada viagem; "0" desliga)
            with open(self.caminho("pouso.txt"), "w", encoding="utf-8") as f:
                f.write("0" if self.cfg.get("pouso_seguro", True) is False else "1")
        except OSError:
            pass
        try:
            # 10/12: alcance dos cães (main.lua aplicarAlcanceCao). Desligado = números de fábrica (volta sem reabrir)
            v = CAO_ALCANCE_MAIOR if self.cfg.get("cao_alcance_maior") is True else CAO_ALCANCE_FABRICA
            with open(self.caminho("cao_alcance.txt"), "w", encoding="utf-8") as f:
                f.write(" ".join(f"{k}={int(m * 100)}" for k, m in v.items()))
        except OSError:
            pass

    # --- Barraca 3D (01/12, plano B): as barracas do botão do app aparecem no jogo (Scripts\\barraca3d.lua)
    def barraca_fisica(self):
        return os.name == "nt" and self.cfg.get("barraca_fisica", True) is True and bool(self.cfg.get("pasta_mod"))

    def barraca_lonas(self):
        """A lona das barracas em cada reserva (30/12, dono: "em ajustes, escolha por mapa")."""
        minha = self.cfg.get("barraca_lona")
        minha = minha if isinstance(minha, dict) else {}
        return {m: minha.get(m) if minha.get(m) in BARRACA_LONAS else fab for m, (_, fab) in BARRACA_FABRICA.items()}

    # O mod pede a ficha em cards\\pedido.txt na hora em que o animal é marcado (com os números do binóculo);
    # o app desenha com Pillow (ficha_png.py, ~0,05 s) e responde em cards\\pronto.txt.
    def vigiar_pedidos_card(self):
        visto = None
        while True:
            time.sleep(0.06)
            try:
                if not self.card_no_jogo_ligado():
                    time.sleep(1)
                    continue
                arq = os.path.join(self.caminho("cards"), "pedido.txt")
                try:
                    mt = os.path.getmtime(arq)
                except OSError:
                    continue
                if mt == visto:
                    continue
                visto = mt
                with open(arq, encoding="utf-8", errors="replace") as f:
                    c = f.read().split("\t")
                if len(c) < 10 or not re.fullmatch(r"-?\d+", c[0]):
                    continue
                num = lambda v: float(v) if re.fullmatch(r"-?[\d.]+(e-?\d+)?", v or "") else None
                ped = {"id": c[0], "especie": c[1] or None, "sexo": int(num(c[2])) if num(c[2]) is not None else None,
                       "genetica": num(c[3]), "potencial": num(c[4]), "idade_dias": int(num(c[5])) if num(c[5]) is not None else None,
                       "lendario": int(num(c[6]) or 0), "pos": {"x": num(c[7]), "y": num(c[8]), "z": num(c[9])} if num(c[7]) is not None else None}
                self._pedido_card = (c[0], time.time())
                self.desenhar_ficha(c[0], ped)
            except PermissionError:
                visto = None             # 22/12: o mod ainda estava gravando o pedido: lê de novo na próxima volta
            except Exception as e:
                print("pedido da ficha:", e)

    # Cards de situação (01/12): o mod acha no jogo o aviso de som ("Alarme leve") ou de indício ("Área de bebida"),
    # esconde só aquele aviso e pede em cards\\sit_pedido.txt: seq, categoria (som|zona), tipo (texto do jogo),
    # espécie (nome do jogo) e distância (texto do jogo). O app desenha (situacao_png.py) e responde em sit_pronto.txt.
    def vigiar_pedidos_situacao(self):
        visto = None
        while True:
            time.sleep(0.06)
            try:
                if not self.situacoes_ligadas():
                    time.sleep(1)
                    continue
                arq = os.path.join(self.caminho("cards"), "sit_pedido.txt")
                try:
                    mt = os.path.getmtime(arq)
                except OSError:
                    continue
                if mt == visto:
                    continue
                visto = mt
                with open(arq, encoding="utf-8", errors="replace") as f:
                    c = (f.read().split("\t") + [""] * 6)[:6]
                if not re.fullmatch(r"\d+", c[0]) or c[1] not in ("som", "zona", "rastro"):
                    continue
                self.desenhar_situacao(c[0], c[1], c[2].strip(), c[3].strip(), c[4].strip(), c[5].strip())
            except PermissionError:
                visto = None             # 22/12: o mod ainda estava gravando o pedido (relato de 20/12): lê de novo
            except Exception as e:
                print("pedido de situação:", e)

    def dono_da_pegada(self, id_, esp=None):
        """{"sexo", "idade", "peso"} de quem deixou a pegada, prontos para o card; {} se o app não conhece o animal."""
        try:
            a = earl_animais.por_id(self, id_) if id_ else None
            if not a or (esp and a.get("especie") and a["especie"] != esp and nome_especie(a["especie"]) != nome_especie(esp)):
                return {}                       # o número se repete entre reservas: a espécie tem que bater
            out = {"sexo": earl_animais.SEXO.get(a.get("sexo"))}
            if a.get("k") is not None:
                out["idade"] = earl_animais.IDADES[a["k"]]      # 29/12 (usuário: "só a faixa"): sem os anos
            exato = a["peso_kg"] if a.get("fonte") == "visto" and isinstance(a.get("peso_kg"), (int, float)) else None
            p = self.faixa_peso(id_, exato) if exato else earl_animais.peso_faixa(self, a)      # exato: a mesma faixa do binóculo
            if p:
                out["peso"] = f"{earl_animais.faixa_kg(p)} kg"
            return out
        except Exception as e:
            print("dono da pegada:", repr(e))
            return {}

    ZONA_TIPO = {"bebida": "Drinking", "alimenta": "Eating", "descanso": "Sleeping", "repouso": "Sleeping",
                 "dormi": "Sleeping", "circula": "Roaming", "passagem": "Roaming"}
    ZONA_NOME = {"Drinking": ("bebida", "Espere por perto, contra o vento: eles voltam para beber."),
                 "Eating": ("alimentação", "Bom lugar para esperar escondido no fim da tarde."),
                 "Sleeping": ("descanso", "Chegue devagar: animal deitado ouve longe."),
                 "Roaming": ("circulação", "Caminho de passagem: fique de lado, não no meio dele.")}
    SOM = [("social", ("comunica", "social", "contato"), "animais tranquilos, se comunicando", "aproxime-se devagar"),
           ("alarme", ("chamado de alarme", "fuga", "pânico"), "te notaram e vão fugir", "pare e espere uns minutos"),
           ("leve", ("alarme leve", "alerta", "alarme"), "algo chamou a atenção deles", "fique parado e abaixado"),
           ("acasalamento", ("acasala", "cio", "berro", "brama"), "macho chamando no cio", "chegue pelo lado do vento")]

    def especie_por_nome(self, nome):
        """Nome do jogo ("Urso-negro") -> tag da espécie, de preferência uma que vive na reserva atual."""
        if not nome:
            return None
        n = nome.strip().lower()
        if not TITULOS_JOGO:
            for a in (self.cache.json(self.caminho("jogo_dados.json"), None) or {}).get("animais", []):
                t, titulo = a.get("tag"), (a.get("titulo") or "").strip()
                if t and titulo and not t.endswith(".Hub"):
                    TITULOS_JOGO[t] = titulo
        da_reserva = {z.get("especie") for z in self.zonas()}
        animais = (self.pop_aqui() or {}).get("animais") or []
        for x in (animais.values() if isinstance(animais, dict) else animais):
            if isinstance(x, dict):
                da_reserva.add(x.get("especie"))
        cand = [t for t in da_reserva if t and (nome_especie(t) or "").lower() == n]
        if not cand:
            cand = [t for t, v in TITULOS_JOGO.items() if (v or "").lower() == n]
        return sorted(cand, key=len)[0] if cand else None

    RASTRO_IDADE = {"agora": ("fresco", (62, 130, 60)), "recente": ("fresco", (62, 130, 60)),
                    "envelhec": ("velho", (190, 140, 30)), "antigo": ("antigo", (130, 120, 105))}

    RUMOS = {"norte": 0, "nordeste": 45, "leste": 90, "sudeste": 135, "sul": 180, "sudoeste": 225, "oeste": 270, "noroeste": 315,
             "north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180, "southwest": 225, "west": 270, "northwest": 315}

    def dados_situacao(self, categoria, tipo_txt, especie_txt, dist_txt, extra=""):
        t = tipo_txt.lower()
        if especie_txt == "?":
            especie_txt = ""
        esp = self.especie_por_nome(especie_txt)
        grupo, _ = grupo_de(esp or especie_txt)
        s = {"categoria": categoria, "titulo": tipo_txt or ("Som de animal" if categoria == "som" else "Indício"),
             "especie_nome": especie_txt or nome_especie(esp) or "", "silhueta": (grupo, esp), "linhas": []}
        if categoria == "zona":
            chave = next((v for k, v in self.ZONA_TIPO.items() if k in t), None)
            s["tipo"] = chave or "zona"
            if chave and esp:
                zs = [z for z in self.zonas() if z.get("tipo") == chave and z.get("especie") == esp]
                if zs:
                    achadas = sum(1 for z in zs if z.get("descoberta"))
                    s["linhas"].append((f"Zonas de {self.ZONA_NOME[chave][0]} da espécie", f"{achadas} de {len(zs)} achadas"))
            if esp:
                pos = (self.estado or {}).get("pos")
                perto = [m for m in (self.dados.get("marcados") or {}).values()
                         if m.get("especie") == esp and (distancia_m(pos, m.get("pos")) or 1e9) <= 600]
                s["linhas"].append(("Marcados da espécie por perto", f"{len(perto)} até 600 m" if perto else "nenhum ainda"))
            if chave:
                s["linhas"].append(("Dica", self.ZONA_NOME[chave][1]))
        elif categoria == "rastro":
            ex = dict(p.split("=", 1) for p in extra.split(";") if "=" in p)
            idade = (ex.get("TrackAge") or "").lower()
            fresco = next((v for k, v in self.RASTRO_IDADE.items() if k in idade), ("", (150, 110, 60)))
            s["tipo"] = "rastro"
            s["cor"] = fresco[1]
            s["icone"] = "sangue" if "sangue" in t else "trilha"
            if "sangue" in t:
                s["cor"] = (150, 30, 30)
            m = (self.dados.get("marcados") or {}).get(ex.get("CreatureId") or "")
            # 29/12 (usuário: "quero que mostre o peso, a idade e o sexo na hora de analisar a pegada, a genética fica apenas
            # pra conhecimento do app"): o jogo diz o número de quem deixou a pegada; o resto o app já sabe
            dono = {} if "sangue" in t else self.dono_da_pegada(ex.get("CreatureId"), esp)
            sexo_r, idade_r = dono.get("sexo") or ex.get("AnimalSex"), dono.get("idade") or ex.get("AnimalAge")
            ja = " · já marcado" if m and dono else ""             # na linha do peso: junto da idade não cabe numa linha só
            animal = " · ".join(v for v in (sexo_r, idade_r) if v) + ("" if dono.get("peso") else ja)
            if animal:
                s["linhas"].append(("Animal", animal))
            if dono.get("peso"):
                s["linhas"].append(("Peso", dono["peso"] + ja))
            # rumo do rastro: a seta gira no jogo conforme você vira (02/12), então o texto fica só com a direção
            rumo = self.RUMOS.get((ex.get("Heading") or "").strip().lower().replace("-", ""))
            if ex.get("TrackAge"):
                s["linhas"].append(("Rastro", ex["TrackAge"]))
            if ex.get("Heading"):
                s["linhas"].append(("Rumo", ex["Heading"].lower()) + (({"rumo": rumo},) if rumo is not None else ()))
            if ex.get("Organ_Value"):
                s["linhas"].append(("Órgão atingido", ex["Organ_Value"]))
            if ex.get("TrackAmount_Value") or ex.get("TrackSize_Value"):
                s["linhas"].append(("Sangue", " · ".join(v for v in (ex.get("TrackAmount_Value"), ex.get("TrackSize_Value")) if v)))
            if m and not dono:
                s["linhas"].insert(0, ("Animal que você marcou", "sim"))
            elif fresco[0] == "fresco":
                s["linhas"].append(("Dica", "rastro fresco: siga devagar, ele está perto"))
            if "sangue" in t:      # 02/12: trilha de sangue diz onde o tiro pegou e se é fatal (vem na frente)
                tiro = self.tiro_do_rastro(ex)
                if tiro:
                    s["linhas"] = tiro + [l for l in s["linhas"] if l[0] == "Rumo"]
            s["linhas"] = s["linhas"][:4 if dono.get("peso") else 3] + [("Rastrear", "segure E", {"anel_e": True})]   # o aviso do jogo (com a tecla) fica escondido
        else:
            som = next((x for x in self.SOM if any(p in t for p in x[1])), None)
            s["tipo"] = som[0] if som else "som"
            # 07/12 (usuário: "identificar o sexo do animal pelo chamado"): o mod lê o bicho que chamou
            ex = dict(p.split("=", 1) for p in (extra or "").split(";") if "=" in p)
            sexo_c = {"0": "macho", "1": "fêmea"}.get(ex.get("Sexo"))
            if sexo_c:
                m = (self.dados.get("marcados") or {}).get(ex.get("CreatureId") or "")
                s["linhas"].append(("Animal", sexo_c + (" · você já marcou" if m else "")))
            if dist_txt:
                s["linhas"].append(("Distância", dist_txt))
            # você está fazendo barulho? (correndo nos últimos segundos)
            if self.cfg.get("card_aviso_correndo", True) is not False and self.velocidade_recente() > 3.5:
                s["linhas"].append(("Atenção", "você está correndo: ele pode ouvir"))
            # o vento leva o seu cheiro até ele? (o animal da espécie que está àquela distância)
            v = self.vento_para_animal(esp, dist_txt)
            if v:
                s["linhas"].append(("Vento", v) + ((self.seta_vento(),) if self.seta_vento() else ()))
            if som:
                s["linhas"].append(("Faça", som[3]))
                oq = som[2]
                if sexo_c == "fêmea":        # 07/12: o texto genérico fala de macho; o jogo disse que é fêmea
                    oq = oq.replace("macho", "fêmea")
                s["linhas"].append(("O que é", oq))
        return s

    LENTOS = ("liver", "stomach", "guts", "intestin", "bowel", "kidney")

    def tiro_do_rastro(self, ex):
        """Trilha de sangue: onde o seu tiro pegou (carne, osso, órgãos) e se é fatal, pelo animal alvejado
        (alvejados.json, gravado pelo mod). Sem o id do animal, usa o seu último tiro neste mapa."""
        alv = self.alvejados()
        a = alv.get(str(ex.get("CreatureId") or "")) if ex.get("CreatureId") else None
        ultimo = False
        if not a and alv:
            a = max(alv.values(), key=lambda v: v.get("hora") or 0)
            ultimo = True
        orgaos = [str(o) for o in (a or {}).get("orgaos") or []]
        if not orgaos:
            return [("Tiro", ex["Organ_Value"])] if ex.get("Organ_Value") else None
        low = [o.lower() for o in orgaos]
        nomes = []
        for o in orgaos:
            n = missoes.nome_orgao(o)
            if n not in nomes:
                nomes.append(n)
        internos = [n for n in nomes if n not in ("Carne", "Músculo", "Osso", "Costelas")]
        if internos:
            onde = "órgão: " + ", ".join(internos[:3]).lower()
        elif any("bone" in o or "rib" in o for o in low):
            onde = "osso" + (" (costelas)" if any("rib" in o for o in low) else "") + " e carne"
        else:
            onde = "só na carne"
        sit = self.situacao_alvejado(a, {str(x.get("id")) for x in (self.dados.get("abates") or [])[-400:]})
        prog = sit.get("prognostico") or {}
        if sit["estado"] == "fatal":
            fatal = "sim: ele já morreu, siga o sangue"
        # 20/12 22h30 (usuário: "o card avisa que ela ia morrer logo. Tá errado"): loba no pulmão e costela, com
        # sangramento 20 de 100, seguia andando com a matilha. Quando o jogo diz quanto o bicho sangra, vale isso,
        # não só o órgão atingido.
        elif prog.get("morre") is False:
            fatal = f"não: sangrando {prog.get('pct')}% do que mata, precisa de outro tiro"
        elif prog.get("morre"):
            seg = prog.get("segundos") or 0
            fatal = "sim: cai em segundos" if seg <= 5 else f"sim: sangra até morrer em cerca de {seg} s"
        elif missoes.acertou_vital(orgaos):
            fatal = "sim: órgão vital, deve cair logo"
        elif any(any(k in o for k in self.LENTOS) for o in low):
            fatal = "sim, mas demora: espere uns minutos antes de seguir"
        elif onde.startswith("osso"):
            fatal = "não: ferido no osso, pode fugir longe"
        else:
            fatal = "não: só carne, o sangue some logo"
        tiros = sit.get("tiros") or 0
        return [("Seu último tiro" if ultimo else "Tiro", onde + (f" ({tiros} acertos)" if tiros > 1 else "")), ("Fatal", fatal)]

    # --- vento e barulho para o card de som (02/12)
    # WindAngle = de onde o vento VEM (yaw do mundo). Conferido em 02/12 na foto: com True a seta apontava
    # ao contrário do cone de cheiro do GPS do jogo.
    VENTO_SOPRA_PARA = False

    def seta_vento(self):
        """Para onde o vento vai, em graus da bússola (0 = norte), para a seta viva do card."""
        ang = ((self.estado or {}).get("vento") or {}).get("angulo")
        if not isinstance(ang, (int, float)):
            return None
        para = ang if self.VENTO_SOPRA_PARA else ang + 180
        return {"rumo": (para + 90) % 360}      # yaw do mundo (0 = leste, 90 = sul) -> bússola

    def anotar_movimento(self):
        p = (self.estado or {}).get("pos")
        if not isinstance(p, dict):
            return
        h = getattr(self, "_mov", [])
        h.append((time.time(), p["x"], p["y"]))
        self._mov = [x for x in h if time.time() - x[0] <= 6][-12:]

    def velocidade_recente(self):
        """Maior velocidade (m/s) nos últimos ~5 s, pelas posições do jogador."""
        h = getattr(self, "_mov", [])
        v = 0.0
        for (t0, x0, y0), (t1, x1, y1) in zip(h, h[1:]):
            if t1 - t0 > 0.3:
                v = max(v, math.hypot(x1 - x0, y1 - y0) / 100 / (t1 - t0))
        return v

    def vento_para_animal(self, esp, dist_txt):
        vento = (self.estado or {}).get("vento") or {}
        ang = vento.get("angulo")
        pos = (self.estado or {}).get("pos")
        m = re.search(r"(\d+)", dist_txt or "")
        if not isinstance(ang, (int, float)) or not pos or not esp or not m:
            return None
        dist = float(m.group(1))
        try:
            with open(self.caminho("animais.json"), encoding="utf-8") as f:
                vivos = painel._sem_abatidos(self, extras.limpar_animais(json.load(f)).get("animais", []))
        except Exception:
            return None
        g = grupo_de(esp)[0]
        cands = []
        for a in vivos:
            e = a.get("especie") or ""
            if not (e == esp or e.startswith(esp) or esp.startswith(e) or grupo_de(e)[0] == g):
                continue
            d = math.hypot(a["x"] - pos["x"], a["y"] - pos["y"]) / 100
            if abs(d - dist) <= max(40, dist * 0.5):
                cands.append((abs(d - dist), a))
        if not cands:
            return None
        a = min(cands, key=lambda c: c[0])[1]
        rumo = math.degrees(math.atan2(a["y"] - pos["y"], a["x"] - pos["x"]))
        para = ang if self.VENTO_SOPRA_PARA else ang + 180
        dif = abs((para - rumo + 540) % 360 - 180)
        if dif <= 50:
            return "leva seu cheiro até ele: dê a volta"
        if dif >= 130:
            return "a seu favor: ele não sente seu cheiro"
        return "de lado: cuidado ao chegar perto"

    def desenhar_situacao(self, seq, categoria, tipo_txt, especie_txt, dist_txt, extra=""):
        import situacao_png
        t0 = time.time()
        pegou = self.lock.acquire(timeout=0.25)
        try:
            s = self.dados_situacao(categoria, tipo_txt, especie_txt, dist_txt, extra)
        finally:
            if pegou:
                self.lock.release()
        img = situacao_png.desenhar(s, WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        nome = f"sit_{seq}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "sit_pronto.tmp")
        # seta viva (02/12): o card leva só o anel; o mod põe o ponteiro (cards\\seta.png) em cima e gira com a câmera.
        # Linha: seq, arquivo, largura, altura, centro x, centro y, lado da seta, rumo da bússola (0 = norte)
        # Linha (02/12): seq, arquivo, largura, altura, seta cx, cy, lado, rumo ("x" sem seta), e "E=cx,cy" do anel do E
        lado = situacao_png._s(situacao_png.SETA_LADO)
        linha = f"{seq}\t{nome}\t{img.width}\t{img.height}"
        if s.get("_seta"):
            cx, cy, rumo = s["_seta"]
            arq_seta = os.path.join(pasta, "seta.png")
            if not os.path.exists(arq_seta):
                situacao_png.desenhar_seta_viva().save(arq_seta)
            linha += f"\t{cx}\t{cy}\t{lado}\t{rumo:.1f}"
        else:
            linha += f"\t0\t0\t{lado}\tx"
        if s.get("_anel"):
            for i in range(situacao_png.ANEL_QUADROS + 1):
                arq = os.path.join(pasta, f"anel_{i:02d}.png")
                try:                                   # 28/12: a pasta pode ser refeita no meio (app se atualizando)
                    velho = os.path.getmtime(arq) < 1796200000
                except OSError:
                    velho = True
                if velho:
                    os.makedirs(pasta, exist_ok=True)
                    situacao_png.desenhar_anel_quadro(i).save(arq)
            linha += f"\tE={s['_anel'][0]},{s['_anel'][1]}"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(linha)
        for _ in range(20):
            try:
                os.replace(tmp, os.path.join(pasta, "sit_pronto.txt"))
                break
            except PermissionError:
                time.sleep(0.02)
        print(f"card de situação {seq} ({tipo_txt}) pronto em {time.time() - t0:.2f} s")
        try:
            velhas = sorted((e for e in os.scandir(pasta) if e.name.startswith("sit_") and e.name.endswith(".png")),
                            key=lambda e: e.stat().st_mtime)
            for e in velhas[:-6]:
                os.remove(e.path)
        except OSError:
            pass

    def pedir_card(self, id_):
        """Evento 'marcado' (chega ~1 s depois, já com o peso): redesenha a ficha se ela ainda está na tela do jogo."""
        p = getattr(self, "_pedido_card", None)
        if self.card_no_jogo_ligado() and p and p[0] == str(id_) and time.time() - p[1] < 8:
            threading.Thread(target=self.desenhar_ficha, args=(str(id_), None), daemon=True).start()

    def alvo_de_missao(self, id_, pos=None):
        """05/12 (usuário: "quando eu avistar o alvo com a luneta, a ficha dizer que é o alvo daquela tocaia"):
        missão ativa cujo alvo é este animal -> faixa no topo da ficha (jogo e app)."""
        if id_ is None:
            return None
        m = next((m for m in self.dados.get("missoes") or [] if m.get("status") == "ativa"
                  and str((m.get("cond") or {}).get("alvo_id")) == str(id_)), None)
        if not m:
            return None
        r = {"id": m.get("id"), "titulo": m.get("titulo") or "Missão", "tocaia": bool(m.get("tocaia")),
             "agente": missoes.AGENTE_NOME.get(missoes.agente_de(m)) or "", "creditos": m.get("creditos") or 0}
        z = (m.get("tocaia") or {}).get("zona") or {}
        if pos and isinstance(z.get("x"), (int, float)) and isinstance(pos.get("x"), (int, float)):
            r["dist_zona"] = round(math.hypot(pos["x"] - z["x"], pos["y"] - z["y"]) / 100)
        return r

    def animal_para_ficha(self, id_, ped=None):
        # a ficha tem pressa (o jogo espera ~2 s): se o laço principal estiver ocupado com o lock, lê sem ele
        # (só leitura; o pior caso é uma informação de um segundo atrás)
        pegou = self.lock.acquire(timeout=0.25)
        try:
            return self._animal_para_ficha(id_, ped)
        finally:
            if pegou:
                self.lock.release()

    def _animal_para_ficha(self, id_, ped=None):
        a = {k: v for k, v in (self.dados.get("marcados") or {}).get(id_, {}).items() if k != "seq"}
        if ped:
            a.update({k: v for k, v in ped.items() if v is not None})
        esp = a.get("especie")
        chave, nome = grupo_de(esp)
        a.update({"id": id_, "grupo": chave, "grupo_nome": nome, "especie_nome": nome_especie(esp) or nome,
                  "sexo_nome": SEXO.get(a.get("sexo"), "?")})
        st = self.estado or {}
        a["distancia_m"] = distancia_m(st.get("pos"), a.get("pos"))
        a["direcao"] = direcao(st.get("pos"), a.get("pos"), st.get("yaw"))
        a["ao_vivo"], a["minutos"] = True, 0
        try:
            a["idade_classe"] = self.classe_idade(a)
        except Exception as e:
            print("classe de idade:", e)
        try:
            mb = self.manejo_bandos()
            # o censo do save conhece o bando inteiro (todos os machos, não só os marcados)
            tag = populacao.etiqueta(self.pop_aqui(), id_, a.get("potencial"), esp) or mb["etiquetas"].get(id_)
            tag = self.com_destaque(tag, id_, esp)
            if not tag:      # animal recém-marcado: entra na conta do bando (ou da espécie) agora
                dia = self.dados.get("dia_jogo", 0)
                machos = {}
                for x in self.dados.get("avistamentos") or []:
                    if (x.get("reserva") == self.nivel() and x.get("especie") == esp and x.get("sexo") == 0
                            and isinstance(x.get("genetica"), (int, float)) and dia - (x.get("dia") or 0) <= 10):
                        machos[str(x.get("id"))] = x
                tag = manejo.etiqueta_para(a, mb["bandos"], self.zonas(), distancia_m, list(machos.values()))
            if tag:
                a["manejo"] = tag
            self.enriquecer_censo(a, id_, esp)
            tx = self.taxidermia_possivel(a, id_, esp)
            if tx:
                a["taxidermia"] = tx
            # 02/12: energia da bala no animal (68), licenças que restam (86) e as zonas do bando (92)
            try:
                a["energia"] = painel.energia_ficha(self, a)
            except Exception as e:
                print("energia na ficha:", e)
            a["licenca"] = painel.licenca_ficha(self, esp)
            if self.cfg.get("zonas_por_animal", True) and a.get("pos"):
                a["zonas_bando"] = painel.zonas_do_animal(self, a["pos"], esp)
            try:      # 06/12 (sugestão 4): agenda do dia da espécie (horário do jogo); Ajustes desliga
                ag = self.cfg.get("agenda_na_ficha", True) is not False and painel.agenda_especie(self.horarios_especies(self.nivel()), esp, (self.estado or {}).get("hora"))
                if ag:
                    a["agenda"] = ag
            except Exception as e:
                print("agenda na ficha:", e)
            self.dilema_contrato(a, id_)
            am = self.alvo_de_missao(id_, a.get("pos"))
            if am:
                a["alvo_missao"] = am
            self.crescimento(a, id_)
            try:                                   # 13/12: ficha de vida (lista dos animais, item 1)
                v = self.vida_do(id_, a.get("genetica"))
                if v:
                    a["vida"] = v
            except Exception as e:
                print("ficha de vida (jogo):", e)
            try:                                   # 13/12: líder do bando (lista dos animais, item 2)
                ld = self.lider_do(id_)
                if ld:
                    a["lider"] = ld
            except Exception as e:
                print("líder do bando:", e)
            alv = self.alvejados().get(id_)
            if alv:
                abatidos = {str(x.get("id")) for x in (self.dados.get("abates") or [])[-400:]}
                a["alvejado"] = self.situacao_alvejado(alv, abatidos)
        except Exception:
            pass
        return a

    def desenhar_ficha(self, id_, ped=None):
        import ficha_png
        t0 = time.time()
        a = self.animal_para_ficha(id_, ped)
        img = ficha_png.desenhar(a, WEB_DIR)
        pasta = self.caminho("cards")
        os.makedirs(pasta, exist_ok=True)
        self._n_ficha = getattr(self, "_n_ficha", 0) + 1
        nome = f"ficha_{id_}_{self._n_ficha}.png"
        img.save(os.path.join(pasta, nome))
        tmp = os.path.join(pasta, "pronto.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{id_}\t{nome}")
        for _ in range(20):          # o mod pode estar lendo o arquivo neste instante (Windows trava): tenta de novo
            try:
                os.replace(tmp, os.path.join(pasta, "pronto.txt"))
                break
            except PermissionError:
                time.sleep(0.02)
        print(f"ficha {id_} pronta em {time.time() - t0:.2f} s")
        # guarda só as 10 mais novas (e apaga as sobras do jeito antigo, com navegador)
        try:
            velhas = sorted((e for e in os.scandir(pasta) if e.name.endswith(".png") or e.name.startswith("_tmp_")),
                            key=lambda e: e.stat().st_mtime)
            for e in velhas[:-10]:
                try:
                    os.remove(e.path)
                except OSError:
                    pass
        except OSError:
            pass
