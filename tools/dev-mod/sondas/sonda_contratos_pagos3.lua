-- Sonda (só leitura): recompensa nos dados do contrato e o que o save guarda por mapa.
local L = {}
local function props(o, rot)
    pcall(function()
        local c = o:GetClass()
        while c and c:IsValid() do
            c:ForEachProperty(function(p)
                local n = p:GetFName():ToString()
                local v = ""
                pcall(function() local x = o[n]; if type(x) ~= "userdata" then v = "=" .. tostring(x) else pcall(function() v = "=" .. x:ToString() end) end end)
                L[#L + 1] = rot .. " " .. c:GetFName():ToString() .. "." .. n .. " (" .. p:GetClass():GetFName():ToString() .. ")" .. v
            end)
            c = c:GetSuperStruct()
        end
    end)
end
local function structProps(st, rot, prof)
    pcall(function()
        st:ForEachProperty(function(p)
            local tipo = p:GetClass():GetFName():ToString()
            L[#L + 1] = rot .. "." .. p:GetFName():ToString() .. " (" .. tipo .. ")"
            if prof < 3 then
                pcall(function() structProps(p:GetStruct(), rot .. "." .. p:GetFName():ToString(), prof + 1) end)
                pcall(function() structProps(p:GetInner():GetStruct(), rot .. "." .. p:GetFName():ToString() .. "[]", prof + 1) end)
                pcall(function() structProps(p:GetValueProp():GetStruct(), rot .. "." .. p:GetFName():ToString() .. "{}", prof + 1) end)
            end
        end)
    end)
end
local cm
for _, nome in ipairs({ "B_HS3PlayerStateComp_ContractManager_C", "HS3PlayerStateComponent_ContractManager" }) do
    for _, o in ipairs(FindAllOf(nome) or {}) do if o:IsValid() and not o:GetFullName():find("Default__") then cm = o end end
end
-- tipo do valor do mapa do save
pcall(function()
    local cls = cm.ContractSaveChunk:GetClass()
    cls:ForEachProperty(function(p)
        local n = p:GetFName():ToString()
        if n:find("PerMap") then pcall(function() structProps(p:GetValueProp():GetStruct(), "SAVE " .. n, 1) end) end
    end)
end)
-- dados de um contrato oferecido
pcall(function()
    local feito = false
    for _, o in ipairs(FindAllOf("HS3Contract") or {}) do
        if not feito and o:IsValid() and not o:GetFullName():find("Default__") then
            pcall(function() props(o.ContractData, "DATA") end)
            feito = true
        end
    end
end)
local f = io.open("ue4ss\\Mods\\HS3Discovery\\dev\\sonda_contratos_pagos3.txt", "wb"); f:write(table.concat(L, "\n")); f:close()
return #L
