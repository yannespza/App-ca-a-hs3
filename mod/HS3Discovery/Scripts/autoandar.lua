-- Andar automático pela rota do GPS do app (04/12/2026, sondas autoandar 1–3).
-- O app grava rota_auto.txt (pontos da rota: trilha a pé até a estrada, estrada, trilha até cada parada) e manda
-- "autoandar iniciar". Aqui: liga o andar automático do próprio jogo (o mesmo da tecla Z, SetIsAutoRunning do Lyra)
-- e vira a câmera para um ponto ~8 m à frente na rota a cada 150 ms. O Shift do jogador continua correndo/andando.
-- Desvio: 6 raios 2,5 m à frente (centro e ombros, duas alturas); algo em pé no caminho → vira para o lado livre
-- mais perto do rumo. Travou mesmo assim (menos de 0,7 m em 2 s) → pula e vira 70° (alterna os lados); 4 seguidas
-- = para e avisa. Para também: no fim da rota, se o jogo desligar o andar (S, W…), com F6 ou pelo app ("autoandar
-- parar <motivo>", ex.: animal perto).
-- Eventos: autoandar {estado = "inicio" | "fim", motivo, andou_m, falta_m}.
local M = {}
_G.HS3_AUTO = _G.HS3_AUTO or { handle = nil }
local S = _G.HS3_AUTO

local OLHA_CM, GIRO_MAX, CHEGOU_CM = 800, 10, 400
local RAIO_CM, OMBRO_CM = 250, 35
local SEM_COR = { R = 0, G = 0, B = 0, A = 0 }

local function ok(o) return o ~= nil and o:IsValid() end
local function difAng(a, b) return (a - b + 540) % 360 - 180 end
local function dist(x, y, q) return math.sqrt((q[1] - x) ^ 2 + (q[2] - y) ^ 2) end

local function lerRota(DIR)
    local f = io.open(DIR .. "rota_auto.txt", "rb")
    if not f then return nil end
    local t = f:read("*a"); f:close()
    local id, nivel = t:match("^#rota%s+(%S+)%s+(%S+)")
    if not id then return nil end
    local pts = {}
    for linha in t:gmatch("[^\r\n]+") do
        local x, y = linha:match("^(%-?[%d%.]+)\t(%-?[%d%.]+)")
        if x then pts[#pts + 1] = { tonumber(x), tonumber(y) } end
    end
    return { id = id, nivel = nivel, pts = pts }
end

function M.ativo() return S.handle ~= nil end

function M.parar(motivo)
    if not S.handle then return end
    local h = S.handle
    S.handle = nil
    pcall(function() _G.HS3_PARAR(h) end)
    pcall(function() if ok(S.pc) then S.pc:SetIsAutoRunning(false) end end)
    local andou, falta, px, py = (S.percorrido or 0) / 100, nil, nil, nil
    pcall(function()
        local l = S.pawn:K2_GetActorLocation()
        local q = S.pts[#S.pts]
        falta = math.sqrt((q[1] - l.X) ^ 2 + (q[2] - l.Y) ^ 2) / 100
        px, py = math.floor(l.X + 0.5), math.floor(l.Y + 0.5)
    end)
    HS3.log(string.format("autoandar: fim (%s), andou %.0f m", tostring(motivo), andou))
    HS3.emit("autoandar", { estado = "fim", motivo = tostring(motivo or "?"), rota = S.id, andou_m = math.floor(andou + 0.5),
                            falta_m = falta and math.floor(falta + 0.5) or nil, desvios = S.desvios or 0, x = px, y = py })
end

-- algo em pé no rumo (graus)? ignora chão e ladeira (normal apontando para cima)
local function bloqueado(KSL, pawn, x, y, z, rumo)
    local a = math.rad(rumo)
    local fx, fy = math.cos(a), math.sin(a)
    local lx, ly = -fy, fx
    for _, lado in ipairs({ 0, OMBRO_CM, -OMBRO_CM }) do
        for _, alt in ipairs({ 0, 60 }) do
            local ox, oy, oz = x + lx * lado, y + ly * lado, z + alt
            local hit = {}
            local bateu = false
            pcall(function()
                bateu = KSL:LineTraceSingle(pawn, { X = ox, Y = oy, Z = oz },
                    { X = ox + fx * RAIO_CM, Y = oy + fy * RAIO_CM, Z = oz }, 0, false, {}, 0, hit, true, SEM_COR, SEM_COR, 0)
            end)
            -- 04/12: chão mais inclinado que ~45° (normal < 0,7) é parede para o personagem (morro impossível)
            if bateu and hit.ImpactNormal and hit.ImpactNormal.Z < 0.7 then return true end
        end
    end
    return false
end

function M.iniciar(ctx)
    if S.handle then M.parar("reiniciada") end
    local r = lerRota(ctx.DIR)
    local function falhou(motivo)
        HS3.log("autoandar: não começou (" .. motivo .. ")")
        HS3.emit("autoandar", { estado = "fim", motivo = motivo, rota = r and r.id or nil, andou_m = 0 })
    end
    if not r or #r.pts < 2 then return falhou("sem_rota") end
    if ctx.nivel and r.nivel ~= ctx.nivel then return falhou("outra_reserva") end
    local pc
    for _, o in ipairs(FindAllOf("HS3PlayerController") or {}) do
        if ok(o) and not o:GetFullName():find("Default__") then pc = o end
    end
    if not ok(pc) or not ok(pc.Pawn) then return falhou("sem_personagem") end
    local pawn = pc.Pawn
    local nomePawn = pawn:GetFullName()
    if nomePawn:find("Vehicle") then return falhou("no_carro") end
    local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    if not ok(KSL) then return falhou("sem_raio") end
    if not _G.HS3_LOOP then return falhou("mod") end   -- 04/12: o mod principal ainda não carregou
    local okL = pcall(function() pc:SetIsAutoRunning(true) end)
    if not okL then return falhou("jogo_recusou") end

    S.pc, S.pawn, S.pts, S.id = pc, pawn, r.pts, r.id
    S.percorrido, S.desvios = 0, 0
    local l0 = pawn:K2_GetActorLocation()
    local lx, ly = l0.X, l0.Y
    local idx, passos = 1, 0
    local hist = {}
    local desvioRumo, desvioAte = nil, 0
    local travadas, ladoTrava = 0, 1
    -- 04/12 (usuário: "ele continua tentando subir o morro sem parar"): sem chegar mais perto do ponto da rota em 8 s
    -- (escorregando, andando de lado no morro) também é travar: vira 90° por 3 s; na 3ª vez para e avisa o app
    local melhor, avancoEm, semProgresso, idxVisto = math.huge, 0, 0, 1
    local pts = r.pts
    HS3.log(string.format("autoandar: começou (%d pontos)", #pts))
    HS3.emit("autoandar", { estado = "inicio", rota = r.id, pontos = #pts })

    S.handle = _G.HS3_LOOP(150, function()
        if not S.handle then return end
        passos = passos + 1
        if not (ok(pc) and ok(pawn)) then M.parar("personagem"); return end
        if passos % 7 == 0 then          -- entrou no carro / trocou de personagem (~1 s)
            local mesmo = false
            pcall(function() mesmo = ok(pc.Pawn) and pc.Pawn:GetFullName() == nomePawn end)
            if not mesmo then M.parar("personagem"); return end
        end
        local l = pawn:K2_GetActorLocation()
        local x, y, z = l.X, l.Y, l.Z
        local passo = math.sqrt((x - lx) ^ 2 + (y - ly) ^ 2)
        S.percorrido = S.percorrido + passo; lx, ly = x, y
        local t = passos * 0.15        -- os.clock conta a CPU do jogo inteiro: não serve
        if passos > 3 then
            local auto = true
            pcall(function() auto = pc:GetIsAutoRunning() end)
            if auto == false then M.parar("voce"); return end
        end

        -- ponto alvo: o primeiro da rota a mais de 8 m à frente
        while idx < #pts and dist(x, y, pts[idx]) < OLHA_CM do idx = idx + 1 end
        local q = pts[idx]
        if idx == #pts and dist(x, y, q) < CHEGOU_CM then M.parar("chegou"); return end
        local quer = math.deg(math.atan(q[2] - y, q[1] - x))
        local dq = dist(x, y, q)
        if idx ~= idxVisto then idxVisto, melhor, avancoEm, semProgresso = idx, dq, t, 0 end
        if dq < melhor - 150 then melhor, avancoEm = dq, t end
        if t - avancoEm > 8 and t > desvioAte then
            semProgresso = semProgresso + 1
            if semProgresso > 2 then M.parar("travou"); return end
            desvioRumo, desvioAte = quer + 90 * ladoTrava, t + 3
            ladoTrava = -ladoTrava
            avancoEm, melhor = t + 3, dq
        end

        -- travou? (menos de 0,7 m em 2 s)
        hist[#hist + 1] = { x, y }
        if #hist > 13 then
            local a = table.remove(hist, 1)
            if math.sqrt((x - a[1]) ^ 2 + (y - a[2]) ^ 2) < 70 and t > desvioAte then
                travadas = travadas + 1
                if travadas > 4 then M.parar("travou"); return end
                pcall(function() pawn:Jump() end)
                desvioRumo, desvioAte = quer + 70 * ladoTrava, t + 1.5
                ladoTrava = -ladoTrava
                hist = {}
            end
        end
        if passo > 15 and t > desvioAte then travadas = 0 end

        -- desvio antes de bater
        local rumo = quer
        if t < desvioAte and desvioRumo then
            rumo = desvioRumo
        else
            desvioRumo = nil
            if bloqueado(KSL, pawn, x, y, z, quer) then
                for _, da in ipairs({ 15, -15, 30, -30, 45, -45, 60, -60, 75, -75, 90, -90 }) do
                    if not bloqueado(KSL, pawn, x, y, z, quer + da) then
                        desvioRumo = quer + da + (da > 0 and 10 or -10)
                        desvioAte = t + 1.0
                        rumo = desvioRumo
                        S.desvios = S.desvios + 1
                        break
                    end
                end
            end
        end

        local rot = pc:GetControlRotation()
        local d = difAng(rumo, rot.Yaw)
        if d > GIRO_MAX then d = GIRO_MAX elseif d < -GIRO_MAX then d = -GIRO_MAX end
        pc:SetControlRotation({ Pitch = rot.Pitch, Yaw = rot.Yaw + d, Roll = 0 })
    end)
end

return M
