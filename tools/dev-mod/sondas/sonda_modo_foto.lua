-- Sonda (só leitura): modo foto do jogo. Classes, funções e propriedades com "Photo" e onde salva.
local L, vistos = {}, {}
ForEachUObject(function(obj)
    pcall(function()
        local cls = obj:GetClass():GetFName():ToString()
        local nome = obj:GetFName():ToString()
        if (cls == "Class" or cls == "BlueprintGeneratedClass" or cls == "WidgetBlueprintGeneratedClass") and (nome:find("Photo") or nome:find("Screenshot")) then
            local full = obj:GetFullName()
            if not vistos[full] then vistos[full] = true; L[#L + 1] = "CLASS " .. full:sub(1, 200) end
        elseif cls == "Function" and (nome:find("Photo") or nome:find("Screenshot")) then
            L[#L + 1] = "FUNC " .. obj:GetFullName():sub(1, 200)
        elseif (cls:find("Property")) and (nome:find("Photo") or nome:find("Screenshot") or nome:find("SaveDir") or nome:find("Directory")) then
            L[#L + 1] = "PROP " .. obj:GetFullName():sub(1, 200)
        end
    end)
    if #L > 600 then return true end
end)
-- instâncias vivas
for _, c in ipairs({"PhotoModeComponent", "PhotoModeSubsystem", "HS3PhotoModeComponent"}) do
    pcall(function() for _, o in ipairs(FindAllOf(c) or {}) do L[#L + 1] = "INST " .. o:GetFullName():sub(1, 200) end end)
end
local f = io.open("ue4ss\\Mods\\HS3Discovery\\dev\\sonda_modo_foto.txt", "wb"); f:write(table.concat(L, "\n")); f:close()
return #L
