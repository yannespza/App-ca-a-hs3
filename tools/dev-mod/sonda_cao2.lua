-- Sonda 2 do cão: índice do cão, objeto de cheats, e ativar a habilidade "Junto" como a roda faz
-- (TryActivateAbilityByClass no ASC do jogador). Saída: dev\sonda_cao2.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and o:IsValid() end
local pc = FindFirstOf("HS3PlayerController")
local comp = FindFirstOf("HS3PlayerStateComponent_Companion")
local cao = FindFirstOf("HS3CompanionPawn")
pcall(function() p("estado do cão:", tostring(cao.CompanionState)) end)
pcall(function() p("índice do cão:", tostring(comp:GetCompanionIndexFromPawn(cao))) end)
pcall(function() p("id 0 válido:", tostring(comp:IsCompanionIdValid(0)), "id 1:", tostring(comp:IsCompanionIdValid(1))) end)
pcall(function() p("cheats:", tostring(ok(FindFirstOf("HS3CompanionCheats")))) end)
local asc
pcall(function() asc = pc.PlayerState:GetAbilitySystemComponent() end)
if not ok(asc) then pcall(function() asc = comp:GetOwner():GetAbilitySystemComponent() end) end
p("asc:", ok(asc) and asc:GetFullName() or "nil")
local heel
for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
    if a:IsValid() and a.CommandTag.TagName:ToString() == "Companion.Commands.Heel" then heel = a end
end
p("habilidade junto:", ok(heel) and heel:GetFullName() or "nil")
if ok(asc) and ok(heel) then
    local r1, e1 = pcall(function() return asc:TryActivateAbilityByClass(heel:GetClass(), true) end)
    p("TryActivateAbilityByClass(junto):", tostring(r1), tostring(e1))
end
local f = io.open(HS3.dir .. "dev\\sonda_cao2.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return #out .. " linhas"
