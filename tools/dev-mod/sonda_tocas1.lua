-- Sonda tocas 1 (14/12): roda o Scripts\tocas.lua uma vez (só leitura no jogo; grava tocas_<mapa>.json).
-- Usada para conferir o módulo sem reiniciar o jogo.
local To = dofile(HS3.dir .. "Scripts\\tocas.lua")
local nivel = "Texas_a"
pcall(function()
    local w = FindFirstOf("World")
    if w and w:IsValid() then nivel = w:GetFName():ToString() end
end)
To.exportar({ DIR = HS3.dir, nivel = nivel, json = HS3.json,
    writeFile = function(p, d) local f = io.open(p, "w"); if f then f:write(d); f:close() end end })
return nivel
