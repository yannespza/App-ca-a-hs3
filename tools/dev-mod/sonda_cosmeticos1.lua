-- Sonda cosméticos 1 (08/12): SÓ LEITURA. Peso, classe de idade, dias, sexo e genética de cada bicho carregado perto,
-- pelo AnimalCosmeticsComponent (os mesmos campos que o mod já lê para o bicho marcado). Saída: dev\sonda_cosmeticos1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local n = 0
pcall(function()
    for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
        pcall(function()
            if not c:IsValid() then return end
            local dono = c:GetOwner()
            if not (dono and dono:IsValid()) then return end
            local i = c.ReplicatedCosmeticInfo
            local esp = "?"
            pcall(function() esp = dono.SpeciesTag.TagName:ToString() end)
            n = n + 1
            p(string.format("%s;%s;%s;peso=%.3f;faixa=%s;dias=%s;sexo=%s;gen=%.4f;escala=%.3f", tostring(dono.EcoSimCreatureId), esp,
                dono:GetClass():GetFName():ToString(), i.WeightG / 1000, tostring(i.AgeGroup), tostring(i.AgeDays), tostring(i.Sex),
                c.GeneticScore, i.Scale))
        end)
    end
end)
local f = io.open(HS3.dir .. "dev\\sonda_cosmeticos1.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
return n .. " bichos"
