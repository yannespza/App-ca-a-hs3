-- Pinturas do app na F-150 (22/12, pedido do usuário). O app escreve carro_pintura.txt = "<id>\t<lataria>\t<roda>\t<verniz>\t
-- <aspereza do verniz>\t<aspereza>" (arquivos na pasta pintura\) ou "original". Aqui: acha a caminhonete, importa a imagem e
-- troca só o parâmetro "BC" (cor) dos materiais, na memória. Nada no save; ao reabrir o jogo o app manda de novo.
-- Peças (sonda_carro1): VehicleBody slot 0 = lataria (o jogo já cria material dinâmico nele: usar o mesmo, é o da sujeira e do
-- amassado), slot 2 = adesivos; Wheel_BL/FL/FR/BR slot 1 = aro. Entre um passo e outro ficam só textos (nenhum objeto do jogo).
local M = {}
local BASE = "/HS3Vehicles/Vehicles/FordF150/"
local ORIG = { lataria = "T_FordF150Raptor_Body_BC", adesivo = "T_FordF150Raptor_BodyDecal_BC", roda = "T_FordF150Raptor_Rim_BC" }
local RODAS = { "Wheel_BL", "Wheel_FL", "Wheel_FR", "Wheel_BR" }
local E = { carro = nil, chave = nil, procurou = 0, falhas = 0 }

local function ok(o) return o ~= nil and o:IsValid() end
local function ler(p) local f = io.open(p, "rb"); if not f then return nil end; local v = f:read("*a"); f:close(); return v end
local function gravar(p, t) local f = io.open(p, "wb"); if f then f:write(t); f:close() end end

local function dinamico(comp, i)
    local m = comp:GetMaterial(i)
    if ok(m) and m:GetFullName():find("^MaterialInstanceDynamic ") then return m end
    return comp:CreateDynamicMaterialInstance(i, nil, FName("None"))
end

local function carro()
    if E.carro then
        local c = StaticFindObject(E.carro)
        if ok(c) then return c end
        E.carro = nil
    end
    if os.time() - E.procurou < 10 then return nil end          -- FindFirstOf varre o jogo: no máximo a cada 10 s
    E.procurou = os.time()
    local c = FindFirstOf("BP_Ford150_C")
    if not ok(c) then return nil end
    E.carro = c:GetFullName():match("^%S+%s+(.+)$")
    return c
end

local function textura(ctx, pc, krl, arquivo, original)
    if arquivo then
        local t = krl:ImportFileAsTexture2D(pc, ctx.DIR .. "pintura\\" .. arquivo)
        return ok(t) and t or error("imagem não abriu: " .. arquivo)
    end
    local t = StaticFindObject(BASE .. original .. "." .. original)
    return ok(t) and t or error("original não achada: " .. original)
end

function M.passo(ctx)
    local txt = ler(ctx.DIR .. "carro_pintura.txt")
    if not txt or txt == "" then return end
    local id, lat, rod, v1, v2, asp = txt:match("^([%w_]+)\t([%w_%.]+)\t([%w_%.]+)\t([%d%.]+)\t([%d%.]+)\t([%d%.]+)")
    id = id or txt:match("^([%w_]+)")
    if not id or (id ~= "original" and not lat) then return end
    if id == "original" and not E.chave then return end           -- nunca pintamos: não mexe em nada
    local c = carro()
    if not c then return end
    local corpo = c.VehicleBody
    if not ok(corpo) then return end
    local m0 = corpo:GetMaterial(0)
    if not ok(m0) then return end
    -- carro novo (viagem, chamar o carro) ou material refeito pelo jogo: pinta de novo
    local chave = txt .. "|" .. E.carro .. "|" .. m0:GetFName():ToString()
    if chave == E.chave or (chave == E.ruim and E.falhas >= 3) then return end
    local pc = FindFirstOf("HS3PlayerController")
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    if not ok(pc) or not ok(krl) then return end
    local BC, orig = FName("BC"), id == "original"
    local fez, e = pcall(function()
        local a = dinamico(corpo, 0)
        a:SetTextureParameterValue(BC, textura(ctx, pc, krl, not orig and lat or nil, ORIG.lataria))
        a:SetScalarParameterValue(FName("ClearCoat"), orig and 1.0 or tonumber(v1))
        a:SetScalarParameterValue(FName("Clear Coat Roughness"), orig and 0.075 or tonumber(v2))
        a:SetScalarParameterValue(FName("Roughness"), orig and 0.5 or tonumber(asp))
        a:SetScalarParameterValue(FName("Metallic"), orig and 0.7 or 0.0)
        dinamico(corpo, 2):SetTextureParameterValue(BC, textura(ctx, pc, krl, not orig and "sem_adesivo.png" or nil, ORIG.adesivo))
        local t = textura(ctx, pc, krl, not orig and rod or nil, ORIG.roda)
        for _, n in ipairs(RODAS) do
            local w = c[n]
            if ok(w) then dinamico(w, 1):SetTextureParameterValue(BC, t) end
        end
    end)
    if fez then
        E.chave = txt .. "|" .. E.carro .. "|" .. corpo:GetMaterial(0):GetFName():ToString(); E.falhas = 0
        gravar(ctx.DIR .. "carro_pintura_ok.txt", id .. "\t" .. os.time())
        ctx.log("pintura da caminhonete: " .. id)
    else
        E.falhas = E.ruim == chave and E.falhas + 1 or 1
        E.ruim = chave
        ctx.log("pintura da caminhonete: " .. tostring(e))
    end
end

return M
