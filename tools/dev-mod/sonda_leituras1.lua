-- Sonda leituras 1 (08/12): SÓ LEITURA. O que mais dá para ler do jogo e conferir as leituras de hoje.
-- 1) ambiente (vento: força? temperatura? lua?), 2) atributos do caçador, 3) um bicho grande perto: campos e
-- componentes, 4) classes nativas com nomes de sistemas que ainda não lemos. Só lê número, verdadeiro/falso, nome e
-- texto; campo de objeto, lista ou "soft" aparece só pelo nome. Saída: dev\sonda_leituras1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_leituras1.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function tipo(pr) local t = "?" pcall(function() t = pr:GetClass():GetFName():ToString() end) return t end
local SIMPLES = { FloatProperty = true, DoubleProperty = true, IntProperty = true, BoolProperty = true, ByteProperty = true,
    Int64Property = true, UInt32Property = true, NameProperty = true, StrProperty = true, Int8Property = true, UInt16Property = true }

-- campos de um objeto: nome:tipo e o valor quando o tipo é simples (ou atributo de jogo / vetor)
local function campos(obj, cls, prefixo, max)
    local n = 0
    pcall(function() cls:ForEachProperty(function(pr)
        n = n + 1
        if max and n > max then return end
        local nome, t = pr:GetFName():ToString(), tipo(pr)
        local txt = ""
        if SIMPLES[t] then
            pcall(function()
                local v = obj[nome]
                if type(v) == "userdata" then v = v:ToString() end
                txt = " = " .. tostring(v)
            end)
        elseif t == "StructProperty" then
            local sn = ""
            pcall(function() sn = pr:GetStruct():GetFName():ToString() end)
            txt = " {" .. sn .. "}"
            if sn == "GameplayAttributeData" then
                pcall(function() local v = obj[nome]; txt = txt .. string.format(" = %.3f (base %.3f)", v.CurrentValue, v.BaseValue) end)
            elseif sn == "Vector" or sn == "Vector2D" then
                pcall(function() local v = obj[nome]; txt = txt .. string.format(" = (%.1f, %.1f)", v.X, v.Y) end)
            elseif sn == "GameplayTag" then
                pcall(function() txt = txt .. " = " .. obj[nome].TagName:ToString() end)
            end
        elseif t == "ObjectProperty" then
            pcall(function() local v = obj[nome]; if ok(v) then txt = " -> " .. v:GetClass():GetFName():ToString() end end)
        end
        p(prefixo .. nome .. ":" .. t .. txt)
    end) end)
end
local function cadeia(obj, niveis, max)
    local cls
    pcall(function() cls = obj:GetClass() end)
    local n = 0
    while ok(cls) and n < (niveis or 4) do
        local nome = cls:GetFName():ToString()
        if nome == "Object" or nome == "ActorComponent" or nome == "Actor" or nome == "Pawn" or nome == "Character" then break end
        p("  CLASSE " .. cls:GetFullName())
        campos(obj, cls, "     ", max)
        local sup
        pcall(function() sup = cls:GetSuperStruct() end)
        cls = sup
        n = n + 1
    end
end

p("== 1. ambiente (EnvironmentManagerComponent)")
pcall(function()
    local env = FindFirstOf("EnvironmentManagerComponent")
    if ok(env) then cadeia(env, 3) else p("  não achado") end
end)

p("== 2. atributos do caçador")
for _, nome in ipairs({ "HS3CharacterAttributeSet", "HS3AttributeSet_Detection", "HS3AttributeSet_Scope", "HS3AttributeSet_Health",
    "HS3AttributeSet_Stamina", "HS3HealthSet", "LyraHealthSet", "HS3AttributeSet_Movement" }) do
    pcall(function()
        local lista = FindAllOf(nome) or {}
        p("  " .. nome .. ": " .. #lista)
        local feito = 0
        for _, o in ipairs(lista) do
            if ok(o) and feito < 1 and not o:GetFullName():find("Default__") then
                feito = feito + 1
                p("   de " .. o:GetFullName())
                cadeia(o, 2)
            end
        end
    end)
end

p("== 3. um bicho grande perto")
pcall(function()
    local eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation()
    local melhor, md
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            local esp = a.SpeciesTag.TagName:ToString()
            if esp:find("Bird") or esp:find("Rabbit") or esp:find("Hare") then return end
            local l = a:K2_GetActorLocation()
            local d = (l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2
            if not md or d < md then melhor, md = a, d end
        end)
    end
    if not melhor then p("  nenhum bicho grande carregado") return end
    p("  " .. melhor:GetFullName() .. " a " .. math.floor(math.sqrt(md) / 100) .. " m")
    cadeia(melhor, 4, 140)
    p("  -- componentes do bicho (campos simples)")
    local vistos = {}
    local cls = melhor:GetClass()
    local n = 0
    while ok(cls) and n < 5 do
        pcall(function() cls:ForEachProperty(function(pr)
            if tipo(pr) ~= "ObjectProperty" then return end
            local nome = pr:GetFName():ToString()
            pcall(function()
                local c = melhor[nome]
                if not ok(c) or vistos[nome] then return end
                local cn = c:GetClass():GetFName():ToString()
                local l = (nome .. cn):lower()
                if l:find("behav") or l:find("need") or l:find("health") or l:find("attrib") or l:find("sense") or l:find("percep")
                    or l:find("wound") or l:find("blood") or l:find("stamina") or l:find("herd") or l:find("ecosim") or l:find("trophy") then
                    vistos[nome] = true
                    p("   COMPONENTE " .. nome .. " -> " .. cn)
                    cadeia(c, 2, 90)
                end
            end)
        end) end)
        local sup
        pcall(function() sup = cls:GetSuperStruct() end)
        cls = sup
        n = n + 1
    end
end)

p("== 4. classes nativas de sistemas que ainda não lemos")
local chaves = { "scoring", "vehicle", "need", "trophy", "stamina", "wound", "blood", "scent", "noise", "track", "weather",
    "moon", "temperature", "decoy", "lure", "feeder", "bait", "harvest", "quickhunt", "challenge", "achievement", "stat" }
local achadas = {}
ForEachUObject(function(obj)
    pcall(function()
        if obj:GetClass():GetFName():ToString() ~= "Class" then return end
        local fn = obj:GetFullName()
        if not fn:find("^Class /Script/HS3") and not fn:find("^Class /Script/NSG") and not fn:find("^Class /Script/EcoSim") then return end
        local l = obj:GetFName():ToString():lower()
        for _, k in ipairs(chaves) do
            if l:find(k) then achadas[#achadas + 1] = fn; return end
        end
    end)
end)
table.sort(achadas)
for i, fn in ipairs(achadas) do if i <= 260 then p("  " .. fn) end end
p("  total: " .. #achadas)
gravar()
return #out .. " linhas"
