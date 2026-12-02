-- Sonda (leitura + carregar classes de bala): lista os assets das pastas de munição pelo registro de assets e lê
-- a classe padrão (CDO) de cada bala: massa, velocidade, calibre. Saída dev\sonda_balas2.txt
local out = {}
local function p(s) out[#out + 1] = s end
local base = StaticFindObject("/Script/HS3WeaponsRuntime.HS3ProjectileBase")
local AR = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryImpl")
p("registro: " .. tostring(AR and AR:IsValid()))
local lista = {}
local ok, e = pcall(function() AR:GetAssetsByPath(FName("/HS3Weapons/Gear/Ammo"), lista, true, false) end)
p("GetAssetsByPath: " .. tostring(ok) .. " " .. tostring(e) .. " itens=" .. #lista)
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local n = 0
for i = 1, #lista do
    local a = lista[i]
    pcall(function() a = a:get() end)
    local pacote, nome, classe = "?", "?", "?"
    pcall(function() pacote = a.PackageName:ToString() end)
    pcall(function() nome = a.AssetName:ToString() end)
    pcall(function() classe = a.AssetClassPath.AssetName:ToString() end)
    if i <= 400 and not nome:find("^T_") and not nome:find("^SM_") and not nome:find("^M_") and not nome:find("^MI_") and not nome:find("^TS_") then p("#" .. pacote .. " | " .. nome .. " | " .. classe) end
    if classe == "Blueprint" or classe == "BlueprintGeneratedClass" or nome:find("^B_") or nome:find("^BP_") or nome:find("Projectile") or nome:find("Bullet") then
        p(pacote .. " | " .. nome .. " | " .. classe)
        local cls = nil
        pcall(function() cls = StaticFindObject(pacote .. "." .. nome .. "_C") end)
        if not (cls and cls:IsValid()) then
            pcall(function() cls = KSL:LoadClassAsset_Blocking(KSL:MakeSoftClassPath(pacote .. "." .. nome .. "_C")) end)
        end
        if cls and cls:IsValid() then
            local filho = false
            pcall(function() filho = cls:IsChildOf(base) end)
            if filho then
                n = n + 1
                pcall(function()
                    local c = cls:GetCDO()
                    local cal = "?"; pcall(function() cal = c.CaliberTag.TagName:ToString() end)
                    p(string.format("   BALA cal=%s g=%.3f gr=%.2f v=%.0f cm/s var=%.0f perda/cm=%.6f max=%.0f m dano=%.2f pen=%.1f",
                        cal, c.MassGram, c.MassGrains, c.LaunchVelocityCmS, c.LaunchVelocityVarianceCmS, c.EnergyLossPerCm,
                        c.MaxTravelDistanceCm / 100, c.DamageMultiplier, c.MaxPenetrationCm))
                end)
            end
        else
            p("   (classe não carregou)")
        end
    end
end
p("balas lidas: " .. n)
local f = io.open(HS3.dir .. "dev\\sonda_balas2.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return n .. " balas"
