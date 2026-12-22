-- Sonda painel do abate 2 (22/12, só leitura): espera até 20 min a tela da bala abrir e então lê UMA vez. Com a tela da bala aberta (abate ou troféu do casarão), lista as peças
-- vivas da janela HS3BaggingWindow_*, a árvore de widgets e onde fica cada peça. Nada é escrito no jogo.
-- Saída: dev\sonda_abate_painel2.txt (cada passo é gravado antes do próximo, para saber onde parou se algo cair).
local NOME = "sonda_abate_painel2"
local ARQ = HS3.dir .. "dev\\" .. NOME .. ".txt"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function cl(o) if not ok(o) then return "-" end local s = "?"; pcall(function() local c = o:GetClass(); if ok(c) then s = c:GetFName():ToString() end end); return s end
local function nm(o) if not ok(o) then return "-" end local s = "?"; pcall(function() s = o:GetFName():ToString() end); return s end
local function num(v) return type(v) == "number" and string.format("%.0f", v) or "?" end
local function desc(o)
    local vis, op, dx, dy = "?", "?", nil, nil
    pcall(function() vis = tostring(o:GetVisibility()) end)
    pcall(function() op = string.format("%.2f", o:GetRenderOpacity()) end)
    pcall(function() local d = o:GetDesiredSize(); dx, dy = d.X, d.Y end)
    local sl = "-"
    pcall(function() if ok(o.Slot) then sl = cl(o.Slot) end end)
    return string.format("%s [%s] vis=%s op=%s quer=%sx%s slot=%s", nm(o), cl(o), vis, op, num(dx), num(dy), sl)
end
local cont = 0
local function arvore(o, nivel)
    if not ok(o) or nivel > 14 or cont > 500 then return end
    cont = cont + 1
    local txt = ""
    if cl(o):find("Text", 1, true) then pcall(function() txt = " \"" .. o:GetText():ToString():sub(1, 40) .. "\"" end) end
    p(string.rep("  ", nivel) .. desc(o) .. txt)
    local n = nil
    pcall(function() n = o:GetChildrenCount() end)
    if type(n) == "number" and n > 0 then
        for i = 0, math.min(n, 60) - 1 do
            local c; pcall(function() c = o:GetChildAt(i) end)
            arvore(c, nivel + 1)
        end
        return
    end
    local t; pcall(function() t = o.WidgetTree end)      -- peça com árvore própria (blueprint dentro de blueprint)
    if ok(t) then
        local r; pcall(function() r = t.RootWidget end)
        if ok(r) then arvore(r, nivel + 1) end
    end
end
local function vivos(classe)
    local L = nil
    pcall(function() L = FindAllOf(classe) end)
    local out = {}
    for _, o in ipairs(L or {}) do
        if ok(o) and not nm(o):find("Default__", 1, true) then out[#out + 1] = o end
    end
    return out
end
local function ler()
    p("== janelas")
    local jan
    for _, c in ipairs({ "HS3BaggingWindow_Base", "HS3AdditionalBaggingInfo", "HS3BulletStatDisplay", "HS3BaggingInfoReceiverWidget", "HS3AnimalDamageCurve" }) do
        local L = vivos(c)
        p(c .. ": " .. #L)
        for i = 1, math.min(#L, 12) do
            local o = L[i]
            local tela = "?"; pcall(function() tela = tostring(o:IsVisible()) end)
            local full = ""; pcall(function() full = o:GetFullName() end)
            p("   " .. desc(o) .. " visivel=" .. tela .. " " .. full)
            if c == "HS3BaggingWindow_Base" and tela == "true" and not jan then jan = o end
        end
    end
    if not ok(jan) then p("nenhuma janela visivel"); return "sem janela" end
    p("== arvore de " .. nm(jan))
    arvore(jan, 0)
    p("== fim " .. cont)
    return cont .. " pecas"
end
-- olha a cada 3 s se a janela existe e está na tela (uma busca só); achou: espera 4 s (animação de entrada), lê e para
if not (_G.HS3_LOOP and _G.HS3_PARAR) then return "sem laco do mod" end
local t0, visto, h = os.time(), nil, nil
local ESTA = {}
_G.HS3_SONDA_PAINEL = ESTA                 -- rodar de novo aposenta a anterior
p("esperando a tela da bala " .. os.date("%H:%M:%S"))
h = _G.HS3_LOOP(3000, function()
    if _G.HS3_SONDA_PAINEL ~= ESTA or os.time() - t0 > 1200 then p("parou de esperar"); _G.HS3_PARAR(h); return end
    if visto then
        if os.time() - visto >= 4 then
            _G.HS3_PARAR(h)
            local a, r = pcall(ler)
            p("resultado: " .. tostring(a) .. " " .. tostring(r) .. " " .. os.date("%H:%M:%S"))
        end
        return
    end
    local w = FindFirstOf("HS3BaggingWindow_Base")
    if ok(w) then
        local v = false
        pcall(function() v = w:IsVisible() end)
        if v then visto = os.time(); p("tela aberta: " .. nm(w) .. " [" .. cl(w) .. "] " .. os.date("%H:%M:%S")) end
    end
end)
return "esperando"
