-- Sonda pequenos 2 (14/12): SÓ LEITURA. Perto de uma colônia de cão-da-pradaria / tocas de coelho.
-- 1) nomes dos estados de comportamento (BehaviourStateEnum de cada espécie pequena);
-- 2) bichos pequenos carregados: estado com nome, na toca, distância até a toca mais perto, zona de comer;
-- 3) zonas filhas da zona de comer (QueryChildZonesOfAnimalZone) e LinkedGroupKeys das tocas;
-- 4) raios de carga do EcoSim (pequeno / médio / grande).
-- Nada é escrito no jogo. Saída: dev\sonda_pequenos2.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_pequenos2.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function nome(o) local n = "?" pcall(function() n = o:GetClass():GetFName():ToString() end) return n end
local function tag(t) local s = "" pcall(function() s = t.TagName:ToString() end) return s end
local PEQ = { "Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel" }
local function pequeno(s) for _, k in ipairs(PEQ) do if s and s:find(k) then return true end end return false end

local eu
pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
if not eu then p("sem caçador"); gravar(); return "sem caçador" end
p(string.format("caçador %.0f %.0f %.0f", eu.X, eu.Y, eu.Z))
local function dist(l) return math.sqrt((l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2) / 100 end

-- 4) raios
pcall(function()
    local s = StaticFindObject("/Script/EcoSim.Default__EcoSimSettings")
    p(string.format("raios: grande %.0f m, médio %.0f m, pequeno %.0f m, saída +%.0f m, local %.0f m, max %d",
        s.InEngineLargeIngressDistance / 100, s.InEngineMediumIngressDistance / 100, s.InEngineSmallIngressDistance / 100,
        s.InEngineEgressDelta / 100, s.LocalIngressDistance / 100, s.MaxInEngineCreatures))
end)

-- tocas e zonas de comer de caça pequena a até 600 m
local tocas, comer = {}, {}
for _, z in ipairs(FindAllOf("AnimalZoneBase") or {}) do
    pcall(function()
        if not ok(z) then return end
        local esp = tag(z.CreatureTag)
        if not pequeno(esp) then return end
        local l = z:K2_GetActorLocation()
        if dist(l) > 600 then return end
        local c = nome(z)
        local item = { z = z, l = l, esp = esp, grupo = z.GroupID, id = z.ZoneId, c = c, raio = (z.ZoneRadius or 0) / 100 }
        if c == "BurrowAccessZone" then tocas[#tocas + 1] = item else comer[#comer + 1] = item end
    end)
end
p("tocas a até 600 m:", #tocas, " outras zonas:", #comer)

-- 3) zonas filhas e grupos ligados
local lib = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
local feitos = 0
for _, z in ipairs(comer) do
    if feitos >= 4 then break end
    feitos = feitos + 1
    local s = string.format("  %s %s grupo=%s id=%s raio=%.0f m a %.0f m", z.c, z.esp, tostring(z.grupo), tostring(z.id), z.raio, dist(z.l))
    pcall(function()
        local r = lib:QueryChildZonesOfAnimalZone(z.id)
        local ids = {}
        pcall(function() for _, v in ipairs(r) do ids[#ids + 1] = tostring(v) end end)
        pcall(function() r:ForEach(function(_, e) ids[#ids + 1] = tostring(e:get()) end) end)
        s = s .. "  filhas=" .. type(r) .. " [" .. table.concat(ids, ",") .. "]"
    end)
    p(s)
end
for i = 1, math.min(#tocas, 3) do
    local z = tocas[i]
    local s = string.format("  toca %s grupo=%s id=%s", z.esp, tostring(z.grupo), tostring(z.id))
    pcall(function()
        local ks = {}
        z.z.LinkedGroupKeys:ForEach(function(_, e) ks[#ks + 1] = tostring(e:get()) end)
        s = s .. " ligados=[" .. table.concat(ks, ",") .. "]"
    end)
    pcall(function() s = s .. " relevantes=" .. tostring(z.z.RelevantActors:GetArrayNum()) end)
    p(s)
end

-- 1) e 2) bichos
local enums, nomesEstado = {}, {}
local function nomeEstado(b, v)
    local e
    pcall(function() e = b.BehaviourStateEnum end)
    if not ok(e) then return tostring(v) end
    local en = e:GetFName():ToString()
    if not enums[en] then
        enums[en] = e
        local t = {}
        pcall(function()
            for i = 0, 40 do
                local n = e:GetNameByIndex(i)
                if not n then break end
                local s = n:ToString()
                if s == "None" or s == "" then break end
                local val = e:GetValueByIndex(i)
                t[#t + 1] = tostring(val) .. "=" .. s
                nomesEstado[en .. ":" .. tostring(val)] = s
            end
        end)
        pcall(function()
            e.DisplayNameMap:ForEach(function(k, d) t[#t + 1] = k:get():ToString() .. "→" .. d:get():ToString() end)
        end)
        p("  enum " .. en .. ": " .. table.concat(t, ", "))
    end
    return (nomesEstado[en .. ":" .. tostring(v)] or "?") .. "(" .. tostring(v) .. ")"
end
p("== bichos pequenos")
local n = 0
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        if not ok(a) then return end
        local esp = tag(a.SpeciesTag)
        if not pequeno(esp) then return end
        local l = a:K2_GetActorLocation()
        local d = dist(l)
        if d > 1000 then return end
        n = n + 1
        local s = string.format("  id=%d %s %.0f m", a.EcoSimCreatureId, esp, d)
        local melhor, md = nil, 1e9
        for _, t in ipairs(tocas) do
            if t.esp == esp then
                local dd = math.sqrt((t.l.X - l.X) ^ 2 + (t.l.Y - l.Y) ^ 2) / 100
                if dd < md then melhor, md = t, dd end
            end
        end
        if melhor then s = s .. string.format("  toca %s a %.1f m (grupo %s)", tostring(melhor.id), md, tostring(melhor.grupo)) end
        pcall(function()
            local b = a.AnimalBehaviourComp
            s = s .. "  estado=" .. nomeEstado(b, b.BehaviourStateValue) .. " na_toca=" .. tostring(b.bInBurrow) .. " alerta=" .. tostring(b.bIsAlerted)
        end)
        pcall(function() s = s .. " escondido=" .. tostring(a.bHidden) end)
        pcall(function() s = s .. string.format(" vel=%.1f m/s", a:GetVelocity():Size() / 100) end)
        p(s)
    end)
end
p("  total perto:", n)
gravar()
return "ok " .. n
