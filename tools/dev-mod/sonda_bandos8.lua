-- Sonda bandos 8 (06/12, com o ok do usuário): LogHerdAnimalInfo com a chave de bando das zonas (GroupID 74 e 83,
-- veados perto do jogador). Usa a extensão EcoSimCheats criada na sonda 6 (ou cria de novo). Saída: dev\sonda_bandos8.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function ok(o) return o ~= nil and o:IsValid() end
local ext = FindFirstOf("EcoSimCheats")
if ok(ext) and ext:GetFullName():find("Default__") then ext = nil end
if not ok(ext) then
    pcall(function() ext = StaticConstructObject(StaticFindObject("/Script/EcoSimDebugger.EcoSimCheats"), FindFirstOf("CheatManager")) end)
    p("criada de novo")
end
p("extensão: " .. (ok(ext) and ext:GetFullName() or "nenhuma"))
if ok(ext) then
    for _, k in ipairs({ "74", "83" }) do
        local okl, e = pcall(function() ext:LogHerdAnimalInfo(k) end)
        p("LogHerdAnimalInfo(" .. k .. "): " .. tostring(okl) .. " " .. tostring(e) .. " · " .. os.date("%H:%M:%S"))
    end
end
local f = io.open(HS3.dir .. "dev\\sonda_bandos8.txt", "w")
if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
return "ok"
