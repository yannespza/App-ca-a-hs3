-- Sonda equipar 1 (05/12): SÓ LEITURA. Funções do inventário do jogador (HS3InventoryManagerComponent e mães)
-- ligadas a equipar/espaço, para o mod pôr o chamador na mão sem tecla. Estado atual: CurrentSlotIndex e o item na mão.
-- Saída: dev\sonda_equipar1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_equipar1.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local im
for _, o in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
    pcall(function() if ok(o) and not o:GetFullName():find("Default__") then im = im or o end end)
end
if not ok(im) then p("sem inventário"); gravar(); return "sem inventário" end
p("inventário:", im:GetFullName())
pcall(function() p("CurrentSlotIndex:", im.CurrentSlotIndex, "| HolsteredSlotIndex:", im.HolsteredSlotIndex,
    "| na mão:", ok(im.EquippedInstance) and im.EquippedInstance:GetClass():GetFName():ToString() or "nada") end)
local cls = im:GetClass()
local n = 0
while ok(cls) and n < 6 do
    local nome = cls:GetFName():ToString()
    if nome == "ActorComponent" or nome == "Object" then break end
    local fns = {}
    pcall(function() cls:ForEachFunction(function(f)
        local fn = f:GetFName():ToString()
        if fn:find("Equip") or fn:find("Slot") or fn:find("Holster") or fn:find("Select") or fn:find("Active") then
            local ps = {}
            pcall(function() f:ForEachProperty(function(pr)
                local t = ""
                pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
                ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
            end) end)
            fns[#fns + 1] = fn .. "(" .. table.concat(ps, " ") .. ")"
        end
    end) end)
    p("== " .. nome .. ": " .. table.concat(fns, ", "))
    local sup
    pcall(function() sup = cls:GetSuperStruct() end)
    cls = sup
    n = n + 1
end
gravar()
return "ok"
