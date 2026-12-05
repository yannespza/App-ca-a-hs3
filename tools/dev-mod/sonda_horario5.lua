-- Sonda horário 5 (05/12): o item é userdata sem .BeginTime direto; tenta :get(), tostring e type(). Base 4: a 3 mostrou que o retorno é tabela Lua; aqui despeja as chaves do item. Base: a 2 voltou listas vazias; aqui trata retorno como tabela Lua ou TArray, conta itens
-- e converte Ticks (DateTime) em hora do dia; pede também a etiqueta do período. Base: Sonda horário 2 (05/12): SÓ LEITURA. Formato de AnimalTimeInterval.BeginTime/EndTime (campos do struct) e os
-- horários de comer/dormir/período das espécies dos bichos carregados + lista fixa do Colorado.
-- Saída: dev\sonda_horario5.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_horario5.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local lib = StaticFindObject("/Script/HS3AnimalsRuntime.Default__EcoSimDataFunctionLibrary")
local gs
for _, o in ipairs(FindAllOf("GameStateBase") or {}) do
    pcall(function() if ok(o) and not o:GetFullName():find("Default__") then gs = gs or o end end)
end
-- campos do struct do horário
local campos = {}
pcall(function()
    local st = StaticFindObject("/Script/HS3AnimalsRuntime.AnimalTimeInterval")
    st:ForEachProperty(function(c)
        local txt = c:GetFName():ToString() .. ":" .. c:GetClass():GetFName():ToString()
        pcall(function()
            local s2 = c:GetStruct()
            local sub = {}
            s2:ForEachProperty(function(d) sub[#sub + 1] = d:GetFName():ToString() .. ":" .. d:GetClass():GetFName():ToString() end)
            txt = txt .. " " .. s2:GetFullName() .. " {" .. table.concat(sub, ", ") .. "}"
            if #campos == 0 then for _, x in ipairs(sub) do campos[#campos + 1] = x:match("^([^:]+)") end end
        end)
        p("campo: " .. txt)
    end)
end)
local function valor(t)
    local r = {}
    for _, k in ipairs(campos) do
        pcall(function()
            local x = t[k]
            if type(x) == "number" or type(x) == "boolean" then r[#r + 1] = k .. "=" .. tostring(x) end
        end)
    end
    return table.concat(r, ",")
end
local function despejar(v, nivel)
    nivel = nivel or 0
    if nivel > 3 then return "..." end
    if type(v) == "table" then
        local r = {}
        for k, x in pairs(v) do r[#r + 1] = tostring(k) .. "=" .. despejar(x, nivel + 1) end
        return "{" .. table.concat(r, " ") .. "}"
    elseif type(v) == "userdata" then
        local r = {}
        for _, k in ipairs({ "BeginTime", "EndTime", "Ticks" }) do
            pcall(function() local x = v[k]; if x ~= nil then r[#r + 1] = k .. "=" .. despejar(x, nivel + 1) end end)
        end
        return "<ud " .. table.concat(r, " ") .. ">"
    end
    return tostring(v)
end
local function hora(dt)
    local t = type(dt) == "table" and (dt.Ticks or dt.ticks) or dt.Ticks
    if type(t) ~= "number" then t = tonumber(tostring(t)) end
    if not t then return "?" end
    return string.format("%.2f", (t % 864000000000) / 36000000000)
end
local function lista(arr)
    local r = {}
    local itens = {}
    if type(arr) == "table" then
        for _, v in ipairs(arr) do itens[#itens + 1] = v end
    else
        pcall(function() arr:ForEach(function(_, e) itens[#itens + 1] = e:get() end) end)
    end
    for i, v in ipairs(itens) do
        if i == 1 then
            local info = { "tostring=" .. tostring(v) }
            pcall(function() info[#info + 1] = "type()=" .. tostring(v:type()) end)
            pcall(function() local g = v:get(); info[#info + 1] = "get=" .. tostring(g) .. " " .. despejar(g) end)
            pcall(function() local mt = getmetatable(v); if mt then for k in pairs(mt) do info[#info + 1] = "mt." .. tostring(k) end end end)
            r[#r + 1] = "item1[" .. table.concat(info, " ") .. "]"
        end
        pcall(function() local g = v:get(); if g ~= nil then v = g end end)
        local okH, txt = pcall(function()
            local b = v.BeginTime or v[1]
            local e = v.EndTime or v[2]
            return hora(b) .. "-" .. hora(e)
        end)
        r[#r + 1] = okH and txt or ("erro " .. tostring(txt):sub(-60))
    end
    return "(" .. type(arr) .. ", " .. #itens .. ") " .. table.concat(r, " ")
end
local tags, visto = {}, {}
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        local t = a.SpeciesTag.TagName:ToString()
        if not visto[t] then visto[t] = true; tags[#tags + 1] = t end
    end)
end
for _, t in ipairs({ "Animals.Types.Fox.Red", "Animals.Types.Bear.Black", "Animals.Types.Elk", "Animals.Types.Deer.WhiteTail.Colorado",
    "Animals.Types.Deer.MountainMule", "Animals.Types.Canine.Coyote", "Animals.Types.Wolf.Gray", "Animals.Types.Bison.American.Plains" }) do
    if not visto[t] then visto[t] = true; tags[#tags + 1] = t end
end
for _, tg in ipairs(tags) do
    local linha = tg
    pcall(function() linha = linha .. " | comer: " .. lista(lib:GetFeedingScheduleOfSpecies(gs, { TagName = FName(tg) })) end)
    pcall(function() linha = linha .. " | dormir: " .. lista(lib:GetSleepingScheduleOfSpecies(gs, { TagName = FName(tg) })) end)
    pcall(function() linha = linha .. " | período: " .. tostring(lib:GetActivityPeriodOfSpecies(gs, { TagName = FName(tg) })) end)
    pcall(function() linha = linha .. " " .. lib:GetActivityPeriodGameplayTagOfSpecies(gs, { TagName = FName(tg) }).TagName:ToString() end)
    pcall(function() linha = linha .. " | na reserva: " .. tostring(lib:IsLivingAnimalSpeciesInCurrentWorld(gs, { TagName = FName(tg) })) end)
    p(linha)
end
gravar()
return "ok"
