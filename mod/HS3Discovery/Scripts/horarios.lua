-- 05/12: horários reais de cada espécie na reserva, lidos do EcoSim (só leitura, funções puras do jogo).
-- EcoSimDataFunctionLibrary: GetFeedingScheduleOfSpecies / GetSleepingScheduleOfSpecies (lista de AnimalTimeInterval
-- com BeginTime/EndTime em DateTime.Ticks) e GetActivityPeriodGameplayTagOfSpecies (Diurnal/Crepuscular/Nocturnal).
-- Sonda dev\sonda_horario5.lua (05/12): veado-de-cauda-branca come 4,38–9,68 e 14,28–19,58; dorme no resto.
-- Grava horarios_<mapa>.json: { ts, nivel, especies = { [etiqueta] = { comer = {{ini, fim}}, dormir = {...}, periodo } } }
-- O main.lua chama a cada 30 s; aqui só recalcula ao trocar de reserva, ao ver espécie nova ou a cada 10 min.
local H = {}
local estado = { nivel = nil, quando = 0, vistas = {}, ultimo = nil }

local function ok(o) return o ~= nil and o:IsValid() end

local function hora(dt)
    local t = dt.Ticks
    if type(t) ~= "number" then t = tonumber(tostring(t)) end
    if not t then return nil end
    return math.floor((t % 864000000000) / 36000000 + 0.5) / 1000      -- horas do dia, 3 casas
end

-- o retorno das funções vem como tabela Lua de LocalUnrealParam (sonda 5): :get() dá o struct
local function intervalos(lista)
    local r = {}
    if type(lista) ~= "table" then return r end
    for _, v in ipairs(lista) do
        pcall(function()
            local s = v
            pcall(function() local g = v:get(); if g ~= nil then s = g end end)
            local a, b = hora(s.BeginTime), hora(s.EndTime)
            if a and b then r[#r + 1] = { a, b } end
        end)
    end
    return r
end

local function nomeEtiqueta(x)
    local n
    pcall(function() n = x.TagName:ToString() end)
    if not n then pcall(function() n = x:get().TagName:ToString() end) end
    return n
end

local function especiesVivas(lib, gs)
    local r = {}
    pcall(function()
        local cont = lib:GetLivingAnimalSpeciesInCurrentWorld(gs)
        pcall(function() local g = cont:get(); if g ~= nil then cont = g end end)
        local tags = cont.GameplayTags
        if type(tags) == "table" then
            for _, t in ipairs(tags) do local n = nomeEtiqueta(t); if n then r[#r + 1] = n end end
        else
            tags:ForEach(function(_, t) local n = nomeEtiqueta(t:get()); if n then r[#r + 1] = n end end)
        end
    end)
    return r
end

function H.exportar(ctx)
    local nivel = ctx.nivel
    if not nivel then return end
    -- espécies dos bichos carregados agora (a lista do jogo pode vir vazia)
    local novas = false
    if estado.nivel ~= nivel then estado = { nivel = nivel, quando = 0, vistas = {}, ultimo = nil } end
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            local t = a.SpeciesTag.TagName:ToString()
            if t and not estado.vistas[t] then estado.vistas[t] = true; novas = true end
        end)
    end
    if not novas and os.time() - estado.quando < 600 then return end
    estado.quando = os.time()

    local lib = StaticFindObject("/Script/HS3AnimalsRuntime.Default__EcoSimDataFunctionLibrary")
    if not ok(lib) then return end
    local gs
    for _, o in ipairs(FindAllOf("GameStateBase") or {}) do
        pcall(function() if ok(o) and not o:GetFullName():find("Default__") then gs = gs or o end end)
    end
    if not ok(gs) then return end
    for _, t in ipairs(especiesVivas(lib, gs)) do estado.vistas[t] = true end

    local especies, n = {}, 0
    for tag in pairs(estado.vistas) do
        local e = {}
        local arg = { TagName = FName(tag) }
        pcall(function() e.comer = intervalos(lib:GetFeedingScheduleOfSpecies(gs, arg)) end)
        pcall(function() e.dormir = intervalos(lib:GetSleepingScheduleOfSpecies(gs, arg)) end)
        pcall(function()
            local p = nomeEtiqueta(lib:GetActivityPeriodGameplayTagOfSpecies(gs, arg))
            if p and p ~= "None" then e.periodo = p:gsub("^Animals%.ActivityPeriod%.", "") end
        end)
        if (e.comer and #e.comer > 0) or (e.dormir and #e.dormir > 0) then
            especies[tag] = e
            n = n + 1
        end
    end
    if n == 0 then return end
    local txt = ctx.json({ ts = os.time(), nivel = nivel, especies = especies })
    -- só regrava quando muda (o ts entra no texto: compara sem ele)
    local sem = ctx.json({ nivel = nivel, especies = especies })
    if sem == estado.ultimo then return end
    estado.ultimo = sem
    local f = io.open(ctx.DIR .. "horarios_" .. nivel .. ".json", "w")
    if f then f:write(txt); f:close() end
    if ctx.log then ctx.log("horários de " .. n .. " espécies gravados (" .. nivel .. ")") end
end

return H
