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

-- chão no ponto: traço de 4 m acima da altura de referência (a do caçador ao montar) para baixo,
-- para não pousar a barraca em cima de uma copa de árvore
local function alturaChao(x, y, zRef)
    local z = nil
    pcall(function()
        local pc = FindFirstOf("HS3PlayerController")
        local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local hit = {}
        local achou = KSL:LineTraceSingle(pc.Pawn, { X = x, Y = y, Z = zRef + 400 }, { X = x, Y = y, Z = zRef - 5000 }, 0, false, {}, 0, hit, true,
            { R = 0, G = 0, B = 0, A = 0 }, { R = 0, G = 0, B = 0, A = 0 }, 0)
        if achou and hit.Location then z = hit.Location.Z end
    end)
    return z
end

-- 07/12 12h30 (usuário: "coloco a barraca, ela fica no chão; quando teleporto pra ela depois de um tempo, tá flutuando"):
-- a cada reserva carregada a barraca é criada de novo e o chão era medido de novo, com você longe. Longe, o terreno
-- ainda não carregou e a medida sai errada (no registro: 411756 -19448 ao montar, -19212 depois = 2,4 m no ar).
-- Agora o chão medido com você perto (até 300 m) fica guardado em barraca3d_chao.txt e vale para sempre; sem medida
-- de perto a barraca é criada provisória e, quando você chega a 300 m dela, o mod mede de novo e a assenta no chão.
local PERTO = 30000
local chaoSalvo = nil       -- id -> altura do chão medida de perto
local function lerChao(DIR)
    if chaoSalvo then return chaoSalvo end
    chaoSalvo = {}
    local f = io.open(DIR .. "barraca3d_chao.txt", "rb")
    if f then
        for linha in f:lines() do
            local id, z = linha:match("^([^\t]+)\t([%-%d%.]+)")
            if id then chaoSalvo[id] = tonumber(z) end
        end
        f:close()
    end
    return chaoSalvo
end
local function gravarChao(DIR)
    local f = io.open(DIR .. "barraca3d_chao.txt", "wb")
    if not f then return end
    for id, z in pairs(chaoSalvo or {}) do f:write(string.format("%s\t%.1f\n", id, z)) end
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
local function medir(b) return alturaChao(b.x, b.y, b.z) or alturaChao(b.x, b.y, b.z + 2600) end   -- 2ª: morro acima

-- giro fixo por barraca (o mesmo a cada vez que ela é criada), para não ficarem todas alinhadas
local function giro(id)
    local h = 0
    for i = 1, #id do h = (h * 31 + id:byte(i)) % 360 end
    return h
end

local function pintar(comp, DIR)
    pcall(function()
        local pc = FindFirstOf("HS3PlayerController")
        local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
        local lona = krl:ImportFileAsTexture2D(pc, DIR .. "icones\\barraca_lona_verde.png")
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

local function criar(id, b, ctx, z)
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
    criadas[id] = a:GetFullName():match("^%S+%s+(.+)$")
    ctx.log(string.format("barraca 3D %s criada em %.0f %.0f %.0f", id, b.x, b.y, z))
end

local function apagar(id, ctx)
    local a = atorDe(id)
    if a then pcall(function() a:K2_DestroyActor() end) end
    criadas[id] = nil
    ctx.log("barraca 3D " .. id .. " desmontada")
end

local lojaVista = 0
local function tirarDaLoja()
    local item = nil
    pcall(function() item = StaticFindObject(LOJA) end)
    if ok(item) then pcall(function() if not item.bIsDisabled then item.bIsDisabled = true end end) end
end

local nivelVisto = nil
function M.sincronizar(ctx)
    if not ligado(ctx.DIR) then return end
    if ctx.nivel ~= nivelVisto then criadas, falhas, provisorias, nivelVisto = {}, {}, {}, ctx.nivel end   -- reserva nova: tudo de novo
    local l = lista(ctx.DIR, ctx.nivel)
    for id in pairs(criadas) do
        if not l[id] then apagar(id, ctx) end
    end
    if ctx.so_apagar then return end           -- 07/12: no período calmo só apaga (criar espera o calmo acabar)
    -- no máximo uma barraca criada a cada 2 s (07/12: antes 1 por segundo; 6 seguidas no fim do calmo antes da queda)
    for id, b in pairs(l) do
        if os.time() - (_G.HS3_B3D_CRIOU or 0) < 2 then break end
        if not atorDe(id) and (falhas[id] or 0) < 3 then
            _G.HS3_B3D_CRIOU = os.time()
            _G.HS3_MAPA_MEXEU = os.time()
            local salvo, pj = lerChao(ctx.DIR), posJogador()
            local z = salvo[id]
            if not z and perto(b, pj) then
                z = medir(b)
                if z then salvo[id] = z; gravarChao(ctx.DIR) end
            end
            if not z then z = medir(b) or b.z end      -- longe: provisória
            local okC, eC = pcall(criar, id, b, ctx, z)
            -- 07/12 23h38 (usuário: "as que estiverem suspensas ou enterradas, ajuste ao terreno"): toda barraca é
            -- medida de novo uma vez por sessão quando você chega a 300 m dela (até a de altura guardada: se ela foi
            -- medida errada, fica certa e a medida nova é guardada)
            if okC then provisorias[id] = z end
            if not okC then
                falhas[id] = (falhas[id] or 0) + 1
                ctx.log("barraca 3D " .. id .. ": " .. tostring(eC))
            end
            break
        end
    end
    -- barraca provisória com você a até 300 m: mede o chão (sem a colisão dela, para o traço não bater no teto) e assenta
    local pj = nil
    for id, zAntes in pairs(provisorias) do
        local b, a = l[id], atorDe(id)
        if not b or not a then provisorias[id] = nil; break end
        pj = pj or posJogador()
        if perto(b, pj) then
            provisorias[id] = nil
            local comp = a.StaticMeshComponent
            pcall(function() comp:SetCollisionEnabled(0) end)
            local z = medir(b)
            pcall(function() comp:SetCollisionEnabled(3) end)
            if z then
                lerChao(ctx.DIR)[id] = z
                gravarChao(ctx.DIR)
                if math.abs(z - zAntes) > 5 then
                    pcall(function() a:K2_SetActorLocation({ X = b.x, Y = b.y, Z = z }, false, {}, true) end)
                    ctx.log(string.format("barraca 3D %s assentada no chão: %.0f (estava em %.0f)", id, z, zAntes))
                end
            end
            break
        end
    end
    if os.time() - lojaVista >= 2 then
        lojaVista = os.time()
        pcall(tirarDaLoja)
    end
end

return M
