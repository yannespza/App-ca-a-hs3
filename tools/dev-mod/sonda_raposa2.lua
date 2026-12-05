-- Sonda raposa 2 (05/12): os componentes que decidem o caminho (ControllerBehaviourComponent, EcoSimAnimalComp,
-- HS3AnimalCrowdFollowingComponent), com os parâmetros de cada função. Base: Sonda raposa 1 (05/12): SÓ LEITURA. Primeiro passo do estudo "trazer o bicho para a tocaia".
-- Acha a raposa-vermelha mais perto de você e anota o que o jogo deixa mexer no "cérebro" dela:
-- classe do controlador (é AIController?), se usa árvore de comportamento (BrainComponent/Blackboard),
-- estado do caminho, e as funções/campos do bicho, do controlador e do componente de comportamento
-- que falem de mover, alvo, destino, bando, fuga. Não chama nenhuma função que mude nada.
-- Saída: dev\sonda_raposa2.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_raposa2.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local FILTRO = { "Move", "Goto", "GoTo", "Target", "Destin", "Path", "Herd", "Group", "Flee", "Teleport", "Location",
    "Brain", "Blackboard", "Behaviour", "Behavior", "EcoSim", "Zone", "Need", "Leader", "Follow", "Stop", "Wander" }
local function interessa(n)
    for _, k in ipairs(FILTRO) do if n:find(k) then return true end end
    return false
end
-- lista funções e campos da classe e das classes-mãe (até chegar no motor: Actor/Controller/ActorComponent)
local SIMPLES = { IntProperty = true, ByteProperty = true, BoolProperty = true, FloatProperty = true,
    DoubleProperty = true, EnumProperty = true, UInt32Property = true, Int64Property = true }
local PARAR = { Actor = true, Pawn = true, Character = true, Controller = true, ActorComponent = true, Object = true,
    AIController = true, PathFollowingComponent = true, CrowdFollowingComponent = true }
local function listar(rotulo, obj, tudo)
    if not ok(obj) then p(rotulo, ": nil"); return end
    p("== " .. rotulo .. ": " .. obj:GetFullName())
    local cls = obj:GetClass()
    local n = 0
    while cls and cls:IsValid() and n < 8 do
        local nome = cls:GetFName():ToString()
        if PARAR[nome] then p("   (para em " .. nome .. ")"); break end
        local fns, props = {}, {}
        pcall(function() cls:ForEachFunction(function(f)
            local fn = f:GetFName():ToString()
            if tudo or interessa(fn) then
                local ps = {}
                pcall(function() f:ForEachProperty(function(pr)
                    local t = ""
                    pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
                    ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
                end) end)
                fns[#fns + 1] = fn .. "(" .. table.concat(ps, " ") .. ")"
            end
        end) end)
        pcall(function() cls:ForEachProperty(function(pr)
            local pn = pr:GetFName():ToString()
            if tudo or interessa(pn) then
                -- só lê valor de tipo simples ou objeto (regra das sondas); struct, lista e mapa ficam só com o nome
                local tipo = ""
                pcall(function() tipo = pr:GetClass():GetFName():ToString() end)
                if SIMPLES[tipo] then
                    local v
                    pcall(function() v = obj[pn] end)
                    if type(v) == "number" or type(v) == "boolean" then pn = pn .. "=" .. tostring(v) end
                elseif tipo == "ObjectProperty" then
                    pcall(function()
                        local v = obj[pn]
                        pn = pn .. "=<" .. ((v and v:IsValid()) and v:GetClass():GetFName():ToString() or "nil") .. ">"
                    end)
                else
                    pn = pn .. " (" .. tipo:gsub("Property", "") .. ")"
                end
                props[#props + 1] = pn
            end
        end) end)
        p("  classe " .. nome)
        if #fns > 0 then p("    funções: " .. table.concat(fns, ", ")) end
        if #props > 0 then p("    campos: " .. table.concat(props, ", ")) end
        local sup
        pcall(function() sup = cls:GetSuperStruct() end)
        cls = sup
        n = n + 1
    end
end

local eu
pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
if not eu then p("sem jogador (está no menu?)"); gravar(); return "sem jogador" end

local raposa, dRap
local perto = {}
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        local esp = a.SpeciesTag.TagName:ToString()
        local l = a:K2_GetActorLocation()
        local d = math.sqrt((l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2) / 100
        perto[#perto + 1] = { esp = esp, d = d }
        if esp:find("Fox") and (not dRap or d < dRap) then raposa, dRap = a, d end
    end)
end
table.sort(perto, function(x, y) return x.d < y.d end)
p("bichos carregados:", #perto)
for i = 1, math.min(8, #perto) do p(string.format("  %.0f m  %s", perto[i].d, perto[i].esp)) end
if not raposa then p("nenhuma raposa carregada perto de você"); gravar(); return "sem raposa" end

p(string.format("raposa mais perto: %.0f m | id %s | %s", dRap, tostring(raposa.EcoSimCreatureId), raposa.SpeciesTag.TagName:ToString()))
pcall(function()
    local b = raposa.AnimalBehaviourComp
    p("comportamento: estado", tostring(b.BehaviourStateValue), "| alerta", tostring(b.bIsAlerted), "| PathFollowingStatus", tostring(b.PathFollowingStatus))
end)

local ctl
pcall(function() ctl = raposa:GetController() end)
local aiCls = StaticFindObject("/Script/AIModule.AIController")
if ok(ctl) then
    local eAI = false
    pcall(function() eAI = ctl:IsA(aiCls) end)
    p("controlador é AIController:", tostring(eAI))
    pcall(function() p("BrainComponent:", ok(ctl.BrainComponent) and ctl.BrainComponent:GetFullName() or "nil") end)
    pcall(function() p("Blackboard:", ok(ctl.Blackboard) and ctl.Blackboard:GetFullName() or "nil") end)
    pcall(function()
        local pf = ctl:GetPathFollowingComponent()
        if ok(pf) then
            local d = pf:GetPathDestination()
            p("caminho: status", tostring(pf:GetPathFollowingStatus()), "| destino", string.format("%.0f, %.0f", d.X, d.Y))
        end
    end)
    pcall(function() p("MoveStatus:", tostring(ctl:GetMoveStatus())) end)
else
    p("raposa sem controlador")
end

pcall(function() listar("cérebro (ControllerBehaviourComponent)", ctl.ControllerBehaviourComponent, true) end)
pcall(function() listar("EcoSim do bicho", raposa.EcoSimAnimalComp, true) end)
pcall(function() listar("seguidor de caminho", ctl.PathFollowingComponent, true) end)
pcall(function() listar("comportamento", raposa.AnimalBehaviourComp, true) end)
gravar()
return "ok"
