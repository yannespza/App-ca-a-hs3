-- Avisos do jogo lidos SEM gancho (29/12).
-- As quedas de 28/12 (10h55 e 12h47) e de 29/12 (11h21) foram as três no mesmo lugar: o gancho de funções de Blueprint do
-- UE4SS (ProcessLocalScriptFunction), por onde passavam os ganchos do binóculo, do chamado e do "segure E". O UE4SS guarda o
-- começo da função do jogo num pedaço da memória comum do processo; por um instante essa memória perde a permissão de
-- execução e o jogo fecha (ver docs/descobertas-tecnicas-hs3.md). Sem esses três ganchos o UE4SS não precisa interceptar
-- as funções de Blueprint, e o instalador desliga isso no UE4SS-settings.ini.
--
-- O que este arquivo lê no lugar deles, só leitura, na linha do jogo:
--  * animal avistado no binóculo: o card "Animal avistado" nasce na área de avisos (B_NotificationZoneSingle_C,
--    SpawnedNotificationWidgets). Ele traz o botão de rastrear (W_TrackAnimal), que guarda o número do animal em "Animal Id".
--    Com o número, espécie e lugar vêm do próprio animal, e sexo, idade, genética, pelagem e peso do AnimalCosmeticsComponent
--    dele (os mesmos campos que o mod já lê para os animais perto). O potencial genético não fica no animal: o app completa
--    com o do save (médios e grandes) ou estima (caça pequena e aves).
--  * chamado: quem chamou está na lista do VocalizationPingListener (Actors); cada som guarda o bicho em Animal.
local M = {}
local S = { zona = nil, zonaEm = -99, vistos = {}, fila = {}, escuta = nil, escutaEm = -99, sons = {}, dito = {} }
M.estado = S
local ESPERA_ID = 1.0        -- segundos esperando o card receber o número do animal
local DESISTE = 120          -- segundos tentando achar o animal (período calmo depois de teleporte ou de passar o tempo)

local function ok(o) return o ~= nil and o:IsValid() end
local function dizer(ctx, chave, texto)
    if S.dito[chave] then return end
    S.dito[chave] = true
    if ctx.log then ctx.log(texto) end
end

-- os dados do animal pelo número, lidos dele mesmo. Uma varredura dos componentes (a mesma do peso, que já existia).
function M.animal(id)
    local m = nil
    pcall(function()
        for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
            if m == nil and ok(c) then
                pcall(function()
                    local dono = c:GetOwner()
                    if not ok(dono) or dono.EcoSimCreatureId ~= id then return end
                    local esp = nil
                    pcall(function() esp = dono.SpeciesTag.TagName:ToString() end)
                    if type(esp) ~= "string" or esp == "" or esp == "None" then return end
                    local l = dono:K2_GetActorLocation()
                    local i = c.ReplicatedCosmeticInfo
                    local r = { id = id, especie = esp, pos = { x = l.X, y = l.Y, z = l.Z } }
                    pcall(function() r.sexo = i.Sex end)
                    pcall(function() r.lendario = i.LegendaryStatus end)
                    pcall(function() r.idade_dias = i.AgeDays end)
                    pcall(function() r.genetica = c.GeneticScore end)
                    pcall(function() local g = i.WeightG; if type(g) == "number" and g > 0 then r.peso_kg = g / 1000 end end)
                    m = r
                end)
            end
        end
    end)
    return m
end

-- o mesmo, com o que o mod já tinha lido há pouco (lista dos animais perto e os componentes), sem varrer nada
local function daMemoria(ctx, id)
    local a = ctx.perto and ctx.perto(id) or nil
    local cs = ctx.cosmetico and ctx.cosmetico(id) or nil
    if not a or not cs or type(a.especie) ~= "string" then return nil end
    local r = { id = id, especie = a.especie, pos = { x = a.x, y = a.y, z = a.z }, idade_dias = cs.dias, genetica = cs.gen,
                lendario = cs.lend or 0, peso_kg = cs.peso }
    if cs.sexo == 0 or cs.sexo == 1 then r.sexo = cs.sexo end
    return r
end

-- olha a área de avisos e devolve os números dos animais de cards "Animal avistado" que acabaram de nascer
function M.olhar(ctx, agora)
    local novos = {}
    local z = S.zona
    if not ok(z) then
        if agora - S.zonaEm < 3 then return novos end         -- FindFirstOf varre o jogo todo: no máximo a cada 3 s
        z = FindFirstOf("B_NotificationZoneSingle_C"); S.zona = z; S.zonaEm = agora
        if not ok(z) then return novos end
    end
    local n = 0
    pcall(function() n = z.SpawnedNotificationWidgets:GetArrayNum() end)
    if n == 0 then
        if next(S.vistos) then S.vistos = {} end
        return novos
    end
    local vistos = {}
    pcall(function()
        z.SpawnedNotificationWidgets:ForEach(function(_, e)
            local w = e:get()
            if not ok(w) then return end
            local nome = w:GetFName():ToString()
            if not nome:find("AnimalSpottedNotification", 1, true) then return end
            local reg = S.vistos[nome] or { t0 = agora }
            vistos[nome] = reg
            local id = nil
            pcall(function() local t = w.W_TrackAnimal; if ok(t) then id = t["Animal Id"] end end)
            if type(id) ~= "number" or id <= 0 then
                -- o card ainda está sendo montado: olha de novo na próxima volta; se o número nunca vier, avisa uma vez
                if agora - reg.t0 > ESPERA_ID then dizer(ctx, "sem_id", "binóculo: o card do jogo não trouxe o número do animal") end
                return
            end
            if reg.id ~= id then                               -- card novo, ou o mesmo card passou a mostrar outro animal
                reg.id = id
                novos[#novos + 1] = id
            end
        end)
    end)
    S.vistos = vistos
    return novos
end

-- uma volta (a cada 50 ms): vê os cards novos e entrega cada animal a ctx.marcar(m)
function M.passo(ctx)
    if not ctx.naReserva() then return end
    local agora = os.clock()
    for _, id in ipairs(M.olhar(ctx, agora)) do
        S.fila[#S.fila + 1] = { id = id, desde = os.time(), proxima = 0 }
    end
    if #S.fila == 0 then return end
    local resto = {}
    for _, p in ipairs(S.fila) do
        local m = daMemoria(ctx, p.id)
        if not m and not ctx.calmo() and agora >= p.proxima then
            p.proxima = agora + 1                              -- a varredura dos componentes no máximo 1 vez por segundo
            m = M.animal(p.id)
        end
        if m then
            dizer(ctx, "lendo", string.format("binóculo: lido do card do jogo, sem gancho (animal %d, %s)", m.id, tostring(m.especie)))
            ctx.marcar(m)
        elseif os.time() - p.desde < DESISTE then
            resto[#resto + 1] = p
        elseif ctx.log then
            ctx.log(string.format("binóculo: animal %d não foi achado perto; marcação perdida", p.id))
        end
    end
    S.fila = resto
end

-- chamado: o som mais novo da lista do jogo (o que ainda não tinha sido visto; senão, o último) e o bicho dele.
-- Devolve { ator = nome completo do bicho (ou do som), t = os.clock() } ou nil.
function M.chamado()
    local agora = os.clock()
    local l = S.escuta
    if not ok(l) then
        if agora - S.escutaEm < 3 then return nil end
        l = FindFirstOf("VocalizationPingListener"); S.escuta = l; S.escutaEm = agora
        if not ok(l) then return nil end
    end
    local achado, ultimo, sons = nil, nil, {}
    pcall(function()
        l.Actors:ForEach(function(_, e)
            local a = e:get()
            if not ok(a) then return end
            local nome = a:GetFullName()
            sons[nome] = true
            local quem = nome
            pcall(function() local an = a.Animal; if ok(an) then quem = an:GetFullName() end end)
            ultimo = quem
            if not S.sons[nome] then achado = quem end
        end)
    end)
    S.sons = sons
    local quem = achado or ultimo
    if not quem then return nil end
    return { ator = quem, t = agora }
end

return M
