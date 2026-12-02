-- Sonda (só leitura): dados das balas carregadas no jogo (classes filhas de HS3ProjectileBase).
-- Massa, velocidade de saída, calibre, perda de energia. Saída dev\sonda_balistica.txt
local out = {}
local function p(s) out[#out + 1] = s end
local base = StaticFindObject("/Script/HS3WeaponsRuntime.HS3ProjectileBase")
p("base: " .. tostring(base and base:IsValid()))
local n = 0
for _, cls in ipairs(FindAllOf("BlueprintGeneratedClass") or {}) do
    local ok, filho = pcall(function() return cls:IsChildOf(base) end)
    if ok and filho then
        n = n + 1
        pcall(function()
            local cdo = cls:GetCDO()
            local cal = "?"; pcall(function() cal = cdo.CaliberTag.TagName:ToString() end)
            p(string.format("%s | cal=%s | g=%.3f | gr=%.2f | v=%.0f cm/s | var=%.0f | perda/cm=%.5f | max=%.0f m | dano=%.2f",
                cls:GetFName():ToString(), cal, cdo.MassGram or -1, cdo.MassGrains or -1, cdo.LaunchVelocityCmS or -1,
                cdo.LaunchVelocityVarianceCmS or -1, cdo.EnergyLossPerCm or -1, (cdo.MaxTravelDistanceCm or 0) / 100, cdo.DamageMultiplier or -1))
        end)
    end
end
p("classes de bala: " .. n)
local f = io.open(HS3.dir .. "dev\\sonda_balistica.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return n .. " balas"
