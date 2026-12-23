-- Lugares longe do caçador (23/12): peças usadas pela barraca 3D e pelas câmeras de trilha.
--  * criar e apagar atores nossos; traço de linha com o nome do que foi atingido; altura do terreno num ponto;
--  * "acordar" um lugar longe: um Pawn vazio com carregador de terreno (World Partition) e, se pedido, com o componente
--    de caçador, que faz o jogo criar ali os bichos de verdade. Receita medida em docs/descobertas-tecnicas-hs3.md.
-- Nada de UObject guardado entre um passo e outro: só o nome do ator (texto).
local L = {}

local COR = { R = 0, G = 0, B = 0, A = 0 }
local ZERO = { X = 0, Y = 0, Z = 0 }
local COMP_TERRENO = "/Script/Engine.WorldPartitionStreamingSourceComponent"
local COMP_CACADOR = "/Script/HS3AnimalsRuntime.HunterInterfaceComponent"

function L.ok(o)
    local a, v = pcall(function() return o ~= nil and type(o) == "userdata" and o:IsValid() end)
    return a and v == true
end
local ok = L.ok

function L.caminho(o) return o:GetFullName():match("^%S+%s+(.+)$") end
function L.ator(nome)
    if not nome then return nil end
    local a; pcall(function() a = StaticFindObject(nome) end)
    return ok(a) and a or nil
end
function L.apagar(nome)
    local a = L.ator(nome)
    if a then pcall(function() a:K2_DestroyActor() end) end
end
function L.jogador()
    local pc = FindFirstOf("HS3PlayerController")
    if not ok(pc) or not ok(pc.Pawn) then return nil end
    return pc, pc.Pawn
end
function L.tf(pos) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = pos, Scale3D = { X = 1, Y = 1, Z = 1 } } end

-- cria um ator da classe em pos; antes(ator) roda com ele ainda por terminar (malha, mobilidade)
function L.criar(pc, classe, pos, antes)
    local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local cls, a = StaticFindObject(classe), nil
    local okB = pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, L.tf(pos), 1, nil, 0) end)
    if not okB or not ok(a) then pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, L.tf(pos), 1, nil) end) end
    if not ok(a) then error("não criou " .. classe) end
    if antes then antes(a) end
    if not pcall(function() GS:FinishSpawningActor(a, L.tf(pos), 0) end) then GS:FinishSpawningActor(a, L.tf(pos)) end
    return a
end

function L.malha(caminho)
    local m
    pcall(function() m = StaticFindObject(caminho) end)
    if not ok(m) then pcall(function() m = LoadAsset(caminho) end) end
    if not ok(m) then pcall(function() m = StaticFindObject(caminho) end) end
    return ok(m) and m or nil
end

-- traço de a até b: devolve a posição atingida e o nome do componente (nil = nada no caminho)
function L.traco(pawn, a, b)
    local KSL, h = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary"), {}
    if not KSL:LineTraceSingle(pawn, a, b, 0, false, {}, 0, h, true, COR, COR, 0) or not h.Location then return nil end
    local nome = ""
    pcall(function()
        local c = h.Component
        pcall(function() if c.get then c = c:get() end end)
        if ok(c) then nome = c:GetFullName() end
    end)
    return h.Location, nome
end

-- altura do terreno no ponto, passando por árvore, bicho e objeto; nil = terreno ainda não carregado
function L.terreno(pawn, x, y, topo, fundo)
    local z = topo
    for _ = 1, 60 do
        local p, nome = L.traco(pawn, { X = x, Y = y, Z = z }, { X = x, Y = y, Z = fundo or (topo - 60000) })
        if not p then return nil end
        if nome:find("Landscape", 1, true) then return p.Z end
        z = p.Z - 20
    end
    return nil
end

-- fração do caminho de a até b sem nada na frente (1 = visão livre)
function L.livre(pawn, a, b)
    local p = L.traco(pawn, a, b)
    if not p then return 1 end
    local t = (b.X - a.X) ^ 2 + (b.Y - a.Y) ^ 2 + (b.Z - a.Z) ^ 2
    return t > 0 and math.sqrt(((p.X - a.X) ^ 2 + (p.Y - a.Y) ^ 2 + (p.Z - a.Z) ^ 2) / t) or 1
end

function L.distancia(a, x, y) return math.sqrt((a.X - x) ^ 2 + (a.Y - y) ^ 2) end

-- põe o carregador de terreno no lugar. Devolve o nome do ator, que precisa ser apagado (L.apagar) no fim.
function L.acordar(pc, x, y, z)
    local pos = { X = x, Y = y, Z = z }
    local a = L.criar(pc, "/Script/Engine.Pawn", pos)
    if not ok(a.RootComponent) then           -- o Pawn vazio nasce sem raiz, e sem raiz não tem posição
        a:AddComponentByClass(StaticFindObject("/Script/Engine.SceneComponent"), false, L.tf(pos), false)
    end
    a:K2_SetActorLocationAndRotation(pos, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
    a:AddComponentByClass(StaticFindObject(COMP_TERRENO), false, L.tf(ZERO), false):EnableStreamingSource()
    return L.caminho(a)
end

-- com o terreno já carregado: o jogo passa a criar os bichos em volta. Devolve o nome do controlador (apagar também).
function L.chamarBichos(pc, nomePawn)
    local a = L.ator(nomePawn)
    if not a then error("o lugar foi apagado") end
    local c = a:AddComponentByClass(StaticFindObject(COMP_CACADOR), false, L.tf(ZERO), false)
    c:SetVisibilityFactor(0.0); c:SetOdorEmissionFactor(0.0); c:SetNoiseEmissionFactor(0.0)
    local ac = L.criar(pc, "/Script/AIModule.AIController", a:K2_GetActorLocation())
    ac:Possess(a)
    return L.caminho(ac)
end

-- ~0,5 s depois de chamarBichos: os bichos não percebem a câmera (nunca chamar com o Pawn do jogador)
function L.esconder(nomePawn)
    local a, u = L.ator(nomePawn), StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
    local _, pawn = L.jogador()
    if not a or not ok(u) or not pawn or L.caminho(pawn) == nomePawn then return end
    if u:IsPlayerDetectable(a) then u:ToggleHunterUndetectable(a) end
end

return L
