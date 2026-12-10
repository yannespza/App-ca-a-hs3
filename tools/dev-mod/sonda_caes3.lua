-- Sonda cães 3 (09/12 21h45, usuário: "o app reconheceu os comandos de voz mas nada aconteceu com os cães", logo depois
-- de reabrir o jogo; o mod disse OK). SÓ LEITURA: as habilidades de comando vivas (nome completo = de quem são e em
-- que mapa estão), os cães e o componente de cão do jogador. Saída: dev\sonda_caes3.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
p("sonda_caes3", os.date())
pcall(function() local pc = FindFirstOf("HS3PlayerController"); p("controle:", pc:GetFullName()); p("pawn:", pc.Pawn:GetFullName()) end)
local n = 0
pcall(function()
    for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        if ok(a) then
            local t = "?"
            pcall(function() t = a.CommandTag.TagName:ToString() end)
            if t:find("Callback") or t:find("Heel") then
                n = n + 1
                p("hab " .. n .. ":", t, a:GetFullName())
            end
        end
    end
end)
pcall(function()
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if ok(c) then
            local nome = "?"; pcall(function() nome = c:GetCompanionName():ToString() end)
            p("cão:", nome, "estado=" .. tostring(c.CompanionState), c:GetFullName())
        end
    end
end)
pcall(function() for _, c in ipairs(FindAllOf("HS3PlayerStateComponent_Companion") or {}) do if ok(c) then p("comp cão do jogador:", c:GetFullName()) end end end)
local f = io.open(DIR .. "dev\\sonda_caes3.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return "ok " .. n
