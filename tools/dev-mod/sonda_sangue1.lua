-- Sonda sangue 1 (08/12): SÓ LEITURA. Sangramento (BloodDamage) por órgão dos bichos que levaram tiro e não foram
-- recolhidos, pelo mesmo caminho que o mortos.lua já usa para os órgãos. Saída: dev\sonda_sangue1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
pcall(function()
    FindFirstOf("CreatureShotSaveChunk").CreatureShotMap:ForEach(function(k, v)
        local nome = ""
        pcall(function() nome = k:get().PrimaryAssetName:ToString() end)
        local inner = v:get().InnerMap
        for j = 1, math.min(#inner, 60) do
            pcall(function()
                local c = inner[j]
                local el = c.Elements
                local sangue, naHora, partes = 0, false, {}
                for i = 1, math.min(#el, 4) do
                    pcall(function()
                        local hits = el[i].SingleHits
                        for h = 1, math.min(hits:GetArrayNum(), 3) do
                            local dn = hits[h].PenetrationResolution.DamagePerOrganLocation
                            for q = 1, math.min(dn:GetArrayNum(), 16) do
                                local d = dn[q]
                                local b = d.Damage.BloodDamage
                                sangue = sangue + (b or 0)
                                if d.Damage.bInstantDeath then naHora = true end
                                partes[#partes + 1] = d.OrganLocation.TagName:ToString() .. "=" .. tostring(b)
                            end
                        end
                    end)
                end
                p(nome, c.CreatureId, "tiros=" .. #el, "sangue=" .. sangue, "naHora=" .. tostring(naHora), table.concat(partes, ","))
            end)
        end
    end)
end)
local f = io.open(HS3.dir .. "dev\\sonda_sangue1.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
return #out .. " bichos"
