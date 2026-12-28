-- Trazer o carro (F8 e o botão do mapa do app). O jogo só move um carro que já foi chamado na garagem NESTA vez em que
-- a reserva foi carregada: ele fica em SpawnedActors do HS3PlayerStateComponent_Vehicle (no máximo 1).
-- 27/12 (usuário: "F8 pra trazer o carro parou de funcionar"; no jogo): sem carro chamado a lista fica vazia,
-- Server_TeleportSpawnedVehicle não faz nada, não dá erro, e o app dizia "OK". Agora a lista é lida antes e a posição
-- do carro é conferida depois; o app conta no jogo o que houve (evento "carro").
-- 28/12 (usuário: "o app disse que não havia carro escolhido. Porém ao chegar no casarão, a Ford já estava lá"; medido no
-- jogo duas vezes): a cada entrada na reserva o jogo cria o último carro na vaga da sede de caça, e só quando o jogador
-- chega perto dela (a 6 km, lista vazia por 5 min; a 45 m da vaga, carro na lista em segundos). Não é questão de tempo e ele
-- não volta para onde foi deixado. Depois de criado, o F8 traz de qualquer lugar. Perto da sede (o app avisa com "espera")
-- a lista vazia aguarda até 10 s; longe, responde na hora.
-- NÃO chamar Server_SpawnActorFromDataAsset daqui para criar o carro: fechou o jogo (27/12 23h24, sonda_f8_2).
local M = {}
local CONFERE_MS, PERTO = 1200, 4000        -- o carro tem que estar a menos de 40 m do ponto pedido
local ESPERA_MS, ESPERA_VEZES = 2000, 5     -- perto da sede, lista vazia: olha de novo a cada 2 s, até 10 s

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

local function mover(ctx, c, x, y, z)
    local function fim(motivo)
        ctx.log("carro: " .. motivo)
        ctx.emit("carro", { motivo = motivo })
    end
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

function M.trazer(ctx, x, y, z, esperar)
    local function fim(motivo)
        ctx.log("carro: " .. motivo)
        ctx.emit("carro", { motivo = motivo })
    end
    local c = FindFirstOf("HS3PlayerStateComponent_Vehicle")
    if not ok(c) then return fim("sem_jogador") end
    if chamado(c) ~= nil then return mover(ctx, c, x, y, z) end
    if not esperar then return fim("sem_carro") end
    if _G.HS3_CARRO_ESPERA then return end          -- já está esperando o jogo criar o carro
    _G.HS3_CARRO_ESPERA = true
    fim("procurando")
    local n, h = 0, nil
    h = _G.HS3_LOOP(ESPERA_MS, function()
        n = n + 1
        local c2, tem = nil, false
        pcall(function() c2 = FindFirstOf("HS3PlayerStateComponent_Vehicle"); tem = ok(c2) and chamado(c2) ~= nil end)
        if not tem and n < ESPERA_VEZES then return end
        _G.HS3_PARAR(h); _G.HS3_CARRO_ESPERA = nil
        if tem then mover(ctx, c2, x, y, z) else fim("sem_carro") end
    end)
end

-- só leitura: o jogo já criou o carro? O app pergunta enquanto espera na sede ("passar pela sede ao entrar", 28/12).
function M.tem(ctx)
    local tem = false
    pcall(function()
        local c = FindFirstOf("HS3PlayerStateComponent_Vehicle")
        tem = (ok(c) and chamado(c)) and true or false
    end)
    ctx.emit("carro", { motivo = tem and "tem" or "nao_tem" })
end

return M
