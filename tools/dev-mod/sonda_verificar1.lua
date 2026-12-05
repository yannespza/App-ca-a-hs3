-- Sonda verificar 1 (05/12, usuário: "como mexemos no mod, pode ter ficado algo fora de lugar"): confere o que as
-- sondas de hoje mexeram. Mão (espaço/objeto), objetos de chamador ainda vivos (alcance/duração/chance iguais ao
-- modelo do jogo?). Se algum chamador vivo ficou com o alcance diferente do modelo, volta ao valor do modelo.
-- Saída: dev\sonda_verificar1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_verificar1.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
pcall(function()
    for _, o in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
        if ok(o) and not o:GetFullName():find("Default__") then
            p("mão: espaço", o.CurrentSlotIndex, "|", ok(o.EquippedInstance) and o.EquippedInstance:GetClass():GetFName():ToString() or "nada")
        end
    end
end)
local n = 0
for _, cls in ipairs({ "B_CallerInstance_Deer_C", "B_CallerInstance_Elk_C", "B_CallerInstance_Predator_C" }) do
    for _, o in ipairs(FindAllOf(cls) or {}) do
        pcall(function()
            if not ok(o) or o:GetFullName():find("Default__") then return end
            n = n + 1
            local cdo = o:GetClass():GetCDO()
            local txt = string.format("%s vivo: alcance %.0f (jogo %.0f), duração %.0f (jogo %.0f), chance %.2f (jogo %.2f)",
                cls, o.DetectionRadiusMeter, cdo.DetectionRadiusMeter, o.DurationSeconds, cdo.DurationSeconds,
                o.ProbabilityOfSuccess, cdo.ProbabilityOfSuccess)
            if o.DetectionRadiusMeter ~= cdo.DetectionRadiusMeter then
                o.DetectionRadiusMeter = cdo.DetectionRadiusMeter
                txt = txt .. " -> alcance voltou para " .. tostring(o.DetectionRadiusMeter)
            end
            p(txt)
        end)
    end
end
p("chamadores vivos:", n)
gravar()
return "ok"
