-- Sonda: quais cards de aviso o jogo cria (sons dos animais, indício descoberto...) e o que cada um carrega.
-- Só lê nomes de classe e de propriedade (nada de valores de lista); roda na linha do jogo por 3 minutos.
-- Saída: dev\sonda_avisos.txt
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function()
    local info = debug.getinfo(1, "S").source
    local d = info:match("^@(.*\\)dev\\") ; if d then DIR = d end
end)
local OUT = DIR .. "dev\\sonda_avisos.txt"
local f = io.open(OUT, "w"); if f then f:write("sonda_avisos iniciada " .. os.date() .. "\n"); f:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(s .. "\n"); g:close() end end

local vistos, classes = {}, {}
local fim = os.time() + 180
local function passo()
    if os.time() > fim then return end
    local z = FindFirstOf("B_NotificationZoneSingle_C")
    if not (z and z:IsValid()) then return end
    local n = 0
    pcall(function() n = z.SpawnedNotificationWidgets:GetArrayNum() end)
    if n == 0 then return end
    pcall(function()
        z.SpawnedNotificationWidgets:ForEach(function(_, e)
            local w = e:get()
            if not (w and w:IsValid()) then return end
            local nome = w:GetFullName()
            if vistos[nome] then return end
            vistos[nome] = true
            local cls = w:GetClass()
            local cn = cls:GetFullName()
            log(os.date("%H:%M:%S") .. "  widget " .. nome)
            if not classes[cn] then
                classes[cn] = true
                log("  classe " .. cn)
                local c = cls
                local prof = 0
                while c and c:IsValid() and prof < 3 do
                    pcall(function()
                        c:ForEachProperty(function(p)
                            log("    prop " .. p:GetFName():ToString() .. " : " .. p:GetClass():GetFName():ToString())
                        end)
                    end)
                    pcall(function()
                        c:ForEachFunction(function(fn) log("    func " .. fn:GetFName():ToString()) end)
                    end)
                    c = c:GetSuperStruct(); prof = prof + 1
                end
            end
        end)
    end)
end

if LoopInGameThreadWithDelay then
    LoopInGameThreadWithDelay(150, function() pcall(passo) end)
else
    LoopAsync(150, function() ExecuteInGameThread(function() pcall(passo) end); return os.time() > fim end)
end
return "sonda de avisos ligada por 3 min"
