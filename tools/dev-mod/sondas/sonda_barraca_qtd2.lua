-- Sonda (só leitura): contadores do item da tela na mochila (HS3InventoryItemInstance.StatTags) e as
-- propriedades da definição do item (ItemDef, classe), para achar onde fica o "1".
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\sonda_barraca_qtd2.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("sonda_barraca_qtd2 " .. os.date() .. "\n"); f0:close() end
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
        if not ok(sup) or nome(sup):find("CoreUObject") then break end
        c = sup; n = n + 1
    end
end

local achou = 0
for _, it in ipairs(FindAllOf("HS3InventoryItemInstance") or {}) do
    local def = "?"
    pcall(function() def = it.ItemDef:GetFName():ToString() end)
    if def:find("Blind") then
        achou = achou + 1
        log("")
        log("INSTÂNCIA " .. nome(it) .. " def=" .. def)
        pcall(function()
            local st = it.StatTags.Stacks
            for j = 1, #st do log("   stat " .. st[j].Tag.TagName:ToString() .. " = " .. tostring(st[j].StackCount)) end
        end)
        props(it, "instância")
        pcall(function() props(it.ItemDef:GetDefaultObject(), "definição (CDO)") end)
        pcall(function()
            local cdo = StaticFindObject(it.ItemDef:GetPathName():gsub("%.([^%.]+)$", ".Default__%1"))
            if ok(cdo) then props(cdo, "definição (CDO 2)") end
        end)
    end
end
log("instâncias da tela: " .. achou)
-- entrada da mochila
pcall(function()
    FindFirstOf("HS3InventoryManagerComponent").CachedInventoryList.Items:ForEach(function(_, e)
        local it = e:get()
        local id = ""
        pcall(function() id = it.SaveInfo.AssetId.PrimaryAssetName:ToString() end)
        if id:find("Blind") then
            log("mochila: " .. id .. " cargas=" .. tostring(it.Charges))
            pcall(function() log("   instância: " .. nome(it.Instance)) end)
        end
    end)
end)
log("fim")
return "ok " .. achou
