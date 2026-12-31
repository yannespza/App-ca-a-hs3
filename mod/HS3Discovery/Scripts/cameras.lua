-- Câmeras de trilha (23/12, pedido do usuário: "uma câmera na reserva que registre em imagens mesmo eu estando longe").
--  * cameras_jogo.txt (o app escreve): "#versao <v> <mapa>" e uma linha por câmera: id x y z yaw pitch apoio chao texto subtexto
--    (separadas por tab). A câmera aparece presa no tronco ou numa estaca, com o aviso de interação do próprio jogo:
--    tecla E = ver as fotos; segurar E = tirar a câmera.
--  * comando "camera_por <ref> <altura_cm>": escolhe o lugar (o tronco para onde ele olha, a até 3 m; sem tronco, uma estaca
--    à frente), com a câmera virada para ele, e responde com o evento camera_lugar. Quem guarda e manda criar é o app.
--  * comando "camera_foto <ref> <x> <y> <z> <yaw> <pitch> <espera_s> <ids|teste> [<x> <y> <z> do comedouro na mira]": tira a foto do lugar. Longe do caçador, o
--    mod acorda o lugar (lugar.lua) e o jogo cria ali os bichos de verdade; só fotografa se um deles entrar no quadro.
--    Resposta: evento camera_foto, com a imagem em cameras\<ref>.png; com pouca luz vêm também <ref>_flash.png e <ref>_ir.png.
-- Uma foto por vez; tudo o que foi criado para ela é apagado no fim, mesmo com erro.
local M = {}

local CAMERA = "/HS3Core/Props/WildlifeCamera/SM_WildlifeCamera.SM_WildlifeCamera"
local ESTACA = "/HS3Core/Props/Barn/SM_Barn_FencePost_a.SM_Barn_FencePost_a"
local ATOR_MALHA = "/Script/Engine.StaticMeshActor"
local ESCALA, FRENTE = 0.5, 1.5          -- a malha tem o dobro do tamanho; 1,5 cm à frente do tronco
local LENTE = 14                         -- a foto sai de 14 cm à frente da câmera (não vê a si mesma)
-- 23/12 15h16 (usuário: "o ideal é que seja meio perto, quase só na frente dela"). Fotos de teste a 6, 10, 20, 30 e 50 m: a
-- 10 m o veado aparece bem, a 20 m com a lente de 70 graus já é um ponto. Lente de 52 graus (como as de verdade) e limite de
-- 25 m de dia e 20 m de noite; até 12 m fotografa na hora, mais longe espera o bicho chegar mais perto.
local ALCANCE, ALCANCE_NOITE, BOM, FOV = 2500, 2000, 12, 52
local ESPERA_PERTO = 12                  -- segundos esperando ele se aproximar
local TRONCO_M, ESTACA_M = 300, 180      -- até onde alcança o tronco; onde fica a estaca
local JA_VIVO = 45000                    -- a menos de 450 m do caçador os bichos e o terreno já existem
local LARG, ALT = 960, 540
local ACIMA = 15000

-- 31/12 (dono longe, comedouro a 10 m da câmera): a antilocapra comia a 14-22 m do comedouro, quase sempre ao lado ou atrás da câmera (3
-- tentativas, nenhuma foto). Com o lugar acordado para a foto, quem está no comedouro anda até a comida, à frente da lente.
local GUIA_M, GUIA_MIN, GUIA_MAX, GUIA_S = 6500, 800, 1700, 45      -- cm: quem está a até isto do comedouro; onde param, a partir da câmera; s: espera por eles
local CD = nil                           -- conduzir.lua

local LG = nil
local function lugar(DIR)
    if not LG then LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))() end
    return LG
end
local function rad(g) return g * math.pi / 180 end
local function norm(g) g = g % 360; if g > 180 then g = g - 360 end; return g end

------------------------------------------------------------------ lista do app
local function lista(DIR, nivel)
    local l, f = {}, io.open(DIR .. "cameras_jogo.txt", "rb")
    if not f then return l end
    local cab = f:read("*l") or ""
    if cab:match("^#versao%s+%S+%s+(%S+)") ~= nivel then f:close(); return l end
    for linha in f:lines() do
        local t = {}
        for v in (linha:gsub("\r", "") .. "\t"):gmatch("([^\t]*)\t") do t[#t + 1] = v end
        if #t >= 10 and tonumber(t[2]) and tonumber(t[4]) then
            l[t[1]] = { x = tonumber(t[2]), y = tonumber(t[3]), z = tonumber(t[4]), yaw = tonumber(t[5]), pitch = tonumber(t[6]),
                        apoio = t[7], chao = tonumber(t[8]), texto = t[9], sub = t[10], lugar = table.concat(t, "|", 2, 8) }
        end
    end
    f:close()
    return l
end

------------------------------------------------------------------ a câmera no mundo
local criadas = {}          -- id -> { ator, estaca, lugar, texto } (nomes; nada de UObject guardado)
local falhas = {}
local nivelVisto, ultima = nil, 0

local function objeto(pc, malha, pos, rot, escala)
    local a = LG.criar(pc, ATOR_MALHA, pos, function(q)
        pcall(function() q.StaticMeshComponent:SetMobility(2) end)
        q.StaticMeshComponent:SetStaticMesh(malha)
    end)
    a:SetActorScale3D({ X = escala, Y = escala, Z = escala })
    a:K2_SetActorLocationAndRotation(pos, rot, false, {}, true)
    return a
end
local function escreverAviso(comp, c)
    local o = comp.InteractionOptions
    o.bShowBaseInteractionText = true
    o.Text = FText(c.texto)
    o.SubText = FText(c.sub .. " · segure para tirar")          -- o texto próprio do "segurar" do jogo não aparece num objeto nosso
end
local function criar(id, c)
    local pc = LG.jogador()
    if not pc then return end
    local mc = LG.malha(CAMERA)
    if not mc then error("malha da câmera não carregou") end
    local r = { lugar = c.lugar, texto = c.texto .. c.sub }
    if c.apoio == "estaca" and c.chao then
        local me = LG.malha(ESTACA)
        if me then
            -- estaca de 9 x 9 cm e 1,75 m: o topo 35 cm acima da câmera e o resto enterrado
            local b, y = me:GetBoundingBox(), rad(c.yaw)
            local cx, cy = (b.Min.X + b.Max.X) / 2, (b.Min.Y + b.Max.Y) / 2
            local tras = (b.Max.X - b.Min.X) / 2 + 0.6
            local e = objeto(pc, me, { X = c.x - math.cos(y) * tras - (cx * math.cos(y) - cy * math.sin(y)),
                                       Y = c.y - math.sin(y) * tras - (cx * math.sin(y) + cy * math.cos(y)), Z = c.z + 35 - b.Max.Z },
                             { Pitch = 0, Yaw = c.yaw, Roll = 0 }, 1)
            r.estaca = LG.caminho(e)
        end
    end
    -- a frente da malha é o lado +Y dela: o giro do objeto é o rumo menos 90 graus; a inclinação da lente vira Roll
    local a = objeto(pc, mc, { X = c.x, Y = c.y, Z = c.z }, { Pitch = 0, Yaw = c.yaw - 90, Roll = -(c.pitch or 0) }, ESCALA)
    r.ator = LG.caminho(a)
    criadas[id] = r
    local comp = a:AddComponentByClass(StaticFindObject("/Script/HS3CoreRuntime.HS3InteractableComponent"), false, LG.tf({ X = 0, Y = 0, Z = 0 }), false)
    if LG.ok(comp) then
        comp:SetBoxExtent({ X = 60, Y = 60, Z = 70 }, true)
        escreverAviso(comp, c)
        comp:ToggleInteractionsEnabled(true)
    end
end
local function apagar(id)
    local r = criadas[id]
    if r then LG.apagar(r.ator); LG.apagar(r.estaca) end
    criadas[id] = nil
end

function M.sincronizar(ctx)
    lugar(ctx.DIR)
    if ctx.nivel ~= nivelVisto then criadas, falhas, nivelVisto = {}, {}, ctx.nivel end
    local l = lista(ctx.DIR, ctx.nivel)
    for id, r in pairs(criadas) do
        local c = l[id]
        if not c or c.lugar ~= r.lugar or (c.texto .. c.sub ~= r.texto and not ctx.so_apagar) then apagar(id) end
    end
    if ctx.so_apagar then return end
    for id, c in pairs(l) do
        if not criadas[id] or not LG.ator(criadas[id].ator) then
            if (falhas[id] or 0) < 3 and os.clock() - ultima > 1.5 then
                ultima = os.clock()
                if criadas[id] then apagar(id) end
                local ok, e = pcall(criar, id, c)
                if ok and criadas[id] then ctx.log("câmera " .. id .. " no lugar (" .. c.apoio .. ")")
                else falhas[id] = (falhas[id] or 0) + 1; ctx.log("câmera " .. id .. ": " .. tostring(e)) end
            end
            return
        end
    end
end

------------------------------------------------------------------ tecla E (os ganchos só anotam)
local function qualCamera()
    local l = FindAllOf("HS3GameplayAbility_Interact") or {}
    for i = 1, #l do
        local id = nil
        pcall(function()
            if not LG.ok(l[i]) then return end
            local alvo = l[i].InteractionTarget
            if not LG.ok(alvo) then return end
            local dono = LG.caminho(alvo:GetOwner())
            for k, r in pairs(criadas) do if r.ator == dono then id = k end end
        end)
        if id then return id end
    end
    return nil
end
function M.ganchos(ctx)
    if _G.HS3_CAM_E or not next(criadas) then return end
    local E = {}
    local ok, e = pcall(function()
        RegisterHook("/Script/HS3CoreRuntime.HS3GameplayAbility_Interact:OnInteractPressed", function() E.tocou = os.clock() end)
        RegisterHook("/Script/HS3CoreRuntime.HS3GameplayAbility_Interact:OnHoldInteractTimeReached", function() E.segurou = os.clock() end)
    end)
    _G.HS3_CAM_E = E
    ctx.log("tecla E nas câmeras: " .. (ok and "ativa" or tostring(e)))
end
-- Medido no jogo (23/12): o toque só dispara OnInteractPressed, ao soltar a tecla; segurar até o fim só dispara
-- OnHoldInteractTimeReached. Nunca vêm os dois.
function M.passoTecla(ctx)
    local E = _G.HS3_CAM_E
    if not E or not (E.tocou or E.segurou) then return end
    local acao = E.segurou and "tirar" or "fotos"
    E.tocou, E.segurou = nil, nil
    local id = qualCamera()
    if id then ctx.emit("camera_tecla", { camera = id, acao = acao }) end
end

------------------------------------------------------------------ escolher o lugar
local function noTronco(nome) return nome ~= nil and nome:find("FoliageInstancedStaticMesh", 1, true) ~= nil end

-- 23/12 14h57 (usuário: "vai ficar estranho colocar na árvore estando de costas para a árvore"): ele olha para o tronco
-- (até 3 m) e a câmera fica no lado que está na frente dele, virada para ele. Sem tronco, a estaca segue a mesma regra.
-- Tronco = o traço bate na altura pedida e também a 2,4 m do chão (mato e galho baixo não valem).
local function acharTronco(pawn, P, chao, altura, yaw)
    local function ver(g, h)
        local c, s = math.cos(rad(g)), math.sin(rad(g))
        local q, nome = LG.traco(pawn, { X = P.X + c * 25, Y = P.Y + s * 25, Z = h }, { X = P.X + c * TRONCO_M, Y = P.Y + s * TRONCO_M, Z = h })
        if q and noTronco(nome) then return q, LG.distancia(q, P.X, P.Y) end
    end
    local bate, melhor = {}, nil
    for o = -44, 44, 2 do
        local q, d = ver(yaw + o, chao + altura)
        if q and ver(yaw + o, chao + 240) then
            bate[#bate + 1] = { o = o, d = d }
            local nota = d + math.abs(o) * 4            -- entre dois troncos, o que está mais na mira
            if not melhor or nota < melhor.nota then melhor = { o = o, d = d, nota = nota } end
        end
    end
    if not melhor then return nil end
    -- o meio do tronco: média das direções que batem nele
    local soma, n = 0, 0
    for _, b in ipairs(bate) do if math.abs(b.d - melhor.d) < 30 and math.abs(b.o - melhor.o) < 30 then soma, n = soma + b.o, n + 1 end end
    local g = yaw + soma / n
    local q = ver(g, chao + altura)
    if not q then g = yaw + melhor.o; q = ver(g, chao + altura) end
    return q, g
end

function M.escolher(ctx, ref, altura)
    lugar(ctx.DIR)
    local pc, pawn = LG.jogador()
    if not pc then ctx.emit("camera_lugar", { ref = ref, ok = false, erro = "O jogo não está respondendo." }); return end
    altura = math.max(30, math.min(160, tonumber(altura) or 110))
    local P, yaw = pawn:K2_GetActorLocation(), pc:GetControlRotation().Yaw % 360
    local meu = LG.terreno(pawn, P.X, P.Y, P.Z + 50) or (P.Z - 88)
    local q, g = acharTronco(pawn, P, meu, altura, yaw)
    local x, y, base, apoio
    if q then
        local c, s = math.cos(rad(g)), math.sin(rad(g))
        x, y, apoio = q.X - c * FRENTE, q.Y - s * FRENTE, "arvore"
        base = LG.terreno(pawn, x - c * 25, y - s * 25, P.Z + 200) or meu
    else
        g = yaw
        x, y, apoio = P.X + math.cos(rad(g)) * ESTACA_M, P.Y + math.sin(rad(g)) * ESTACA_M, "estaca"
        base = LG.terreno(pawn, x, y, P.Z + 200)
        if not base or math.abs(base - meu) > 130 then
            ctx.emit("camera_lugar", { ref = ref, ok = false, erro = "Não há chão firme à sua frente para a estaca. Dê uns passos e tente de novo." })
            return
        end
    end
    local vira, z = (g + 180) % 360, base + altura
    -- inclinação: mira a 80 cm do chão, 15 m à frente (em ladeira, a foto não fica só de céu nem só de chão)
    local longe = LG.terreno(pawn, x + math.cos(rad(vira)) * 1500, y + math.sin(rad(vira)) * 1500, z + 1200)
    local pitch = longe and math.deg(math.atan((longe + 80 - z) / 1500)) or 0
    ctx.emit("camera_lugar", { ref = ref, ok = true, x = x, y = y, z = z, yaw = vira, pitch = math.max(-18, math.min(14, pitch)), apoio = apoio, chao = base })
end

------------------------------------------------------------------ a foto
local F = nil               -- o trabalho em andamento
function M.fotografando() return F ~= nil end

local function limpar()
    if F then LG.apagar(F.cam); LG.apagar(F.ctl); LG.apagar(F.isca) end
    F, _G.HS3_CAMFOTO = nil, nil
end
-- 29/12 (usuário: "não faça apenas dos patos e aves, peça registro de todos"): todo bicho a até 60 m da câmera durante a
-- tentativa, de qualquer espécie, com o mais perto que chegou de sair na foto e o que faltou.
local PORQUE = { "fora", "altura", "longe", "tapado", "na_foto" }    -- fora do ângulo < alto/baixo < longe < algo na frente < no quadro
local REG_MAX, REG_M = 16, 6000
local function anotar(id, esp, grau, d, lado)
    F.reg = F.reg or {}
    local v = F.reg[id]
    if not v or grau > v.g or (grau == v.g and d < v.d) then F.reg[id] = { e = esp or (v and v.e), g = grau, d = d, l = lado } end
end
local function registro()
    local l = {}
    for id, v in pairs(F.reg or {}) do
        l[#l + 1] = { id = id, especie = v.e, esperado = F.ids ~= nil and F.ids[id] == true, porque = PORQUE[v.g],
                      dist = math.floor(v.d / 10 + 0.5) / 10, lado = math.floor(v.l + 0.5) }
    end
    local n = #l
    table.sort(l, function(a, b)
        if a.esperado ~= b.esperado then return a.esperado end
        return a.dist < b.dist
    end)
    for i = n, REG_MAX + 1, -1 do l[i] = nil end
    return l, n
end
local function fim(ctx, r)
    r.ref, r.segundos = F.ref, math.floor((os.clock() - F.ini) * 10) / 10
    if F.perto then r.perto_m = math.floor(F.perto / 100 + 0.5) end
    r.vistos, r.em_volta = registro()
    if F.achou then r.achados = 0; for _ in pairs(F.achou) do r.achados = r.achados + 1 end end       -- dos esperados, quantos o jogo criou
    limpar()
    ctx.emit("camera_foto", r)
end

function M.fotografar(ctx, ref, x, y, z, yaw, pitch, espera, quem, cx, cy, cz)
    lugar(ctx.DIR)
    if F then ctx.emit("camera_foto", { ref = ref, ok = false, motivo = "ocupada" }); return end
    local pc, pawn = LG.jogador()
    if not pc or not (x and y and z and yaw) then ctx.emit("camera_foto", { ref = ref, ok = false, motivo = "jogo" }); return end
    local c, s, cp = math.cos(rad(yaw)), math.sin(rad(yaw)), math.cos(rad(pitch or 0))
    F = { ref = ref, x = x + c * LENTE, y = y + s * LENTE, z = z, yaw = yaw, pitch = pitch or 0, teste = quem == "teste", ids = nil,
          espera = math.min(90, espera or 45), ini = os.clock(), fase = 0, t = os.clock(), n = 0, fx = c * cp, fy = s * cp, fz = math.sin(rad(pitch or 0)) }
    if not F.teste then
        F.ids = {}
        for id in (quem or ""):gmatch("%-?%d+") do F.ids[id] = true end
        if not next(F.ids) then F.ids = nil end
    end
    pcall(function() local h = FindFirstOf("EnvironmentManagerComponent").CurrentSolarTime; F.noite = h < 6.5 or h > 19 end)
    -- a foto de teste sai com ele na frente, como na câmera de verdade; colado nela (menos de 1,3 m) ele taparia tudo
    F.mostrar = LG.distancia(pawn:K2_GetActorLocation(), x, y) > 130
    F.longe = not F.teste and LG.distancia(pawn:K2_GetActorLocation(), x, y) > JA_VIVO
    if F.longe and F.ids and cx and cy and cz then
        if not CD then CD = ctx.CD or assert(loadfile(ctx.DIR .. "Scripts\\conduzir.lua"))(); CD.usar(LG) end
        F.guia = { x = cx, y = cy, z = cz, ids = F.ids, dono = "câmera", segura = true, roda = 250, volta = 900 }
    end
    _G.HS3_CAMFOTO = true               -- barraca3d.lua e writeAnimals sabem que há um lugar acordado longe
end

-- os lugares à frente da lente, na distância do comedouro: o primeiro de um lado dele, o segundo do outro, os outros atrás
local function lugarNaFoto(k)
    local d = math.max(GUIA_MIN, math.min(GUIA_MAX, LG.distancia({ X = F.guia.x, Y = F.guia.y }, F.x, F.y))) + math.floor((k - 1) / 2) * 150
    local g = rad(F.yaw + (k % 2 == 1 and 11 or -11))
    return { X = F.x + math.cos(g) * d, Y = F.y + math.sin(g) * d, Z = F.guia.z }
end
local function guiar(ctx)
    local g = F.guia
    if g.h or g.fim or os.clock() < (g.em or 0) then return end
    g.em = os.clock() + 1.5
    -- o bando já está nas mãos do comedouro (puxar.lua): é ele quem o leva para a frente da lente
    if ctx.comedouro and ctx.comedouro.enquadrar and ctx.comedouro.enquadrar(g.x, g.y, lugarNaFoto) then g.fim, g.ate = "comedouro", os.clock() + 15; return end
    local h = CD.escolher(g, function() return true end, {})
    if not h or not h.animais[1].certo then return end                  -- só o bicho que o app viu ali, e quem está com ele no comedouro
    for i = #h.animais, 1, -1 do if LG.distancia({ X = h.animais[i].x, Y = h.animais[i].y }, g.x, g.y) > GUIA_M then table.remove(h.animais, i) end end
    if #h.animais == 0 then return end
    for k, p in ipairs(h.animais) do p.alvo, p.chegou = lugarNaFoto(k), nil end
    h.chegou = nil
    g.h = h
    ctx.log("câmera: " .. #h.animais .. " no comedouro, a " .. math.floor(h.d / 100) .. " m dele")
end
-- a cada quadro (main.lua): anda quem vai para a frente da câmera
local guiaEm = 0
function M.quadro()
    local g = F and F.guia
    if not g or not g.h then return end
    if os.clock() - guiaEm >= 0.2 then
        guiaEm = os.clock()
        local ok, por = pcall(CD.passo, g.h, g)
        if not ok or por then g.h, g.fim = nil, ok and por or "erro"; return end      -- susto: solta na hora, como no comedouro
    end
    CD.quadro(g.h, true, g)
end

local function ligarCaptura(pc)
    local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    local a = LG.criar(pc, "/Script/Engine.SceneCapture2D", { X = F.x, Y = F.y, Z = F.z })
    F.cam = LG.caminho(a)
    local c = a.CaptureComponent2D
    c.bCaptureEveryFrame = false; c.bCaptureOnMovement = false; c.bAlwaysPersistRenderingState = true
    c.FOVAngle = FOV; c.CaptureSource = 2
    c.TextureTarget = K:CreateRenderTarget2D(pc, LARG, ALT, 3, { R = 0, G = 0, B = 0, A = 1 }, false, false)     -- 3 = 8 bits já em sRGB
    a:K2_SetActorLocationAndRotation({ X = F.x, Y = F.y, Z = F.z }, { Pitch = F.pitch, Yaw = F.yaw, Roll = 0 }, false, {}, true)
end
-- ficam fora da foto: os ícones de pista do jogo (AnimalTrackClueComponent: o escudo branco em cima da cama e das pegadas), os
-- efeitos (Niagara), o caçador e a própria câmera
local function esconderSobras(c, pawn)
    if not F.mostrar then pcall(function() c:HideActorComponents(pawn, true) end) end
    for _, r in pairs(criadas) do
        for _, n in ipairs({ "ator", "estaca" }) do
            local a = LG.ator(r[n])
            if a then pcall(function() c:HideActorComponents(a, false) end) end
        end
    end
    for _, classe in ipairs({ "AnimalTrackClueComponent", "NiagaraComponent" }) do
        local l = FindAllOf(classe) or {}
        for i = 1, #l do
            pcall(function()
                if LG.ok(l[i]) then
                    local q = l[i]:K2_GetComponentLocation()
                    if (q.X - F.x) ^ 2 + (q.Y - F.y) ^ 2 < 1.6e8 then c:HideComponent(l[i]) end
                end
            end)
        end
    end
end

-- os bichos no quadro agora: { id, especie, dist, meio (0 = centro da foto) }, do mais bem enquadrado para o pior
local function noQuadro(pawn)
    local r, l = {}, FindAllOf("AnimalCharacter") or {}
    local lim = math.cos(rad(FOV / 2 - 5))
    for i = 1, #l do
        pcall(function()
            local a = l[i]
            if not LG.ok(a) then return end
            local q = a:K2_GetActorLocation()
            local dx, dy, dz = q.X - F.x, q.Y - F.y, q.Z - F.z
            local d = math.sqrt(dx * dx + dy * dy + dz * dz)
            local id = string.format("%d", a.EcoSimCreatureId)
            if F.ids and F.ids[id] then
                F.achou = F.achou or {}; F.achou[id] = true
                if not F.perto or d < F.perto then F.perto = d end
            end
            if d > REG_M or d < 80 then return end
            local meio = (dx * F.fx + dy * F.fy + dz * F.fz) / d
            local esp; pcall(function() esp = a.SpeciesTag.TagName:ToString() end)
            local lado = norm(math.deg(math.atan(dy, dx)) - F.yaw)
            local alto = math.abs(math.deg(math.asin(dz / d)) - F.pitch) > 20
            if meio < lim or alto then
                anotar(id, esp, (alto and math.abs(lado) < FOV / 2 - 5) and 2 or 1, d, lado); return
            end
            if d > (F.noite and ALCANCE_NOITE or ALCANCE) then anotar(id, esp, 3, d, lado); return end
            r[#r + 1] = { id = id, especie = esp, dist = math.floor(d / 10) / 10, meio = meio, q = q, d = d, lado = lado }
        end)
    end
    table.sort(r, function(a, b) return a.meio > b.meio end)
    local v = {}
    for i = 1, math.min(#r, 12) do
        local b = r[i]
        local L = LG.livre(pawn, { X = F.x, Y = F.y, Z = F.z }, { X = b.q.X, Y = b.q.Y, Z = b.q.Z + 20 })
        local ve = (1 - L) * b.dist < 1.5                                                                -- o traço para na pele do bicho
        anotar(b.id, b.especie, ve and 5 or 4, b.d, b.lado)
        b.alto = math.floor((math.deg(math.asin((b.q.Z - F.z) / b.d)) - F.pitch) * 10 + 0.5) / 10       -- onde ele está na foto, em graus
        b.lado = math.floor(b.lado * 10 + 0.5) / 10
        b.q, b.d = nil, nil
        if ve then b.meio = math.floor(b.meio * 1000) / 1000; v[#v + 1] = b end
    end
    return v
end

-- flash de verdade (23/12): um refletor preso na câmera, que só existe durante a foto. Medido no jogo com o caçador a 2 m:
-- 200 mil candelas = claridade certa, 2 milhões = estourado. A luz cai com o quadrado da distância, então a força sobe com ela.
local function ligarFlash(a, c, pawn)
    local d = 9
    if F.bichos and F.bichos[1] then d = F.bichos[1].dist
    elseif F.mostrar then d = LG.distancia(pawn:K2_GetActorLocation(), F.x, F.y) / 100 end
    d = math.max(1.5, math.min(20, d))
    local t = LG.tf({ X = 0, Y = 0, Z = 0 })
    -- bicho longe: o facho mira um pouco acima dele, para não estourar o mato da frente. 29/12 (urso-negro a 9 m, na borda da
    -- foto): mirava sempre no meio e 13 graus para cima, e quem estava de lado recebia um terço da luz. Agora mira no bicho.
    local b = F.bichos and F.bichos[1]
    local sobe = b and b.alto and (b.alto + (d > 5 and 7 or 2)) or (d > 5 and 13 or 0)
    local vira = b and b.lado or 0
    local sp, cp, sy, cy = math.sin(rad(sobe / 2)), math.cos(rad(sobe / 2)), math.sin(rad(vira / 2)), math.cos(rad(vira / 2))
    t.Rotation = { X = sp * sy, Y = -sp * cy, Z = cp * sy, W = cp * cy }
    local l = a:AddComponentByClass(StaticFindObject("/Script/Engine.SpotLightComponent"), false, t, false)
    l:SetMobility(2); l:SetIntensityUnits(1); l:SetAttenuationRadius(7000.0)
    l:SetOuterConeAngle(d > 5 and 38.0 or 55.0); l:SetInnerConeAngle(d > 5 and 6.0 or 18.0)
    F.forca = (d > 5 and 26000.0 or 45000.0) * d * d
    l:SetIntensity(F.forca)
end

local function passo(ctx)
    local pc, pawn = LG.jogador()
    if not pc then error("jogador sumiu") end
    local dt = os.clock() - F.t
    if F.fase == 0 then                                  -- acordar o lugar
        -- 23/12 15h25: colado na câmera, o ponto que acorda o lugar era percebido por ~0,6 s e o bando fugia a 8 m/s.
        -- A 150 m de altura o jogo cria os bichos do mesmo jeito e ninguém se assusta.
        if F.longe then F.isca = LG.acordar(pc, F.x, F.y, F.z + ACIMA) end
        pcall(function() pc:ClientAddTextureStreamingLoc({ X = F.x, Y = F.y, Z = F.z }, 60.0, false) end)
        F.fase, F.t = 1, os.clock()
    elseif F.fase == 1 then                              -- terreno
        if F.longe then
            if dt < 1.5 then return end
            if not LG.terreno(pawn, F.x, F.y, F.z + 200) then
                -- às vezes (1 em ~12) o jogo não carrega o pedaço na primeira: pede de novo uma vez
                if dt > 9 and not F.refez then F.refez = true; LG.apagar(F.isca); F.isca = nil; F.fase = 0
                elseif dt > 20 then fim(ctx, { ok = false, motivo = "terreno" }) end
                return
            end
            F.ctl = LG.chamarBichos(pc, F.isca)
        end
        F.fase, F.t = 2, os.clock()
    elseif F.fase == 2 then
        if dt < 0.6 then return end
        if F.longe then LG.esconder(F.isca) end
        ligarCaptura(pc)
        F.fase, F.t = 3, os.clock()
    else
        local a = LG.ator(F.cam)
        if not a then error("a câmera da foto sumiu") end
        local c = a.CaptureComponent2D
        local cedo = F.longe and dt < 6                  -- grama e textura do lugar ainda chegando
        F.n = F.n + 1
        if F.fase == 3 then
            if not cedo and F.n % 2 == 0 then c:CaptureScene(); F.tiros = (F.tiros or 0) + 1 end      -- a imagem precisa de umas voltas para firmar
            if F.teste then
                if (F.tiros or 0) >= 10 then F.bichos, F.fase = {}, 4 end
                return
            end
            if F.n % 4 ~= 0 then return end
            if F.guia then
                guiar(ctx)
                if not F.montou then                     -- o comedouro também sai na foto (comedouro.lua, uma peça por vez)
                    local okC, r = true, true
                    if ctx.comedouro then okC, r = pcall(ctx.comedouro.paraFoto, ctx, F.guia.x, F.guia.y) end
                    F.montou = not okC or r or dt > GUIA_S
                end
            end
            local v = noQuadro(pawn)
            local d, meio = nil, nil                     -- o mais perto dos que interessam, já no quadro
            for _, b in ipairs(v) do if (not F.ids or F.ids[b.id]) and (not d or b.dist < d) then d, meio = b.dist, b.meio end end
            local vindo = F.guia and (F.guia.h and not F.guia.h.chegou or os.clock() < (F.guia.ate or 0)) and dt < GUIA_S       -- ainda andando até a comida: espera ele chegar
            if d and (F.tiros or 0) >= 8 and not (vindo and meio < 0.98) and (not F.guia or F.montou) then
                F.visto = F.visto or os.clock()
                F.menor = math.min(F.menor or d, d)
                local ha = os.clock() - F.visto
                if d <= BOM then                         -- perto: até 6 s por um enquadramento melhor
                    F.bom = F.bom or os.clock()
                    if v[1].meio > 0.97 or os.clock() - F.bom > 6 then F.bichos, F.fase = v, 4 end
                elseif ha > ESPERA_PERTO or d > F.menor + 3 or (meio < 0.9 and F.meio and meio < F.meio) then
                    F.bichos, F.fase = v, 4              -- parou longe, começou a ir embora ou está saindo pelo lado
                end
                F.meio = meio
            end
            if F.fase == 3 and dt > F.espera then fim(ctx, { ok = false, motivo = "quadro" }) end
        elseif F.fase == 4 then
            esconderSobras(c, pawn)                      -- a cada quadro: um ícone pode ter nascido agora
            c:CaptureScene()
            F.fim = (F.fim or 0) + 1
            if F.fim < 3 then return end
            local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
            if not F.teste then local v = noQuadro(pawn); if #v > 0 then F.bichos = v end end
            K:ExportRenderTarget(a, c.TextureTarget, ctx.DIR .. "cameras", F.ref .. ".png")
            pcall(function() F.hora = FindFirstOf("EnvironmentManagerComponent").CurrentSolarTime end)
            if F.hora and F.hora > 8 and F.hora < 17 then
                fim(ctx, { ok = true, arquivo = F.ref .. ".png", bichos = F.bichos, hora = F.hora, teste = F.teste }); return
            end
            ligarFlash(a, c, pawn)
            F.fase, F.fim = 5, 0
        else                                             -- a mesma cena com o flash; o app escolhe pela claridade da primeira
            c:CaptureScene()
            F.fim = F.fim + 1
            if F.fim < 6 then return end
            local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
            K:ExportRenderTarget(a, c.TextureTarget, ctx.DIR .. "cameras", F.ref .. (F.fase == 5 and "_flash.png" or "_fraco.png"))
            if F.fase == 5 then
                -- cor pura, sem luz nenhuma: um fio de detalhe no fundo escuro. 23/12 17h45 (foto de teste pelo app): tirada
                -- 0,4 s depois da foto com flash, quem se mexia saía com um vulto ao lado; agora é no mesmo instante.
                c.CaptureSource = 7; c:CaptureScene()
                K:ExportRenderTarget(a, c.TextureTarget, ctx.DIR .. "cameras", F.ref .. "_ir.png")
                c.CaptureSource = 2
                -- a mesma foto com 1/14 da força: o app usa ela onde a primeira estourou (galho ou mato perto da lente)
                a:GetComponentByClass(StaticFindObject("/Script/Engine.SpotLightComponent")):SetIntensity(F.forca / 14)
                F.fase, F.fim = 6, 2; return
            end
            fim(ctx, { ok = true, arquivo = F.ref .. ".png", flash = F.ref .. "_flash.png", bichos = F.bichos, hora = F.hora, teste = F.teste })
        end
    end
end
-- a cada 100 ms; não faz nada sem foto em andamento
function M.passoFoto(ctx)
    if not F then return end
    local ok, e = pcall(passo, ctx)
    if not ok then
        ctx.log("foto da câmera: " .. tostring(e))
        if F then fim(ctx, { ok = false, motivo = "erro" }) end
    elseif F and os.clock() - F.ini > 140 then fim(ctx, { ok = false, motivo = "demorou" })
    end
end
function M.cancelar(ctx) if F then fim(ctx, { ok = false, motivo = "calmo" }) end end

return M
