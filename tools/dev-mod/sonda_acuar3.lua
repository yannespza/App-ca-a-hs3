-- Sonda acuar 3 (12/12). SÓ LEITURA. Onde o jogo diz o tipo de cada espécie para os cães (ECompanionAnimalType:
-- 0 ave voando, 1 ave de ninho, 2 toca, 3 ave andando, 4 caça grande, 5 caça grande brava, 6 predador).
-- 1) todas as propriedades de uma definição de espécie; 2) propriedades dos animais vivos com Compan/Type/Categ/Bay
-- no nome, e os valores por espécie (um animal de cada).
-- Saída: dev\sonda_acuar3.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function props(obj)
    local l, erro = {}, nil
    local okP, e = pcall(function()
        local cls = obj:GetClass()
        while cls and cls:IsValid() do
            cls:ForEachProperty(function(pr) l[#l + 1] = pr:GetFName():ToString() end)
            cls = cls:GetSuperStruct()
        end
    end)
    if not okP then erro = tostring(e) end
    return l, erro
end
local function valor(v)
    if type(v) ~= "userdata" then return tostring(v) end
    local s
    pcall(function() s = v.TagName:ToString() end)
    if s then return s end
    pcall(function()
        local l = {}
        v.GameplayTags:ForEach(function(_, t) l[#l + 1] = t:get().TagName:ToString() end)
        s = "[" .. table.concat(l, ", ") .. "]"
    end)
    if s then return s end
    pcall(function() s = v:GetFullName() end)
    return s or "?"
end

p("sonda_acuar3", os.date())
pcall(function()
    local e = (FindAllOf("SpeciesDefinitionDataAsset") or {})[1]
    if ok(e) then
        local l, erro = props(e)
        p("espécie " .. e:GetFName():ToString() .. " (" .. #l .. " propriedades" .. (erro and (", erro " .. erro) or "") .. "): " .. table.concat(l, ", "))
    end
end)

local vistos, n = {}, 0
pcall(function()
    local lista = FindAllOf("AnimalCharacter") or {}
    p("animais vivos: " .. #lista)
    local nomes
    for _, a in ipairs(lista) do
        if ok(a) and not a:GetFullName():find("Default__", 1, true) then
            if not nomes then
                local todas, erro = props(a)
                p("propriedades do animal (" .. #todas .. (erro and (", erro " .. erro) or "") .. ")")
                nomes = {}
                for _, x in ipairs(todas) do
                    local lx = x:lower()
                    if lx:find("compan") or lx:find("type") or lx:find("categ") or lx:find("bay") or lx:find("dog") or lx:find("species") then nomes[#nomes + 1] = x end
                end
                p("  com Compan/Type/Categ/Bay/Dog/Species: " .. table.concat(nomes, ", "))
            end
            local cls = a:GetClass():GetFName():ToString()
            local chave = cls:gsub("_[%w]*Male.*", ""):gsub("_[%w]*Female.*", ""):gsub("_Young.*", "")
            if not vistos[chave] and n < 60 then
                vistos[chave] = true
                n = n + 1
                local linha = { cls .. ":" }
                for _, x in ipairs(nomes) do pcall(function() linha[#linha + 1] = x .. "=" .. valor(a[x]) end) end
                p("  " .. table.concat(linha, " "))
            end
        end
    end
end)

local f = io.open(DIR .. "dev\\sonda_acuar3.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
