-- 30/12 12h23: guia o coiote ID ate o comedouro so com AddMovementInput, no trote (MaxWalkSpeed escrito a cada quadro). Fotos ao lado dele.
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local ID, TROTE = 550163, 220.0
local P = { X = 65851.2, Y = -172591.1 }
local KRL = "/Script/Engine.Default__KismetRenderingLibrary"
local t0, feito, n, nome, ult, cam, luz, fotos = os.clock(), false, 0, nil, nil, nil, nil, 0
local function w(s) local f = io.open(DIR .. "dev\\guiar2.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do pcall(function() if a.EcoSimCreatureId == ID then nome = LG.caminho(a) end end) end
w("=== inicio " .. tostring(nome))
if not nome then return end
local function fim(por) feito = true; LG.apagar(cam); LG.apagar(luz); w("=== fim: " .. por) end
local function foto(l, dx, dy)          -- de lado, a 2,6 m, com um holofote
    local lado = { X = l.X - dy * 260, Y = l.Y + dx * 260, Z = l.Z + 40 }
    local at = LG.ator(cam)
    if not at then
        at = LG.criar(LG.jogador(), "/Script/Engine.SceneCapture2D", lado); cam = LG.caminho(at)
        local c = at.CaptureComponent2D
        c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true; c.FOVAngle = 60.0; c.CaptureSource = 2
        c.TextureTarget = StaticFindObject(KRL):CreateRenderTarget2D(at, 640, 400, 3, { R = 0, G = 0, B = 0, A = 1 }, false, false)
        local a = LG.criar(LG.jogador(), "/Script/Engine.StaticMeshActor", lado, function(q) pcall(function() q.StaticMeshComponent:SetMobility(2) end) end)
        luz = LG.caminho(a)
        local p = a:AddComponentByClass(StaticFindObject("/Script/Engine.PointLightComponent"), false, LG.tf({ X = 0, Y = 0, Z = 0 }), false)
        p:SetMobility(2); p:SetIntensityUnits(1); p:SetAttenuationRadius(1500.0); p:SetIntensity(250000.0)
    end
    local yaw = math.deg(math.atan(l.Y - lado.Y, l.X - lado.X))
    at:K2_SetActorLocationAndRotation(lado, { Pitch = -8, Yaw = yaw, Roll = 0 }, false, {}, true)
    LG.ator(luz):K2_SetActorLocationAndRotation({ X = lado.X, Y = lado.Y, Z = lado.Z + 150 }, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
    at.CaptureComponent2D:CaptureScene()
    return at
end
LoopInGameThreadWithDelay(16, function()
    if feito then return end
    n = n + 1
    local a = LG.ator(nome)
    if not a then return fim("saiu do mundo") end
    local okT, eT = pcall(function()
        local l, b, mv = a:K2_GetActorLocation(), a.AnimalBehaviourComp, a.CharacterMovement
        local d = LG.distancia(l, P.X, P.Y)
        if d < 1300 then return fim("chegou a " .. math.floor(d / 100) .. " m em " .. math.floor(os.clock() - t0) .. " s") end
        if os.clock() - t0 > 300 then return fim("tempo") end
        if b.bIsDead then return fim("morreu") end
        local dx, dy = (P.X - l.X) / d, (P.Y - l.Y) / d
        mv.MaxWalkSpeed = TROTE
        a:AddMovementInput({ X = dx, Y = dy, Z = 0 }, 1.0, true)
        local s = os.clock() - t0
        if s > 8 and fotos < 64 then                       -- 8 poses seguidas; exporta uma sim, sete nao, para a luz assentar
            fotos = fotos + 1
            local at = foto(l, dx, dy)
            if fotos % 8 == 0 then StaticFindObject(KRL):ExportRenderTarget(at, at.CaptureComponent2D.TextureTarget, DIR .. "dev", "guia_" .. (fotos // 8) .. ".png") end
            if fotos == 64 then LG.apagar(cam); LG.apagar(luz); cam, luz = nil, nil end
        end
        if n % 60 ~= 1 then return end
        local v = a:GetVelocity()
        local passo = ult and math.sqrt((l.X - ult.X) ^ 2 + (l.Y - ult.Y) ^ 2) / 100 or 0
        ult = { X = l.X, Y = l.Y }
        w(string.format("falta %.1f m, andou %.2f m, vel %.0f, est %s, sim %s, max %.0f, alerta %s", d / 100, passo, math.sqrt(v.X ^ 2 + v.Y ^ 2), tostring(b.BehaviourStateValue), tostring(b.AnimalState), mv.MaxWalkSpeed, tostring(b.bIsAlerted)))
    end)
    if not okT then w("erro " .. tostring(eT)); fim("erro") end
end)
