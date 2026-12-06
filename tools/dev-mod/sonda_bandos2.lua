-- Sonda bandos 2 (06/12): SÓ LEITURA. Os 782 widgets de bando do mapa do jogo e o registro de navegação
-- (NavigationContentComponent.NavigationActorDataMap): formato do NavigationActorData, quantos itens por ícone,
-- amostras com todos os campos e, para os ícones de bando, posição e contagem. Saída: dev\sonda_bandos2.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bandos2.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function tipo(pr) local t = "?" pcall(function() t = pr:GetClass():GetFName():ToString() end) return t end

-- valor legível de um campo (número, texto, nome, struct simples, objeto)
local function valor(v, prof)
    prof = prof or 0
    local tv = type(v)
    if tv == "number" or tv == "boolean" or tv == "string" then return tostring(v) end
    if tv ~= "userdata" then return tv end
    local s
    pcall(function() s = v:ToString() end)
    if s then return s end
    pcall(function() if v:IsValid() then s = v:GetFullName() end end)
    if s then return s end
    pcall(function() s = string.format("(%.1f, %.1f, %.1f)", v.X, v.Y, v.Z) end)
    if s then return s end
    return "?"
end

-- formato do struct NavigationActorData (do campo do widget)
local estrutura
pcall(function()
    local cls = StaticFindObject("/Script/NSGUINavigation.NavigationIconWidget")
    cls:ForEachProperty(function(pr)
        if pr:GetFName():ToString() == "NavigationActorData" then estrutura = pr:GetStruct() end
    end)
end)
local nomes = {}
if estrutura then
    p("STRUCT " .. estrutura:GetFullName())
    pcall(function() estrutura:ForEachProperty(function(c)
        nomes[#nomes + 1] = c:GetFName():ToString()
        local extra = ""
        pcall(function() extra = " {" .. c:GetStruct():GetFName():ToString() .. "}" end)
        p("   campo " .. c:GetFName():ToString() .. ":" .. tipo(c) .. extra)
    end) end)
else
    p("struct NavigationActorData não achado")
end

local function dump(d, prefixo)
    for _, n in ipairs(nomes) do
        local ok2, v = pcall(function() return d[n] end)
        local txt = ok2 and valor(v) or "ERRO"
        -- structs conhecidos por dentro
        pcall(function()
            if n:find("Transform") then
                local t = d[n]
                txt = string.format("T(%.0f, %.0f, %.0f)", t.Translation.X, t.Translation.Y, t.Translation.Z)
            elseif n:find("AssetId") or n:find("IconData") then
                local a = d[n]
                txt = a.PrimaryAssetType.Name:ToString() .. ":" .. a.PrimaryAssetName:ToString()
            end
        end)
        p(prefixo .. n .. " = " .. txt)
    end
end

-- widgets de bando
local ws = FindAllOf("HerdNavigationIconWidget") or {}
p("== widgets de bando: " .. #ws)
local mostrados = 0
for _, w in ipairs(ws) do
    if ok(w) and mostrados < 4 then
        mostrados = mostrados + 1
        p(" WIDGET " .. w:GetFName():ToString())
        pcall(function() p("   OwnerHash = " .. tostring(w.OwnerHash)) end)
        pcall(function() p("   IconData = " .. w.IconData:GetFullName()) end)
        pcall(function() p("   Visibilidade = " .. tostring(w:GetVisibility())) end)
        pcall(function() p("   Esperada = " .. tostring(w:GetIconExpectedVisibility())) end)
        pcall(function() dump(w.NavigationActorData, "   ") end)
    end
end

-- registro de navegação
local nc = FindFirstOf("NavigationContentComponent")
if not ok(nc) then p("sem NavigationContentComponent"); gravar(); return "sem nc" end
local porIcone, total, amostras = {}, 0, {}
pcall(function()
    nc.NavigationActorDataMap:ForEach(function(k, v)
        total = total + 1
        local d = v:get()
        local ic = "?"
        pcall(function() ic = d.IconDataAssetId.PrimaryAssetName:ToString() end)
        if ic == "?" then pcall(function() ic = valor(d.IconData) end) end
        porIcone[ic] = (porIcone[ic] or 0) + 1
        if porIcone[ic] <= 2 and #amostras < 40 then amostras[#amostras + 1] = { k = valor(k:get()), d = d, ic = ic } end
    end)
end)
p("== NavigationActorDataMap: " .. total .. " itens")
local lista = {}
for ic, n in pairs(porIcone) do lista[#lista + 1] = { ic, n } end
table.sort(lista, function(a, b) return a[2] > b[2] end)
for _, x in ipairs(lista) do p("   " .. x[1] .. " = " .. x[2]) end
p("== amostras")
for _, a in ipairs(amostras) do
    p(" CHAVE " .. a.k .. " ícone " .. a.ic)
    dump(a.d, "   ")
end
pcall(function()
    local n = 0
    nc.NavigationActorDataChildsMap:ForEach(function() n = n + 1 end)
    p("== NavigationActorDataChildsMap: " .. n)
end)
gravar()
return total .. " itens"
