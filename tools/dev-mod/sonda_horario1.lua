-- Sonda horário 1 (05/12): SÓ LEITURA. Horários reais de cada espécie no EcoSim (EcoSimDataFunctionLibrary,
-- funções puras): GetFeedingScheduleOfSpecies / GetSleepingScheduleOfSpecies (lista) e GetActivityPeriodOfSpecies.
-- Mostra o formato do item da lista (campos do struct) e os valores para as espécies vivas da reserva.
-- Saída: dev\sonda_horario1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_horario1.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local lib = StaticFindObject("/Script/HS3AnimalsRuntime.Default__EcoSimDataFunctionLibrary")
if not ok(lib) then p("biblioteca não achada"); gravar(); return "sem lib" end
local gs
for _, o in ipairs(FindAllOf("GameStateBase") or {}) do
    pcall(function() if ok(o) and not o:GetFullName():find("Default__") then gs = gs or o end end)
end
if not ok(gs) then p("sem GameState"); gravar(); return "sem gs" end
p("GameState:", gs:GetFullName())
-- formato do retorno
pcall(function()
    local fn = StaticFindObject("/Script/HS3AnimalsRuntime.EcoSimDataFunctionLibrary:GetFeedingScheduleOfSpecies")
    fn:ForEachProperty(function(pr)
        local t = pr:GetClass():GetFName():ToString()
        local txt = pr:GetFName():ToString() .. ":" .. t
        pcall(function()
            local inner = pr:GetInner()
            txt = txt .. " de " .. inner:GetClass():GetFName():ToString()
            pcall(function()
                local st = inner:GetStruct()
                local campos = {}
                st:ForEachProperty(function(c) campos[#campos + 1] = c:GetFName():ToString() .. ":" .. c:GetClass():GetFName():ToString() end)
                txt = txt .. " " .. st:GetFName():ToString() .. " {" .. table.concat(campos, ", ") .. "}"
            end)
        end)
        p("parâmetro: " .. txt)
    end)
end)
-- espécies vivas
local tags = {}
pcall(function()
    local cont = lib:GetLivingAnimalSpeciesInCurrentWorld(gs)
    cont.GameplayTags:ForEach(function(_, t) tags[#tags + 1] = t:get().TagName:ToString() end)
end)
p("espécies vivas:", #tags)
local function lista(arr)
    local r = {}
    pcall(function()
        arr:ForEach(function(_, e)
            local v = e:get()
            if type(v) == "number" then r[#r + 1] = tostring(v); return end
            local campos = {}
            for _, k in ipairs({ "Start", "End", "Min", "Max", "StartHour", "EndHour", "From", "To", "X", "Y", "LowerBound", "UpperBound", "Begin", "Finish" }) do
                pcall(function()
                    local x = v[k]
                    if type(x) == "number" then campos[#campos + 1] = k .. "=" .. string.format("%.2f", x)
                    elseif type(x) == "userdata" then
                        pcall(function() campos[#campos + 1] = k .. "=" .. string.format("%.2f", x.Value) .. "(" .. tostring(x.Type) .. ")" end)
                    end
                end)
            end
            r[#r + 1] = "{" .. table.concat(campos, " ") .. "}"
        end)
    end)
    return table.concat(r, " ")
end
for _, tg in ipairs(tags) do
    local linha = tg
    pcall(function() linha = linha .. " | comer: " .. lista(lib:GetFeedingScheduleOfSpecies(gs, { TagName = FName(tg) })) end)
    pcall(function() linha = linha .. " | dormir: " .. lista(lib:GetSleepingScheduleOfSpecies(gs, { TagName = FName(tg) })) end)
    pcall(function() linha = linha .. " | período: " .. tostring(lib:GetActivityPeriodOfSpecies(gs, { TagName = FName(tg) })) end)
    p(linha)
end
gravar()
return "ok"
