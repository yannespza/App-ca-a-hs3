-- Pontos do app como ícones de verdade no mapa do jogo (mapa grande e GPS): as barracas do app (viagem) e os
-- animais marcados nos últimos 2 dias. Liga em Ajustes do app.
--
-- Como o jogo faz: os pontos do mapa ficam em NavigationContentComponent.NavigationActorDataMap
-- (tipo de ícone -> lista de NavigationActorData: Hash, Transform, FastTravelTransforms, IconNameOverride, ExtraTags...).
-- O painel do mapa (W_HS3MapPanel_C, o mesmo do GPS) cria um ícone para cada dado com OnNavigationActorAdded;
-- o ícone guarda uma CÓPIA dos dados (o clique de viagem usa a cópia). Testado em 30/11:
--   * barraca = cópia de um acampamento com os 4 FastTravelTransforms a 2 m da barraca -> viagem do próprio jogo;
--   * sem a etiqueta Map.Icon.IsDiscoverable o ponto aparece sem precisar de registro no save;
--   * o desenho do ícone é trocado pelo PNG do app (IconImage) e o fundo hexagonal fica invisível.
-- Tudo só na memória desta sessão: nada é gravado no save. Ao trocar de mapa o jogo refaz a lista e o mod recoloca.
--
-- Entrada: mapa_app.txt (feito pelo app): "#versao <n> <reserva>" e linhas "chave\ttipo\ticone\tx\ty\tz\tnome".
-- Segurança: só números e textos ficam guardados no Lua entre chamadas; objetos do jogo são procurados de novo
-- a cada vez e checados com IsValid; nenhum gancho.
local M = {}
_G.HS3_MAPAPP = _G.HS3_MAPAPP or { nivel = nil, versao = nil, hashes = {}, parados = {}, conta = 0 }
local S = _G.HS3_MAPAPP
local TIPO = { barraca = "DA_Campsite_MapIconData", info = "DA_HuntingStructure_MapIconData" }
local LONGE = 99000000

local function ok(o) return o ~= nil and o:IsValid() end

local function hashDe(chave)
    local h = 5381
    for i = 1, #chave do h = (h * 33 + chave:byte(i)) % 268435456 end
    return 1342177280 + h          -- 0x50000000 + 28 bits: longe dos hashes do jogo (positivos e negativos aleatórios)
end

local function lerLista(DIR)
    local f = io.open(DIR .. "mapa_app.txt", "rb")
    if not f then return nil end
    local t = f:read("*a"); f:close()
    local versao, nivel = t:match("^#versao%s+(%S+)%s+(%S+)")
    if not versao then return nil end
    local itens = {}
    for linha in t:gmatch("[^\r\n]+") do
        if linha:sub(1, 1) ~= "#" then
            local c, tp, ic, x, y, z, nome = linha:match("^([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t(.*)$")
            if c and TIPO[tp] then
                itens[#itens + 1] = { chave = c, tipo = tp, icone = ic, x = tonumber(x), y = tonumber(y), z = tonumber(z) or 0, nome = nome }
            end
        end
    end
    return { versao = versao, nivel = nivel, itens = itens }
end

-- listas do jogo dos dois tipos de ícone que usamos (só válidas dentro desta chamada)
local function listas()
    local content = FindFirstOf("NavigationContentComponent")
    if not ok(content) then return nil end
    local r = {}
    content.NavigationActorDataMap:ForEach(function(k, v)
        local nome = k:get().PrimaryAssetName:ToString()
        for tp, chave in pairs(TIPO) do if nome == chave then r[tp] = v:get().ActorDataArray end end
    end)
    if not r.barraca or not r.info then return nil end
    -- listas ainda vazias (mapa carregando): espera; o modelo de cada ícone novo é o 1º item da lista
    if r.barraca:GetArrayNum() == 0 or r.info:GetArrayNum() == 0 then return nil end
    return r
end

local function indice(arr)
    local idx = {}
    for i = 1, arr:GetArrayNum() do idx[arr[i].Hash] = i end
    return idx
end

local function trocarEtiquetas(e, viagem)
    local tg = e.ExtraTags.GameplayTags
    for i = 1, tg:GetArrayNum() do
        local n = tg[i].TagName:ToString()
        if n == "Map.Icon.IsDiscoverable" or n == "Map.Icon.ChildDiscoverable" or (not viagem and n == "Map.Icon.FastTravelLocation") then
            tg[i].TagName = FName(viagem and "Map.Icon.FastTravelLocation" or "Map.Filter.Structures")
        end
    end
end

local function preencher(e, it)
    e.ParentHash = -1
    e.Transform.Translation.X, e.Transform.Translation.Y, e.Transform.Translation.Z = it.x, it.y, it.z
    pcall(function() e.IconNameOverride = FText(it.nome) end)
    trocarEtiquetas(e, it.tipo == "barraca")
    if it.tipo == "barraca" then
        local ft = e.FastTravelTransforms
        local off = { { 200, 0 }, { -200, 0 }, { 0, 200 }, { 0, -200 } }
        for i = 1, ft:GetArrayNum() do
            local o = off[((i - 1) % 4) + 1]
            ft[i].Translation.X, ft[i].Translation.Y, ft[i].Translation.Z = it.x + o[1], it.y + o[2], it.z + 60
        end
    end
end

-- tira um ponto do mapa e guarda a vaga (o jogo não deixa apagar da lista; a vaga é reaproveitada)
local function estacionar(painel, e, tp)
    pcall(function() painel:OnNavigationActorRemoved(e) end)
    local h = 1879048192 + S.conta; S.conta = S.conta + 1     -- 0x70000000+: vagas
    e.Hash = h
    e.Transform.Translation.X, e.Transform.Translation.Y = LONGE, LONGE
    pcall(function() e.IconNameOverride = FText("") end)
    pcall(function() e.FastTravelTransforms[1].Translation.X = LONGE end)
    S.parados[tp] = S.parados[tp] or {}
    table.insert(S.parados[tp], h)
end

local function tirarTudo(painel, ls)
    for chave, info in pairs(S.hashes) do
        local arr = ls and ls[info.tipo]
        if arr then
            local idx = indice(arr)
            local i = idx[info.hash]
            if i then estacionar(painel, arr[i], info.tipo) end
        end
    end
    S.hashes = {}
end

-- desenho do app no ícone (a textura importada fica presa ao ícone; aqui só vive durante a chamada)
local function pintar(painel, ls, DIR, itensPorChave)
    local pc = FindFirstOf("HS3PlayerController")
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    if not (ok(pc) and ok(krl)) then return end
    local texturas = {}
    for chave, info in pairs(S.hashes) do
        local arr = ls[info.tipo]
        local idx = info.i and arr[info.i] and arr[info.i].Hash == info.hash and info.i or indice(arr)[info.hash]
        info.i = idx
        if idx then
            local w = nil
            pcall(function() w = painel:GetWigetForActorData(arr[idx]) end)
            if ok(w) then
                local nossa = false
                pcall(function() nossa = w.IconImage.Brush.ResourceObject:GetFullName():find("Transient") ~= nil end)
                if not nossa then
                    local tex = texturas[info.icone]
                    if not ok(tex) then
                        tex = krl:ImportFileAsTexture2D(pc, DIR .. "icones\\" .. info.icone .. ".png")
                        texturas[info.icone] = tex
                    end
                    if ok(tex) then
                        pcall(function() w.IconImage:SetBrushFromTexture(tex, false) end)
                        pcall(function() w.BackgroundImage:SetRenderOpacity(0.0) end)
                        pcall(function() w.IconSmallImage:SetRenderOpacity(0.0) end)
                        local esc = info.tipo == "barraca" and 0.85 or 0.6
                        pcall(function() w:SetRenderScale({ X = esc, Y = esc }) end)
                    end
                end
            end
        end
    end
end

function M.sincronizar(ctx)
    local DIR, log = ctx.DIR, ctx.log
    local painel = FindFirstOf("W_HS3MapPanel_C")
    if not ok(painel) then return end
    -- mapa novo: o jogo refez as listas (os nossos pontos sumiram junto)
    if S.nivel ~= ctx.nivel then S.nivel, S.versao, S.hashes, S.parados = ctx.nivel, nil, {}, {} end
    local lista = lerLista(DIR)
    local ls = listas()
    if not ls then return end
    if not lista or lista.nivel ~= ctx.nivel then
        if next(S.hashes) then tirarTudo(painel, ls); S.versao = nil; log("mapa do app: pontos retirados") end
        return
    end
    -- conferência barata: se o jogo refez a lista sem trocar de mapa, recoloca tudo
    if S.versao == lista.versao then
        local _, info = next(S.hashes)
        if info and not indice(ls[info.tipo])[info.hash] then S.versao, S.hashes = nil, {} end
    end
    if S.versao ~= lista.versao then
        local novos, mudou, tirou = 0, 0, 0
        local idxB, idxI = indice(ls.barraca), indice(ls.info)
        local IDX = { barraca = idxB, info = idxI }
        local querem = {}
        for _, it in ipairs(lista.itens) do querem[it.chave] = it end
        -- tira os que saíram
        for chave, info in pairs(S.hashes) do
            local it = querem[chave]
            if not it or it.tipo ~= info.tipo then
                local i = IDX[info.tipo][info.hash]
                if i then estacionar(painel, ls[info.tipo][i], info.tipo) end
                S.hashes[chave] = nil; tirou = tirou + 1
            end
        end
        -- põe/atualiza os que estão na lista (no máximo 60 novos por vez: o resto entra nas próximas chamadas, sem travar o jogo)
        local completo = true
        for _, it in ipairs(lista.itens) do
          if novos >= 60 and not S.hashes[it.chave] then completo = false else
            local arr = ls[it.tipo]
            local info = S.hashes[it.chave]
            local e = nil
            if info then
                local i = IDX[it.tipo][info.hash]
                if i then e = arr[i] end
            end
            if e then
                if info.x ~= it.x or info.y ~= it.y or info.nome ~= it.nome then
                    pcall(function() painel:OnNavigationActorRemoved(e) end)
                    preencher(e, it)
                    pcall(function() painel:OnNavigationActorAdded(e) end)
                    info.x, info.y, info.nome, info.icone = it.x, it.y, it.nome, it.icone
                    mudou = mudou + 1
                end
            else
                local h = hashDe(it.chave)
                local vagas = S.parados[it.tipo] or {}
                local i = nil
                while #vagas > 0 and not i do
                    local hv = table.remove(vagas)
                    i = IDX[it.tipo][hv]
                end
                if not i then
                    local n = arr:GetArrayNum()
                    arr[n + 1] = arr[1]
                    if arr:GetArrayNum() ~= n + 1 then log("mapa do app: a lista do jogo não cresceu"); break end
                    i = n + 1
                end
                e = arr[i]
                e.Hash = h
                preencher(e, it)
                pcall(function() painel:OnNavigationActorAdded(e) end)
                S.hashes[it.chave] = { hash = h, tipo = it.tipo, icone = it.icone, x = it.x, y = it.y, nome = it.nome, i = i }
                IDX[it.tipo][h] = i
                novos = novos + 1
            end
          end
        end
        if completo then S.versao = lista.versao end
        if novos + mudou + tirou > 0 then log(string.format("mapa do app: %d novos, %d atualizados, %d retirados", novos, mudou, tirou)) end
    end
    pintar(painel, ls, DIR)
end

return M
