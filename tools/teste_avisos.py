"""29/12: binóculo e chamado lidos sem gancho (mod/HS3Discovery/Scripts/avisos.lua), o ajuste dos ganchos do UE4SS
(bridge/instalador.py) e o potencial que o app completa. Sem jogo: o script do mod de verdade com avisos de mentira."""
import os
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, "..")
sys.path.insert(0, os.path.join(RAIZ, "bridge"))
import genetica  # noqa: E402
import instalador  # noqa: E402
import vigia_ganchos as v  # noqa: E402

falhas = 0


def confere(ok, nome):
    global falhas
    falhas += not ok
    print(("ok    " if ok else "FALHA ") + nome)


SCRIPTS = os.path.join(RAIZ, "mod", "HS3Discovery", "Scripts")
fontes = {n: open(os.path.join(SCRIPTS, n), encoding="utf-8").read() for n in os.listdir(SCRIPTS) if n.endswith(".lua")}

# --- o mod não usa mais gancho de função de Blueprint: só os de função nativa (/Script/...), que não passam pelo trampolim
import re  # noqa: E402
ganchos = [(n, m.group(1)) for n, f in fontes.items() for m in re.finditer(r'RegisterHook\(\s*"([^"]+)"', f)]
confere(len(ganchos) == 3 and all(c.startswith("/Script/") for _, c in ganchos), "mod: só ganchos de função nativa (%s)" % len(ganchos))
confere(not any(re.search(r"RegisterHook\(\s*[^\"\s]", f) for f in fontes.values()), "mod: nenhum gancho com caminho montado na hora")
confere(not any("ApplyPayload" in f.split("return M")[0].replace("-- ", "") and "RegisterHook(caminho" in f for f in fontes.values())
        and "OnCurrentHoldTimeUpdated\"," not in fontes["card.lua"], "mod: binóculo, chamado e segure E sem gancho")
confere("av.passo(ctxAvisos)" in fontes["main.lua"] and "_G.HS3_CHAMADO_AGORA" in fontes["card.lua"], "mod: main.lua e card.lua usam avisos.lua")

# 29/12 14h24 (v0.1.605 fechou o jogo ao recolher um animal marcado no binóculo): a espécie guardada do animal avistado é
# entregue ao jogo no abate (IsCaliberCompatibleWithAnimal). Tem que ser um FName de verdade: tabela Lua no lugar de um
# nome do jogo derruba o UE4SS (push_nameproperty lê o endereço 0x70) e o pcall não segura.
confere(not any(re.search(r"ToString\s*=\s*function", f) for f in fontes.values()), "mod: nenhuma tabela Lua fingindo ser nome do jogo (FName)")
confere(re.search(r"especiePorId\[m\.id\]\s*=\s*\{\s*TagName\s*=\s*FName\(m\.especie\)\s*\}", fontes["main.lua"]) is not None,
        "mod: a espécie do animal avistado é guardada como FName de verdade")
_abate = fontes["main.lua"][fontes["main.lua"].index("local esp = especiePorId[t.id]"):]
confere('type(esp.TagName) == "userdata"' in _abate[:_abate.index("IsCaliberCompatibleWithAnimal")],
        "mod: no abate, a espécie só vai para o jogo se for um nome do jogo de verdade")

# 29/12: o anel do "segure E" da pegada usa o tempo que o jogo pede para rastrear (1,0 s), não o do E comum (0,5 s)
_anel = fontes["card.lua"][fontes["card.lua"].index("function encherAnel"):]
confere(_anel.index('"Hold Time Threshold"') < _anel.index("HoldTimeForHoldInteract"), "mod: o anel do E lê primeiro o tempo do rastrear")
# 29/12 15h: a lista "Contratos de história" da Reputação fechava sozinha (a tela era refeita a cada atualização)
_app = open(os.path.join(RAIZ, "bridge", "web", "app.js"), encoding="utf-8").read()
_rep = _app[_app.index("function renderReputacao"):_app.index("// ---- menu ☰ do topo")]
confere("el.innerHTML !== html" not in _rep and "html === repHtml" in _rep and "d.open = true" in _rep,
        "app: a Reputação só é refeita quando muda, e mantém aberta a lista que estava aberta")

# 29/12 15h10 (usuário: "Earl não manda pontos para a adestradora de cães?" ... "faça assim"): a missão "Com o cão" paga a
# reputação ao Adestrador de cães, quando a reserva tem esse agente. Contrato que já existia fica com o agente que mostrava.
import random  # noqa: E402
import missoes  # noqa: E402
random.seed(7)
_ng = lambda g: {"urso": "Urso", "coelho": "Coelho"}.get(g, g)   # noqa: E731
_m = missoes.missao_cao(["urso"], _ng, ["Bayer"], 0, adestrador=True)
confere(_m and _m.get("vendedor") == "NPC.Vendor.DogHandler" and missoes.agente_de(_m) == "NPC.Vendor.DogHandler"
        and missoes.AGENTE_NOME[missoes.agente_de(_m)] == "Adestrador de cães", "contrato com cão: a reputação vai para o Adestrador de cães")
_m = missoes.missao_cao(["urso"], _ng, ["Bayer"], 0)
confere(_m and "vendedor" not in _m and missoes.agente_de(_m) == "NPC.Vendor.Ranger",
        "contrato com cão: reserva sem adestrador (ou ainda não visitado) paga ao agente de sempre")
confere(missoes.agente_de({"titulo": "Com o cão: urso", "grupo": "urso", "cond": {"cao_tipo": "Bayer"}, "com_cao": True}) == "NPC.Vendor.Ranger",
        "contrato com cão de antes da mudança: continua com o agente que mostrava")
_comp = open(os.path.join(RAIZ, "bridge", "companion.py"), encoding="utf-8").read()
confere('cap["adestrador"]' in _comp and 'adestrador=bool(cap.get("adestrador"))' in open(os.path.join(RAIZ, "bridge", "missoes.py"), encoding="utf-8").read(),
        "contrato com cão: o app diz ao sorteio se a reserva tem o adestrador")

# --- instalador: desliga no UE4SS os ganchos sem uso, sem tocar no resto
d = tempfile.mkdtemp()
os.makedirs(os.path.join(d, "ue4ss"))
ini = os.path.join(d, "ue4ss", "UE4SS-settings.ini")
shutil.copy(os.path.join(RAIZ, "ue4ss_kit", "ue4ss", "UE4SS-settings.ini"), ini)
antes = open(ini, "rb").read()
fora = instalador.desligar_ganchos_sem_uso(d)
depois = open(ini, "rb").read()
confere(sorted(fora) == sorted(instalador.GANCHOS_SEM_USO), "UE4SS: os 4 ganchos sem uso vão a 0")
mud = [(a, b) for a, b in zip(antes.split(b"\n"), depois.split(b"\n")) if a != b]
confere(len(mud) == 4 and len(antes) == len(depois) and all(a.replace(b"= 1", b"= 0") == b for a, b in mud),
        "UE4SS: só essas 4 linhas mudam; quebras de linha e o resto ficam iguais")
confere(b"HookEngineTick = 1" in depois and b"HookLoadMap = 1" in depois, "UE4SS: o gancho do laço do mod continua ligado")
confere(open(ini + ".antes_app", "rb").read() == antes, "UE4SS: cópia do original guardada")
confere(instalador.desligar_ganchos_sem_uso(d) == [] and instalador.desligar_ganchos_sem_uso(tempfile.mkdtemp()) == [],
        "UE4SS: na segunda vez, ou sem UE4SS, não mexe em nada")
confere("UE4SS-settings.ini.antes_app" in open(os.path.join(RAIZ, "bridge", "desinstalador.py"), encoding="utf-8").read(),
        "desinstalador: apaga a cópia das configurações")

# --- vigia: a troca rápida de permissão e as DLLs de fora
prot = {0x1000: [(0x1000, 0x40)] * 5 + [(0x1000, 0x04)] * 2 + [(0x1000, 0x40)] * 50, 0x2000: [(0x1000, 0x40)] * 99}
t = [0.0]


def consultar(end):
    t[0] += 0.0001
    fila = prot[end]
    return fila.pop(0) if len(fila) > 1 else fila[0]


p = v.piscadas(consultar, [0x1000, 0x2000], duracao=0.003, relogio=lambda: t[0])
confere(p == {0x1000: (0x04, 2)}, "vigia: pega a página que ficou sem execução por um instante, e só ela")
caminhos = [r"D:\Steam\steamapps\common\HS3\HS3\Binaries\Win64\HS3-Win64-Shipping.exe", r"C:\WINDOWS\SYSTEM32\ntdll.dll",
            r"D:\Steam\steamapps\common\HS3\HS3\Binaries\Win64\dwmapi.dll", r"D:\Steam\steamapps\common\HS3\Engine\Binaries\x.dll",
            r"C:\Program Files (x86)\Steam\gameoverlayrenderer64.dll", r"C:\Program Files\AMD\amdihk64.dll"]
confere([c.rsplit("\\", 1)[-1] for c in v.de_fora(caminhos, windows=r"C:\Windows")] == ["gameoverlayrenderer64.dll", "amdihk64.dll"]
        and v.de_fora([]) == [],
        "vigia: lista só as DLLs que não são do Windows nem do jogo")

# --- potencial do animal avistado: o app completa (o card do jogo não traz)
genetica.calibrar([])
au = genetica.auge("Animals.Types.Deer.WhiteTail.Colorado")
confere(bool(au), "genética: o auge do veado é conhecido")

# --- o script do mod de verdade, com a área de avisos de mentira
lua = next((c for c in ("lua5.4", "lua") if shutil.which(c)), None)
if lua and os.name != "nt":
    arq = os.path.join(tempfile.mkdtemp(), "t.lua")
    with open(arq, "w", encoding="utf-8") as f:
        f.write('''
local function obj(t) t.IsValid = function() return true end; return t end
local function lista(itens) return { GetArrayNum = function() return #itens end,
    ForEach = function(_, fn) for i, x in ipairs(itens) do fn(i, { get = function() return x end }) end end } end
local function card(nome, id) return obj({ GetFName = function() return { ToString = function() return nome end } end,
    W_TrackAnimal = obj({ ["Animal Id"] = id }) }) end
local avisos = {}
local zona = obj({ SpawnedNotificationWidgets = lista(avisos) })
local procuras, varreduras = 0, 0
local comps = {}
local function bicho(id, esp, x, y, sexo, dias, gen, g)
    local dono = obj({ EcoSimCreatureId = id, SpeciesTag = { TagName = { ToString = function() return esp end } },
        K2_GetActorLocation = function() return { X = x, Y = y, Z = 5 } end, GetFullName = function() return "AnimalCharacter bicho" .. id end })
    comps[#comps + 1] = obj({ GetOwner = function() return dono end, GeneticScore = gen,
        ReplicatedCosmeticInfo = { Sex = sexo, LegendaryStatus = 0, AgeDays = dias, WeightG = g } })
    return dono
end
local veado = bicho(77, "Animals.Types.Deer.WhiteTail.Colorado", 100, 200, 1, 2063, 0.431, 61500)
local sons = {}
local escuta = obj({ Actors = lista(sons) })
function FindFirstOf(c)
    procuras = procuras + 1
    if c == "B_NotificationZoneSingle_C" then return zona end
    if c == "VocalizationPingListener" then return escuta end
end
function FindAllOf(c) varreduras = varreduras + 1; return comps end
local M = dofile(arg[1])
local relogio = 0
os.clock = function() return relogio end
local marcados, registro, calmo, reserva = {}, {}, false, true
local ctx = { log = function(t) registro[#registro + 1] = t end, naReserva = function() return reserva end,
    calmo = function() return calmo end, marcar = function(m) marcados[#marcados + 1] = m end,
    perto = function(id) return id == 5 and { especie = "Animals.Types.Rabbit", x = 1, y = 2, z = 3 } or nil end,
    cosmetico = function(id) return id == 5 and { sexo = 0, dias = 300, gen = 0.5, lend = 2, peso = 1.4 } or nil end }
local function voltas(n) for _ = 1, n do relogio = relogio + 0.05; M.passo(ctx) end end
-- 1. sem aviso: nada, e a área só é procurada uma vez
reserva = false; voltas(3); reserva = true
voltas(40)
print("vazio", #marcados, procuras, varreduras)
-- 2. card novo, ainda sem o número; depois o número chega
avisos[1] = card("B_AnimalSpottedNotification_C_1", 0)
voltas(2); print("sem_id", #marcados)
avisos[1].W_TrackAnimal["Animal Id"] = 77
voltas(1)
local m = marcados[1] or {}
print("veado", #marcados, m.id, m.especie, m.sexo, m.idade_dias, m.genetica, m.peso_kg, m.pos and m.pos.x, m.lendario, m.potencial)
voltas(20); print("repetido", #marcados, varreduras)
-- 3. outro card ao mesmo tempo, de um bicho que o mod já tinha lido há pouco: sem varrer nada
avisos[2] = card("B_AnimalSpottedNotification_C_2", 5); avisos[3] = card("B_AnimalTrackNotification_C_9", 77)
voltas(1); m = marcados[2] or {}
print("coelho", #marcados, m.id, m.especie, m.sexo, m.lendario, m.peso_kg, varreduras)
-- 4. o mesmo card passa a mostrar outro animal; e bicho que não existe, no período calmo, espera
bicho(88, "Animals.Types.Elk", 9, 9, 0, 1886, 0.5285, 310000)
calmo = true; avisos[1].W_TrackAnimal["Animal Id"] = 88
voltas(10); print("calmo", #marcados, varreduras)
calmo = false; voltas(1); m = marcados[3] or {}
print("uapiti", #marcados, m.id, m.especie, varreduras)
-- 5. os cards somem e o mesmo animal é marcado de novo: conta de novo
for i = #avisos, 1, -1 do avisos[i] = nil end
voltas(2); avisos[1] = card("B_AnimalSpottedNotification_C_3", 77); voltas(1)
print("de_novo", #marcados, marcados[4] and marcados[4].id)
-- 6. chamado: o som novo e o bicho dele
local function som(nome, animal) return obj({ GetFullName = function() return "VocalizationActor " .. nome end, Animal = animal }) end
print("sem_som", tostring(M.chamado()))
sons[1] = som("a", veado); local c1 = M.chamado()
sons[2] = som("b", nil); local c2 = M.chamado()
local c3 = M.chamado()
print("som", c1.ator, c2.ator, c3.ator)
print("registro", #registro, registro[1] or "")
''')
    r = subprocess.run([lua, arq, os.path.join(SCRIPTS, "avisos.lua")], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1500:], r.stderr[-1500:])
    s = {x.split("\t")[0]: x.split("\t")[1:] for x in r.stdout.strip().split("\n")}
    confere(r.returncode == 0, "mod (Lua de verdade): o script roda inteiro")
    confere(s.get("vazio") == ["0", "1", "0"], "mod: sem aviso na tela não marca nada, procura a área uma vez só e não varre o jogo")
    confere(s.get("sem_id") == ["0"], "mod: card ainda sem o número do animal: espera")
    confere(s.get("veado", [])[:9] == ["1", "77", "Animals.Types.Deer.WhiteTail.Colorado", "1", "2063", "0.431", "61.5", "100", "0"]
            and s["veado"][9] == "nil", "mod: animal avistado com espécie, sexo, idade, genética, peso e lugar lidos dele; sem potencial")
    confere(s.get("repetido") == ["1", "1"], "mod: o mesmo card na tela não conta de novo nem varre de novo")
    confere(s.get("coelho") == ["2", "5", "Animals.Types.Rabbit", "0", "2", "1.4", "1"], "mod: bicho já lido há pouco sai da memória, sem varrer; card de pegada não é avistamento")
    confere(s.get("calmo") == ["2", "1"] and s.get("uapiti") == ["3", "88", "Animals.Types.Elk", "2"],
            "mod: no período calmo espera sem varrer; depois acha o animal")
    confere(s.get("de_novo") == ["4", "77"], "mod: marcar o mesmo animal de novo, num card novo, conta de novo")
    confere(s.get("sem_som") == ["nil"] and s.get("som") == ["AnimalCharacter bicho77", "VocalizationActor b", "VocalizationActor b"],
            "mod: chamado: o som mais novo, com o bicho dele quando o jogo diz")
    confere(s.get("registro", ["0"])[0] == "1" and "sem gancho" in s["registro"][1], "mod: avisa uma vez só no registro")
else:
    print("(sem Lua aqui: a parte do script do mod roda no CI)")

print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
