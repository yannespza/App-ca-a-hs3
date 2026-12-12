-- Sonda colete 1 (12/12; usuário: "1 ícone só de cachorro mesmo com 2 ou 3 no mapa; um ícone pra cada um na cor do
-- colete deles"). SÓ LEITURA: para cada cão em campo, o CompanionData (FCompanionSaveData: nomes, cosméticos, XP).
-- Saída: dev\sonda_colete1.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function vivo(o) return ok(o) and not o:GetFullName():find("Default__", 1, true) end

p("sonda_colete1", os.date())
local n = 0
pcall(function()
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if vivo(c) then
            n = n + 1
            p("cão " .. n .. ": obj=" .. c:GetFName():ToString())
            pcall(function() p("  nome=" .. c:GetCompanionName():ToString()) end)
            pcall(function() p("  raça=" .. c.CompanionBreed.TagName:ToString()) end)
            local dados
            local okD, erroD = pcall(function() dados = c.CompanionData end)
            if not okD then p("  CompanionData erro: " .. tostring(erroD)) end
            if dados then
                pcall(function() p("  dados.raça=" .. dados.CompanionBreed.TagName:ToString()) end)
                pcall(function() p("  xp=" .. tostring(dados.Experience)) end)
                for _, campo in ipairs({ "Names", "RawNames" }) do
                    local okN, erroN = pcall(function()
                        local l = {}
                        dados[campo]:ForEach(function(_, e) l[#l + 1] = e:get():ToString() end)
                        p("  " .. campo .. "=[" .. table.concat(l, " | ") .. "]")
                    end)
                    if not okN then p("  " .. campo .. " erro: " .. tostring(erroN)) end
                end
                local okC, erroC = pcall(function()
                    local l = {}
                    dados.Cosmetics:ForEach(function(_, e)
                        local a = e:get()
                        local tipo, nome = "?", "?"
                        pcall(function() tipo = a.PrimaryAssetType.Name:ToString() end)
                        pcall(function() nome = a.PrimaryAssetName:ToString() end)
                        l[#l + 1] = tipo .. ":" .. nome
                    end)
                    p("  Cosmetics (" .. #l .. ")=[" .. table.concat(l, " | ") .. "]")
                end)
                if not okC then p("  Cosmetics erro: " .. tostring(erroC)) end
            end
            pcall(function()
                local cc = c.CustomizationComp
                p("  CustomizationComp=" .. (ok(cc) and cc:GetClass():GetFName():ToString() or "nil"))
            end)
        end
    end
end)
p("cães=" .. n)
local f = io.open(DIR .. "dev\\sonda_colete1.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
