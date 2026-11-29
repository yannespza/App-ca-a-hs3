-- Sonda (só leitura): campos do gerente de contratos e dos contratos do jogo (recompensa, concluídos).
local L = {}
local function props(o, rot)
    pcall(function()
        local c = o:GetClass()
        while c and c:IsValid() do
            c:ForEachProperty(function(p)
                local n = p:GetFName():ToString()
                local v = ""
                pcall(function() local x = o[n]; if type(x) ~= "userdata" then v = "=" .. tostring(x) end end)
                L[#L + 1] = rot .. " " .. c:GetFName():ToString() .. "." .. n .. " (" .. p:GetClass():GetFName():ToString() .. ")" .. v
            end)
            c = c:GetSuperStruct()
        end
    end)
end
local cm
for _, nome in ipairs({ "B_HS3PlayerStateComp_ContractManager_C", "HS3PlayerStateComponent_ContractManager" }) do
    for _, o in ipairs(FindAllOf(nome) or {}) do if o:IsValid() and not o:GetFullName():find("Default__") then cm = o end end
end
if cm then
    pcall(function() props(cm.ContractSaveChunk, "SAVE") end)
    pcall(function()
        local n = 0
        cm.ContractsOnOffer:ForEach(function(k, v)
            n = n + 1
            if n <= 1 then
                L[#L + 1] = "OFFER key " .. tostring(k:get():GetFullName())
                local val = v:get()
                L[#L + 1] = "OFFER val " .. tostring(val)
                pcall(function() val.Contracts:ForEach(function(_, e) if n == 1 then props(e:get(), "OD"); n = 2 end end) end)
                pcall(function() props(val, "OV") end)
            end
        end)
    end)
    local n = 0
    pcall(function() cm.ActiveContracts:ForEach(function(_, e)
        n = n + 1
        if n == 1 then local c = e:get(); props(c, "C"); pcall(function() props(c.ContractData, "D") end) end
    end) end)
end
local f = io.open("ue4ss\\Mods\\HS3Discovery\\dev\\sonda_contratos_pagos2.txt", "wb"); f:write(table.concat(L, "\n")); f:close()
return #L
