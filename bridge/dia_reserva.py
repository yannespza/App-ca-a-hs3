"""O dia do jogo que aparece nas telas (30/12/2026, dono: "a ficha acusou dia 60, mas no Texas é dia 17. Tem diferença entre os mapas").

O contador do app (dados["dia_jogo"]) é um só para todas as reservas: serve para contas e prazos, não para mostrar. Cada reserva tem o
calendário dela (ano_jogo.py), que só anda com você lá. Aqui fica a tabela contador -> dia da reserva: anotada ao vivo e, para o que é
antigo, tirada da data da morte de cada abate no save (tiros_save "dia_reserva"). Conferido com o save de 29/12: nunca dois dias diferentes
da mesma reserva para o mesmo contador, fora 1 caso em 40."""

TABELA = {}                 # {reserva: {contador: dia da reserva}}: a mesma de dados["dias_reserva"], com número na chave
AQUI = [None]               # reserva em que você está


def carregar(guardado):
    TABELA.clear()
    for nv, t in (guardado or {}).items():
        TABELA[nv] = {int(k): int(v) for k, v in (t or {}).items()}


def anotar(guardado, nv, contador, dia):
    """Devolve True se mudou alguma coisa."""
    if not nv or not isinstance(contador, int) or not isinstance(dia, int) or dia < 1 or (guardado.get(nv) or {}).get(str(contador)) == dia:
        return False
    guardado.setdefault(nv, {})[str(contador)] = dia
    TABELA.setdefault(nv, {})[contador] = dia
    return True


def dia(contador, nv=None):
    """O dia da reserva para um dia do contador. Sem anotação daquele dia, conta a partir do vizinho; sem tabela, devolve o próprio contador."""
    t = TABELA.get(nv) or TABELA.get(AQUI[0])
    if not isinstance(contador, int) or not t:
        return contador
    if contador in t:
        return t[contador]
    antes, depois = max((k for k in t if k < contador), default=None), min((k for k in t if k > contador), default=None)
    if antes is None:
        return max(1, t[depois] - (depois - contador))
    d = t[antes] + contador - antes
    return d if depois is None else min(d, t[depois])


def dos_abates(guardado, abates, tiros):
    """Preenche o passado com a data da morte de cada abate. Devolve quantas anotações mudaram."""
    n = 0
    for a in abates or []:
        i = a.get("id")
        t = tiros.get(i) or (tiros.get(int(i)) if str(i).isdigit() else None)
        n += anotar(guardado, a.get("reserva"), a.get("dia_jogo"), (t or {}).get("dia_reserva"))
    return n
