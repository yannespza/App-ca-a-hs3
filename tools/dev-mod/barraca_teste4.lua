-- Teste (01/12): pôr UMA barraca de teste no mapa do jogo, 30 m a leste de você, com viagem rápida,
-- SEM copiar listas do jogo (o jeito antigo, arr[n+1] = arr[1], dividia memória e fechou o jogo).
-- Aqui a gente monta os dados numa tabela Lua nova e entrega para a função do próprio jogo
-- (NavigationPlayerStateComponent:NavigationActorAddedOrUpdated): quem guarda é o jogo, com memória dele.
-- Saída: dev\barraca_teste4.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\barraca_teste4.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("barraca_teste4 " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and o:IsValid() end

local nav = FindFirstOf("NavigationPlayerStateComponent")
local pc = FindFirstOf("HS3PlayerController")
if not (ok(nav) and ok(pc)) then log("sem nav/pc"); return "sem nav" end
local content = nav.MapContent
if not ok(content) then log("sem MapContent"); return "sem content" end

-- 1) lê (só leitura) um acampamento do jogo como modelo
local modelo = nil
local nCamp = 0
content.NavigationActorDataMap:ForEach(function(k, v)
    if k:get().PrimaryAssetName:ToString() == "DA_Campsite_MapIconData" then
        local arr = v:get().ActorDataArray
        nCamp = arr:GetArrayNum()
        if nCamp > 0 then
            local e = arr[1]
            modelo = { tipo = e.MapIconDataId.PrimaryAssetType.Name:ToString(), nome = e.MapIconDataId.PrimaryAssetName:ToString(),
                       wtags = {}, xtags = {}, nft = e.FastTravelTransforms:GetArrayNum(),
                       inworld = e.bNeedsInWorldDisplay, dist = e.InWorldDisplayDistance }
            e.WidgetTypeTags.GameplayTags:ForEach(function(_, t) modelo.wtags[#modelo.wtags + 1] = t:get().TagName:ToString() end)
            e.ExtraTags.GameplayTags:ForEach(function(_, t) modelo.xtags[#modelo.xtags + 1] = t:get().TagName:ToString() end)
        end
    end
end)
if not modelo then log("nenhum acampamento no mapa"); return "sem modelo" end
log("acampamentos no mapa: " .. nCamp)
log("modelo: " .. modelo.tipo .. ":" .. modelo.nome .. " ft=" .. modelo.nft .. " inworld=" .. tostring(modelo.inworld))
log("  widget tags: " .. table.concat(modelo.wtags, ", "))
log("  extra tags: " .. table.concat(modelo.xtags, ", "))

-- 2) posição: 30 m a leste do jogador
local x, y, z = -141033.059, -160249.1525, -36289.5199   -- "Barraca 1" criada no app (01/12)
local function tf(dx, dy) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = x + dx, Y = y + dy, Z = z + 60 }, Scale3D = { X = 1, Y = 1, Z = 1 } } end
local function tags(lista, tirar)
    local t = {}
    for _, n in ipairs(lista) do
        if not tirar[n] then t[#t + 1] = { TagName = FName(n) } end
    end
    return { GameplayTags = t, ParentTags = {} }
end
-- sem "descobrível": aparece sem precisar de registro no save (visto em 30/11)
local tirar = { ["Map.Icon.IsDiscoverable"] = true, ["Map.Icon.ChildDiscoverable"] = true }
local xt = tags(modelo.xtags, tirar)
local temFT = false
for _, t in ipairs(xt.GameplayTags) do if t.TagName:ToString() == "Map.Icon.FastTravelLocation" then temFT = true end end
if not temFT then table.insert(xt.GameplayTags, { TagName = FName("Map.Icon.FastTravelLocation") }) end

local dados = {
    Hash = 1342177280 + 5001,
    MapIconDataId = { PrimaryAssetType = { Name = FName(modelo.tipo) }, PrimaryAssetName = FName(modelo.nome) },
    IconNameOverride = FText("Barraca 1 (app)"),
    Transform = tf(0, 0),
    FastTravelTransforms = { tf(200, 0), tf(-200, 0), tf(0, 200), tf(0, -200) },
    WidgetTypeTags = tags(modelo.wtags, {}),
    ExtraTags = xt,
    bNeedsInWorldDisplay = false,
    InWorldDisplayDistance = 0,
    ParentHash = -1,
}
-- 4º jeito: a lista de acampamentos do jogo ganha um item NOVO, montado da tabela (não é cópia de outro item:
-- a cópia antiga dividia as listas internas com o acampamento original e fechou o jogo).
local arr = nil
content.NavigationActorDataMap:ForEach(function(k, v)
    if k:get().PrimaryAssetName:ToString() == "DA_Campsite_MapIconData" then arr = v:get().ActorDataArray end
end)
local n = arr:GetArrayNum()
local ft1 = arr[1].FastTravelTransforms:GetArrayNum()
local okC, err = pcall(function() arr[n + 1] = dados end)
log("item novo na lista: " .. (okC and "OK" or ("ERRO " .. tostring(err))) .. " (" .. n .. " -> " .. arr:GetArrayNum() .. ")")
if okC and arr:GetArrayNum() == n + 1 then
    local e = arr[n + 1]
    log("  hash " .. tostring(e.Hash) .. " viagem " .. e.FastTravelTransforms:GetArrayNum() .. " pos " .. math.floor(e.Transform.Translation.X) .. "," .. math.floor(e.Transform.Translation.Y))
    log("  acampamento 1 continua com " .. arr[1].FastTravelTransforms:GetArrayNum() .. " pontos de viagem (era " .. ft1 .. ")")
    local tg = {}
    pcall(function() e.ExtraTags.GameplayTags:ForEach(function(_, t) tg[#tg + 1] = t:get().TagName:ToString() end) end)
    log("  etiquetas: " .. table.concat(tg, ", "))
    local p = FindFirstOf("W_HS3MapPanel_C")
    if ok(p) then
        local okA, eA = pcall(function() p:OnNavigationActorAdded(e) end)
        log("  tela do mapa: " .. (okA and "OK" or tostring(eA)))
        local w = nil
        pcall(function() w = p:GetWigetForActorData(e) end)
        log("  ícone: " .. tostring(w ~= nil and w:IsValid() and w:GetFullName():sub(-60) or "nenhum"))
    end
end



-- 3) conferência: a lista de acampamentos cresceu? (só conta)
local depois = 0
content.NavigationActorDataMap:ForEach(function(k, v)
    if k:get().PrimaryAssetName:ToString() == "DA_Campsite_MapIconData" then depois = v:get().ActorDataArray:GetArrayNum() end
end)
log("acampamentos depois: " .. depois)
return "teste 4 da barraca: " .. nCamp .. " -> " .. depois
