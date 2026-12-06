-- Sonda bandos 1 (06/12): SÓ LEITURA. De onde o mapa do jogo tira os ícones de bando (HerdNavigationIconWidget)?
-- 1) cadeia de classes do widget do bando (campos e funções); 2) classes do módulo de navegação (NSGUINavigation)
-- e classes com "Herd"/"Residual"/"Navigation" + Subsystem/Manager; 3) instâncias vivas e campos de algumas;
-- 4) campos com "herd"/"residual" em qualquer classe nativa. Nada é escrito no jogo. Saída: dev\sonda_bandos1.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bandos1.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function ok(o) return o ~= nil and o:IsValid() end
local function tipo(pr) local t = "?" pcall(function() t = pr:GetClass():GetFName():ToString() end) return t end
local function campos(cls, prefixo)
    pcall(function() cls:ForEachProperty(function(pr) p(prefixo .. "prop " .. pr:GetFName():ToString() .. ":" .. tipo(pr)) end) end)
    pcall(function() cls:ForEachFunction(function(fn)
        local ps = {}
        pcall(function() fn:ForEachProperty(function(a) ps[#ps + 1] = a:GetFName():ToString() .. ":" .. tipo(a) end) end)
        p(prefixo .. "fn " .. fn:GetFName():ToString() .. "(" .. table.concat(ps, ", ") .. ")")
    end) end)
end
local function cadeia(cls)
    local n = 0
    while ok(cls) and n < 8 do
        p("  CLASSE " .. cls:GetFullName())
        campos(cls, "     ")
        local sup
        pcall(function() sup = cls:GetSuperStruct() end)
        cls = sup
        n = n + 1
    end
end

p("== 1. widget do bando")
local w = StaticFindObject("/Script/HS3AnimalsRuntime.HerdNavigationIconWidget")
if ok(w) then cadeia(w) else p("  HerdNavigationIconWidget não achada") end
pcall(function()
    local bp = nil
    for _, o in ipairs(FindAllOf("HerdNavigationIconWidget") or {}) do if ok(o) then bp = bp or o end end
    p("  instâncias HerdNavigationIconWidget:", #(FindAllOf("HerdNavigationIconWidget") or {}))
    if bp then p("  classe da 1ª instância: " .. bp:GetClass():GetFullName()) end
end)

p("== 2. classes de navegação / bando")
local achadas = {}
ForEachUObject(function(obj)
    pcall(function()
        if obj:GetClass():GetFName():ToString() ~= "Class" then return end
        local fn = obj:GetFullName()
        local nome = obj:GetFName():ToString()
        local l = nome:lower()
        local nav = fn:find("/Script/NSGUINavigation%.") ~= nil
        local chave = (l:find("herd") or l:find("residual")) or (l:find("navigation") and (l:find("subsystem") or l:find("manager") or l:find("data") or l:find("registry")))
        if nav or chave then achadas[#achadas + 1] = obj end
    end)
end)
for _, cls in ipairs(achadas) do
    pcall(function()
        p("CLASS " .. cls:GetFullName())
        campos(cls, "   ")
        local nome = cls:GetFName():ToString()
        local insts = FindAllOf(nome) or {}
        local vivas = 0
        for _, o in ipairs(insts) do if ok(o) and not o:GetFullName():find("Default__") then vivas = vivas + 1 end end
        if vivas > 0 then p("   INSTANCIAS " .. vivas .. " · 1ª: " .. insts[1]:GetFullName()) end
    end)
end

p("== 3. campos com herd/residual em classes nativas")
ForEachUObject(function(obj)
    pcall(function()
        if obj:GetClass():GetFName():ToString() ~= "Class" then return end
        local fn = obj:GetFullName()
        if not fn:find("^Class /Script/") then return end
        obj:ForEachProperty(function(pr)
            local n = pr:GetFName():ToString():lower()
            if n:find("herd") or n:find("residual") then p("  " .. fn .. " . " .. pr:GetFName():ToString() .. ":" .. tipo(pr)) end
        end)
    end)
end)

p("== 4. EcoSimManagerGenuine")
pcall(function()
    local m = FindFirstOf("EcoSimManagerGenuine")
    if ok(m) then
        p("  manager: " .. m:GetFullName())
        pcall(function() p("  RemoteViewerIsEnabled:", m:RemoteViewerIsEnabled()) end)
        pcall(function() p("  RemoteViewerIsActive:", m:RemoteViewerIsActive()) end)
        pcall(function() p("  RemoteViewerGetSnapshotVersion:", m:RemoteViewerGetSnapshotVersion()) end)
    else p("  sem manager") end
end)
gravar()
return #achadas .. " classes"
