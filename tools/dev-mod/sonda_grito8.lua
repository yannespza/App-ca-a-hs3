-- 30/12: grito de longe: som do proprio bicho, preso nele, com alcance aumentado. Quanto dura cada tipo em cada especie?
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local function w(s) local f = io.open(HS3.dir .. "dev\\grito8.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local _, pawn = LG.jogador()
local pl = pawn:K2_GetActorLocation()
local por = {}
for _, c in ipairs(FindAllOf("AnimalContextEffectComponent") or {}) do pcall(function()
    local a = c:GetOwner(); local e = a.SpeciesTag.TagName:ToString(); local l = a:K2_GetActorLocation(); local d = LG.distancia(l, pl.X, pl.Y)
    if e:find("Bird") then return end
    if not por[e] or d < por[e].d then por[e] = { e = e, d = d, nome = LG.caminho(a) } end
end) end
local G = {}; for _, v in pairs(por) do G[#G + 1] = v end
table.sort(G, function(a, b) return a.d < b.d end)
local T = {}
for _, g in ipairs(G) do for _, p in ipairs({ 6, 3, 5, 7 }) do T[#T + 1] = { g = g, p = p } end end
local FS = StaticFindObject("/Script/FMODStudio.Default__FMODBlueprintStatics")
w("=== " .. #G .. " especies, FMOD " .. tostring(LG.ok(FS)))
local i, t, nomeC, feito, ate = 0, 0, nil, false, 0
LoopInGameThreadWithDelay(50, function()
    if feito then return end
    local ok, er = pcall(function()
        local agora = os.clock()
        if nomeC then
            local toca = false
            for _, k in ipairs(FindAllOf("FMODAudioComponent") or {}) do pcall(function() if k:GetFullName() == nomeC then toca = k:IsPlaying() end end) end
            if toca and agora - t < 8 then return end
            local x = T[i]
            w(string.format("%s tipo %d a %.0f m: durou %.2f s", x.g.e, x.p, x.g.d / 100, agora - t))
            nomeC, ate = nil, agora + 1
        end
        if agora < ate then return end
        i = i + 1
        local x = T[i]
        if not x or not LG.jogador() then feito = true; w("fim"); return end
        local a = LG.ator(x.g.nome)
        if not a then return end
        local ev
        for _, c in ipairs(FindAllOf("AnimalContextEffectComponent") or {}) do pcall(function() if LG.caminho(c:GetOwner()) == x.g.nome then ev = c.StateComponent.Event end end) end
        if not ev then w(x.g.e .. " sem evento"); return end
        local k = FS:PlayEventAttached(ev, a:K2_GetRootComponent(), FName("None"), { X = 0, Y = 0, Z = 100 }, 0, true, false, true)
        if not LG.ok(k) then w("nao criou"); return end
        local d = x.g.d / 100
        k.AttenuationDetails.bOverrideAttenuation = true
        k.AttenuationDetails.MinimumDistance = d / 4
        k.AttenuationDetails.MaximumDistance = d * 3
        k:SetParameter(FName("AnimalAction"), x.p + 0.0)
        k:Play()
        t, nomeC = agora, k:GetFullName()
        if x.p == 6 then w(string.format("  %s | atenua %s %.0f %.0f", ev:GetFullName():match("([^%.]+)$"), tostring(k.AttenuationDetails.bOverrideAttenuation), k.AttenuationDetails.MinimumDistance, k.AttenuationDetails.MaximumDistance)) end
    end)
    if not ok then feito = true; w("erro " .. tostring(er)) end
end)
