-- Sonda chamado 8 (05/12): a 6 deu false (chamado 2 s depois de equipar). Aqui espera 5 s; tenta por classe com
-- bAllowRemoteActivation=true e, se falhar, pela etiqueta Ability.Type.Action.LureAnimal. Base: sonda chamado 6: TESTE QUE MEXE. Toca o chamador de veado como o jogador:
-- mão no espaço 5 (EquipItemInSlot), 2 s depois TryActivateAbilityByClass(GA_Call_Deer_C) no sistema de habilidades
-- do jogador. Ponto do chamado = onde o jogador estava. Acompanha 60 s (a cada 3 s) os veados que estavam a até 800 m:
-- distância ao ponto, estado, destino do caminho. A mão volta ao espaço de antes aos 45 s.
-- Saída: dev\sonda_chamado8.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_chamado8.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function dist(a, b) return math.sqrt((a.X - b.X) ^ 2 + (a.Y - b.Y) ^ 2) / 100 end
local function inventario()
    local im
    for _, o in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
        pcall(function() if ok(o) and not o:GetFullName():find("Default__") then im = im or o end end)
    end
    return im
end
local function veados()
    local r = {}
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            if a.SpeciesTag.TagName:ToString():find("Deer") then r[a.EcoSimCreatureId] = a end
        end)
    end
    return r
end

local eu
pcall(function() local l = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation(); eu = { X = l.X, Y = l.Y, Z = l.Z } end)
local im = inventario()
if not (eu and ok(im)) then p("sem jogador/inventário"); gravar(); return "sem jogador" end
local antes = im.CurrentSlotIndex

local inicio = {}
for id, a in pairs(veados()) do
    pcall(function()
        local d = dist(a:K2_GetActorLocation(), eu)
        if d <= 800 then inicio[id] = d end
    end)
end
local ids = {}
for id, d in pairs(inicio) do ids[#ids + 1] = id; p(string.format("veado %s a %.0f m", tostring(id), d)) end
table.sort(ids, function(x, y) return inicio[x] < inicio[y] end)
if #ids == 0 then p("nenhum veado a até 800 m: nada a medir"); gravar(); return "sem veado" end

pcall(function() im:EquipItemInSlot(5, false, false) end)
p("mão no chamador de veado; chamado em 5 s")
gravar()

local GA = StaticFindObject("/HS3Weapons/Gear/Callers/Caller_Deer/Data/GA_Call_Deer.GA_Call_Deer_C")
local function asc()
    local s
    for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
        pcall(function() if ok(c) and c:GetFullName():find("PlayerState") then s = s or c end end)
    end
    return s
end

local n = 0
local h
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    if n == 5 then
        local s = asc()
        pcall(function() p("na mão agora:", inventario():GetEquipedItemInstance():GetClass():GetFName():ToString()) end)
        local okA, res = pcall(function() return s:TryActivateAbilityByClass(GA, true) end)
        p("chamado por classe:", tostring(okA), tostring(res), "| habilidade", ok(GA) and "achada" or "NÃO achada")
        if not (okA and res) then
            local okT, resT = pcall(function()
                return s:TryActivateAbilitiesByTag({ GameplayTags = { { TagName = FName("Ability.Type.Action.LureAnimal") } }, ParentTags = {} }, true)
            end)
            p("chamado por etiqueta:", tostring(okT), tostring(resT))
        end
        gravar()
    elseif n > 5 and (n - 5) % 3 == 0 then
        local vs = veados()
        local linhas = {}
        for _, id in ipairs(ids) do
            local a = vs[id]
            if not a then
                linhas[#linhas + 1] = tostring(id) .. ": sumiu"
            else
                pcall(function()
                    local l = a:K2_GetActorLocation()
                    local b = a.AnimalBehaviourComp
                    local txt = string.format("%s: %.0f m (era %.0f) %s", tostring(id), dist(l, eu), inicio[id],
                        b:GetBehaviourStateName():ToString():gsub("^.*::", ""))
                    if b.PathFollowingStatus == 3 then
                        local d = a:GetController():GetPathFollowingComponent():GetPathDestination()
                        if d and (d.X ~= 0 or d.Y ~= 0) then txt = txt .. string.format(" | indo p/ %.0f m do ponto", dist(d, eu)) end
                    end
                    if b.bIsAlerted then txt = txt .. " | ALERTA" end
                    linhas[#linhas + 1] = txt
                end)
            end
        end
        p(string.format("%2d s: ", n - 5) .. table.concat(linhas, " ; "))
        gravar()
    end
    if n == 50 then
        local m = inventario()
        pcall(function() m:EquipItemInSlot(antes, false, false) end)
        p("mão de volta no espaço", tostring(antes))
        gravar()
    end
    if n >= 66 then _G.HS3_PARAR(h) end
end)
return "ok"
