-- Sonda (só leitura): itens que acabam com o uso (sprays, pó de vento, iscas) e como o jogo conta as unidades.
local L = {}
for i, it in ipairs(FindAllOf("HS3InventoryItemInstance") or {}) do
    if i > 200 then break end
    pcall(function()
        local nome = it.ItemDef:GetFName():ToString()
        local t = {}
        pcall(function()
            local st = it.StatTags.Stacks
            for j = 1, #st do t[#t + 1] = st[j].Tag.TagName:ToString() .. "=" .. tostring(st[j].StackCount) end
        end)
        local extra = ""
        pcall(function() extra = extra .. " qty=" .. tostring(it.Quantity) end)
        pcall(function() extra = extra .. " stack=" .. tostring(it.StackCount) end)
        pcall(function() extra = extra .. " full=" .. it:GetFullName():sub(1, 120) end)
        L[#L + 1] = nome .. " | " .. table.concat(t, " ") .. extra
    end)
end
-- definição de um consumível: fragments
pcall(function()
    for _, it in ipairs(FindAllOf("HS3InventoryItemInstance") or {}) do
        local nome = it.ItemDef:GetFName():ToString()
        if nome:find("Spray") or nome:find("Wind") or nome:find("Scent") or nome:find("Urine") then
            local fr = it.ItemDef:GetCDO().Fragments
            for j = 1, #fr do
                pcall(function()
                    local f = fr[j]
                    local linha = "FRAG " .. nome .. " " .. f:GetClass():GetFName():ToString()
                    pcall(function() f.InitialItemStats:ForEach(function(k, v) linha = linha .. " " .. k:get().TagName:ToString() .. "=" .. tostring(v:get()) end) end)
                    L[#L + 1] = linha
                end)
            end
            break
        end
    end
end)
local f = io.open("ue4ss\\Mods\\HS3Discovery\\dev\\sonda_consumiveis.txt", "wb"); f:write(table.concat(L, "\n")); f:close()
return #L
