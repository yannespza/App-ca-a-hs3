"""Pinturas da caminhonete F-150 (22/12, pedido do usuário: "opções de skin pra escolher no app").

As imagens ficam em web/pinturas (catálogo em pinturas.json): <id>_lataria.jpg, <id>_roda.jpg e a miniatura <id>.png. Escolher
uma copia as imagens para a pasta pintura\\ do mod e escreve carro_pintura.txt; Scripts\\pintura.lua troca a cor do carro na
memória do jogo (nada no save). "original" volta à pintura de fábrica.
"""
import json
import os
import shutil

from caminhos import WEB_DIR

PASTA = os.path.join(WEB_DIR, "pinturas")


def catalogo():
    try:
        with open(os.path.join(PASTA, "pinturas.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


class Pinturas:
    def pintura_atual(self):
        p = self.cfg.get("pintura_carro")
        return p if any(x["id"] == p for x in catalogo()) else "original"

    def pinturas(self):
        """O que a parte Pinturas da Mochila mostra."""
        atual, no_jogo = self.pintura_atual(), None
        try:
            with open(self.caminho("carro_pintura_ok.txt"), encoding="utf-8") as f:
                no_jogo = f.read().split("\t")[0]
        except OSError:
            pass
        lista = [{"id": "original", "nome": "Original", "descricao": "Azul de fábrica, com os adesivos"}] + \
                [{k: x.get(k) for k in ("id", "nome", "descricao")} for x in catalogo()]
        return {"ok": True, "atual": atual, "no_jogo": no_jogo, "em_reserva": bool(self.em_reserva()),
                "mod": bool(self.cfg.get("pasta_mod")), "lista": lista}

    def aplicar_pintura(self):
        """Deixa as imagens e o pedido na pasta do mod. Chamado ao escolher e ao abrir o app (o mod pode ter sido trocado)."""
        if not self.cfg.get("pasta_mod"):
            return False
        atual = self.pintura_atual()
        texto = "original"
        if atual == "original" and not os.path.isfile(self.caminho("carro_pintura.txt")):
            return True                                   # nunca usou: não cria nada
        if atual != "original":
            x = next(p for p in catalogo() if p["id"] == atual)
            destino = self.caminho("pintura")
            os.makedirs(destino, exist_ok=True)
            arqs = [f"{atual}_lataria.jpg", f"{atual}_roda.jpg", "sem_adesivo.png"]
            for a in arqs:
                shutil.copyfile(os.path.join(PASTA, a), os.path.join(destino, a))
            texto = "\t".join([atual, arqs[0], arqs[1]] + [str(float(v)) for v in x["brilho"]])
        arq = self.caminho("carro_pintura.txt")
        with open(arq + ".tmp", "w", encoding="utf-8", newline="") as f:
            f.write(texto)
        os.replace(arq + ".tmp", arq)
        return True

    def escolher_pintura(self, id_, salvar):
        if id_ != "original" and not any(p["id"] == id_ for p in catalogo()):
            return {"ok": False, "erro": "pintura desconhecida"}
        self.cfg["pintura_carro"] = id_
        salvar(self.cfg)
        try:
            self.aplicar_pintura()
        except OSError as e:
            return {"ok": False, "erro": f"não consegui gravar na pasta do jogo: {e}"}
        return self.pinturas()
