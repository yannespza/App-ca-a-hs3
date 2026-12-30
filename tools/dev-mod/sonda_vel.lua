local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local f = io.open(HS3.dir .. "dev\\vel.txt", "ab")
f:write("== " .. os.date("%H:%M:%S") .. "\n")
local _, pawn = LG.jogador()
pcall(function() f:write(string.format("quadro %.1f ms\n", StaticFindObject("/Script/Engine.Default__GameplayStatics"):GetWorldDeltaSeconds(pawn) * 1000)) end)
for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
    pcall(function()
        if not LG.ok(a) then return end
        local v, m = a:GetVelocity(), a.CharacterMovement
        local vv = math.sqrt(v.X ^ 2 + v.Y ^ 2)
        if vv < 100 then return end
        local l = a:K2_GetActorLocation()
        f:write(string.format("%s v %.0f maxw %.0f acel %.0f freio %.0f atrito %.1f/%.1f sep %s fluid %.1f modo %s analog %.2f st %d esc %.2f  %.0f,%.0f\n", a.SpeciesTag.TagName:ToString():sub(15), vv, m.MaxWalkSpeed, m.MaxAcceleration, m.BrakingDecelerationWalking,
            m.GroundFriction, m.BrakingFriction, tostring(m.bUseSeparateBrakingFriction), m.BrakingFrictionFactor, tostring(m.MovementMode), m:GetAnalogInputModifier(), a.AnimalBehaviourComp.AnimalState & 4095, a:GetActorScale3D().X, l.X, l.Y))
    end)
end
f:write("fim\n"); f:close()
