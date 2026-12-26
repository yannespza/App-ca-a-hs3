-- O painel do app e o mini-mapa DENTRO do jogo, como os cards (26/12, usuário: "Quero que coloque tudo dentro do jogo...
-- sem precisar dar alt Tab ou ficar janela de navegador por cima. Como os cards e fichas aparecem").
--
-- Quem faz o quê:
--  * o app monta a página num navegador sem janela, manda fotos dela (JPEG em cards\) e lê o mouse e as teclas pelo
--    Windows (bridge\tela_jogo.py). Aqui só se mostra a foto no HUD e se solta o mouse, do jeito da lista de munição.
--  * cards\ptela_cmd.txt (uma linha, campos separados por tab; este script lê e apaga, a cada 0,1 s):
--      abrir seq foto.jpg larg alt        mostra o painel no meio da tela (larg x alt em pontos da tela do jogo)
--      vivo seq                           o app continua aqui (sem isso por LIMITE s, o painel fecha sozinho)
--      fechar seq
--  * cards\ptela_quadro.txt = "seq n foto.jpg larg alt": a foto mais nova do painel (lida a cada PASSO ms com ele aberto)
--  * cards\ptela_estado.txt = "aberta seq" | "recusada seq motivo" | "fechada seq motivo" (o app lê)
--  * cards\ptela_mini.txt = "n foto.jpg canto lado bate" ou "0": o mini-mapa (lido a cada 0,5 s; não é apagado). "bate"
--    muda a cada 3 s enquanto o app está vivo; parado por MINI_LIMITE s, o mini-mapa some.
--  * cards\ptela_mod.txt: este script regrava a cada 10 s enquanto o jogo roda. É assim que o app sabe que o jogo
--    aberto já tem este script (depois de atualizar, só vale ao fechar e abrir o jogo).
--
-- Medido no jogo em 26/12 (sonda_painel1): carregar um JPEG de 1950x1410 leva 9 ms; o do mini-mapa (475 px), 1 ms.
-- Cada foto vira uma textura nova e a antiga só sai da memória na limpeza do jogo: a cada LIMPAR fotos do painel a
-- limpeza é pedida (o jogo já faz uma por minuto sozinho).
-- Segurança: o controle volta ao jogo sempre que o painel fecha, por qualquer motivo. Só funções do próprio jogo.
local M = {}
_G.HS3_PTELA = _G.HS3_PTELA or {}
local L = _G.HS3_PTELA
local PASSO, LIMITE, LIMPAR, MINI_LIMITE = 30, 12, 25, 12
local MINI_LER = 5                     -- o arquivo do mini-mapa é lido a cada 5 voltas (0,5 s); o app o regrava a cada 3 s
local SEM_TOQUE, RECOLHIDO = 3, 1
local ESQ, CENTRO, DIR_, CIMA, BAIXO = 1, 2, 3, 1, 3
local IMG_PAINEL, IMG_MINI = "HS3PainelTela", "HS3MiniMapa"

local function ok(o) return o ~= nil and o:IsValid() end
-- 26/12 (conferência): uma volta deste script levou 962 ms uma vez, com o jogo no menu de pausa, e não deu para saber em
-- que passo. Cada passo que pode demorar (arquivo, imagem, procura de janelas) avisa no registro se passar de 50 ms.
local function demorou(ctx, nome, t0)
    local ms = (os.clock() - t0) * 1000
    if ms >= 50 then ctx.log(string.format("painel no jogo: lento em %s: %d ms", nome, math.floor(ms + 0.5))) end
end
local function estado(ctx, t)
    local f = io.open(ctx.DIR .. "cards\\ptela_estado.txt", "w"); if f then f:write(t); f:close() end
end
local function ler(arq)
    local f = io.open(arq, "rb"); if not f then return nil end
    local t = f:read("*a") or ""; f:close()
    return t
end
local function campos(t)
    local c = {}
    for v in ((t:match("^[^\r\n]*") or "") .. "\t"):gmatch("([^\t]*)\t") do c[#c + 1] = v end
    return c
end
local function foto_ok(nome) return nome ~= nil and nome:match("^[%w_%-]+%.jpg$") ~= nil end

function M.lerPedido(t)
    local c = campos(t)
    local p = { acao = c[1], seq = c[2] }
    if not p.seq or p.seq == "" then return nil end
    if p.acao == "fechar" or p.acao == "vivo" then return p end
    if p.acao ~= "abrir" or #c < 5 then return nil end
    p.foto, p.larg, p.alt = c[3], tonumber(c[4]), tonumber(c[5])
    if not foto_ok(p.foto) or not p.larg or not p.alt or p.larg < 100 or p.alt < 100 then return nil end
    return p
end

function M.lerQuadro(t)
    local c = campos(t)
    local q = { seq = c[1], n = tonumber(c[2]), foto = c[3], larg = tonumber(c[4]), alt = tonumber(c[5]) }
    if not q.seq or not q.n or not foto_ok(q.foto) or not q.larg or not q.alt then return nil end
    return q
end

function M.lerMini(t)
    local c = campos(t)
    local m = { n = tonumber(c[1]), foto = c[2], canto = c[3], lado = tonumber(c[4]), bate = c[5] }
    if not m.n or m.n < 1 or not foto_ok(m.foto) or not m.lado or m.lado < 50 then return nil end
    if not (m.canto == "sd" or m.canto == "se" or m.canto == "id" or m.canto == "ie") then m.canto = "se" end
    return m
end

-- o jogador e as imagens ficam guardados: nada de procurar objeto a cada volta (regra de 02/12, card.lua)
local function jogador()
    if not ok(L.pc) then L.pc = FindFirstOf("HS3PlayerController") end
    return L.pc
end
local function imagem(nome)
    L.imgs = L.imgs or {}
    if ok(L.imgs[nome]) then return L.imgs[nome] end
    local hud = FindFirstOf("W_HS3DefaultHUDLayout_C"); if not ok(hud) then return nil end
    local tree = hud.WidgetTree; if not ok(tree) then return nil end
    local raiz = tree.RootWidget; if not ok(raiz) then return nil end
    for k = 0, raiz:GetChildrenCount() - 1 do
        local c = raiz:GetChildAt(k)
        if ok(c) and c:GetFName():ToString():find(nome, 1, true) then L.imgs[nome] = c; return c end
    end
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), tree, FName(nome))
    if not ok(img) then return nil end
    img:SetVisibility(RECOLHIDO)
    local slot = raiz:AddChildToOverlay(img)
    if ok(slot) then slot:SetHorizontalAlignment(CENTRO); slot:SetVerticalAlignment(CENTRO) end
    L.imgs[nome] = img
    -- imagem nova (o HUD é refeito ao trocar de reserva ou voltar da sede): o que se sabia da anterior não vale
    if nome == IMG_MINI then L.mini_visivel, L.mini_n, L.mini_canto = false, nil, nil end
    return img
end

-- a escala do HUD (1 em 4K): os tamanhos pedidos pelo app são em pixels da tela
local function escala(pc)
    local w = L.wll
    if not ok(w) then w = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary"); L.wll = w end
    local e = ok(w) and w:GetViewportScale(pc) or 1
    if not e or e <= 0 then e = 1 end
    return e
end

-- A foto pode ser menor que o lugar dela na tela (o painel em 4K). Dois jeitos de dar o tamanho, e o segundo só entra
-- se o primeiro não valer neste jogo (conferido uma vez, com a imagem à vista: conferirTamanho):
--   "pedido": a imagem pede o tamanho certo (SetDesiredSizeOverride)
--   "escala": a imagem fica do tamanho da foto e é esticada em volta do meio (SetRenderScale)
local function pintar(pc, img, arquivo, larg, alt)
    local krl = L.krl
    if not ok(krl) then krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"); L.krl = krl end
    if not ok(krl) then return false end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo); if not ok(tex) then return false end
    local e = escala(pc)
    if L.modo ~= "escala" then
        img:SetBrushFromTexture(tex, false)
        if pcall(function() img:SetDesiredSizeOverride({ X = larg / e, Y = alt / e }) end) then return true end
        L.modo = "escala"
    end
    img:SetBrushFromTexture(tex, true)
    local tw, th = tex:Blueprint_GetSizeX(), tex:Blueprint_GetSizeY()
    if tw and th and tw > 0 and th > 0 then img:SetRenderScale({ X = larg / e / tw, Y = alt / e / th }) end
    return true
end

-- com a imagem à vista há um instante: ela ficou do tamanho pedido? Se não, passa a esticar (e tudo é pintado de novo).
-- Tamanho zero é "ainda não foi medida": pergunta de novo depois, nunca troca por causa disso.
local function conferirTamanho(ctx, pc, img, larg)
    if L.modo then return end
    local e = escala(pc)
    local fez, d = pcall(function() return img:GetDesiredSize() end)
    if not fez or not d or not d.X then L.modo = "pedido"; return end
    if d.X <= 0 then return end
    if math.abs(d.X - larg / e) <= 2 then L.modo = "pedido"; return end
    L.modo = "escala"
    ctx.log(string.format("painel no jogo: a imagem ficou com %.0f em vez de %.0f; passa a ser esticada", d.X, larg / e))
    if L.atual then L.atual.n, L.atual.lido = -1, nil end
    L.mini_n = nil
end

local function limpar()
    local ksl = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    if ok(ksl) then pcall(function() ksl:CollectGarbage() end) end
end

-- quantas janelas do jogo (mapa, mochila, menu) estão abertas agora
local function janelas()
    local n = 0
    for _, w in ipairs(FindAllOf("CommonActivatableWidget") or {}) do
        pcall(function() if ok(w) and w:IsActivated() then n = n + 1 end end)
    end
    return n
end
local function wbl() return StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary") end
local function soltarMouse(pc)
    wbl():SetInputMode_UIOnlyEx(pc, nil, 0, true)          -- o jogo não recebe tecla nem clique
    pc.bShowMouseCursor = true
end
local function prenderMouse(a)
    local pc = ok(a.pc) and a.pc or jogador()
    if not ok(pc) then return end
    if janelas() > a.janelas then                          -- abriu o menu do jogo por cima: o mouse continua com ele
        wbl():SetInputMode_GameAndUIEx(pc, nil, 0, false, false)
        return
    end
    wbl():SetInputMode_GameOnly(pc, true)
    pc.bShowMouseCursor = false
end

function M.aberto() return L.atual ~= nil end

function M.fechar(ctx, motivo)
    local a = L.atual
    L.atual = nil
    if not a then return end
    pcall(function() if ok(a.img) then a.img:SetVisibility(RECOLHIDO) end end)
    local t0 = os.clock()
    local fez, e = pcall(prenderMouse, a)
    if not fez then ctx.log("painel no jogo: devolver o mouse: " .. tostring(e)) end
    demorou(ctx, "devolver o mouse", t0); t0 = os.clock()
    estado(ctx, "fechada " .. a.seq .. " " .. motivo)
    demorou(ctx, "gravar o estado", t0); t0 = os.clock()
    limpar()
    demorou(ctx, "pedir a limpeza", t0)
end

local function quadro(ctx, a)
    local t0 = os.clock()
    local t = ler(ctx.DIR .. "cards\\ptela_quadro.txt")
    demorou(ctx, "ler o arquivo da foto do painel", t0)
    if not t or t == a.lido then return end
    a.lido = t
    local q = M.lerQuadro(t)
    if not q or q.seq ~= a.seq or q.n == a.n then return end
    t0 = os.clock()
    local pintou = pintar(a.pc, a.img, ctx.DIR .. "cards\\" .. q.foto, q.larg, q.alt)
    demorou(ctx, "carregar a foto do painel", t0)
    if pintou then
        a.n, a.t0, a.larg, a.alt = q.n, os.time(), q.larg, q.alt
        a.fotos = a.fotos + 1
        if a.fotos % LIMPAR == 0 then limpar() end
    end
end

local function abrir(ctx, p)
    if L.atual then M.fechar(ctx, "outra") end
    local pc = jogador()
    local motivo = nil
    if _G.HS3_TELA_ABATE or not ok(pc) or not ok(pc.Pawn) then motivo = "agora_nao"
    elseif pc.bShowMouseCursor then motivo = "menu" end      -- já há uma janela do jogo (ou a lista de munição) aberta
    if motivo then estado(ctx, "recusada " .. p.seq .. " " .. motivo); return end
    local t0 = os.clock()
    local img = imagem(IMG_PAINEL)
    demorou(ctx, "achar a imagem do painel", t0); t0 = os.clock()
    if not img or not pintar(pc, img, ctx.DIR .. "cards\\" .. p.foto, p.larg, p.alt) then
        estado(ctx, "recusada " .. p.seq .. " imagem"); return
    end
    demorou(ctx, "carregar a primeira foto", t0); t0 = os.clock()
    p.pc, p.img, p.t0, p.janelas, p.fotos, p.n, p.voltas = pc, img, os.time(), janelas(), 0, -1, 0
    demorou(ctx, "contar as janelas do jogo", t0); t0 = os.clock()
    L.atual = p
    img:SetVisibility(SEM_TOQUE)
    soltarMouse(pc)
    estado(ctx, "aberta " .. p.seq)
    demorou(ctx, "soltar o mouse e gravar o estado", t0)
    if L.laco then return end
    L.laco = true
    local h
    h = _G.HS3_LOOP(PASSO, function()
        local a = L.atual
        if a then
            if _G.HS3_TELA_ABATE then M.fechar(ctx, "abate")
            elseif not ok(a.pc) or not ok(a.img) then M.fechar(ctx, "sumiu")
            elseif os.time() - a.t0 > LIMITE then M.fechar(ctx, "tempo")
            else
                a.voltas = a.voltas + 1
                if a.voltas % 12 == 0 and a.larg then pcall(conferirTamanho, ctx, a.pc, a.img, a.larg) end
                local fez, e = pcall(quadro, ctx, a)
                if not fez then ctx.log("painel no jogo: " .. tostring(e)); M.fechar(ctx, "erro") end
            end
        end
        if not L.atual then L.laco = nil; _G.HS3_PARAR(h) end
    end)
end

-- o mini-mapa: uma imagem pequena num canto, que nunca pega o mouse. Some com o painel, com menu do jogo e na tela de abate
local function esconderMini()
    if not L.mini_visivel then return end
    L.mini_visivel = false
    pcall(function() local img = L.imgs and L.imgs[IMG_MINI]; if ok(img) then img:SetVisibility(RECOLHIDO) end end)
end
local function mini(ctx)
    -- o arquivo só é aberto a cada 0,5 s (o mini-mapa muda no máximo 2 vezes por segundo); nas outras voltas vale o
    -- que foi lido, e o que muda na hora (menu do jogo aberto, painel, tela de abate) continua conferido a cada volta
    L.mini_vez = (L.mini_vez or 0) + 1
    if L.mini_vez % MINI_LER == 1 or L.mini_m == nil then
        local t0 = os.clock()
        local t = ler(ctx.DIR .. "cards\\ptela_mini.txt")
        demorou(ctx, "ler o arquivo do mini-mapa", t0)
        L.mini_m = t and M.lerMini(t) or false
    end
    local m = L.mini_m
    if not m then L.mini_bate = nil; return esconderMini() end
    if m.bate ~= L.mini_bate then L.mini_bate, L.mini_visto = m.bate, os.time() end
    if os.time() - (L.mini_visto or 0) > MINI_LIMITE then return esconderMini() end
    local pc = jogador()
    if L.atual or _G.HS3_TELA_ABATE or not ok(pc) or not ok(pc.Pawn) or pc.bShowMouseCursor then return esconderMini() end
    local img = imagem(IMG_MINI); if not ok(img) then return end
    if m.n ~= L.mini_n or m.lado ~= L.mini_lado then
        local t0 = os.clock()
        local pintou = pintar(pc, img, ctx.DIR .. "cards\\" .. m.foto, m.lado, m.lado)
        demorou(ctx, "carregar a foto do mini-mapa", t0)
        if not pintou then return end
        L.mini_n, L.mini_lado = m.n, m.lado
    end
    if m.canto ~= L.mini_canto or not L.mini_visivel then
        local slot = img.Slot
        if ok(slot) then
            local e = escala(pc)
            local mx, my = 28 / e, 28 / e
            slot:SetHorizontalAlignment(m.canto:sub(2, 2) == "d" and DIR_ or ESQ)
            slot:SetVerticalAlignment(m.canto:sub(1, 1) == "s" and CIMA or BAIXO)
            slot:SetPadding({ Left = mx, Right = mx, Top = my, Bottom = my })
        end
        L.mini_canto = m.canto
        img:SetVisibility(SEM_TOQUE)
        L.mini_visivel = true
        L.mini_voltas = 0
    end
    if not L.modo then
        L.mini_voltas = (L.mini_voltas or 0) + 1
        if L.mini_voltas % 5 == 0 then pcall(conferirTamanho, ctx, pc, img, m.lado) end
    end
end

-- chamado a cada 0,1 s pelo main.lua. ctx = { DIR, log }
function M.passo(ctx)
    local agora = os.time()
    if agora - (L.marca or 0) >= 10 then                   -- o app vê por aqui que o jogo aberto tem este script
        L.marca = agora
        local t0 = os.clock()
        local f = io.open(ctx.DIR .. "cards\\ptela_mod.txt", "w"); if f then f:write(tostring(agora)); f:close() end
        demorou(ctx, "gravar a marca do script", t0)
    end
    local fezM, eM = pcall(mini, ctx)
    if not fezM and eM ~= L.mini_erro then L.mini_erro = eM; ctx.log("mini-mapa no jogo: " .. tostring(eM)) end
    local arq = ctx.DIR .. "cards\\ptela_cmd.txt"
    local t0 = os.clock()
    local t = ler(arq)
    demorou(ctx, "ler o pedido do app", t0)
    if not t then return end
    os.remove(arq)
    local p = M.lerPedido(t); if not p then return end
    local a = L.atual
    local fez, e = pcall(function()
        if p.acao == "abrir" then abrir(ctx, p)
        elseif a and a.seq == p.seq then
            if p.acao == "vivo" then a.t0 = os.time() else M.fechar(ctx, "pedido") end
        end
    end)
    if fez then return end
    ctx.log("painel no jogo: " .. tostring(e))
    if L.atual then M.fechar(ctx, "erro") else estado(ctx, "recusada " .. p.seq .. " erro") end
end

return M
