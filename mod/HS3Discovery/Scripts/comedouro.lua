-- Comedouro (29/12, dono: "vamos começar com 1 apenas, o tambor de grãos... para atrair uapiti e veados").
-- Testado no jogo em 29/12 (17h53, Colorado): 6 uapitis deitados a 250 m vieram na 1ª chamada. Só roda com comedouro.txt = "1" (chave em Ajustes, desligada de fábrica).
--  * comedouros_jogo.txt (o app escreve): "#versao <v> <reserva>" e, por TAB: id, x, y, z, giro, milho (0 a 100);
--  * monta o tambor com malhas do próprio jogo, sem colisão; o jogo não guarda nada disso no save;
--  * regras do dono (17h06 e 17h21): o chamador sem o som, só o comando, um tipo por vez (uapiti, veados, uapiti...);
--    a qualquer hora, alcance 300 m; a cada 30 s com o milho cheio, espaçando até 1 min no fim; para enquanto houver
--    animal que já chegou (menos de 20 m: o jogo leva cada um até uns 15 m do ponto, nunca aos 10 m pedidos). Sem milho não chama e os grãos somem.
--  * a chamada é AttractAnimalToLocation, a função do jogo com os mesmos parâmetros do chamador e da isca de cheiro
--    (EcoSimUtilsFunctionLibrary). O objeto é enfeite: quem atrai é a chamada.
local M = {}

local PROPS = "/HS3Core/Props/"
local MESA = 130                 -- altura do estrado (cm)
local PERTO = 25000              -- monta só com você a até 250 m: de longe o chão medido sai errado (lição da barraca 3D)
local INCLINA_MAX = 60           -- diferença de altura entre os pés (cm)
local CH = "/HS3Weapons/Gear/Callers/"
local TIPOS = {                  -- alternados a cada chamada, cada um com os números do seu chamador
    { nome = "uapiti", tag = "Animals.Types.Elk", chamador = CH .. "Caller_Elk/Data/B_CallerInstance_Elk.Default__B_CallerInstance_Elk_C" },
    { nome = "veados", tag = "Animals.Types.Deer", chamador = CH .. "Caller_Deer/Data/B_CallerInstance_Deer.Default__B_CallerInstance_Deer_C" },
}
local RAIO_M, CHEIO_S, FIM_S = 300.0, 30, 60       -- o chamador do jogo usa 500 m
local COMENDO = 2000             -- animal a menos de 20 m: chegou, não chama (medido em 29/12: param a 15-16 m)
local ALCANCE_CHAMA = 80000      -- só chama com você a até 800 m: além disso o jogo não cria o bicho, e não dá para saber quem chegou

-- medida = tamanho final em cm (lado que falta acompanha os outros); x, y = lugar no comedouro; chao = apoia no terreno
local PECAS = {
    { nome = "estrado", malha = "Pallet_a/SM_Pallet_a", medida = { x = 120, y = 102 }, x = 0, y = 0, base = MESA },
    { nome = "tambor", malha = "Barrel_h/SM_Barrel_h", medida = { z = 88 }, x = 0, y = 0, sobre = "estrado", giro = 126 },
    -- 29/12 19h (dono: "tem algum cano fino e um funil?"; escolheu o acabamento 1 na foto, "cuidar pra não ficar grande demais"):
    -- o jogo não tem funil; é o cone do motor de ponta para baixo e um cilindro fino, com o metal escuro da cozinha do jogo
    { nome = "funil", pasta = "/Engine/", malha = "BasicShapes/Cone", medida = { x = 28, y = 28, z = 20 }, x = 0, y = 0, base = MESA, desce = 10, pitch = 180, centro = true, metal = true },
    { nome = "cano", pasta = "/Engine/", malha = "BasicShapes/Cylinder", medida = { x = 5, y = 5 }, x = 0, y = 0, chao = true, vao = 26, ate = 16, metal = true },
    { nome = "saco1", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 82 }, x = 112, y = -52, chao = true, giro = 26 },
    { nome = "saco2", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 82 }, x = 124, y = 16, chao = true, giro = 96 },
    { nome = "saco3", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 76 }, x = 114, y = -44, sobre = "saco1", afunda = 13, giro = 70 },    -- o saco é abaulado: encostado, flutua
    { nome = "balde", malha = "Buckets_a/SM_Bucket_a", medida = { z = 26 }, x = -93, y = -60, chao = true },
    -- 29/12 (dono: "achei que fosse ficar com uns grãos embaixo dele"): o jogo não tem peça de grão. O monte é a esfera
    -- do motor, achatada e meio enterrada; os soltos são as pedrinhas do chão. Os dois com a textura comedouro_milho.jpg
    { nome = "monte", pasta = "/Engine/", malha = "BasicShapes/Sphere", medida = { x = 30, y = 132, z = 132 }, x = 0, y = 0, chao = true, pitch = 90, centro = true, milho = true },
    { nome = "soltos1", pasta = "/HS3Core/GrassTypes/", malha = "Pebbles/SM_Pebbles_a", medida = { maior = 170 }, x = 0, y = 0, chao = true, milho = true },
    { nome = "soltos2", pasta = "/HS3Core/GrassTypes/", malha = "Pebbles/SM_Pebbles_b", medida = { maior = 200 }, x = 6, y = -8, chao = true, giro = 100, milho = true },
}
for i, k in ipairs({ { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } }) do
    table.insert(PECAS, i, { nome = "mourao" .. i, malha = "FireWood/SM_Log_c", x = 62 * k[1], y = 54 * k[2], chao = true, pe = { 46 * k[1], 38 * k[2] } })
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
        local id, x, y, z, g, c = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t(%d+)")
        if id then l[id] = { x = tonumber(x), y = tonumber(y), z = tonumber(z), giro = tonumber(g), milho = tonumber(c), cheio = tonumber(c) > 0 } end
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

-- 29/12 19h49 (dono: "faça como as câmeras"): F3 monta com um toque só; por isso o app pergunta se o chão serve antes de cobrar
function M.conferir(ctx, ref, x, y, z, giro)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    local pc, pawn = LG.jogador()
    local c = nil
    if pc then c = medir(pawn, { x = x, y = y, z = z, giro = giro }) end
    local erro = nil
    if c == false then erro = "O chão à sua frente é inclinado demais. Procure um lugar mais plano."
    elseif not c then erro = "Não deu para medir o chão à sua frente. Ande um pouco e tente de novo." end
    ctx.emit("comedouro_lugar", { ref = ref, ok = erro == nil, erro = erro })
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

local METAL = "/HS3Core/Props/Kitchenset_a/MI_Kitchenset_Metal_a.MI_Kitchenset_Metal_a"

local function por(pc, b, p, c, topo, DIR)
    local malha = LG.malha((p.pasta or PROPS) .. p.malha .. "." .. p.malha:match("[^/]+$"))
    if not malha then error("malha " .. p.malha .. " não carregou") end
    local cx = malha:GetBoundingBox()
    local mn, mx = { cx.Min.X, cx.Min.Y, cx.Min.Z }, { cx.Max.X, cx.Max.Y, cx.Max.Z }
    local t = { mx[1] - mn[1], mx[2] - mn[2], mx[3] - mn[3] }
    if t[1] < 0.1 or t[2] < 0.1 or t[3] < 0.1 then error("malha " .. p.malha .. " sem tamanho") end
    local pitch, roll, giro, ex, ey, ez = p.pitch or 0, 0, b.giro + (p.giro or 0), nil, nil, nil
    local z = p.base and c.mesa - (p.desce or 0) or (p.sobre and topo[p.sobre] - (p.afunda or 0)) or c[p.nome]
    local toco = nil                                -- ponto da malha que cai no lugar da peça
    if p.pe then                                    -- pé: tora (deitada no eixo X da malha) do chão, 28 cm enterrada, até embaixo do estrado
        local dx, dy, dz = p.pe[1] - p.x, p.pe[2] - p.y, c.mesa - (z - 28)
        local n = math.sqrt(dx * dx + dy * dy + dz * dz)
        pitch, giro, z = math.deg(math.asin(dz / n)), giro + math.deg(math.atan(dy, dx)), z - 28
        ex, ey, ez = n / t[1], 13 / t[2], 13 / t[3]
        toco = { mn[1] * ex, (mn[2] + mx[2]) / 2 * ey, (mn[3] + mx[3]) / 2 * ez }
    else
        local m = p.medida
        if p.ate then                               -- cano: de um palmo acima do milho até dentro do funil
            z = z + p.vao
            m = { x = m.x, y = m.y, z = math.max(10, c.mesa - p.ate - z) }
        end
        local e = m.z and m.z / t[3] or m.maior and m.maior / math.max(t[1], t[2]) or ((m.x / t[1] + m.y / t[2]) / 2)
        ex, ey, ez = m.x and m.x / t[1] or e, m.y and m.y / t[2] or e, m.z and m.z / t[3] or e
    end
    -- o meio da base da malha cai no lugar da peça, esteja onde estiver o pino do modelo
    local ox, oy, oz = gira(toco or { (mn[1] + mx[1]) / 2 * ex, (mn[2] + mx[2]) / 2 * ey, (p.centro and (mn[3] + mx[3]) / 2 or mn[3]) * ez }, pitch, giro, roll)
    local x, y = lugar(b, p.x, p.y)
    local pos = { X = x - ox, Y = y - oy, Z = z - oz }
    local a = LG.criar(pc, "/Script/Engine.StaticMeshActor", pos, function(q)
        pcall(function() q.StaticMeshComponent:SetMobility(2) end)
        q.StaticMeshComponent:SetStaticMesh(malha)
    end)
    pcall(function() a.StaticMeshComponent:SetCollisionEnabled(0) end)      -- os bichos não esbarram nem travam
    a:SetActorScale3D({ X = ex, Y = ey, Z = ez })
    a:K2_SetActorLocationAndRotation(pos, { Pitch = pitch, Yaw = giro, Roll = roll }, false, {}, true)
    if p.metal then
        local mt = LG.malha(METAL)
        if mt then pcall(function() a.StaticMeshComponent:SetMaterial(0, mt) end) end
    end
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
    for _, t in ipairs(TIPOS) do if tag == t.tag or tag:sub(1, #t.tag + 1) == t.tag .. "." then return true end end
    return false
end

-- há uapiti ou veado vivo que já chegou? (o abatido no chão não conta, senão o comedouro pararia até você recolher)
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

-- números do chamador do jogo: sexo, idades, pontos, tempo de efeito e chance (na ordem da função)
local numeros = {}
local function lerChamador(t, ctx)
    if numeros[t.nome] then return numeros[t.nome] end
    local o, r = LG.malha(t.chamador), {}
    if not o then return nil end
    for i, k in ipairs({ "AnimalGender", "MinAgeDays", "MaxAgeDays", "MinScore", "MaxScore", "DurationSeconds", "ProbabilityOfSuccess" }) do
        pcall(function() r[i] = o[k] end)
        if type(r[i]) ~= "number" then return nil end
    end
    ctx.log("comedouro: chamador de " .. t.nome .. " = " .. table.concat(r, " "))
    numeros[t.nome] = r
    return r
end

-- 29/12 17h47: o jogo fechou na primeira chamada. O UE4SS erra lista dentro de estrutura montada em tabela Lua
-- ({ GameplayTags = { ... } }): mede a tabela errada, perde a lista e estraga a pilha dele. Por isso as espécies vão no
-- objeto pronto do próprio chamador (AnimalTags), que ele copia inteiro. NUNCA montar FGameplayTagContainer no Lua.
local function especies(t)
    local o, r = LG.malha(t.chamador), nil
    if o then pcall(function() r = o.AnimalTags end) end
    return type(r) == "userdata" and r or nil
end

-- 30 s com o milho cheio, 45 s na metade, 1 min no fim
function M.intervalo(milho) return FIM_S - (FIM_S - CHEIO_S) * math.max(0, math.min(100, milho)) / 100 end

local ativoEm = 0           -- última vez em que havia comedouro com milho e você por perto (liga o silêncio)
local ultima = {}           -- id -> hora do último pedido
local chamadas = {}         -- id -> quantas já fez (só as 4 primeiras vão para o registro)
local vez = {}              -- id -> qual tipo foi chamado por último
local comendo = {}          -- id -> true enquanto houver bicho que já chegou
local travado = nil         -- true = a chamada derrubou o jogo antes; não repete
local function atrair(l, eu, ctx)
    local TRAVA = ctx.DIR .. "comedouro_chamando.txt"
    if travado == nil then
        travado = primeiraLinha(TRAVA) ~= ""
        if travado then ctx.log("comedouro: o jogo fechou durante a última chamada; atração desligada") end
    end
    if travado then return end
    for _, b in pairs(l) do                                     -- com milho e você por perto: vale o silêncio
        if b.cheio and LG.distancia(eu, b.x, b.y) <= ALCANCE_CHAMA then ativoEm = os.time(); break end
    end
    for id, b in pairs(l) do
        if b.cheio and os.time() - (ultima[id] or 0) >= M.intervalo(b.milho) and LG.distancia(eu, b.x, b.y) <= ALCANCE_CHAMA then
            ultima[id] = os.time()
            local tem = alguemComendo(b)
            if tem ~= (comendo[id] or false) then ctx.log("comedouro " .. id .. (tem and ": bicho comendo, parou de chamar" or ": ninguém perto, voltou a chamar")) end
            comendo[id] = tem
            if tem then return end
            vez[id] = (vez[id] or 0) % #TIPOS + 1
            local tipo = TIPOS[vez[id]]
            local c = lerChamador(tipo, ctx)
            local lib = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
            local tags = especies(tipo)
            if not ok(lib) or not c or not tags then ctx.log("comedouro: função ou chamador de " .. tipo.nome .. " não encontrados"); return end
            local t = io.open(TRAVA, "wb")
            if not t then return end
            t:write("chamando"); t:close()
            local okA, e = pcall(function()
                lib:AttractAnimalToLocation({ X = b.x, Y = b.y, Z = b.z }, RAIO_M, c[6], c[7],
                    tags, c[1], c[2], c[3], c[4], c[5])
            end)
            os.remove(TRAVA)
            chamadas[id] = (chamadas[id] or 0) + 1
            if not okA then ctx.log("comedouro " .. id .. ": erro " .. tostring(e))
            elseif chamadas[id] <= 4 then ctx.log("comedouro " .. id .. ": chamou " .. tipo.nome) end
            return                                              -- um comedouro por passada
        end
    end
end

-- ------------------------------------------------------------ silêncio
-- 29/12 17h56 (dono: "como poderíamos atraí-los sem que eles gritem tanto?"): atraído, o bicho responde com o grito de
-- corte o tempo todo (17 gritos em 95 s, 6 uapitis). O jogo tem uma chave por bicho, bCanExecuteVocalization, que ele
-- mesmo religa a cada mudança de estado: desligada a cada 0,1 s, ainda escapavam ~2 por minuto. A cada quadro, e apagando
-- também a voz pedida (Vocalization = 255), foram 0 em 2 minutos com 5 uapitis em volta. Grito de alarme (4 e 5) passa.
local mudos, mudosEm = {}, 0
local lugares = {}
local function listarMudos()
    mudos = {}
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            if not ok(a) or not daLista(a.SpeciesTag.TagName:ToString()) then return end
            local p = a:K2_GetActorLocation()
            for _, b in pairs(lugares) do
                if b.cheio and LG.distancia(p, b.x, b.y) <= RAIO_M * 110 then mudos[#mudos + 1] = LG.caminho(a); return end
            end
        end)
    end
end
function M.calar()
    if not LG or os.time() - ativoEm > 5 or _G.HS3_CAMFOTO then mudos = {}; return end
    if os.time() - mudosEm >= 5 then mudosEm = os.time(); listarMudos() end
    for i = #mudos, 1, -1 do
        local a = LG.ator(mudos[i])
        if not a then table.remove(mudos, i)                    -- saiu do mundo: procurar de novo custaria caro
        else
            pcall(function()
                local b = a.AnimalBehaviourComp
                local v = b.Vocalization
                if v == 4 or v == 5 then
                    if not b.bCanExecuteVocalization then b.bCanExecuteVocalization = true end
                    return
                end
                if b.bCanExecuteVocalization then b.bCanExecuteVocalization = false end
                if v ~= 255 then b.Vocalization = 255 end
            end)
        end
    end
end

-- uma peça por passada (1 por segundo); ctx = { DIR, log, nivel, so_apagar }
function M.sincronizar(ctx)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if ctx.nivel ~= nivelVisto then montados, falhou, ultima, vez, comendo, nivelVisto, milhoNome = {}, {}, {}, {}, {}, ctx.nivel, nil end
    local l = primeiraLinha(ctx.DIR .. "comedouro.txt"):sub(1, 1) == "1" and lista(ctx.DIR, ctx.nivel) or {}
    for id, m in pairs(montados) do
        if not l[id] then desmontar(id, ctx)
        elseif not l[id].cheio then                             -- o milho acabou: os grãos somem, o tambor fica
            for _, p in ipairs(PECAS) do if p.milho and m.atores[p.nome] then LG.apagar(m.atores[p.nome]); m.atores[p.nome] = nil end end
        end
    end
    lugares = l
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
