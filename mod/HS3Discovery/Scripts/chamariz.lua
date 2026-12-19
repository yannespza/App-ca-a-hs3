-- 17/12/2026 (modo história "A Linhagem"): SÓ LEITURA. Chamarizes postos no chão: tipo, espécie que atrai e lugar.
-- Recarregado a cada comando ("chamarizes"); o app só pede quando a missão da história usa chamariz.
-- Conferido no jogo em 17/12 (dev\sonda_chamariz3): HS3DecoyComponent.AnimalTag é o grupo (ex.: Animals.Types.Deer),
-- DecoyOwner é o caçador e o lugar sai do ator dono do componente.
-- Resultado: chamarizes.json = { ts, lista = { { classe, especie, x, y, meu }, ... } }
local M = {}
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function vivo(o) return ok(o) and not o:GetFullName():find("Default__", 1, true) end

function M.ler(ctx)
    local lista = {}
    for _, d in ipairs(FindAllOf("HS3DecoyComponent") or {}) do
        pcall(function()
            if not vivo(d) or #lista >= 20 then return end
            local dono = d:GetOwner()
            if not ok(dono) then return end
            local cl = dono:GetClass()
            if not ok(cl) then return end
            local e = { classe = cl:GetFName():ToString(), meu = false }
            pcall(function() e.especie = d.AnimalTag.TagName:ToString() end)
            pcall(function() e.meu = ok(d.DecoyOwner) end)
            pcall(function() local l = dono:K2_GetActorLocation(); e.x, e.y = l.X, l.Y end)
            lista[#lista + 1] = e
        end)
    end
    ctx.writeFile(ctx.DIR .. "chamarizes.json", ctx.json({ ts = os.time(), lista = lista }))
end

return M
