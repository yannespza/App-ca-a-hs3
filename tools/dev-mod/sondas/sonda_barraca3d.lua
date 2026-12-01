-- Sonda da barraca 3D (só leitura): a barraca do acampamento (SM_CanvasWallTent_a/b/c) e a tela de camuflagem
-- (Esconderijos portáteis). Mede o tamanho das malhas, lista os materiais e seus parâmetros de cor, lê o item da loja
-- e as telas colocadas no chão. Resultado em dev\sonda_barraca3d.txt. Não muda nada no jogo.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\sonda_barraca3d.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("sonda_barraca3d " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function nome(o) local s = "?"; pcall(function() s = o:GetFullName() end); return s end
local function txt(v) local s = nil; pcall(function() s = v:ToString() end); return s end
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")

local function carregar(caminho)
    local o = nil
    pcall(function() o = StaticFindObject(caminho) end)
    if not ok(o) then pcall(function() o = LoadAsset(caminho) end) end
    if not ok(o) then pcall(function() o = StaticFindObject(caminho) end) end
    return ok(o) and o or nil
end

local function parametros(mat, rec)
    rec = rec or 0
    if not ok(mat) or rec > 4 then return end
    local pre = string.rep("  ", rec + 2)
    log(pre .. "material: " .. nome(mat))
    pcall(function()
        mat.VectorParameterValues:ForEach(function(_, e)
            local v = e:get()
            local c = v.ParameterValue
            log(pre .. "  cor  " .. v.ParameterInfo.Name:ToString() .. " = " .. string.format("%.3f %.3f %.3f %.3f", c.R, c.G, c.B, c.A))
        end)
    end)
    pcall(function()
        mat.ScalarParameterValues:ForEach(function(_, e)
            local v = e:get()
            log(pre .. "  num  " .. v.ParameterInfo.Name:ToString() .. " = " .. string.format("%.3f", v.ParameterValue))
        end)
    end)
    pcall(function()
        mat.TextureParameterValues:ForEach(function(_, e)
            local v = e:get()
            log(pre .. "  tex  " .. v.ParameterInfo.Name:ToString() .. " = " .. nome(v.ParameterValue))
        end)
    end)
    -- parâmetros que o material-pai expõe (nomes), quando a instância não sobrescreve
    pcall(function()
        local nomes, ids = {}, {}
        mat:GetAllVectorParameterInfo(nomes, ids)
        local l = {}
        for _, i in ipairs(nomes) do l[#l + 1] = i:get().Name:ToString() end
        if #l > 0 then log(pre .. "  cores possíveis: " .. table.concat(l, ", ")) end
    end)
    local pai = nil
    pcall(function() pai = mat.Parent end)
    if ok(pai) then parametros(pai, rec + 1) end
end

local function malha(caminho)
    local m = carregar(caminho)
    log("")
    log("MALHA " .. caminho .. ": " .. (m and "carregou" or "NÃO carregou"))
    if not m then return nil end
    pcall(function()
        local b = m:GetBounds()
        log(string.format("  tamanho (cm): %.0f x %.0f x %.0f", b.BoxExtent.X * 2, b.BoxExtent.Y * 2, b.BoxExtent.Z * 2))
    end)
    pcall(function() log("  materiais: " .. m.StaticMaterials:GetArrayNum()) end)
    pcall(function()
        m.StaticMaterials:ForEach(function(i, e)
            local sm = e:get()
            log("   [" .. i .. "] slot " .. sm.MaterialSlotName:ToString())
            parametros(sm.MaterialInterface)
        end)
    end)
    pcall(function() log("  colisão: " .. nome(m.BodySetup) .. " tipo " .. tostring(m.BodySetup.CollisionTraceFlag)) end)
    return m
end

log("== barracas do acampamento ==")
for _, l in ipairs({ "a", "b", "c" }) do
    malha("/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_" .. l .. ".SM_CanvasWallTent_" .. l)
end
log("")
log("== tela de camuflagem ==")
malha("/HS3Weapons/Gear/Blinds/CamouflageWall_a/SM_CamouflageWall_a.SM_CamouflageWall_a")

-- item da loja e o item que ele vende
log("")
log("== loja ==")
local item = nil
pcall(function()
    item = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId({ PrimaryAssetType = { Name = FName("HS3StoreItemAsset") }, PrimaryAssetName = FName("DA_DeployableBlind_Store") }))
end)
if ok(item) then
    log("  " .. nome(item))
    log("  nome: " .. tostring(txt(item.ItemName)))
    log("  descrição: " .. tostring(txt(item.ItemDescription)))
    pcall(function() log("  ícone: " .. item.ItemIcon:ToSoftObjectPath():ToString()) end)
    pcall(function() log("  ícone (obj): " .. nome(item.ItemIcon)) end)
    pcall(function() log("  item: " .. item.ItemAssetID.PrimaryAssetType.Name:ToString() .. ":" .. item.ItemAssetID.PrimaryAssetName:ToString()) end)
    local alvo = nil
    pcall(function() alvo = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(item.ItemAssetID)) end)
    if ok(alvo) then
        log("  alvo: " .. nome(alvo))
        log("  alvo nome: " .. tostring(txt(alvo.DisplayName)))
        pcall(function() log("  alvo ícone: " .. nome(alvo.DisplayIcon)) end)
        pcall(function()
            alvo:GetClass():ForEachProperty(function(p)
                local n = p:GetFName():ToString()
                local v = nil
                pcall(function() v = alvo[n] end)
                local s = txt(v) or (ok(v) and nome(v)) or (type(v) ~= "userdata" and tostring(v)) or "<" .. p:GetClass():GetFName():ToString() .. ">"
                log("    . " .. n .. " = " .. s)
            end)
        end)
    end
else
    log("  item da loja não carregou")
end

-- telas colocadas no chão agora e o modelo de prévia
log("")
log("== no mundo ==")
for _, cls in ipairs({ "B_DeployableBlind_C", "B_DeployableBlind_DisplayModel_C" }) do
    local l = FindAllOf(cls) or {}
    log(cls .. ": " .. #l)
    for i, a in ipairs(l) do
        if i > 3 then break end
        log("  " .. nome(a))
        pcall(function() local p = a:K2_GetActorLocation(); log(string.format("    em %.0f %.0f %.0f", p.X, p.Y, p.Z)) end)
        pcall(function()
            a:GetClass():ForEachProperty(function(p)
                if p:GetClass():GetFName():ToString() == "ObjectProperty" then
                    local v = nil
                    pcall(function() v = a[p:GetFName():ToString()] end)
                    if ok(v) then log("    comp " .. p:GetFName():ToString() .. " = " .. nome(v)) end
                end
            end)
        end)
        pcall(function()
            local bm = a.BlindMesh
            log("    malha: " .. nome(bm.StaticMesh))
            local s = bm.RelativeScale3D
            log(string.format("    escala: %.2f %.2f %.2f", s.X, s.Y, s.Z))
            log("    colisão: " .. tostring(bm:GetCollisionEnabled()))
        end)
    end
end
log("")
log("fim")
return "ok"
