-- Teste 5: completa o item novo da barraca (criado no teste 4) com as listas internas: pontos de viagem e etiquetas.
-- Cada lista do item novo é dele (começou vazia), então crescer ela não mexe em nada do jogo.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\barraca_teste5.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("barraca_teste5 " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and o:IsValid() end
local HASH = 1342177280 + 5001
local x, y, z = -141033.059, -160249.1525, -36289.5199
local nav = FindFirstOf("NavigationPlayerStateComponent")
local content = nav.MapContent
local arr = nil
content.NavigationActorDataMap:ForEach(function(k, v)
    if k:get().PrimaryAssetName:ToString() == "DA_Campsite_MapIconData" then arr = v:get().ActorDataArray end
end)
local e, idx = nil, nil
for i = 1, arr:GetArrayNum() do if arr[i].Hash == HASH then e, idx = arr[i], i end end
if not e then log("item da barraca não achado"); return "sem item" end
log("item " .. idx .. " de " .. arr:GetArrayNum())
local id = "?"
pcall(function() id = e.MapIconDataId.PrimaryAssetType.Name:ToString() .. ":" .. e.MapIconDataId.PrimaryAssetName:ToString() end)
log("  ícone: " .. id)
if id ~= "NavigationIconData:DA_Campsite_MapIconData" then
    local okI, eI = pcall(function()
        e.MapIconDataId.PrimaryAssetType.Name = FName("NavigationIconData")
        e.MapIconDataId.PrimaryAssetName = FName("DA_Campsite_MapIconData")
    end)
    log("  ícone acertado: " .. (okI and "OK" or tostring(eI)))
end
local function tf(dx, dy) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = x + dx, Y = y + dy, Z = z + 60 }, Scale3D = { X = 1, Y = 1, Z = 1 } } end
local okF, eF = pcall(function()
    local ft = e.FastTravelTransforms
    local offs = { { 200, 0 }, { -200, 0 }, { 0, 200 }, { 0, -200 } }
    for i, o in ipairs(offs) do
        if ft:GetArrayNum() < i then ft[i] = tf(o[1], o[2]) end
    end
end)
log("  pontos de viagem: " .. (okF and "OK" or tostring(eF)) .. " -> " .. e.FastTravelTransforms:GetArrayNum())
local function porTags(cont, nomes)
    local g = cont.GameplayTags
    for i, n in ipairs(nomes) do
        if g:GetArrayNum() < i then g[i] = { TagName = FName(n) } end
    end
    return g:GetArrayNum()
end
local okT, eT = pcall(function()
    log("  etiquetas de tela: " .. porTags(e.WidgetTypeTags, { "Map.WidgetType.All" }))
    log("  etiquetas extras: " .. porTags(e.ExtraTags, { "Map.Icon.FastTravelLocation", "Map.Filter.Structures" }))
end)
if not okT then log("  etiquetas: ERRO " .. tostring(eT)) end
pcall(function() e.ParentHash = -1 end)
pcall(function() e.IconNameOverride = FText("Barraca 1 (app)") end)
-- a tela do mapa: tira (se tinha) e põe de novo, agora com os dados completos
local p = FindFirstOf("W_HS3MapPanel_C")
if ok(p) then
    pcall(function() p:OnNavigationActorRemoved(e) end)
    local okA, eA = pcall(function() p:OnNavigationActorAdded(e) end)
    log("  tela do mapa: " .. (okA and "OK" or tostring(eA)))
    local w = nil
    pcall(function() w = p:GetWigetForActorData(e) end)
    log("  ícone na tela: " .. tostring(w ~= nil and w:IsValid() and w:GetFullName():sub(-60) or "nenhum"))
end
pcall(function() nav:NavigationActorAddedOrUpdated(e) end)
log("  avisado ao jogo (NavigationActorAddedOrUpdated)")
return "teste 5 da barraca"
