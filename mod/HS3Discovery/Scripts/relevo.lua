-- relevo.lua (02/12): mede a altura do chão numa grade para o app traçar a rota da tocaia pelo terreno de verdade.
-- O app pede com o comando "relevo id x0 y0 nx ny passo" (cm). Cada ponto é um traço vertical (o mesmo do
-- alturaChao do main.lua, testado em 27/11). Poucos traços por volta do laço para não travar o jogo; no fim grava
-- relevo.txt: 1ª linha "id x0 y0 nx ny passo", depois as alturas (cm, inteiras; "n" onde o traço não achou chão).
-- Só lê: não cria nem muda nada no jogo.
local M = {}
local job = nil
local POR_VOLTA = 120

function M.pedir(ctx, id, x0, y0, nx, ny, passo)
    if not (x0 and y0 and nx and ny and passo) or nx < 1 or ny < 1 or nx * ny > 40000 or passo < 200 then
        ctx.log("relevo: pedido inválido")
        return
    end
    job = { ctx = ctx, id = id, x0 = x0, y0 = y0, nx = math.floor(nx), ny = math.floor(ny), passo = passo, i = 0, z = {} }
end

-- visada (02/12): o app grava visada_pedido.txt (1ª linha o id; depois "px py zx zy" por ponto candidato) e manda
-- "visada id". Para cada ponto: chão no ponto + olho a 1,5 m; para 5 pontos da zona (centro e 4 a 25 m) chão + 0,9 m
-- (peito do bicho); traço do olho até lá. Livre = não bateu em nada antes de chegar a 3 m do alvo.
-- Grava visada.txt: id, depois "px py zx zy livres total" por ponto (total 0 = sem chão carregado ali).
function M.pedirVisada(ctx, id)
    local f = io.open(ctx.DIR .. "visada_pedido.txt", "r")
    if not f then ctx.log("visada: sem pedido"); return end
    local linhas = {}
    for l in f:lines() do linhas[#linhas + 1] = l end
    f:close()
    if linhas[1] ~= tostring(id) then ctx.log("visada: pedido trocado"); return end
    local pts = {}
    for i = 2, #linhas do
        local px, py, zx, zy = linhas[i]:match("^(%S+)%s+(%S+)%s+(%S+)%s+(%S+)")
        if px then pts[#pts + 1] = { tonumber(px), tonumber(py), tonumber(zx), tonumber(zy) } end
    end
    if #pts == 0 or #pts > 400 then ctx.log("visada: pedido inválido"); return end
    job = { ctx = ctx, id = id, tipo = "visada", pts = pts, i = 0, saida = {}, chaoZona = {} }
end

local function chao(KSL, pawn, x, y, cor)
    local hit = {}
    local ok = KSL:LineTraceSingle(pawn, { X = x, Y = y, Z = 200000 }, { X = x, Y = y, Z = -200000 }, 0, false, {}, 0,
        hit, true, cor, cor, 0)
    if ok and hit.Location then return hit.Location.Z end
    return nil
end

local OFS = { { 0, 0 }, { 2500, 0 }, { -2500, 0 }, { 0, 2500 }, { 0, -2500 } }
local ALTURAS = { 150, 100, 40 }

local function passoVisada(KSL, pawn, cor)
    local feitos = 0
    while job.i < #job.pts and feitos < POR_VOLTA do
        job.i = job.i + 1
        local p = job.pts[job.i]
        local zc = chao(KSL, pawn, p[1], p[2], cor)
        feitos = feitos + 1
        local livres, total = 0, 0
        local porAltura = { 0, 0, 0 }            -- 02/12: em pé (1,5 m), agachado (1,0 m), deitado (0,4 m)
        if zc then
            for _, o in ipairs(OFS) do
                local tx, ty = p[3] + o[1], p[4] + o[2]
                local k = string.format("%.0f,%.0f", tx, ty)
                local zt = job.chaoZona[k]
                if zt == nil then
                    zt = chao(KSL, pawn, tx, ty, cor) or false
                    job.chaoZona[k] = zt
                    feitos = feitos + 1
                end
                if zt then
                    local alvo = { X = tx, Y = ty, Z = zt + 90 }
                    total = total + 1
                    for ia, alt in ipairs(ALTURAS) do
                        local olho = { X = p[1], Y = p[2], Z = zc + alt }
                        local hit = {}
                        local bateu = KSL:LineTraceSingle(pawn, olho, alvo, 0, false, {}, 0, hit, true, cor, cor, 0)
                        feitos = feitos + 1
                        local livre = not bateu or not hit.Location
                        if not livre then
                            local dx, dy, dz = hit.Location.X - alvo.X, hit.Location.Y - alvo.Y, hit.Location.Z - alvo.Z
                            livre = dx * dx + dy * dy + dz * dz < 300 * 300
                        end
                        if livre then porAltura[ia] = porAltura[ia] + 1 end
                    end
                end
            end
            livres = porAltura[1]
        end
        -- formato: px py zx zy livres(em pé) total livres_agachado livres_deitado
        job.saida[#job.saida + 1] = string.format("%.0f %.0f %.0f %.0f %d %d %d %d", p[1], p[2], p[3], p[4], livres, total,
            porAltura[2], porAltura[3])
    end
    if job.i >= #job.pts then
        job.ctx.writeFile(job.ctx.DIR .. "visada.txt", tostring(job.id) .. "\n" .. table.concat(job.saida, "\n") .. "\n")
        job.ctx.log(string.format("visada %s: %d pontos", tostring(job.id), #job.pts))
        job = nil
    end
end

function M.ativo() return job ~= nil end

function M.passo()
    if not job then return end
    local pc = FindFirstOf("HS3PlayerController")
    if not pc or not pc:IsValid() or not pc.Pawn or not pc.Pawn:IsValid() then return end
    local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    if not KSL or not KSL:IsValid() then return end
    if job.tipo == "visada" then
        passoVisada(KSL, pc.Pawn, { R = 0, G = 0, B = 0, A = 0 })
        return
    end
    local total = job.nx * job.ny
    local fim = math.min(job.i + POR_VOLTA, total)
    local cor = { R = 0, G = 0, B = 0, A = 0 }
    for k = job.i, fim - 1 do
        local ix, iy = k % job.nx, k // job.nx
        local x, y = job.x0 + ix * job.passo, job.y0 + iy * job.passo
        local hit = {}
        local ok = KSL:LineTraceSingle(pc.Pawn, { X = x, Y = y, Z = 200000 }, { X = x, Y = y, Z = -200000 }, 0, false, {}, 0,
            hit, true, cor, cor, 0)
        if ok and hit.Location then
            job.z[k + 1] = tostring(math.floor(hit.Location.Z + 0.5))
        else
            job.z[k + 1] = "n"
        end
    end
    job.i = fim
    if fim >= total then
        local cab = string.format("%s %d %d %d %d %d", tostring(job.id), math.floor(job.x0), math.floor(job.y0), job.nx, job.ny,
            math.floor(job.passo))
        job.ctx.writeFile(job.ctx.DIR .. "relevo.txt", cab .. "\n" .. table.concat(job.z, " ") .. "\n")
        job.ctx.log(string.format("relevo %s: %d pontos", tostring(job.id), total))
        job = nil
    end
end

return M
