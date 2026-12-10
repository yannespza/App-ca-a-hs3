-- Sonda cães 10 (09/12 23h). Os outros comandos pelo pedido direto (Server_SetCompanionCommandById), sem a roda:
-- Fica, Junto, Examinar (Follow), Rastrear (Trail), Perseguir (Beagle), Acuar (Baying) e Vem no fim, 4 s cada.
-- Anota o estado de cada cão a cada segundo.
-- Saída: dev\sonda_caes10.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_caes10.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function caes()
    local l = {}
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if ok(c) and not c:GetFullName():find("Default__", 1, true) then
            local nome = "?"; pcall(function() nome = c:GetCompanionName():ToString() end)
            l[#l + 1] = nome .. "=" .. tostring(c.CompanionState)
        end
    end
    return table.concat(l, " ")
end
p("sonda_caes10", os.date(), "| antes:", caes())
local comp
for _, c in ipairs(FindAllOf("HS3PlayerStateComponent_Companion") or {}) do
    pcall(function() if ok(c) and not c:GetFullName():find("Default__", 1, true) then comp = comp or c end end)
end
if not ok(comp) then p("sem o componente dos cães"); gravar(); return "sem" end
local ids = {}
for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
    if ok(c) and not c:GetFullName():find("Default__", 1, true) then
        local okI, i = pcall(function() return comp:GetCompanionIndexFromPawn(c) end)
        if okI and type(i) == "number" and i >= 0 then ids[#ids + 1] = i end
    end
end
local fila = { "Stay", "Heel", "Follow", "Trail", "Beagle", "Baying", "Callback" }
local n, h, k = 0, nil, 0
h = _G.HS3_LOOP(1000, function()
    if n % 4 == 0 then
        k = k + 1
        if k > #fila then _G.HS3_PARAR(h); p("fim"); gravar(); return end
        local okC, err = pcall(function() comp:Server_SetCompanionCommandById({ TagName = FName("Companion.Commands." .. fila[k]) }, ids) end)
        p("-> " .. fila[k] .. ": " .. tostring(okC) .. (okC and "" or " " .. tostring(err)))
    end
    n = n + 1
    p(n .. " s: " .. caes())
    gravar()
end)
return "ok"
