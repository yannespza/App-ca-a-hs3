-- Sonda equipar 2 (05/12, usuário fora de casa: "Tem como controlar aí?"): MEXE SÓ NA MÃO DO JOGADOR, como a tecla.
-- Acha o espaço do chamador de veado (GetItemAssetIdFromSlotIndex), põe na mão com EquipItemInSlot(espaço, false, false),
-- 3 s depois roda a sonda chamado 2 (leitura do chamador na mão) e 3 s depois volta a mão para o espaço de antes.
-- Saída: dev\sonda_equipar2.txt (+ dev\sonda_chamado2.txt)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_equipar2.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function inventario()
    local im
    for _, o in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
        pcall(function() if ok(o) and not o:GetFullName():find("Default__") then im = im or o end end)
    end
    return im
end
local im = inventario()
if not ok(im) then p("sem inventário"); gravar(); return "sem inventário" end
local antes = im.CurrentSlotIndex
local alvo
for i = 0, 12 do
    pcall(function()
        local id = im:GetItemAssetIdFromSlotIndex(i)
        local nome = id.PrimaryAssetName:ToString()
        p("espaço " .. i .. ": " .. nome)
        if nome == "ID_Caller_Deer" then alvo = i end
    end)
end
p("mão antes: espaço", antes, "| chamador de veado no espaço", tostring(alvo))
if not alvo then gravar(); return "sem chamador" end
local okE, eE = pcall(function() im:EquipItemInSlot(alvo, false, false) end)
p("equipar:", tostring(okE), tostring(eE))
gravar()
local n = 0
local h
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    if n == 3 then
        local m = inventario()
        pcall(function() p("3 s: na mão", m:GetEquipedItemInstance():GetClass():GetFName():ToString(), "| espaço", m.CurrentSlotIndex) end)
        local chunk, e = loadfile(HS3.dir .. "dev\\sonda_chamado2.lua")
        if chunk then
            local okS, res = pcall(chunk)
            p("sonda chamado 2:", tostring(okS), tostring(res))
        else
            p("sonda chamado 2 não carregou:", tostring(e))
        end
        gravar()
    elseif n == 6 then
        local m = inventario()
        local okV, eV = pcall(function() m:EquipItemInSlot(antes, false, false) end)
        p("voltar para o espaço " .. tostring(antes) .. ":", tostring(okV), tostring(eV))
        gravar()
    elseif n == 9 then
        local m = inventario()
        pcall(function() p("9 s: na mão", m:GetEquipedItemInstance():GetClass():GetFName():ToString(), "| espaço", m.CurrentSlotIndex) end)
        gravar()
        _G.HS3_PARAR(h)
    end
end)
return "ok"
