-- Sonda pelagens 1 (14/12): SÓ LEITURA. Para cada espécie (SpeciesDefinitionDataAsset): pelagens raras que o jogo tem
-- (chaves de Male/Female.AgeGroupData[faixa].LegendaryBlueprints) e escala mínima/máxima. Saída: dev\sonda_pelagens1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_pelagens1.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function tag(t) local s = "" pcall(function() s = t.TagName:ToString() end) return s end
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local r = {}
pcall(function() KSL:GetPrimaryAssetIdList({ Name = FName("SpeciesDefinitionDataAsset") }, r) end)
p("espécies:", #r)
gravar()
for _, v in ipairs(r) do
    pcall(function()
        local id = v:get()
        local s = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(id))
        if not ok(s) then p("  (não carregou)", id.PrimaryAssetName:ToString()); return end
        local linha = { s:GetFName():ToString(), tag(s.CreatureTag) }
        for _, sexo in ipairs({ "Male", "Female" }) do
            local tipos, escalas = {}, {}
            pcall(function()
                s[sexo].AgeGroupData:ForEach(function(k, d)
                    local faixa = tostring(k:get())
                    local g = d:get()
                    pcall(function() escalas[#escalas + 1] = string.format("%s:%.2f-%.2f", faixa, g.MinScale, g.MaxScale) end)
                    pcall(function() g.LegendaryBlueprints:ForEach(function(t, _) tipos[tag(t:get())] = (tipos[tag(t:get())] or "") .. faixa end) end)
                end)
            end)
            local l = {}
            for t, f in pairs(tipos) do l[#l + 1] = t .. "[" .. f .. "]" end
            table.sort(l)
            linha[#linha + 1] = sexo .. "={" .. table.concat(l, ",") .. "} escala " .. table.concat(escalas, " ")
        end
        p(table.concat(linha, " | "))
        gravar()
    end)
end
p("fim")
gravar()
return #r
