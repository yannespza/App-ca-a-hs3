-- 31/12 11h45 (dono: "volta o trote até 300m e depois caminhada.. Se não vai demorar muito"): com o caçador longe o bicho não tem corpo. Acorda o
-- comedouro (como a câmera), pega o bando que o jogo criou e o conduz no trote até 300 m. Mede velocidade, chão e peso. Nada fica para trás.
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local CD = assert(loadfile(DIR .. "Scripts\\conduzir.lua"))()
CD.usar(LG)
local function w(s) local f = io.open(DIR .. "dev\\sonda_trote_longe.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local B = { x = -194800.0, y = -350721.3, z = -10737.2, dono = "sonda trote", anda = 30000, segura = true, roda = 600, volta = 1900 }
local fase, t, t0, feito, isca, ctl, h, passoEm, diz, voltas, vEm, erros = 0, os.clock(), os.clock(), false, nil, nil, nil, 0, 0, 0, os.clock(), 0
local function acabar(por)
    feito = true
    LG.apagar(ctl); LG.apagar(isca)
    _G.HS3_CAMFOTO = nil
    w("=== fim: " .. por)
end
w("=== inicio")
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    local ok, e = pcall(function()
        local agora = os.clock()
        voltas = voltas + 1
        if agora - vEm >= 5 then
            local s = string.format("fase %d voltas/s %.0f", fase, voltas / (agora - vEm))
            if h then
                for _, p in ipairs(h.animais) do
                    local a = LG.ator(p.nome)
                    if a then
                        local l = a:K2_GetActorLocation()
                        local _, pawn = LG.jogador()
                        local z = LG.terreno(pawn, l.X, l.Y, l.Z + 300, l.Z - 3000)
                        s = s .. string.format(" | %.0f m chão %s v %.0f est %s", LG.distancia(l, B.x, B.y) / 100, z and string.format("%.0f", l.Z - z) or "?", math.sqrt(a:GetVelocity().X ^ 2 + a:GetVelocity().Y ^ 2), tostring(a.AnimalBehaviourComp.BehaviourStateValue))
                    end
                end
                if h.saiu then s = s .. " saiu: " .. h.saiu end
            end
            w(s); voltas, vEm = 0, agora
        end
        if agora - t0 > 420 then acabar("tempo"); return end
        local pc, pawn = LG.jogador()
        if not pc then acabar("sem jogador"); return end
        if fase == 0 then
            if agora - t0 < 10 then return end                     -- 10 s de base para comparar o peso
            if _G.HS3_CAMFOTO then return end
            if LG.distancia(pawn:K2_GetActorLocation(), B.x, B.y) < 100000 then acabar("caçador perto"); return end
            _G.HS3_CAMFOTO = true
            isca = LG.acordar(pc, B.x, B.y, B.z + 15000); fase, t = 1, agora
        elseif fase == 1 then
            if agora - t < 1.5 then return end
            if not LG.terreno(pawn, B.x, B.y, B.z + 1500) then if agora - t > 20 then acabar("terreno") end; return end
            ctl = LG.chamarBichos(pc, isca); fase, t = 2, agora
        elseif fase == 2 then
            if agora - t < 0.6 then return end
            LG.esconder(isca); fase, t = 3, agora
        elseif fase == 3 then
            if agora - diz < 2 then return end
            diz = agora
            local n, perto = 0, 1e9
            for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do pcall(function()
                if a.SpeciesTag.TagName:ToString():find("Pronghorn") then n = n + 1; perto = math.min(perto, LG.distancia(a:K2_GetActorLocation(), B.x, B.y)) end end) end
            w("antilocapras com corpo: " .. n .. ", a mais perto a " .. math.floor(perto / 100) .. " m")
            if agora - t < 6 then return end
            h = CD.escolher(B, function(esp) return esp:find("Pronghorn", 1, true) ~= nil end, {})
            if h then fase, t = 4, agora; w("bando de " .. #h.animais .. " a " .. math.floor(h.d / 100) .. " m, trote " .. math.floor(h.animais[1].trote) .. " passo " .. math.floor(h.animais[1].passo) .. " calmo " .. math.floor(h.animais[1].calmo))
            elseif agora - t > 60 then acabar("ninguém") end
        else
            if agora - passoEm >= 0.2 then
                passoEm = agora
                local por = CD.passo(h, B)
                if por then acabar(por .. " " .. tostring(h.susto) .. " " .. tostring(h.saiu)); return end
                local longe = 0
                for _, p in ipairs(h.animais) do longe = math.max(longe, p.d or 1e9) end
                if longe <= 29500 then acabar("todos a menos de 300 m em " .. math.floor(agora - t) .. " s"); return end
            end
            CD.quadro(h, true, B)
        end
    end)
    if not ok then erros = erros + 1; w("ERRO " .. tostring(e)); if erros > 5 then acabar("erros") end end
end)
return "trote longe"
