-- Sonda bandos 9 (06/12, com o ok do usuário): EnableSnapshotSaving(true) na extensão EcoSimCheats; versão do snapshot
-- antes e 30 s depois. Depois desliga (false). Saída: dev\sonda_bandos9.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function ok(o) return o ~= nil and o:IsValid() end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bandos9.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local ext
for _, o in ipairs(FindAllOf("EcoSimCheats") or {}) do if ok(o) and not o:GetFullName():find("Default__") then ext = o end end
local m = FindFirstOf("EcoSimManagerGenuine")
pcall(function() p("versão antes: " .. tostring(m:RemoteViewerGetSnapshotVersion())) end)
if not ok(ext) then
    pcall(function() ext = StaticConstructObject(StaticFindObject("/Script/EcoSimDebugger.EcoSimCheats"), FindFirstOf("CheatManager")) end)
    p("extensão criada agora: " .. (ok(ext) and ext:GetFullName() or "nenhuma"))
end
if not ok(ext) then gravar(); return "sem ext" end
local oks, e = pcall(function() ext:EnableSnapshotSaving(true) end)
p("EnableSnapshotSaving(true): " .. tostring(oks) .. " " .. tostring(e) .. " · " .. os.date("%H:%M:%S"))
gravar()
local t0 = os.time()
LoopAsync(1000, function()
    if os.time() - t0 < 30 then return false end
    ExecuteInGameThread(function()
        pcall(function() p("versão 30 s depois: " .. tostring(m:RemoteViewerGetSnapshotVersion())) end)
        pcall(function() if ok(ext) then ext:EnableSnapshotSaving(false) end end)
        p("desligado · " .. os.date("%H:%M:%S"))
        gravar()
    end)
    return true
end)
return "ok"
