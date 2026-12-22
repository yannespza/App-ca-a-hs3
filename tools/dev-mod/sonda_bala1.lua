-- Sonda bala 1 (22/12): a arma na mão guarda o calibre numa etiqueta própria (HS3GunInstance.CachedAmmoTag). Troca a munição da
-- Beretta BRX1 com ela na mão e lê a etiqueta antes, depois da troca e depois de guardar e puxar. Volta a .30-06 e o
-- espaço que estava na mão. Não atira. Saída: dev\sonda_bala1.txt
local ARMA, OUTRA, VOLTA, SLOT = "DA_Beretta_BRX1_C_StoreItem", "D_Ammo_300_WM_StoreItem", "D_Ammo_30_06_StoreItem", 4
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bala1.txt", "w")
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
local function ler(rotulo)
    local r = rotulo .. ": "
    local certo, e = pcall(function()
        local im = inventario()
        if not ok(im) then r = r .. "sem inventário"; return end
        local g = im.EquippedInstance
        r = r .. "espaço " .. tostring(im.CurrentSlotIndex) .. " | "
        if not ok(g) then r = r .. "mão vazia"; return end
        local nome = g:GetClass():GetFName():ToString()
        r = r .. nome
        if nome:find("^B_GunInstance_Beretta") then
            r = r .. " | calibre na arma: " .. g.CachedAmmoTag.TagName:ToString()
                .. " | bala na câmara: " .. tostring(g.bHasBulletChambered) .. " | pente: " .. tostring(g.bHasAmmoInMag)
        end
    end)
    if not certo then r = r .. " ERRO " .. tostring(e) end
    p(r); gravar()
end
local im0 = inventario()
if not ok(im0) then p("sem inventário"); gravar(); return "sem inventário" end
local antes = im0.CurrentSlotIndex
local mo = loadfile(HS3.dir .. "Scripts\\mochila.lua")()
local ctx = { log = function(m) p("  mochila: " .. tostring(m)) end, emit = function() end, tagName = HS3.tagName, DIR = HS3.dir }
local function trocar(m) local c, e = pcall(mo.municao, ctx, ARMA, m); if not c then p("troca: ERRO " .. tostring(e)) end end
local function guardar() pcall(function() inventario():HolsterCurrentEquippedItem(true, true) end) end
local function puxar(s) pcall(function() inventario():EquipItemInSlot(s, false, true) end) end
local passos = {
    [1] = function() ler("0 como estava"); guardar() end,
    [3] = function() puxar(SLOT) end,
    [6] = function() ler("1 Beretta na mão") ; trocar(OUTRA) end,
    [7] = function() ler("2 logo depois de pôr .300 WM") end,
    [10] = function() ler("3 três segundos depois"); guardar() end,
    [12] = function() puxar(SLOT) end,
    [15] = function() ler("4 depois de guardar e puxar"); trocar(VOLTA) end,
    [18] = function() ler("5 depois de voltar para .30-06 (sem puxar de novo)"); guardar() end,
    [20] = function() puxar(SLOT) end,
    [23] = function() ler("6 depois de guardar e puxar"); guardar() end,
    [25] = function() if type(antes) == "number" and antes >= 0 then puxar(antes) end end,
    [28] = function() ler("7 fim") end,
}
local n, h = 0, nil
h = _G.HS3_LOOP(500, function()
    n = n + 1
    if passos[n] then local c, e = pcall(passos[n]); if not c then p("passo " .. n .. " ERRO " .. tostring(e)); gravar() end end
    if n >= 28 then _G.HS3_PARAR(h) end
end)
return "rodando"
