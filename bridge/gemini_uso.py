"""Contador de uso do Gemini (21/12, usuário: "Eu precisava saber como contabilizar o API pra saber quanto estou usando e
quanto falta"; aprovou: "Perfeito, faça isso").

O Google não diz pela API quanto da cota grátis já foi gasto. Então o app conta o que ELE mesmo manda: cada pedido, por
uso (pergunta, comando do cão, teste) e por modelo, e marca o modelo cuja cota do dia acabou (o Google avisa com o erro
429 "PerDay"). A cota do dia zera à meia-noite do horário do Pacífico (5h em Brasília no nosso verão, 4h no inverno de lá).
O que outro app gasta com a mesma chave (ex.: o engenheiro do AMS2) só aparece em aistudio.google.com/rate-limit.

A conexão ao vivo (Pergunte ao Earl pela tecla e avisos na voz do Earl) tem limites próprios do Google: conta à parte,
em conexões abertas e falas.
"""
import datetime
import json
import os
import threading
import time

ARQUIVO = None                 # a Companion põe o caminho (gemini_uso.json, ao lado do dados_hs3.json)
DIAS_GUARDADOS = 14
NOMES_USO = {"pergunta": "Perguntas ao Earl", "cao": "Comando do cão", "teste": "Teste da chave",
             "aviso": "Avisos na voz do Earl", "narracao": "Narração da história", "contratos": "Pedidos de moradores nos contratos", "pergunta_ao_vivo": "Perguntas ao Earl (ao vivo)"}

_trava = threading.Lock()
_dados = None
_gravado = 0.0


def _domingo(ano, mes, n):
    """n-ésimo domingo do mês (data)."""
    d = datetime.date(ano, mes, 1)
    d += datetime.timedelta(days=(6 - d.weekday()) % 7)
    return d + datetime.timedelta(weeks=n - 1)


def _offset_pacifico(utc):
    """Horas do Pacífico em relação a UTC: −7 no horário de verão de lá (2º domingo de março 2h até 1º domingo de
    novembro 2h), −8 no resto. Sem depender do banco de fusos do Windows."""
    inicio = datetime.datetime.combine(_domingo(utc.year, 3, 2), datetime.time(10))    # 2h PST = 10h UTC
    fim = datetime.datetime.combine(_domingo(utc.year, 11, 1), datetime.time(9))      # 2h PDT = 9h UTC
    return -7 if inicio <= utc.replace(tzinfo=None) < fim else -8


def dia_da_cota(agora=None):
    """'AAAA-MM-DD' do dia da cota (calendário do Pacífico)."""
    utc = datetime.datetime.fromtimestamp(time.time() if agora is None else agora, datetime.timezone.utc)
    return (utc + datetime.timedelta(hours=_offset_pacifico(utc))).strftime("%Y-%m-%d")


def proxima_virada(agora=None):
    """Hora (epoch) da próxima meia-noite do Pacífico."""
    t = time.time() if agora is None else agora
    utc = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
    off = _offset_pacifico(utc)
    local = utc + datetime.timedelta(hours=off)
    meia = datetime.datetime.combine(local.date() + datetime.timedelta(days=1), datetime.time(0), datetime.timezone.utc)
    alvo = meia - datetime.timedelta(hours=off)
    return alvo.timestamp()


def _carregar():
    global _dados
    if _dados is not None:
        return _dados
    _dados = {"dias": {}}
    if ARQUIVO and os.path.exists(ARQUIVO):
        try:
            with open(ARQUIVO, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("dias"), dict):
                _dados = d
        except (OSError, ValueError):
            pass
    return _dados


def _gravar(forcar=False):
    global _gravado
    if not ARQUIVO:                  # arquivo pequeno e poucos pedidos por dia: grava a cada um
        return
    _gravado = time.time()
    try:
        tmp = ARQUIVO + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_dados, f, ensure_ascii=False)
        os.replace(tmp, ARQUIVO)
    except OSError:
        pass


def _dia(agora=None):
    d = _carregar()
    chave = dia_da_cota(agora)
    dia = d["dias"].setdefault(chave, {"usos": {}, "modelos": {}, "ao_vivo": {"conexoes": 0, "falas": 0, "quedas_cota": 0}})
    for velho in sorted(d["dias"])[:-DIAS_GUARDADOS]:
        del d["dias"][velho]
    return dia


def registrar(uso, modelo, resultado, agora=None):
    """Um pedido feito pelo app. resultado: "ok", "erro" (chegou e deu erro), "cota_dia" (acabou a do dia),
    "cota_minuto" (muitos seguidos), "cheio" (o Google estava sem vaga) ou "mudo" (não respondeu a tempo)."""
    with _trava:
        dia = _dia(agora)
        u = dia["usos"].setdefault(uso, {"pedidos": 0, "ok": 0})
        m = dia["modelos"].setdefault(modelo, {"pedidos": 0, "ok": 0, "cota_dia": False, "cota_minuto": 0, "falhas": 0})
        if resultado in ("ok", "erro"):
            u["pedidos"] += 1
            m["pedidos"] += 1
            if resultado == "ok":
                u["ok"] += 1
                m["ok"] += 1
        if resultado == "cota_dia":
            m["cota_dia"] = True
        elif resultado == "cota_minuto":
            m["cota_minuto"] += 1
        elif resultado in ("cheio", "mudo", "erro"):
            m["falhas"] += 1
        _gravar()


def registrar_ao_vivo(tipo, agora=None):
    """Conexão ao vivo: "conexao" (abriu), "fala" (pergunta ou aviso respondido) ou "cota" (caiu por cota)."""
    with _trava:
        av = _dia(agora)["ao_vivo"]
        chave = {"conexao": "conexoes", "fala": "falas", "cota": "quedas_cota"}.get(tipo)
        if chave:
            av[chave] = av.get(chave, 0) + 1
            _gravar()


def resumo(agora=None):
    """Para a tela (Ajustes › Pergunte ao Earl)."""
    with _trava:
        dia = _dia(agora)
        virada = proxima_virada(agora)
        usos = [{"uso": k, "nome": NOMES_USO.get(k, k), **v} for k, v in sorted(dia["usos"].items(), key=lambda kv: -kv[1]["pedidos"])]
        modelos = [{"modelo": k, **v} for k, v in sorted(dia["modelos"].items(), key=lambda kv: -kv[1]["pedidos"])]
        d = _carregar()
        semana = [{"dia": k, "pedidos": sum(u["pedidos"] for u in v.get("usos", {}).values()),
                   "falas_ao_vivo": (v.get("ao_vivo") or {}).get("falas", 0)} for k, v in sorted(d["dias"].items())[-7:]]
        return {"dia": dia_da_cota(agora), "zera_em": virada, "total": sum(u["pedidos"] for u in usos),
                "usos": usos, "modelos": modelos, "esgotados": [m["modelo"] for m in modelos if m["cota_dia"]],
                "ao_vivo": dict(dia["ao_vivo"]), "semana": semana}


def gravar_agora():
    with _trava:
        if _dados is not None:
            _gravar(forcar=True)
