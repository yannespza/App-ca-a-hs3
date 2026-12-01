-- Exporta todos os contratos do jogo (HS3ContractDataAsset) e quem destrava cada um por nível de reputação
-- (HS3ContractNPCDefinitionDataAsset) para dev\contratos_export.json. Só leitura; 10 contratos por volta do laço.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local LOG = DIR .. "dev\\contratos_export.txt"
local f0 = io.open(LOG, "w"); if f0 then f0:write("exportar_contratos " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(LOG, "a"); if g then g:write(s .. "\n"); g:close() end end

local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end

-- JSON simples
local function esc(s) return (tostring(s):gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end)) end
local function json(v)
    local t = type(v)
    if t == "table" then
        if #v > 0 or next(v) == nil then
            local p = {}; for _, x in ipairs(v) do p[#p + 1] = json(x) end; return "[" .. table.concat(p, ",") .. "]"
        end
        local p = {}; for k, x in pairs(v) do p[#p + 1] = '"' .. esc(k) .. '":' .. json(x) end; return "{" .. table.concat(p, ",") .. "}"
    elseif t == "number" then return string.format("%.6g", v)
    elseif t == "boolean" then return tostring(v)
    elseif v == nil then return "null"
    else return '"' .. esc(v) .. '"' end
end

local function ids(tipo)
    local r, out = {}, {}
    pcall(function() KSL:GetPrimaryAssetIdList({ Name = FName(tipo) }, r) end)
    for _, v in ipairs(r) do out[#out + 1] = v:get() end
    return out
end

local function txt(v) local s = nil; pcall(function() s = v:ToString() end); return s end
local function tag(v) local s = nil; pcall(function() s = v.TagName:ToString() end); return s end
local function tags(c)
    local l = {}
    pcall(function() c.GameplayTags:ForEach(function(_, e) l[#l + 1] = e:get().TagName:ToString() end) end)
    return l
end

-- valor de uma propriedade qualquer (só tipos simples; listas: até 12 itens simples)
local function valor(obj, p)
    local nome = p:GetFName():ToString()
    local cls = p:GetClass():GetFName():ToString()
    local v = nil
    pcall(function() v = obj[nome] end)
    if v == nil then return nil end
    if cls == "IntProperty" or cls == "FloatProperty" or cls == "DoubleProperty" or cls == "BoolProperty"
        or cls == "ByteProperty" or cls == "EnumProperty" or cls == "Int64Property" or cls == "UInt32Property" then
        return (type(v) == "number" or type(v) == "boolean") and v or tostring(v)
    elseif cls == "NameProperty" or cls == "StrProperty" or cls == "TextProperty" then
        return txt(v)
    elseif cls == "ObjectProperty" or cls == "ClassProperty" then
        local s = nil; pcall(function() if v:IsValid() then s = v:GetFullName() end end); return s
    elseif cls == "SoftObjectProperty" or cls == "SoftClassProperty" then
        local s = nil; pcall(function() s = v:ToSoftObjectPath():ToString() end)
        if not s then pcall(function() s = v.ObjectPath:ToString() end) end
        return s
    elseif cls == "StructProperty" then
        local t = tag(v); if t then return t end
        local l = tags(v); if #l > 0 then return l end
        local r = {}
        pcall(function() r.asset = v.PrimaryAssetType.Name:ToString() .. ":" .. v.PrimaryAssetName:ToString() end)
        if r.asset then return r.asset end
        return "<struct>"
    elseif cls == "ArrayProperty" then
        local l = {}
        pcall(function()
            local n = v:GetArrayNum()
            l.n = n
            for i = 1, math.min(n, 12) do
                local e = v[i]
                local s = nil
                if type(e) == "number" or type(e) == "boolean" then s = e
                else
                    pcall(function() if e:IsValid() then s = e:GetFullName() end end)
                    if not s then s = tag(e) end
                    if not s then pcall(function() s = e.PrimaryAssetType.Name:ToString() .. ":" .. e.PrimaryAssetName:ToString() end) end
                    if not s then s = txt(e) end
                end
                l[#l + 1] = s or "?"
            end
        end)
        return l
    end
    return "<" .. cls .. ">"
end

local function despejar(obj)
    local t = {}
    pcall(function() t._classe = obj:GetClass():GetFName():ToString() end)
    local c = nil
    pcall(function() c = obj:GetClass() end)
    local prof = 0
    while c and prof < 4 do
        local nomeC = ""
        pcall(function() nomeC = c:GetFName():ToString() end)
        if nomeC == "Object" or nomeC == "UObject" then break end
        pcall(function()
            c:ForEachProperty(function(p)
                local n = p:GetFName():ToString()
                if t[n] == nil then
                    local okv, v = pcall(valor, obj, p)
                    if okv and v ~= nil then t[n] = v end
                end
            end)
        end)
        local sup = nil
        pcall(function() sup = c:GetSuperStruct() end)
        if not (sup and sup:IsValid()) then break end
        c = sup; prof = prof + 1
    end
    return t
end

local function carregar(id)
    local o = nil
    pcall(function() o = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(id)) end)
    return ok(o) and o or nil
end

local function pidStr(id) local s = "?"; pcall(function() s = id.PrimaryAssetType.Name:ToString() .. ":" .. id.PrimaryAssetName:ToString() end); return s end

-- 1) NPCs (agentes) e destravamentos por nível
local npcs = {}
for _, tipo in ipairs({ "HS3ContractNPCDefinitionDataAsset", "ContractNPCDefinition", "HS3ContractNPCDefinition" }) do
    local l = ids(tipo)
    if #l > 0 then
        log("NPCs: tipo " .. tipo .. ", " .. #l)
        for _, id in ipairs(l) do
            local o = carregar(id)
            if o then
                local n = { id = pidStr(id), vendedor = tag(o.NPCVendorTag), mundo = nil, diarios = o.bShouldGenerateDailyContracts, destrava = {} }
                pcall(function() n.mundo = o.WorldId.PrimaryAssetName:ToString() end)
                pcall(function()
                    o.ReputationContractUnlocks:ForEach(function(_, e)
                        local u = e:get()
                        local s = nil
                        pcall(function() s = u.UnlockedContract:ToSoftObjectPath():ToString() end)
                        if not s then pcall(function() s = tostring(u.UnlockedContract) end) end
                        n.destrava[#n.destrava + 1] = { nivel = u.LevelToUnlockThisContract, contrato = s }
                    end)
                end)
                npcs[#npcs + 1] = n
            end
        end
        break
    end
end

-- 2) contratos
local lista = {}
local tipoC = nil
for _, tipo in ipairs({ "HS3ContractDataAsset", "Contract", "HS3Contract" }) do
    lista = ids(tipo)
    if #lista > 0 then tipoC = tipo; break end
end
log("contratos: tipo " .. tostring(tipoC) .. ", " .. #lista)

local saida = { npcs = npcs, contratos = {} }
local i = 1
local acabou = false
local function passo()
    if acabou then return end
    local fim = math.min(i + 9, #lista)
    for k = i, fim do
        pcall(function()
            local o = carregar(lista[k])
            if not o then return end
            local c = { id = pidStr(lista[k]), titulo = txt(o.Title), descricao = txt(o.Description), preco = o.Price,
                        dificuldade = tag(o.ContractDifficulty), vendedor = tag(o.VendorTag), diario = o.bShouldEnterDailyContractPool,
                        limitado = o.bIsTimeLimited, duracao = o.ContractDurationInSeconds, mapas = {}, etapas = {}, bonus = {}, efeitos = {} }
            pcall(function() o.MapIds:ForEach(function(_, e) c.mapas[#c.mapas + 1] = e:get().PrimaryAssetName:ToString() end) end)
            pcall(function()
                o.ContractSteps:ForEach(function(_, se)
                    local st = se:get()
                    local objs = {}
                    st.Objectives:ForEach(function(_, oe)
                        local ob = oe:get()
                        if ok(ob) then objs[#objs + 1] = despejar(ob) end
                    end)
                    c.etapas[#c.etapas + 1] = objs
                end)
            end)
            pcall(function() o.BonusActions:ForEach(function(_, e) local b = e:get(); if ok(b) then c.bonus[#c.bonus + 1] = despejar(b) end end) end)
            pcall(function() o.Effects:ForEach(function(_, e) local b = e:get(); if ok(b) then c.efeitos[#c.efeitos + 1] = despejar(b) end end) end)
            saida.contratos[#saida.contratos + 1] = c
        end)
    end
    i = fim + 1
    if i > #lista then
        acabou = true
        local g = io.open(DIR .. "dev\\contratos_export.json", "wb")
        if g then g:write(json(saida)); g:close() end
        log("pronto: " .. #saida.contratos .. " contratos, " .. #npcs .. " NPCs")
    end
end

if LoopInGameThreadWithDelay then
    local h
    h = LoopInGameThreadWithDelay(200, function()
        if acabou then if h and CancelDelayedAction then pcall(CancelDelayedAction, h) end; return end
        pcall(passo)
    end)
else
    LoopAsync(200, function() ExecuteInGameThread(function() pcall(passo) end); return acabou end)
end
return "exportando " .. #lista .. " contratos"
