-- 14/12 (usuário: "Vamos fazer tudo" — caça pequena, item 2): tocas e área de comer de cada grupo de caça pequena.
-- Estudo de 14/12 (dev\sonda_pequenos1–2): cada toca é uma zona do jogo (BurrowAccessZone, raio 2 m); um grupo de
-- cão-da-pradaria tem ~8–13 tocas em volta de uma zona de comer (FeedingZone, raio 40 m). Patos: BirdRoamZone (10 m);
-- codorna: BirdSpawnZone. O mapa de navegação do jogo só traz 1 ponto por grupo; as tocas só existem como atores
-- carregados perto do caçador. Por isso este módulo junta o que vai aparecendo enquanto você anda (por reserva) e
-- grava tudo em tocas_<mapa>.json: { ts, nivel, zonas = { { id, grupo, classe, especie, x, y, raio } } }.
-- SÓ LEITURA. O main.lua chama a cada 60 s; só regrava quando aparece zona nova.
local T = {}
local estado = { nivel = nil, zonas = {}, n = 0, gravadas = -1 }

local CLASSES = { BurrowAccessZone = "toca", FeedingZone = "comer", BirdRoamZone = "aves", BirdSpawnZone = "aves" }
local PEQ = { "Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel" }
local function pequeno(s) for _, k in ipairs(PEQ) do if s and s:find(k) then return true end end return false end
local function ok(o) return o ~= nil and o:IsValid() end
local function classe(o) local n pcall(function() if o == nil or not o:IsValid() then return end; local cl0 = o:GetClass(); if cl0 == nil or not cl0:IsValid() then return end; n = cl0:GetFName():ToString() end) return n end
local function etiqueta(t) local s pcall(function() s = t.TagName:ToString() end) return s end
local function numero(v) local n pcall(function() n = tonumber(tostring(v)) end) return n end

function T.exportar(ctx)
    if estado.nivel ~= ctx.nivel then estado = { nivel = ctx.nivel, zonas = {}, n = 0, gravadas = -1 } end
    for _, z in ipairs(FindAllOf("AnimalZoneBase") or {}) do
        pcall(function()
            if not ok(z) then return end
            local tipo = CLASSES[classe(z) or ""]
            if not tipo then return end
            local esp = etiqueta(z.CreatureTag)
            if not pequeno(esp) then return end
            local id = numero(z.ZoneId)
            if not id or estado.zonas[id] then return end
            local l = z:K2_GetActorLocation()
            -- zona que o jogo ainda está criando fica um instante em (0,0): espera a próxima passada (14/12, conferência:
            -- 2 zonas tinham sido guardadas em 0,0)
            if l.X == 0 and l.Y == 0 then return end
            estado.zonas[id] = { id = id, grupo = numero(z.GroupID), classe = tipo, especie = esp,
                                 x = math.floor(l.X), y = math.floor(l.Y), raio = math.floor((z.ZoneRadius or 0) / 100 + 0.5) }
            estado.n = estado.n + 1
        end)
    end
    if estado.n == estado.gravadas then return end
    local lista = {}
    for _, z in pairs(estado.zonas) do lista[#lista + 1] = z end
    ctx.writeFile(ctx.DIR .. "tocas_" .. ctx.nivel .. ".json", ctx.json({ ts = os.time(), nivel = ctx.nivel, zonas = lista }))
    estado.gravadas = estado.n
end

return T
