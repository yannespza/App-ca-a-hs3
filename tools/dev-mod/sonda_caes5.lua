-- Sonda cães 5 (09/12 22h35, usuário: "aproveite o jogo aberto e verifique todos os comandos que todas as raças
-- recebem"). Comandos do cão do JEITO DA RODA: TryActivateAbilityByClass(classe do GA_Command_*) no sistema de
-- habilidades do jogador (o mod hoje chama GiveCommandToCompanions na habilidade, que só vale depois de a roda usar o
-- comando uma vez). Um comando a cada 7 s; estado de cada cão antes e 4 s depois. Saída: dev\sonda_caes5.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_caes5.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function asc()
    local s
    for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
        pcall(function() if ok(c) and c:GetFullName():find("PlayerState") then s = s or c end end)
    end
    return s
end
local function habilidade(nome)
    for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        local t; pcall(function() t = a.CommandTag.TagName:ToString() end)
        if ok(a) and t == "Companion.Commands." .. nome then return a end
    end
end
local function caes()
    local l = {}
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if ok(c) and not c:GetFullName():find("Default__", 1, true) then
            local nome, raca = "?", "?"
            pcall(function() nome = c:GetCompanionName():ToString() end)
            pcall(function() raca = c.CompanionBreed.TagName:ToString():match("Companion%.Type%.([%w]+)") end)
            l[#l + 1] = nome .. "(" .. raca .. ")=" .. tostring(c.CompanionState)
        end
    end
    return table.concat(l, " ")
end
p("sonda_caes5", os.date(), "| cães:", caes())
local lista = { "Callback", "Heel", "Stay", "Callback", "Follow", "Callback", "Treat", "Trail", "Callback", "Beagle", "Callback", "Baying", "Search", "Retrieve", "Callback", "Heel" }
local s = asc()
p("sistema de habilidades:", ok(s) and s:GetFullName() or "NÃO achado")
gravar()
local i, n, h = 0, 0, nil
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    local passo = n % 7
    if passo == 1 then
        i = i + 1
        local nome = lista[i]
        if not nome then p("fim"); gravar(); _G.HS3_PARAR(h); return end
        local a = habilidade(nome)
        if not ok(a) then p(nome .. ": sem a habilidade com estes cães"); gravar(); return end
        local antes = caes()
        local okA, res = pcall(function() return s:TryActivateAbilityByClass(a:GetClass(), true) end)
        p(string.format("%-9s ativou=%s,%s | antes: %s", nome, tostring(okA), tostring(res), antes))
    elseif passo == 5 and lista[i] then
        p(string.format("%-9s depois: %s", lista[i], caes()))
        gravar()
    end
end)
return "ok"
