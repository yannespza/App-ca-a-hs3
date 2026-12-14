-- Sonda pelagens 3 (14/12): SÓ LEITURA. As etiquetas de cada tipo de pelagem (ConvertLegendaryTypeToGameplayTag, função
-- pura) com o índice do nome, e o endereço de cada definição de espécie (o app lê o mapa de pelagens DE FORA, pela
-- memória: o UE4SS não lê mapa com chave enum). Não chama GetClassesToSpawnForDefinition (pode carregar classe por
-- caminho, o que já fechou o jogo). Saída: dev\sonda_pelagens3.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_pelagens3.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local CU = StaticFindObject("/Script/HS3AnimalsRuntime.Default__CreatureUtilsFunctionLibrary")
p("CreatureUtils:", ok(CU))
for i = 1, 4 do
    local okT, e = pcall(function()
        local t = CU:ConvertLegendaryTypeToGameplayTag(i)
        local n = t.TagName
        p("  pelagem", i, n:ToString(), "índice", n:GetComparisonIndex())
    end)
    if not okT then p("  pelagem", i, "erro", e) end
end
gravar()
local r = {}
pcall(function() KSL:GetPrimaryAssetIdList({ Name = FName("SpeciesDefinitionDataAsset") }, r) end)
for _, v in ipairs(r) do
    pcall(function()
        local s = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(v:get()))
        if not ok(s) then return end
        local t = ""
        pcall(function() t = s.CreatureTag.TagName:ToString() end)
        p(string.format("especie|%s|%s|0x%X", s:GetFName():ToString(), t, s:GetAddress()))
    end)
end
gravar()
p("fim")
gravar()
return "ok"
