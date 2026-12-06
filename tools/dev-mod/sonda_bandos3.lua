-- Sonda bandos 3 (06/12): SÓ LEITURA. Todos os widgets de bando do mapa do jogo: hash, posição, visível ou não,
-- etiquetas, campos do blueprint (textos = quantidade?) e, 60 s depois, a posição de novo (anda em tempo real?).
-- Saída: dev\sonda_bandos3.txt (+ sonda_bandos3b.txt com a 2ª leitura)
local function ok(o) return o ~= nil and o:IsValid() end
local function tags(c)
    local r = {}
    pcall(function() c.GameplayTags:ForEach(function(_, t) r[#r + 1] = t:get().TagName:ToString() end) end)
    return table.concat(r, ",")
end
local function ler(nome, detalhes)
    local out = {}
    local function p(s) out[#out + 1] = s end
    local ws = FindAllOf("HerdNavigationIconWidget") or {}
    p("widgets " .. #ws .. " · " .. os.date("%H:%M:%S"))
    if detalhes and ws[1] then
        pcall(function()
            local cls = ws[1]:GetClass()
            p("CLASSE " .. cls:GetFullName())
            cls:ForEachProperty(function(pr) p("   prop " .. pr:GetFName():ToString() .. ":" .. pr:GetClass():GetFName():ToString()) end)
            cls:ForEachFunction(function(fn) p("   fn " .. fn:GetFName():ToString()) end)
        end)
    end
    for _, w in ipairs(ws) do
        if ok(w) then
            local linha = {}
            pcall(function()
                local d = w.NavigationActorData
                local t = d.Transform.Translation
                linha[#linha + 1] = string.format("%d\t%.0f\t%.0f\t%.0f\t%d\tpai=%d", d.Hash, t.X, t.Y, t.Z, w:GetVisibility(), d.ParentHash)
                if detalhes then
                    linha[#linha + 1] = "tipo=" .. tags(d.WidgetTypeTags) .. " extra=" .. tags(d.ExtraTags)
                end
            end)
            if detalhes then
                -- textos do blueprint (a quantidade do bando costuma ser um TextBlock)
                pcall(function()
                    w:GetClass():ForEachProperty(function(pr)
                        if pr:GetClass():GetFName():ToString() == "ObjectProperty" then
                            local o = w[pr:GetFName():ToString()]
                            if ok(o) then
                                local txt
                                pcall(function() txt = o:GetText():ToString() end)
                                if txt then linha[#linha + 1] = pr:GetFName():ToString() .. "='" .. txt .. "'" end
                                local vis
                                pcall(function() vis = o:GetVisibility() end)
                                if vis then linha[#linha + 1] = pr:GetFName():ToString() .. ".vis=" .. tostring(vis) end
                            end
                        end
                    end)
                end)
                pcall(function() linha[#linha + 1] = "img=" .. w.IconImage.Brush.ResourceObject:GetFName():ToString() end)
            end
            p(table.concat(linha, "\t"))
        end
    end
    local f = io.open(HS3.dir .. "dev\\" .. nome, "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
    return #ws
end
local n = ler("sonda_bandos3.txt", true)
local t0 = os.time()
LoopAsync(1000, function()
    if os.time() - t0 < 60 then return false end
    ExecuteInGameThread(function() pcall(ler, "sonda_bandos3b.txt", false) end)
    return true
end)
return n .. " widgets"
