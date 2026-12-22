-- Foto do caçador de frente e de costas com a câmera de captura do jogo (cor pura e com luz). Só leitura; a câmera é apagada.
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local pc = FindFirstOf("HS3PlayerController"); if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local P, Q = pc.Pawn:K2_GetActorLocation(), pc.Pawn:K2_GetActorRotation()
local tf = { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = P.X, Y = P.Y, Z = P.Z + 300 }, Scale3D = { X = 1, Y = 1, Z = 1 } }
local cls, a = StaticFindObject("/Script/Engine.SceneCapture2D"), nil
local o1 = pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, tf, 1, nil, 0) end)
if not o1 or not ok(a) then pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, tf, 1, nil) end) end
if not ok(a) then return "sem camera" end
local o2 = pcall(function() GS:FinishSpawningActor(a, tf, 0) end); if not o2 then pcall(function() GS:FinishSpawningActor(a, tf) end) end
local c = a.CaptureComponent2D
c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.FOVAngle = 40.0; c.CaptureSource = 7
c.PrimitiveRenderMode = 2; c:ShowOnlyActorComponents(pc.Pawn, true)
c.TextureTarget = K:CreateRenderTarget2D(pc, 1000, 1400, 2, { R = 0, G = 0, B = 0, A = 1 }, false, false)
local r = {}
for i, d in ipairs({ 0, 180 }) do
    local y = Q.Yaw + d; local g = math.rad(y)
    local e, m = pcall(function()
        a:K2_SetActorLocationAndRotation({ X = P.X + math.cos(g) * 330, Y = P.Y + math.sin(g) * 330, Z = P.Z }, { Pitch = 0, Yaw = y + 180, Roll = 0 }, false, {}, true)
        c:CaptureScene(); K:ExportRenderTarget(pc, c.TextureTarget, HS3.dir .. "dev", "foto_cacador_" .. i .. ".png")
    end)
    r[#r + 1] = tostring(e) .. tostring(m or "")
end
a:K2_DestroyActor()
return table.concat(r, " ")
