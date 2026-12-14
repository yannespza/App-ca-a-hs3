-- Sonda pelagens 2 (14/12): SÓ LEITURA. Diagnóstico de como ler Male.AgeGroupData (mapa com chave enum) numa espécie.
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_pelagens2.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local s
for _, nome in ipairs({ "DA_Elk_SpeciesDefinition", "DA_BlackTailedPrairieDog_SpeciesDefinition" }) do
    pcall(function()
        local id = { PrimaryAssetType = { Name = FName("SpeciesDefinitionDataAsset") }, PrimaryAssetName = FName(nome) }
        s = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(id))
    end)
    p(nome, "carregou:", ok(s))
    gravar()
    if ok(s) then
        local m
        local okM, eM = pcall(function() m = s.Male end)
        p("  Male:", okM, eM, type(m), tostring(m))
        local a
        local okA, eA = pcall(function() a = s.Male.AgeGroupData end)
        p("  AgeGroupData:", okA, eA, type(a), tostring(a))
        gravar()
        local okN, n = pcall(function() return a:GetNumElements() end)
        p("  GetNumElements:", okN, n)
        local okF, eF = pcall(function()
            a:ForEach(function(k, v)
                local kk, vv
                pcall(function() kk = k:get() end)
                p("   chave:", tostring(kk), type(kk))
                pcall(function() vv = v:get() end)
                p("   valor:", tostring(vv), type(vv))
                pcall(function() p("   escala:", vv.MinScale, vv.MaxScale) end)
                local okL, eL = pcall(function()
                    vv.LegendaryBlueprints:ForEach(function(t, c)
                        local nm = "?"
                        pcall(function() nm = t:get().TagName:ToString() end)
                        local cl = "?"
                        pcall(function() cl = c:get().Blueprint:ToString() end)
                        p("     pelagem:", nm, cl)
                    end)
                end)
                p("   LegendaryBlueprints ForEach:", okL, eL)
                gravar()
            end)
        end)
        p("  ForEach:", okF, eF)
        gravar()
    end
end
p("fim")
gravar()
return "ok"
