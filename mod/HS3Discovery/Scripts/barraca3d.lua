-- Barraca 3D (plano B, 01/12 21:14): as barracas montadas pelo botão do app aparecem no jogo como a barraca do
-- acampamento (SM_CanvasWallTent_a), com metade do tamanho e lona verde. Liga/desliga pelo app (barraca3d.txt = "1").
--  * a lista vem de barracas_jogo.txt (a mesma que põe as barracas no mapa com a viagem rápida);
--  * o mod cria um StaticMeshActor por barraca (com colisão) e apaga quando ela sai da lista (Desmontar no app);
--  * o jogo não guarda esses objetos: a cada reserva carregada o mod cria de novo;
--  * a tela de camuflagem ("Esconderijos portáteis") sai da loja do jogo (bIsDisabled).
-- Lições de 01/12: a lona não tem parâmetro de cor (a cor é a textura "BC" do material 0); NUNCA escrever em
-- propriedade "soft" (PreviewMesh fechou o jogo); criar objetos só com a reserva já carregada (main.lua espera o calmo).
local M = {}

local TENDA = "/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_a.SM_CanvasWallTent_a"
local LOJA = "/HS3Weapons/Gear/Blinds/CamouflageWall_a/Data/DA_DeployableBlind_Store.DA_DeployableBlind_Store"
local ESCALA = 0.5

local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end

local function ligado(DIR)
    local f = io.open(DIR .. "barraca3d.txt", "rb")
    if not f then return false end
    local s = f:read("*a") or ""; f:close()
    return s:sub(1, 1) == "1"
end

-- barracas do app nesta reserva: { id = {x, y, z} }
local function lista(DIR, nivel)
    local l = {}
    local f = io.open(DIR .. "barracas_jogo.txt", "rb")
    if not f then return l end
    local cab = f:read("*l") or ""
    local nv = cab:match("^#versao%s+%S+%s+(%S+)")
    if nv ~= nivel then f:close(); return l end
    for linha in f:lines() do
        local id, x, y, z = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)")
        if id then l[id] = { x = tonumber(x), y = tonumber(y), z = tonumber(z) } end
    end
    f:close()
    return l
end

-- 07/12 12h30 (usuário: "coloco a barraca, ela fica no chão; quando teleporto pra ela depois de um tempo, tá flutuando"):
-- a cada reserva carregada a barraca é criada de novo e o chão era medido de novo, com você longe. Longe, o terreno
-- ainda não carregou e a medida sai errada (no registro: 411756 -19448 ao montar, -19212 depois = 2,4 m no ar).
-- Agora o chão medido com você perto (até 300 m) fica guardado em barraca3d_chao.txt e vale para sempre; sem medida
-- de perto a barraca é criada provisória e, quando você chega a 300 m dela, o mod mede de novo e a assenta no chão.
-- 23/12 (usuário: "as barracas às vezes saem da posição, afundam ou flutuam"). Medidas as 12 do Colorado com o terreno
-- carregado: 10 no chão exato e 2 fora (+82 cm e -58 cm), as duas sem altura guardada; e, em ladeira, um canto no ar e o
-- outro enterrado (mais de 1 m), porque a tenda ficava sempre reta. Agora:
--  * barraca sem medida boa é medida de LONGE: o mod carrega o terreno só naquele lugar (lugar.lua), uma por vez;
--  * a medida é o terreno no centro e nos quatro cantos, e a tenda inclina junto com ele (até 14 graus);
--  * o arquivo guarda "id z inclinação lado" e a medida vale para sempre. Linha antiga (só id e z) é medida de novo uma vez.
local PERTO = 30000
local MEIO_X, MEIO_Y, INCLINA_MAX = 255, 325, 14
local chaoSalvo = nil       -- id -> { z, pitch, roll, bom }
local function lerChao(DIR)
    if chaoSalvo then return chaoSalvo end
    chaoSalvo = {}
    local f = io.open(DIR .. "barraca3d_chao.txt", "rb")
    if f then
        for linha in f:lines() do
            local id, z, p, r = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)")
            if id then chaoSalvo[id] = { z = tonumber(z), pitch = tonumber(p), roll = tonumber(r), bom = true }
            else
                id, z = linha:match("^([^\t]+)\t([%-%d%.]+)")
                if id then chaoSalvo[id] = { z = tonumber(z), pitch = 0, roll = 0, bom = false } end
            end
        end
        f:close()
    end
    return chaoSalvo
end
local function gravarChao(DIR)
    local f = io.open(DIR .. "barraca3d_chao.txt", "wb")
    if not f then return end
    for id, c in pairs(chaoSalvo or {}) do
        if c.bom then f:write(string.format("%s\t%.1f\t%.2f\t%.2f\n", id, c.z, c.pitch, c.roll)) else f:write(string.format("%s\t%.1f\n", id, c.z)) end
    end
    f:close()
end
local function posJogador()
    local p = nil
    pcall(function()
        local l = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation()
        p = { x = l.X, y = l.Y }
    end)
    return p
end
local function perto(b, p) return p ~= nil and (b.x - p.x) ^ 2 + (b.y - p.y) ^ 2 <= PERTO * PERTO end
-- giro fixo por barraca (o mesmo a cada vez que ela é criada), para não ficarem todas alinhadas
local function giro(id)
    local h = 0
    for i = 1, #id do h = (h * 31 + id:byte(i)) % 360 end
    return h
end

-- terreno no centro e nos cantos da tenda -> altura e inclinação. nil = terreno ainda não carregado
local LG = nil
local function medir(id, b)
    local _, pawn = LG.jogador()
    if not pawn then return nil end
    local topo = b.z + 3000
    local zc = LG.terreno(pawn, b.x, b.y, topo)
    if not zc then return nil end
    local r, h = math.rad(giro(id)), {}
    for i, k in ipairs({ { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } }) do
        local dx, dy = MEIO_X * k[1], MEIO_Y * k[2]
        h[i] = LG.terreno(pawn, b.x + dx * math.cos(r) - dy * math.sin(r), b.y + dx * math.sin(r) + dy * math.cos(r), topo) or zc
        if math.abs(h[i] - zc) > 400 then h[i] = zc end          -- barranco ou buraco: não entra na conta
    end
    local lim = math.tan(math.rad(INCLINA_MAX))
    local sx = math.max(-lim, math.min(lim, (h[1] + h[2] - h[3] - h[4]) / (4 * MEIO_X)))        -- sobe para a frente
    local sy = math.max(-lim, math.min(lim, (h[1] - h[2] + h[3] - h[4]) / (4 * MEIO_Y)))        -- sobe para a direita
    local z, sobra = (zc * 2 + h[1] + h[2] + h[3] + h[4]) / 6, 0
    for i, k in ipairs({ { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } }) do
        sobra = math.max(sobra, z + sx * MEIO_X * k[1] + sy * MEIO_Y * k[2] - h[i])             -- canto que ainda ficaria no ar
    end
    if sobra > 15 then z = z - (sobra - 15) end
    return { z = z, pitch = math.deg(math.atan(sx)), roll = -math.deg(math.atan(sy)), bom = true }
end

-- 23/12 (medido no jogo): abrir a imagem da lona leva ~10 ms e era feito de novo a cada barraca (12 imagens iguais na
-- memória). Agora abre uma vez por reserva e as outras barracas usam a mesma; fica guardado só o nome dela (texto).
local lonaNome = nil
local function pintar(comp, DIR)
    pcall(function()
        local lona = nil
        if lonaNome then pcall(function() lona = StaticFindObject(lonaNome) end) end
        if not ok(lona) then
            local pc = FindFirstOf("HS3PlayerController")
            local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
            lona = krl:ImportFileAsTexture2D(pc, DIR .. "icones\\barraca_lona_verde.png")
            lonaNome = ok(lona) and lona:GetFullName():match("^%S+%s+(.+)$") or nil
        end
        if ok(lona) then
            local mid = comp:CreateDynamicMaterialInstance(0, nil, FName("None"))
            mid:SetTextureParameterValue(FName("BC"), lona)
            mid:SetScalarParameterValue(FName("Detail Base Color Amount"), 0.05)
        end
    end)
end

local criadas = {}          -- id -> caminho do ator (texto; nada de UObject guardado entre passos)
local provisorias = {}      -- id -> altura usada sem medida de perto (acerta quando você chegar a 300 m)
local falhas = {}           -- id -> vezes que falhou (desiste depois de 3)

local function atorDe(id)
    local c = criadas[id]
    if not c then return nil end
    local a = nil
    pcall(function() a = StaticFindObject(c) end)
    return ok(a) and a or nil
end

local function criar(id, b, ctx, c)
    local z = c.z
    local tenda = nil
    pcall(function() tenda = StaticFindObject(TENDA) end)
    if not ok(tenda) then pcall(function() tenda = LoadAsset(TENDA) end) end
    if not ok(tenda) then pcall(function() tenda = StaticFindObject(TENDA) end) end
    if not ok(tenda) then error("malha da barraca não carregou") end
    local g = math.rad(giro(id)) / 2
    local tf = { Rotation = { X = 0, Y = 0, Z = math.sin(g), W = math.cos(g) },
                 Translation = { X = b.x, Y = b.y, Z = z }, Scale3D = { X = ESCALA, Y = ESCALA, Z = ESCALA } }
    local GS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local cls = StaticFindObject("/Script/Engine.StaticMeshActor")
    local pc = FindFirstOf("HS3PlayerController")
    local a = nil
    -- UE5: (contexto, classe, transform, colisão, dono, escala); 1 = sempre criar
    local okB = pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, tf, 1, nil, 0) end)
    if not okB or not ok(a) then pcall(function() a = GS:BeginDeferredActorSpawnFromClass(pc, cls, tf, 1, nil) end) end
    if not ok(a) then error("não criou o objeto") end
    local comp = a.StaticMeshComponent
    pcall(function() comp:SetMobility(2) end)               -- móvel: deixa trocar a malha e o material
    comp:SetStaticMesh(tenda)
    local okF = pcall(function() GS:FinishSpawningActor(a, tf, 0) end)
    if not okF then pcall(function() GS:FinishSpawningActor(a, tf) end) end
    pcall(function() a:K2_SetActorTransform(tf, false, {}, false) end)
    pcall(function() comp:SetCollisionEnabled(3) end)        -- colisão e consulta (você não atravessa)
    pintar(comp, ctx.DIR)
    pcall(function() a:K2_SetActorRotation({ Pitch = c.pitch, Yaw = giro(id), Roll = c.roll }, true) end)
    criadas[id] = a:GetFullName():match("^%S+%s+(.+)$")
    ctx.log(string.format("barraca 3D %s criada em %.0f %.0f %.0f", id, b.x, b.y, z))
end

local function apagar(id, ctx)
    local a = atorDe(id)
    if a then pcall(function() a:K2_DestroyActor() end) end
    criadas[id] = nil
    ctx.log("barraca 3D " .. id .. " desmontada")
end

-- 23/12 (medido no jogo, Colorado): procurar um objeto que NÃO está carregado custa ~13 ms (o UE4SS olha o jogo
-- inteiro), e o item da loja só carrega quando a loja abre. Procurado a cada 2 s, eram 13 ms de travada a cada 2 s,
-- 60% de tudo o que o mod gastava. Agora: achou = confere de novo em 2 s (barato); não achou = só daqui a 20 s.
local lojaVista, lojaEspera = 0, 2
local function tirarDaLoja()
    local item = nil
    pcall(function() item = StaticFindObject(LOJA) end)
    if ok(item) then pcall(function() if not item.bIsDisabled then item.bIsDisabled = true end end) end
    lojaEspera = ok(item) and 2 or 20
end

-- uma barraca por vez: com o caçador a até 300 m mede direto; longe, carrega o terreno só naquele lugar (~3 s)
local medindo = nil         -- { id, nome (ator que carrega o terreno), t0 }
local desistiu = {}         -- id -> medida que não saiu nesta sessão
local function assentar(id, b, ctx)
    local a = atorDe(id)
    if not a then return true end
    local comp = a.StaticMeshComponent
    pcall(function() comp:SetCollisionEnabled(0) end)        -- senão o traço bate na própria tenda
    local okM, c = pcall(medir, id, b)
    pcall(function() comp:SetCollisionEnabled(3) end)
    if not okM or not c then return false end
    local antes = provisorias[id]
    provisorias[id] = nil
    lerChao(ctx.DIR)[id] = c
    gravarChao(ctx.DIR)
    a:K2_SetActorLocationAndRotation({ X = b.x, Y = b.y, Z = c.z }, { Pitch = c.pitch, Yaw = giro(id), Roll = c.roll }, false, {}, true)
    ctx.log(string.format("barraca 3D %s assentada no chão: %.0f (estava em %.0f), inclinação %.0f e %.0f graus", id, c.z, antes or c.z, c.pitch, c.roll))
    return true
end
local function soltarMedida() if medindo and medindo.nome then LG.apagar(medindo.nome) end; medindo = nil end
local function passoMedida(l, ctx)
    if medindo then
        local b = l[medindo.id]
        if not b or not atorDe(medindo.id) then soltarMedida(); return end
        local dt = os.clock() - medindo.t0
        if dt < 2.5 then return end
        if assentar(medindo.id, b, ctx) then soltarMedida()
        elseif dt > 20 then
            desistiu[medindo.id] = true
            ctx.log("barraca 3D " .. medindo.id .. ": terreno não carregou para medir")
            soltarMedida()
        end
        return
    end
    if _G.HS3_CAMFOTO then return end                       -- uma câmera está fotografando: espera
    local pc = LG.jogador()
    if not pc then return end
    for id in pairs(provisorias) do
        local b = l[id]
        if not b or not atorDe(id) then provisorias[id] = nil
        elseif not desistiu[id] then
            medindo = { id = id, t0 = os.clock() }
            if not perto(b, posJogador()) then medindo.nome = LG.acordar(pc, b.x, b.y, b.z) end
            return
        end
    end
end

local nivelVisto = nil
function M.sincronizar(ctx)
    if not ligado(ctx.DIR) then return end
    if not LG then LG = assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if ctx.nivel ~= nivelVisto then       -- reserva nova: tudo de novo
        criadas, falhas, provisorias, desistiu, medindo, nivelVisto = {}, {}, {}, {}, nil, ctx.nivel
        lonaNome = nil
    end
    local l = lista(ctx.DIR, ctx.nivel)
    for id in pairs(criadas) do
        if not l[id] then
            apagar(id, ctx)
            if lerChao(ctx.DIR)[id] then chaoSalvo[id] = nil; gravarChao(ctx.DIR) end
        end
    end
    if ctx.so_apagar then soltarMedida(); return end       -- 07/12: no período calmo só apaga (criar espera o calmo acabar)
    -- no máximo uma barraca criada a cada 2 s (07/12: antes 1 por segundo; 6 seguidas no fim do calmo antes da queda)
    local criou = false
    for id, b in pairs(l) do
        if os.time() - (_G.HS3_B3D_CRIOU or 0) < 2 then criou = true; break end
        if not atorDe(id) and (falhas[id] or 0) < 3 then
            criou = true
            _G.HS3_B3D_CRIOU = os.time()
            _G.HS3_MAPA_MEXEU = os.time()
            local c = lerChao(ctx.DIR)[id] or { z = b.z - 90, pitch = 0, roll = 0, bom = false }      -- sem medida: a altura do pé do caçador
            local okC, eC = pcall(criar, id, b, ctx, c)
            if okC then
                if not c.bom then provisorias[id] = c.z end
            else
                falhas[id] = (falhas[id] or 0) + 1
                ctx.log("barraca 3D " .. id .. ": " .. tostring(eC))
            end
            break
        end
    end
    if not criou then
        local okM, eM = pcall(passoMedida, l, ctx)
        if not okM then ctx.log("barraca 3D, medida: " .. tostring(eM)); pcall(soltarMedida); for id in pairs(provisorias) do desistiu[id] = true end end
    end
    if os.time() - lojaVista >= lojaEspera then
        lojaVista = os.time()
        pcall(tirarDaLoja)
    end
end

return M
