-- 07/12 (usuário: reputação por dentro, carreira, objetivos do diário): números da carreira guardados pelo próprio
-- jogo, lidos do save (só leitura) e gravados em carreira.json. O main.lua chama a cada 60 s, só com as listas
-- livres (listas dentro de listas: nunca durante carregamento nem logo depois de mexer no mapa).
-- Sondas dev\sonda_inventario1/2/3b.lua (07/12). Só campos: chamar funções do diário (GetObjectiveTitle,
-- IsObjectiveComplete, GetAmountOfFPRewardPerObjective) fechou o jogo (sonda 3).
-- carreira.json = { ts, nivel (reserva dos objetivos), mapas = { [caminho do mapa] = { andou, dirigiu, pulos, abates = { [espécie] = {n, vendidos,
--   empalhados} }, pegadas = { [espécie] = n }, tipos_arma = { [tag] = n }, objetivos_feitos = { "gerador|assunto|tipo" },
--   historia = { "DA_Contract_..." } } }, objetivos = { { gerador, assunto, tipo, classe, meta, metros, pulos, medalha,
--   titulo, excluidos } } }
local C = {}

local function todos(cls)
    local r = {}
    for _, o in ipairs(FindAllOf(cls) or {}) do
        local bom = false
        pcall(function() bom = o:IsValid() and not o:GetFullName():find("Default__") end)
        if bom then r[#r + 1] = o end
    end
    return r
end
local function primeiro(cls) return todos(cls)[1] end
local function aid(k) local r; pcall(function() r = k.PrimaryAssetName:ToString() end); return r end
local function tag(t) local r; pcall(function() r = t.TagName:ToString() end); if r == "None" then r = nil end; return r end
local function txt(t) local r; pcall(function() r = t:ToString() end); return r end
local function num(o, campo)
    local v
    pcall(function() v = o[campo] end)
    if type(v) == "number" then return v end
    return nil
end
local function curto(o) local r; pcall(function() if o == nil or not o:IsValid() then return end; local cl0 = o:GetClass(); if cl0 == nil or not cl0:IsValid() then return end; r = cl0:GetFName():ToString() end); return r end

local function mapa(t, m)
    t[m] = t[m] or { abates = {}, pegadas = {}, tipos_arma = {}, objetivos_feitos = {}, historia = {} }
    return t[m]
end

function C.exportar(ctx)
    local out = { ts = os.time(), nivel = ctx.nivel, mapas = {}, objetivos = {} }
    local M = out.mapas
    pcall(function()
        primeiro("HS3PlayerMovementEventSaveSlotChunk").PerMapPlayerMovementData:ForEach(function(k, v)
            local m, x = aid(k:get()), v:get()
            if m then
                local e = mapa(M, m)
                e.andou, e.dirigiu, e.pulos = x.DistanceWalked, x.DistanceDriven, x.Jumps
            end
        end)
    end)
    pcall(function()
        primeiro("HS3AnimalTracksEventDataSaveSlotChunk").AnimalTracksFoundPerMapData:ForEach(function(k, v)
            local m = aid(k:get())
            if not m then return end
            local e = mapa(M, m)
            v:get().AnimalTracksFound:ForEach(function(t, n) local a = tag(t:get()); if a then e.pegadas[a] = n:get() end end)
        end)
    end)
    pcall(function()
        primeiro("HS3AnimalBaggedEventDataSaveSlotChunk").PerMapAnimalBaggedAndWeaponData:ForEach(function(k, v)
            local m, x = aid(k:get()), v:get()
            if not m then return end
            local e = mapa(M, m)
            x.AnimalBaggedData:ForEach(function(t, b)
                local a, y = tag(t:get()), b:get()
                if a then e.abates[a] = { n = y.Amount, vendidos = y.Sold, empalhados = y.Taxidermized } end
            end)
            x.WeaponData.WeaponTypeKills:ForEach(function(t, n) local a = tag(t:get()); if a then e.tipos_arma[a] = n:get() end end)
        end)
    end)
    pcall(function()
        primeiro("FieldJournalObjectiveSystemSaveSlotChunk").CompletedObjectives:ForEach(function(k, v)
            local m = aid(k:get())
            if not m then return end
            local e = mapa(M, m)
            v:get().CompletedObjectives:ForEach(function(_, c)
                local x = c:get()
                local tipo = txt(x.ObjectiveType)
                e.objetivos_feitos[#e.objetivos_feitos + 1] = (aid(x.AssetId) or "") .. "|" .. (tag(x.SubjectKey) or "") .. "|" .. (tipo or "")
            end)
        end)
    end)
    pcall(function()
        primeiro("HS3ContractsSaveChunk").PerMapReputationContractSaveData:ForEach(function(k, v)
            local m = aid(k:get())
            if not m then return end
            local e = mapa(M, m)
            v:get().CompletedUniqueContracts:ForEach(function(_, c) local a = aid(c:get()); if a then e.historia[#e.historia + 1] = a end end)
        end)
    end)
    -- objetivos do diário que o jogo montou para o jogador (com a meta de cada um)
    pcall(function()
        local g = primeiro("PlayerStateComponent_FieldJournalObjectiveManager")
        if not g then return end
        g.FieldJournalObjectives:ForEach(function(_, e)
            pcall(function()
                local o = e:get()
                if not (o and o:IsValid()) then return end
                local r = { classe = curto(o), gerador = aid(o.GeneratorAssetId), tipo = txt(o.ObjectiveTypeName),
                            titulo = txt(o.Title), assunto = tag(o.ObjectiveSubjectTag), excluidos = {} }
                -- campo que a classe não tem volta como TrivialObject (sonda 3b): só vale número de verdade
                r.meta = num(o, "Amount") or num(o, "RequiredAmountOfKills")
                if curto(o) == "FieldJournalObjective_BaggedAnimal" or curto(o) == "FieldJournalObjective_FindAnimalTracks" then
                    pcall(function() r.especie = tag(o.AnimalType) end)
                    if r.especie == nil then r.especie = r.assunto end
                end
                if curto(o) == "FieldJournalObjective_WeaponTypeKills" then pcall(function() r.arma = tag(o.WeaponTypeTag) end) end
                if curto(o) == "FieldJournalObjective_PlayerMovement" then
                    pcall(function() if o.bCheckWalkingDistance == true then r.metros = num(o, "WalkingDistance") end end)
                    pcall(function() if o.bCheckJumpAmount == true then r.pulos = num(o, "AmountOfJumps") end end)
                end
                pcall(function() o.MapExcludeList:ForEach(function(_, x) r.excluidos[#r.excluidos + 1] = aid(x:get()) end) end)
                out.objetivos[#out.objetivos + 1] = r
            end)
        end)
    end)
    ctx.writeFile(ctx.DIR .. "carreira.json", ctx.json(out))
    return #out.objetivos
end

return C
