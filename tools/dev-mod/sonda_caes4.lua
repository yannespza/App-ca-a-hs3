-- Sonda cães 4 (09/12 22h35): SÓ LEITURA. Para cada comando do cão, quantas cópias vivas e se existe o objeto modelo
-- (Default__), que o mod usava até 09/12 10h29 e funcionava sem usar a roda antes. Saída: dev\sonda_caes4.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out, por = {}, {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
p("sonda_caes4", os.date())
pcall(function()
    for i, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        if a ~= nil and a:IsValid() then
            local t = "?"
            pcall(function() t = a.CommandTag.TagName:ToString() end)
            local nome = a:GetFullName()
            local e = por[t] or { vivas = 0, modelo = 0, ordem = {} }
            if nome:find("Default__", 1, true) then e.modelo = e.modelo + 1; e.ordem[#e.ordem + 1] = "M" .. i
            else e.vivas = e.vivas + 1; e.ordem[#e.ordem + 1] = "V" .. i end
            por[t] = e
            if nome:find("Default__", 1, true) then p("modelo:", t, nome) end
        end
    end
end)
for t, e in pairs(por) do p(t, "vivas=" .. e.vivas, "modelo=" .. e.modelo, "ordem=" .. table.concat(e.ordem, ",")) end
local f = io.open(DIR .. "dev\\sonda_caes4.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return "ok"
