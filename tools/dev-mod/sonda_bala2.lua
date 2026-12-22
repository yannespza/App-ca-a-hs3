-- Sonda bala 2 (22/12): a correção (mochila.lua › M.repuxar) no jogo, com dev\mochila_nova.lua. Beretta BRX1 na mão: põe .300 WM,
-- chama repuxar e lê a etiqueta; volta para .30-06 do mesmo jeito; troca a munição com a arma guardada (não pode mexer na
-- mão). Devolve o espaço que estava na mão. Não atira nem grava o save. Saída: dev\sonda_bala2.txt
local ARMA, OUTRA, VOLTA, SLOT = "DA_Beretta_BRX1_C_StoreItem", "D_Ammo_300_WM_StoreItem", "D_Ammo_30_06_StoreItem", 4
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bala2.txt", "w")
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
        local g = im.EquippedInstance
        r = r .. "espaço " .. tostring(im.CurrentSlotIndex) .. " | "
        if not ok(g) then r = r .. "mão vazia"; return end
        local nome = g:GetClass():GetFName():ToString()
        r = r .. nome
        if nome:find("^B_GunInstance_Beretta") then r = r .. " | calibre na arma: " .. g.CachedAmmoTag.TagName:ToString() end
    end)
    if not certo then r = r .. " ERRO " .. tostring(e) end
    p(r); gravar()
end
local im0 = inventario()
if not ok(im0) then p("sem inventário"); gravar(); return "sem inventário" end
local antes = im0.CurrentSlotIndex
local mo = loadfile(HS3.dir .. "dev\\mochila_nova.lua")()
local ctx = { log = function(m) p("  mod: " .. tostring(m)) end, emit = function() end, tagName = HS3.tagName, DIR = HS3.dir }
local function trocar(m) mo.municao(ctx, ARMA, m) end
local function repuxar() p("  repuxar: " .. tostring(mo.repuxar(ctx))) end
local function puxar(s) inventario():EquipItemInSlot(s, false, true) end
local passos = {
    [1] = function() ler("0 como estava"); inventario():HolsterCurrentEquippedItem(true, true) end,
    [3] = function() puxar(SLOT) end,
    [6] = function() ler("1 Beretta na mão"); trocar(OUTRA) end,
    [8] = function() ler("2 .300 WM posta"); repuxar() end,
    [12] = function() ler("3 depois do repuxar"); trocar(VOLTA) end,
    [14] = function() repuxar() end,
    [18] = function() ler("4 de volta para .30-06"); inventario():HolsterCurrentEquippedItem(true, true) end,
    [20] = function() if type(antes) == "number" and antes >= 0 then puxar(antes) end end,
    [23] = function() ler("5 outra coisa na mão"); trocar(VOLTA); repuxar() end,
    [26] = function() ler("6 fim") end,
}
local n, h = 0, nil
h = _G.HS3_LOOP(500, function()
    n = n + 1
    if passos[n] then local c, e = pcall(passos[n]); if not c then p("passo " .. n .. " ERRO " .. tostring(e)); gravar() end end
    if n >= 26 then _G.HS3_PARAR(h) end
end)
return "rodando"
