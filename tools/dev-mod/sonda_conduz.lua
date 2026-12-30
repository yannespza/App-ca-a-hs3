-- 30/12 12h55: o comedouro.lua e o conduzir.lua novos, de verdade, em 4 comedouros de teste longe da vista (nada e montado nem cobrado).
-- 200 s depois do comeco, um barulho ao lado de um bando: tem de fugir e ser solto.
local RAIZ = HS3.dir
local DIR = RAIZ .. "dev\\c\\"
local LG = assert(loadfile(RAIZ .. "Scripts\\lugar.lua"))()
local M = assert(loadfile(DIR .. "Scripts\\comedouro.lua"))()
local CDr = assert(loadfile(DIR .. "Scripts\\conduzir.lua"))()
local function w(s) local f = io.open(RAIZ .. "dev\\conduz.txt", "ab"); f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end
local _, pawn = LG.jogador()
local COM = { { "felt", 65851.2, -172591.1, "felino" }, { "milt", -2000.0, -217000.0, "milho" }, { "port", -27000.0, -166000.0, "porco" } }
local f = io.open(DIR .. "comedouros_jogo.txt", "wb")
f:write("#versao t Texas_a\n")
for _, c in ipairs(COM) do
    local z = LG.terreno(pawn, c[2], c[3], 20000) or 0
    f:write(string.format("%s\t%.1f\t%.1f\t%.1f\t0.0\t100\t%s\n", c[1], c[2], c[3], z, c[4])); w(string.format("%s z %.0f", c[1], z))
end
f:close()
f = io.open(DIR .. "comedouro.txt", "wb"); f:write("1"); f:close()
-- espia: guarda os bandos escolhidos e mede o custo por quadro
local vistos, custoP, nP, custoQ, nQ, maxP = {}, 0, 0, 0, 0, 0
local esc, pas, qua = CDr.escolher, CDr.passo, CDr.quadro
CDr.escolher = function(b, s, e) local h = esc(b, s, e); if h then vistos[#vistos + 1] = { h = h, b = b } end; return h end
CDr.passo = function(h, b) local t = os.clock(); local r = pas(h, b); t = os.clock() - t; custoP, nP, maxP = custoP + t, nP + 1, math.max(maxP, t); return r end
CDr.quadro = function(h) local t = os.clock(); qua(h); custoQ, nQ = custoQ + os.clock() - t, nQ + 1 end
local t0, n, feito, susto = os.clock(), 0, false, false
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    n = n + 1
    local s = os.clock() - t0
    local okA, eA = pcall(function()
        if s > 420 or not LG.jogador() then feito = true; M.sincronizar({ DIR = DIR, nivel = "Texas_a", log = w, CD = CDr, so_apagar = true }); w("=== fim"); return end
        if n % 60 == 1 then M.sincronizar({ DIR = DIR, nivel = "Texas_a", log = w, CD = CDr }) end
        M.calar()
        if s > 200 and not susto then
            susto = true
            for _, v in ipairs(vistos) do
                local p = v.h.animais[1]
                local a = p and v.b.tipo == "milho" and LG.ator(p.nome)
                if a then
                    local l = a:K2_GetActorLocation()
                    StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary"):QueueEventFoliageSound({ X = l.X + 800, Y = l.Y, Z = l.Z }, 120.0)
                    w("barulho a 8 m do bando do milho")
                end
            end
        end
        if n % 600 == 0 then
            for _, v in ipairs(vistos) do
                local t = {}
                for _, p in ipairs(v.h.animais) do
                    local a = LG.ator(p.nome)
                    if a then
                        local vv, c = a:GetVelocity(), a.AnimalBehaviourComp
                        t[#t + 1] = string.format("%.0fm/%.1f/st%d%s%s%s", LG.distancia(a:K2_GetActorLocation(), v.b.x, v.b.y) / 100, math.sqrt(vv.X ^ 2 + vv.Y ^ 2) / 100, c.AnimalState & 4095, c.bIsAlerted and "!" or "", p.chegou and "*" or "", p.preso > 0 and "p" .. p.preso or "")
                    end
                end
                w(v.b.tipo .. (v.h.fim and " (solto " .. v.h.fim .. ") " or " ") .. table.concat(t, "  "))
            end
            w(string.format("custo: passo %.2f ms (max %.1f), quadro %.3f ms", nP > 0 and custoP / nP * 1000 or 0, maxP * 1000, nQ > 0 and custoQ / nQ * 1000 or 0))
            maxP = 0
        end
    end)
    if not okA then w("erro " .. tostring(eA)); feito = true end
end)
