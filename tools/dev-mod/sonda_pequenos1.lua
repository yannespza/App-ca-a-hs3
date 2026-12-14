-- Sonda pequenos 1 (14/12): SÓ LEITURA. Caça pequena (aves, coelhos, lebres, cão-da-pradaria).
-- 1) zonas do jogo por classe (BirdSpawnZone, BirdRoamZone, BurrowAccessZone, ImposterBirdSpawnZone, AnimalPCGZone,
--    AnimalBush) e as de caça pequena perto do caçador (raio, tag, grupo, moita com bicho dentro);
-- 2) bichos pequenos carregados (ator): id, classe, peso, idade, sexo, genética, pelagem, comportamento, toca;
-- 3) perguntas puras do EcoSim por espécie (sai da toca? da moita? cão acua? deixa rastro? anda por baixo da terra?).
-- Nada é escrito no jogo. Saída: dev\sonda_pequenos1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_pequenos1.txt", "w")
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

-- 1) zonas
p("== 1. zonas")
local especies = {}
local perto = {}
local porClasse = {}
for _, z in ipairs(FindAllOf("AnimalZoneBase") or {}) do
    pcall(function()
        if not ok(z) then return end
        local c = nome(z)
        local esp = tag(z.CreatureTag)
        local chave = c .. " | " .. (pequeno(esp) and esp or "(grande)")
        porClasse[chave] = (porClasse[chave] or 0) + 1
        if pequeno(esp) then
            especies[esp] = true
            local l = z:K2_GetActorLocation()
            local d = dist(l)
            if d < 1500 then
                local extra = ""
                pcall(function() extra = extra .. " pop=" .. tostring(z.Population) end)
                perto[#perto + 1] = { d = d, txt = string.format("%6.0f m  %s  %s  zona=%s  grupo=%s  id=%s  raio=%.1f m%s  (%.0f, %.0f)",
                    d, c, esp, tag(z.ZoneTag), tostring(z.GroupID), tostring(z.ZoneId), (z.ZoneRadius or 0) / 100, extra, l.X, l.Y) }
            end
        end
    end)
end
local ks = {}
for k in pairs(porClasse) do ks[#ks + 1] = k end
table.sort(ks)
for _, k in ipairs(ks) do p("  " .. k .. ": " .. porClasse[k]) end
table.sort(perto, function(a, b) return a.d < b.d end)
p("  -- zonas de caça pequena a até 1,5 km (" .. #perto .. "):")
for i = 1, math.min(#perto, 40) do p("  " .. perto[i].txt) end

p("== 1b. moitas (AnimalBushBase)")
local moitas = FindAllOf("AnimalBushBase") or {}
p("  total:", #moitas)
local mp = {}
for _, b in ipairs(moitas) do
    pcall(function()
        if not ok(b) then return end
        local l = b:K2_GetActorLocation()
        local d = dist(l)
        local s = ""
        pcall(function() s = s .. " dentro=" .. tostring(b.bHasAnimalInside) end)
        pcall(function() s = s .. " classe_bicho=" .. b.SpawnedAnimalClass:GetFName():ToString() end)
        pcall(function() s = s .. " bicho=" .. tostring(ok(b.SpawnedAnimal)) end)
        mp[#mp + 1] = { d = d, txt = string.format("%6.0f m  %s%s", d, nome(b), s) }
    end)
end
table.sort(mp, function(a, b) return a.d < b.d end)
for i = 1, math.min(#mp, 15) do p("  " .. mp[i].txt) end

-- 2) bichos pequenos carregados
p("== 2. bichos pequenos (ator)")
local camposCos = {}
pcall(function()
    local st = StaticFindObject("/Script/HS3AnimalsRuntime.AnimalCosmeticInfo")
    st:ForEachProperty(function(c) camposCos[#camposCos + 1] = c:GetFName():ToString() end)
end)
p("  campos AnimalCosmeticInfo: " .. table.concat(camposCos, ", "))
local cos = {}
for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
    pcall(function()
        if not ok(c) then return end
        local dono = c:GetOwner()
        if ok(dono) then cos[dono.EcoSimCreatureId] = c end
    end)
end
local lib = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
local n, grandes = 0, 0
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        if not ok(a) then return end
        local esp = tag(a.SpeciesTag)
        if not pequeno(esp) then grandes = grandes + 1; return end
        n = n + 1
        local id = a.EcoSimCreatureId
        local l = a:K2_GetActorLocation()
        local s = string.format("  id=%d (bloco %d, vaga %d)  %s  %s  %.0f m  z=%.0f", id, id >> 14, id & 0x3fff, esp, nome(a), dist(l), l.Z)
        local c = cos[id]
        if c then
            pcall(function()
                local i = c.ReplicatedCosmeticInfo
                s = s .. string.format("  peso=%.3f kg idade=%s d faixa=%s sexo=%s", (i.WeightG or 0) / 1000, tostring(i.AgeDays), tostring(i.AgeGroup), tostring(i.Sex))
            end)
            pcall(function() s = s .. string.format(" gen=%.3f", c.GeneticScore) end)
            pcall(function() s = s .. " lend=" .. tostring(c.ReplicatedCosmeticInfo.LegendaryStatus) end)
        end
        pcall(function()
            local b = a.AnimalBehaviourComp
            s = s .. string.format("  estado=%s alerta=%s curioso=%s toca=%s", tostring(b.BehaviourStateValue), tostring(b.bIsAlerted), tostring(b.bIsCurious), tostring(b.bInBurrow))
        end)
        pcall(function() s = s .. "  voa=" .. tostring(a.CharacterMovement.MovementMode) end)
        if ok(lib) then
            pcall(function() s = s .. " sai_toca=" .. tostring(lib:IsCreatureFlushableFromBurrow(id)) end)
            pcall(function() s = s .. " sai_moita=" .. tostring(lib:IsCreatureFlushableFromBush(id)) end)
            pcall(function() s = s .. " subterraneo=" .. tostring(lib:CanBurrowingCreatureMoveUnderground(id)) end)
            pcall(function() s = s .. " acuavel=" .. tostring(lib:IsCreatureBayable(id)) end)
        end
        p(s)
    end)
end
p("  pequenos:", n, " grandes:", grandes)

-- 3) perguntas por espécie
p("== 3. espécies (EcoSimUtilsFunctionLibrary)")
if ok(lib) then
    for esp in pairs(especies) do
        local s = "  " .. esp
        local t = { TagName = FName(esp) }
        for _, f in ipairs({ "IsSpeciesFlushableFromBurrow", "IsSpeciesFlushableFromBush", "CanBurrowingSpeciesMoveUnderground", "IsSpeciesBayable", "IsSpeciesTrackable" }) do
            pcall(function() s = s .. "  " .. f:gsub("IsSpecies", ""):gsub("Species", "") .. "=" .. tostring(lib[f](lib, t)) end)
        end
        p(s)
    end
else
    p("  biblioteca não achada")
end
gravar()
return "ok " .. n .. " pequenos"
