-- Sonda acuar 4 (12/12). SÓ LEITURA. HuntingTypeTag e AnimalBehaviour de cada espécie, e todas as propriedades de
-- DA_CompanionSettings (para achar o elo tipo de caça -> tipo de animal do cão).
-- Saída: dev\sonda_acuar4.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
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

p("sonda_acuar4", os.date())
pcall(function()
    for _, e in ipairs(FindAllOf("SpeciesDefinitionDataAsset") or {}) do
        if ok(e) then
            local linha = { e:GetFName():ToString() }
            pcall(function() linha[#linha + 1] = "espécie=" .. valor(e.CreatureTag) end)
            pcall(function() linha[#linha + 1] = "caça=" .. valor(e.HuntingTypeTag) end)
            pcall(function() linha[#linha + 1] = "comportamento=" .. valor(e.AnimalBehaviour) end)
            p(table.concat(linha, " "))
        end
    end
end)
pcall(function()
    local s = FindFirstOf("CompanionSettings")
    if ok(s) then
        local l = {}
        local cls = s:GetClass()
        while cls and cls:IsValid() do
            cls:ForEachProperty(function(pr) l[#l + 1] = pr:GetFName():ToString() end)
            cls = cls:GetSuperStruct()
        end
        p("CompanionSettings (" .. #l .. "): " .. table.concat(l, ", "))
        for _, n in ipairs(l) do
            local ln = n:lower()
            if ln:find("tag") or ln:find("type") or ln:find("animal") or ln:find("bay") then
                pcall(function() p("  " .. n .. " = " .. valor(s[n])) end)
            end
        end
    end
end)
local f = io.open(DIR .. "dev\\sonda_acuar4.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
