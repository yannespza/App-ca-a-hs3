-- Sonda (só leitura): comandos do cão. Quais habilidades de comando existem, a tag de cada uma, se o jogo
-- deixa usar agora e por quê; tags do jogador (o que bloqueia dentro da estrutura); ações de zona que desligam
-- comandos. Saída em dev\sonda_cao.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and o:IsValid() end
local function tag(t) local r = "?"; pcall(function() r = t.TagName:ToString() end); return r end
local function txt(t) local r = "?"; pcall(function() r = t:ToString() end); return r end

local pc = FindFirstOf("HS3PlayerController")
local pawn = ok(pc) and pc.Pawn or nil

local comp = FindFirstOf("HS3PlayerStateComponent_Companion")
p("comp:", ok(comp) and comp:GetFullName() or "nil")
if ok(comp) then
    pcall(function() p("LastPlayerRequestedCommand:", tag(comp.LastPlayerRequestedCommand)) end)
    pcall(function() p("HasCompanions:", tostring(comp:HasCompanions())) end)
end

local abs = FindAllOf("HS3GameplayAbility_CompanionCommand") or {}
p("habilidades de comando:", #abs)
for i, a in ipairs(abs) do
    if i > 40 then break end
    pcall(function()
        local linha = { a:GetClass():GetFName():ToString(), "tag=" .. tag(a.CommandTag), "nome=" .. txt(a.CommandName),
                        "cue=" .. tag(a.CommandGameplayCueTag) }
        pcall(function() linha[#linha + 1] = "pode=" .. tostring(a:AllowedToActivateAbility(pc)) end)
        pcall(function() linha[#linha + 1] = "aviso=" .. txt(a:GetCommandAvailabilityText(pawn)) end)
        pcall(function() linha[#linha + 1] = "roda=" .. tostring(a:ShowInCommandWheel()) end)
        pcall(function() linha[#linha + 1] = "outer=" .. a:GetOuter():GetFName():ToString() end)
        p(table.concat(linha, " | "))
    end)
end

-- tags bloqueadoras de cada habilidade (Lyra/GAS: ActivationBlockedTags / ActivationRequiredTags)
for i, a in ipairs(abs) do
    if i > 12 then break end
    pcall(function()
        local bl, rq = {}, {}
        pcall(function() local g = a.ActivationBlockedTags.GameplayTags; for j = 1, math.min(#g, 20) do bl[#bl + 1] = tag(g[j]) end end)
        pcall(function() local g = a.ActivationRequiredTags.GameplayTags; for j = 1, math.min(#g, 20) do rq[#rq + 1] = tag(g[j]) end end)
        p("  " .. tag(a.CommandTag) .. " bloqueia=[" .. table.concat(bl, ",") .. "] exige=[" .. table.concat(rq, ",") .. "]")
    end)
end

-- ações de zona que desligam comandos (ex.: dentro de estrutura)
local zs = FindAllOf("GameplayAction_DisableCompanionCommands") or {}
p("zonas DisableCompanionCommands:", #zs)
for i, z in ipairs(zs) do
    if i > 10 then break end
    pcall(function()
        local t = {}
        local g = z.CommandsToDisable.GameplayTags
        for j = 1, math.min(#g, 20) do t[#t + 1] = tag(g[j]) end
        p("  " .. z:GetFullName() .. " desliga=[" .. table.concat(t, ",") .. "]")
    end)
end
p("MakeCompanionStay:", #(FindAllOf("GameplayAction_MakeCompanionStay") or {}))

local f = io.open(HS3.dir .. "dev\\sonda_cao.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return #out .. " linhas"
