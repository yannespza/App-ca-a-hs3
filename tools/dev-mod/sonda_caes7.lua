-- Sonda cães 7 (09/12 22h55, usuário depois de reabrir o jogo: "Somente o comando Vai lá funciona de primeira").
-- Mostra o que o mod acha (habilidades de comando e sistemas de habilidades), aciona SÓ o Vem (Callback) pelo
-- jeito da roda e anota o resultado e o estado de cada cão a cada segundo por 8 s (1 = vindo). Não muda mais nada.
-- Saída: dev\sonda_caes7.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_caes7.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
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
p("sonda_caes7", os.date(), "| antes:", caes())
local asc = {}
for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
    pcall(function() if ok(c) then asc[#asc + 1] = c; p("ASC: " .. c:GetFullName()) end end)
end
local a
for _, x in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
    local t, n = "?", "?"
    pcall(function() t = x.CommandTag.TagName:ToString() end)
    pcall(function() n = x:GetFullName() end)
    p("habilidade: " .. t .. " | " .. n)
    if ok(x) and t == "Companion.Commands.Callback" and not n:find("Default__", 1, true) then a = a or x end
end
local s
for _, c in ipairs(asc) do pcall(function() if c:GetFullName():find("PlayerState") then s = s or c end end) end
if not (ok(s) and ok(a)) then p("sem sistema do jogador ou sem o Vem: s=" .. tostring(s ~= nil) .. " a=" .. tostring(a ~= nil)); gravar(); return "sem" end
local okA, res = pcall(function() return s:TryActivateAbilityByClass(a:GetClass(), true) end)
p("Vem pelo jeito da roda: pcall=" .. tostring(okA) .. " resultado=" .. tostring(res))
gravar()
local n, h = 0, nil
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    p(n .. " s: " .. caes())
    gravar()
    if n >= 8 then _G.HS3_PARAR(h) end
end)
return "ok"
