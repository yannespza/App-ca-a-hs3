-- Sonda chamado 3 (05/12): igual à 2, mas sem precisar do chamador na mão (usuário fora de casa): acha a CLASSE
-- B_CallerInstance_Deer_C já carregada (StaticFindObject, sem carregar nada) e lista pelo objeto modelo (Default__).
-- Base: sonda chamado 2: com o chamador de veado NA MÃO, lista o objeto do chamador
-- (HS3InventoryManagerComponent.EquippedInstance): classes até o C++, todas as funções com parâmetros e os campos.
-- Procura uma função do jogo que faça o "chamado" num ponto (para o mod chamar no ponto da tocaia).
-- A sonda chamado 1 mostrou: a percepção dos bichos só tem visão (AISenseConfig_Sight, 390 m); audição não é pelo motor.
-- Saída: dev\sonda_chamado3.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado3.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local SIMPLES = { IntProperty = true, ByteProperty = true, BoolProperty = true, FloatProperty = true,
    DoubleProperty = true, EnumProperty = true }
local PARAR = { Object = true, Actor = true, ActorComponent = true }

local function listar(rotulo, obj)
    if not ok(obj) then p(rotulo .. ": nil"); return end
    p("== " .. rotulo .. ": " .. obj:GetFullName())
    local cls = obj:GetClass()
    local n = 0
    while cls and cls:IsValid() and n < 10 do
        local nome = cls:GetFName():ToString()
        if PARAR[nome] then p("   (para em " .. nome .. ")"); break end
        local cfull = ""
        pcall(function() cfull = cls:GetFullName() end)
        p("  classe " .. cfull)
        local fns, cs = {}, {}
        pcall(function() cls:ForEachFunction(function(f)
            local ps = {}
            pcall(function() f:ForEachProperty(function(pr)
                local t = ""
                pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
                ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
            end) end)
            fns[#fns + 1] = f:GetFName():ToString() .. "(" .. table.concat(ps, " ") .. ")"
        end) end)
        pcall(function() cls:ForEachProperty(function(pr)
            local pn = pr:GetFName():ToString()
            local tipo = ""
            pcall(function() tipo = pr:GetClass():GetFName():ToString() end)
            if SIMPLES[tipo] then
                pcall(function() local v = obj[pn]; if type(v) == "number" or type(v) == "boolean" then pn = pn .. "=" .. tostring(v) end end)
            elseif tipo == "ObjectProperty" then
                pcall(function() local v = obj[pn]; pn = pn .. "=<" .. (ok(v) and v:GetClass():GetFName():ToString() or "nil") .. ">" end)
            else
                pn = pn .. " (" .. tipo:gsub("Property", "") .. ")"
            end
            cs[#cs + 1] = pn
        end) end)
        if #fns > 0 then p("    funções: " .. table.concat(fns, ", ")) end
        if #cs > 0 then p("    campos: " .. table.concat(cs, ", ")) end
        local sup
        pcall(function() sup = cls:GetSuperStruct() end)
        cls = sup
        n = n + 1
    end
end

local CAMINHOS = {
    "/HS3Weapons/Gear/Callers/Caller_Deer/Data/B_CallerInstance_Deer.B_CallerInstance_Deer_C",
    "/HS3Weapons/Gear/Callers/Caller_Predator/Data/B_CallerInstance_Predator.B_CallerInstance_Predator_C",
}
local inst
for _, c in ipairs(CAMINHOS) do
    local cls
    pcall(function() cls = StaticFindObject(c) end)
    p("classe " .. c .. ": " .. (ok(cls) and "carregada" or "não carregada"))
    if ok(cls) and not inst then
        pcall(function() inst = cls:GetCDO() end)
        if not ok(inst) then
            local cdo = c:gsub("%.([%w_]+)$", ".Default__%1")
            pcall(function() inst = StaticFindObject(cdo) end)
        end
    end
end
if not ok(inst) then
    -- outra chance: um objeto já existente dessa classe
    pcall(function() inst = FindFirstOf("B_CallerInstance_Deer_C") end)
end
if not ok(inst) then p("chamador não está na memória"); gravar(); return "não carregado" end
listar("chamador (modelo)", inst)
gravar()
return "ok"
