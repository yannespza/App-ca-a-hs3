-- Sonda leituras 2 (08/12): SÓ LEITURA. Instâncias vivas dos sistemas achados na sonda 1.
-- 1) ambiente (vento: força? temperatura? lua?), 2) atributos do caçador, 3) um bicho grande perto: campos e
-- componentes, 4) classes nativas com nomes de sistemas que ainda não lemos. Só lê número, verdadeiro/falso, nome e
-- texto; campo de objeto, lista ou "soft" aparece só pelo nome. Saída: dev\sonda_leituras2.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_leituras2.txt", "w")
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


-- campos simples de um struct (1 nível)
local function struct(obj, nome, prefixo)
    pcall(function()
        local def
        obj:GetClass():ForEachProperty(function(pr) if pr:GetFName():ToString() == nome then def = pr:GetStruct() end end)
        if not def then p(prefixo .. nome .. ": struct não achado") return end
        local v = obj[nome]
        p(prefixo .. nome .. " {" .. def:GetFName():ToString() .. "}")
        def:ForEachProperty(function(c)
            local cn, t = c:GetFName():ToString(), tipo(c)
            local txt = ""
            if SIMPLES[t] then pcall(function() local x = v[cn]; if type(x) == "userdata" then x = x:ToString() end; txt = " = " .. tostring(x) end) end
            if t == "StructProperty" then pcall(function() txt = " {" .. c:GetStruct():GetFName():ToString() .. "}" end) end
            p(prefixo .. "   " .. cn .. ":" .. t .. txt)
        end)
    end)
end

p("== 1. contexto do clima (temperatura?)")
pcall(function()
    local env = FindFirstOf("EnvironmentManagerComponent")
    if not ok(env) then p("  sem ambiente") return end
    struct(env, "CurrentWeatherContext", "  ")
    pcall(function()
        local w = env.CurrentWeatherCondition
        if ok(w) then p("  condição: " .. w:GetFullName()); cadeia(w, 2, 60) end
    end)
    pcall(function() local d = env.LevelWeatherDataAsset; if ok(d) then p("  dados do nível: " .. d:GetFullName()); cadeia(d, 1, 40) end end)
end)

p("== 2. instâncias vivas")
local function vivos(nome, quantos, niveis, max)
    pcall(function()
        local lista = FindAllOf(nome) or {}
        local reais = {}
        for _, o in ipairs(lista) do if ok(o) and not o:GetFullName():find("Default__") then reais[#reais + 1] = o end end
        p("  " .. nome .. ": " .. #reais)
        for i = 1, math.min(quantos or 1, #reais) do
            local o = reais[i]
            p("   [" .. i .. "] " .. o:GetFullName())
            pcall(function() local l = o:K2_GetActorLocation(); p(string.format("       posição (%.0f, %.0f, %.0f)", l.X, l.Y, l.Z)) end)
            pcall(function() local d = o:GetOwner(); if ok(d) then local l = d:K2_GetActorLocation(); p(string.format("       dono %s em (%.0f, %.0f, %.0f)", d:GetClass():GetFName():ToString(), l.X, l.Y, l.Z)) end end)
            cadeia(o, niveis or 2, max or 60)
        end
    end)
end
vivos("HS3AnimalBloodTrail", 2, 2, 50)
vivos("HS3AnimalTracksActor", 2, 2, 50)
vivos("AnimalTrackClueComponent", 1, 1, 40)
vivos("ScentNavigationActorComponent", 1, 2, 40)
vivos("HS3ChaosVehicleHealthComponent", 1, 2, 50)
vivos("HS3VehicleDamageComponent", 1, 1, 40)
vivos("HS3WheeledVehiclePawn", 1, 1, 50)
vivos("HS3BaseDecoy", 2, 2, 40)
vivos("HS3DecoyComponent", 1, 1, 40)
vivos("HS3LureInstance", 2, 2, 40)
vivos("HS3PlayerStateComponent_PlaceableItemManager", 1, 1, 40)
vivos("ScoringDefinitionAsset", 2, 1, 60)
vivos("EcoSimStats_AnimalComponent", 1, 1, 60)
vivos("EcoSimStats_ControllerComponent", 1, 1, 60)
vivos("HS3BulletStatDisplay", 1, 1, 60)
vivos("HS3StatsEntry", 2, 1, 40)
vivos("AchievementManagerSubsystem", 1, 1, 40)
vivos("LevelingPlayerStateComponent", 1, 1, 40)
vivos("HS3PlayerControllerComponent_MissionBagTracker", 1, 1, 40)
vivos("HS3QuickHuntSaveChunk", 1, 1, 40)
vivos("HS3VehicleSaveSlotChunk", 1, 1, 40)
vivos("HS3AnimalTracksEventDataSaveSlotChunk", 1, 1, 40)

p("== 3. um bicho perto (qualquer um que não seja ave)")
pcall(function()
    local eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation()
    local melhor, md, total = nil, nil, 0
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            total = total + 1
            local esp = a.SpeciesTag.TagName:ToString()
            if esp:find("Bird") then return end
            local l = a:K2_GetActorLocation()
            local d = (l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2
            if not md or d < md then melhor, md = a, d end
        end)
    end
    p("  bichos carregados: " .. total)
    if not melhor then p("  nenhum (fora aves)") return end
    p("  " .. melhor:GetFullName() .. " a " .. math.floor(math.sqrt(md) / 100) .. " m")
    cadeia(melhor, 4, 150)
    p("  -- componentes do bicho")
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
                    or l:find("wound") or l:find("blood") or l:find("stamina") or l:find("herd") or l:find("ecosim") or l:find("trophy")
                    or l:find("stat") or l:find("track") or l:find("scor") then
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
gravar()
return #out .. " linhas"
