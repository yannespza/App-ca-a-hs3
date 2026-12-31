-- 31/12 12h42 (dono: "pelo menos 15min ali comendo"): de longe, o bando foi embora 3 min depois de chegar. Traz de volta e chama a cada 60 s (e não a
-- cada 240 s) por 16 min: ele fica?
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local CD = assert(loadfile(DIR .. "Scripts\\conduzir.lua"))(); CD.usar(LG)
local PX = assert(loadfile(DIR .. "dev\\puxar_novo.lua"))(); PX.usar(LG, CD)
local CM = assert(loadfile(DIR .. "Scripts\\comedouro.lua"))()
local function w(s) local f = io.open(DIR .. "dev\\sonda_visita.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local ctx = { DIR = DIR, LG = LG, log = w }
local B = { x = -194800.0, y = -350721.3, z = -10737.2, dono = "comedouro ali228ad7" }
local feito, pediu, t0, chegou, em, n = false, false, os.clock(), nil, 0, 0
w("=== inicio")
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    local ok, e = pcall(function()
        if not pediu then
            if os.clock() - t0 > 300 then feito = true; w("não começou"); return end
            pediu = PX.pedir(ctx, "ali228ad7", B, "Animals.Types.Pronghorn.American", -200000, -340000, { ["17272"] = true, ["17271"] = true, ["17273"] = true })
            return
        end
        if PX.andando() then PX.quadro(); return end
        if not chegou then chegou = os.clock() end
        if os.clock() - chegou > 960 then feito = true; w("=== fim, " .. n .. " chamadas"); return end
        if os.clock() < em then return end
        local pawn = FindFirstOf("HS3PlayerController").Pawn
        if LG.distancia(pawn:K2_GetActorLocation(), B.x, B.y) < 100000 then feito = true; w("caçador perto"); return end
        local a = os.clock()
        local foi, err = CM.chamada(B, "Animals.Types.Pronghorn.American", 200, ctx, pawn, 90.0)
        n = n + 1
        w(string.format("chamada %s %s %.0f ms", tostring(foi), tostring(err), (os.clock() - a) * 1000))
        em = os.clock() + (foi and 60 or 3)
    end)
    if not ok then feito = true; w("ERRO " .. tostring(e)); PX.parar("erro") end
end)
return "visita"
