-- Sonda medalhas 2 (14/12; a 1 fechou o jogo às 13:54:40: o resolver chamava GetClass num objeto inválido que o
-- LoadAsset_Blocking devolveu). Esta confere IsValid antes de tudo e grava cada passo no arquivo antes de fazê-lo.
-- Sonda medalhas 1 (14/12): lê as medalhas do jogo (HS3AnimalScoreSettings.MedalRangeInfoList: troféu do animal e
-- nota da caçada, cada faixa com nome, cor e imagem) e salva as imagens em img\medalha_*.png, pelo mesmo caminho do
-- exportar.lua (carrega a referência com LoadAsset_Blocking e desenha num render target; só Texture2D e PaperSprite).
-- Nada é escrito no jogo. Saída: dev\sonda_medalhas1.txt e img\medalha_*.png
local NOME = "sonda_medalhas3"
local FASE = 2   -- 1: só lista os caminhos das imagens; 2: carrega e salva as imagens
local out = {}
local function gravar()
    local f = io.open(HS3.dir .. "dev\\" .. NOME .. ".txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " "); gravar() end
local IMG = HS3.dir .. "img\\"
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local KRL = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local pc = FindFirstOf("HS3PlayerController")
local function valido(o) local ok, v = pcall(function() return o ~= nil and o:IsValid() end); return ok and v end
local function classe(o) if not valido(o) then return nil end local c; pcall(function() c = o:GetClass():GetFName():ToString() end); return c end
local function caminho(x) local s = "" pcall(function() s = KSL:Conv_SoftObjectReferenceToString(x):ToString() end) return s end
local function resolver(x)
    if x == nil then return nil end
    if classe(x) then return x end            -- já é objeto (textura do sprite)
    local cam = caminho(x)
    if cam == "" or cam == "None" then return nil end
    p("      carregando " .. cam)
    local ok, o = pcall(function() return KSL:LoadAsset_Blocking(x) end)
    if not ok or not valido(o) then return nil end
    return o
end
local function desenhar(tex, arquivo, tam, uv0, uvT, larg, alt)
    local w, h = tam, tam
    if larg > alt then h = tam * alt / larg elseif alt > larg then w = tam * larg / alt end
    local rt = KRL:CreateRenderTarget2D(pc, tam, tam, 2, { R = 0, G = 0, B = 0, A = 0 }, false, false)
    local canvas, sz, c = {}, {}, {}
    KRL:BeginDrawCanvasToRenderTarget(pc, rt, canvas, sz, c)
    local cv = canvas.Canvas or canvas
    cv:K2_DrawTexture(tex, { X = (tam - w) / 2, Y = (tam - h) / 2 }, { X = w, Y = h }, uv0, uvT, { R = 1, G = 1, B = 1, A = 1 }, 2, 0.0, { X = 0.5, Y = 0.5 })
    KRL:EndDrawCanvasToRenderTarget(pc, c.Context or c)
    KRL:ExportRenderTarget(pc, rt, IMG, arquivo)
end
local function exportar(x, arquivo, tam)
    local obj = resolver(x)
    if not obj then return "sem objeto" end
    local cls = classe(obj)
    local nome = ""
    pcall(function() nome = obj:GetFullName() end)
    local ok, e = false, nil
    if cls == "Texture2D" then
        ok, e = pcall(function() desenhar(obj, arquivo, tam, { X = 0, Y = 0 }, { X = 1, Y = 1 }, obj:Blueprint_GetSizeX(), obj:Blueprint_GetSizeY()) end)
    elseif cls == "PaperSprite" then
        ok, e = pcall(function()
            local tex, uv, dim = resolver(obj.BakedSourceTexture), obj.BakedSourceUV, obj.BakedSourceDimension
            if not tex or classe(tex) ~= "Texture2D" or dim.X == 0 then
                tex, uv, dim = resolver(obj.SourceTexture), obj.SourceUV, obj.SourceDimension
            end
            if not tex or classe(tex) ~= "Texture2D" or dim.X == 0 or dim.Y == 0 then error("sprite sem textura") end
            local tw, th = tex:Blueprint_GetSizeX(), tex:Blueprint_GetSizeY()
            desenhar(tex, arquivo, tam, { X = uv.X / tw, Y = uv.Y / th }, { X = dim.X / tw, Y = dim.Y / th }, dim.X, dim.Y)
        end)
    else
        return "tipo " .. tostring(cls) .. " (não desenhado) " .. nome
    end
    return (ok and "ok " or ("erro " .. tostring(e) .. " ")) .. tostring(cls) .. " " .. nome .. " -> " .. arquivo
end
local function tag(t) local s = "" pcall(function() s = t.TagName:ToString() end) return s end

if not pc then p("sem controle do jogador"); gravar(); return "sem pc" end
local s = StaticFindObject("/Script/HS3AnimalsRuntime.Default__HS3AnimalScoreSettings")
if not s or not s:IsValid() then p("HS3AnimalScoreSettings não achado"); gravar(); return "sem settings" end
local itens = {}
pcall(function()
    s.MedalRangeInfoList:ForEach(function(_, e) itens[#itens + 1] = e:get() end)
end)
p("medalhas:", #itens)
for i, m in ipairs(itens) do
    local t, tier, nome, faixa, cor = tag(m.Tag), tag(m.MedalTier), "", "", ""
    pcall(function() nome = m.Name:ToString() end)
    pcall(function() faixa = string.format("%.3f–%.3f", m.Range.X, m.Range.Y) end)
    pcall(function() cor = string.format("%.2f,%.2f,%.2f,%.2f", m.Color.R, m.Color.G, m.Color.B, m.Color.A) end)
    p(string.format("%d. tag=%s tier=%s nome=%s faixa=%s cor=%s", i, t, tier, nome, faixa, cor))
    local base = "medalha_" .. (t:match("([^%.]+)$") or "x") .. "_" .. (tier:match("([^%.]+)$") or tostring(i))
    p("   imagem: " .. caminho(m.Image) .. " | apagada: " .. caminho(m.DisabledImage))
    if FASE == 2 then
        p("   salvar imagem: " .. exportar(m.Image, base .. ".png", 512))
    end
end
gravar()
return "ok " .. #itens
