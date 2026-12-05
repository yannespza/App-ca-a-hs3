-- Sonda chamado 5 (05/12): SÓ LEITURA. Formato (funções com parâmetros + campos com tipo) das classes C++ que podem
-- levar o bicho a um ponto: comportamento forçado (ControllerBehaviourComponent.ForcedBehaviour), comportamentos de
-- "andar até alvo", interface do caçador no EcoSim, passo de tutorial "Atrair animal". E as ações do chamador de veado.
-- Saída: dev\sonda_chamado5.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado5.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end

local function forma(caminho)
    local cls
    pcall(function() cls = StaticFindObject(caminho) end)
    if not ok(cls) then p("-- " .. caminho .. ": não achada"); return end
    local n = 0
    while ok(cls) and n < 4 do
        local nome = cls:GetFName():ToString()
        if nome == "Object" or nome == "ActorComponent" or nome == "Actor" then break end
        local fns, cs = {}, {}
        pcall(function() cls:ForEachFunction(function(f)
            local ps = {}
            pcall(function() f:ForEachProperty(function(pr)
                local t = ""
                pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
                ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
            end) end)
            fns[#fns + 1] = f:GetFName():ToString() .. "(" .. table.concat(ps, " ") .. ")"
        end) end)
        pcall(function() cls:ForEachProperty(function(pr)
            local t = ""
            pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
            cs[#cs + 1] = pr:GetFName():ToString() .. ":" .. t
        end) end)
        p("== " .. nome .. (n > 0 and " (mãe)" or ""))
        if #fns > 0 then p("   funções: " .. table.concat(fns, ", ")) end
        if #cs > 0 then p("   campos: " .. table.concat(cs, ", ")) end
        local sup
        pcall(function() sup = cls:GetSuperStruct() end)
        cls = sup
        n = n + 1
    end
end

local A = "/Script/HS3AnimalsRuntime."
for _, n in ipairs({ "ControllerBehaviourComponent", "AnimalBehaviourPlanner", "WalkToTargetBehaviour", "WalkToEcoSimTargetBehaviour",
    "TimedWalkToEcoSimTargetBehaviour", "WalkToEQSTargetBehaviour", "WalkToRandomPointInRangeBehaviour",
    "HunterInterfaceComponent", "AnimalInterfaceComponent", "EcoSimGameStateComponent", "HS3TutorialStep_AttractAnimal",
    "HS3EcoSimScenario" }) do
    forma(A .. n)
end
forma("/Script/HS3WeaponsRuntime.HS3LuringGearWidget")

-- ações do chamador de veado (objeto modelo)
pcall(function()
    local cdo = StaticFindObject("/HS3Weapons/Gear/Callers/Caller_Deer/Data/B_CallerInstance_Deer.Default__B_CallerInstance_Deer_C")
    local n = 0
    cdo.Actions:ForEach(function(_, e)
        n = n + 1
        local v = e:get()
        local txt = "?"
        pcall(function() if ok(v) then txt = v:GetFullName() end end)
        p("ação " .. n .. " do chamador: " .. txt)
    end)
    p("ações do chamador:", n)
end)
-- quem está com comportamento forçado agora (bichos carregados)
pcall(function()
    local c = 0
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            local fb = a:GetController().ControllerBehaviourComponent.ForcedBehaviour
            if ok(fb) then c = c + 1; p("forçado: " .. a.SpeciesTag.TagName:ToString() .. " -> " .. fb:GetFullName()) end
        end)
    end
    p("bichos com comportamento forçado agora:", c)
end)
gravar()
return "ok"
