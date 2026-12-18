"""Ano dos bichos de cada reserva (18/12, pedido do usuário: "achar a conta correta do jogo").

Conferido em 15 saves (o principal de 06/12 a 17/12 e o save novo da pasta "HS3 - NOVO"):
- Cada reserva tem o seu calendário, que só anda com o jogador nela. Todo save começa em 21/09/2023 às 8h.
- O ano dos bichos dura 3 dias desse calendário e vira sempre à meia-noite, na grade de 3 em 3 dias contada a
  partir de 21/09/2023 00:00 (o 1º ano é mais curto: 2 dias e 16 h). Na virada a idade salva de todos sobe 365.
- O save traz, por reserva, o início e o fim do ano e o "agora" (hora cheia) no cabeçalho do EcoSim
  (populacao.ano_do_bloco). O relógio do mod (estado["hora"]) dá a hora ao vivo da reserva em que você está.
- O contador de dias do app (dados["dia_jogo"]) é um só para todas as reservas e não serve para o ano.
Sem jogo: só contas. Testes em tools/teste_tocaia.py ("Ano do jogo")."""
import calendar
import time

DIA_MS = 86_400_000
HORA_MS = 3_600_000
ANO_MS = 3 * DIA_MS
ORIGEM = calendar.timegm((2023, 9, 21, 0, 0, 0)) * 1000      # 21/09/2023 00:00: começo da grade de anos
MAX_VIRADAS = 60


def agora_vivo(ano, hora=None):
    """O "agora" do jogo em ms: o do save, trocado pela hora ao vivo quando ela vem (hora da MESMA reserva).
    O save só grava a hora cheia e a cada ~5 min reais; a hora do mod anda a cada segundo. Se a hora ao vivo
    passou da meia-noite depois do save, soma um dia. Fora da faixa razoável (−1 h a +24 h do save) fica o save."""
    base = ano["agora"]
    if not isinstance(hora, (int, float)) or not 0 <= hora < 24.5:
        return base
    meia_noite = base - base % DIA_MS
    h_save = (base - meia_noite) / HORA_MS
    v = meia_noite + hora * HORA_MS
    if hora < h_save - 12:                # virou a meia-noite depois que o jogo gravou
        v += DIA_MS
    if not (base - HORA_MS <= v <= base + DIA_MS):
        return base
    return int(v)


def numero_ano(inicio):
    """Ano N da reserva (1 = o ano em que o save começou)."""
    return int((inicio - ORIGEM + HORA_MS) // ANO_MS) + 1


def numero_dia(agora):
    """Dia N do calendário da reserva (1 = 21/09/2023)."""
    return int((agora - ORIGEM) // DIA_MS) + 1


def info(ano, hora=None, hora_jogo_s=900):
    """Tudo o que a tela mostra do ano de uma reserva. `ano` = populacao.ano_do_bloco (ini, fim, agora em ms);
    `hora` = hora ao vivo do mod (só se for a mesma reserva). None sem o ano do save."""
    if not isinstance(ano, dict) or not all(isinstance(ano.get(k), (int, float)) for k in ("ini", "fim", "agora")):
        return None
    ini, fim = int(ano["ini"]), int(ano["fim"])
    if fim <= ini:
        return None
    agora = agora_vivo(ano, hora)
    passou_virada = agora >= fim                     # a hora ao vivo já passou da virada e o save ainda não gravou
    if passou_virada:
        ini, fim = fim, fim + ANO_MS
    fr = min(1.0, max(0.0, (agora - ini) / (fim - ini)))
    falta_h = max(0.0, (fim - agora) / HORA_MS)
    data = time.gmtime(agora / 1000)
    return {"ano": numero_ano(ini), "dia": numero_dia(agora), "fracao": round(fr, 4),
            "falta_h": round(falta_h, 2), "falta_min_reais": round(falta_h * hora_jogo_s / 60),
            "data_jogo": f"{data.tm_mday:02d}/{data.tm_mon:02d}/{data.tm_year}",
            "hora_jogo": round((agora % DIA_MS) / HORA_MS, 2),
            "inicio": ini, "fim": fim, "agora": agora, "ao_vivo": agora != ano["agora"], "virou_agora": passou_virada,
            "viradas_total": numero_ano(ini) - 1}


def registrar(reg, reserva, ano, ts=None):
    """Guarda as viradas de uma reserva, vistas entre duas leituras do save. `reg` = dados["anos_reserva"].
    Devolve a lista de viradas novas (vazia na 1ª leitura e quando nada mudou). Dormir vários dias vira várias de
    uma vez. Voltar o save (início do ano menor) só troca o registro, sem virada."""
    if not isinstance(ano, dict) or not isinstance(ano.get("ini"), (int, float)):
        return []
    ini = int(ano["ini"])
    r = reg.get(reserva)
    n = numero_ano(ini)
    novas = []
    if isinstance(r, dict) and isinstance(r.get("inicio"), (int, float)) and ini > r["inicio"]:
        de = numero_ano(int(r["inicio"]))
        for k in range(de + 1, n + 1):
            novas.append({"ano": k, "ts": round(ts or time.time()), "saltou": n - de})
    if not isinstance(r, dict):
        r = {"viradas": []}
    r["viradas"] = ((r.get("viradas") or []) + novas)[-MAX_VIRADAS:]
    r.update(inicio=ini, fim=int(ano["fim"]), ano=n, lido=round(ts or time.time()))
    reg[reserva] = r
    return novas


def previsao_virada(pop, classe, vida_restante=None):
    """O que muda na próxima virada (todos ganham 365 dias de uma vez): quantos trocam de classe de idade, e
    quantos machos de potencial 60%+ viram adultos. `classe(idade, especie, maior)` dá o índice da classe
    (populacao.classe_idx); `pop["_maior"]` é a régua de idade de cada espécie. Usa a idade salva (sem a fração
    do ano), como o jogo faz na virada."""
    if not pop or not pop.get("animais"):
        return None
    maior = pop.get("_maior") or {}
    mudam, machos_adultos, viram_veteranos = 0, 0, 0
    por_especie = {}
    for a in pop["animais"].values():
        salva = a.get("idade_salva")
        if not isinstance(salva, (int, float)):
            continue
        m = maior.get(a.get("especie"))
        antes, depois = classe(a.get("idade_dias"), a.get("especie"), m), classe(salva + 365, a.get("especie"), m)
        if antes is None or depois is None or depois <= antes:
            continue
        mudam += 1
        por_especie[a["especie"]] = por_especie.get(a["especie"], 0) + 1
        if a.get("sexo") == 0 and (a.get("potencial") or 0) >= 0.6 and antes < 2 <= depois:
            machos_adultos += 1
        if depois == 5:
            viram_veteranos += 1
    return {"mudam": mudam, "machos_bons_adultos": machos_adultos, "viram_veteranos": viram_veteranos,
            "por_especie": sorted(por_especie.items(), key=lambda kv: -kv[1])}
