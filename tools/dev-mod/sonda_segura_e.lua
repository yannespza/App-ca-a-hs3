-- Sonda (só leitura, 02/12): por que o anel do "segure E" não enche. Lista os gerenciadores de interação
-- (o FindFirstOf pode devolver o objeto padrão "Default__", que sempre dá 0), o tempo segurado de cada um,
-- o widget do aviso do jogo e o tempo total da habilidade. Saída: dev\sonda_segura_e.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function nome(o) local n = "?"; pcall(function() n = o:GetFullName() end); return n end

local ims = FindAllOf("HS3PlayerControllerComponent_InteractionManager") or {}
p("gerenciadores: " .. #ims)
for i, im in ipairs(ims) do
    local t = "erro"
    pcall(function() t = im:GetCurrentHoldInteractionTime() end)
    p(string.format("  %d %s  tempo=%s", i, nome(im), tostring(t)))
end
local primeiro = FindFirstOf("HS3PlayerControllerComponent_InteractionManager")
p("FindFirstOf: " .. (primeiro and nome(primeiro) or "nil"))

local ws = FindAllOf("W_HS3InteractionPrompt_C") or {}
p("avisos de interação: " .. #ws)
for i, w in ipairs(ws) do
    local im = nil
    pcall(function() im = w.InteractionManager end)
    p(string.format("  %d %s  gerenciador=%s", i, nome(w), im and nome(im) or "nil"))
    if i == 1 then pcall(function() p("  classe: " .. w:GetClass():GetFullName()) end) end
end

local gas = FindAllOf("HS3GameplayAbility_Interact") or {}
p("habilidades de interagir: " .. #gas)
for i, g in ipairs(gas) do
    local h = "?"
    pcall(function() h = g.HoldTimeForHoldInteract end)
    p(string.format("  %d %s  segurar=%s", i, nome(g), tostring(h)))
    if i >= 4 then break end
end

local f = io.open(HS3.dir .. "dev\\sonda_segura_e.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return #ims .. " gerenciadores"
