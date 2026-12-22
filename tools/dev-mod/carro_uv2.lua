-- Mede onde cada ponto da pintura cai no carro (22/12): câmera de captura do próprio jogo, reta (sem perspectiva), só com o
-- carro, fotografando a cor pura (sem luz) com 8 imagens codificadas em 5 vistas. Tudo na memória; a câmera é apagada no fim.
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "carro_uv2.txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function cam(o) return o:GetFullName():match("^%S+%s+(.+)$") end
local pc = FindFirstOf("HS3PlayerController")
local car
for _, c in ipairs(FindAllOf("BP_Ford150_C") or {}) do if ok(c) and not c:GetFName():ToString():find("Default__", 1, true) then car = c end end
if not ok(car) or not ok(pc) then return "sem carro" end
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local cls = StaticFindObject("/Script/Engine.SceneCapture2D")
local L, R = car:K2_GetActorLocation(), car:K2_GetActorRotation()
p(string.format("carro %.1f %.1f %.1f  pitch %.2f yaw %.2f roll %.2f", L.X, L.Y, L.Z, R.Pitch, R.Yaw, R.Roll))
local tf = { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = L.X, Y = L.Y, Z = L.Z + 1500 }, Scale3D = { X = 1, Y = 1, Z = 1 } }
local a
local o1 = pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, tf, 1, nil, 0) end)
if not o1 or not ok(a) then pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, tf, 1, nil) end) end
if not ok(a) then return "sem camera" end
local o2 = pcall(function() GS:FinishSpawningActor(a, tf, 0) end)
if not o2 then pcall(function() GS:FinishSpawningActor(a, tf) end) end
local cc = a.CaptureComponent2D
cc.ProjectionType = 1
cc.OrthoWidth = 680.0
cc.CaptureSource = 7
cc.bCaptureEveryFrame = false
cc.bCaptureOnMovement = false
cc.PrimitiveRenderMode = 2
cc:ShowOnlyActorComponents(car, true)
cc.TextureTarget = K:CreateRenderTarget2D(pc, 1600, 1000, 2, { R = 0, G = 0, B = 0, A = 1 }, false, false)
local camera, carro = cam(a), cam(car)

cc.ProjectionType = 0
cc.FOVAngle = 34.0
_G.HS3_RT8 = nil
local passo, h = 0, nil
-- passos 0..7: imagens codificadas (cor pura); 8..10: luz do jogo com lataria/roda preta e branca (para compor as miniaturas)
local LUZ = { { 0, 0 }, { 1, 0 }, { 0, 1 } }
h = _G.HS3_LOOP(1200, function()
    passo = passo + 1
    local i = math.floor((passo - 1) / 2)
    if i > 10 then
        pcall(function() StaticFindObject(camera):K2_DestroyActor() end)
        _G.HS3_PARAR(h); p("fim"); return
    end
    local e1, e = pcall(function()
        local c, s = StaticFindObject(carro), StaticFindObject(camera)
        if not ok(c) or not ok(s) then error("sumiu") end
        local jog = FindFirstOf("HS3PlayerController")
        local function por(comp, slot, arq)
            local t = K:ImportFileAsTexture2D(jog, DIR .. arq)
            if not ok(t) then error("imagem " .. arq) end
            comp:GetMaterial(slot):SetTextureParameterValue(FName("BC"), t)
        end
        if passo % 2 == 1 then
            if i <= 7 then por(c.VehicleBody, 0, string.format("uv_%02d.png", i))
            else
                local z = LUZ[i - 7]
                por(c.VehicleBody, 0, "uv_0" .. z[1] .. ".png")
                for _, w in ipairs({ "Wheel_BL", "Wheel_FL", "Wheel_FR", "Wheel_BR" }) do por(c[w], 1, "uv_0" .. z[2] .. ".png") end
                if i == 8 then
                    s.CaptureComponent2D.CaptureSource = 0
                    s.CaptureComponent2D.TextureTarget = K:CreateRenderTarget2D(jog, 1600, 1000, 6, { R = 0, G = 0, B = 0, A = 1 }, false, false)
                end
            end
            return
        end
        local P, Q = c:K2_GetActorLocation(), c:K2_GetActorRotation()
        local r = math.rad(Q.Yaw - 38)
        local F = { X = math.cos(math.rad(Q.Yaw)), Y = math.sin(math.rad(Q.Yaw)) }
        local alvo = { X = P.X + F.X * 10, Y = P.Y + F.Y * 10, Z = P.Z + 78 }
        local pos = { X = alvo.X + math.cos(r) * 1030, Y = alvo.Y + math.sin(r) * 1030, Z = P.Z + 300 }
        local pitch = -math.deg(math.atan(pos.Z - alvo.Z, 1030))
        s:K2_SetActorLocationAndRotation(pos, { Pitch = pitch, Yaw = Q.Yaw - 38 + 180, Roll = 0 }, false, {}, true)
        s.CaptureComponent2D:CaptureScene()
        K:ExportRenderTarget(s, s.CaptureComponent2D.TextureTarget, HS3.dir .. "dev", string.format("uvc_tq_%02d%s", i, i > 7 and ".exr" or ".png"))
    end)
    p("passo " .. passo .. " " .. tostring(e1) .. " " .. tostring(e or ""))
    if not e1 then pcall(function() StaticFindObject(camera):K2_DestroyActor() end); _G.HS3_PARAR(h) end
end)
return "medindo 2"
