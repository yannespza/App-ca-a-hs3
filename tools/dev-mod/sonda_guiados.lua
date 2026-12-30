-- 30/12 13h40: guiados.lua novo, de verdade: veados a uma zona a ~290 m (espreita), porcos dormindo a uma zona de comer a 165 m (historia) e
-- queixadas a um lugar a 190 m (ameaca). Aos 300 s a ordem dos veados sai (cacador chegou): ficam por conta deles.
local RAIZ = HS3.dir
local DIR = RAIZ .. "dev\\c\\"
local LG = assert(loadfile(RAIZ .. "Scripts\\lugar.lua"))()
local M = assert(loadfile(DIR .. "Scripts\\guiados.lua"))()
local MC = assert(loadfile(DIR .. "Scripts\\comedouro.lua"))()
local CD = assert(loadfile(DIR .. "Scripts\\conduzir.lua"))(); CD.usar(LG)
local function w(s) local f = io.open(RAIZ .. "dev\\guiados.txt", "ab"); f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end
local E = "espreita\t7389.0\t-215299.0\t-4500.0\t40\t90\t1\tAnimals.Types.Deer.WhiteTail.Texas\t845009,189685\n"
local H = "historia\t49460.0\t-168207.0\t-4500.0\t40\t90\t1\tAnimals.Types.Pig.Feral\t-\n"
local A = "ameaca\t-30244.0\t-129964.0\t-4500.0\t40\t90\t0\tAnimals.Types.Peccary.Collared\t16944\n"
local v = 0
local function ordem(t) v = v + 1; local f = io.open(DIR .. "guiados.txt", "wb"); f:write("#versao p" .. v .. " Texas_a\n" .. t); f:close() end
ordem(E .. H .. A)
local vistos, esc, custo, nc = {}, CD.escolher, 0, 0
CD.escolher = function(o, s, e) local h = esc(o, s, e); if h then vistos[#vistos + 1] = { h = h, o = o } end; return h end
local t0, n, feito, saiu = os.clock(), 0, false, false
local ctx = { DIR = DIR, nivel = "Texas_a", log = w, CD = CD, LG = LG, comedouro = MC }
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    n = n + 1
    local s = os.clock() - t0
    local okA, eA = pcall(function()
        if s > 420 or not LG.jogador() then feito = true; ctx.so_apagar = true; M.sincronizar(ctx); w("=== fim"); return end
        if s > 300 and not saiu then saiu = true; ordem(H .. A); w("cacador chegou: ordem dos veados saiu") end
        if n % 60 == 1 then M.sincronizar(ctx) end
        local t = os.clock(); M.quadro(); custo, nc = custo + os.clock() - t, nc + 1
        if n % 600 == 0 then
            for _, x in ipairs(vistos) do
                local t = {}
                for _, p in ipairs(x.h.animais) do
                    local a = LG.ator(p.nome)
                    if a then
                        local vv, c = a:GetVelocity(), a.AnimalBehaviourComp
                        t[#t + 1] = string.format("%.0fm/%.1f/st%d%s%s%s", LG.distancia(a:K2_GetActorLocation(), x.o.x, x.o.y) / 100, math.sqrt(vv.X ^ 2 + vv.Y ^ 2) / 100, c.AnimalState & 4095, p.deitado and "d" or "", p.chegou and "*" or "", p.preso > 0 and "p" .. p.preso or "")
                    end
                end
                w(x.o.id .. (x.h.fim and " (" .. x.h.fim .. ") " or " ") .. table.concat(t, "  "))
            end
            w(string.format("custo por quadro %.3f ms", custo / nc * 1000))
        end
    end)
    if not okA then w("erro " .. tostring(eA)); feito = true end
end)
