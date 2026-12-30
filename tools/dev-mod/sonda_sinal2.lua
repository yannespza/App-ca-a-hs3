-- 30/12 18h12: o sinal do grito na tela, montado como o do jogo. Passo a passo no arquivo: se fechar, a ultima linha diz onde foi
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local GR = assert(loadfile(HS3.dir .. "Scripts\\grito.lua"))()
local function w(s) local f = io.open(HS3.dir .. "dev\\sinal2.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local pc, pawn = LG.jogador(); local pl = pawn:K2_GetActorLocation()
local m, bicho, esp
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do pcall(function()
    local e = a.SpeciesTag.TagName:ToString(); if e:find("Bird") or e:find("Prairie") or e:find("Rabbit") or a.AnimalBehaviourComp.bIsDead then return end
    local d = LG.distancia(a:K2_GetActorLocation(), pl.X, pl.Y)
    if not m or d < m then m, bicho, esp = d, a, e end
end) end
if not bicho then w("ninguem"); return end
w(string.format("=== %s a %.0f m", esp, m / 100))
local esc = FindFirstOf("VocalizationPingListener"); w("1 escuta " .. tostring(LG.ok(esc)))
local l = bicho:K2_GetActorLocation()
local cls = StaticFindObject("/Script/HS3AnimalsRuntime.VocalizationActor"); w("2 classe " .. tostring(LG.ok(cls)))
local at = LG.criar(pc, "/Script/HS3AnimalsRuntime.VocalizationActor", { X = l.X, Y = l.Y, Z = l.Z + 100 }); w("4 pronto " .. at:GetFullName():sub(-60))
local cd = StaticFindObject("/Script/LyraGame.IndicatorDescriptor"); w("4b " .. tostring(LG.ok(cd)))
local d = StaticConstructObject(StaticFindObject("/Script/LyraGame.IndicatorDescriptor"), esc); w("5 descritor " .. tostring(LG.ok(d)))
d:SetDataObject(esc); w("6")
d:SetSceneComponent(at:K2_GetRootComponent()); w("7 " .. tostring(LG.ok(d.Component)))
d:SetClampToScreen(true); d:SetAllowClippingWithScreenEdge(true); d:SetShowClampToScreenArrow(false)
d:SetHAlign(2); d:SetVAlign(2); d:SetProjectionMode(0); d:SetAutoRemoveWhenIndicatorComponentIsNull(true); w("8")
d.IndicatorWidgetClass = esc.VocalizationWidgetClass; w("9 aparencia")
at:Init(esc, d, 3, bicho, false); w("10 init: bicho " .. tostring(LG.ok(at.Animal)) .. " tipo " .. tostring(at.VocalizationType) .. " vida " .. tostring(at.MaxAliveTime) .. " descritor " .. tostring(LG.ok(at.Descriptor)))
pcall(function() w("   especie " .. at.AnimalType.TagName:ToString()) end)
local n = 0; esc.Actors:ForEach(function() n = n + 1 end); w("11 na lista do jogo: " .. n)
FindFirstOf("LyraIndicatorManagerComponent"):AddIndicator(d); w("12 na tela")
w("grito " .. tostring(select(2, pcall(GR.dar, bicho, esp, m, 1))))
local nome, feito, k = LG.caminho(at), false, 0
LoopInGameThreadWithDelay(1000, function()
    if feito then return end
    k = k + 1
    local vivo = false
    for _, v in ipairs(FindAllOf("VocalizationActor") or {}) do pcall(function() if LG.caminho(v) == nome then vivo = true end end) end
    local q = 0; pcall(function() for _, o in ipairs(FindAllOf("UserWidget") or {}) do local c = o:GetClass():GetFName():ToString(); if c:lower():find("vocal") or c:lower():find("ping") then q = q + 1; if k == 2 then w("   tela: " .. o:GetFullName():sub(1, 160)) end end end end)
    w("s" .. k .. " ator vivo " .. tostring(vivo) .. " telas " .. q)
    if k >= 14 then feito = true; w("fim") end
end)
