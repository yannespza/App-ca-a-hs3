-- 30/12 17h45: depois de chegar, o bicho sai da roda e e trazido de volta? 50 s para chegar; depois alterna 35 s sem e com a trava.
local RAIZ = HS3.dir
local LG = assert(loadfile(RAIZ .. "Scripts\\lugar.lua"))()
local CD = assert(loadfile(RAIZ .. "dev\\c\\Scripts\\conduzir.lua"))(); CD.usar(LG)
local function w(s) local f = io.open(RAIZ .. "dev\\vira2.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local _, pawn = LG.jogador()
local pl = pawn:K2_GetActorLocation()
local porEsp = {}
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do pcall(function()
    local e = a.SpeciesTag.TagName:ToString(); local l = a:K2_GetActorLocation(); local d = LG.distancia(l, pl.X, pl.Y)
    if e:find("Prairie") or e:find("Rabbit") or e:find("Hare") or e:find("Bird") or e:find("Duck") then return end
    if not porEsp[e] or d < porEsp[e].d then porEsp[e] = { e = e, d = d, X = l.X, Y = l.Y, Z = l.Z } end
end) end
local ordem = {}; for _, v in pairs(porEsp) do ordem[#ordem + 1] = v end
table.sort(ordem, function(a, b) return a.d < b.d end)
w("=== inicio, " .. #ordem .. " especies")
local G = {}
for i = 1, math.min(5, #ordem) do
    local o = ordem[i]
    local ang = math.atan(o.Y - pl.Y, o.X - pl.X) + math.pi / 2
    local b = { dono = "sonda" .. i, x = o.X + 4500 * math.cos(ang), y = o.Y + 4500 * math.sin(ang), z = o.Z, fica_s = 9999 }
    local h = CD.escolher(b, function(e) return e == o.e end, {})
    if h then
        while #h.animais > 4 do table.remove(h.animais) end
        G[#G + 1] = { b = b, h = h, e = o.e:sub(15), s = {} }
        w(string.format("%s: %d, a %.0f m de mim", o.e:sub(15), #h.animais, o.d / 100))
    end
end
local t0, feito, passoEm, fase, faseEm = os.clock(), false, 0, 0, os.clock()
local function dif(a, b) local d = math.deg(a - b) % 360; if d > 180 then d = d - 360 end; return math.abs(d) end
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    local okT, eT = pcall(function()
        local agora = os.clock()
        if not LG.jogador() then feito = true; w("sem jogador"); return end
        if agora - faseEm > (fase == 0 and 50 or 35) then
            for _, g in ipairs(G) do
                local s, ch = g.s, 0
                for _, p in ipairs(g.h.animais) do if p.chegou then ch = ch + 1 end end
                w(string.format("fase %d %s %-20s quadros indo %d | de costas %.1f%% | viradas %d | chegados %d de %d | saiu da roda %d | paradas %d | andou chegado %.1f m | %s %s", fase, fase % 2 == 0 and "TRAVA" or "atual", g.e, s.n or 0,
                    (s.c or 0) / math.max(1, s.n or 0) * 100, s.vi or 0, ch, #g.h.animais, s.sai or 0, s.par or 0, (s.andou or 0) / 100, tostring(g.h.fim), tostring(g.h.susto)))
                g.s = {}
            end
            fase, faseEm = fase + 1, agora
            if fase > 4 then feito = true; w("fim"); return end
        end
        local anda = agora - passoEm >= 0.2
        if anda then passoEm = agora end
        local trava = fase % 2 == 0
        for _, g in ipairs(G) do
            if not g.h.fim then
                if anda then
                    g.h.fim = CD.passo(g.h, g.b)
                    if g.h.fim then w(g.e .. " solto: " .. g.h.fim .. " estado " .. tostring(g.h.susto)) end
                end
                if not g.h.fim then
                    for _, p in ipairs(g.h.animais) do pcall(function()
                        local a = LG.ator(p.nome); if not a then return end
                        local s, l = g.s, a:K2_GetActorLocation()
                        if p.dir then
                            local d = dif(math.rad(a:K2_GetActorRotation().Yaw), math.atan(p.dir.Y, p.dir.X))
                            s.n = (s.n or 0) + 1
                            if d > 90 then s.c = (s.c or 0) + 1; if not p.atras then s.vi = (s.vi or 0) + 1 end end
                            p.atras = d > 90
                        elseif p.chegou then
                            if p.ux then s.andou = (s.andou or 0) + math.sqrt((l.X - p.ux) ^ 2 + (l.Y - p.uy) ^ 2) end
                            local q = a:GetController():GetImmediateMoveDestination()
                            if (q.X ~= 0 or q.Y ~= 0) and LG.distancia(q, g.b.x, g.b.y) > 1900 then s.par = (s.par or 0) + 1 end
                        end
                        p.ux, p.uy = l.X, l.Y
                        if p.jaChegou and not p.chegou then s.sai = (s.sai or 0) + 1 end
                        p.jaChegou = p.chegou
                    end) end
                    CD.quadro(g.h, false, trava and g.b or nil)
                end
            end
        end
    end)
    if not okT then feito = true; w("erro " .. tostring(eT)) end
end)
