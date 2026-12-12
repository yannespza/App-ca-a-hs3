-- Sonda acuar 5 (12/12). SÓ LEITURA. Árvores de comportamento carregadas (BehaviorTree) e qualquer nó com
-- bOnlyBayableAnimalSpecies / AnimalSpecies que já esteja na memória.
-- Saída: dev\sonda_acuar5.txt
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
p("sonda_acuar5", os.date())
pcall(function()
    local l = FindAllOf("BehaviorTree") or {}
    p("BehaviorTree: " .. #l)
    for _, b in ipairs(l) do if ok(b) then p("  " .. b:GetFullName()) end end
end)
for _, classe in ipairs({ "BTTask_FindNearestTrail", "BTTask_FindAnimal", "BTTask_FindNextTrackAlongTrail", "BTService_SetBayingTarget",
    "BTDecorator_DidBayingTrackTimeFinish", "EnvQueryTest_BayingLocations" }) do
    pcall(function()
        local l = FindAllOf(classe) or {}
        p(classe .. ": " .. #l)
        for _, n in ipairs(l) do
            if ok(n) then
                local x = ""
                pcall(function() x = x .. " soAcuaveis=" .. tostring(n.bOnlyBayableAnimalSpecies) end)
                pcall(function() x = x .. " espécies=[" .. tags(n.AnimalSpecies) .. "]" end)
                p("  " .. n:GetFullName() .. x)
            end
        end
    end)
end
local f = io.open(DIR .. "dev\\sonda_acuar5.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
