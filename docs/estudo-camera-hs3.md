# Estudo da câmera de trilha: sondas (23/12)

O resultado está em `descobertas-tecnicas-hs3.md`, seção "Câmera de trilha". Aqui ficam as três sondas que valem reaproveitar.
Só para uso com o jogo aberto e com autorização do dono: criam um caçador invisível na simulação e apagam no fim.

## camera_foto6.lua

Fotógrafo completo. Lê `dev\camera_foto.txt`: `nome x y filtro dist_m alt_m fov quantas intervalo_s [flash 0/1] [força]`

```lua
-- Câmera da reserva, fotógrafo que vai longe (23/12). Lê dev\camera_foto.txt: nome x y filtro dist_m alt_m fov quantas intervalo_s
-- Põe em (x, y) um Pawn vazio com carregador de terreno + HunterInterfaceComponent (possuído por um AIController e invisível aos bichos): o jogo
-- cria os bichos de verdade em volta dele. Depois fotografa o bicho do filtro mais perto. Tudo é apagado no fim.
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "camera_foto_log.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function caminho(o) return o:GetFullName():match("^%S+%s+(.+)$") end
if _G.HS3_CAMFOTO then pcall(function() _G.HS3_PARAR(_G.HS3_CAMFOTO) end); _G.HS3_CAMFOTO = nil end
local fila = {}
for l in io.lines(DIR .. "camera_foto.txt") do
    local t = {}; for w in l:gmatch("%S+") do t[#t + 1] = w end
    if #t >= 9 and t[1]:sub(1, 1) ~= "#" then fila[#fila + 1] = t end
end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local pcNome = caminho(pc)
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local COR = { R = 0, G = 0, B = 0, A = 0 }
local TF = function(q) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = q, Scale3D = { X = 1, Y = 1, Z = 1 } } end
local function comp(hit)
    local n = ""; pcall(function() local c = hit.Component; pcall(function() if c.get then c = c:get() end end); if ok(c) then n = c:GetFullName() end end); return n
end
local function chao(pawn, x, y, topo)
    local z = topo
    for _ = 1, 40 do
        local h = {}
        if not KSL:LineTraceSingle(pawn, { X = x, Y = y, Z = z }, { X = x, Y = y, Z = z - 400000 }, 0, false, {}, 0, h, true, COR, COR, 0) or not h.Location then return nil end
        if comp(h):find("Landscape", 1, true) then return h.Location.Z end
        z = h.Location.Z - 50
    end
end
local function livre(pawn, a, b)     -- fração do caminho sem nada na frente
    local h = {}
    if not KSL:LineTraceSingle(pawn, a, b, 0, false, {}, 0, h, true, COR, COR, 0) then return 1 end
    local L = h.Location; if not L then return 1 end
    local t = math.sqrt((L.X - a.X) ^ 2 + (L.Y - a.Y) ^ 2 + (L.Z - a.Z) ^ 2) / math.sqrt((b.X - a.X) ^ 2 + (b.Y - a.Y) ^ 2 + (b.Z - a.Z) ^ 2)
    return t
end
local function cria(pc, cls, pos)
    local a
    pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, StaticFindObject(cls), TF(pos), 1, nil, 0) end)
    if not ok(a) then pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, StaticFindObject(cls), TF(pos), 1, nil) end) end
    if not ok(a) then error("nao criou " .. cls) end
    if not pcall(function() GS:FinishSpawningActor(a, TF(pos), 0) end) then GS:FinishSpawningActor(a, TF(pos)) end
    return a
end
local Z0 = { X = 0, Y = 0, Z = 0 }
local i, fase, cam, isca, ctl, bicho, cap, t0, h, pior, ult, tent = 1, 0, nil, nil, nil, nil, 0, 0, nil, 0, nil, 0
local function some(n) if n then pcall(function() local c = StaticFindObject(n); if ok(c) then c:K2_DestroyActor() end end) end end
local function apaga() some(cam); some(ctl); some(isca); cam, ctl, isca = nil, nil, nil end
local function mira(pawn, b, v)
    local q = b:K2_GetActorLocation(); local d, alt = tonumber(v[5]) * 100, tonumber(v[6]) * 100
    local y0, melhor = b:K2_GetActorRotation().Yaw, nil
    for _, o in ipairs({ 50, -50, 25, -25, 80, -80, 0, 110, -110, 150, -150, 180 }) do
        local g = math.rad(y0 + o); local x, y = q.X + math.cos(g) * d, q.Y + math.sin(g) * d
        local z = chao(pawn, x, y, q.Z + 3000)
        if z then
            local c = { X = x, Y = y, Z = z + alt }; local f = 1
            for _, w in ipairs({ { 0, 20 }, { 120, 40 }, { -120, 40 }, { 60, -20 }, { -60, 100 } }) do
                f = math.min(f, livre(pawn, c, { X = q.X - math.sin(g) * w[1], Y = q.Y + math.cos(g) * w[1], Z = q.Z + w[2] }))
            end
            if not melhor or f > melhor.f + 0.05 then melhor = { f = f, c = c, o = o } end
            if f > 0.93 then break end
        end
    end
    if not melhor then return nil end
    local c = melhor.c; local dx, dy, dz = q.X - c.X, q.Y - c.Y, q.Z - c.Z
    return c, { Pitch = math.deg(math.atan(dz, math.sqrt(dx * dx + dy * dy))), Yaw = math.deg(math.atan(dy, dx)), Roll = 0 }, melhor.f
end
h = _G.HS3_LOOP(100, function()
    local ag = os.clock(); if ult and ag - ult > pior then pior = ag - ult end; ult = ag
    local e, m = pcall(function()
        local v = fila[i]
        if not v then apaga(); _G.HS3_PARAR(h); _G.HS3_CAMFOTO = nil; p("fim"); return end
        local pc = StaticFindObject(pcNome); if not ok(pc) or not ok(pc.Pawn) then error("jogador sumiu") end
        local pawn, X, Y = pc.Pawn, tonumber(v[2]), tonumber(v[3])
        local dt = os.clock() - t0
        if fase == 0 then
            local a = cria(pc, "/Script/Engine.Pawn", { X = X, Y = Y, Z = 0 }); isca = caminho(a)
            if not ok(a.RootComponent) then a:AddComponentByClass(StaticFindObject("/Script/Engine.SceneComponent"), false, TF({ X = X, Y = Y, Z = 0 }), false) end
            a:K2_SetActorLocationAndRotation({ X = X, Y = Y, Z = 0 }, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
            a:AddComponentByClass(StaticFindObject("/Script/Engine.WorldPartitionStreamingSourceComponent"), false, TF(Z0), false):EnableStreamingSource()
            t0 = os.clock(); fase = 1; pior = 0
        elseif fase == 1 then
            if dt < 1.5 then return end
            local z = chao(pawn, X, Y, 100000)
            if not z then if dt > 30 then error("nao carregou") end; return end
            local a = StaticFindObject(isca)
            a:K2_SetActorLocationAndRotation({ X = X, Y = Y, Z = z + 100 }, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
            local c = a:AddComponentByClass(StaticFindObject("/Script/HS3AnimalsRuntime.HunterInterfaceComponent"), false, TF(Z0), false)
            c:SetVisibilityFactor(0.0); c:SetOdorEmissionFactor(0.0); c:SetNoiseEmissionFactor(0.0)
            local ac = cria(pc, "/Script/AIModule.AIController", { X = X, Y = Y, Z = z + 100 }); ctl = caminho(ac); ac:Possess(a)
            p(string.format("%s chao %.0f em %.1f s", v[1], z, dt))
            t0 = os.clock(); fase = 2; tent = 0
        elseif fase == 2 then
            if dt < 0.5 then return end
            local a, u = StaticFindObject(isca), StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
            if u:IsPlayerDetectable(a) then u:ToggleHunterUndetectable(a) end
            p(v[1] .. " bichos percebem a camera: " .. tostring(u:IsPlayerDetectable(a)) .. " / percebem o jogador: " .. tostring(u:IsPlayerDetectable(pawn)))
            t0 = os.clock(); fase = 3
        elseif fase == 3 then
            if dt < 5 then return end
            local l, melhor, md, n = FindAllOf("AnimalCharacter") or {}, nil, 1e12, 0
            for k = 1, #l do
                if ok(l[k]) then
                    local q = l[k]:K2_GetActorLocation(); local d = math.sqrt((q.X - X) ^ 2 + (q.Y - Y) ^ 2)
                    if d < 80000 then n = n + 1; if d < md and l[k]:GetFullName():match("^(%S+)"):find(v[4]) then melhor, md = l[k], d end end
                end
            end
            if not melhor then if dt > 25 then p(v[1] .. " sem " .. v[4] .. " (" .. n .. " bichos perto)"); apaga(); i = i + 1; fase = 0 end; return end
            bicho = caminho(melhor)
            p(string.format("%s %d bichos em %.1f s; escolhido %s a %.0f m, id %d", v[1], n, dt, melhor:GetFullName():match("^(%S+)"), md / 100, melhor.EcoSimCreatureId))
            local pos = mira(pawn, melhor, v) or melhor:K2_GetActorLocation()
            StaticFindObject(isca):K2_SetActorLocationAndRotation(pos, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
            _G.CAMQ = nil
            t0 = os.clock(); fase = 4; cap = 0
        elseif fase == 4 then
            if not _G.CAMQ then
                _G.CAMQ = true
                local q = StaticFindObject(isca):K2_GetActorLocation()
                p(v[1] .. " textura e grama " .. tostring(pcall(function() pc:ClientAddTextureStreamingLoc(q, 25.0, false) end)))
                local u = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
                p(v[1] .. " percebem a camera (2a leitura): " .. tostring(u:IsPlayerDetectable(StaticFindObject(isca))))
            end
            if dt < 8 then return end
            local b = StaticFindObject(bicho); if not ok(b) then error("bicho sumiu") end
            local pos, rot, f = mira(pawn, b, v); if not pos then error("sem lugar") end
            local a = cria(pc, "/Script/Engine.SceneCapture2D", pos); cam = caminho(a)
            local c = a.CaptureComponent2D
            c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true
            c.FOVAngle = tonumber(v[7]); c.CaptureSource = 2
            if v[10] == "1" then       -- flash: luz só ali, a quilômetros do jogador
                local okl, l = pcall(function() return a:AddComponentByClass(StaticFindObject("/Script/Engine.SpotLightComponent"), false, TF(Z0), false) end)
                p(v[1] .. " flash " .. tostring(okl and ok(l)))
                if okl and ok(l) then
                    l:SetMobility(2); l:SetAttenuationRadius(6000.0); l:SetOuterConeAngle(48.0); l:SetInnerConeAngle(20.0); l:SetIntensity(tonumber(v[11]) or 5000.0); l:SetCastShadows(false)
                end
            end
            c.TextureTarget = K:CreateRenderTarget2D(pc, 1280, 720, 10, { R = 0, G = 0, B = 0, A = 1 }, false, false)
            a:K2_SetActorLocationAndRotation(pos, rot, false, {}, true)
            local nn, l = 0, FindAllOf("NiagaraComponent") or {}     -- ícones das pistas (pegadas, tocas...) são Niagara: ficam fora da foto
            for k = 1, #l do pcall(function()
                if ok(l[k]) then
                    local o = l[k]:GetOwner()
                    if ok(o) then
                        local q = l[k]:K2_GetComponentLocation()
                        if (q.X - pos.X) ^ 2 + (q.Y - pos.Y) ^ 2 < 2.5e8 then c:HideComponent(l[k]); nn = nn + 1 end
                    end
                end
            end) end
            p(v[1] .. " icones escondidos " .. nn)
            p(string.format("%s camera %.0f %.0f %.0f livre %.2f", v[1], pos.X, pos.Y, pos.Z, f)); fase = 5; t0 = os.clock(); tent = 0; cap = 0
        elseif fase == 5 then
            local a = StaticFindObject(cam); if not ok(a) then error("camera sumiu") end
            local c = a.CaptureComponent2D
            c:CaptureScene(); tent = tent + 1        -- a textura do chão precisa de umas voltas para ficar nítida
            if tent >= 12 and dt >= 4 + cap * tonumber(v[9]) then
                K:ExportRenderTarget(a, c.TextureTarget, HS3.dir .. "dev", "cam_" .. v[1] .. "_" .. (cap + 1) .. ".png")
                -- "infravermelho": cor pura (7) e relevo das superfícies (6), que não dependem da luz do dia
                for _, fo in ipairs({ 7, 6 }) do
                    c.CaptureSource = fo; c:CaptureScene()
                    K:ExportRenderTarget(a, c.TextureTarget, HS3.dir .. "dev", "cam_" .. v[1] .. "_" .. (cap + 1) .. "_f" .. fo .. ".png")
                end
                c.CaptureSource = 2; cap = cap + 1
                if cap >= tonumber(v[8]) then
                    p(string.format("%s %d fotos; pior volta %.0f ms", v[1], cap, pior * 1000)); apaga(); i = i + 1; fase = 0
                end
            end
        end
    end)
    if not e then p("ERRO " .. tostring(m)); apaga(); i = i + 1; fase = 0 end
end)
_G.HS3_CAMFOTO = h
return "indo longe " .. #fila
```

## sonda_camera6.lua

Medição de quadros por segundo

```lua
-- Câmera da reserva, sonda 6 (23/12): quadros por segundo antes, com a câmera ligada longe, tirando foto, e depois; e que atores são os ícones brancos das pistas.
local ARQ = HS3.dir .. "dev\\camera6.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function caminho(o) return o:GetFullName():match("^%S+%s+(.+)$") end
local X, Y = -128255, -215094
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local pcNome = caminho(pc)
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local function TF(q) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = q, Scale3D = { X = 1, Y = 1, Z = 1 } } end
local Z0 = { X = 0, Y = 0, Z = 0 }
local function cria(pc, cls, pos)
    local a
    pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, StaticFindObject(cls), TF(pos), 1, nil, 0) end)
    if not ok(a) then error("nao criou " .. cls) end
    if not pcall(function() GS:FinishSpawningActor(a, TF(pos), 0) end) then GS:FinishSpawningActor(a, TF(pos)) end
    return a
end
local isca, ctl, cam
local function some(n) if n then pcall(function() local c = StaticFindObject(n); if ok(c) then c:K2_DestroyActor() end end) end end
local fase, t0, q0, h, pior, ult, n = 0, os.clock(), KSL:GetFrameCount(), nil, 0, nil, 0
local function marca(nome)
    local dt, q = os.clock() - t0, KSL:GetFrameCount()
    p(string.format("%s: %.1f quadros/s em %.1f s, pior volta %.0f ms", nome, (q - q0) / dt, dt, pior * 1000)); t0, q0, pior = os.clock(), q, 0
end
h = _G.HS3_LOOP(50, function()
    local ag = os.clock(); if ult and ag - ult > pior then pior = ag - ult end; ult = ag
    local e, m = pcall(function()
        local dt = os.clock() - t0
        local pc = StaticFindObject(pcNome); if not ok(pc) then error("jogador sumiu") end
        if fase == 0 and dt > 8 then
            marca("antes")
            local a = cria(pc, "/Script/Engine.Pawn", { X = X, Y = Y, Z = -35000 }); isca = caminho(a)
            if not ok(a.RootComponent) then a:AddComponentByClass(StaticFindObject("/Script/Engine.SceneComponent"), false, TF({ X = X, Y = Y, Z = -35000 }), false) end
            a:K2_SetActorLocationAndRotation({ X = X, Y = Y, Z = -35000 }, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
            a:AddComponentByClass(StaticFindObject("/Script/Engine.WorldPartitionStreamingSourceComponent"), false, TF(Z0), false):EnableStreamingSource()
            fase = 1; t0, q0, pior = os.clock(), KSL:GetFrameCount(), 0
        elseif fase == 1 and dt > 6 then
            marca("carregando o terreno longe")
            local a = StaticFindObject(isca)
            a:AddComponentByClass(StaticFindObject("/Script/HS3AnimalsRuntime.HunterInterfaceComponent"), false, TF(Z0), false)
            local ac = cria(pc, "/Script/AIModule.AIController", { X = X, Y = Y, Z = -35000 }); ctl = caminho(ac); ac:Possess(a)
            fase = 2
        elseif fase == 2 and dt > 1 then
            StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary"):ToggleHunterUndetectable(StaticFindObject(isca)); fase = 3
        elseif fase == 3 and dt > 6 then
            marca("criando os bichos"); fase = 4
        elseif fase == 4 and dt > 10 then
            marca("terreno e bichos ligados")
            local vistos = {}
            for _, c in ipairs({ "WidgetComponent", "MaterialBillboardComponent", "BillboardComponent", "NiagaraComponent" }) do
                local l = FindAllOf(c) or {}
                for i = 1, #l do pcall(function()
                    if ok(l[i]) then local o = l[i]:GetOwner(); if ok(o) then local k = c .. " " .. o:GetFullName():match("^(%S+)"); vistos[k] = (vistos[k] or 0) + 1 end end
                end) end
            end
            for k, v in pairs(vistos) do p("  " .. k .. " " .. v) end
            pc:ClientAddTextureStreamingLoc({ X = X, Y = Y, Z = -35000 }, 20.0, false)
            local a = cria(pc, "/Script/Engine.SceneCapture2D", { X = X, Y = Y, Z = -34900 }); cam = caminho(a)
            local c = a.CaptureComponent2D
            c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true; c.CaptureSource = 2; c.FOVAngle = 60.0
            c.TextureTarget = K:CreateRenderTarget2D(pc, 1280, 720, 2, { R = 0, G = 0, B = 0, A = 1 }, false, false)
            fase = 5; t0, q0, pior = os.clock(), KSL:GetFrameCount(), 0; n = 0
        elseif fase == 5 then
            StaticFindObject(cam).CaptureComponent2D:CaptureScene(); n = n + 1
            if n >= 60 then marca("60 capturas 1280x720 (" .. n .. ")"); fase = 6 end
        elseif fase == 6 then
            local a = StaticFindObject(cam); local r0 = os.clock()
            K:ExportRenderTarget(a, a.CaptureComponent2D.TextureTarget, HS3.dir .. "dev", "cam_teste8.png")
            p(string.format("gravar PNG 8 bits: %.0f ms", (os.clock() - r0) * 1000)); r0 = os.clock()
            p("gravar JPG " .. tostring(pcall(function() K:ExportRenderTarget(a, a.CaptureComponent2D.TextureTarget, HS3.dir .. "dev", "cam_teste8.jpg") end)) .. string.format(" %.0f ms", (os.clock() - r0) * 1000))
            some(cam); some(ctl); some(isca); fase = 7; t0, q0, pior = os.clock(), KSL:GetFrameCount(), 0
        elseif fase == 7 and dt > 10 then
            marca("depois de apagar tudo"); p("bichos agora " .. #(FindAllOf("AnimalCharacter") or {})); _G.HS3_PARAR(h); p("fim")
        end
    end)
    if not e then p("ERRO " .. tostring(m)); some(cam); some(ctl); some(isca); _G.HS3_PARAR(h) end
end)
return "medindo"
```

## sonda_camera1.lua

O que está carregado (World Partition, bichos)

```lua
-- Câmera da reserva, sonda 1 (23/12): o que está carregado longe e uma foto parada a 40 m do jogador. A câmera é apagada no fim.
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "camera1.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local P = pc.Pawn:K2_GetActorLocation()
p(string.format("jogador %.0f %.0f %.0f", P.X, P.Y, P.Z))
local function conta(cls)
    local l = FindAllOf(cls) or {}; p(cls .. " " .. #l); return l
end
for _, c in ipairs({ "WorldPartition", "WorldPartitionSubsystem", "WorldPartitionStreamingSourceComponent", "LandscapeStreamingProxy", "Landscape",
    "WorldPartitionHLOD", "InstancedFoliageActor", "EcoSimManagerGenuine", "HunterInterfaceComponent", "EcoSimGameControlledComponent", "AnimalCharacter" }) do
    local e, m = pcall(function()
        local l = conta(c)
        if c == "LandscapeStreamingProxy" then
            local far, near = 0, 1e12
            for i = 1, math.min(#l, 400) do
                if ok(l[i]) then
                    local q = l[i]:K2_GetActorLocation(); local d = math.sqrt((q.X - P.X) ^ 2 + (q.Y - P.Y) ^ 2)
                    if d > far then far = d end; if d < near then near = d end
                end
            end
            p(string.format("  perto %.0f m, longe %.0f m", near / 100, far / 100))
        elseif #l <= 12 then
            for i = 1, #l do if ok(l[i]) then p("  " .. l[i]:GetFullName()) end end
        end
    end)
    if not e then p(c .. " ERRO " .. tostring(m)) end
end
local e, m = pcall(function()
    local s = StaticFindObject("/Script/EcoSimRuntime.Default__EcoSimSettings") or FindFirstOf("EcoSimSettings")
    p("EcoSimSettings " .. tostring(ok(s) and s:GetFullName()))
end)
return "medido"
```

## sonda_camera7c.lua

Põe o modelo 3D da câmera no tronco mais perto e fotografa

```lua
-- Câmera da reserva, sonda 7 (23/12): o modelo SM_WildlifeCamera do próprio jogo, presa num tronco perto do caçador e numa estaca. Mede e fotografa.
-- Some ao fechar o jogo (o jogo não guarda esses objetos).
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "camera7.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function caminho(o) return o:GetFullName():match("^%S+%s+(.+)$") end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local pcNome = caminho(pc)
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local KML = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
local COR = { R = 0, G = 0, B = 0, A = 0 }
local function TF(q, e) e = e or 1; return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = q, Scale3D = { X = e, Y = e, Z = e } } end
local function malha(c)
    local m; pcall(function() m = StaticFindObject(c) end)
    if not ok(m) then pcall(function() m = LoadAsset(c) end) end
    if not ok(m) then pcall(function() m = StaticFindObject(c) end) end
    return ok(m) and m or nil
end
local function cria(cls, pos)
    local a
    pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, StaticFindObject(cls), TF(pos), 1, nil, 0) end)
    if not ok(a) then error("nao criou") end
    return a
end
local function termina(a, pos) if not pcall(function() GS:FinishSpawningActor(a, TF(pos), 0) end) then GS:FinishSpawningActor(a, TF(pos)) end end
local function objeto(m, pos, rot)
    local a = cria("/Script/Engine.StaticMeshActor", pos); local c = a.StaticMeshComponent
    pcall(function() c:SetMobility(2) end); c:SetStaticMesh(m); termina(a, pos)
    a:K2_SetActorLocationAndRotation(pos, rot, false, {}, true)
    return a
end
local function traco(a, b)
    local h = {}
    if not KSL:LineTraceSingle(pc.Pawn, a, b, 0, false, {}, 0, h, true, COR, COR, 0) or not h.Location then return nil end
    local n = ""; pcall(function() local c = h.Component; pcall(function() if c.get then c = c:get() end end); if ok(c) then n = c:GetFullName() end end)
    return h, n
end
local function chao(x, y, topo)
    local z = topo
    for _ = 1, 30 do
        local h, n = traco({ X = x, Y = y, Z = z }, { X = x, Y = y, Z = z - 20000 }); if not h then return nil end
        if n:find("Landscape", 1, true) then return h.Location.Z end
        z = h.Location.Z - 30
    end
end
local mc = malha("/HS3Core/Props/WildlifeCamera/SM_WildlifeCamera.SM_WildlifeCamera")
if not mc then p("malha NAO carregou"); return "sem malha" end
local b = mc:GetBoundingBox()
p(string.format("caixa min %.1f %.1f %.1f max %.1f %.1f %.1f", b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z))
pcall(function() p("materiais " .. mc:GetMaterial(0):GetFullName()) end)
-- tronco mais perto: leque de traços a 1,3 m do chão
local NOMES = {}
local P = pc.Pawn:K2_GetActorLocation(); local melhor
for g = 0, 358, 2 do
    local r = math.rad(g)
    for d = 400, 5200, 1200 do
        local x, y = P.X + math.cos(r) * d, P.Y + math.sin(r) * d; local z = chao(x, y, P.Z + 3000)
        if z then
            local h, n = traco({ X = x, Y = y, Z = z + 130 }, { X = x + math.cos(r) * 1200, Y = y + math.sin(r) * 1200, Z = z + 130 })
            if h then NOMES[n:match("([^%.]+)$") or n] = (NOMES[n:match("([^%.]+)$") or n] or 0) + 1 end
            if h and not n:find("Landscape", 1, true) and traco({ X = x, Y = y, Z = z + 260 }, { X = x + math.cos(r) * 1200, Y = y + math.sin(r) * 1200, Z = z + 260 }) then
                local L = h.Location; local dd = math.sqrt((L.X - P.X) ^ 2 + (L.Y - P.Y) ^ 2)
                if not melhor or dd < melhor.d then melhor = { d = dd, L = { X = L.X, Y = L.Y, Z = L.Z }, r = r, n = n } end
            end
        end
    end
end
local kk = 0; for k, v in pairs(NOMES) do kk = kk + 1; if kk < 15 then p('  bateu em ' .. k .. ' ' .. v) end end
local fotos = {}
if melhor then
    p(string.format("tronco a %.0f cm: %s", melhor.d, melhor.n:match("([^%.]+)$")))
    local yaw = math.deg(melhor.r) + 180
    local zc = chao(melhor.L.X - math.cos(melhor.r) * 60, melhor.L.Y - math.sin(melhor.r) * 60, melhor.L.Z + 500) or (melhor.L.Z - 130)
    local pos = { X = melhor.L.X, Y = melhor.L.Y, Z = zc + 130 }
    local a = objeto(mc, pos, { Pitch = 0, Yaw = yaw - 90, Roll = 0 }); p("camera no tronco " .. caminho(a)); p(string.format("lugar %.0f %.0f %.0f yaw %.0f", pos.X, pos.Y, pos.Z, yaw))
    for i, v in ipairs({ { 90, 20, 35, "perto" }, { 90, 0, -40, "lado" }, { 350, 40, 25, "meio" }, { 120, 0, 180, "tras" } }) do
        local g = math.rad(yaw + v[3]); local q = { X = pos.X + math.cos(g) * v[1], Y = pos.Y + math.sin(g) * v[1], Z = pos.Z + v[2] }
        fotos[#fotos + 1] = { "mod_" .. v[4], q, { X = pos.X, Y = pos.Y, Z = pos.Z } }
    end
else p("nenhum tronco") end
local i, n, cam, h = 1, 0, nil, nil
h = _G.HS3_LOOP(100, function()
    local e, m = pcall(function()
        pc = StaticFindObject(pcNome); local v = fotos[i]
        if not v then pcall(function() StaticFindObject(cam):K2_DestroyActor() end); _G.HS3_PARAR(h); p("fim"); return end
        if not cam then
            local a = cria("/Script/Engine.SceneCapture2D", v[2]); termina(a, v[2]); cam = caminho(a); local c = a.CaptureComponent2D
            c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true; c.CaptureSource = 2; c.FOVAngle = 50.0
            pcall(function()       -- é noite no jogo: uma luz só para a foto
                local l = a:AddComponentByClass(StaticFindObject("/Script/Engine.PointLightComponent"), false, TF({ X = 0, Y = 0, Z = 0 }), false)
                l:SetMobility(2); l:SetAttenuationRadius(1500.0); l:SetIntensity(3000.0); l:SetCastShadows(false)
            end)
            c.TextureTarget = K:CreateRenderTarget2D(pc, 1280, 720, 10, { R = 0, G = 0, B = 0, A = 1 }, false, false)
        end
        local a = StaticFindObject(cam)
        if n == 0 then a:K2_SetActorLocationAndRotation(v[2], KML:FindLookAtRotation(v[2], v[3]), false, {}, true) end
        a.CaptureComponent2D:CaptureScene(); n = n + 1
        if n >= 14 then K:ExportRenderTarget(a, a.CaptureComponent2D.TextureTarget, HS3.dir .. "dev", "cam_" .. v[1] .. ".png"); local c = a.CaptureComponent2D; c.CaptureSource = 7; c:CaptureScene(); K:ExportRenderTarget(a, c.TextureTarget, HS3.dir .. "dev", "cam_" .. v[1] .. "_f7.png"); c.CaptureSource = 2; p("foto " .. v[1]); i = i + 1; n = 0 end
    end)
    if not e then p("ERRO " .. tostring(m)); pcall(function() StaticFindObject(cam):K2_DestroyActor() end); _G.HS3_PARAR(h) end
end)
return "montando"
```

## sonda_camera9.lua

Câmera em duas estacas no campo aberto, com luz de dia para as fotos

```lua
-- Câmera da reserva, sonda 9 (23/12): câmera presa em estacas do próprio jogo, em campo aberto. Uma fila de modelos, com fotos.
-- É noite no jogo: uma luz de "sol" existe só enquanto as fotos saem. Tudo some ao fechar o jogo; nada é gravado no save.
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "camera9.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function caminho(o) return o:GetFullName():match("^%S+%s+(.+)$") end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local pcNome = caminho(pc)
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local KML = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
local COR = { R = 0, G = 0, B = 0, A = 0 }
local function TF(q, e) e = e or 1; return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = q, Scale3D = { X = e, Y = e, Z = e } } end
local function malha(c)
    c = "/HS3Core/Props/" .. c .. "." .. c:match("([^/]+)$"); c = c:gsub("/Props/%.%./", "/")
    local m; pcall(function() m = StaticFindObject(c) end)
    if not ok(m) then pcall(function() m = LoadAsset(c) end) end
    if not ok(m) then pcall(function() m = StaticFindObject(c) end) end
    return ok(m) and m or nil
end
local function cria(cls, pos, e)
    local a
    pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, StaticFindObject(cls), TF(pos, e), 1, nil, 0) end)
    if not ok(a) then error("nao criou " .. cls) end
    return a
end
local function termina(a, pos, e) if not pcall(function() GS:FinishSpawningActor(a, TF(pos, e), 0) end) then GS:FinishSpawningActor(a, TF(pos, e)) end end
local function objeto(m, pos, yaw, e)
    local a = cria("/Script/Engine.StaticMeshActor", pos, e); local c = a.StaticMeshComponent
    pcall(function() c:SetMobility(2) end); c:SetStaticMesh(m); termina(a, pos, e)
    a:SetActorScale3D({ X = e, Y = e, Z = e })
    a:K2_SetActorLocationAndRotation(pos, { Pitch = 0, Yaw = yaw, Roll = 0 }, false, {}, true)
    return a
end
local function chao(x, y, topo)
    local z = topo
    for _ = 1, 30 do
        local h = {}
        if not KSL:LineTraceSingle(pc.Pawn, { X = x, Y = y, Z = z }, { X = x, Y = y, Z = z - 20000 }, 0, false, {}, 0, h, true, COR, COR, 0) or not h.Location then return nil end
        local n = ""; pcall(function() local c = h.Component; pcall(function() if c.get then c = c:get() end end); if ok(c) then n = c:GetFullName() end end)
        if n:find("Landscape", 1, true) then return h.Location.Z end
        z = h.Location.Z - 30
    end
end
for _, d in ipairs(FindAllOf("DirectionalLightComponent") or {}) do pcall(function()
    if ok(d) and d:GetFullName():find("PersistentLevel", 1, true) then p(string.format("luz %s forca %.3f", d:GetOwner():GetFullName():match("^(%S+)"), d.Intensity)) end end) end
for _, q in ipairs(FindAllOf("StaticMeshActor") or {}) do pcall(function()
    if ok(q) then
        local m = q.StaticMeshComponent.StaticMesh; local n = ok(m) and m:GetFullName() or ""
        local L, J = q:K2_GetActorLocation(), pc.Pawn:K2_GetActorLocation()
        if (L.X - J.X) ^ 2 + (L.Y - J.Y) ^ 2 < 4e6 and (n:find("WildlifeCamera", 1, true) or n:find("Pole", 1, true) or n:find("FencePost", 1, true)) then q:K2_DestroyActor() end
    end end) end
local mc = malha("WildlifeCamera/SM_WildlifeCamera"); if not mc then p("sem camera"); return "sem camera" end
local P, yaw = pc.Pawn:K2_GetActorLocation(), pc.Pawn:K2_GetActorRotation().Yaw + 35       -- lado do campo aberto
local r = math.rad(yaw); local fx, fy, lx, ly = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
local frente = yaw + 180                                   -- a câmera olha para o caçador
local ESC, ALT, TOPO = 0.5, 110, 145                       -- escala da câmera, altura da câmera e topo da estaca (cm)
local fotos, n = {}, 0
for i, cfg in ipairs({ { "Barn/SM_Barn_FencePost_a", 1, 1 }, { "../Structures/Fence/SM_BarnFence_Pole_a", 0.5, 1.45 } }) do
    local nome = cfg[1]
    local e, m = pcall(function()
        local s = malha(nome); if not s then p(nome .. " NAO carregou"); return end
        local b = s:GetBoundingBox(); local dx = (b.Max.X - b.Min.X) * cfg[2]
        local x, y = P.X + fx * 700 + lx * (i - 1.5) * 420, P.Y + fy * 700 + ly * (i - 1.5) * 420
        local z = chao(x, y, P.Z + 3000); if not z then p("  sem chao"); return end
        local g = math.rad(frente); local cx, cy = (b.Min.X + b.Max.X) / 2 * cfg[2], (b.Min.Y + b.Max.Y) / 2 * cfg[2]
        local ox, oy = cx * math.cos(g) - cy * math.sin(g), cx * math.sin(g) + cy * math.cos(g)
        local q = objeto(s, { X = x - ox, Y = y - oy, Z = z + TOPO - b.Max.Z * cfg[3] }, frente, 1)
        q:SetActorScale3D({ X = cfg[2], Y = cfg[2], Z = cfg[3] })
        local meio = dx / 2 + 2.2 * ESC - 0.5
        local cp = { X = x + math.cos(g) * meio, Y = y + math.sin(g) * meio, Z = z + ALT }
        objeto(mc, cp, frente - 90, ESC); n = n + 1
        local g1, g2 = math.rad(frente + 30), math.rad(frente - 22)
        fotos[#fotos + 1] = { "dia" .. i .. "_perto", { X = cp.X + math.cos(g1) * 95, Y = cp.Y + math.sin(g1) * 95, Z = cp.Z + 22 }, { X = cp.X, Y = cp.Y, Z = cp.Z - 6 } }
        fotos[#fotos + 1] = { "dia" .. i .. "_olho", { X = cp.X + math.cos(g2) * 300, Y = cp.Y + math.sin(g2) * 300, Z = z + 168 }, { X = cp.X, Y = cp.Y, Z = z + 75 } }
        fotos[#fotos + 1] = { "dia" .. i .. "_vista", { X = cp.X + math.cos(g) * 12, Y = cp.Y + math.sin(g) * 12, Z = cp.Z + 2 }, { X = cp.X + math.cos(g) * 800, Y = cp.Y + math.sin(g) * 800, Z = cp.Z - 40 } }
    end)
    if not e then p("ERRO " .. nome .. " " .. tostring(m)) end
end
local cen = { X = P.X + fx * 700, Y = P.Y + fy * 700, Z = P.Z }
table.insert(fotos, 1, { "dia_fila", { X = P.X + fx * 80, Y = P.Y + fy * 80, Z = P.Z + 95 }, { X = cen.X, Y = cen.Y, Z = (chao(cen.X, cen.Y, P.Z + 3000) or P.Z) + 40 } })
p(n .. " estacas")
local i, v, cam, sol, h, forcas = 1, 0, nil, nil, nil, { 80000, 30000, 80000 }
local fi, extras = 1, {}
h = _G.HS3_LOOP(100, function()
    local e, m = pcall(function()
        pc = StaticFindObject(pcNome); local f = fotos[i]
        if not f then
            for _, q in ipairs({ cam, sol }) do pcall(function() StaticFindObject(q):K2_DestroyActor() end) end
            for _, q in ipairs(extras) do pcall(function() StaticFindObject(q):K2_DestroyActor() end) end; _G.HS3_PARAR(h); p("fim"); return
        end
        if not cam then
            local a = cria("/Script/Engine.SceneCapture2D", f[2]); termina(a, f[2]); cam = caminho(a); local c = a.CaptureComponent2D
            c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true; c.CaptureSource = 2; c.FOVAngle = 55.0
            c.TextureTarget = K:CreateRenderTarget2D(pc, 1280, 720, 10, { R = 0, G = 0, B = 0, A = 1 }, false, false)
            local s = cria("/Script/Engine.DirectionalLight", f[2]); termina(s, f[2]); sol = caminho(s)
            s:K2_SetActorLocationAndRotation(f[2], { Pitch = -60, Yaw = yaw - 25, Roll = 0 }, false, {}, true)
            local l = s:GetComponentByClass(StaticFindObject("/Script/Engine.DirectionalLightComponent")); l:SetMobility(2); l:SetIntensity(forcas[1] + 0.0)
            for _, k in ipairs({ { -35, 170 }, { -80, 60 } }) do       -- claridade do céu: duas luzes fracas sem sombra
                local q = cria("/Script/Engine.DirectionalLight", f[2]); termina(q, f[2]); extras[#extras + 1] = caminho(q)
                q:K2_SetActorLocationAndRotation(f[2], { Pitch = k[1], Yaw = yaw + k[2], Roll = 0 }, false, {}, true)
                local w = q:GetComponentByClass(StaticFindObject("/Script/Engine.DirectionalLightComponent")); w:SetMobility(2); w:SetCastShadows(false); w:SetIntensity(9000.0)
            end
        end
        local a = StaticFindObject(cam); local c = a.CaptureComponent2D
        if v == 0 then a:K2_SetActorLocationAndRotation(f[2], KML:FindLookAtRotation(f[2], f[3]), false, {}, true) end
        c:CaptureScene(); v = v + 1
        if v >= 14 then
            if i == 1 then       -- primeira foto: experimenta três forças de luz
                K:ExportRenderTarget(a, c.TextureTarget, HS3.dir .. "dev", "cam_" .. f[1] .. "_luz" .. fi .. ".png"); fi = fi + 1
                if forcas[fi] then
                    StaticFindObject(sol):GetComponentByClass(StaticFindObject("/Script/Engine.DirectionalLightComponent")):SetIntensity(forcas[fi] + 0.0); v = 1; return
                end
            else K:ExportRenderTarget(a, c.TextureTarget, HS3.dir .. "dev", "cam_" .. f[1] .. ".png") end
            c.CaptureSource = 7; c:CaptureScene(); K:ExportRenderTarget(a, c.TextureTarget, HS3.dir .. "dev", "cam_" .. f[1] .. "_f7.png"); c.CaptureSource = 2
            i = i + 1; v = 0
        end
    end)
    if not e then p("ERRO " .. tostring(m)); for _, q in ipairs(extras) do pcall(function() StaticFindObject(q):K2_DestroyActor() end) end; for _, q in ipairs({ cam, sol }) do pcall(function() StaticFindObject(q):K2_DestroyActor() end) end; _G.HS3_PARAR(h) end
end)
return "montando estacas"
```

## sonda_camera12.lua

Mede o chão de cada barraca de longe e confere o tronco da câmera

```lua
-- Câmera da reserva, sonda 12 (23/12): (a) o tronco e o chão da câmera de teste da manhã estão no mesmo lugar depois de fechar e abrir o jogo?
-- (b) altura de cada barraca 3D contra o terreno carregado de verdade no lugar dela (centro e quatro cantos). Só lê; o Pawn vazio some no fim.
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "camera12.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function caminho(o) return o:GetFullName():match("^%S+%s+(.+)$") end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local pcNome = caminho(pc)
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local COR = { R = 0, G = 0, B = 0, A = 0 }
local function TF(q) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = q, Scale3D = { X = 1, Y = 1, Z = 1 } } end
local function traco(a, b)
    local h = {}
    if not KSL:LineTraceSingle(pc.Pawn, a, b, 0, false, {}, 0, h, true, COR, COR, 0) or not h.Location then return nil end
    local n = ""; pcall(function() local c = h.Component; pcall(function() if c.get then c = c:get() end end); if ok(c) then n = c:GetFullName() end end)
    return h.Location, n
end
local function chao(x, y, topo)      -- terreno, e o primeiro objeto que o traço achou antes dele
    local z, antes = topo, nil
    for _ = 1, 40 do
        local L, n = traco({ X = x, Y = y, Z = z }, { X = x, Y = y, Z = z - 60000 }); if not L then return nil, antes end
        if n:find("Landscape", 1, true) then return L.Z, antes end
        if not n:find("StaticMeshActor", 1, true) then antes = antes or string.format("%s a %.0f", n:match("([^%.]+)$") or "?", L.Z) end
        z = L.Z - 20
    end
end
-- (a) câmera da manhã: tronco em -30343 -454404, câmera em -10108 (130 cm do chão), virada para yaw 508
do
    local r = math.rad(508); local x, y = -30343 + math.cos(r) * 60, -454404 + math.sin(r) * 60
    local z = chao(x, y, -9000); p("chao na frente do tronco: " .. string.format("%.1f (de manha -10238)", z or 0))
    local L, n = traco({ X = -30343 + math.cos(r) * 200, Y = -454404 + math.sin(r) * 200, Z = -10108 }, { X = -30343 - math.cos(r) * 100, Y = -454404 - math.sin(r) * 100, Z = -10108 })
    if L then p(string.format("tronco: %.1f %.1f a %.1f cm de onde estava (%s)", L.X, L.Y, math.sqrt((L.X + 30343) ^ 2 + (L.Y + 454404) ^ 2), n:match("([^%.]+)$"))) else p("tronco NAO achado") end
end
local B = {}
do local f = io.open(HS3.dir .. "barracas_jogo.txt", "rb"); f:read("*l")
    for l in f:lines() do local id, x, y, z, nome = l:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([^\t]*)"); if id then B[#B + 1] = { id = id, x = tonumber(x), y = tonumber(y), z = tonumber(z), nome = nome } end end
    f:close() end
local atores = {}
for _, q in ipairs(FindAllOf("StaticMeshActor") or {}) do pcall(function()
    if ok(q) then local m = q.StaticMeshComponent.StaticMesh
        if ok(m) and m:GetFullName():find("SM_CanvasWallTent_a", 1, true) then local L, R = q:K2_GetActorLocation(), q:K2_GetActorRotation(); atores[#atores + 1] = { x = L.X, y = L.Y, z = L.Z, yaw = R.Yaw, n = caminho(q) } end end end) end
p(#B .. " barracas na lista, " .. #atores .. " tendas no jogo")
local nome, i, t0, h = nil, 1, os.clock(), nil
local function isca(b)
    local pos, a = { X = b.x, Y = b.y, Z = b.z }, nil
    pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, StaticFindObject("/Script/Engine.Pawn"), TF(pos), 1, nil, 0) end)
    if not ok(a) then error("sem pawn") end
    if not pcall(function() GS:FinishSpawningActor(a, TF(pos), 0) end) then GS:FinishSpawningActor(a, TF(pos)) end
    if not ok(a.RootComponent) then a:AddComponentByClass(StaticFindObject("/Script/Engine.SceneComponent"), false, TF(pos), false) end
    a:K2_SetActorLocationAndRotation(pos, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
    a:AddComponentByClass(StaticFindObject("/Script/Engine.WorldPartitionStreamingSourceComponent"), false, TF({ X = 0, Y = 0, Z = 0 }), false):EnableStreamingSource()
    return caminho(a)
end
h = _G.HS3_LOOP(250, function()
    local e, m = pcall(function()
        pc = StaticFindObject(pcNome)
        local b = B[i]
        if not b then _G.HS3_PARAR(h); p("fim"); return end
        if not nome then nome = isca(b); t0 = os.clock(); return end
        local dt = os.clock() - t0
        if dt < 3 then return end
        local t, tc
        for _, q in ipairs(atores) do if math.abs(q.x - b.x) < 60 and math.abs(q.y - b.y) < 60 then t = q end end
        if t then tc = StaticFindObject(t.n).StaticMeshComponent; tc:SetCollisionEnabled(0) end
        local z, antes = chao(b.x, b.y, b.z + 3000)
        if not z and dt < 20 then if tc then tc:SetCollisionEnabled(3) end; return end
        if t and z then
            local r, c = math.rad(t.yaw), {}
            for _, k in ipairs({ { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } }) do
                local dx, dy = 255 * k[1], 325 * k[2]; local zc = chao(b.x + dx * math.cos(r) - dy * math.sin(r), b.y + dx * math.sin(r) + dy * math.cos(r), b.z + 3000)
                c[#c + 1] = zc and string.format("%+.0f", t.z - zc) or "?"
            end
            p(string.format("%s %s tenda %.0f chao %.0f centro %+.0f cantos %s (%.0f s)%s", b.id, b.nome, t.z, z, t.z - z, table.concat(c, " "), dt, antes and (" | em cima: " .. antes) or ""))
        else p(b.id .. " " .. b.nome .. " sem " .. (t and "chao" or "tenda")) end
        if tc then tc:SetCollisionEnabled(3) end
        StaticFindObject(nome):K2_DestroyActor(); nome = nil; i = i + 1
    end)
    if not e then p("ERRO " .. tostring(m)); pcall(function() StaticFindObject(nome):K2_DestroyActor() end); _G.HS3_PARAR(h) end
end)
return "medindo barracas"
```
