-- Sonda painel do abate 3 (22/12, só leitura): lê na hora, UMA vez. Rodar com a tela da bala aberta (abate ou troféu do casarão), lista as peças
-- vivas da janela HS3BaggingWindow_*, a árvore de widgets e onde fica cada peça. Nada é escrito no jogo.
-- Saída: dev\sonda_abate_painel3.txt (cada passo é gravado antes do próximo, para saber onde parou se algo cair).
local NOME = "sonda_abate_painel3"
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
    if not ok(jan) then
        for _, o in ipairs(vivos("HS3AdditionalBaggingInfo")) do
            local v = false; pcall(function() v = o:IsVisible() end)
            local q = o
            for _ = 1, 30 do
                local pai; pcall(function() pai = q:GetOuter() end)
                if not ok(pai) then break end
                p("   dono: " .. nm(pai) .. " [" .. cl(pai) .. "] vis=" .. tostring(v))
                if cl(pai):find("Window", 1, true) then jan = pai end
                q = pai
            end
            if jan then break end
        end
    end
    if not ok(jan) then p("nenhuma janela visivel"); return "sem janela" end
    p("== arvore de " .. nm(jan))
    arvore(jan, 0)
    p("== fim " .. cont)
    return cont .. " pecas"
end
p("inicio " .. os.date("%H:%M:%S"))
local a, r = pcall(ler)
p("resultado: " .. tostring(a) .. " " .. tostring(r))
return tostring(r)
