"""07/12: gera bridge/contratos_catalogo.py a partir de tools/dados/contratos_jogo_export.json (exportado do jogo pela
sonda dev\\exportar_contratos.lua). Guarda, de cada contrato do jogo (menos os de teste DEV): título, vendedor,
reservas, dificuldade, se é diário, e o que paga (créditos, reputação, sequência).
Uso: python tools/contratos_catalogo_build.py"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(AQUI, "dados", "contratos_jogo_export.json"), encoding="utf-8"))
cat = {}
for c in d["contratos"]:
    cid = c["id"].split(":")[-1]
    mapas = [m.rsplit("/", 1)[-1] for m in c.get("mapas") or []]
    if "DEV" in cid or not mapas or any(m.startswith("DEV_") for m in mapas):
        continue
    rep = sum(int(b.get("ReputationReward") or 0) for b in c.get("bonus") or [])
    seq = sum(int(b.get("ReputationStreakIncrease") or 0) for b in c.get("bonus") or [])
    cred = sum(int(b.get("CurrencyReward") or 0) for b in c.get("bonus") or [])
    cat[cid] = {"titulo": c.get("titulo"), "vendedor": c.get("vendedor"), "mapas": mapas,
                "dificuldade": (c.get("dificuldade") or "").rsplit(".", 1)[-1], "diario": bool(c.get("diario")),
                "reputacao": rep, "sequencia": seq, "creditos": cred,
                "historia": not c.get("diario") and ("_Story_" in cid or "_Onboarding_" in cid)}
linhas = ['"""Gerado por tools/contratos_catalogo_build.py (07/12) a partir dos contratos exportados do jogo. Não editar."""',
          "", "CONTRATOS = {"]
for cid in sorted(cat):
    linhas.append(f"    {cid!r}: {json.dumps(cat[cid], ensure_ascii=False)},".replace("true", "True").replace("false", "False"))
linhas.append("}")
open(os.path.join(AQUI, "..", "bridge", "contratos_catalogo.py"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")
print(len(cat), "contratos;", sum(1 for x in cat.values() if x["historia"]), "de história")
