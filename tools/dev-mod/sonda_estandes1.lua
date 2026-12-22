-- Sonda estandes 1 (22/12, só leitura): onde estão o caçador e os estandes de taxidermia carregados.
local f = io.open(HS3.dir .. "dev\\sonda_estandes1.txt", "w")
local function p(s) f:write(tostring(s) .. "\n") end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local pc = FindFirstOf("HS3PlayerController")
if ok(pc) and ok(pc.Pawn) then
    local l, r = pc.Pawn:K2_GetActorLocation(), pc:GetControlRotation()
    p(string.format("eu %.0f %.0f %.0f yaw %.1f pitch %.1f", l.X, l.Y, l.Z, r.Yaw, r.Pitch))
end
for _, c in ipairs({ "TaxidermyStand", "TaxidermyStandActor", "HS3TaxidermyStand", "TaxidermyStandBase" }) do
    local L = nil; pcall(function() L = FindAllOf(c) end)
    p(c .. ": " .. #(L or {}))
    for i, o in ipairs(L or {}) do
        if i <= 40 and ok(o) then
            local n = o:GetFName():ToString()
            if not n:find("Default__", 1, true) then
                pcall(function() local l = o:K2_GetActorLocation(); local r = o:K2_GetActorRotation(); p(string.format("  %s %.0f %.0f %.0f yaw %.0f", n, l.X, l.Y, l.Z, r.Yaw)) end)
            end
        end
    end
end
f:close()
return "ok"
