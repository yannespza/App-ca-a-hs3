-- Sonda luneta (10/12 09h50, usuário: "tecla H que tira/põe a luneta da arma na mão"). Depois de trocar o acessório
-- pelo save (UpdateAttachmentForWeapon / RemoveAttachmentForWeaponId) a arma na mão fica sem o contador de munição e
-- com o modelo velho até guardar e puxar de novo (teste 09h48). Aqui: guardar e puxar pelo inventário do jogador
-- (HolsterCurrentEquippedItem e EquipItemInSlot no mesmo espaço). Saída: dev\sonda_luneta.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_luneta.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
local im
for _, c in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
    pcall(function() if c:IsValid() and not c:GetFullName():find("Default__", 1, true) then im = im or c end end)
end
if not im then p("sem inventário"); gravar(); return "sem" end
local slot = -1
pcall(function() slot = im.CurrentSlotIndex end)
p("sonda_luneta", os.date(), "espaço atual:", slot)
if type(slot) ~= "number" or slot < 0 then p("sem arma na mão"); gravar(); return "sem arma" end
local okH, eH = pcall(function() im:HolsterCurrentEquippedItem(true, true) end)
p("guardar (sem animação):", okH, eH)
gravar()
local n, h = 0, nil
h = _G.HS3_LOOP(400, function()
    n = n + 1
    if n == 2 then
        local okE, eE = pcall(function() im:EquipItemInSlot(slot, false, true) end)
        p("puxar espaço " .. slot .. ":", okE, eE)
    end
    if n >= 6 then
        local s2 = -1
        pcall(function() s2 = im.CurrentSlotIndex end)
        p("espaço depois:", s2)
        gravar()
        _G.HS3_PARAR(h)
    end
end)
return "ok"
