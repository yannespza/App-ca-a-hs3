-- Pouso seguro do teleporte (08/12/2026).
-- Ideia tirada da descrição do mod "Save Location" do Nexus (usuário, 08/12 11h19: "meu interesse é só no teleporte"):
-- esperar o terreno do destino carregar e só então pousar o caçador.
-- Antes: o app calculava a altura ANTES de chegar (altura guardada + relevo medido). Quando essa conta errava, o caçador
-- nascia dentro da terra (06h37 e 06h43 de 08/12: 10,7 m e 4,9 m abaixo) ou caía do céu (07/12 01h07) e desmaiava.
-- Agora (main.lua → teleportar): a viagem chega 2,5 m ACIMA da altura esperada; assim que o caçador aparece no destino,
-- ele fica parado no ar (modo de movimento "nenhum": sem gravidade, sem andar); o chão é medido de perto, na posição dele,
-- até dar a mesma medida 3 vezes seguidas (terreno carregado); aí ele é posto em pé nesse chão e volta a andar.
-- Qual chão: se a altura esperada era em cima de pedra/estrutura (você estava de pé ali, ex.: chegada da barraca), vale
-- essa superfície; senão, o terreno. Nunca fica parado mais de 12 s (depois disso solta do jeito que estiver).
-- Liga/desliga: pouso.txt na pasta do mod ("0" desliga; o app grava pela chave em Ajustes). Recarregado a cada viagem.
local M = {}
_G.HS3_POUSO = _G.HS3_POUSO or {}
local P = _G.HS3_POUSO

local ALTURA = 92            -- cm do chão até a posição do caçador de pé (88 medido no app + 4 de folga)
local CHEGOU_CM = 3000       -- a até 30 m do destino (em planta) = a viagem terminou
local PASSO_MS = 100
local ESPERA_VIAGEM = 250     -- voltas de 0,1 s (25 s) para a viagem terminar
local ESPERA_CHAO = 120      -- voltas (12 s) parado no ar, no máximo
local ASSENTAR = 8           -- voltas (0,8 s) depois de chegar, antes de medir
local SEM_COR = { R = 0, G = 0, B = 0, A = 0 }
local MOVE_NONE, MOVE_FALLING = 0, 3

M.FOLGA = 250                -- cm acima da altura esperada na chegada

local function ok(o) return o ~= nil and o:IsValid() end

local function nomeComp(hit)
    local nome = ""
    pcall(function()
        local comp = hit.Component
        pcall(function() if comp.get then comp = comp:get() end end)
        if comp and type(comp) == "userdata" and comp:IsValid() then nome = comp:GetFullName() end
    end)
    return nome
end

-- terreno (Landscape) na vertical de (x, y), descendo de cima e atravessando copa, pedra e estrutura
local function terreno(KSL, pawn, x, y, zTopo)
    local z0 = zTopo
    for _ = 1, 60 do
        local hit = {}
        local achou = KSL:LineTraceSingle(pawn, { X = x, Y = y, Z = z0 }, { X = x, Y = y, Z = z0 - 400000 }, 0, false, {}, 0,
            hit, true, SEM_COR, SEM_COR, 0)
        if not achou or not hit.Location then return nil end
        if nomeComp(hit):find("Landscape", 1, true) then return hit.Location.Z end
        z0 = hit.Location.Z - 50
    end
    return nil
end

-- primeira superfície logo abaixo de zTopo (pedra, estrutura ou terreno)
local function superficie(KSL, pawn, x, y, zTopo)
    local hit = {}
    local achou = KSL:LineTraceSingle(pawn, { X = x, Y = y, Z = zTopo }, { X = x, Y = y, Z = zTopo - 3000 }, 0, false, {}, 0,
        hit, true, SEM_COR, SEM_COR, 0)
    if not achou or not hit.Location then return nil end
    return hit.Location.Z
end

local function soltar(mov)
    pcall(function() mov:SetMovementMode(MOVE_FALLING, 0) end)
end

local function fim(motivo, extra)
    local h = P.handle
    P.handle = nil
    if h then pcall(function() _G.HS3_PARAR(h) end) end
    if P.congelado then soltar(P.mov); P.congelado = false end
    local dados = { motivo = motivo, x = P.x and math.floor(P.x + 0.5), y = P.y and math.floor(P.y + 0.5) }
    for k, v in pairs(extra or {}) do dados[k] = v end
    pcall(function() HS3.log("pouso: " .. motivo .. (extra and extra.chao and string.format(" (chão %.0f)", extra.chao) or "")) end)
    pcall(function() HS3.emit("pouso", dados) end)
end

function M.ligado(DIR)
    local f = io.open(DIR .. "pouso.txt", "rb")
    if not f then return true end
    local t = f:read("*a") or ""; f:close()
    return not t:match("^%s*0")
end

-- x, y: destino; zAlvo: altura esperada da posição do caçador de pé (ou nil)
function M.iniciar(ctx, x, y, zAlvo)
    if P.handle then fim("trocado por outra viagem") end
    if not _G.HS3_LOOP then return end
    P.x, P.y, P.zAlvo = x, y, zAlvo
    P.n, P.tChegou, P.medidas, P.congelado = 0, nil, {}, false
    P.handle = _G.HS3_LOOP(PASSO_MS, function()
        P.n = P.n + 1
        local agora = P.n
        local pc = FindFirstOf("HS3PlayerController")
        local pawn = ok(pc) and pc.Pawn or nil
        if not ok(pawn) then
            if agora > ESPERA_VIAGEM then fim("o caçador não apareceu") end
            return
        end
        local loc = pawn:K2_GetActorLocation()
        if not P.tChegou then
            if (loc.X - x) ^ 2 + (loc.Y - y) ^ 2 > CHEGOU_CM * CHEGOU_CM then
                if agora > ESPERA_VIAGEM then fim("a viagem não chegou") end
                return
            end
            -- chegou: fica parado no ar enquanto o terreno carrega
            P.tChegou = agora
            P.mov = pawn.CharacterMovement
            pcall(function() P.mov:StopMovementImmediately() end)
            local okM = pcall(function() P.mov:SetMovementMode(MOVE_NONE, 0) end)
            P.congelado = okM
            return
        end
        if agora - P.tChegou > ESPERA_CHAO then
            fim("sem chão firme a tempo; soltou onde estava", { z = math.floor(loc.Z + 0.5) })
            return
        end
        if agora - P.tChegou < ASSENTAR then return end          -- deixa o jogo terminar de montar o lugar
        local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local zTerreno = terreno(KSL, pawn, loc.X, loc.Y, loc.Z + 100000)
        if not zTerreno then P.medidas = {}; return end
        local chao = zTerreno
        if zAlvo then
            -- você estava de pé ali (pedra, estrutura): vale a superfície logo abaixo da altura esperada
            local zSup = superficie(KSL, pawn, loc.X, loc.Y, zAlvo - ALTURA + 150)
            if zSup and zSup >= zTerreno - 30 and math.abs(zSup - (zAlvo - ALTURA)) <= 150 then chao = zSup end
        end
        local m = P.medidas
        m[#m + 1] = chao
        if #m < 3 then return end
        local a, b, c = m[#m - 2], m[#m - 1], m[#m]
        if math.abs(a - c) > 10 or math.abs(b - c) > 10 then return end  -- terreno ainda carregando
        local destino = { X = loc.X, Y = loc.Y, Z = chao + ALTURA }
        local okS = pcall(function() pawn:K2_SetActorLocation(destino, false, {}, true) end)
        if P.congelado then soltar(P.mov); P.congelado = false end
        fim(okS and "pousou" or "não consegui pôr no chão; soltou", {
            chao = chao, terreno = zTerreno, z_esperado = zAlvo and math.floor(zAlvo + 0.5) or nil,
            diferenca_cm = zAlvo and math.floor(chao + ALTURA - zAlvo + 0.5) or nil,
            espera_s = (agora - P.tChegou) / 10 })
    end)
end

return M
