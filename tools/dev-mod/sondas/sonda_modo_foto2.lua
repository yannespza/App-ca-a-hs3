-- Sonda (só leitura): funções e propriedades das classes do modo foto.
local L = {}
local alvos = { "HS3ControllerComponent_PhotoMode", "HS3Widget_PhotoMode_HUD", "B_ControllerComponent_PhotoMode_C", "W_PhotoMode_HUD_C", "HS3Pawn_PhotoMode", "HS3PawnComponent_PhotoMode" }
ForEachUObject(function(obj)
    pcall(function()
        local cls = obj:GetClass():GetFName():ToString()
        if cls == "Function" or cls:find("Property") then
            local outer = obj:GetOuter():GetFName():ToString()
            for _, a in ipairs(alvos) do
                if outer == a then L[#L + 1] = (cls == "Function" and "FUNC " or "PROP ") .. outer .. "." .. obj:GetFName():ToString() .. " (" .. cls .. ")" end
            end
        end
    end)
end)
for _, c in ipairs({ "HS3ControllerComponent_PhotoMode", "HS3Widget_PhotoMode_HUD", "HS3Pawn_PhotoMode" }) do
    pcall(function() for _, o in ipairs(FindAllOf(c) or {}) do L[#L + 1] = "INST " .. o:GetFullName():sub(1, 200) end end)
end
local f = io.open("ue4ss\\Mods\\HS3Discovery\\dev\\sonda_modo_foto2.txt", "wb"); f:write(table.concat(L, "\n")); f:close()
return #L
