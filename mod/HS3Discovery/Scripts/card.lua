-- Ficha do app dentro do jogo: no lugar do card "Animal avistado" aparece a ficha do Painel do Caçador.
-- O app desenha a ficha em cards\card_<id>.png assim que o animal é marcado; enquanto não fica pronta,
-- aparece cards\card_carregando.png (a moldura do app).
-- Liga/desliga: card_jogo.txt ("1" liga). Só é instalado ao abrir o jogo com ele ligado.
--
-- Como funciona (testes de 29/11):
--  * a cada animal marcado o jogo CRIA um card novo a partir de um molde e o tira da tela sozinho em poucos segundos.
--    Por isso a nossa ficha não fica dentro do card do jogo: ela fica na própria área de avisos do jogo
--    (B_NotificationZoneSingle_C), e quem decide quando sai é o app (TEMPO segundos).
--  * o card do jogo continua sendo criado, mas fica escondido enquanto a ficha está na tela.
--  * um gancho só: o do binóculo em main.lua anota o animal em _G.HS3_CARDJ.pend (dois ganchos fecharam o jogo).
--  * todo objeto é checado com IsValid antes de cada chamada; nunca varrer todas as imagens do jogo.
--  * nada de passar tabela Lua como estrutura do jogo (ex.: tamanho); a imagem já vem no tamanho certo.
local M = {}
_G.HS3_CARDJ = _G.HS3_CARDJ or { pend = nil, instalado = false, ligado = nil }
local C = _G.HS3_CARDJ
local VISIVEL_SEM_TOQUE, RECOLHIDO = 4, 1
local ESQUERDA, DIREITA, TOPO = 1, 3, 1   -- EHorizontalAlignment/EVerticalAlignment (0 = esticar)
local TEMPO = 7                            -- segundos que a ficha fica na tela

local function ok(o) return o ~= nil and o:IsValid() end
local function existe(p) local f = io.open(p, "rb"); if f then f:close(); return true end; return false end

local function ligado(DIR)
    local f = io.open(DIR .. "card_jogo.txt", "rb")
    if not f then return false end
    local v = f:read("*a") or ""; f:close()
    return v:find("1") ~= nil
end

-- cards do jogo (o molde e os criados a cada marcação): esconde tudo o que tem dentro
local function esconderCardsDoJogo(mostrar)
    for _, x in ipairs(FindAllOf("B_AnimalSpottedNotification_C") or {}) do
        if ok(x) then
            local nome = x:GetFullName()
            if not nome:find("Default__") then
                local tree = x.WidgetTree
                local raiz = ok(tree) and tree.RootWidget or nil
                if ok(raiz) then
                    local n = raiz:GetChildrenCount()
                    for k = 0, n - 1 do
                        local c = raiz:GetChildAt(k)
                        if ok(c) then c:SetVisibility(mostrar and VISIVEL_SEM_TOQUE or RECOLHIDO) end
                    end
                end
            end
        end
    end
end

-- a nossa imagem na área de avisos do jogo (criada uma vez)
local function imagemNaZona()
    local zona = FindFirstOf("B_NotificationZoneSingle_C"); if not ok(zona) then return nil end
    local tree = zona.WidgetTree; if not ok(tree) then return nil end
    local raiz = tree.RootWidget; if not ok(raiz) then return nil end
    local n = raiz:GetChildrenCount()
    for k = 0, n - 1 do
        local c = raiz:GetChildAt(k)
        if ok(c) and c:GetFName():ToString():find("HS3CardZona") then return c end
    end
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), tree, FName("HS3CardZona"))
    if not ok(img) then return nil end
    local slot = raiz:AddChild(img)
    if ok(slot) then
        pcall(function() slot:SetHorizontalAlignment(DIREITA) end)
        pcall(function() slot:SetVerticalAlignment(TOPO) end)
        pcall(function() slot:SetAutoSize(true) end)          -- se a área for um "canvas": tamanho da imagem
    end
    return img
end

local function pintar(img, arquivo)
    local pc = FindFirstOf("HS3PlayerController"); if not ok(pc) then return false end
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"); if not ok(krl) then return false end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo); if not ok(tex) then return false end
    img:SetBrushFromTexture(tex, true)
    img:SetVisibility(VISIVEL_SEM_TOQUE)
    return true
end

function C.passo(DIR)
    local p = C.pend
    if not p then return end
    local passou = os.clock() - p.t
    if p.ligado == nil then
        p.ligado = ligado(DIR)
        if not p.ligado then
            if C.ligado ~= false then esconderCardsDoJogo(true) end
            C.ligado, C.pend = false, nil
            local img = imagemNaZona(); if ok(img) then img:SetVisibility(RECOLHIDO) end
            return
        end
        C.ligado = true
    end
    if passou > TEMPO then
        local img = imagemNaZona(); if ok(img) then img:SetVisibility(RECOLHIDO) end
        C.pend = nil
        return
    end
    esconderCardsDoJogo(false)          -- o jogo pode ter criado um card novo agora
    local real = DIR .. "cards\\card_" .. tostring(p.id) .. ".png"
    local arquivo = existe(real) and real or (DIR .. "cards\\card_carregando.png")
    if p.arquivo == arquivo or not existe(arquivo) then return end
    local img = imagemNaZona()
    if ok(img) and pintar(img, arquivo) then
        p.arquivo = arquivo
        if arquivo == real and not p.realDesde then p.t = os.clock() end   -- a ficha de verdade fica TEMPO s inteiros
        p.realDesde = p.realDesde or (arquivo == real)
    end
end

function M.instalar(ctx)
    if C.instalado then return true end
    -- sem gancho próprio: o gancho do binóculo em main.lua anota o animal em _G.HS3_CARDJ.pend
    LoopAsync(60, function()
        if C.pend then
            ExecuteInGameThread(function()
                local okP, e = pcall(C.passo, ctx.DIR)
                if not okP then C.pend = nil; if ctx.log then ctx.log("card no jogo: " .. tostring(e)) end end
            end)
        end
        return false
    end)
    C.instalado = true
    if ctx.log then ctx.log("card do app no jogo: pronto") end
    return true
end

return M
