-- 30/12 19h17: foto do comedouro a partir dos olhos do cacador (zoom de binoculo) e a 120 m, 60 m; o que tapa a visao. Nao mexe no cacador
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local KRL = "/Script/Engine.Default__KismetRenderingLibrary"
local function w(s) local f = io.open(DIR .. "dev\\longe2.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local pc, pawn = LG.jogador(); local eu = pawn:K2_GetActorLocation()
local B = { X = -244123.0, Y = 409468.8 }
B.Z = LG.terreno(pawn, B.X, B.Y, -15000, -20000) or -16877
local function chao(x, y) return LG.terreno(pawn, x, y, eu.Z + 3000, eu.Z - 6000) end
local L0 = LG.distancia(eu, B.X, B.Y)
w(string.format("=== a %.0f m; eu z %.0f; chao do comedouro %.0f", L0 / 100, eu.Z, B.Z))
local olho = { X = eu.X, Y = eu.Y, Z = eu.Z + 70 }
for _, h in ipairs({ 30, 80, 140, 160 }) do
    local p, nome = LG.traco(pawn, olho, { X = B.X, Y = B.Y, Z = B.Z + h })
    w(string.format("  mirando %d cm acima do chao: %s", h, p and string.format("tapado a %.0f m por %s", LG.distancia(p, eu.X, eu.Y) / 100, tostring(nome):sub(1, 90)) or "livre"))
end
local perfil = {}
for i = 0, 20 do local t = i / 20; local x, y = eu.X + (B.X - eu.X) * t, eu.Y + (B.Y - eu.Y) * t; local z = chao(x, y); local reta = olho.Z + (B.Z + 100 - olho.Z) * t; perfil[#perfil + 1] = z and string.format("%.0f", (reta - z) / 100 * 10) or "?" end
w("  folga da linha de visao sobre o chao (dm): " .. table.concat(perfil, " "))
local V = { { n = "olho_z6", t = 0, fov = 6 }, { n = "olho_z2", t = 0, fov = 2.0 }, { n = "a120", t = 1 - 12000 / L0, fov = 6 }, { n = "a60", t = 1 - 6000 / L0, fov = 10 } }
local cam, i, q, feito = nil, 1, 0, false
LoopInGameThreadWithDelay(33, function()
    if feito then return end
    local ok, er = pcall(function()
        local v = V[i]
        if not v then feito = true; LG.apagar(cam); w("fim"); return end
        q = q + 1
        local at = cam and LG.ator(cam)
        if q == 1 then
            local pos = { X = eu.X + (B.X - eu.X) * v.t, Y = eu.Y + (B.Y - eu.Y) * v.t }
            pos.Z = v.t == 0 and olho.Z or (chao(pos.X, pos.Y) or B.Z) + 165
            if not at then
                at = LG.criar(LG.jogador(), "/Script/Engine.SceneCapture2D", pos); cam = LG.caminho(at)
                local c = at.CaptureComponent2D
                c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true; c.CaptureSource = 2
                c.TextureTarget = StaticFindObject(KRL):CreateRenderTarget2D(at, 960, 600, 3, { R = 0, G = 0, B = 0, A = 1 }, false, false)
            end
            at.CaptureComponent2D.FOVAngle = v.fov + 0.0
            local h = LG.distancia(pos, B.X, B.Y)
            at:K2_SetActorLocationAndRotation(pos, { Pitch = math.deg(math.atan(B.Z + 90 - pos.Z, h)), Yaw = math.deg(math.atan(B.Y - pos.Y, B.X - pos.X)), Roll = 0 }, false, {}, true)
        end
        at.CaptureComponent2D:CaptureScene()
        if q >= 25 then
            StaticFindObject(KRL):ExportRenderTarget(at, at.CaptureComponent2D.TextureTarget, DIR .. "dev", "longe_" .. v.n .. ".png")
            w("foto " .. v.n); i, q = i + 1, 0
        end
    end)
    if not ok then feito = true; w("erro " .. tostring(er)); LG.apagar(cam) end
end)
