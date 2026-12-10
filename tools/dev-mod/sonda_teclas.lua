-- Sonda teclas (10/12 08h45, usuário: "opção de escolher a tecla da voz, sugerindo teclas livres do jogo").
-- Só leitura: para cada ação do jogo (InputAction), pergunta ao sistema de entrada do jogador quais teclas estão
-- ligadas a ela agora (QueryKeysMappedToAction, já com as teclas que o jogador mudou nos controles).
-- Uma lista simples por chamada (nada de lista dentro de lista). Saída: dev\sonda_teclas.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar() local f = io.open(DIR .. "dev\\sonda_teclas.txt", "w"); if f then f:write(table.concat(out, "\n")); f:close() end end
p("sonda_teclas", os.date())
local sub
for _, s in ipairs(FindAllOf("EnhancedInputLocalPlayerSubsystem") or {}) do
    pcall(function() if s:IsValid() and not s:GetFullName():find("Default__", 1, true) then sub = sub or s; p("sub: " .. s:GetFullName()) end end)
end
if not sub then p("sem o sistema de entrada"); gravar(); return "sem" end
local n, comTecla = 0, 0
for _, a in ipairs(FindAllOf("InputAction") or {}) do
    local nome = "?"
    pcall(function() nome = a:GetFName():ToString() end)
    if a:IsValid() and not nome:find("Default__", 1, true) then
        n = n + 1
        local teclas = {}
        local ok, err = pcall(function()
            local arr = sub:QueryKeysMappedToAction(a)
            -- 1ª rodada (08:40): o retorno não tem ForEach; vem como tabela do Lua
            local function nomeDe(k)
                if type(k) == "userdata" and k.get then pcall(function() k = k:get() end) end
                local kn = k.KeyName
                if type(kn) == "userdata" then return kn:ToString() end
                return tostring(kn)
            end
            if type(arr) == "table" then
                for _, k in ipairs(arr) do teclas[#teclas + 1] = nomeDe(k) end
            elseif type(arr) == "userdata" and arr.ForEach then
                arr:ForEach(function(_, k) teclas[#teclas + 1] = nomeDe(k) end)
            elseif n <= 2 then
                p("tipo do retorno: " .. type(arr))
            end
        end)
        if not ok then p(nome .. " ERRO " .. tostring(err))
        elseif #teclas > 0 then comTecla = comTecla + 1; p(nome .. " = " .. table.concat(teclas, ",")) end
    end
end
p("ações: " .. n .. ", com tecla: " .. comTecla)
gravar()
return "ok"
