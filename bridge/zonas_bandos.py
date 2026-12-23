"""Zonas dos bandos aprendidos (04/12/2026), no mapa do app e no mapa do jogo.

06/12 (usuário: "se a patrulha perder sentido, pode tirar"): a patrulha de bandos (o personagem andando sozinho até
cada bando para o app aprender) saiu. Com a simulação lida da memória do jogo (simulacao.py), o app aprende os bandos
da reserva toda sem sair do lugar. Ficou aqui o que a patrulha também fazia: dizer quais bandos o app já sabe e
marcar as zonas deles. A classe Companion herda estes métodos (ZonasBandos)."""
import time

import painel


class ZonasBandos:
    def bandos_sabidos(self):
        """Bandos do mapa (chave bando_jogo das zonas) que o app já aprendeu nesta reserva."""
        nv = self.nivel()
        tabela = ((self.dados.get("bando_zonas") or {}).get(nv) or {})
        sabidos = set()
        for b, votos in tabela.items():
            if votos and painel._bando_aprendido(self, b, nv):
                sabidos.add(str(max(votos.items(), key=lambda kv: kv[1])[0]))
        return sabidos

    def zonas_mapa(self):
        """04/12 (usuário): zonas para o mapa do app; as de bando aprendido aparecem mesmo sem descobrir no jogo."""
        sabidos = self.bandos_sabidos()
        lista = self.zonas()
        for z in lista:
            if str(z.get("bando_jogo")) in sabidos:
                z["aprendida"] = True
        return lista

    def zonas_ocupadas(self):
        """07/12 10h44 (usuário: "sempre que tiver algum bando nas zonas, deixe um círculo verde BEM EVIDENTE"): as zonas
        do mapa do app (descobertas ou aprendidas) com bicho da mesma espécie dentro agora (a 120 m do centro), pelo que
        o jogo mostra perto e pela simulação da reserva toda. Lista curta, pedida a cada poucos segundos pelo mapa."""
        if not self.em_reserva():
            return {"zonas": []}
        # 09/12 (usuário: "o app lê que o mesmo bando está nas duas zonas"): cada bando acende UMA zona
        # (painel.bichos_por_zona: a do próprio bando, com mais bichos dele dentro), escolhida entre todas as zonas da
        # espécie no mapa; só aparecem as descobertas ou aprendidas.
        out, sabidos = [], self.bandos_sabidos()
        for tag in sorted({z["especie"] for z in self.zonas_ro() if z.get("especie")}):
            zs = painel._zonas_da_especie(self, tag)
            try:
                por_zona = painel.bichos_por_zona(self, tag, zs)
            except Exception as e:
                print("zonas ocupadas:", e)
                continue
            for i, bichos in por_zona.items():
                z = zs[i]
                if bichos and (z.get("descoberta") or str(z.get("bando_jogo")) in sabidos):
                    out.append({"x": z["x"], "y": z["y"], "n": len(bichos), "especie": tag, "especie_nome": z.get("especie_nome"),
                                "descoberta": bool(z.get("descoberta"))})   # 22/12: filtro "Zonas a descobrir"
        return {"zonas": out}

    # --- 04/12 (usuário): zonas dos bandos aprendidos viram descobertas no mapa do JOGO (comando "descobrir" do mod;
    # sonda 09h39: o jogo mostrou a zona). Liga/desliga: cfg "descobrir_zonas_jogo".
    # 05/12 15h12: o jogo fechou ("Loading is stuck, flush will never finish") no mesmo segundo em que o mod marcou 2 zonas
    # como descobertas, com a patrulha andando (o mapa carregando). Marcar acrescenta itens na lista de descobertas do
    # save, e o jogo reage carregando os ícones da zona. Agora vem DESLIGADO de fábrica (opção em Ajustes).
    DESCOBRIR_LOTE = 60

    def descobrir_zonas_jogo(self):
        if self.cfg.get("descobrir_zonas_jogo") is not True:
            return
        if getattr(self, "autoandar", None):
            return                     # com o andar automático/patrulha andando o jogo carrega o mapa: não marca
        if not self.em_reserva() or not self.conectado():
            self._reserva_desde = None
            return
        nv = self.nivel()
        if getattr(self, "_reserva_desde", None) is None or self._reserva_desde[0] != nv:
            self._reserva_desde = (nv, time.time())
            return
        # espera a reserva carregar e o mod sair do período calmo; depois, no máximo um pedido a cada 20 s
        if time.time() - self._reserva_desde[1] < 150 or time.time() - getattr(self, "_descobrir_em", 0) < 20:
            return
        self._descobrir_em = time.time()
        sabidos = self.bandos_sabidos()
        if not sabidos:
            return
        pend = self.__dict__.setdefault("_descobrir_pend", {})
        agora = time.time()
        faltam = [z["hash"] for z in self.zonas() if not z.get("descoberta") and z.get("hash") is not None
                  and str(z.get("bando_jogo")) in sabidos and agora - pend.get(z["hash"], 0) > 120]
        if not faltam:
            return
        lote = faltam[:self.DESCOBRIR_LOTE]
        if self.enviar_comando(["descobrir " + " ".join(str(int(h)) for h in lote)]):
            for h in lote:
                pend[h] = agora
