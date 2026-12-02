-- Teste: a tela na mão tem MaxAmount = 1 (HS3PlaceableActorEquipmentInstance). Sobe para 10 na instância atual
-- e no molde da classe (as próximas vezes que o item for para a mão). Resultado em dev\barraca_max10.txt.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\barraca_max10.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("barraca_max10 " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local n = 0
for _, e in ipairs(FindAllOf("B_DeployableBlind_Instance_C") or {}) do
    local antes = e.MaxAmount
    e.MaxAmount = 10
    log("instância " .. e:GetFullName() .. ": " .. tostring(antes) .. " -> " .. tostring(e.MaxAmount))
    n = n + 1
end
local cdo = StaticFindObject("/HS3Weapons/Gear/Blinds/CamouflageWall_a/Data/B_DeployableBlind_Instance.Default__B_DeployableBlind_Instance_C")
if cdo and cdo:IsValid() then
    local antes = cdo.MaxAmount
    cdo.MaxAmount = 10
    log("molde: " .. tostring(antes) .. " -> " .. tostring(cdo.MaxAmount))
else log("molde não achado") end
return "ok " .. n
