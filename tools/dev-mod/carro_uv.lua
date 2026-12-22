-- Mede onde cada ponto da pintura cai no carro (22/12): câmera de captura do próprio jogo, reta (sem perspectiva), só com o
-- carro, fotografando a cor pura (sem luz) com 8 imagens codificadas em 5 vistas. Tudo na memória; a câmera é apagada no fim.
local DIR = HS3.dir .. "dev\\"
local ARQ = DIR .. "carro_uv.txt"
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
cc.TextureTarget = K:CreateRenderTarget2D(pc, 2048, 2048, 2, { R = 0, G = 0, B = 0, A = 1 }, false, false)
local camera, carro = cam(a), cam(car)
local VISTAS = { { "esq", -90, 0 }, { "dir", 90, 0 }, { "frente", 0, 0 }, { "tras", 180, 0 }, { "cima", 0, -90 } }
local passo, h = 0, nil
h = _G.HS3_LOOP(1200, function()
    passo = passo + 1
    local i = math.floor((passo - 1) / 2)
    if i > 8 then
        pcall(function() StaticFindObject(camera):K2_DestroyActor() end)
        _G.HS3_PARAR(h); p("fim"); return
    end
    local e1, e = pcall(function()
        local c, s = StaticFindObject(carro), StaticFindObject(camera)
        if not ok(c) or not ok(s) then error("sumiu") end
        local mid = c.VehicleBody:GetMaterial(0)
        if passo % 2 == 1 then
            if i <= 7 then
                local t = K:ImportFileAsTexture2D(FindFirstOf("HS3PlayerController"), DIR .. string.format("uv_%02d.png", i))
                if not ok(t) then error("imagem") end
                mid:SetTextureParameterValue(FName("BC"), t)
            else
                s.CaptureComponent2D.CaptureSource = 2       -- a última rodada é a foto com luz, para a prévia do app
                local t = K:ImportFileAsTexture2D(FindFirstOf("HS3PlayerController"), DIR .. "uv_01.png")
                mid:SetTextureParameterValue(FName("BC"), t)
            end
            return
        end
        local P, Q = c:K2_GetActorLocation(), c:K2_GetActorRotation()
        for _, v in ipairs(VISTAS) do
            local yaw = Q.Yaw + v[2]
            local pos, rot
            if v[3] == 0 then
                local r = math.rad(yaw)
                pos = { X = P.X + math.cos(r) * 900, Y = P.Y + math.sin(r) * 900, Z = P.Z + 100 }
                rot = { Pitch = 0, Yaw = yaw + 180, Roll = 0 }
            else
                pos = { X = P.X, Y = P.Y, Z = P.Z + 1000 }
                rot = { Pitch = -90, Yaw = Q.Yaw, Roll = 0 }
            end
            s:K2_SetActorLocationAndRotation(pos, rot, false, {}, true)
            s.CaptureComponent2D:CaptureScene()
            K:ExportRenderTarget(s, s.CaptureComponent2D.TextureTarget, HS3.dir .. "dev", string.format("uvc_%s_%02d.png", v[1], i))
        end
    end)
    p("passo " .. passo .. " " .. tostring(e1) .. " " .. tostring(e or ""))
    if not e1 and passo > 2 then pcall(function() StaticFindObject(camera):K2_DestroyActor() end); _G.HS3_PARAR(h) end
end)
return "medindo"
