-- Sonda bandos 6 (06/12, com o ok do usuário; save feito antes): cria a extensão de cheats do EcoSim (EcoSimCheats)
-- dentro do CheatManager que o jogo já tem e chama LogHerdAnimalInfo para 2 bandos de veado perto do jogador.
-- Só escreve no log do jogo (Saved\Logs\HS3.log). Saída: dev\sonda_bandos6.txt
local out = {}
local function p(s) out[#out + 1] = tostring(s) end
local function ok(o) return o ~= nil and o:IsValid() end
local function gravar()
    local f = io.open(HS3.dir .. "dev\\sonda_bandos6.txt", "w")
    if f then f:write(table.concat(out, "\n") .. "\n"); f:close() end
end
local cm = FindFirstOf("CheatManager")
local cls = StaticFindObject("/Script/EcoSimDebugger.EcoSimCheats")
p("CheatManager: " .. (ok(cm) and cm:GetFullName() or "nenhum"))
p("classe: " .. (ok(cls) and cls:GetFullName() or "nenhuma"))
if not (ok(cm) and ok(cls)) then gravar(); return "faltou" end
local ext
local okc, err = pcall(function() ext = StaticConstructObject(cls, cm) end)
p("StaticConstructObject: " .. tostring(okc) .. " " .. tostring(err) .. " · " .. (ok(ext) and ext:GetFullName() or "nil"))
if not ok(ext) then gravar(); return "sem extensão" end
_G.HS3_ECOSIM_CHEATS = ext
for _, k in ipairs({ "-1142136956", "92411273" }) do
    local okl, e2 = pcall(function() ext:LogHerdAnimalInfo(k) end)
    p("LogHerdAnimalInfo(" .. k .. "): " .. tostring(okl) .. " " .. tostring(e2) .. " · " .. os.date("%H:%M:%S"))
end
gravar()
return "ok"
