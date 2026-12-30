-- 30/12 19h27: comedouro.lua novo montando a ~400 m do cacador, com a estaca e a fita; fotos; desmonta tudo no fim. Nao atrai ninguem
local RAIZ = HS3.dir
local D2 = RAIZ .. "dev\\c\\"
local LG = assert(loadfile(RAIZ .. "Scripts\\lugar.lua"))()
local KRL = "/Script/Engine.Default__KismetRenderingLibrary"
local function w(s) local f = io.open(RAIZ .. "dev\\longe5.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local function grava(n, s) local f = io.open(D2 .. n, "wb"); f:write(s); f:close() end
local pc, pawn = LG.jogador(); local eu = pawn:K2_GetActorLocation()
local M = assert(loadfile(D2 .. "Scripts\\comedouro.lua"))()
local NADA = function() end
local CD = { usar = NADA, passo = NADA, quadro = NADA, escolher = NADA }
local GR = { usar = NADA, limpar = NADA, dar = NADA, sinal = NADA }
local NV, modelos = "teste", { "felino" }
local ctx = { DIR = D2, nivel = NV, LG = LG, CD = CD, GR = GR, log = function(t) w("  " .. t) end }
local dir, mi, t0, feito, seg, fase, b, cam, luzes, ultimoLog, q, foto, carrega = 0, 1, 0, false, 0, "por", nil, nil, nil, "", 0, 1, nil
ctx.log = function(t) ultimoLog = t; w("  " .. t) end
local FOTOS = { { "perto", 700, 70 }, { "zoom", 700, 22 } }
local function por()
    dir = dir + 1
    local r = math.rad(45 * dir)
    b = { x = 43645.8 + 40000 * math.cos(r), y = 404769.7 + 40000 * math.sin(r) }; w(string.format("a %.0f m do cacador", LG.distancia(eu, b.x, b.y) / 100))
    b.z = LG.terreno(pawn, b.x, b.y, eu.Z + 20000, eu.Z - 40000) or eu.Z
    grava("comedouro.txt", "1 fita")
    grava("comedouros_jogo.txt", string.format("#versao %d %s\nteste%d\t%.1f\t%.1f\t%.1f\t%.1f\t100\t%s\n", dir * 10 + mi, NV, dir * 10 + mi, b.x, b.y, b.z, 0.0, modelos[mi]))
    w(string.format("%s: direcao %d, a 400 m, altura de longe %.0f", modelos[mi], dir * 45, b.z)); t0, ultimoLog = os.clock(), ""
end
local function acabar() grava("comedouros_jogo.txt", "#versao 0 " .. NV .. "\n"); pcall(M.sincronizar, ctx); if cam then LG.apagar(cam); cam = nil end; if carrega then LG.apagar(carrega); carrega = nil end end
por()
local n0 = nil
LoopInGameThreadWithDelay(33, function()
    if feito then return end
    local ok, er = pcall(function()
        if not LG.jogador() then feito = true; return end
        M.calar()
        if fase == "por" and os.clock() - seg >= 1 then
            seg = os.clock()
            M.sincronizar(ctx)
            local gasto = (os.clock() - seg) * 1000
            if gasto > 20 then w(string.format("  passada de %.0f ms", gasto)) end
            local n, topo = 0, nil
            for _, a in ipairs(FindAllOf("StaticMeshActor") or {}) do pcall(function() local l = a:K2_GetActorLocation(); if LG.distancia(l, b.x, b.y) < 600 and l.X ~= 0 and a.StaticMeshComponent.Mobility == 2 then n = n + 1 end end) end
            if n ~= n0 then n0 = n; w(string.format("  %.0f s: %d pecas", os.clock() - t0, n)) end
            if ultimoLog:find("inclinado") or ultimoLog:find("carregou") then
                acabar(); if dir < 8 then por() else feito = true; w("sem lugar plano") end
            elseif os.clock() - t0 > 20 then fase, q, foto = "foto", 0, 1; carrega = LG.acordar(pc, b.x, b.y, b.z) end
        elseif fase == "foto" and os.clock() - seg > 4 then
            local F = FOTOS[foto]
            if not F then
                acabar(); w("desmontado " .. modelos[mi]); mi = mi + 1
                if modelos[mi] then fase, dir, n0 = "por", dir - 1, nil; por() else feito = true; w("fim") end
                return
            end
            q = q + 1
            if q == 1 then
                local r = math.atan(404769.7 - b.y, 43645.8 - b.x)
                local pos = { X = b.x + F[2] * math.cos(r), Y = b.y + F[2] * math.sin(r) }
                local chao = LG.terreno(pawn, b.x, b.y, b.z + 3000) or b.z
                pos.Z = (LG.terreno(pawn, pos.X, pos.Y, b.z + 8000) or chao) + 170
                local at = cam and LG.ator(cam)
                if not at then
                    at = LG.criar(pc, "/Script/Engine.SceneCapture2D", pos); cam = LG.caminho(at)
                    local c = at.CaptureComponent2D
                    c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true; c.CaptureSource = 2
                    c.TextureTarget = StaticFindObject(KRL):CreateRenderTarget2D(at, 960, 600, 3, { R = 0, G = 0, B = 0, A = 1 }, false, false)
                end
                at.CaptureComponent2D.FOVAngle = F[3] + 0.0
                at:K2_SetActorLocationAndRotation(pos, { Pitch = math.deg(math.atan(chao + (foto == 1 and 170 or 260) - pos.Z, F[2])), Yaw = math.deg(math.atan(b.y - pos.Y, b.x - pos.X)), Roll = 0 }, false, {}, true)
            end
            local at = LG.ator(cam)
            at.CaptureComponent2D:CaptureScene()
            if q >= 30 then StaticFindObject(KRL):ExportRenderTarget(at, at.CaptureComponent2D.TextureTarget, RAIZ .. "dev", "fita_" .. modelos[mi] .. "_" .. F[1] .. ".png"); w("  foto " .. F[1]); foto, q = foto + 1, 0 end
        end
    end)
    if not ok then feito = true; w("erro " .. tostring(er)); pcall(acabar) end
end)
