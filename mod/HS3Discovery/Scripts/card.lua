-- Ficha do app dentro do jogo: no lugar do card "Animal avistado" aparece a ficha do Painel do Caçador.
-- Liga/desliga: card_jogo.txt ("1" liga). Só é instalado ao abrir o jogo com ele ligado.
--
-- Caminho da ficha (rápido, ~0,3 s):
--  1. o gancho do binóculo (main.lua) anota o animal em _G.HS3_CARDJ.pend (com os números do binóculo);
--  2. aqui, no laço do jogo, escrevemos cards\pedido.txt e escondemos na hora a área de avisos do jogo
--     (o card do jogo não chega a piscar);
--  3. o app desenha a ficha (Pillow, sem navegador) e escreve cards\pronto.txt = "<id>\t<arquivo.png>";
--  4. a ficha aparece no HUD do jogo, à direita, por TEMPO segundos. Se o app não responder em 1,5 s,
--     a área de avisos volta e o card do jogo aparece normal.
--
-- Segurança (testes de 29/11):
--  * a ficha fica no HUD (W_HS3DefaultHUDLayout_C), não dentro do card do jogo: o jogo cria um card novo
--    a cada marcação e some com ele sozinho.
--  * um gancho só (o do binóculo); todo objeto checado com IsValid antes de cada chamada;
--    nada de varrer todas as imagens do jogo; nada de tabela Lua como estrutura do jogo.
local M = {}
_G.HS3_CARDJ = _G.HS3_CARDJ or { pend = nil, instalado = false }
local C = _G.HS3_CARDJ
local VISIVEL_SEM_TOQUE, RECOLHIDO = 4, 1
local DIREITA, CENTRO = 3, 2          -- EHorizontalAlignment / EVerticalAlignment (0 = esticar)
local TEMPO = 7                       -- segundos que a ficha fica na tela
local ESPERA = 2.5                    -- sem resposta do app nesse tempo: devolve o card do jogo
local LIMITE_ZONA = 12                -- segundos no máximo esperando o card do jogo sumir sozinho

local function ok(o) return o ~= nil and o:IsValid() end
local function existe(p) local f = io.open(p, "rb"); if f then f:close(); return true end; return false end
local function ler(p) local f = io.open(p, "rb"); if not f then return nil end; local v = f:read("*a"); f:close(); return v end

local function ligado(DIR) local v = ler(DIR .. "card_jogo.txt"); return v ~= nil and v:find("1") ~= nil end

-- área de avisos do jogo (onde nasce o card "Animal avistado"): some/volta pela opacidade
local function zonaVisivel(sim)
    local z = FindFirstOf("B_NotificationZoneSingle_C")
    if ok(z) then z:SetRenderOpacity(sim and 1.0 or 0.0) end
end

-- o card do jogo ainda está na área de avisos? (ele vive mais que a nossa ficha; se a área voltasse antes,
-- o card original aparecia por um instante no fim — relatado em 30/11)
local function zonaOcupada()
    local z = FindFirstOf("B_NotificationZoneSingle_C")
    if not ok(z) then return false end
    local n = 0
    pcall(function() n = z.SpawnedNotificationWidgets:GetArrayNum() end)
    return n > 0
end

-- a nossa imagem no HUD do jogo (criada uma vez)
local function imagemHud()
    local hud = FindFirstOf("W_HS3DefaultHUDLayout_C"); if not ok(hud) then return nil end
    local tree = hud.WidgetTree; if not ok(tree) then return nil end
    local raiz = tree.RootWidget; if not ok(raiz) then return nil end
    local n = raiz:GetChildrenCount()
    for k = 0, n - 1 do
        local c = raiz:GetChildAt(k)
        if ok(c) and c:GetFName():ToString():find("HS3CardHud") then return c end
    end
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), tree, FName("HS3CardHud"))
    if not ok(img) then return nil end
    img:SetVisibility(RECOLHIDO)
    local slot = raiz:AddChildToOverlay(img)
    if ok(slot) then
        pcall(function() slot:SetHorizontalAlignment(DIREITA) end)
        pcall(function() slot:SetVerticalAlignment(CENTRO) end)
    end
    return img
end

local function esconderFicha()
    local img = imagemHud(); if ok(img) then img:SetVisibility(RECOLHIDO) end
end

local function pintar(arquivo)
    local img = imagemHud(); if not ok(img) then return false end
    local pc = FindFirstOf("HS3PlayerController"); if not ok(pc) then return false end
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"); if not ok(krl) then return false end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo); if not ok(tex) then return false end
    img:SetBrushFromTexture(tex, true)
    img:SetVisibility(VISIVEL_SEM_TOQUE)
    return true
end

local function num(v) return v == nil and "" or tostring(v) end

local function pedir(DIR, p)
    local d = p.dados or {}
    local pos = d.pos or {}
    local linha = table.concat({ num(p.id), num(d.especie), num(d.sexo), num(d.genetica), num(d.potencial),
        num(d.idade_dias), num(d.lendario), num(pos.x), num(pos.y), num(pos.z), tostring(C.voltas or 0) }, "\t")
    local f = io.open(DIR .. "cards\\pedido.tmp", "wb")
    if f then f:write(linha); f:close(); os.remove(DIR .. "cards\\pedido.txt"); os.rename(DIR .. "cards\\pedido.tmp", DIR .. "cards\\pedido.txt") end
end

function C.passo(DIR)
    local p = C.pend
    if not p then return end
    -- relógio do laço (50 ms por volta): os.clock() conta tempo de CPU e corre mais rápido que o relógio de verdade
    local agora = (C.voltas or 0) * 0.05
    p.t0 = p.t0 or agora
    if p.ligado == nil then
        p.ligado = ligado(DIR)
        if not p.ligado then
            zonaVisivel(true); esconderFicha(); C.pend = nil
            return
        end
    end
    if p.novo then
        p.novo = false
        pedir(DIR, p)
        zonaVisivel(false)                   -- o card do jogo nem aparece
    end
    -- a ficha pronta (ou atualizada: o app reescreve com o peso quando ele chega)
    local pronto = ler(DIR .. "cards\\pronto.txt")
    if pronto then
        local id, arq = pronto:match("^(%-?%d+)\t(.+)$")
        if id == tostring(p.id) and arq and arq ~= p.arquivo then
            local caminho = DIR .. "cards\\" .. arq
            if existe(caminho) and pintar(caminho) then
                p.arquivo = arq
                p.desde = p.desde or agora
            end
        end
    end
    if p.fim then
        -- nossa ficha já saiu; a área de avisos só volta quando o card do jogo terminar de sumir
        if not zonaOcupada() or agora - p.fim > LIMITE_ZONA then zonaVisivel(true); C.pend = nil end
        return
    end
    if p.desde then
        zonaVisivel(false)                   -- o jogo pode ter mostrado outro aviso por cima
        if agora - p.desde > TEMPO then
            esconderFicha(); p.fim = agora
        end
    elseif agora - p.t0 > ESPERA then
        zonaVisivel(true)                    -- o app não respondeu: card do jogo normal
        if agora - p.t0 > 4 then esconderFicha(); C.pend = nil end
    end
end

function M.instalar(ctx)
    if C.instalado then return true end
    -- roda na linha do jogo (ver loopJogo no main.lua): nada de linha paralela mexendo no Lua
    local function passo()
        C.voltas = (C.voltas or 0) + 1
        if not C.pend then return end
        local okP, e = pcall(C.passo, ctx.DIR)
        if not okP then
            C.pend = nil
            pcall(zonaVisivel, true)
            if ctx.log then ctx.log("card no jogo: " .. tostring(e)) end
        end
    end
    if _G.HS3_LOOP then _G.HS3_LOOP(50, passo)
    else LoopAsync(50, function() if C.pend then ExecuteInGameThread(passo) end; return false end) end
    C.instalado = true
    if ctx.log then ctx.log("card do app no jogo: pronto") end
    return true
end

return M
