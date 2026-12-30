_G.HS3_TIROU = nil
-- 30/12 16h20: conduzir.lua novo, de verdade: ate 3 especies ao mesmo tempo, trote ate 250 m e caminhando depois; mede as patas (0,7 s por janela).
local RAIZ = HS3.dir
local LG = assert(loadfile(RAIZ .. "Scripts\\lugar.lua"))()
local CD = assert(loadfile(RAIZ .. "dev\\c\\Scripts\\conduzir.lua"))(); CD.usar(LG)
local function w(s) local f = io.open(RAIZ .. "dev\\perna9.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local _, pawn = LG.jogador()
local pl = pawn:K2_GetActorLocation()
local porEsp = {}
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do pcall(function()
    local e = a.SpeciesTag.TagName:ToString(); local l = a:K2_GetActorLocation(); local d = LG.distancia(l, pl.X, pl.Y)
    if e:find("Prairie") or e:find("Rabbit") or e:find("Hare") or e:find("Bird") or e:find("Duck") then return end
    if not porEsp[e] or d < porEsp[e].d then porEsp[e] = { e = e, d = d, X = l.X, Y = l.Y, Z = l.Z } end
end) end
local ordem = {}; for _, v in pairs(porEsp) do ordem[#ordem + 1] = v end
table.sort(ordem, function(a, b) local pa, pb = a.e:find("Peccary") and 0 or 1, b.e:find("Peccary") and 0 or 1; if pa ~= pb then return pa < pb end; return a.d < b.d end)
local G = {}
for i = 1, math.min(3, #ordem) do
    local o = ordem[i]
    local ang = math.atan(o.Y - pl.Y, o.X - pl.X) + math.pi / 2
    local b = { dono = "sonda" .. i, x = o.X + 33000 * math.cos(ang), y = o.Y + 33000 * math.sin(ang), z = o.Z }
    -- para o lado que fica mais perto do cacador
    local b2 = { dono = "sonda" .. i, x = o.X - 33000 * math.cos(ang), y = o.Y - 33000 * math.sin(ang), z = o.Z }
    if LG.distancia({ X = b2.x, Y = b2.y }, pl.X, pl.Y) < LG.distancia({ X = b.x, Y = b.y }, pl.X, pl.Y) then b = b2 end
    local h = CD.escolher(b, function(e) return e == o.e end, {})
    if h then
        local g = { b = b, h = h, e = o.e:sub(15), pes = {}, d = {} }
        local a0 = LG.ator(h.animais[1].nome)
        pcall(function() for k = 0, a0.Mesh:GetNumBones() - 1 do local n = a0.Mesh:GetBoneName(k):ToString(); if n:find("BigToe") or n:find("Toe_01") or n:find("Hoof") or n:find("Toe$") then g.pes[#g.pes + 1] = n end end end)
        while #g.pes > 4 do table.remove(g.pes) end
        for _, p in ipairs(h.animais) do local a = LG.ator(p.nome); if a then pcall(function() p.vis = a.Mesh.VisibilityBasedAnimTickOption; a.Mesh.VisibilityBasedAnimTickOption = 0 end) end end
        G[#G + 1] = g
        w(string.format("%s: %d a %.0f m do destino e %.0f m de mim; passo %.0f trote %.0f; pes %s", g.e, #h.animais, h.d / 100, o.d / 100, h.animais[1].passo, h.animais[1].trote, table.concat(g.pes, " ")))
    end
end
local t0, feito, passoEm, resumoEm, custo, nc = os.clock(), false, 0, os.clock(), 0, 0
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    local okT, eT = pcall(function()
        local agora = os.clock()
        if not LG.jogador() then feito = true; w("sem jogador"); return end
        if agora - t0 > 330 then
            feito = true
            for _, g in ipairs(G) do for _, p in ipairs(g.h.animais) do local a = LG.ator(p.nome); if a and p.vis then pcall(function() a.Mesh.VisibilityBasedAnimTickOption = p.vis end) end end end
            w(string.format("fim; custo por quadro %.3f ms", custo / nc * 1000)); return
        end
        local anda = agora - passoEm >= 0.2
        if anda then passoEm = agora end
        local t = os.clock()
        for _, g in ipairs(G) do
            if anda and not g.h.fim then g.h.fim = CD.passo(g.h, g.b); if g.h.fim then w(g.e .. ": solto (" .. g.h.fim .. ")") end end
            if not g.h.fim then CD.quadro(g.h) end
        end
        custo, nc = custo + os.clock() - t, nc + 1
        for _, g in ipairs(G) do
            for i = 1, math.min(6, #g.h.animais) do
                local p = g.h.animais[i]; local a = LG.ator(p.nome)
                if a and g.pes[1] then
                    local l, v = a:K2_GetActorLocation(), a:GetVelocity(); local vv = math.sqrt(v.X ^ 2 + v.Y ^ 2)
                    local d = g.d[p.nome] or { o = {} }; g.d[p.nome] = d
                    if vv < 25 or not p.dir then d.tj = nil
                    else
                        if not d.tj or agora - d.tj > 0.7 then
                            if d.tj then
                                local s4 = 0; for k = 1, #g.pes do s4 = s4 + d.o[k].M - d.o[k].m end; s4 = s4 / #g.pes
                                g.jan, g.amp, g.vv = (g.jan or 0) + 1, (g.amp or 0) + s4, (g.vv or 0) + d.vs / d.vn
                                if s4 < 6 then g.des = (g.des or 0) + 1; g.desv = (g.desv or 0) + d.vs / d.vn end
                            end
                            d.tj, d.vs, d.vn = agora, 0, 0
                            for k = 1, #g.pes do d.o[k] = { M = -1e9, m = 1e9 } end
                        end
                        d.vs, d.vn = d.vs + vv, d.vn + 1
                        for k = 1, #g.pes do local o = a.Mesh:GetSocketLocation(FName(g.pes[k])); local f = ((o.X - l.X) * v.X + (o.Y - l.Y) * v.Y) / vv; local e = d.o[k]; e.M, e.m = math.max(e.M, f), math.min(e.m, f) end
                    end
                end
            end
        end
        if agora - t0 > 290 and not _G.HS3_TIROU then
            _G.HS3_TIROU = true
            local _, pw = LG.jogador()
            StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary"):QueueEventGunshot(pw, 600.0); w("tiro do cacador, ouvido ate 600 m")
        end
        if agora - resumoEm > 15 then
            resumoEm = agora
            for _, g in ipairs(G) do
                local t2 = {}
                for _, p in ipairs(g.h.animais) do local a = LG.ator(p.nome); if a then t2[#t2 + 1] = string.format("%.0f%s/%d", (p.d or 0) / 100, p.chegou and "*" or p.dir and "" or "-", a.AnimalBehaviourComp.AnimalState & 4095) end end
                w(string.format("%s v %.0f patas %.0f cm deslizou %d de %d (a %.0f cm/s) | %s", g.e, (g.vv or 0) / math.max(1, g.jan or 0), (g.amp or 0) / math.max(1, g.jan or 0), g.des or 0, g.jan or 0, (g.desv or 0) / math.max(1, g.des or 0), table.concat(t2, " ") .. " saiu: " .. tostring(g.h.saiu)))
                g.jan, g.amp, g.vv, g.des, g.desv = 0, 0, 0, 0, 0
            end
        end
    end)
    if not okT then feito = true; w("erro " .. tostring(eT)) end
end)
