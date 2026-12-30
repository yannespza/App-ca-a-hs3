-- 30/12 18h10: so leitura: como o jogo monta o sinal na tela quando um bicho grita (VocalizationActor + IndicatorDescriptor)
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local function w(s) local f = io.open(HS3.dir .. "dev\\sinal1.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
w("=== inicio")
for _, k in ipairs({ "VocalizationPingListener", "LyraIndicatorManagerComponent" }) do for _, o in ipairs(FindAllOf(k) or {}) do pcall(function() w(k .. ": " .. o:GetFullName()) end) end end
local vistos, t0, feito, q = {}, os.time(), false, 0
local CAMPOS = { "bVisible", "bClampToScreen", "bAllowClippingWithScreenEdge", "bShowClampToScreenArrow", "bOverrideScreenPosition", "bAutoRemoveWhenIndicatorComponentIsNull", "ProjectionMode", "HAlignment", "VAlignment", "Priority" }
LoopInGameThreadWithDelay(500, function()
    if feito then return end
    if os.time() - t0 > 900 or q >= 6 or not LG.jogador() then feito = true; w("fim"); return end
    pcall(function()
        for _, v in ipairs(FindAllOf("VocalizationActor") or {}) do pcall(function()
            local n = v:GetFullName()
            if n:find("Default__") or vistos[n] then return end
            vistos[n] = true; q = q + 1
            w("GRITO " .. n)
            w(string.format("  tipo %s vida %s fator %s escondido %s bicho %s", tostring(v.VocalizationType), tostring(v.MaxAliveTime), tostring(v.AliveTimeFactor), tostring(v.bWasObscuredByTerrain), v.Animal:GetFullName()))
            pcall(function() w("  especie " .. v.AnimalType.TagName:ToString()) end)
            local l, a = v:K2_GetActorLocation(), v.Animal:K2_GetActorLocation()
            w(string.format("  ator em %.0f %.0f %.0f, bicho em %.0f %.0f %.0f", l.X, l.Y, l.Z, a.X, a.Y, a.Z))
            local _, pw = LG.jogador(); local p = pw:K2_GetActorLocation()
            w(string.format("  a %.0f m do cacador", LG.distancia(a, p.X, p.Y) / 100))
            pcall(function() w("  dono " .. v:GetOwner():GetFullName()) end)
            local d = v.Descriptor
            w("  descritor " .. d:GetFullName())
            for _, c in ipairs(CAMPOS) do pcall(function() w("    " .. c .. " = " .. tostring(d[c])) end) end
            pcall(function() w("    dado " .. d.DataObject:GetFullName()) end)
            pcall(function() w("    peca " .. d.Component:GetFullName()) end)
            pcall(function() local o = d.WorldPositionOffset; w(string.format("    mundo %.0f %.0f %.0f", o.X, o.Y, o.Z)) end)
            pcall(function() local o = d.ScreenSpaceOffset; w(string.format("    tela %.0f %.0f", o.X, o.Y)) end)
            pcall(function() local o = d.BoundingBoxAnchor; w(string.format("    ancora %.2f %.2f %.2f", o.X, o.Y, o.Z)) end)
        end) end
    end)
end)
