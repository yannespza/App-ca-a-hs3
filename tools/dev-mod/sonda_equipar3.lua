-- Sonda equipar 3 (05/12): mão no chamador de veado (como a tecla 5), procura as habilidades (GameplayAbility) carregadas
-- com nome de chamador/atrativo/uso e as funções de ativar do sistema de habilidades do jogador. Volta a mão ao fim.
-- Não ativa nada. Saída: dev\sonda_equipar3.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_equipar3.txt", "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function inventario()
    local im
    for _, o in ipairs(FindAllOf("HS3InventoryManagerComponent") or {}) do
        pcall(function() if ok(o) and not o:GetFullName():find("Default__") then im = im or o end end)
    end
    return im
end
local im = inventario()
if not ok(im) then p("sem inventário"); gravar(); return "sem inventário" end
local antes = im.CurrentSlotIndex
pcall(function() im:EquipItemInSlot(5, false, false) end)
gravar()
local n = 0
local h
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    if n == 3 then
        local t0 = os.clock()
        local achadas = {}
        ForEachUObject(function(obj)
            local okN, nome = pcall(function() return obj:GetFName():ToString() end)
            if not okN or not nome then return end
            if (nome:find("^GA_") or nome:find("Ability")) and (nome:find("Call") or nome:find("Lure") or nome:find("Use") or nome:find("Equipment"))
                and not nome:find("^Default__") then
                local okC, tipo = pcall(function() return obj:GetClass():GetFName():ToString() end)
                if okC and (tipo == "BlueprintGeneratedClass" or tipo == "Class") then
                    achadas[#achadas + 1] = obj:GetFullName()
                end
            end
        end)
        p(string.format("varredura %.1f s, %d classes:", os.clock() - t0, #achadas))
        for i = 1, math.min(#achadas, 60) do p("  " .. achadas[i]) end
        -- funções de ativar no sistema de habilidades do jogador
        pcall(function()
            local pawn = FindFirstOf("HS3PlayerController").Pawn
            local asc
            for _, c in ipairs(FindAllOf("AbilitySystemComponent") or {}) do
                pcall(function() if ok(c) and c:GetOwner() and (c:GetOwner() == pawn or c:GetOwner():GetFullName():find("PlayerState")) then asc = asc or c end end)
            end
            if not ok(asc) then
                for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
                    pcall(function() if ok(c) and not c:GetFullName():find("Default__") then asc = asc or c end end)
                end
            end
            p("sistema de habilidades:", ok(asc) and asc:GetFullName() or "não achado")
            local cls = asc:GetClass()
            local k = 0
            while ok(cls) and k < 5 do
                local fns = {}
                pcall(function() cls:ForEachFunction(function(f)
                    local fn = f:GetFName():ToString()
                    if fn:find("Activate") or fn:find("InputTag") or fn:find("Ability") and fn:find("Try") then
                        local ps = {}
                        pcall(function() f:ForEachProperty(function(pr)
                            local t = ""
                            pcall(function() t = pr:GetClass():GetFName():ToString():gsub("Property", "") end)
                            ps[#ps + 1] = pr:GetFName():ToString() .. ":" .. t
                        end) end)
                        fns[#fns + 1] = fn .. "(" .. table.concat(ps, " ") .. ")"
                    end
                end) end)
                p("== " .. cls:GetFName():ToString() .. ": " .. table.concat(fns, ", "))
                local sup
                pcall(function() sup = cls:GetSuperStruct() end)
                cls = sup
                k = k + 1
            end
        end)
        gravar()
    elseif n == 5 then
        local m = inventario()
        pcall(function() m:EquipItemInSlot(antes, false, false) end)
        pcall(function() p("mão de volta no espaço", m.CurrentSlotIndex) end)
        gravar()
        _G.HS3_PARAR(h)
    end
end)
return "ok"
