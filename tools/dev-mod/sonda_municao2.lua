-- Sonda (só leitura): da munição da loja (D_Ammo_308_Win_StoreItem) até a classe da bala. Lista as propriedades
-- de cada objeto no caminho e procura classes filhas de HS3ProjectileBase. Saída dev\sonda_municao2.txt
local out = {}
local function p(s) out[#out + 1] = s end
local base = StaticFindObject("/Script/HS3WeaponsRuntime.HS3ProjectileBase")
local function props(obj, rot, prof)
    if prof > 3 or not obj or not obj:IsValid() then return end
    p(string.rep("  ", prof) .. rot .. " = " .. obj:GetFullName())
    pcall(function()
        obj:GetClass():ForEachProperty(function(prop)
            local nome = prop:GetFName():ToString()
            local tipo = prop:GetClass():GetFName():ToString()
            local v = nil
            pcall(function() v = obj[nome] end)
            local txt = tostring(v)
            pcall(function() if v and v.IsValid and v:IsValid() then txt = v:GetFullName() end end)
            pcall(function() if v and v.GetFullName and v:IsChildOf(base) then txt = txt .. "  <<< BALA" end end)
            p(string.rep("  ", prof + 1) .. nome .. " [" .. tipo .. "] = " .. txt:sub(1, 160))
            if (tipo == "ObjectProperty" or tipo == "ClassProperty") and v and v.IsValid and v:IsValid() and prof < 2 then
                local alvo = v
                pcall(function() if tipo == "ClassProperty" then alvo = v:GetCDO() end end)
                props(alvo, nome, prof + 1)
            end
            if tipo == "ArrayProperty" and prof < 2 then
                pcall(function()
                    for i = 1, math.min(#v, 8) do
                        local e = v[i]
                        if e and e.IsValid and e:IsValid() then props(e, nome .. "[" .. i .. "]", prof + 1) end
                    end
                end)
            end
        end)
    end)
end
local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local id = { PrimaryAssetType = { Name = FName("HS3WeaponAttachmentDataAsset") }, PrimaryAssetName = FName("D_Ammo_308_Customization") }
local item = nil
pcall(function() item = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(id)) end)
p("item: " .. tostring(item and item:IsValid() and item:GetFullName()))
if item then props(item, "municao", 0) end
local f = io.open(HS3.dir .. "dev\\sonda_municao2.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return #out .. " linhas"
