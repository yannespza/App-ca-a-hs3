-- Escolher a munição na tela do jogo (26/12, usuário: "seguro uma tecla por 1 segundo, a lista de munições aparece e o
-- mouse fica livre pra escolher e clicar na opção, como a tela de abate").
--
-- Quem faz o quê:
--  * o app lê a tecla e o clique (o jogo fica sem receber entrada enquanto a lista está aberta, senão o clique atiraria),
--    desenha a lista e escreve cards\munt_cmd.txt (uma linha, campos separados por tab; este script lê e apaga):
--      mao                                    reler já a arma que está na mão
--      abrir seq arma item lista.png destaque.png larg alt topo altLinha atual id1,id2,...
--      clique seq                             clicou onde o mouse está
--      fechar seq
--      modelos seq lista.jpg larg alt marcado x,y,l,a;x,y,l,a;... x,y,l,a|- acesa.png marca.png botao.png
--                                             30/12 (dono: "tela de seleção ao jogo apertando F3... um botão COLOCAR"): cartões para
--                                             escolher (clicar marca) e um botão ("-" = apagado); "fechada seq colocar n" = o escolhido
--      vivo seq                               o app continua aqui (a tela de modelos pode ficar aberta mais que LIMITE)
--  * aqui: mostra a imagem no HUD, solta o mouse, acende a linha debaixo dele e, no clique, troca a munição.
--  * cards\munt_estado.txt = "aberta seq" | "recusada seq motivo" | "fechada seq motivo" (o app lê).
--
-- Segurança: o controle volta ao jogo sempre que a lista fecha, por qualquer motivo (erro, LIMITE s sem resposta, tela
-- de abate, jogador some). Só funções do próprio jogo (WidgetBlueprintLibrary); nada de gancho.
local M = {}
_G.HS3_MUNT = _G.HS3_MUNT or {}
local L = _G.HS3_MUNT
local PASSO, LIMITE = 50, 20
local SEM_TOQUE, RECOLHIDO, CENTRO = 3, 1, 2
local IMG_LISTA, IMG_DESTAQUE, IMG_MARCA, IMG_BOTAO = "HS3MuntLista", "HS3MuntDestaque", "HS3MuntMarca", "HS3MuntBotao"

local function ok(o) return o ~= nil and o:IsValid() end
local function estado(ctx, t)
    local f = io.open(ctx.DIR .. "cards\\munt_estado.txt", "w"); if f then f:write(t); f:close() end
end

-- a linha (1, 2, ...) debaixo do mouse, ou nil. Tudo na medida do HUD (o tamanho da tela dividido pela escala dele)
function M.linha(g, telaL, telaA, x, y)
    local x0, y0 = (telaL - g.larg) / 2, (telaA - g.alt) / 2
    if x < x0 or x > x0 + g.larg then return nil end
    local n = math.floor((y - y0 - g.topo) / g.linha) + 1
    if n < 1 or n > #g.ids then return nil end
    return n
end

-- na tela de modelos: o cartão (1, 2, ...), "botao", "dentro" (nada ali) ou nil (fora da tela de escolha)
function M.area(g, telaL, telaA, x, y)
    local px, py = x - (telaL - g.larg) / 2, y - (telaA - g.alt) / 2
    if px < 0 or py < 0 or px > g.larg or py > g.alt then return nil end
    local function em(r) return r and px >= r[1] and px <= r[1] + r[3] and py >= r[2] and py <= r[2] + r[4] end
    for i, r in ipairs(g.areas) do if em(r) then return i end end
    return em(g.botao) and "botao" or "dentro"
end

local function ret(t)
    local x, y, l, a = t:match("^(%d+),(%d+),(%d+),(%d+)$")
    return x and { tonumber(x), tonumber(y), tonumber(l), tonumber(a) } or nil
end
local function lerModelos(p, c)
    if #c < 11 then return nil end
    p.lista, p.larg, p.alt, p.marcado, p.areas = c[3], tonumber(c[4]), tonumber(c[5]), tonumber(c[6]), {}
    for t in c[7]:gmatch("[^;]+") do
        local r = ret(t); if not r then return nil end
        p.areas[#p.areas + 1] = r
    end
    p.botao, p.figs = ret(c[8]), { c[9], c[10], c[11] }
    if not (p.larg and p.alt and p.marcado) or not p.areas[p.marcado] or not p.lista:match("^[%w_%-]+%.jpg$") then return nil end
    for _, n in ipairs(p.figs) do if not n:match("^[%w_%-]+%.png$") then return nil end end
    return p
end

function M.lerPedido(t)
    local c = {}
    for v in ((t:match("^[^\r\n]*") or "") .. "\t"):gmatch("([^\t]*)\t") do c[#c + 1] = v end
    local p = { acao = c[1], seq = c[2] }
    if p.acao == "mao" then return p end
    if not p.seq or p.seq == "" then return nil end
    if p.acao == "clique" or p.acao == "fechar" or p.acao == "vivo" then return p end
    if p.acao == "modelos" then return lerModelos(p, c) end
    if p.acao ~= "abrir" or #c < 12 then return nil end
    p.arma, p.item, p.lista, p.destaque = c[3], c[4], c[5], c[6]
    p.larg, p.alt, p.topo, p.linha, p.atual = tonumber(c[7]), tonumber(c[8]), tonumber(c[9]), tonumber(c[10]), tonumber(c[11])
    p.ids = {}
    for id in c[12]:gmatch("[^,]+") do p.ids[#p.ids + 1] = id end
    if not (p.larg and p.alt and p.topo and p.linha and p.atual) or p.linha <= 0 or #p.ids == 0 then return nil end
    if not (p.lista:match("^[%w_%-]+%.png$") and p.destaque:match("^[%w_%-]+%.png$")) then return nil end
    return p
end

local function imagem(nome)
    local hud = FindFirstOf("W_HS3DefaultHUDLayout_C"); if not ok(hud) then return nil end
    local tree = hud.WidgetTree; if not ok(tree) then return nil end
    local raiz = tree.RootWidget; if not ok(raiz) then return nil end
    for k = 0, raiz:GetChildrenCount() - 1 do
        local c = raiz:GetChildAt(k)
        if ok(c) and c:GetFName():ToString():find(nome, 1, true) then return c end
    end
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), tree, FName(nome))
    if not ok(img) then return nil end
    img:SetVisibility(RECOLHIDO)
    local slot = raiz:AddChildToOverlay(img)
    if ok(slot) then slot:SetHorizontalAlignment(CENTRO); slot:SetVerticalAlignment(CENTRO) end
    return img
end
local function pintar(pc, nome, arquivo)
    local img = imagem(nome); if not ok(img) then return nil end
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"); if not ok(krl) then return nil end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo); if not ok(tex) then return nil end
    img:SetBrushFromTexture(tex, true)
    return img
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
    local pc = ok(a.pc) and a.pc or FindFirstOf("HS3PlayerController")
    if not ok(pc) then return end
    if janelas() > a.janelas then                          -- abriu o menu do jogo por cima: o mouse continua com ele
        wbl():SetInputMode_GameAndUIEx(pc, nil, 0, false, false)
        return
    end
    wbl():SetInputMode_GameOnly(pc, true)
    pc.bShowMouseCursor = false
end

function M.fechar(ctx, motivo)
    local a = L.atual
    L.atual = nil
    if not a then return end
    for _, img in ipairs(a.todas) do pcall(function() if ok(img) then img:SetVisibility(RECOLHIDO) end end) end
    local fez, e = pcall(prenderMouse, a)
    if not fez then ctx.log("munição na tela: devolver o mouse: " .. tostring(e)) end
    estado(ctx, "fechada " .. a.seq .. " " .. motivo)
end

local function mouse(a)
    local w = L.wll
    if not ok(w) then w = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary"); L.wll = w end
    local esc = w:GetViewportScale(a.pc)
    if not esc or esc <= 0 then esc = 1 end
    local tela, m = w:GetViewportSize(a.pc), w:GetMousePositionOnViewport(a.pc)
    return tela.X / esc, tela.Y / esc, m.X, m.Y
end

-- põe a imagem em cima de um retângulo da tela de escolha. Alinhada ao meio, a margem desloca a imagem inteira
local function sobre(a, img, r)
    local dx, dy = r[1] + r[3] / 2 - a.larg / 2, r[2] + r[4] / 2 - a.alt / 2
    img.Slot:SetPadding({ Left = dx > 0 and dx or 0, Right = dx < 0 and -dx or 0, Top = dy > 0 and dy or 0, Bottom = dy < 0 and -dy or 0 })
    img:SetVisibility(SEM_TOQUE)
end

local function acenderModelo(a)
    local n = M.area(a, mouse(a))
    if n == a.acesa then return n end
    a.acesa = n
    if type(n) == "number" then sobre(a, a.dest, a.areas[n]) else a.dest:SetVisibility(RECOLHIDO) end
    if n == "botao" then sobre(a, a.imgBotao, a.botao) else a.imgBotao:SetVisibility(RECOLHIDO) end
    return n
end

local function acender(a)
    if a.areas then return acenderModelo(a) end
    local n = M.linha(a, mouse(a))
    if n == a.acesa then return n end
    a.acesa = n
    if not n then a.dest:SetVisibility(RECOLHIDO); return nil end
    -- alinhada ao meio: a margem desloca a imagem inteira (medido em 02/12, card.lua)
    local dy = a.topo + (n - 0.5) * a.linha - a.alt / 2
    a.dest.Slot:SetPadding({ Left = 0, Right = 0, Top = dy > 0 and dy or 0, Bottom = dy < 0 and -dy or 0 })
    a.dest:SetVisibility(SEM_TOQUE)
    return n
end

local function abrir(ctx, p)
    if L.atual then M.fechar(ctx, "outra") end
    local pc = FindFirstOf("HS3PlayerController")
    local motivo = nil
    if _G.HS3_TELA_ABATE or not ok(pc) or not ok(pc.Pawn) then motivo = "agora_nao"
    elseif pc.bShowMouseCursor then motivo = "menu"         -- já há uma janela do jogo aberta
    elseif not p.areas and ctx.mao() ~= p.item then motivo = "arma" end
    if motivo then estado(ctx, "recusada " .. p.seq .. " " .. motivo); return end
    local img = pintar(pc, IMG_LISTA, ctx.DIR .. "cards\\" .. p.lista)
    local dest = img and pintar(pc, IMG_DESTAQUE, ctx.DIR .. "cards\\" .. (p.areas and p.figs[1] or p.destaque))
    p.todas = { img, dest }
    if p.areas and dest then
        p.imgMarca = pintar(pc, IMG_MARCA, ctx.DIR .. "cards\\" .. p.figs[2])
        p.imgBotao = pintar(pc, IMG_BOTAO, ctx.DIR .. "cards\\" .. p.figs[3])
        p.todas = { img, dest, p.imgMarca, p.imgBotao }
    end
    if not img or not dest or (p.areas and not (p.imgMarca and p.imgBotao)) then estado(ctx, "recusada " .. p.seq .. " imagem"); return end
    p.pc, p.img, p.dest, p.t0, p.janelas = pc, img, dest, os.time(), janelas()
    L.atual = p
    img:SetVisibility(SEM_TOQUE)
    if p.areas then sobre(p, p.imgMarca, p.areas[p.marcado]) end
    soltarMouse(pc)
    estado(ctx, "aberta " .. p.seq)
    if L.laco then return end
    L.laco = true
    local h
    h = _G.HS3_LOOP(PASSO, function()
        local a = L.atual
        if a then
            if _G.HS3_TELA_ABATE then M.fechar(ctx, "abate")
            elseif not ok(a.pc) or not ok(a.img) or not ok(a.dest) then M.fechar(ctx, "sumiu")
            elseif os.time() - a.t0 > LIMITE then M.fechar(ctx, "tempo")
            else
                local fez, e = pcall(acender, a)
                if not fez then ctx.log("munição na tela: " .. tostring(e)); M.fechar(ctx, "erro") end
            end
        end
        if not L.atual then L.laco = nil; _G.HS3_PARAR(h) end
    end)
end

local function clique(ctx, a)
    local n = acender(a)
    if not n then return M.fechar(ctx, "fora") end
    if a.areas then
        if type(n) == "number" then a.marcado = n; sobre(a, a.imgMarca, a.areas[n])
        elseif n == "botao" then M.fechar(ctx, "colocar " .. a.marcado) end
        return
    end
    if n == a.atual then return M.fechar(ctx, "mesma") end
    if ctx.mao() ~= a.item then return M.fechar(ctx, "arma") end
    M.fechar(ctx, "trocou " .. a.ids[n])
    ctx.trocar(a.arma, a.ids[n])
end

-- chamado a cada 0,1 s pelo main.lua. ctx = { DIR, log, mao() → "ID_x" da arma na mão, reler(), trocar(arma, munição) }
function M.passo(ctx)
    local arq = ctx.DIR .. "cards\\munt_cmd.txt"
    local f = io.open(arq, "rb"); if not f then return end
    local t = f:read("*a") or ""; f:close()
    os.remove(arq)
    local p = M.lerPedido(t); if not p then return end
    if p.acao == "mao" then return ctx.reler() end
    local a = L.atual
    local fez, e = pcall(function()
        if p.acao == "abrir" or p.acao == "modelos" then abrir(ctx, p)
        elseif a and a.seq == p.seq then
            a.t0 = os.time()
            if p.acao == "clique" then clique(ctx, a) elseif p.acao == "fechar" then M.fechar(ctx, "pedido") end
        end
    end)
    if fez then return end
    ctx.log("munição na tela: " .. tostring(e))
    if L.atual then M.fechar(ctx, "erro") else estado(ctx, "recusada " .. p.seq .. " erro") end
end

return M
