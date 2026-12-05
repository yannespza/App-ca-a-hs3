-- Sonda chamado 1 (05/12, ideia 2 da tocaia: atrair o bando com o próprio sistema de sons do jogo). SÓ LEITURA.
-- 1) Percepção de um veado-de-cauda-branca perto: sentidos configurados (audição? alcance?).
-- 2) Classes do jogo (fora do motor) com nome de chamado/estímulo/barulho/isca: funções com parâmetros.
-- 3) Classe do chamador de veado, se estiver carregada.
-- Uma passada só pelas classes carregadas (pode dar um engasgo curto). Saída: dev\sonda_chamado1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado1.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local SIMPLES = { IntProperty = true, ByteProperty = true, BoolProperty = true, FloatProperty = true,
    DoubleProperty = true, EnumProperty = true }

local function funcoes(cls, filtro)
    local fns = {}
    pcall(function() cls:ForEachFunction(function(f)
        local fn = f:GetFName():ToString()
        if not filtro or fn:find(filtro) then
            local ps = {}
            pcall(function() f:ForEachProperty(function(pr)
                local t = ""
                pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
                ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
            end) end)
            fns[#fns + 1] = fn .. "(" .. table.concat(ps, " ") .. ")"
        end
    end) end)
    return fns
end
local function campos(obj)
    local cs = {}
    pcall(function() obj:GetClass():ForEachProperty(function(pr)
        local pn = pr:GetFName():ToString()
        local tipo = ""
        pcall(function() tipo = pr:GetClass():GetFName():ToString() end)
        if SIMPLES[tipo] then
            pcall(function() local v = obj[pn]; if type(v) == "number" or type(v) == "boolean" then pn = pn .. "=" .. tostring(v) end end)
        else
            pn = pn .. " (" .. tipo:gsub("Property", "") .. ")"
        end
        cs[#cs + 1] = pn
    end) end)
    return cs
end

-- 1) percepção do veado mais perto
local eu
pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
local veado, dv
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        if a.SpeciesTag.TagName:ToString():find("Deer") then
            local l = a:K2_GetActorLocation()
            local d = math.sqrt((l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2) / 100
            if not dv or d < dv then veado, dv = a, d end
        end
    end)
end
if ok(veado) then
    p(string.format("veado mais perto: %.0f m | %s | id %s", dv, veado.SpeciesTag.TagName:ToString(), tostring(veado.EcoSimCreatureId)))
    pcall(function()
        local per = veado:GetController().PerceptionComponent
        p("percepção:", per:GetFullName())
        p("  campos:", table.concat(campos(per), ", "))
        local n = 0
        per.SensesConfig:ForEach(function(_, e)
            local s = e:get()
            n = n + 1
            if ok(s) then p("  sentido " .. n .. ": " .. s:GetClass():GetFName():ToString() .. " | " .. table.concat(campos(s), ", ")) end
        end)
        if n == 0 then p("  nenhum sentido configurado") end
    end)
else
    p("nenhum veado carregado")
end

-- 2) classes do jogo com nome de chamado/estímulo/barulho
local CHAVES = { "Stimul", "Caller", "Lure", "Noise", "Attract", "Decoy", "Scent", "Hearing", "Disturb", "Call" }
local vistos = 0
for _, tipo in ipairs({ "Class", "BlueprintGeneratedClass" }) do
    local lista = {}
    pcall(function() lista = FindAllOf(tipo) or {} end)
    p("== " .. tipo .. ": " .. #lista .. " carregadas")
    for _, c in ipairs(lista) do
        pcall(function()
            local nome = c:GetFName():ToString()
            local full = c:GetFullName()
            if full:find("/Script/Engine%.") or full:find("/Script/CoreUObject") or full:find("/Script/UMG") or full:find("Default__") then return end
            for _, k in ipairs(CHAVES) do
                if nome:find(k) then
                    vistos = vistos + 1
                    if vistos <= 60 then
                        local fns = funcoes(c)
                        p("  " .. full:gsub("^%S+ ", ""))
                        if #fns > 0 then p("     " .. table.concat(fns, ", "):sub(1, 1500)) end
                    end
                    return
                end
            end
        end)
    end
end
p("classes achadas:", vistos)
gravar()
return "ok"
