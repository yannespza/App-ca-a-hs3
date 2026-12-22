-- Ficha do app na tela de abate do jogo (22/12, opção B do usuário): entra no lugar do cabeçalho e das 8 linhas do
-- painel da direita. A barra "Disparo", rapidez, energia e o gráfico animado continuam os do jogo.
-- Liga/desliga: "p" em card_jogo.txt (o app escreve).
--
--  1. o gancho que já existia (Client_ShowBagPopupWithInfo, main.lua) anota o id em _G.HS3_PAINEL.pend;
--  2. o app recebe o abate, desenha a ficha e avisa em cards\painel_abate.txt = "<id>\t<arquivo.png>";
--  3. aqui, com o arquivo pronto, achamos a janela que está na tela, apagamos (opacidade) as peças do jogo e pomos a
--     imagem por cima. Se o app não responder em ESPERA s, a ficha do jogo fica como sempre foi.
--  4. a janela some quando se abre a folha de pontuação e volta depois: a nossa ficha continua nela enquanto o animal
--     (nome, peso e distância escritos pelo jogo) for o mesmo. Outro animal, outro abate ou GUARDA s fechada: tudo
--     volta ao normal (o jogo reaproveita a mesma janela).
--
-- Peças (sonda_abate_painel3, 22/12): W_BaggingWindow_V2_C > ... > coluna de 832 de largura: Border_95 (cabeçalho, 187)
-- + WidgetReorderer_0 (linha, 4) + Border > AdditionalInfo (HS3AdditionalBaggingInfo, 864) + BulletStats.
-- Segurança: só widgets, tudo conferido com IsValid; busca de janela só depois do abate, 1 por segundo, no máximo 8.
local M = {}
_G.HS3_PAINEL = _G.HS3_PAINEL or {}
local P = _G.HS3_PAINEL
local ESPERA, PASSO, GUARDA = 8, 250, 300
local SEM_TOQUE, RECOLHIDO = 3, 1
local TOPO, LADO = -185, 6            -- sobe por cima do cabeçalho; a imagem tem 821x1043 e o espaço 832x1055

local function ok(o) return o ~= nil and o:IsValid() end
local function ler(p) local f = io.open(p, "rb"); if not f then return nil end; local v = f:read("*a"); f:close(); return v end
local function pai(o) if not ok(o) then return nil end local r = o:GetParent(); return ok(r) and r or nil end

-- a memória guarda também o modelo da janela (nunca visível): vale a que está na tela
local function janela()
    for _, w in ipairs(FindAllOf("HS3BaggingWindow_Base") or {}) do
        if ok(w) and w:IsVisible() then return w end
    end
end

-- o animal que a janela mostra, pelos textos do próprio jogo
local function animalDa(win)
    local t = {}
    pcall(function()
        t[1] = win.Header.Species:GetText():ToString()
        t[2] = win.Header.Weight:GetText():ToString()
        t[3] = win.AdditionalInfo.DistanceValue:GetText():ToString()
    end)
    return #t == 3 and table.concat(t, "|") or nil
end

function M.tirar()
    local a = P.atual
    P.atual = nil
    if not a then return end
    for _, o in ipairs(a.apagados) do pcall(function() if ok(o) then o:SetRenderOpacity(1.0) end end) end
    pcall(function() if ok(a.img) then a.img:SetVisibility(RECOLHIDO); a.img:RemoveFromParent() end end)
end

function M.por(win, arquivo)
    M.tirar()
    local info, cab = win.AdditionalInfo, win.Header
    if not ok(info) or not ok(cab) then return false, "peças não achadas" end
    local linhas = info.DetailParent
    local base = pai(linhas)                                 -- Overlay que segura as linhas
    if not ok(base) or not base:GetFullName():find("^Overlay ") then return false, "sem overlay" end
    local caixa = pai(pai(cab))                              -- Border_95 (o jogo anima o de dentro, não este)
    if not ok(caixa) then return false, "sem cabeçalho" end
    local pc = FindFirstOf("HS3PlayerController")
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    if not ok(pc) or not ok(krl) then return false, "sem jogador" end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo)
    if not ok(tex) then return false, "imagem não abriu" end
    P.n = (P.n or 0) + 1
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), base, FName("HS3PainelAbate" .. P.n))
    if not ok(img) then return false, "imagem não criada" end
    img:SetBrushFromTexture(tex, true)
    img:SetVisibility(SEM_TOQUE)
    local slot = base:AddChildToOverlay(img)
    if not ok(slot) then return false, "sem lugar" end
    slot:SetHorizontalAlignment(1)
    slot:SetVerticalAlignment(1)
    slot:SetPadding({ Left = LADO, Top = TOPO, Right = 0, Bottom = 0 })
    local ap = { caixa, linhas }
    local coluna = pai(caixa)
    if ok(coluna) then                                       -- a linha fina entre o cabeçalho e as linhas
        local l = coluna:GetChildAt(1)
        if ok(l) and l:GetFName():ToString():find("WidgetReorderer", 1, true) then ap[#ap + 1] = l end
    end
    for _, o in ipairs(ap) do o:SetRenderOpacity(0.0) end
    P.atual = { win = win, img = img, apagados = ap, animal = animalDa(win), visto = os.time(), desde = os.time() }
    return true
end

local function passo(DIR, log)
    local a = P.atual
    if a and not ok(a.win) then P.atual = nil; a = nil end
    if a then
        local agora = os.time()
        if a.win:IsVisible() then
            if a.fora then a.fora = nil; a.desde = agora end
            a.visto = agora
            if agora - a.desde <= 3 and animalDa(a.win) ~= a.animal then M.tirar(); a = nil end
        else
            a.fora = true
            if agora - a.visto > GUARDA then M.tirar(); a = nil end
        end
    end
    local p = P.pend
    if not p then return a ~= nil end
    if os.time() - p.t0 > ESPERA then P.pend = nil; log("ficha na tela de abate: sem resposta do app"); return P.atual ~= nil end
    if p.olhou == os.time() then return true end             -- 1 vez por segundo no máximo
    local id, arq = (ler(DIR .. "cards\\painel_abate.txt") or ""):match("^(%-?%d+)\t([%w_%-%.]+)")
    if id ~= tostring(p.id) then return true end
    p.olhou = os.time()
    local w = janela()
    if not w then return true end
    P.pend = nil
    local fez, e = M.por(w, DIR .. "cards\\" .. arq)
    if fez then P.atual.id = p.id else log("ficha na tela de abate: " .. tostring(e)) end
    return P.atual ~= nil
end

-- chamado no abate (main.lua). O laço só existe enquanto há ficha esperando ou na tela.
function M.abrir(ctx, id)
    local v = ler(ctx.DIR .. "card_jogo.txt")
    if not ctx.teste and not (v and v:find("p", 1, true)) then return end
    pcall(M.tirar)
    P.pend = { id = id, t0 = os.time() }
    if P.laco then return end
    P.laco = true
    local h
    h = _G.HS3_LOOP(PASSO, function()
        local okP, segue = pcall(passo, ctx.DIR, ctx.log)
        if not okP then ctx.log("ficha na tela de abate: " .. tostring(segue)); P.pend = nil; pcall(M.tirar); segue = false end
        if not segue and not P.pend then P.laco = nil; _G.HS3_PARAR(h) end
    end)
end

return M
