-- Recarregar a reserva de munição das armas pelo app (v0.1.42). Recarregado a cada comando.
-- Testado em 26/11/2026 (Texas): a reserva fica em HS3InventoryItemInstance.StatTags (Inventory.Weapon.Properties.Ammo.Spare);
-- o máximo vem da definição da arma (fragmento InventoryFragment_SetStats -> InitialItemStats); AddStatTagStack soma.
-- 28/12/2026 (relato: .22 acabando e "reserva já cheia"): quando a reserva chega a ZERO o jogo tira a etiqueta Spare da
-- lista; sobram Size, Amount e Chamber. Arma com etiqueta de munição e sem Spare = reserva 0, não "sem reserva".
local M = {}
local SPARE = "Inventory.Weapon.Properties.Ammo.Spare"

local function saldo()
    local alvo
    pcall(function()
        FindFirstOf("HS3StoreSaveGame").CurrencyTypeList:ForEach(function(_, e)
            local it = e:get()
            if it.CurrencyType.TagName:ToString() == "Currency.Credits" then alvo = it end
        end)
    end)
    return alvo
end

-- máximo da reserva definido pelo jogo para a arma (nil se não achar)
local function maximo(it)
    local m
    pcall(function()
        local fr = it.ItemDef:GetCDO().Fragments
        for j = 1, #fr do
            pcall(function()
                fr[j].InitialItemStats:ForEach(function(k, v)
                    if k:get().TagName:ToString() == SPARE then m = v:get() end
                end)
            end)
            if m then break end
        end
    end)
    return m
end

-- quantas balas há na reserva; nil = não é arma com munição
local function reserva(it)
    local st, arma = it.StatTags.Stacks, false
    for j = 1, #st do
        local nome = st[j].Tag.TagName:ToString()
        if nome == SPARE then return st[j].StackCount end
        if nome:find("Ammo", 1, true) then arma = true end
    end
    return arma and 0 or nil
end

-- precoBala: créditos por bala reposta (0 = de graça)
function M.recarregar(ctx, precoBala, ref)
    local faltas, total = {}, 0
    for _, it in ipairs(FindAllOf("HS3InventoryItemInstance") or {}) do
        pcall(function()
            -- 19/12: ItemDef vazio na viagem derruba o jogo no GetFName; conferir o item e o ItemDef antes de tudo
            if not it:IsValid() then return end
            local def = it.ItemDef
            if def == nil or not def:IsValid() then return end
            local tem = reserva(it)
            local mx = tem and maximo(it)
            local falta = mx and (mx - tem) or 0
            if falta > 0 then
                faltas[#faltas + 1] = { it = it, tem = tem, n = falta, nome = def:GetFName():ToString() }
                total = total + falta
            end
        end)
    end
    local custo = math.floor(total * (precoBala or 0) + 0.5)
    local fim = function(ok, motivo, postas)
        ctx.log(string.format("recarregar munição: %s balas, $%d: %s %s", tostring(postas or 0), custo, ok and "OK" or "FALHOU", motivo or ""))
        ctx.emit("compra", { item = "municao", municao = true, ok = ok, ref = ref, erro = motivo, balas = postas or 0, custo = custo })
    end
    if total == 0 then return fim(true, "reserva já cheia", 0) end
    local s = saldo()
    if custo > 0 and (not s or s.CurrencyAmount < custo) then return fim(false, "créditos insuficientes") end
    local postas = 0
    for _, f in ipairs(faltas) do
        pcall(function()
            f.it:AddStatTagStack({ TagName = FName(SPARE) }, f.n)
            local entrou = (reserva(f.it) or 0) - f.tem          -- só conta o que o jogo guardou de verdade
            if entrou > 0 then postas = postas + entrou end
            ctx.log(string.format("reserva de %s: %d -> %d", f.nome, f.tem, f.tem + entrou))
        end)
    end
    if postas == 0 then return fim(false, "o jogo não aceitou") end
    custo = math.floor(postas * (precoBala or 0) + 0.5)
    if custo > 0 then s = saldo(); s.CurrencyAmount = s.CurrencyAmount - custo end
    fim(true, nil, postas)
end

return M
