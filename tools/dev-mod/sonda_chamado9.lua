-- Sonda chamado 9 (05/12, usuário: "Faça isso. Mas a raposa usa o chamador de predador"): TESTE QUE MEXE.
-- Chamador de predador (espaço 7) na mão; 5 s depois sobe DetectionRadiusMeter do chamador NA MÃO para 1500 (campo
-- float do objeto em uso, não é soft) e toca GA_Call_Predator_C; repete aos 35 s e 65 s (3 chamados). Acompanha por
-- 100 s, a cada 5 s, raposa/predadores carregados (inclusive os que entrarem nos ~800 m depois): distância ao ponto do
-- último chamado. Mão volta ao espaço de antes no fim. Também lê as espécies (AnimalTags) do chamador de predador.
-- Saída: dev\sonda_chamado9.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado9.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function dist(a, b) return math.sqrt((a.X - b.X) ^ 2 + (a.Y - b.Y) ^ 2) / 100 end
local ESPACO, RAIO = 7, 1500.0
local ALVOS = { "Fox", "Bobcat", "Cougar", "Lynx", "Bear", "Coyote", "Wolf" }
local function inventario()
    local im
    for _, o in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
        pcall(function() if ok(o) and not o:GetFullName():find("Default__") then im = im or o end end)
    end
    return im
end
local function asc()
    local s
    for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
        pcall(function() if ok(c) and c:GetFullName():find("PlayerState") then s = s or c end end)
    end
    return s
end
local function jogador()
    local r
    pcall(function() local l = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation(); r = { X = l.X, Y = l.Y, Z = l.Z } end)
    return r
end
local function predadores()
    local r = {}
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            local e = a.SpeciesTag.TagName:ToString()
            for _, k in ipairs(ALVOS) do
                if e:find(k) then r[#r + 1] = { a = a, id = a.EcoSimCreatureId, esp = e:gsub("^Animals%.Types%.", "") }; return end
            end
        end)
    end
    return r
end

-- espécies do chamador de predador
pcall(function()
    local cdo = StaticFindObject("/HS3Weapons/Gear/Callers/Caller_Predator/Data/B_CallerInstance_Predator.Default__B_CallerInstance_Predator_C")
    local t = {}
    cdo.AnimalTags.GameplayTags:ForEach(function(_, g) t[#t + 1] = g:get().TagName:ToString() end)
    p("espécies do chamador de predador: " .. table.concat(t, ", "))
end)

local im = inventario()
local eu = jogador()
if not (ok(im) and eu) then p("sem inventário/jogador"); gravar(); return "sem jogador" end
local antes = im.CurrentSlotIndex
for _, x in ipairs(predadores()) do
    pcall(function() p(string.format("início: %s %s a %.0f m", x.esp, tostring(x.id), dist(x.a:K2_GetActorLocation(), eu))) end)
end
pcall(function() im:EquipItemInSlot(ESPACO, false, false) end)
p("mão no chamador de predador (espaço " .. ESPACO .. ")")
gravar()

local GA = StaticFindObject("/HS3Weapons/Gear/Callers/Caller_Predator/Data/GA_Call_Predator.GA_Call_Predator_C")
local ponto
local function chamar(rotulo)
    local m = inventario()
    pcall(function()
        local inst = m:GetEquipedItemInstance()
        local cls = inst:GetClass():GetFName():ToString()
        if not cls:find("Caller") then
            -- GetEquipedItemInstance devolve o item do inventário; o objeto do chamador é o EquippedInstance
            inst = m.EquippedInstance
        end
        local velho = inst.DetectionRadiusMeter
        inst.DetectionRadiusMeter = RAIO
        p(rotulo .. ": alcance " .. tostring(velho) .. " -> " .. tostring(inst.DetectionRadiusMeter) .. " (" .. inst:GetClass():GetFName():ToString() .. ")")
    end)
    ponto = jogador()
    local okA, res = pcall(function() return asc():TryActivateAbilityByClass(GA, true) end)
    p(rotulo .. ": chamado " .. tostring(okA) .. " " .. tostring(res) .. string.format(" | ponto %.0f, %.0f", ponto.X / 100, ponto.Y / 100))
    gravar()
end

local n = 0
local h
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    if n == 5 then chamar("chamado 1")
    elseif n == 35 then chamar("chamado 2")
    elseif n == 65 then chamar("chamado 3")
    end
    if n > 5 and n % 5 == 0 and ponto then
        local eu2 = jogador()
        local linhas = {}
        for _, x in ipairs(predadores()) do
            pcall(function()
                local l = x.a:K2_GetActorLocation()
                local b = x.a.AnimalBehaviourComp
                local txt = string.format("%s %s %.0f m", x.esp, tostring(x.id), dist(l, ponto))
                if b.PathFollowingStatus == 3 then
                    local d = x.a:GetController():GetPathFollowingComponent():GetPathDestination()
                    if d and (d.X ~= 0 or d.Y ~= 0) then txt = txt .. string.format(" (indo p/ %.0f m)", dist(d, ponto)) end
                end
                if b.bIsAlerted then txt = txt .. " ALERTA" end
                linhas[#linhas + 1] = txt
            end)
        end
        p(string.format("%3d s (jogador a %.0f m do ponto): ", n - 5, eu2 and dist(eu2, ponto) or -1) .. table.concat(linhas, " ; "))
        gravar()
    end
    if n >= 105 then
        local m = inventario()
        pcall(function() m:EquipItemInSlot(antes, false, false) end)
        p("mão de volta no espaço", tostring(antes))
        gravar()
        _G.HS3_PARAR(h)
    end
end)
return "ok"
