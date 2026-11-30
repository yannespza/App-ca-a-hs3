-- Mapa do app no GPS do jogo (opcional, liga em Ajustes do app).
--
-- O GPS usa o mesmo painel do mapa grande (W_HS3MapPanel_C): uma imagem de fundo (MapImage) com os ícones do
-- jogo por cima (você, cão, veículo, pegadas, vento). Enquanto o GPS está na mão e a opção está ligada:
--   * o fundo vira gps_<reserva>.jpg (feito pelo app, mesmo enquadramento do mapa do jogo; alinhamento testado 30/11);
--   * a grade de ladrilhos do jogo fica recolhida (cobriria o nosso fundo nos zooms maiores);
--   * o zoom do GPS vai para o valor escolhido no app (o jogo usa 4.0 e devolve 4.0 toda vez que o GPS sai).
-- Ao guardar o GPS (ou abrir o mapa grande), o fundo original e a grade voltam (o zoom o próprio jogo refaz).
--
-- Liga/desliga: gps.txt = "1 <zoom> <versao> <reserva> <ambos|gps|zoom>" ou "0". Chamado pelo main.lua a cada 1 s, só numa reserva
-- carregada. Segurança: nenhum objeto do jogo fica guardado no Lua entre chamadas (só números e textos);
-- tudo é procurado de novo e checado com IsValid; sem ganchos.
local M = {}
_G.HS3_GPS = _G.HS3_GPS or { aplicado = false, versao = nil }
local S = _G.HS3_GPS
local VISIVEL_SEM_TOQUE, RECOLHIDO = 4, 1

local function ok(o) return o ~= nil and o:IsValid() end
local function ler(p) local f = io.open(p, "rb"); if not f then return nil end; local v = f:read("*a"); f:close(); return v end

local function config(DIR)
    local t = ler(DIR .. "gps.txt")
    if not t then return nil end
    local liga, zoom, versao, nivel, modo = t:match("^(%d)%s+(%S+)%s+(%S+)%s+(%S+)%s*(%S*)")
    if liga ~= "1" then return nil end
    return { zoom = tonumber(zoom) or 2.5, versao = versao, nivel = nivel, ambos = modo ~= "gps", fundo = modo ~= "zoom" }
end

-- o painel está emprestado ao GPS agora? (o mesmo painel vai para o mapa grande quando ele abre)
local function painelNoGps()
    local g = FindFirstOf("W_GPSMapWidget_C")
    if not ok(g) then return nil end
    local p = nil
    pcall(function() p = g.MapPanel end)
    if not ok(p) then return nil end
    local naTela = false
    pcall(function()
        local pai, canvas = p:GetParent(), g.MapCanvasPanel
        naTela = ok(pai) and ok(canvas) and pai:GetAddress() == canvas:GetAddress()
    end)
    if not naTela then return nil end
    return p
end

local function texturaOriginal()
    local tex = nil
    pcall(function() tex = FindFirstOf("LevelNavigationDataAsset").MapBrush.ResourceObject end)
    return ok(tex) and tex or nil
end

local function nomeFundo(img)
    local n = ""
    pcall(function() n = img.Brush.ResourceObject:GetFName():ToString() end)
    return n
end

local function restaurar(log)
    local p = FindFirstOf("W_HS3MapPanel_C")
    if ok(p) then
        local img, grade = p.MapImage, p.TileTextureGridPanel
        local tex = texturaOriginal()
        if ok(img) and tex then img:SetBrushFromTexture(tex, false) end
        if ok(grade) then grade:SetVisibility(VISIVEL_SEM_TOQUE) end
    end
    S.aplicado, S.versao = false, nil
    if log then log("gps: mapa do jogo de volta") end
end

function M.sincronizar(ctx)
    local DIR, log = ctx.DIR, ctx.log
    local cfg = config(DIR)
    _G.HS3_ZOOM_ALVO = cfg and cfg.nivel == ctx.nivel and cfg.zoom or nil   -- usado pelo ajuste rápido do main.lua
    local nivelAgora = ctx.nivel
    if not cfg or cfg.nivel ~= nivelAgora then
        if S.aplicado then restaurar(log) end
        return
    end
    -- modo "ambos" (padrão): GPS e mapa grande com o mapa do app; o fundo não é trocado de volta (sem piscar).
    -- modo "gps": só no GPS; ao abrir o mapa grande ou guardar o GPS, volta o do jogo.
    local noGps = painelNoGps()
    -- modo "zoom": só o zoom do GPS (o fundo fica o do jogo, nítido; os pontos do app vêm como ícones, mapa_app.lua)
    if not cfg.fundo then
        if S.aplicado then restaurar(log) end
        if noGps then
            local mp = noGps.MapPanel
            local atual = nil
            pcall(function() atual = mp.RenderTransform.Scale.X end)
            if ok(mp) and atual and math.abs(atual - cfg.zoom) > 0.01 then mp:SetRenderScale({ X = cfg.zoom, Y = cfg.zoom }) end
        end
        return
    end
    local p = noGps
    if not p and cfg.ambos then
        p = FindFirstOf("W_HS3MapPanel_C")
        if not ok(p) then return end
    end
    if not p then
        if S.aplicado then restaurar() end       -- GPS guardado ou mapa grande aberto
        return
    end
    local img, grade, mp = p.MapImage, p.TileTextureGridPanel, p.MapPanel
    if not (ok(img) and ok(mp)) then return end
    -- fundo: aplica ao tirar o GPS, quando o app gera uma versão nova ou se o jogo trocou de volta
    local fundo = nomeFundo(img)
    if not S.aplicado or S.versao ~= cfg.versao or fundo:find("MiniMap") then
        local pc = FindFirstOf("HS3PlayerController")
        local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
        if not (ok(pc) and ok(krl)) then return end
        local tex = krl:ImportFileAsTexture2D(pc, DIR .. "gps_" .. cfg.nivel .. ".jpg")
        if not ok(tex) then
            if S.versao ~= "falhou" then log("gps: não deu para abrir gps_" .. cfg.nivel .. ".jpg") end
            S.versao = "falhou"
            return
        end
        img:SetBrushFromTexture(tex, false)
        if ok(grade) then grade:SetVisibility(RECOLHIDO) end
        if not S.aplicado then log("gps: mapa do app no GPS") end
        S.aplicado, S.versao = true, cfg.versao
    end
    -- zoom (só no GPS): o jogo volta para 4.0 toda vez que o GPS sai; reaplica se mudou
    if not noGps then return end
    local atual = nil
    pcall(function() atual = mp.RenderTransform.Scale.X end)
    if atual and math.abs(atual - cfg.zoom) > 0.01 then
        mp:SetRenderScale({ X = cfg.zoom, Y = cfg.zoom })
    end
end

return M
