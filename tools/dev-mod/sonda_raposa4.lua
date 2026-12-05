-- Sonda raposa 4 (05/12): a 3 devolveu 0 (falhou) com caminho pela malha de navegação. Aqui: 1) sem projetar na malha;
-- 2) se falhar, sem caminho (linha reta). Mesma raposa, 40 m, 20 s. Base: sonda raposa 3 (05/12): PRIMEIRO TESTE QUE MEXE.
-- Manda a raposa-vermelha mais perto andar 40 m na direção do jogador com a função padrão do motor
-- AIController:MoveToLocation (sem teleporte, sem escrever campo nenhum) e acompanha 30 s, 1 vez por segundo:
-- distância até o alvo, quanto andou, estado do caminho, destino atual (é o nosso ou o cérebro do jogo trocou?).
-- A raposa é procurada de novo a cada segundo pelo EcoSimCreatureId (não guarda o objeto entre ticks).
-- Saída: dev\sonda_raposa4.txt (regravada a cada amostra)
local ARQ = HS3.dir .. "dev\\sonda_raposa4.txt"
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(ARQ, "w")
    if f then f:write(table.concat(out, "\n")); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function dist(a, b) return math.sqrt((a.X - b.X) ^ 2 + (a.Y - b.Y) ^ 2) / 100 end

local eu
pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
if not eu then p("sem jogador"); gravar(); return "sem jogador" end
eu = { X = eu.X, Y = eu.Y, Z = eu.Z }

local function acharRaposa(id)
    local melhor, dm
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            if id then
                if a.EcoSimCreatureId == id then melhor = a end
            elseif a.SpeciesTag.TagName:ToString():find("Fox") then
                local d = dist(a:K2_GetActorLocation(), eu)
                if not dm or d < dm then melhor, dm = a, d end
            end
        end)
    end
    return melhor
end

local raposa = acharRaposa(nil)
if not raposa then p("nenhuma raposa carregada"); gravar(); return "sem raposa" end
local ID = raposa.EcoSimCreatureId
local l0 = raposa:K2_GetActorLocation()
local inicio = { X = l0.X, Y = l0.Y, Z = l0.Z }
local d0 = dist(inicio, eu)
local ux, uy = (eu.X - inicio.X) / (d0 * 100), (eu.Y - inicio.Y) / (d0 * 100)
local alvo = { X = inicio.X + ux * 4000, Y = inicio.Y + uy * 4000, Z = inicio.Z }
p(string.format("raposa id %s a %.0f m de você | alvo: 40 m na sua direção (%.0f, %.0f)", tostring(ID), d0, alvo.X / 100, alvo.Y / 100))

local ctl = raposa:GetController()
if not ok(ctl) then p("sem controlador"); gravar(); return "sem controlador" end
local okM, res
local tentativas = { { "com caminho, sem projetar", true, false }, { "sem caminho (reta)", false, false } }
for _, t in ipairs(tentativas) do
    okM, res = pcall(function()
        return ctl:MoveToLocation(alvo, 150.0, false, t[2], t[3], false, nil, true)
    end)
    local st
    pcall(function() st = ctl:GetMoveStatus() end)
    p("MoveToLocation " .. t[1] .. ":", tostring(okM), tostring(res), "| MoveStatus", tostring(st), "(resultado 0 = falhou, 1 = já estava, 2 = aceito)")
    if okM and res ~= 0 then break end
end
gravar()
if not okM then return "erro" end

local n = 0
local h
h = _G.HS3_LOOP(1000, function()
    n = n + 1
    local a = acharRaposa(ID)
    if not a then
        p(string.format("%2d s: raposa sumiu (descarregou?)", n))
    else
        local l = a:K2_GetActorLocation()
        local linha = string.format("%2d s: andou %.0f m | falta %.0f m p/ alvo", n, dist(l, inicio), dist(l, alvo))
        pcall(function()
            local b = a.AnimalBehaviourComp
            linha = linha .. " | estado " .. tostring(b:GetBehaviourStateName():ToString()) .. " | caminho " .. tostring(b.PathFollowingStatus)
            local pf = a:GetController():GetPathFollowingComponent()
            local d = pf:GetPathDestination()
            if d and (d.X ~= 0 or d.Y ~= 0) then
                linha = linha .. string.format(" | destino a %.0f m do nosso alvo", dist(d, alvo))
            end
        end)
        p(linha)
    end
    gravar()
    if n >= 20 then _G.HS3_PARAR(h) end
end)
return "ok"
