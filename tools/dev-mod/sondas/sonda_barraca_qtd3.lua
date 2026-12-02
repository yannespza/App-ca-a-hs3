-- Sonda (só leitura), com a tela NA MÃO (modo de montar, "Sem itens"): acha o ator da prévia, o equipamento
-- da tela e o contador "0/1" do canto. Resultado em dev\sonda_barraca_qtd3.txt.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\sonda_barraca_qtd3.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("sonda_barraca_qtd3 " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function nome(o) local s = "?"; pcall(function() s = o:GetFullName() end); return s end

local function props(obj, titulo)
    log("== " .. titulo .. " " .. nome(obj))
    local c = nil; pcall(function() c = obj:GetClass() end)
    local n = 0
    while ok(c) and n < 6 do
        log(" [" .. nome(c) .. "]")
        pcall(function()
            c:ForEachProperty(function(p)
                local pn = p:GetFName():ToString()
                local v, s = nil, nil
                pcall(function() v = obj[pn] end)
                if type(v) == "number" or type(v) == "boolean" then s = tostring(v)
                elseif v ~= nil then
                    pcall(function() s = v:ToString() end)
                    if not s then pcall(function() if v:IsValid() then s = v:GetFullName() end end) end
                    if not s then pcall(function() s = "lista " .. v:GetArrayNum() end) end
                end
                log("   " .. pn .. " (" .. p:GetClass():GetFName():ToString() .. ") = " .. tostring(s))
            end)
        end)
        local sup = nil; pcall(function() sup = c:GetSuperStruct() end)
        if not ok(sup) then break end
        local sn = nome(sup)
        if sn:find("CoreUObject") or sn:find("Engine%.Actor$") or sn:find("Engine%.ActorComponent$") or sn:find("UMG%.UserWidget$") then break end
        c = sup; n = n + 1
    end
end

local function procurar(classe, padroes, max)
    local l = FindAllOf(classe) or {}
    log("")
    log("# " .. classe .. ": " .. #l)
    local achados = {}
    for _, o in ipairs(l) do
        local n = nome(o)
        for _, p in ipairs(padroes) do
            if n:find(p) then achados[#achados + 1] = o; log("  " .. n); break end
        end
    end
    for i, o in ipairs(achados) do if i <= max then props(o, classe) end end
end

procurar("Actor", { "Blind", "DisplayModel", "Placement", "Placeable", "Deploy" }, 4)
procurar("LyraEquipmentInstance", { "Blind", "Placeable", "Deploy" }, 3)
procurar("UserWidget", { "Placeable", "Placement", "Deploy", "ItemCount", "Count" }, 3)
log("fim")
return "ok"
