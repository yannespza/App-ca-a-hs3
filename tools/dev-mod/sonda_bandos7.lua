-- Sonda bandos 7 (06/12, com o ok do usuário): (1) formato da chave de bando nas zonas (GroupID e LinkedGroupKeys);
-- (2) LogHerdAnimalInfo com essas chaves; (3) EnableSnapshotSaving(true) na extensão criada pela sonda 6.
-- Saída: dev\sonda_bandos7.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function ok(o) return o ~= nil and o:IsValid() end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bandos7.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local function val(x)
    local s
    pcall(function() s = x:ToString() end)
    if s then return s end
    if type(x) ~= "userdata" then return tostring(x) end
    local partes = {}
    for _, k in ipairs({ "A", "B", "C", "D", "Key", "Id", "ID", "Value", "Hash", "GroupKey", "Index", "Species" }) do
        pcall(function() local v = x[k]; if v ~= nil then partes[#partes + 1] = k .. "=" .. tostring(v) end end)
    end
    return "{" .. table.concat(partes, " ") .. "}"
end
local chaves = {}
local n = 0
for _, z in ipairs(FindAllOf("AnimalZoneBase") or {}) do
    if ok(z) and n < 6 then
        local esp = ""
        pcall(function() esp = z.CreatureTag.TagName:ToString() end)
        if esp:find("WhiteTail") then
            n = n + 1
            local linha = "zona " .. esp
            pcall(function() linha = linha .. " GroupID=" .. val(z.GroupID) end)
            pcall(function() linha = linha .. " ZoneId=" .. val(z.ZoneId) end)
            pcall(function()
                local ks = {}
                z.LinkedGroupKeys:ForEach(function(_, k) ks[#ks + 1] = val(k:get()) end)
                linha = linha .. " LinkedGroupKeys=[" .. table.concat(ks, ", ") .. "]"
                for _, k in ipairs(ks) do chaves[#chaves + 1] = k end
            end)
            pcall(function() chaves[#chaves + 1] = val(z.GroupID) end)
            p(linha)
        end
    end
end
local ext = _G.HS3_ECOSIM_CHEATS
p("extensão: " .. (ok(ext) and ext:GetFullName() or "nenhuma"))
if ok(ext) then
    for i, k in ipairs(chaves) do
        if i <= 6 then
            local okl, e = pcall(function() ext:LogHerdAnimalInfo(k) end)
            p("LogHerdAnimalInfo(" .. k .. "): " .. tostring(okl) .. " " .. tostring(e))
        end
    end
    local oks, e3 = pcall(function() ext:EnableSnapshotSaving(true) end)
    p("EnableSnapshotSaving(true): " .. tostring(oks) .. " " .. tostring(e3) .. " · " .. os.date("%H:%M:%S"))
end
pcall(function() p("versão do snapshot: " .. tostring(FindFirstOf("EcoSimManagerGenuine"):RemoteViewerGetSnapshotVersion())) end)
gravar()
return "ok"
