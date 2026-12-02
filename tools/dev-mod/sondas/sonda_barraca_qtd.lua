-- Sonda (só leitura): de onde vem o "1" de telas que dá para montar. Lista as propriedades do item da mochila
-- (ID_DeployableBlind), da classe que vai na mão e da tela no chão, e os componentes do jogador ligados a
-- "montar/colocar". Resultado em dev\sonda_barraca_qtd.txt.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\sonda_barraca_qtd.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("sonda_barraca_qtd " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function nome(o) local s = "?"; pcall(function() s = o:GetFullName() end); return s end
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")

local function valor(obj, p)
    local n = p:GetFName():ToString()
    local cls = p:GetClass():GetFName():ToString()
    local v = nil
    pcall(function() v = obj[n] end)
    local s = nil
    if type(v) == "number" or type(v) == "boolean" then s = tostring(v)
    elseif v ~= nil then
        pcall(function() s = v:ToString() end)
        if not s then pcall(function() if v:IsValid() then s = v:GetFullName() end end) end
        if not s then pcall(function() s = "lista " .. v:GetArrayNum() end) end
        if not s then pcall(function() s = v.TagName:ToString() end) end
        if not s then pcall(function() s = v.PrimaryAssetType.Name:ToString() .. ":" .. v.PrimaryAssetName:ToString() end) end
    end
    return n .. " (" .. cls .. ") = " .. tostring(s)
end

local function despejar(titulo, obj)
    log("")
    log("== " .. titulo .. ": " .. (ok(obj) and nome(obj) or "não achado"))
    if not ok(obj) then return end
    local c = obj:GetClass()
    local nivel = 0
    while ok(c) and nivel < 6 do
        log(" [classe " .. nome(c) .. "]")
        pcall(function() c:ForEachProperty(function(p) log("   " .. valor(obj, p)) end) end)
        local sup = nil
        pcall(function() sup = c:GetSuperStruct() end)
        if not ok(sup) or nome(sup):find("/Script/CoreUObject") or nome(sup):find("Class /Script/Engine.Actor$") or nome(sup):find("ActorComponent$") then break end
        c = sup; nivel = nivel + 1
    end
end

local item = nil
pcall(function() item = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId({ PrimaryAssetType = { Name = FName("HS3InventoryItemDefinition") }, PrimaryAssetName = FName("ID_DeployableBlind") })) end)
despejar("item da mochila", item)

local tela = (FindAllOf("B_DeployableBlind_C") or {})[1]
despejar("tela no chão", tela)
pcall(function()
    local r = tela:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.ActorComponent"))
    for _, c in ipairs(r) do
        local okg, v = pcall(function() return c:get() end); v = okg and v or c
        if nome(v):find("Placeable") or nome(v):find("Interact") then despejar("componente da tela", v) end
    end
end)

for _, cls in ipairs({ "B_DeployableBlind_Instance_C", "HS3PlaceableItemInstance", "HS3DeployableItemInstance" }) do
    local l = FindAllOf(cls) or {}
    log("")
    log(cls .. ": " .. #l)
    if l[1] then despejar(cls, l[1]) end
end

-- componentes do jogador com cara de "colocar/montar/estruturas"
local pawn = nil
pcall(function() pawn = FindFirstOf("HS3PlayerController"):K2_GetPawn() end)
local pcs = { FindFirstOf("HS3PlayerController"), pawn }
pcall(function() pcs[#pcs + 1] = FindFirstOf("HS3PlayerController").PlayerState end)
for _, dono in ipairs(pcs) do
    if ok(dono) then
        log("")
        log("componentes de " .. nome(dono))
        pcall(function()
            local r = dono:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.ActorComponent"))
            for _, c in ipairs(r) do
                local okg, v = pcall(function() return c:get() end); v = okg and v or c
                local n = nome(v)
                log("  - " .. n)
                if n:find("Place") or n:find("Deploy") or n:find("Blind") or n:find("Structure") then despejar("comp", v) end
            end
        end)
    end
end
log("")
log("fim")
return "ok"
