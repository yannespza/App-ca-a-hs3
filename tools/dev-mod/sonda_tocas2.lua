-- Sonda tocas 2 (14/12, conferência): SÓ LEITURA. Quanto custa a leitura das zonas (Scripts\tocas.lua) e se o número
-- da zona (ZoneId) é único. Conta todas as AnimalZoneBase carregadas por classe, as de caça pequena, números repetidos,
-- zonas em (0,0) e o tempo de cada jeito de ler. Saída: dev\sonda_tocas2.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local PEQ = { "Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel" }
local function pequeno(s) for _, k in ipairs(PEQ) do if s and s:find(k) then return true end end return false end
local t0 = os.clock()
local lista = FindAllOf("AnimalZoneBase") or {}
local t1 = os.clock()
local porClasse, ids, repetidos, zeros, peq, total = {}, {}, 0, 0, 0, 0
for _, z in ipairs(lista) do
    pcall(function()
        if not (z ~= nil and z:IsValid()) then return end
        total = total + 1
        local c = z:GetClass():GetFName():ToString()
        local esp = ""
        pcall(function() esp = z.CreatureTag.TagName:ToString() end)
        local ehPeq = pequeno(esp)
        local chave = c .. (ehPeq and " (pequena)" or "")
        porClasse[chave] = (porClasse[chave] or 0) + 1
        local id = tonumber(tostring(z.ZoneId))
        if id then
            if ids[id] then repetidos = repetidos + 1; if repetidos <= 5 then p("  repetido:", id, ids[id], "x", chave) end end
            ids[id] = chave
        end
        if ehPeq then
            peq = peq + 1
            local l = z:K2_GetActorLocation()
            if l.X == 0 and l.Y == 0 then zeros = zeros + 1 end
        end
    end)
end
local t2 = os.clock()
local n = 0
for _, z in ipairs(lista) do pcall(function() if z:IsValid() and tonumber(tostring(z.ZoneId)) then n = n + 1 end end) end
local t3 = os.clock()
p("zonas carregadas:", total, "| de caça pequena:", peq, "| números repetidos:", repetidos, "| pequenas em (0,0):", zeros)
for c, q in pairs(porClasse) do p("  ", c, q) end
p(string.format("tempo: FindAllOf %.1f ms | passada completa (classe+etiqueta) %.1f ms | passada só com o número %.1f ms (%d)",
    (t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000, n))
-- o módulo de verdade, cronometrado (grava tocas_<mapa>.json como sempre)
local okM, e = pcall(function()
    local To = dofile(HS3.dir .. "Scripts\\tocas.lua")
    local nivel = "Texas_a"
    pcall(function() local w = FindFirstOf("World"); if w and w:IsValid() then nivel = w:GetFName():ToString() end end)
    local a = os.clock()
    To.exportar({ DIR = HS3.dir, nivel = nivel, json = HS3.json,
        writeFile = function(pp, d) local f = io.open(pp, "w"); if f then f:write(d); f:close() end end })
    p(string.format("Scripts\\tocas.lua (%s): %.1f ms com gravação", nivel, (os.clock() - a) * 1000))
end)
if not okM then p("tocas.lua erro:", e) end
local f = io.open(HS3.dir .. "dev\\sonda_tocas2.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
return total
