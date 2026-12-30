-- 30/12 12h20: SÓ LEITURA. O que manda num coiote: controlador, comportamentos, tempos e velocidade
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local f = io.open(DIR .. "dev\\cerebro.txt", "wb")
local function w(s) f:write(s .. "\n"); f:flush() end
local function nome(o) local r = "?"; pcall(function() r = o:GetFName():ToString() end); return r end
local function classe(o) local r = "?"; pcall(function() r = o:GetClass():GetFName():ToString() end); return r end
local SIMPLES = { IntProperty = 1, Int64Property = 1, ByteProperty = 1, BoolProperty = 1, FloatProperty = 1, DoubleProperty = 1, EnumProperty = 1, NameProperty = 1, ObjectProperty = 1 }
local function campos(o, ate)
    local c, t = o:GetClass(), {}
    for _ = 1, 12 do
        if not LG.ok(c) then break end
        local n = nome(c)
        if n == ate or n == "Object" or n == "ActorComponent" then break end
        c:ForEachProperty(function(p)
            pcall(function()
                local tp, pn = p:GetClass():GetFName():ToString(), p:GetFName():ToString()
                if not SIMPLES[tp] then t[#t + 1] = pn .. "<" .. tp .. ">"; return end
                local v = o[pn]
                if tp == "NameProperty" then v = v:ToString() elseif tp == "ObjectProperty" then v = LG.ok(v) and (classe(v) .. ":" .. nome(v)) or "nil" end
                t[#t + 1] = pn .. "=" .. tostring(v)
            end)
        end)
        c = c:GetSuperStruct()
    end
    return table.concat(t, "  ")
end
local alvo, md = nil, 1e12
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        if a.SpeciesTag.TagName:ToString():find("Coyote") then
            local l = a:K2_GetActorLocation()
            local d = LG.distancia(l, 65851, -172591)
            if d < md then alvo, md = a, d end
        end
    end)
end
if not alvo then w("sem coiote"); f:close(); return end
w("coiote " .. alvo.EcoSimCreatureId .. " a " .. md / 100 .. " m; " .. classe(alvo))
local ctl = alvo:GetController()
w("controlador " .. classe(ctl) .. " caminho " .. classe(ctl:GetPathFollowingComponent()))
w("--- movimento"); pcall(function() w(campos(alvo.CharacterMovement, "MovementComponent")) end)
w("--- comportamento"); pcall(function() w(campos(alvo.AnimalBehaviourComp)) end)
local cb = ctl.ControllerBehaviourComponent
w("--- controlador do comportamento"); pcall(function() w(campos(cb)) end)
local okP, eP = pcall(function()
    cb.AnimalBehaviourPlanners:ForEach(function(k, v)
        local kk, pl = k:get(), v:get()
        w("== estado " .. tostring(kk) .. " " .. classe(pl) .. ":" .. nome(pl))
        pcall(function()
            pl.AnimalBehaviours:ForEach(function(i, b)
                local o = b:get()
                w("   " .. i .. " " .. classe(o) .. ":" .. nome(o) .. " | " .. campos(o))
            end)
        end)
    end)
end)
w("mapa " .. tostring(okP) .. " " .. tostring(eP))
w("=== fim")
f:close()
