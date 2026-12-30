-- 30/12: como o jogo escolhe o som dentro do evento do bicho (parametro) e o que o FMOD oferece
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local function w(s) local f = io.open(HS3.dir .. "dev\\grito7.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
for _, cn in ipairs({ "/Script/FMODStudio.FMODBlueprintStatics", "/Script/FMODStudio.FMODAudioComponent", "/Script/FMODStudio.FMODEvent" }) do
    pcall(function()
        local c = StaticFindObject(cn); w("CLASSE " .. cn)
        c:ForEachFunction(function(fn)
            local ps = {}
            pcall(function() fn:ForEachProperty(function(p) ps[#ps + 1] = p:GetFName():ToString() .. ":" .. p:GetClass():GetFName():ToString() end) end)
            w("  " .. fn:GetFName():ToString() .. "(" .. table.concat(ps, ", ") .. ")")
        end)
        c:ForEachProperty(function(p) w("  . " .. p:GetFName():ToString() .. " " .. p:GetClass():GetFName():ToString()) end)
    end)
end
local _, pawn = LG.jogador()
local pl = pawn:K2_GetActorLocation()
local alvo, melhor
for _, c in ipairs(FindAllOf("AnimalContextEffectComponent") or {}) do pcall(function()
    local o = c:GetOwner(); local l = o:K2_GetActorLocation(); local d = LG.distancia(l, pl.X, pl.Y)
    if not melhor or d < melhor then melhor, alvo = d, c end
end) end
w(string.format("perto %.0f m", melhor / 100))
local TAGS = { "Social", "Courting", "Mating", "Territorial" }
local dono = alvo:GetOwner():GetFName():ToString()
local i, feito, quando = 0, false, 0
local nomeC = LG.caminho(alvo)
LoopInGameThreadWithDelay(30, function()
    if feito then return end
    local ok, er = pcall(function()
        if os.clock() - quando > 4 then
            i = i + 1
            if not TAGS[i] then feito = true; w("fim"); return end
            quando = os.clock()
            local c
            for _, x in ipairs(FindAllOf("AnimalContextEffectComponent") or {}) do if LG.caminho(x) == nomeC then c = x end end
            if not c then feito = true; w("sumiu"); return end
            c:CreateAudioEventForAnimalAction({ TagName = FName("AnimEffect.Animals.Call.Calm." .. TAGS[i]) })
            for _, k in ipairs(FindAllOf("FMODAudioComponent") or {}) do pcall(function()
                local n = k:GetFullName(); if not n:find(dono, 1, true) then return end
                w(TAGS[i] .. " " .. n:match("PersistentLevel%.(.+)$"))
                for _, p in ipairs({ "ParameterCache" }) do pcall(function() k[p]:ForEach(function(a, b) w("     " .. p .. " " .. tostring(a:get():ToString()) .. " = " .. tostring(b:get())) end) end) end
                pcall(function() local at = k.AttenuationDetails; w(string.format("     atenua %s %s %s", tostring(at.bOverrideAttenuation), tostring(at.MinimumDistance), tostring(at.MaximumDistance))) end)
                pcall(function() w("     dura " .. tostring(k:GetLength())) end)
                k:GetClass():ForEachProperty(function(p) local nm = p:GetFName():ToString(); local okv, v = pcall(function() return k[nm] end); if i == 1 and okv and type(v) ~= "userdata" then w("     " .. nm .. " = " .. tostring(v)) end end)
            end) end
        end
    end)
    if not ok then feito = true; w("erro " .. tostring(er)) end
end)
