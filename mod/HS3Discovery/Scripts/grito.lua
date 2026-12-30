-- Grito do bicho, com o som dele no jogo (30/12 17h33, dono: "um grito quando aceita, e outros a cada 100 m que andar. Assim o jogador sabe
-- que funcionou e fica à espera"). O jogo só toca o som de um bicho até uns 120 m do caçador; aqui o mesmo som é preso no bicho com
-- alcance maior. O dono ouviu lince a 316 m, queixada a 385 m e órix a 399 m.
local M = {}
local EVENTO = {}                       -- espécie -> caminho do som (texto: nunca guardar o objeto do jogo)
local TIPOS = { 6, 3, 5, 7 }            -- AnimalAction: social, corte, acasalamento, território

local function caminhoDe(ev)
    local n = ev and ev:IsValid() and ev:GetFullName() or ""
    return n:match("^FMODEvent (/Game/FMOD/Events/SFX/ANIMALS/[^/]+)$")
end

-- o som da espécie: o do próprio bicho; se ele está longe e ainda não carregou, o de outro igual; ou o que tem o nome dele
local function evento(a, esp)
    if EVENTO[esp] then return EVENTO[esp] end
    local classe = StaticFindObject("/Script/HS3AnimalsRuntime.AnimalContextEffectComponent")
    pcall(function() EVENTO[esp] = caminhoDe(a:GetComponentByClass(classe).StateComponent.Event) end)
    if EVENTO[esp] then return EVENTO[esp] end
    for _, c in ipairs(FindAllOf("AnimalContextEffectComponent") or {}) do
        pcall(function() if c:GetOwner().SpeciesTag.TagName:ToString() == esp then EVENTO[esp] = caminhoDe(c.StateComponent.Event) end end)
        if EVENTO[esp] then return EVENTO[esp] end
    end
    local bp = a:GetFullName():match("BP_(%a+)_") or "?"
    for _, e in ipairs(FindAllOf("FMODEvent") or {}) do
        pcall(function()
            local p = caminhoDe(e)
            local n = p and p:match("([^%.]+)$")
            if n and (bp:find(n, 1, true) or n:find(bp, 1, true)) then EVENTO[esp] = p end
        end)
        if EVENTO[esp] then break end
    end
    return EVENTO[esp]
end

-- toca no bicho `a`, ouvido por quem está a d cm; vez = 1, 2, 3… muda o tipo de grito. Devolve true ou o motivo
function M.dar(a, esp, d, vez)
    local p = evento(a, esp)
    local ev = p and StaticFindObject(p)
    if not ev or not ev:IsValid() then EVENTO[esp] = nil; return "som da espécie não carregado" end
    local fs = StaticFindObject("/Script/FMODStudio.Default__FMODBlueprintStatics")
    local k = fs:PlayEventAttached(ev, a:K2_GetRootComponent(), FName("None"), { X = 0, Y = 0, Z = 100 }, 0, true, false, true)
    if not k or not k:IsValid() then return "o jogo não criou o som" end
    local m = d / 100
    k.AttenuationDetails.bOverrideAttenuation = true
    k.AttenuationDetails.MinimumDistance = math.max(1.0, m / 4)
    k.AttenuationDetails.MaximumDistance = math.max(120.0, m * 3)
    k:SetParameter(FName("AnimalAction"), TIPOS[(vez - 1) % #TIPOS + 1] + 0.0)
    k:Play()
    return true
end

return M
