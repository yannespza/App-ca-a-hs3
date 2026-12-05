-- Sonda chamado 4 (05/12): SÓ LEITURA. O chamador é HS3LureInstance (/Script/HS3WeaponsRuntime: DetectionRadiusMeter,
-- DurationSeconds, ProbabilityOfSuccess, AnimalTags, AnimalGender...) sem função própria. Quem recebe o atrativo?
-- Lista as classes dos pacotes C++ do HS3WeaponsRuntime e do EcoSim (achado pelo componente de um bicho vivo);
-- as que falam de atrair/estímulo/som saem com funções e parâmetros. Uma passada única por ForEachUObject.
-- Saída: dev\sonda_chamado4.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado4.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end

local function funcoes(cls)
    local fns = {}
    pcall(function() cls:ForEachFunction(function(f)
        local ps = {}
        pcall(function() f:ForEachProperty(function(pr)
            local t = ""
            pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
            ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
        end) end)
        fns[#fns + 1] = f:GetFName():ToString() .. "(" .. table.concat(ps, " ") .. ")"
    end) end)
    return fns
end

-- pacotes a varrer
local pacotes = {}
local function addPacote(obj, rotulo)
    if not ok(obj) then return end
    local okA, addr = pcall(function() return obj:GetAddress() end)
    if okA and addr then pacotes[addr] = { nome = obj:GetFullName(), rotulo = rotulo, classes = {} } end
end
addPacote(StaticFindObject("/Script/HS3WeaponsRuntime"), "armas")
pcall(function()
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        if ok(a) then
            addPacote(a.EcoSimAnimalComp:GetClass():GetOuter(), "ecosim (componente do bicho)")
            addPacote(a.AnimalBehaviourComp:GetClass():GetOuter(), "comportamento do bicho")
            addPacote(a:GetController():GetClass():GetOuter(), "controlador do bicho")
            break
        end
    end
end)
for _, pk in pairs(pacotes) do p("pacote: " .. pk.nome .. " (" .. pk.rotulo .. ")") end
if not ForEachUObject then p("ForEachUObject não existe nesta versão do UE4SS"); gravar(); return "sem ForEachUObject" end

local t0 = os.clock()
local total = 0
ForEachUObject(function(obj)
    total = total + 1
    local okO, outer = pcall(function() return obj:GetOuter() end)
    if not okO or not outer then return end
    local okA, addr = pcall(function() return outer:GetAddress() end)
    if not okA then return end
    local pk = pacotes[addr]
    if pk then
        local okC, tipo = pcall(function() return obj:GetClass():GetFName():ToString() end)
        if okC and tipo == "Class" then pk.classes[#pk.classes + 1] = obj end
    end
end)
p(string.format("objetos varridos: %d em %.1f s", total, os.clock() - t0))

local CHAVES = { "Lure", "Stimul", "Call", "Attract", "Noise", "Sound", "Disturb", "Scent", "Lure", "Decoy", "Event",
    "Subsystem", "Manager", "Library", "Statics", "Herd", "Group", "Zone", "Need", "Planner", "Interest" }
for _, pk in pairs(pacotes) do
    p("")
    p("== " .. pk.nome .. ": " .. #pk.classes .. " classes")
    local nomes = {}
    for _, c in ipairs(pk.classes) do pcall(function() nomes[#nomes + 1] = c:GetFName():ToString() end) end
    p("  " .. table.concat(nomes, ", "))
    for _, c in ipairs(pk.classes) do
        pcall(function()
            local nome = c:GetFName():ToString()
            for _, k in ipairs(CHAVES) do
                if nome:find(k) then
                    local fns = funcoes(c)
                    if #fns > 0 then p("  * " .. nome .. ": " .. table.concat(fns, ", "):sub(1, 2500)) end
                    return
                end
            end
        end)
    end
end
gravar()
return "ok"
