-- 31/12 12h30: puxar.lua novo (trote até 300 m e caminhada até o comedouro) com o bando de antilocapras do dono, que ronda os 317 m.
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local CD = assert(loadfile(DIR .. "Scripts\\conduzir.lua"))(); CD.usar(LG)
local PX = assert(loadfile(DIR .. "dev\\puxar_novo.lua"))(); PX.usar(LG, CD)
local function w(s) local f = io.open(DIR .. "dev\\sonda_puxar.txt", "ab"); if f then f:write(os.date("%H:%M:%S ") .. s .. "\n"); f:close() end end
local feito, pediu, t0 = false, false, os.clock()
w("=== inicio")
LoopInGameThreadWithDelay(15, function()
    if feito then return end
    local ok, e = pcall(function()
        if not pediu then
            if os.clock() - t0 > 300 then feito = true; w("não começou"); return end
            pediu = PX.pedir({ log = w }, "ali228ad7", { x = -194800.0, y = -350721.3, z = -10737.2, dono = "comedouro ali228ad7" }, "Animals.Types.Pronghorn.American",
                -222000, -335000, { ["17272"] = true, ["17271"] = true, ["17273"] = true })
            return
        end
        PX.quadro()
        if not PX.andando() then feito = true; w("=== fim") end
    end)
    if not ok then feito = true; w("ERRO " .. tostring(e)); PX.parar("erro") end
end)
return "puxar"
