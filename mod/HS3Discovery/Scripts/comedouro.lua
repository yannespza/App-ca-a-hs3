-- Comedouro (29/12, dono: "vamos começar com 1 apenas, o tambor de grãos... para atrair uapiti e veados").
-- AINDA NÃO TESTADO NO JOGO. Só roda com comedouro.txt = "1" (chave em Ajustes, desligada de fábrica).
--  * comedouros_jogo.txt (o app escreve): "#versao <v> <reserva>" e, por TAB: id, x, y, z, giro, milho (1 = tem, 0 = acabou);
--  * monta o tambor com malhas do próprio jogo, sem colisão; o jogo não guarda nada disso no save;
--  * regras do dono (17h06): a qualquer hora, "como se fosse o chamador"; chama a cada 30 s; só para enquanto houver
--    animal a menos de 10 m; alcance 300 m. Sem milho não chama e os grãos somem.
--  * a chamada é AttractAnimalToLocation, a função do jogo com os mesmos parâmetros do chamador e da isca de cheiro
--    (EcoSimUtilsFunctionLibrary). O objeto é enfeite: quem atrai é a chamada.
local M = {}

local PROPS = "/HS3Core/Props/"
local MESA = 130                 -- altura do estrado (cm)
local PERTO = 25000              -- monta só com você a até 250 m: de longe o chão medido sai errado (lição da barraca 3D)
local INCLINA_MAX = 60           -- diferença de altura entre os pés (cm)
local TAGS = { "Animals.Types.Elk", "Animals.Types.Deer" }
local RAIO_M, DURACAO_S, CHANCE, INTERVALO_S = 300.0, 30.0, 1.0, 30        -- o chamador do jogo usa 500 m, 30 s e 1,0
local COMENDO = 1000             -- animal a menos de 10 m: não chama
local ALCANCE_CHAMA = 80000      -- só chama com você a até 800 m: além disso o jogo não cria o bicho, e não dá para saber quem chegou
-- de onde vêm "os dois sexos, qualquer idade e pontuação": a isca de cheiro do uapiti e, se ela não der, o chamador de veado
local ISCAS = { "/HS3Weapons/Gear/UrineSpray/Elk/Data/B_UrineSprayInstance_Elk.Default__B_UrineSprayInstance_Elk_C",
    "/HS3Weapons/Gear/Callers/Caller_Deer/Data/B_CallerInstance_Deer.Default__B_CallerInstance_Deer_C" }

-- medida = tamanho final em cm (lado que falta acompanha os outros); x, y = lugar no comedouro; chao = apoia no terreno
local PECAS = {
    { nome = "estrado", malha = "Pallet_a/SM_Pallet_a", medida = { x = 120, y = 102 }, x = 0, y = 0, base = MESA },
    { nome = "tambor", malha = "Barrel/SM_Barrel_a", medida = { z = 88 }, x = 0, y = 0, sobre = "estrado", giro = 126 },
    { nome = "saco1", malha = "BarnPropsSmall_b/SM_Wheat_Bag_1", medida = { maior = 74 }, x = 112, y = -52, chao = true, giro = 26 },
    { nome = "saco2", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 74 }, x = 122, y = 14, chao = true, giro = 6 },
    { nome = "saco3", malha = "BarnPropsSmall_b/SM_Wheat_Bag_1", medida = { maior = 68 }, x = 115, y = -33, sobre = "saco1", giro = 52 },
    { nome = "balde", malha = "Buckets_a/SM_Bucket_a", medida = { z = 26 }, x = -93, y = -60, chao = true },
    -- 29/12 (dono: "achei que fosse ficar com uns grãos embaixo dele"): o jogo não tem peça de grão. O monte é a esfera
    -- do motor, achatada e meio enterrada; os soltos são as pedrinhas do chão. Os dois com a textura comedouro_milho.jpg
    { nome = "monte", pasta = "/Engine/", malha = "BasicShapes/Sphere", medida = { x = 30, y = 132, z = 132 }, x = 0, y = 0, chao = true, pitch = 90, centro = true, milho = true },
    { nome = "soltos1", pasta = "/HS3Core/GrassTypes/", malha = "Pebbles/SM_Pebbles_a", medida = { maior = 170 }, x = 0, y = 0, chao = true, milho = true },
    { nome = "soltos2", pasta = "/HS3Core/GrassTypes/", malha = "Pebbles/SM_Pebbles_b", medida = { maior = 200 }, x = 6, y = -8, chao = true, giro = 100, milho = true },
}
for i, k in ipairs({ { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } }) do
    table.insert(PECAS, i, { nome = "mourao" .. i, malha = "Barn/SM_Barn_FencePost_a", x = 62 * k[1], y = 54 * k[2], chao = true, pe = { 46 * k[1], 38 * k[2] } })
end
M.PECAS = PECAS

local LG = nil
local function ok(o) return LG.ok(o) end

-- vetor local -> mundo com a rotação do Unreal (graus)
local function gira(v, pitch, yaw, roll)
    local sp, cp = math.sin(math.rad(pitch)), math.cos(math.rad(pitch))
    local sy, cy = math.sin(math.rad(yaw)), math.cos(math.rad(yaw))
    local sr, cr = math.sin(math.rad(roll)), math.cos(math.rad(roll))
    return v[1] * cp * cy + v[2] * (sr * sp * cy - cr * sy) - v[3] * (cr * sp * cy + sr * sy),
        v[1] * cp * sy + v[2] * (sr * sp * sy + cr * cy) + v[3] * (cy * sr - cr * sp * sy),
        v[1] * sp - v[2] * sr * cp + v[3] * cr * cp
end
M.gira = gira

local function primeiraLinha(caminho)
    local f = io.open(caminho, "rb")
    if not f then return "" end
    local s = f:read("*l") or ""; f:close()
    return s
end

local function lista(DIR, nivel)
    local l = {}
    local f = io.open(DIR .. "comedouros_jogo.txt", "rb")
    if not f then return l end
    if (f:read("*l") or ""):match("^#versao%s+%S+%s+(%S+)") ~= nivel then f:close(); return l end
    for linha in f:lines() do
        local id, x, y, z, g, c = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([01])")
        if id then l[id] = { x = tonumber(x), y = tonumber(y), z = tonumber(z), giro = tonumber(g), cheio = c == "1" } end
    end
    f:close()
    return l
end

local montados = {}         -- id -> { chao = {altura por peça}, atores = {nome do ator por peça}, topo = {} }
local falhou = {}           -- id -> motivo (não tenta de novo nesta entrada)
local nivelVisto = nil

local function lugar(b, x, y)
    local r = math.rad(b.giro)
    return b.x + x * math.cos(r) - y * math.sin(r), b.y + x * math.sin(r) + y * math.cos(r)
end

-- mede o chão embaixo de cada peça; nil = terreno não carregou; false = lugar torto demais
local function medir(pawn, b)
    local c, menor, maior = {}, nil, nil
    for _, p in ipairs(PECAS) do
        local x, y = lugar(b, p.x, p.y)
        local z = LG.terreno(pawn, x, y, b.z + 1500)
        if not z then return nil end
        c[p.nome] = z
        if p.pe then menor, maior = math.min(menor or z, z), math.max(maior or z, z) end
    end
    if maior - menor > INCLINA_MAX then return false end
    c.mesa = maior + MESA
    return c
end

-- pinta de milho com o material da lona da barraca, que aceita imagem nossa (parâmetro "BC", provado na barraca 3D)
local LONA = "/HS3Core/Structures/CanvasWallTent/MI_CanvasWallTent_01.MI_CanvasWallTent_01"
local milhoNome = nil
local function pintar(comp, pc, DIR)
    local img = LG.ator(milhoNome)
    if not img then
        img = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"):ImportFileAsTexture2D(pc, DIR .. "icones\\comedouro_milho.jpg")
        milhoNome = ok(img) and LG.caminho(img) or nil
    end
    local lona = LG.malha(LONA)
    if not ok(img) or not lona then error("textura do milho não abriu") end
    local mid = comp:CreateDynamicMaterialInstance(0, lona, FName("None"))
    mid:SetTextureParameterValue(FName("BC"), img)
    mid:SetScalarParameterValue(FName("Detail Base Color Amount"), 0.0)
end

local function por(pc, b, p, c, topo, DIR)
    local malha = LG.malha((p.pasta or PROPS) .. p.malha .. "." .. p.malha:match("[^/]+$"))
    if not malha then error("malha " .. p.malha .. " não carregou") end
    local cx = malha:GetBoundingBox()
    local mn, mx = { cx.Min.X, cx.Min.Y, cx.Min.Z }, { cx.Max.X, cx.Max.Y, cx.Max.Z }
    local t = { mx[1] - mn[1], mx[2] - mn[2], mx[3] - mn[3] }
    if t[1] < 0.1 or t[2] < 0.1 or t[3] < 0.1 then error("malha " .. p.malha .. " sem tamanho") end
    local pitch, roll, giro, ex, ey, ez = p.pitch or 0, 0, b.giro + (p.giro or 0), nil, nil, nil
    local z = p.base and c.mesa or (p.sobre and topo[p.sobre]) or c[p.nome]
    if p.pe then                                    -- mourão: do chão (28 cm enterrado) até embaixo do estrado, inclinado
        local dx, dy, dz = p.pe[1] - p.x, p.pe[2] - p.y, c.mesa - (z - 28)
        local n = math.sqrt(dx * dx + dy * dy + dz * dz)
        pitch, roll, z = -math.deg(math.atan(dx / dz)), math.deg(math.asin(dy / n)), z - 28
        ex, ey, ez = 11.5 / t[1], 11.5 / t[2], n / t[3]
    else
        local m = p.medida
        local e = m.z and m.z / t[3] or m.maior and m.maior / math.max(t[1], t[2]) or ((m.x / t[1] + m.y / t[2]) / 2)
        ex, ey, ez = m.x and m.x / t[1] or e, m.y and m.y / t[2] or e, m.z and m.z / t[3] or e
    end
    -- o meio da base da malha cai no lugar da peça, esteja onde estiver o pino do modelo
    local ox, oy, oz = gira({ (mn[1] + mx[1]) / 2 * ex, (mn[2] + mx[2]) / 2 * ey, (p.centro and (mn[3] + mx[3]) / 2 or mn[3]) * ez }, pitch, giro, roll)
    local x, y = lugar(b, p.x, p.y)
    local pos = { X = x - ox, Y = y - oy, Z = z - oz }
    local a = LG.criar(pc, "/Script/Engine.StaticMeshActor", pos, function(q)
        pcall(function() q.StaticMeshComponent:SetMobility(2) end)
        q.StaticMeshComponent:SetStaticMesh(malha)
    end)
    pcall(function() a.StaticMeshComponent:SetCollisionEnabled(0) end)      -- os bichos não esbarram nem travam
    a:SetActorScale3D({ X = ex, Y = ey, Z = ez })
    a:K2_SetActorLocationAndRotation(pos, { Pitch = pitch, Yaw = giro, Roll = roll }, false, {}, true)
    if p.milho then pintar(a.StaticMeshComponent, pc, DIR) end
    topo[p.nome] = z + t[3] * ez
    return LG.caminho(a)
end

local function desmontar(id, ctx)
    for _, nome in pairs((montados[id] or {}).atores or {}) do LG.apagar(nome) end
    montados[id] = nil
    ctx.log("comedouro " .. id .. " desmontado")
end

-- ------------------------------------------------------------ atração
local function daLista(tag)
    for _, t in ipairs(TAGS) do if tag == t or tag:sub(1, #t + 1) == t .. "." then return true end end
    return false
end

-- há uapiti ou veado vivo a menos de 10 m? (o abatido no chão não conta, senão o comedouro pararia até você recolher)
local function alguemComendo(b)
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        local perto = false
        pcall(function()
            if not ok(a) or LG.distancia(a:K2_GetActorLocation(), b.x, b.y) > COMENDO then return end
            perto = daLista(a.SpeciesTag.TagName:ToString()) and not a.AnimalBehaviourComp.bIsDead
        end)
        if perto then return true end
    end
    return false
end

local limites = nil         -- { sexo, idade mín, idade máx, pontos mín, pontos máx } copiados do item do jogo
local function lerLimites(ctx)
    for _, caminho in ipairs(ISCAS) do
        local o, r = LG.malha(caminho), {}
        if o then
            for i, k in ipairs({ "AnimalGender", "MinAgeDays", "MaxAgeDays", "MinScore", "MaxScore" }) do
                pcall(function() r[i] = o[k] end)
                if type(r[i]) ~= "number" then r = nil; break end
            end
            if r then
                -- o registro guarda os números da isca do jogo: é o que falta conhecer (alcance, tempo e chance dela)
                local t = {}
                for _, k in ipairs({ "DetectionRadiusMeter", "DurationSeconds", "ProbabilityOfSuccess" }) do pcall(function() t[#t + 1] = k .. "=" .. tostring(o[k]) end) end
                ctx.log("comedouro: limites de " .. caminho:match("([^%.]+)$") .. " = " .. table.concat(r, " ") .. " | " .. table.concat(t, " "))
                return r
            end
        end
    end
end

local ultima = {}           -- id -> hora do último pedido
local comendo = {}          -- id -> true enquanto houver bicho a menos de 10 m
local travado = nil         -- true = a chamada derrubou o jogo antes; não repete
local function atrair(l, eu, ctx)
    local TRAVA = ctx.DIR .. "comedouro_chamando.txt"
    if travado == nil then
        travado = primeiraLinha(TRAVA) ~= ""
        if travado then ctx.log("comedouro: o jogo fechou durante a última chamada; atração desligada") end
    end
    if travado then return end
    for id, b in pairs(l) do
        if b.cheio and os.time() - (ultima[id] or 0) >= INTERVALO_S and LG.distancia(eu, b.x, b.y) <= ALCANCE_CHAMA then
            ultima[id] = os.time()
            local tem = alguemComendo(b)
            if tem ~= (comendo[id] or false) then ctx.log("comedouro " .. id .. (tem and ": bicho comendo, parou de chamar" or ": ninguém perto, voltou a chamar")) end
            comendo[id] = tem
            if tem then return end
            limites = limites or lerLimites(ctx)
            local lib = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
            if not ok(lib) or not limites then ctx.log("comedouro: função ou isca do jogo não encontradas"); return end
            local cont = {}
            for _, t in ipairs(TAGS) do                         -- nome de verdade do jogo, nunca tabela (regra de 29/12)
                local n = FName(t)
                if type(n) ~= "userdata" then return end
                cont[#cont + 1] = { TagName = n }
            end
            local t = io.open(TRAVA, "wb")
            if not t then return end
            t:write("chamando"); t:close()
            local okA, e = pcall(function()
                lib:AttractAnimalToLocation({ X = b.x, Y = b.y, Z = b.z }, RAIO_M, DURACAO_S, CHANCE, { GameplayTags = cont, ParentTags = {} },
                    limites[1], limites[2], limites[3], limites[4], limites[5])
            end)
            os.remove(TRAVA)
            if not okA then ctx.log("comedouro " .. id .. ": erro " .. tostring(e)) end
            return                                              -- um comedouro por passada
        end
    end
end

-- uma peça por passada (1 por segundo); ctx = { DIR, log, nivel, so_apagar }
function M.sincronizar(ctx)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if ctx.nivel ~= nivelVisto then montados, falhou, ultima, comendo, nivelVisto, milhoNome = {}, {}, {}, {}, ctx.nivel, nil end
    local l = primeiraLinha(ctx.DIR .. "comedouro.txt"):sub(1, 1) == "1" and lista(ctx.DIR, ctx.nivel) or {}
    for id, m in pairs(montados) do
        if not l[id] then desmontar(id, ctx)
        elseif not l[id].cheio then                             -- o milho acabou: os grãos somem, o tambor fica
            for _, p in ipairs(PECAS) do if p.milho and m.atores[p.nome] then LG.apagar(m.atores[p.nome]); m.atores[p.nome] = nil end end
        end
    end
    if ctx.so_apagar or _G.HS3_CAMFOTO or not next(l) then return end
    local pc, pawn = LG.jogador()
    if not pc then return end
    local eu = pawn:K2_GetActorLocation()
    for id, b in pairs(l) do
        local m, falta = montados[id], nil
        for _, p in ipairs(PECAS) do
            if not (m and m.atores[p.nome]) and (b.cheio or not p.milho) then falta = p; break end
        end
        if falta and not falhou[id] and LG.distancia(eu, b.x, b.y) <= PERTO then
            if not m then
                local c = medir(pawn, b)
                if c == false then falhou[id] = "torto"; ctx.log("comedouro " .. id .. ": chão inclinado demais") end
                if c then m = { chao = c, atores = {}, topo = {} }; montados[id] = m end
            end
            if m then
                local okP, r = pcall(por, pc, b, falta, m.chao, m.topo, ctx.DIR)
                if okP then m.atores[falta.nome] = r
                else ctx.log("comedouro " .. id .. ", " .. falta.nome .. ": " .. tostring(r)); desmontar(id, ctx); falhou[id] = falta.nome end
                return
            end
        end
    end
    atrair(l, eu, ctx)
end

return M
