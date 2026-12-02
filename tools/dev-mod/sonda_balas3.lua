-- Sonda (só leitura): classe da bala da arma na mão (mira e habilidade de disparo) e o registro de assets.
local out = {}
local function p(s) out[#out + 1] = s end
local function nome(o) local r = "nil"; pcall(function() r = o:GetFullName() end); return r end
pcall(function() p("mira: " .. nome(FindFirstOf("HS3AimVisualizationCastComponent").ProjectileClass)) end)
for i, ab in ipairs(FindAllOf("HS3GameplayAbility_LaunchProjectileBase") or {}) do
    if i > 6 then break end
    pcall(function() p("habilidade " .. ab:GetClass():GetFName():ToString() .. " -> " .. nome(ab.FallbackProjectileToSpawn)) end)
end
pcall(function()
    local H = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
    local r = H:GetAssetRegistry()
    p("registro helpers: " .. tostring(r) .. " " .. nome(r))
end)
pcall(function() p("registro impl CDO: " .. nome(StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryImpl"))) end)
for i, o in ipairs(FindAllOf("AssetRegistryImpl") or {}) do p("impl: " .. nome(o)) end
local f = io.open(HS3.dir .. "dev\\sonda_balas3.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return #out .. " linhas"
