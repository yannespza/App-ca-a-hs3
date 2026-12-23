-- Sonda bala 3 (22/12 21h06, usuário: "geralmente eu troco sem a arma na mão e pego ela depois"): a Beretta já foi puxada
-- antes, o binóculo vai para a mão (EquipItemInSlot direto, como a tecla), a munição troca com a arma guardada e a arma é
-- puxada. Lê a etiqueta ao puxar e 2 s depois; repete voltando para .30-06. Também com outra troca de arma no meio.
-- Usa a mochila.lua antiga (sem repuxar). Não atira. Devolve munição e mão. Saída: dev\sonda_bala3.txt
local ARMA, OUTRA, VOLTA, SLOT, BINO = "DA_Beretta_BRX1_C_StoreItem", "D_Ammo_300_WM_StoreItem", "D_Ammo_30_06_StoreItem", 4, 1
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bala3.txt", "w")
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
        r = r .. "espaço " .. tostring(im.CurrentSlotIndex) .. " guardada " .. tostring(im.HolsteredSlotIndex) .. " | "
        if not ok(g) then r = r .. "mão vazia"; return end
        r = r .. g:GetFName():ToString()
        if g:GetClass():GetFName():ToString():find("^B_GunInstance_Beretta") then r = r .. " | calibre na arma: " .. g.CachedAmmoTag.TagName:ToString() end
    end)
    if not certo then r = r .. " ERRO " .. tostring(e) end
    p(r); gravar()
end
local im0 = inventario()
if not ok(im0) then p("sem inventário"); gravar(); return "sem inventário" end
local antes = im0.CurrentSlotIndex
local mo = loadfile(HS3.dir .. "dev\\mochila_nova.lua")()
local ctx = { log = function(m) p("  mod: " .. tostring(m)) end, emit = function() end, tagName = HS3.tagName, DIR = HS3.dir }
local function trocar(m) mo.municao(ctx, ARMA, m); _G.HS3_ARMA_TROCADA = nil end
local function por(s) inventario():EquipItemInSlot(s, false, false) end      -- como a tecla: sem forçar
local passos = {
    [1] = function() ler("0 como estava"); por(SLOT) end,
    [6] = function() ler("1 Beretta na mão"); por(BINO) end,
    [11] = function() ler("2 binóculo na mão"); trocar(OUTRA) end,
    [13] = function() por(SLOT) end,
    [14] = function() ler("3 ao puxar (0,5 s)") end,
    [18] = function() ler("4 Beretta puxada depois da troca para .300 WM") end,
    [19] = function() por(BINO) end,
    [24] = function() ler("5 binóculo na mão"); trocar(VOLTA) end,
    [26] = function() por(SLOT) end,
    [31] = function() ler("6 Beretta puxada depois da volta para .30-06") end,
    [32] = function() if type(antes) == "number" and antes >= 0 and antes ~= SLOT then por(antes) end end,
    [37] = function() ler("7 fim") end,
}
local n, h = 0, nil
h = _G.HS3_LOOP(500, function()
    n = n + 1
    if passos[n] then local c, e = pcall(passos[n]); if not c then p("passo " .. n .. " ERRO " .. tostring(e)); gravar() end end
    if n >= 37 then _G.HS3_PARAR(h) end
end)
return "rodando"
