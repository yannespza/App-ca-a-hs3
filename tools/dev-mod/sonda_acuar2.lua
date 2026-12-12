-- Sonda acuar 2 (12/12; usuário: "veja quais espécies aceitam o comando Acuar"). SÓ LEITURA.
-- 1) DA_CompanionSettings.DogTypeResponses: para cada tipo de cão, a reação a cada tipo de animal
--    (ECompanionAnimalType 0 ave voando, 1 ave de ninho, 2 toca, 3 ave andando, 4 caça grande, 5 caça grande brava,
--    6 predador; reação 8 = ChaseAndBay).
-- 2) nós da árvore do acuar já carregados (BTTask_FindNearestTrail/FindAnimal): AnimalSpecies e bOnlyBayableAnimalSpecies.
-- 3) definição de cada espécie: propriedades com Companion/Bay/Dog no nome, e os valores.
-- Saída: dev\sonda_acuar2.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function tags(cont)
    local l = {}
    pcall(function() cont.GameplayTags:ForEach(function(_, t) l[#l + 1] = t:get().TagName:ToString() end) end)
    return table.concat(l, ", ")
end
local function props(obj, filtro)
    local l = {}
    pcall(function()
        local cls = obj:GetClass()
        while cls and cls:IsValid() do
            cls:ForEachProperty(function(pr)
                local n = pr:GetFName():ToString()
                if not filtro or n:lower():find(filtro) then l[#l + 1] = n end
            end)
            cls = cls:GetSuperStruct()
        end
    end)
    return l
end

p("sonda_acuar2", os.date())

-- 1) reações de cada tipo de cão
pcall(function()
    for _, s in ipairs(FindAllOf("CompanionSettings") or {}) do
        if ok(s) then
            p("CompanionSettings " .. s:GetFullName())
            local okM, erroM = pcall(function()
                s.DogTypeResponses:ForEach(function(k, v)
                    local cao = "?"
                    pcall(function() cao = k:get().TagName:ToString() end)
                    local linha = { "  cão " .. cao .. ":" }
                    pcall(function()
                        v:get().AnimalTypeResponses:ForEach(function(k2, v2)
                            local r = v2:get()
                            local tipo = "?"
                            pcall(function() tipo = tostring(k2:get()) end)
                            linha[#linha + 1] = string.format("tipo%s=[faro %.0f:%s vista %.0f:%s perto %.0f:%s]", tipo,
                                r.ScentDistance, tostring(r.ScentDistanceResponse), r.VisibilityDistance, tostring(r.VisibilityDistanceResponse),
                                r.CloseDistance, tostring(r.CloseDistanceResponse))
                        end)
                    end)
                    p(table.concat(linha, " "))
                end)
            end)
            if not okM then p("  DogTypeResponses erro: " .. tostring(erroM)) end
            pcall(function() p("  RetrievableAnimalTags: " .. tags(s.RetrievableAnimalTags)) end)
        end
    end
end)

-- 2) nós da árvore do acuar
for _, classe in ipairs({ "BTTask_FindNearestTrail", "BTTask_FindAnimal", "BTTask_FindAnimalBush" }) do
    pcall(function()
        local l = FindAllOf(classe) or {}
        p(classe .. ": " .. #l)
        for _, n in ipairs(l) do
            if ok(n) then
                local extra = ""
                pcall(function() extra = " soAcuaveis=" .. tostring(n.bOnlyBayableAnimalSpecies) end)
                pcall(function() extra = extra .. " vivos=" .. tostring(n.bIncludeLivingAnimals) .. " mortos=" .. tostring(n.bIncludeDeadAnimals) end)
                p("  " .. n:GetFullName() .. extra .. " espécies=[" .. tags(n.AnimalSpecies) .. "]")
            end
        end
    end)
end

-- 3) definição das espécies
pcall(function()
    local l = FindAllOf("SpeciesDefinitionDataAsset") or {}
    p("SpeciesDefinitionDataAsset: " .. #l)
    local nomes = {}
    for _, f in ipairs({ "compan", "bay", "dog", "hound" }) do
        for _, n in ipairs(l[1] and props(l[1], f) or {}) do nomes[n] = true end
    end
    local lista = {}
    for n in pairs(nomes) do lista[#lista + 1] = n end
    table.sort(lista)
    p("  propriedades: " .. table.concat(lista, ", "))
    for _, e in ipairs(l) do
        if ok(e) then
            local linha = { "  " .. e:GetFName():ToString() }
            pcall(function() linha[#linha + 1] = "tag=" .. e.AnimalTag.TagName:ToString() end)
            for _, n in ipairs(lista) do
                pcall(function()
                    local v = e[n]
                    if type(v) == "userdata" then
                        local t = tags(v)
                        if t ~= "" then v = "[" .. t .. "]" else pcall(function() v = v:ToString() end) end
                    end
                    linha[#linha + 1] = n .. "=" .. tostring(v)
                end)
            end
            p(table.concat(linha, " "))
        end
    end
end)

local f = io.open(DIR .. "dev\\sonda_acuar2.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
