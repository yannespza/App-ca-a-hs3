-- Sonda cães 9 (09/12 23h). A sonda 8 fez os 3 cães virem (estado 1) com Server_SetCompanionCommandById, sem a roda.
-- Agora o Traz (Retrieve) pelo mesmo caminho, com bichos mortos por perto (o usuário avisou). Anota o estado e se
-- o cão está com o bicho na boca a cada segundo por 15 s (5 = buscando a caça).
-- Saída: dev\sonda_caes9.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_caes9.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function caes()
    local l = {}
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if ok(c) and not c:GetFullName():find("Default__", 1, true) then
            local nome = "?"; pcall(function() nome = c:GetCompanionName():ToString() end)
            local boca = false
            pcall(function() local g = c.CompanionPhysicsHandle.GrabbedComponent; boca = g ~= nil and g:IsValid() end)
            l[#l + 1] = nome .. "=" .. tostring(c.CompanionState) .. (boca and "(bicho na boca)" or "")
        end
    end
    return table.concat(l, " ")
end
p("sonda_caes9", os.date(), "| antes:", caes())
local comp
for _, c in ipairs(FindAllOf("HS3PlayerStateComponent_Companion") or {}) do
    pcall(function() if ok(c) and not c:GetFullName():find("Default__", 1, true) then comp = comp or c; p("comp: " .. c:GetFullName()) end end)
end
if not ok(comp) then p("sem o componente dos cães"); gravar(); return "sem" end
local ids = {}
for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
    if ok(c) and not c:GetFullName():find("Default__", 1, true) then
        local okI, i = pcall(function() return comp:GetCompanionIndexFromPawn(c) end)
        p("índice do cão: " .. tostring(okI) .. "," .. tostring(i))
        if okI and type(i) == "number" and i >= 0 then ids[#ids + 1] = i end
    end
end
if #ids == 0 then ids = { 0, 1, 2 } end
p("ids: " .. table.concat(ids, ","))
local okC, err = pcall(function() comp:Server_SetCompanionCommandById({ TagName = FName("Companion.Commands.Retrieve") }, ids) end)
p("Traz direto: " .. tostring(okC) .. " " .. tostring(err))
gravar()
local n, h = 0, nil
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    p(n .. " s: " .. caes())
    gravar()
    if n >= 15 then _G.HS3_PARAR(h) end
end)
return "ok"
