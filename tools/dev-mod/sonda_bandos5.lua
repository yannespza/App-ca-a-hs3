-- Sonda bandos 5 (06/12): SÓ LEITURA. O EcoSim guarda "snapshots" da simulação inteira (RemoteViewerGetSnapshotVersion
-- sobe sozinho). Quem pode ligar a gravação em disco: EcoSimCheats.EnableSnapshotSaving (parâmetros), instâncias do
-- EcoSimCheats e do CheatManager, pasta configurada (EcoSimSnapshotDirectory) e a versão do snapshot agora e 20 s depois.
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function ok(o) return o ~= nil and o:IsValid() end
local function tipo(pr) local t = "?" pcall(function() t = pr:GetClass():GetFName():ToString() end) return t end
local cls = StaticFindObject("/Script/EcoSimDebugger.EcoSimCheats")
if ok(cls) then
    pcall(function() cls:ForEachFunction(function(fn)
        local ps = {}
        pcall(function() fn:ForEachProperty(function(a) ps[#ps + 1] = a:GetFName():ToString() .. ":" .. tipo(a) end) end)
        p("fn " .. fn:GetFName():ToString() .. "(" .. table.concat(ps, ", ") .. ")")
    end) end)
    pcall(function()
        local sup = cls:GetSuperStruct()
        p("super: " .. sup:GetFullName())
    end)
end
for _, nome in ipairs({ "EcoSimCheats", "CheatManager", "CheatManagerExtension" }) do
    local l = FindAllOf(nome) or {}
    local vivos = {}
    for _, o in ipairs(l) do if ok(o) then vivos[#vivos + 1] = o:GetFullName() end end
    p(nome .. ": " .. #vivos .. (vivos[1] and (" · " .. vivos[1]) or ""))
end
pcall(function()
    local s = StaticFindObject("/Script/EcoSim.Default__EcoSimSettings")
    p("EcoSimSnapshotDirectory.Path = " .. s.EcoSimSnapshotDirectory.Path:ToString())
end)
local m = FindFirstOf("EcoSimManagerGenuine")
local v0
pcall(function() v0 = m:RemoteViewerGetSnapshotVersion() end)
p("versão agora: " .. tostring(v0) .. " · " .. os.date("%H:%M:%S"))
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bandos5.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
gravar()
local t0 = os.time()
LoopAsync(1000, function()
    if os.time() - t0 < 20 then return false end
    ExecuteInGameThread(function()
        pcall(function() p("versão 20 s depois: " .. tostring(m:RemoteViewerGetSnapshotVersion()) .. " · " .. os.date("%H:%M:%S")) end)
        gravar()
    end)
    return true
end)
return "ok"
