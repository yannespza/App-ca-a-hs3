-- 30/12 14h26: refaz a textura do chao em volta do cacador (URuntimeVirtualTextureComponent:Invalidate), so numeros no pedido
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local f = io.open(HS3.dir .. "dev\\refaz.txt", "ab")
local _, pawn = LG.jogador()
local l = pawn:K2_GetActorLocation()
local n = 0
for _, v in ipairs(FindAllOf("RuntimeVirtualTextureComponent") or {}) do
    if LG.ok(v) and v:GetFullName():find("PersistentLevel", 1, true) then
        local t = os.clock()
        local okI, e = pcall(function() v:Invalidate({ Origin = { X = l.X, Y = l.Y, Z = l.Z }, BoxExtent = { X = 6000.0, Y = 6000.0, Z = 20000.0 }, SphereRadius = 21000.0 }, 0) end)
        n = n + 1
        f:write(string.format("%s %s %s %s %.1f ms\n", os.date("%H:%M:%S"), v:GetFullName(), tostring(okI), tostring(e), (os.clock() - t) * 1000))
    end
end
f:write("total " .. n .. "\n"); f:close()
