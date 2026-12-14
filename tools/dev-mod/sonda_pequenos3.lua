-- Sonda pequenos 3/4 (14/12): SÓ LEITURA. Lista curta dos coelhos e cães-da-pradaria carregados (id, sexo, idade,
-- peso, genética, toca mais perto) para comparar antes e depois de sair de perto e voltar: o jogo recria os mesmos
-- bichos ou cria outros? Nada é escrito no jogo. Saída: dev\NOME.txt
local NOME = "sonda_pequenos3"
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and o:IsValid() end
local function tag(t) local s = "" pcall(function() s = t.TagName:ToString() end) return s end
local eu
pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
if eu then p(string.format("caçador %.0f %.0f  hora %s", eu.X, eu.Y, os.date("%H:%M:%S"))) end
local cos = {}
for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
    pcall(function() if ok(c) then local d = c:GetOwner(); if ok(d) then cos[d.EcoSimCreatureId] = c end end end)
end
local n = 0
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        if not ok(a) then return end
        local esp = tag(a.SpeciesTag)
        if not (esp:find("Rabbit") or esp:find("PrairieDog") or esp:find("Hare") or esp:find("Bird")) then return end
        local l = a:K2_GetActorLocation()
        local d = eu and math.sqrt((l.X - eu.X) ^ 2 + (l.Y - eu.Y) ^ 2) / 100 or -1
        if d > 800 then return end
        n = n + 1
        local s = string.format("%d|%s|%.0f|%.0f|%.0f", a.EcoSimCreatureId, esp, d, l.X, l.Y)
        local c = cos[a.EcoSimCreatureId]
        if c then pcall(function()
            local i = c.ReplicatedCosmeticInfo
            s = s .. string.format("|sexo=%s|idade=%s|peso=%.3f|gen=%.3f|lend=%s|escala=%.3f", tostring(i.Sex), tostring(i.AgeDays), (i.WeightG or 0) / 1000, c.GeneticScore or -1, tostring(i.LegendaryStatus), i.Scale or -1)
        end) end
        p(s)
    end)
end
p("total", n)
local f = io.open(HS3.dir .. "dev\\" .. NOME .. ".txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
return "ok " .. n
