-- Sonda bandos 4 (06/12): SÓ LEITURA. Valores do EcoSimSettings (até onde o jogo cria os bichos como atores:
-- ingress/egress, limite de criaturas) e quantos bichos-ator existem agora. Saída: dev\sonda_bandos4.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function ok(o) return o ~= nil and o:IsValid() end
local alvos = { "/Script/EcoSim.Default__EcoSimSettings", "/Script/HS3AnimalsRuntime.Default__HS3AnimalSettings" }
for _, caminho in ipairs(alvos) do
    local o = StaticFindObject(caminho)
    p("== " .. caminho .. (ok(o) and "" or " (não achado)"))
    if ok(o) then
        pcall(function()
            o:GetClass():ForEachProperty(function(pr)
                local n = pr:GetFName():ToString()
                local t = pr:GetClass():GetFName():ToString()
                local v = "?"
                pcall(function()
                    local x = o[n]
                    if type(x) == "number" or type(x) == "boolean" then v = tostring(x)
                    elseif type(x) == "userdata" then
                        pcall(function() v = x:ToString() end)
                        if v == "?" then pcall(function() v = "num=" .. tostring(x:GetArrayNum()) end) end
                    end
                end)
                p("  " .. n .. ":" .. t .. " = " .. v)
            end)
        end)
    end
end
local n, maisLonge = 0, 0
local eu
pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    if ok(a) and not a:GetFullName():find("Default__") then
        n = n + 1
        pcall(function()
            local l = a:K2_GetActorLocation()
            local d = math.sqrt((l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2) / 100
            if d > maisLonge then maisLonge = d end
        end)
    end
end
p("bichos-ator agora: " .. n .. " · mais longe: " .. string.format("%.0f m", maisLonge))
local f = io.open(HS3.dir .. "dev\\sonda_bandos4.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
return n .. " atores"
