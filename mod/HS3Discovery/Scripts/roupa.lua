-- 17/12/2026 (modo história "A Linhagem", botão "Roupa da missão"): veste a parte de cima e a calça que o caçador
-- JÁ TEM, dentro da reserva, sem guarda-roupa e sem mexer na mochila. Recarregado a cada comando.
-- Ordem conferida no jogo em 17/12 (dev\sonda_roupa4 e sonda_roupa5):
--   1. RemoveCosmeticPartByTag(etiqueta) de cada parte que vai trocar;
--   2. 2 s depois, AddCosmeticPart(id, true): a carga é feita no tempo do jogo. Com `false` os dados e o save mudam,
--      mas o desenho do personagem continua o antigo e a conta de percepção sai errada;
--   3. 5 s depois, confere AppliedCosmeticParts e grava com SaveCosmetics(true).
-- Comando: vestir <etiqueta>=<Tipo:Nome> [<etiqueta>=<Tipo:Nome>] <ref>
-- Resultado: roupa_vestida.json = { ts, ref, ok, vestido = { { tipo, item }, ... } } e o evento "roupa".
local M = {}
local PARTES = { ["Cosmetics.Character.Clothing.Top"] = true, ["Cosmetics.Character.Clothing.Bottom"] = true }

local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function vivo(o) return ok(o) and not o:GetFullName():find("Default__", 1, true) end
local function componente()
    local r
    for _, c in ipairs(FindAllOf("HS3CharacterCosmetics_ControllerComponent") or {}) do
        pcall(function() if vivo(c) then r = r or c end end)
    end
    return r
end
local function idStr(id) return id.PrimaryAssetType.Name:ToString() .. ":" .. id.PrimaryAssetName:ToString() end
local function idDe(s)
    local t, n = s:match("^([^:]+):(.+)$")
    return { PrimaryAssetType = { Name = FName(t) }, PrimaryAssetName = FName(n) }
end
local function vestido(c)
    local lista = {}
    pcall(function()
        c.AppliedCosmeticParts:ForEach(function(_, x)
            local a = x:get()
            local tipo = a.PartGameplayTag.TagName:ToString()
            if tipo:find("Clothing", 1, true) then lista[#lista + 1] = { tipo = tipo, item = idStr(a.PartId) } end
        end)
    end)
    return lista
end

function M.vestir(ctx, linha)
    local pecas, ref = {}, ""
    for palavra in linha:gmatch("%S+") do
        local tag, id = palavra:match("^(Cosmetics%.Character%.Clothing%.%a+)=(HS3ClothingDataAsset:[%w_%-]+)$")
        if tag and PARTES[tag] then pecas[#pecas + 1] = { tag, id }
        elseif palavra ~= "vestir" then ref = palavra end
    end
    local function fim(certo, erro, lista)
        _G.HS3_ROUPA_ATE = nil
        ctx.writeFile(ctx.DIR .. "roupa_vestida.json", ctx.json({ ts = os.time(), ref = ref, ok = certo, erro = erro, vestido = lista or {} }))
        ctx.emit("roupa", { ok = certo, ref = ref, erro = erro })
        ctx.log("vestir: " .. (certo and "OK" or ("FALHOU " .. tostring(erro))))
    end
    if #pecas == 0 then return fim(false, "pedido sem peças") end
    if _G.HS3_ROUPA_ATE and os.time() < _G.HS3_ROUPA_ATE then return ctx.log("vestir: já tem uma troca em andamento") end
    local c = componente()
    if not c then return fim(false, "sem o personagem (entre numa reserva)") end
    _G.HS3_ROUPA_ATE = os.time() + 20
    for _, x in ipairs(pecas) do
        pcall(function() c:RemoveCosmeticPartByTag({ TagName = FName(x[1]) }, false) end)
    end
    local n, h = 0, nil
    h = _G.HS3_LOOP(1000, function()
        n = n + 1
        if n == 2 then
            for _, x in ipairs(pecas) do
                local okA, e = pcall(function() c:AddCosmeticPart(idDe(x[2]), true) end)
                if not okA then ctx.log("vestir " .. x[2] .. ": " .. tostring(e)) end
            end
        elseif n >= 7 then
            _G.HS3_PARAR(h)
            if not vivo(c) then return fim(false, "o personagem saiu da reserva") end
            local lista, falta = vestido(c), nil
            for _, x in ipairs(pecas) do
                local achou = false
                for _, v in ipairs(lista) do if v.tipo == x[1] and v.item == x[2] then achou = true end end
                if not achou then falta = x[2] end
            end
            if falta then return fim(false, "o jogo não vestiu " .. falta, lista) end
            local okG, e = pcall(function() c:SaveCosmetics(true) end)
            fim(okG, (not okG) and ("não gravou: " .. tostring(e)) or nil, lista)
        end
    end)
end

return M
