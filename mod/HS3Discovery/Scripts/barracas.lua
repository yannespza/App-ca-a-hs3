-- Barracas do app no mapa do jogo (mapa grande e GPS), com a viagem rápida do próprio jogo (testado em 01/12).
--
-- Entrada: barracas_jogo.txt (feito pelo app): "#versao <v> <nível>" e linhas "id\tx\ty\tz\tnome".
-- Ícone: icones\barraca.png (o mesmo desenho da barraca do mapa do app).
--
-- Como (testes barraca_teste4/5): a lista de acampamentos do jogo (NavigationActorDataMap[DA_Campsite_MapIconData])
-- ganha um item NOVO montado a partir de uma tabela Lua; depois as listas internas desse item (pontos de viagem e
-- etiquetas), que nascem vazias e são só dele, ganham os seus itens. NUNCA copiar um item do jogo para outro
-- (arr[n+1] = arr[1] divide as listas internas e fechou o jogo em 30/11).
-- Barraca desmontada: o item fica "estacionado" longe do mapa e é reaproveitado pela próxima (o jogo não deixa
-- apagar da lista). Nada vai para o save: ao trocar de reserva o jogo refaz a lista e o mod põe de novo.
-- Só números e textos ficam guardados no Lua entre chamadas; objetos do jogo são procurados de novo a cada vez.
local M = {}
_G.HS3_BARRACAS = _G.HS3_BARRACAS or { nivel = nil, versao = nil, itens = {}, vagas = {}, conta = 0 }
local S = _G.HS3_BARRACAS
local LONGE = 99000000

local function ok(o) return o ~= nil and o:IsValid() end

local function hashDe(chave)
    local h = 5381
    for i = 1, #chave do h = (h * 33 + chave:byte(i)) % 268435456 end
    return 1342177280 + h          -- 0x50000000 + 28 bits: longe dos hashes do jogo
end

local function lerArquivo(DIR, nome, emb)
    local f = io.open(DIR .. nome, "rb")
    if not f then return nil end
    local t = f:read("*a"); f:close()
    local versao, nivel = t:match("^#versao%s+(%S+)%s+(%S+)")
    if not versao then return nil end
    local itens = {}
    for linha in t:gmatch("[^\r\n]+") do
        if linha:sub(1, 1) ~= "#" then
            local id, x, y, z, nome_, tipo = linha:match("^([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]*)\t?(.*)$")
            if id and tonumber(x) and tonumber(y) then
                local it = { id = id, x = tonumber(x), y = tonumber(y), z = tonumber(z) or 0, nome = nome_,
                             emb = emb, icone = emb and ("emb_" .. (tipo ~= "" and tipo or "rota") .. ".png") or "barraca.png" }
                if not emb then
                    -- 08/12: barraca com a chegada exata (onde o caçador ficou de pé): "x,y,z" no 6º campo
                    local cx, cy, cz = (tipo or ""):match("^([%-%d%.]+),([%-%d%.]+),([%-%d%.]+)$")
                    if cx then it.cx, it.cy, it.cz = tonumber(cx), tonumber(cy), tonumber(cz) end
                end
                itens[#itens + 1] = it
            end
        end
    end
    return { versao = versao, nivel = nivel, itens = itens }
end

-- 02/12: além das barracas, a emboscada do app (emboscada_jogo.txt: ponto de espera, zona e pontos da rota) vai para
-- o mapa do jogo pelo mesmo caminho, mas SEM viagem rápida (sem a etiqueta FastTravelLocation) e com vagas próprias
-- (um item de emboscada nunca reaproveita um item que já foi barraca, e vice-versa).
local function lerLista(DIR)
    local b = lerArquivo(DIR, "barracas_jogo.txt", false)
    if not b then return nil end
    local e = lerArquivo(DIR, "emboscada_jogo.txt", true)
    if e and e.nivel == b.nivel then
        for _, it in ipairs(e.itens) do b.itens[#b.itens + 1] = it end
        b.versao = b.versao .. "+" .. e.versao
    end
    return b
end

-- lista de acampamentos do jogo (só vale dentro desta chamada)
local function listaCamp()
    local nav = FindFirstOf("NavigationPlayerStateComponent")
    if not ok(nav) then return nil end
    local content = nav.MapContent
    if not ok(content) then return nil end
    local arr = nil
    content.NavigationActorDataMap:ForEach(function(k, v)
        if k:get().PrimaryAssetName:ToString() == "DA_Campsite_MapIconData" then arr = v:get().ActorDataArray end
    end)
    if not arr or arr:GetArrayNum() == 0 then return nil end      -- mapa ainda carregando
    return arr, nav
end

local function indice(arr)
    local idx = {}
    for i = 1, arr:GetArrayNum() do idx[arr[i].Hash] = i end
    return idx
end

local function tf(x, y, z) return { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = x, Y = y, Z = z }, Scale3D = { X = 1, Y = 1, Z = 1 } } end
-- viagem pelo mapa: você chega a 10 m da barraca (4 pontos em volta; 2,5 m acima para não nascer dentro de um barranco)
local OFF = { { -1000, 0 }, { 0, 1000 }, { 0, -1000 }, { 1000, 0 } }
local ALTO = 250

-- completa as listas internas do item (vazias no item novo: são só dele)
local function completar(e, emb)
    local ft = e.FastTravelTransforms
    for i = 1, 4 do if ft:GetArrayNum() < i then ft[i] = tf(0, 0, 0) end end
    local w = e.WidgetTypeTags.GameplayTags
    if w:GetArrayNum() == 0 then w[1] = { TagName = FName("Map.WidgetType.All") } end
    local x = e.ExtraTags.GameplayTags
    if x:GetArrayNum() == 0 then
        if emb then
            x[1] = { TagName = FName("Map.Filter.Structures") }          -- emboscada: só o ícone, sem viagem
        else
            x[1] = { TagName = FName("Map.Icon.FastTravelLocation") }
            x[2] = { TagName = FName("Map.Filter.Structures") }
        end
    end
end

local function posicionar(e, it)
    e.Transform.Translation.X, e.Transform.Translation.Y, e.Transform.Translation.Z = it.x, it.y, it.z
    local ft = e.FastTravelTransforms
    for i = 1, math.min(4, ft:GetArrayNum()) do
        if it.cz then
            -- 08/12 (usuário: em lugar alto a viagem do mapa punha dentro da terra, desmaio): os 4 pontos são a chegada
            -- exata guardada pelo app (30 cm acima do chão medido), a mesma do botão "Ir"
            ft[i].Translation.X, ft[i].Translation.Y, ft[i].Translation.Z = it.cx, it.cy, it.cz + 30
        else
            ft[i].Translation.X, ft[i].Translation.Y, ft[i].Translation.Z = it.x + OFF[i][1], it.y + OFF[i][2], it.z + ALTO
        end
    end
    pcall(function() e.IconNameOverride = FText(it.nome) end)
    e.ParentHash = -1
end

local function painel()
    local p = nil
    pcall(function() p = FindFirstOf("W_HS3MapPanel_C") end)
    return ok(p) and p or nil
end

local function avisar(nav, e, novo)
    local p = painel()
    if p then
        if not novo then pcall(function() p:OnNavigationActorRemoved(e) end) end
        pcall(function() p:OnNavigationActorAdded(e) end)
    end
    pcall(function() nav:NavigationActorAddedOrUpdated(e) end)
end

local function estacionar(arr, i, emb)
    local e = arr[i]
    local p = painel()
    if p then pcall(function() p:OnNavigationActorRemoved(e) end) end
    S.conta = S.conta + 1
    local h = 1879048192 + S.conta            -- 0x70000000+: vagas
    e.Hash = h
    posicionar(e, { x = LONGE, y = LONGE, z = 0, nome = "" })
    if emb then
        S.vagasE = S.vagasE or {}
        S.vagasE[#S.vagasE + 1] = h
    else
        S.vagas[#S.vagas + 1] = h
    end
end

-- desenho da barraca do app no ícone do jogo (a textura fica presa ao ícone; aqui só vive durante a chamada)
local function pintar(arr, DIR)
    local p = painel()
    if not p then return end
    local pc = FindFirstOf("HS3PlayerController")
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    if not (ok(pc) and ok(krl)) then return end
    local idx = indice(arr)
    local texs = {}
    for _, info in pairs(S.itens) do
        local i = idx[info.hash]
        if i then
            local w = nil
            pcall(function() w = p:GetWigetForActorData(arr[i]) end)
            if ok(w) then
                local nossa = false
                pcall(function() nossa = w.IconImage.Brush.ResourceObject:GetFullName():find("Transient") ~= nil end)
                if not nossa or info.trocouIcone then
                    info.trocouIcone = nil
                    local ic = info.icone or "barraca.png"
                    if not ok(texs[ic]) then texs[ic] = krl:ImportFileAsTexture2D(pc, DIR .. "icones\\" .. ic) end
                    local tex = texs[ic]
                    if ok(tex) then
                        pcall(function() w.IconImage:SetBrushFromTexture(tex, false) end)
                        pcall(function() w.BackgroundImage:SetRenderOpacity(0.0) end)
                        pcall(function() w.IconSmallImage:SetRenderOpacity(0.0) end)
                    end
                end
            end
        end
    end
end

-- chamado na linha do jogo a cada ~2 s (main.lua), só dentro de uma reserva e depois do carregamento
function M.sincronizar(ctx)
    local DIR, log = ctx.DIR, ctx.log
    if S.nivel ~= ctx.nivel then S.nivel, S.versao, S.itens, S.vagas, S.vagasE = ctx.nivel, nil, {}, {}, {} end
    local lista = lerLista(DIR)
    local mapaAberto = false
    local p = painel()
    if p then pcall(function() mapaAberto = p:IsVisible() end) end
    local abriu = mapaAberto and not S.aberto
    S.aberto = mapaAberto
    -- nada mudou e o mapa não acabou de abrir: nem olha a lista do jogo
    local quer = lista and lista.nivel == ctx.nivel and lista.versao or "vazia"
    if quer == S.versao and not abriu and not (mapaAberto and (S.pintarAte or 0) > os.time()) then return end
    local arr, nav = listaCamp()
    if not arr then return end
    -- o jogo refez a lista (trocou de reserva sem o mod perceber): recomeça
    local _, um = next(S.itens)
    if um and not indice(arr)[um.hash] then S.itens, S.vagas, S.vagasE, S.versao = {}, {}, {}, nil end
    if quer ~= S.versao then
        local querem = {}
        for _, it in ipairs(lista and lista.nivel == ctx.nivel and lista.itens or {}) do querem[it.id] = it end
        local idx = indice(arr)
        local novos, mudou, tirou = 0, 0, 0
        for id, info in pairs(S.itens) do
            if not querem[id] then
                local i = idx[info.hash]
                if i then estacionar(arr, i, info.emb) end
                S.itens[id] = nil; tirou = tirou + 1
            end
        end
        idx = indice(arr)
        for id, it in pairs(querem) do
            local info = S.itens[id]
            local i = info and idx[info.hash]
            if i then
                if info.x ~= it.x or info.y ~= it.y or info.nome ~= it.nome or info.icone ~= it.icone
                        or info.cx ~= it.cx or info.cy ~= it.cy or info.cz ~= it.cz then
                    posicionar(arr[i], it); avisar(nav, arr[i], false)
                    if info.icone ~= it.icone then info.trocouIcone = true end
                    info.x, info.y, info.nome, info.icone = it.x, it.y, it.nome, it.icone
                    info.cx, info.cy, info.cz = it.cx, it.cy, it.cz
                    mudou = mudou + 1
                end
            else
                local h = hashDe(id)
                local novo = true
                local pool = it.emb and (S.vagasE or {}) or S.vagas
                if it.emb then S.vagasE = pool end
                while #pool > 0 and not i do
                    i = idx[table.remove(pool)]
                    novo = false
                end
                if not i then
                    local n = arr:GetArrayNum()
                    -- item NOVO montado de uma tabela (nunca cópia de outro item do jogo)
                    arr[n + 1] = {
                        Hash = h, ParentHash = -1, bNeedsInWorldDisplay = false, InWorldDisplayDistance = 0,
                        MapIconDataId = { PrimaryAssetType = { Name = FName("NavigationIconData") }, PrimaryAssetName = FName("DA_Campsite_MapIconData") },
                        Transform = tf(it.x, it.y, it.z),
                    }
                    if arr:GetArrayNum() ~= n + 1 then log("barracas: a lista do jogo não cresceu"); break end
                    i = n + 1
                end
                local e = arr[i]
                e.Hash = h
                completar(e, it.emb)
                posicionar(e, it)
                avisar(nav, e, novo)
                S.itens[id] = { hash = h, x = it.x, y = it.y, nome = it.nome, emb = it.emb, icone = it.icone,
                                cx = it.cx, cy = it.cy, cz = it.cz,
                                trocouIcone = not novo }     -- vaga reaproveitada pode estar com o ícone de outro item
                idx[h] = i
                novos = novos + 1
            end
        end
        S.versao = quer
        S.pintarAte = os.time() + 3
        if novos + mudou + tirou > 0 then _G.HS3_MAPA_MEXEU = os.time() end    -- main.lua: 15 s sem ler listas do save
        if novos + mudou + tirou > 0 then log(string.format("mapa do jogo (barracas e emboscada): %d novos, %d mudados, %d tirados", novos, mudou, tirou)) end
    end
    if abriu then S.pintarAte = os.time() + 3 end          -- o jogo refaz os ícones ao abrir o mapa: pinta de novo
    if mapaAberto and next(S.itens) then pintar(arr, DIR) end
end

return M
