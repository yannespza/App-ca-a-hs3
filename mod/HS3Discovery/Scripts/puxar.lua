-- Trote de longe (31/12 11h39, dono: "volta o trote até 300m e depois caminhada.. Se não vai demorar muito"). Com o caçador longe o bicho só
-- existe na simulação do jogo, que anda 10 a 30 m por minuto. Aqui o lugar é acordado (como a câmera faz), o jogo cria o bando com corpo, e
-- conduzir.lua o traz como perto do caçador: trote até 300 m, caminhada natural dali até o comedouro. Aí o lugar dorme de novo.
-- 31/12 12h25: parar aos 300 m não bastou: entregue à simulação ali, o bando ficou 10 min rondando entre 304 e 351 m.
-- 31/12 12h57 (dono: "pelo menos 15min ali comendo"): entregue ao chegar, foi embora em 3 min, e chamar a cada 60 s não segurou quem já comeu.
-- Por isso o lugar fica acordado durante a visita inteira, com o bando em volta da comida. Câmera pode fotografar ao mesmo tempo.
-- Medido às 11h41, caçador a 6,4 km: 3 antilocapras a 2,1 m/s, 7 com corpo até ~640 m do ponto, sem perder quadros (30 por segundo antes e durante).
-- Um bando por vez. Quem escolhe e chama é comedouro.lua. Nada de UObject guardado: só o nome dos atores.
local M = {}

local TROTA_CM, CHEGOU_CM, SOBRA = 30000, 4000, 40000    -- até onde trota; onde o trabalho acaba; o ponto acordado fica a no máximo isto do bando
local ACIMA = 15000                              -- altura do ponto acordado sobre o chão: a 70 m o bando fugiu, a 150 m ninguém percebe
local TERRENO_S, BANDO_S, MAX_S, ATRASO_S = 20, 40, 1000, 240      -- ATRASO_S: depois que o primeiro chega, quanto espera pelos outros
local CACADOR = 100000                           -- com você a menos de 1 km do comedouro não acorda nada
local PAROU_S = 75                               -- s sem o bando chegar mais perto: enroscou (31/12 13h43, um coiote, 7 min) ou deitou; na simulação ele se solta
local VISITA_S = 900                             -- quanto o bando fica depois que chega
local DEPOIS_S, FALHOU_S = 180, 600              -- s: antes de puxar outra vez para o mesmo comedouro

local LG, CD = nil, nil
local P = nil                                    -- o trabalho em andamento
local proximo = {}                               -- id do comedouro -> os.time() a partir do qual pode de novo

function M.usar(lg, cd) LG, CD = lg, cd end
function M.andando() return P ~= nil end
function M.qual() return P and P.id end

-- a câmera virada para este comedouro vai fotografar (cameras.lua): cada um anda até o lugar que lugar(k) der. false = não há bando aqui
function M.enquadrar(x, y, lugar)
    if not P or not P.h or LG.distancia({ X = P.b.x, Y = P.b.y }, x, y) > 500 then return false end
    P.b.roda = 250
    for k, p in ipairs(P.h.animais) do p.alvo, p.chegou, p.rota, p.ponto = lugar(k), false, nil, nil end
    return true
end

function M.parar(por)
    if not P then return end
    local p = P
    P, _G.HS3_PUXANDO = nil, nil
    LG.apagar(p.ctl); LG.apagar(p.isca)
    proximo[p.id] = os.time() + ((por == "acabou" or por == "parou no caminho" or por == "vazio") and DEPOIS_S or FALHOU_S)       -- vazio: todos enroscados (conduzir.lua)
    p.log("comedouro " .. p.id .. ": trote de longe, " .. por .. (p.h and " (" .. #p.h.animais .. ", " .. math.floor(os.clock() - p.t0) .. " s)" or ""))
end

-- b = o comedouro; esp = espécie; hx, hy = onde o bando está na simulação; ids = { ["123"] = true }
function M.pedir(ctx, id, b, esp, hx, hy, ids)
    if P or _G.HS3_PUXANDO or _G.HS3_CAMFOTO or os.time() < (proximo[id] or 0) then return false end
    local _, pawn = LG.jogador()
    if not pawn or LG.distancia(pawn:K2_GetActorLocation(), b.x, b.y) < CACADOR then return false end
    local d = LG.distancia({ X = hx, Y = hy }, b.x, b.y)
    local t = d > SOBRA and (d - SOBRA) / d or 0
    P = { id = id, esp = esp, log = ctx.log, t0 = os.clock(), t = os.clock(), fase = 0, passoEm = 0, x = b.x + (hx - b.x) * t, y = b.y + (hy - b.y) * t, z = b.z,
          b = { x = b.x, y = b.y, z = b.z, ids = ids, dono = b.dono, anda = TROTA_CM, manso = true, segura = true } }
    _G.HS3_PUXANDO = true
    return true
end

local function passo()
    local pc, pawn = LG.jogador()
    if not pc then M.parar("sem jogador"); return end
    local agora = os.clock()
    local dt = agora - P.t
    if not P.visita and agora - P.t0 > MAX_S then M.parar("demorou"); return end
    if P.fase == 0 then
        P.isca = LG.acordar(pc, P.x, P.y, P.z + ACIMA)
        P.fase, P.t = 1, agora
    elseif P.fase == 1 then                      -- terreno; a altura certa só dá para saber agora
        if dt < 1.5 or agora - (P.viu or 0) < 0.5 then return end
        P.viu = agora
        local z = LG.terreno(pawn, P.x, P.y, P.z + 60000, P.z - 60000)
        if not z then if dt > TERRENO_S then M.parar("terreno") end; return end
        local a = LG.ator(P.isca)
        if not a then M.parar("lugar sumiu"); return end
        a:K2_SetActorLocationAndRotation({ X = P.x, Y = P.y, Z = z + ACIMA }, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
        P.ctl = LG.chamarBichos(pc, P.isca)
        P.fase, P.t = 2, agora
    elseif P.fase == 2 then
        if dt < 0.6 then return end
        LG.esconder(P.isca)
        P.fase, P.t = 3, agora
    elseif P.fase == 3 then                      -- o jogo cria os bichos em uns 3 s
        if dt < 4 or agora - (P.viu or 0) < 2 then return end
        P.viu = agora
        local h = CD.escolher(P.b, function(esp) return esp == P.esp end, {})
        if h and h.animais[1].certo then
            P.h, P.fase, P.t = h, 4, agora
            P.log("comedouro " .. P.id .. ": trote de longe, " .. #h.animais .. " a " .. math.floor(h.d / 100) .. " m")
        elseif dt > BANDO_S then M.parar("bando não apareceu") end
    else
        if agora - P.passoEm >= 0.2 then
            P.passoEm = agora
            local por = CD.passo(P.h, P.b)
            if por then M.parar(por); return end
            if LG.distancia(pawn:K2_GetActorLocation(), P.b.x, P.b.y) < CACADOR then M.parar("caçador perto"); return end
            local longe, soma = 0, 0
            for _, p in ipairs(P.h.animais) do longe, soma = math.max(longe, p.d or 1e9), soma + (p.d or 1e9) end
            soma = soma / #P.h.animais
            if not P.melhor or soma < P.melhor - 500 then P.melhor, P.melhorEm = soma, agora end
            if not P.visita and not P.h.chegou and agora - P.melhorEm > PAROU_S then M.parar("parou no caminho"); return end
            if not P.visita and (longe <= CHEGOU_CM or (P.h.chegou and os.time() - P.h.chegou > ATRASO_S)) then
                P.visita = os.time()
                P.log("comedouro " .. P.id .. ": trote de longe, chegou (" .. #P.h.animais .. ", " .. math.floor(agora - P.t0) .. " s)")
            end
            if P.visita and os.time() - P.visita >= VISITA_S then M.parar("visita feita"); return end
        end
        CD.quadro(P.h, false, P.b)
    end
end

-- a cada quadro (comedouro.lua, M.calar)
function M.quadro()
    if not P then return end
    local ok, e = pcall(passo)
    if not ok and P then M.parar("erro " .. tostring(e)) end
end

return M
