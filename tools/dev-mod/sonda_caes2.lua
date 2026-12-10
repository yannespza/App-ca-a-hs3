-- Sonda cães 2 (09/12 21h, usuário: "Faltou um comando: Examina... aparece EXAMINE. Posso dar o comando e vc lê no jogo").
-- SÓ LEITURA. Depois do jogador dar EXAMINE na roda: último comando pedido, o que cada cão está fazendo (tags e
-- estados do CompanionBehaviourComponent) e as habilidades/classes com "Examin" no nome.
-- Saída: dev\sonda_caes2.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function vivo(o) return ok(o) and not o:GetFullName():find("Default__", 1, true) end

p("sonda_caes2", os.date())

-- 1) último comando pedido e comandos possíveis agora
pcall(function()
    for _, comp in ipairs(FindAllOf("HS3PlayerStateComponent_Companion") or {}) do
        if vivo(comp) then
            pcall(function() p("último comando pedido:", comp.LastPlayerRequestedCommand.TagName:ToString()) end)
        end
    end
end)

-- 2) cada cão: estado e tudo que for tag, enum, byte ou bool no comportamento
local function despeja(obj, pref)
    pcall(function()
        obj:GetClass():ForEachProperty(function(pr)
            local cls = pr:GetClass():GetFName():ToString()
            local nome = pr:GetFName():ToString()
            if cls == "BoolProperty" or cls == "ByteProperty" or cls == "EnumProperty" or cls == "IntProperty" then
                local v; pcall(function() v = obj[nome] end)
                p(pref .. nome .. " = " .. tostring(v))
            elseif cls == "StructProperty" then
                local v; pcall(function() v = obj[nome].TagName:ToString() end)
                if v and v ~= "" and v ~= "None" then p(pref .. nome .. " (tag) = " .. v) end
            end
        end)
    end)
end
local n = 0
pcall(function()
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if vivo(c) then
            n = n + 1
            local nome, raca = "?", "?"
            pcall(function() nome = c:GetCompanionName():ToString() end)
            pcall(function() raca = c.CompanionBreed.TagName:ToString() end)
            p("cão " .. n .. ": " .. nome .. " " .. raca .. " estado=" .. tostring(c.CompanionState) .. " obj=" .. c:GetFName():ToString())
            pcall(function() if ok(c.CompanionBehaviourComponent) then despeja(c.CompanionBehaviourComponent, "   comp.") end end)
        end
    end
end)

-- 3) habilidades de comando vivas (tag e classe)
pcall(function()
    local vistos = {}
    for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        if ok(a) then
            local t = "?"
            pcall(function() t = a.CommandTag.TagName:ToString() end)
            local k = t .. "|" .. a:GetClass():GetFName():ToString()
            if not vistos[k] then vistos[k] = true; p("habilidade:", t, a:GetClass():GetFName():ToString(), a:GetFullName():find("Default__", 1, true) and "modelo" or "viva") end
        end
    end
end)

-- 4) qualquer habilidade (GameplayAbility) ou classe com Examin/Inspect/Investig/Search no nome
pcall(function()
    local vistos = {}
    for _, a in ipairs(FindAllOf("GameplayAbility") or {}) do
        if ok(a) then
            local cn = a:GetClass():GetFName():ToString()
            local low = cn:lower()
            if (low:find("examin") or low:find("inspect") or low:find("investig") or low:find("search") or low:find("companion")) and not vistos[cn] then
                vistos[cn] = true
                local t = ""
                pcall(function() t = a.CommandTag.TagName:ToString() end)
                p("ability:", cn, t, a:GetFullName():find("Default__", 1, true) and "modelo" or "viva")
            end
        end
    end
end)
pcall(function()
    local k = 0
    for _, c in ipairs(FindAllOf("BlueprintGeneratedClass") or {}) do
        if ok(c) then
            local nm = c:GetFName():ToString()
            local low = nm:lower()
            if low:find("examin") or low:find("inspect") or low:find("investig") then
                k = k + 1; if k <= 40 then p("classe:", c:GetFullName()) end
            end
        end
    end
    p("classes com examin/inspect/investig:", k)
end)

local f = io.open(DIR .. "dev\\sonda_caes2.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return "ok " .. n .. " cães"
