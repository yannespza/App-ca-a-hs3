-- Card do app dentro do jogo: troca a arte do card "Animal avistado" pela ficha do Painel do Caçador.
-- O app desenha a ficha em cards\card_<id>.png assim que o animal é marcado; enquanto não fica pronta,
-- aparece cards\card_carregando.png (a moldura do app), para o card do jogo não piscar.
-- Liga/desliga: card_jogo.txt ("1" liga). Sem o arquivo, ou com "0", o card do jogo volta ao normal.
--
-- Segurança (aprendido nos testes de 29/11):
--  * o jogo tem DOIS cards (um é molde escondido); trocamos nos dois.
--  * nada de mexer em objeto dentro do gancho: o gancho só anota o animal; a troca roda no laço do jogo.
--  * todo objeto é checado com IsValid antes de cada chamada; nunca varrer todas as imagens do jogo.
local M = {}
_G.HS3_CARDJ = _G.HS3_CARDJ or { pend = nil, feitos = {}, instalado = false, ligado = nil }
local C = _G.HS3_CARDJ
local VISIVEL_SEM_TOQUE, RECOLHIDO = 4, 1

local function ok(o) return o ~= nil and o:IsValid() end
local function existe(p) local f = io.open(p, "rb"); if f then f:close(); return true end; return false end

local function ligado(DIR)
    local f = io.open(DIR .. "card_jogo.txt", "rb")
    if not f then return false end
    local v = f:read("*a") or ""; f:close()
    return v:find("1") ~= nil
end

local function cards()
    local l = {}
    for _, x in ipairs(FindAllOf("B_AnimalSpottedNotification_C") or {}) do
        if ok(x) then
            local nome = x:GetFullName():match("%s(.+)$")
            if nome and not nome:find("Default__") then l[#l + 1] = { w = x, nome = nome } end
        end
    end
    return l
end

-- nossa imagem dentro do card (cria uma vez por card; o card é reaproveitado pelo jogo)
local function imagem(w, nome)
    local tree = w.WidgetTree; if not ok(tree) then return nil end
    local raiz = tree.RootWidget; if not ok(raiz) then return nil end
    local n = raiz:GetChildrenCount()
    for k = 0, n - 1 do
        local c = raiz:GetChildAt(k)
        if ok(c) and c:GetFName():ToString():find("HS3CardImg") then return c end
    end
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), tree, FName("HS3CardImg"))
    if not ok(img) then return nil end
    local slot = raiz:AddChildToOverlay(img)
    if ok(slot) then pcall(function() slot:SetHorizontalAlignment(0); slot:SetVerticalAlignment(0) end) end
    C.feitos[nome] = true
    return img
end

local function pintar(img, arquivo)
    local pc = FindFirstOf("HS3PlayerController"); if not ok(pc) then return false end
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"); if not ok(krl) then return false end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo); if not ok(tex) then return false end
    img:SetBrushFromTexture(tex, true)
    -- a ficha é desenhada em 2x (nitidez); mostra na metade do tamanho
    pcall(function()
        local x, y = tex:Blueprint_GetSizeX(), tex:Blueprint_GetSizeY()
        if x and y and x > 0 then img:SetDesiredSizeOverride({ X = x / 2, Y = y / 2 }) end
    end)
    img:SetVisibility(VISIVEL_SEM_TOQUE)
    return true
end

-- devolve o card do jogo (desligado pelo app)
local function restaurar()
    for _, c in ipairs(cards()) do
        if C.feitos[c.nome] then
            local base = c.w.BaseLayout
            if ok(base) then base:SetVisibility(VISIVEL_SEM_TOQUE) end
            local img = imagem(c.w, c.nome)
            if ok(img) then img:SetVisibility(RECOLHIDO) end
        end
    end
end

local function passo(DIR)
    local p = C.pend
    if not p then return end
    local agora = os.clock()
    if p.ligado == nil then
        p.ligado = ligado(DIR)
        if not p.ligado then
            if C.ligado ~= false then restaurar() end
            C.ligado, C.pend = false, nil
            return
        end
        C.ligado = true
    end
    local real = DIR .. "cards\\card_" .. tostring(p.id) .. ".png"
    local temReal = existe(real)
    if p.feito == "real" then C.pend = nil; return end
    if p.feito == "moldura" and not temReal then
        if agora - p.t > 8 then C.pend = nil end           -- o app não desenhou: fica a moldura
        return
    end
    local arquivo = temReal and real or (DIR .. "cards\\card_carregando.png")
    if not existe(arquivo) then
        if agora - p.t > 8 then C.pend = nil end
        return
    end
    for _, c in ipairs(cards()) do
        local img = imagem(c.w, c.nome)
        if ok(img) and pintar(img, arquivo) then
            local base = c.w.BaseLayout
            if ok(base) then base:SetVisibility(RECOLHIDO) end
        end
    end
    p.feito = temReal and "real" or "moldura"
end

function M.instalar(ctx)
    if C.instalado then return true end
    local w = FindFirstOf("B_AnimalSpottedNotification_C")
    if not ok(w) then return false end
    local path = w:GetClass():GetFullName():match("%s(.+)$")
    if not path then return false end
    RegisterHook(path .. ":ApplyPayload", function(_, payload)
        -- só copia o número do animal; a troca acontece no laço abaixo
        pcall(function() C.pend = { id = payload:get().CreatureId, t = os.clock() } end)
    end)
    LoopAsync(80, function()
        if C.pend then
            ExecuteInGameThread(function()
                local okP, e = pcall(passo, ctx.DIR)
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
