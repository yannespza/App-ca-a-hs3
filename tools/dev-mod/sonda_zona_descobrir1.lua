-- Sonda 1 (04/12): marcar UMA zona de bando como descoberta no mapa do jogo, escrevendo no estado de descobertas do
-- save (NavigationSaveData.DiscoverStatusLists[nível].DiscoveryStatesList: {ActorHash, DiscoveryStatus}).
-- Item NOVO montado de tabela Lua (como as barracas), nunca cópia de outro item (crash 11). Só uma zona.
-- Zona: cama do veado-de-cauda-branca a ~280 m (hash 574018196), bando já aprendido pelo app.
-- Saída: dev\sonda_zona_descobrir1.txt
local HASH = 574018196
local TAG = "Map.UI.POI.Discovered"
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_zona_descobrir1.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end

local nav = FindFirstOf("LevelNavigationDataAsset")
local nome = ok(nav) and nav.MapName:ToString() or nil
local save
for _, o in ipairs(FindAllOf("NavigationSaveData") or {}) do
    if ok(o) and not o:GetFullName():find("Default__") then save = o end
end
p("nível:", nome, "| save:", ok(save) and save:GetFullName() or "nil")
if not (nome and ok(save)) then gravar(); return "sem save" end

local lista
save.DiscoverStatusLists:ForEach(function(_, e)
    local d = e:get()
    if d.LevelName:ToString() == nome then lista = d.DiscoveryStatesList end
end)
if not lista then p("lista do nível não achada"); gravar(); return "sem lista" end
local n = lista:GetArrayNum()
p("descobertas antes:", n)
local ja
lista:ForEach(function(i, st)
    local s = st:get()
    if s.ActorHash == HASH then ja = { i = i, tag = s.DiscoveryStatus.TagName:ToString() } end
end)
if ja then
    p("a zona já está na lista (", ja.i, ") com estado", ja.tag)
    if ja.tag ~= TAG then
        local okS, eS = pcall(function() lista[ja.i].DiscoveryStatus = { TagName = FName(TAG) } end)
        p("trocar o estado:", tostring(okS), tostring(eS))
    end
else
    local okA, eA = pcall(function() lista[n + 1] = { ActorHash = HASH, DiscoveryStatus = { TagName = FName(TAG) } } end)
    p("acrescentar:", tostring(okA), tostring(eA))
    p("descobertas depois:", lista:GetArrayNum())
    pcall(function()
        local s = lista[lista:GetArrayNum()]
        p("último item:", s.ActorHash, s.DiscoveryStatus.TagName:ToString())
    end)
end
gravar()
return "ok"
