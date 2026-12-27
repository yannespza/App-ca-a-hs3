"""27/12/2026: edição para outros jogadores (pedido do dono: "versão do exe mais garantida").

É o mesmo app, com o que mexe com o computador da pessoa DESLIGADO de fábrica. Na primeira abertura uma tela explica
cada permissão, e a pessoa liga só o que quiser. O app do dono não muda: sem o arquivo edicao.txt (que só o
empacotamento desta edição põe ao lado do versao.txt), nada daqui vale.
"""
import os

from caminhos import WEB_DIR

TECLAS = {"luneta_tecla": "H", "municao_tecla": "T", "mochila_tecla": "Y", "mapa_tecla": "M"}

# nome -> (o que a permissão liga, o que fica quando está desligada)
PERMISSOES = {
    "memoria": ({"bandos_memoria": True}, {"bandos_memoria": False}),
    "teclas": ({**TECLAS, "painel_no_jogo": True, "minimapa": True},
               {**{k: "" for k in TECLAS}, "painel_no_jogo": False, "minimapa": False}),
    "voz": ({"voz_cao": True}, {"voz_cao": False}),
    "celular": ({"celular": True}, {"celular": False}),
    "relatos": ({"relatos_auto": True}, {"relatos_auto": False}),
}


def ler(pasta=None):
    try:
        with open(os.path.join(pasta or os.path.dirname(WEB_DIR), "edicao.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


JOGADORES = ler() == "jogadores"


def de_fabrica():
    """O que muda na configuração de fábrica desta edição: toda permissão desligada."""
    fora = {}
    for _, desligada in PERMISSOES.values():
        fora.update(desligada)
    return fora


def aplicar(cfg, nome, ligada):
    if nome not in PERMISSOES:
        return False
    cfg.update(PERMISSOES[nome][0 if ligada else 1])
    return True


def situacao(cfg):
    """Quais permissões estão valendo. Vale para a edição e para quem mexer direto nos Ajustes."""
    return {"memoria": cfg.get("bandos_memoria", True) is not False,
            "teclas": any(cfg.get(k, v) for k, v in TECLAS.items()) or bool(cfg.get("minimapa", True) and cfg.get("painel_no_jogo", True)),
            "voz": cfg.get("voz_cao") is True, "celular": bool(cfg.get("celular")),
            "relatos": cfg.get("relatos_auto", True) is True}
