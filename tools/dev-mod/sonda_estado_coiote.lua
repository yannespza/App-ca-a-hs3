-- 31/12 13h50: o coiote conduzido de longe parou a 589 m do comedouro. Só leitura: estado dele agora.
local DIR = HS3.dir
local LG = assert(loadfile(DIR .. "Scripts\\lugar.lua"))()
local s, n = "", 0
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do pcall(function()
    local esp = a.SpeciesTag.TagName:ToString()
    n = n + 1
    if esp:find("Coyote") then
        local l, c, an = a:K2_GetActorLocation(), a.AnimalBehaviourComp, a.Mesh:GetAnimInstance()
        local v = a:GetVelocity()
        local q = a:GetController():GetImmediateMoveDestination()
        s = s .. string.format("%s a %.0f m estado %d valor %s alerta %s deitado %s descansa %s dorme %s anda %s v %.0f max %.0f caminho %s destino %.0f m\n", string.format("%d", a.EcoSimCreatureId), LG.distancia(l, 42316, 406136) / 100,
            c.AnimalState & 4095, tostring(c.BehaviourStateValue), tostring(c.bIsAlerted), tostring(an.bIsInLayingState), tostring(an.bIsResting), tostring(an.bIsSleeping), tostring(an.bIsMoving),
            math.sqrt(v.X ^ 2 + v.Y ^ 2), a.CharacterMovement.MaxWalkSpeed, tostring(c.PathFollowingStatus), LG.distancia(q, 42316, 406136) / 100)
    end
end) end
local f = io.open(DIR .. "dev\\sonda_estado_coiote.txt", "ab"); f:write(os.date("%H:%M:%S ") .. n .. " bichos, puxando " .. tostring(_G.HS3_PUXANDO) .. "\n" .. s); f:close()
return "coiote"
