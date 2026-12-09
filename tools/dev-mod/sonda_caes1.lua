-- Sonda cães 1 (09/12, atualização Advanced Dogs; usuário: "acessar o jogo de novo com o app aberto e conferir tudo de
-- dentro"). SÓ LEITURA: quantos cães em campo (até 3 agora), nome, raça, estado, energia, ferimento e posição de cada um;
-- quantos equipados; comandos dos cães atuais (GetAbilitiesForCurrentCompanions) e as tags de cada habilidade;
-- configurações do cão (números simples do CompanionSettings: energia, alcance...).
-- Saída: dev\sonda_caes1.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function vivo(o) return ok(o) and not o:GetFullName():find("Default__", 1, true) end

p("sonda_caes1", os.date())

-- 1) cães em campo
local n = 0
pcall(function()
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if vivo(c) then
            n = n + 1
            local linha = { "cão " .. n .. ":" }
            pcall(function() linha[#linha + 1] = "nome=" .. c:GetCompanionName():ToString() end)
            pcall(function() linha[#linha + 1] = "raça=" .. c.CompanionBreed.TagName:ToString() end)
            pcall(function() linha[#linha + 1] = "estado=" .. tostring(c.CompanionState) end)
            pcall(function() linha[#linha + 1] = "energia=" .. string.format("%.3f", c.CompanionEnergy) end)
            pcall(function()
                local b = c.CompanionBehaviourComponent
                if ok(b) then
                    linha[#linha + 1] = "ferimento=" .. tostring(b.CompanionInjury)
                    linha[#linha + 1] = "na_boca=" .. tostring(b.bIsHoldingObjectInMouth)
                    linha[#linha + 1] = "acuando=" .. tostring(b.BayingState)
                end
            end)
            pcall(function() local t = c:K2_GetActorLocation(); linha[#linha + 1] = string.format("pos=%.0f,%.0f,%.0f", t.X, t.Y, t.Z) end)
            pcall(function() linha[#linha + 1] = "classe=" .. c:GetClass():GetFName():ToString() end)
            pcall(function() linha[#linha + 1] = "obj=" .. c:GetFName():ToString() end)
            p(table.concat(linha, " "))
        end
    end
end)
p("cães em campo (pawns):", n)

-- 2) componente do jogador: quantos equipados/em campo, índice de cada cão, comandos dos cães atuais
pcall(function()
    for _, comp in ipairs(FindAllOf("HS3PlayerStateComponent_Companion") or {}) do
        if vivo(comp) then
            pcall(function() p("equipados:", comp:GetNumEquippedCompanions()) end)
            pcall(function() p("em campo:", comp:GetNumSpawnedCompanions()) end)
            pcall(function() p("último comando pedido:", comp.LastPlayerRequestedCommand.TagName:ToString()) end)
            pcall(function()
                local s = comp.CompanionSettings
                if ok(s) then
                    p("CompanionSettings:", s:GetFullName())
                    local c = s:GetClass()
                    c:ForEachProperty(function(pr)
                        local cls = pr:GetClass():GetFName():ToString()
                        if cls == "FloatProperty" or cls == "IntProperty" or cls == "BoolProperty" or cls == "DoubleProperty" or cls == "ByteProperty" then
                            local nome = pr:GetFName():ToString()
                            local v; pcall(function() v = s[nome] end)
                            p("  " .. nome .. " = " .. tostring(v))
                        end
                    end)
                end
            end)
        end
    end
end)

-- 3) habilidades de comando vivas (como o mod já faz) e se são do objeto modelo
pcall(function()
    local vistos = {}
    for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        if ok(a) then
            local t = "?"
            pcall(function() t = a.CommandTag.TagName:ToString() end)
            local cdo = a:GetFullName():find("Default__", 1, true) and "modelo" or "viva"
            local k = t .. "|" .. cdo .. "|" .. a:GetClass():GetFName():ToString()
            if not vistos[k] then vistos[k] = true; p("habilidade:", t, cdo, a:GetClass():GetFName():ToString()) end
        end
    end
end)

local f = io.open(DIR .. "dev\\sonda_caes1.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return "ok " .. n .. " cães"
