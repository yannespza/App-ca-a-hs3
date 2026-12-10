-- Sonda cães 6 (09/12 22h44, usuário: "Traz só funcionou depois de usar na roda... posso matar um coelho e vc roda o
-- teste"). Aciona SÓ o Traz (Retrieve) pelo jeito da roda (TryActivateAbilityByClass no sistema de habilidades do
-- jogador) e anota o estado de cada cão a cada segundo por 12 s (5 = buscando a caça). Saída: dev\sonda_caes6.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_caes6.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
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
local s
for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
    pcall(function() if ok(c) and c:GetFullName():find("PlayerState") then s = s or c end end)
end
local a
for _, x in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
    local t; pcall(function() t = x.CommandTag.TagName:ToString() end)
    if ok(x) and t == "Companion.Commands.Retrieve" then a = x end
end
p("sonda_caes6", os.date(), "| antes:", caes())
if not (ok(s) and ok(a)) then p("sem sistema de habilidades ou sem o Traz"); gravar(); return "sem" end
local okA, res = pcall(function() return s:TryActivateAbilityByClass(a:GetClass(), true) end)
p("Traz pelo jeito da roda: " .. tostring(okA) .. "," .. tostring(res))
gravar()
local n, h = 0, nil
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    p(n .. " s: " .. caes())
    gravar()
    if n >= 12 then _G.HS3_PARAR(h) end
end)
return "ok"
