-- 30/12 17h35: por que viram para tras. Conduz ate 4 especies; alterna 25 s do jeito atual e 25 s com o pedido refeito no mesmo quadro.
local RAIZ = HS3.dir
local LG = assert(loadfile(RAIZ .. "Scripts\\lugar.lua"))()
local CD = assert(loadfile(RAIZ .. "dev\\c\\Scripts\\conduzir.lua"))(); CD.usar(LG)
local function w(s) local f = io.open(RAIZ .. "dev\\vira1.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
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
for i = 1, math.min(4, #ordem) do
    local o = ordem[i]
    local ang = math.atan(o.Y - pl.Y, o.X - pl.X) + math.pi / 2
    local b = { dono = "sonda" .. i, x = o.X + 45000 * math.cos(ang), y = o.Y + 45000 * math.sin(ang), z = o.Z }
    local h = CD.escolher(b, function(e) return e == o.e end, {})
    if h then
        while #h.animais > 3 do table.remove(h.animais) end
        G[#G + 1] = { b = b, h = h, e = o.e:sub(15), s = {} }
        pcall(function()
            local a = LG.ator(h.animais[1].nome); local m = a.CharacterMovement
            w(string.format("%s: %d, a %.0f m de mim; gira com o movimento %s, com o controle %s, giro %.0f graus/s", o.e:sub(15), #h.animais, o.d / 100, tostring(m.bOrientRotationToMovement), tostring(m.bUseControllerDesiredRotation), m.RotationRate.Yaw))
        end)
    end
end
local t0, feito, passoEm, fase, faseEm, ev = os.clock(), false, 0, 0, -99, 0
local function dif(a, b) local d = math.deg(a - b) % 360; if d > 180 then d = d - 360 end; return math.abs(d) end
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    local okT, eT = pcall(function()
        local agora = os.clock()
        if not LG.jogador() then feito = true; w("sem jogador"); return end
        if agora - faseEm > 25 then
            if fase > 0 then
                for _, g in ipairs(G) do
                    local s = g.s
                    w(string.format("%s %-22s quadros %d | de costas %.1f%% | viradas %d | destino do jogo %.1f%% | trocas %d | v %.0f %s", CD.FIRME and "FIRME" or "atual", g.e, s.n or 0, (s.c or 0) / math.max(1, s.n or 0) * 100,
                        s.vi or 0, (s.dj or 0) / math.max(1, s.n or 0) * 100, CD.trocas or 0, (s.v or 0) / math.max(1, s.n or 0), tostring(g.h.fim)))
                    g.s = {}
                end
            end
            fase, faseEm, CD.trocas = fase + 1, agora, 0
            CD.FIRME = fase % 2 == 0
            if fase > 6 then feito = true; w("fim"); return end
        end
        local anda = agora - passoEm >= 0.2
        if anda then passoEm = agora end
        for _, g in ipairs(G) do
            if not g.h.fim then
                if anda then g.h.fim = CD.passo(g.h, g.b) end
                if not g.h.fim then
                    for _, p in ipairs(g.h.animais) do pcall(function()
                        local a = LG.ator(p.nome); if not a or not p.dir then return end
                        local s, c = g.s, a.AnimalBehaviourComp
                        local yaw = math.rad(a:K2_GetActorRotation().Yaw)
                        local d = dif(yaw, math.atan(p.dir.Y, p.dir.X))
                        local q = a:GetController():GetImmediateMoveDestination()
                        local longe = p.quer and math.sqrt((q.X - p.quer.X) ^ 2 + (q.Y - p.quer.Y) ^ 2) or -1
                        local v = a:GetVelocity()
                        s.n, s.v = (s.n or 0) + 1, (s.v or 0) + math.sqrt(v.X ^ 2 + v.Y ^ 2)
                        if d > 90 then s.c = (s.c or 0) + 1 end
                        if longe > 200 then s.dj = (s.dj or 0) + 1 end
                        local det = longe > 200
                        if d > 90 and not p.atras then s.vi = (s.vi or 0) + 1 end
                        if (det ~= p.det or (d > 90) ~= (p.atras or false)) and ev < 160 then
                            ev = ev + 1
                            w(string.format("  %s%s giro fora %.0f, destino do jogo a %.0f m do nosso, estado %d valor %d caminho %d alerta %s v %.0f", CD.FIRME and "F " or "", g.e, d, longe / 100, c.AnimalState & 4095, c.BehaviourStateValue, c.PathFollowingStatus, tostring(c.bIsAlerted), math.sqrt(v.X ^ 2 + v.Y ^ 2)))
                        end
                        p.det, p.atras = det, d > 90
                    end) end
                    CD.quadro(g.h)
                end
            end
        end
    end)
    if not okT then feito = true; w("erro " .. tostring(eT)) end
end)
