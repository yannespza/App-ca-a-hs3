-- Barraca de viagem (01/12): a tela de camuflagem do jogo ("Esconderijos portáteis") vira uma barraca de lona verde,
-- a barraca do acampamento (SM_CanvasWallTent_a) com metade do tamanho. Liga/desliga pelo app (barraca3d.txt = "1").
--  * troca só o objeto no mundo (malha, escala e a textura da lona); recolher com E funciona como a tela;
--  * até 10 por reserva: a 11ª continua tela (o app avisa) e não vira ponto de viagem;
--  * escreve barracas_fisicas.txt com as barracas carregadas; o app guarda a lista e devolve em barracas_jogo.txt,
--    que o barracas.lua põe no mapa do jogo com a viagem rápida (chegada a 10 m);
--  * na loja do jogo o item passa a se chamar "Barraca de viagem".
-- Testado em 01/12 (sonda_barraca3d / barraca3d_teste): a lona não tem parâmetro de cor; a cor é a textura "BC"
-- do material 0 (MI_CanvasWallTent_01). Nada de UObject guardado entre um passo e outro.
local M = {}

local TENDA = "/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_a.SM_CanvasWallTent_a"
local LOJA = "/HS3Weapons/Gear/Blinds/CamouflageWall_a/Data/DA_DeployableBlind_Store.DA_DeployableBlind_Store"
local ESCALA, MAXIMO, PERTO = 0.5, 10, 300          -- 50%; 10 por reserva; 3 m = a mesma barraca
local NOME = "Barraca de viagem"
local DESCRICAO = "Barraca de lona verde. Monte onde quiser: vira ponto de viagem rápida no mapa, e você chega a 10 m dela. "
    .. "Até 10 por reserva. Recolha com E e ela volta para a mochila. Compra única."

local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end

local function ligado(DIR)
    local f = io.open(DIR .. "barraca3d.txt", "rb")
    if not f then return false end
    local s = f:read("*a") or ""; f:close()
    return s:sub(1, 1) == "1"
end

local function registradas(DIR)
    local l = {}
    local f = io.open(DIR .. "barracas_jogo.txt", "rb")
    if not f then return l end
    for linha in f:lines() do
        local _, x, y = linha:match("^([^#\t][^\t]*)\t([%-%d%.]+)\t([%-%d%.]+)")
        if x then l[#l + 1] = { x = tonumber(x), y = tonumber(y) } end
    end
    f:close()
    return l
end

local function perto(lista, p)
    for _, r in ipairs(lista) do
        local dx, dy = r.x - p.X, r.y - p.Y
        if dx * dx + dy * dy <= PERTO * PERTO then return true end
    end
    return false
end

local CLS_SM = nil
local function malhas(ator)
    local l = {}
    if not ok(CLS_SM) then CLS_SM = StaticFindObject("/Script/Engine.StaticMeshComponent") end
    -- K2_GetComponentsByClass recebe só a classe e devolve a lista (com 2 parâmetros dá erro: visto em 01/12)
    pcall(function()
        local r = ator:K2_GetComponentsByClass(CLS_SM)
        if type(r) == "table" then
            for _, c in ipairs(r) do local okg, v = pcall(function() return c:get() end); l[#l + 1] = (okg and v) or c end
        else
            r:ForEach(function(_, c) l[#l + 1] = c:get() end)
        end
    end)
    if #l == 0 then   -- plano B (o do teste de 01/12, que funcionou): componentes do mundo cujo dono é a tela
        pcall(function()
            local nomeAtor = ator:GetFullName()
            for _, c in ipairs(FindAllOf("StaticMeshComponent") or {}) do
                local dono = nil
                pcall(function() dono = c:GetOwner():GetFullName() end)
                if dono == nomeAtor then l[#l + 1] = c end
            end
        end)
    end
    return l
end

-- troca a malha da tela pela barraca; devolve true se o ator já é (ou virou) barraca
local function trocar(ator, ctx)
    local feito = false
    for _, bm in ipairs(malhas(ator)) do
        local atual = ""
        pcall(function() atual = bm.StaticMesh:GetFullName() end)
        if atual:find("CanvasWallTent") then
            feito = true
        elseif atual:find("CamouflageWall") then
            local tenda = nil
            pcall(function() tenda = StaticFindObject(TENDA) end)
            if not ok(tenda) then pcall(function() tenda = LoadAsset(TENDA) end) end
            if not ok(tenda) then pcall(function() tenda = StaticFindObject(TENDA) end) end
            if not ok(tenda) then return false end
            local okM, eM = pcall(function()
                local s = bm.RelativeScale3D
                bm:SetStaticMesh(tenda)
                bm:SetRelativeScale3D({ X = s.X * ESCALA, Y = s.Y * ESCALA, Z = s.Z * ESCALA })
            end)
            if not okM then ctx.log("barraca3d: troca falhou: " .. tostring(eM)); return false end
            pcall(function()
                local pc = FindFirstOf("HS3PlayerController")
                local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
                local lona = krl:ImportFileAsTexture2D(pc, ctx.DIR .. "icones\\barraca_lona_verde.png")
                if ok(lona) then
                    local mid = bm:CreateDynamicMaterialInstance(0, nil, FName("None"))
                    mid:SetTextureParameterValue(FName("BC"), lona)
                    mid:SetScalarParameterValue(FName("Detail Base Color Amount"), 0.05)
                end
            end)
            feito = true
        end
    end
    return feito
end

local ultimoTexto, ultimoEm, nomeVisto = nil, 0, 0

local function renomearLoja()
    local item = nil
    pcall(function() item = StaticFindObject(LOJA) end)
    if not ok(item) then return end
    local atual = ""
    pcall(function() atual = item.ItemName:ToString() end)
    if atual ~= NOME then
        pcall(function() item.ItemName = FText(NOME) end)
        pcall(function() item.ItemDescription = FText(DESCRICAO) end)
    end
end

-- a tela na mão é um HS3PlaceableActorEquipmentInstance com MaxAmount = 1 (só uma montada). O jogo recria essa
-- instância cada vez que o item vai para a mão, com 1 de novo (teste de 01/12: subir só uma vez deu "-1" depois),
-- então o mod acerta para 10 a cada passo. O jogo conta as montadas e mostra quantas restam.
-- NUNCA escrever em PreviewMesh (propriedade "soft"): e.PreviewMesh = malha fechou o jogo em 01/12 21:12
-- (ACCESS_VIOLATION em push_softobjectproperty, que o pcall não segura).
local function liberarDez()
    for _, e in ipairs(FindAllOf("B_DeployableBlind_Instance_C") or {}) do
        pcall(function() if e.MaxAmount ~= MAXIMO then e.MaxAmount = MAXIMO end end)
    end
end

-- recolhida com E: uma barraca vista nesta sessão some do mundo com você a menos de 40 m dela.
-- (Ao abrir o save, as que não aparecem não contam: o app só tira da lista o que foi recolhido de verdade.)
local vistas = {}
local function posJogador()
    local p = nil
    pcall(function() p = FindFirstOf("HS3PlayerController"):K2_GetPawn():K2_GetActorLocation() end)
    return p
end
local function anotarRecolhidas(ctx, atuais)
    local eu = nil
    for nome, v in pairs(vistas) do
        if not atuais[nome] then
            eu = eu or posJogador()
            if eu and (v.x - eu.X) ^ 2 + (v.y - eu.Y) ^ 2 <= 4000 ^ 2 then
                local f = io.open(ctx.DIR .. "barracas_recolhidas.txt", "a")
                if f then f:write(string.format("%d\t%.0f\t%.0f\n", os.time(), v.x, v.y)); f:close() end
            end
            vistas[nome] = nil
        end
    end
end

function M.sincronizar(ctx)
    if not ligado(ctx.DIR) then return end
    pcall(liberarDez)
    local reg = registradas(ctx.DIR)
    local novas, linhas, atuais = 0, {}, {}
    for _, a in ipairs(FindAllOf("B_DeployableBlind_C") or {}) do
        local p = nil
        pcall(function() p = a:K2_GetActorLocation() end)
        if p then
            local nomeA = ""
            pcall(function() nomeA = a:GetFullName() end)
            atuais[nomeA] = true
            vistas[nomeA] = { x = p.X, y = p.Y }
            local ja = perto(reg, p)
            local pode = ja or (#reg + novas < MAXIMO)
            local virou = false
            if pode then
                if not ja then novas = novas + 1 end
                virou = trocar(a, ctx)
            end
            linhas[#linhas + 1] = string.format("%.0f\t%.0f\t%.0f\t%s", p.X, p.Y, p.Z, pode and (virou and "ok" or "trocando") or "excesso")
        end
    end
    pcall(anotarRecolhidas, ctx, atuais)
    -- a prévia que aparece enquanto você escolhe onde montar
    for _, a in ipairs(FindAllOf("B_DeployableBlind_DisplayModel_C") or {}) do pcall(trocar, a, ctx) end
    table.sort(linhas)
    local texto = "#nivel " .. tostring(ctx.nivel) .. "\n" .. table.concat(linhas, "\n") .. (#linhas > 0 and "\n" or "")
    if texto ~= ultimoTexto or os.time() - ultimoEm >= 10 then
        local f = io.open(ctx.DIR .. "barracas_fisicas.txt", "w")
        if f then f:write(texto); f:close() end
        ultimoTexto, ultimoEm = texto, os.time()
    end
    if os.time() - nomeVisto >= 2 then
        nomeVisto = os.time()
        pcall(renomearLoja)
    end
end

return M
