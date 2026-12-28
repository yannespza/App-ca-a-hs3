-- Trazer o carro (F8 e o botão do mapa do app). O jogo só move um carro que já foi chamado na garagem NESTA vez em que
-- a reserva foi carregada: ele fica em SpawnedActors do HS3PlayerStateComponent_Vehicle (no máximo 1).
-- 27/12 (usuário: "F8 pra trazer o carro parou de funcionar"; no jogo): sem carro chamado a lista fica vazia,
-- Server_TeleportSpawnedVehicle não faz nada, não dá erro, e o app dizia "OK". Agora a lista é lida antes e a posição
-- do carro é conferida depois; o app conta no jogo o que houve (evento "carro").
-- NÃO chamar Server_SpawnActorFromDataAsset daqui para criar o carro: fechou o jogo (27/12 23h24, sonda_f8_2).
local M = {}
local CONFERE_MS, PERTO = 1200, 4000        -- o carro tem que estar a menos de 40 m do ponto pedido

local function ok(o) return o ~= nil and o:IsValid() end

-- o carro chamado; nil = nenhum; false = não deu para ler a lista (jogo atualizado): tenta mover assim mesmo
local function chamado(c)
    local carro = nil
    local leu = pcall(function()
        local t = c.SpawnedActors
        for i = 1, #t do if ok(t[i]) then carro = t[i] end end
    end)
    if not leu then return false end
    return carro
end

function M.trazer(ctx, x, y, z)
    local function fim(motivo)
        ctx.log("carro: " .. motivo)
        ctx.emit("carro", { motivo = motivo })
    end
    local c = FindFirstOf("HS3PlayerStateComponent_Vehicle")
    if not ok(c) then return fim("sem_jogador") end
    if chamado(c) == nil then return fim("sem_carro") end
    if not z then return fim("sem_chao") end
    local fez, e = pcall(function()
        c:Server_TeleportSpawnedVehicle({ Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = x, Y = y, Z = z + 100 },
                                          Scale3D = { X = 1, Y = 1, Z = 1 } })
    end)
    if not fez then ctx.log("carro: " .. tostring(e)); return fim("erro") end
    local h
    h = _G.HS3_LOOP(CONFERE_MS, function()
        _G.HS3_PARAR(h)
        local d = nil
        pcall(function()
            local c2 = FindFirstOf("HS3PlayerStateComponent_Vehicle")
            local carro = ok(c2) and chamado(c2)
            if carro then local p = carro:K2_GetActorLocation(); d = math.sqrt((p.X - x) ^ 2 + (p.Y - y) ^ 2) end
        end)
        if d then ctx.log(string.format("carro: a %.0f m do ponto pedido", d / 100)) end
        fim(not d and "pedido" or d <= PERTO and "veio" or "nao_saiu")
    end)
end

return M
