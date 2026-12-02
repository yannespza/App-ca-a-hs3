-- Sonda (só leitura, 02/12): quais teclas o jogo usa. Lista os contextos de entrada (InputMappingContext)
-- carregados e, em cada um, a tecla e a ação de cada mapeamento. Lido uma vez (nada fica guardado, nada é escrito
-- no jogo). Saída: dev\sonda_teclas_0212.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function nome(o) local n = "?"; pcall(function() n = o:GetFName():ToString() end); return n end

local function lerLista(arr, ctx)
    local n = 0
    pcall(function() n = arr:GetArrayNum() end)
    for i = 1, n do
        local m = arr[i]
        local tecla, acao = "?", "?"
        pcall(function() tecla = m.Key.KeyName:ToString() end)
        pcall(function() acao = nome(m.Action) end)
        p(string.format("  %-22s %s", tecla, acao))
    end
    return n
end

local ctxs = FindAllOf("InputMappingContext") or {}
p("contextos: " .. #ctxs)
for _, c in ipairs(ctxs) do
    local cn = nome(c)
    if not cn:find("^Default__") then
        p("== " .. cn)
        local lido = 0
        pcall(function() lido = lerLista(c.DefaultKeyMappings.Mappings, cn) end)
        if lido == 0 then pcall(function() lido = lerLista(c.Mappings, cn) end) end
        if lido == 0 then p("  (sem mapeamentos legíveis)") end
    end
end

local f = io.open(DIR_SONDA or "", "w")
if not f then
    local base = debug.getinfo(1, "S").source:match("^@(.*\\)") or ""
    f = io.open(base .. "sonda_teclas_0212.txt", "w")
end
if f then f:write(table.concat(out, "\n")); f:close() end
return #ctxs
