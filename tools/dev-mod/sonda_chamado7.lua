-- Sonda chamado 7 (05/12): SÓ LEITURA. Por que TryActivateAbilityByClass(GA_Call_Deer_C) deu false?
-- Lê do modelo da habilidade (Default__GA_Call_Deer_C) os campos simples e as etiquetas exigidas/bloqueadoras,
-- e as etiquetas que o jogador tem agora (andando na patrulha). Saída: dev\sonda_chamado7.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado7.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local SIMPLES = { IntProperty = true, ByteProperty = true, BoolProperty = true, FloatProperty = true, DoubleProperty = true, EnumProperty = true }
local function etiquetas(cont)
    local r = {}
    pcall(function() cont.GameplayTags:ForEach(function(_, t) r[#r + 1] = t:get().TagName:ToString() end) end)
    return table.concat(r, ", ")
end
local cdo = StaticFindObject("/HS3Weapons/Gear/Callers/Caller_Deer/Data/GA_Call_Deer.Default__GA_Call_Deer_C")
if not ok(cdo) then p("modelo da habilidade não achado"); gravar(); return "sem modelo" end
local cls = cdo:GetClass()
local k = 0
while ok(cls) and k < 8 do
    local nome = cls:GetFName():ToString()
    if nome == "Object" then break end
    local cs = {}
    pcall(function() cls:ForEachProperty(function(pr)
        local pn = pr:GetFName():ToString()
        local tipo = ""
        pcall(function() tipo = pr:GetClass():GetFName():ToString() end)
        if SIMPLES[tipo] then
            pcall(function() local v = cdo[pn]; if type(v) == "number" or type(v) == "boolean" then pn = pn .. "=" .. tostring(v) end end)
            cs[#cs + 1] = pn
        elseif tipo == "StructProperty" and (pn:find("Tags") or pn:find("Tag$")) then
            local e = etiquetas(cdo[pn])
            cs[#cs + 1] = pn .. "=[" .. e .. "]"
        elseif tipo == "ObjectProperty" or tipo == "ClassProperty" then
            pcall(function() local v = cdo[pn]; pn = pn .. "=<" .. (ok(v) and v:GetFName():ToString() or "nil") .. ">" end)
            cs[#cs + 1] = pn
        end
    end) end)
    p("== " .. nome .. ": " .. table.concat(cs, ", "))
    local sup
    pcall(function() sup = cls:GetSuperStruct() end)
    cls = sup
    k = k + 1
end
-- etiquetas do jogador agora
pcall(function()
    local s
    for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
        pcall(function() if ok(c) and c:GetFullName():find("PlayerState") then s = s or c end end)
    end
    local cont = {}
    pcall(function()
        local tags = s:GetOwnedGameplayTags()
        p("etiquetas do jogador agora: " .. etiquetas(tags))
    end)
    if #cont == 0 then
        pcall(function() p("etiquetas (Minimal):", etiquetas(s.MinimalReplicationTags.Tags)) end)
    end
end)
gravar()
return "ok"
