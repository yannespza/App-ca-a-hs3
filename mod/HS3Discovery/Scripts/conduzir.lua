-- Condução de um bando até o comedouro (30/12, dono: "tente assumir o controle de um coiote e levar ele direto pro comedouro"; "faça para
-- todas as espécies de comedouros, opção trote; mantenha a percepção deles e os sustos; escolhe um bando que está mais próximo").
-- Receita medida em docs/descobertas-tecnicas-hs3.md ("Assumir o controle de um bicho"):
--  * a cada quadro, MaxWalkSpeed + AddMovementInput na direção do próximo ponto do caminho. O cérebro do bicho (simulação do jogo) segue
--    ligado: ele continua vendo, ouvindo e sentindo cheiro. Assustou, atacou ou fugiu: o bando inteiro é solto na hora;
--  * o caminho vem da malha de navegação do jogo (desvia de pedra, cerca e barranco). Sem caminho, linha reta;
--  * o trote é o de cada bicho: o primeiro ciclo de animação depois do passo (AnimDataComponent.SpeedAnimData).
--  * 30/12 16h (dono: "vieram sem animação nas pernas, apenas deslizando"): empurrar não basta. A animação só anda quando o jogo acha que o
--    bicho está andando (AnimInstance.bIsMoving): seguindo um caminho (PathFollowingStatus 3) e com BehaviourStateValue em andar ou comer
--    andando. A simulação o põe em parado (0) e farejando (7) a cada ~40 s; aí as pernas param e ele desliza. Por isso: pedimos ao jogo um
--    caminho até um ponto adiante (MoveToLocation), mantemos o valor de andar enquanto ele vai, e só empurramos com a animação já andando.
--    Medido nas patas, no mesmo bando: 25 de 140 janelas deslizando sem escrever o valor, 0 de 266 escrevendo. AnimalState não muda nada;
--  * no comedouro (dono, 31/12 11h39: "volta o trote até 300m e depois caminhada"; em 30/12 22h36 era só andando): trote até 300 m dele e, dali
--    em diante, o passo natural de cada bicho (b.anda e b.manso);
--  * a mais de uns 400 m de você o jogo usa um andar simplificado, de velocidade fixa (1,1 a 2,1 m/s, medido 30/12 12h54); o trote aparece
--    quando o bando chega mais perto.
-- Nada de UObject guardado: só o nome do ator (texto) e números.
-- 30/12 13h10: usado também por guiados.lua (Espreita, ameaças e História). O lugar b pode trazer: ids = { ["123"] = true } (bichos certos,
-- pelo número do jogo), dono (quem conduz), roda e volta (cm), fica_s e vem_s, segura (fica na zona até alguém tirar a ordem) e grita
-- (não cala a resposta à chamada), anda (cm: trota até aqui e caminha dali em diante; sem ele, vai no passo natural o tempo todo), manso (a caminhada é a natural, não a apressada).
local C = {}

-- quem conduz cada bicho, para dois lugares não puxarem o mesmo: nome -> { dono, até (os.clock) }. Vale entre as cópias deste arquivo
_G.HS3_GUIADOS = _G.HS3_GUIADOS or {}
local OCUPA_S = 3
local function deOutro(nome, dono)
    local o = _G.HS3_GUIADOS[nome]
    return o ~= nil and o[1] ~= dono and o[2] > os.clock()
end

-- sem raio (dono, 12h41: "o bando mais próximo não precisa estar no raio, pode estar mais distante"): vale qualquer bicho que o jogo tenha
-- criado, o que vai até uns 800 m de você
local ELO, MAX = 15000, 10                      -- cm: distância entre dois do mesmo bando; quantos conduz
local RODA, VOLTA, LONGE = 600, 1900, 200000     -- cm: onde cada um para em volta do comedouro; saiu disso, volta no passo; perdeu-se
local GRITO, GRITO_S = 10000, 8                   -- cm andados entre um grito e outro (h.avisa); s: nunca dois seguidos
local ADIANTE, ESPERA_S = 250, 4                 -- cm: o ponto pedido ao jogo fica além disto (600 cortava a curva e prendia no obstáculo); s: animação que não começa
local SUSTO = { [8] = true, [16] = true, [32] = true, [64] = true, [128] = true, [2048] = true }    -- fugindo, espreitando, atacando, investindo, voando, acuado
C.FICA_S, C.VEM_S = 900, 2700                    -- quanto o bando fica por perto (31/12, dono: "pelo menos 15min ali comendo"); desiste de quem não chega
local ANDAR = {}                                 -- espécie -> BehaviourStateValue de andar
local LG = nil
function C.usar(lg) LG = lg end

local function estado(b) local v = b.AnimalState; return v and v >= 0 and v & 4095 or 0 end

-- o valor de "andando" desta espécie: o do primeiro comportamento do estado 4 (andar) dela. Em todas as medidas é 2
local function valorAndar(a, esp)
    if not ANDAR[esp] then
        ANDAR[esp] = 2
        pcall(function()
            a:GetController().ControllerBehaviourComponent.AnimalBehaviourPlanners:ForEach(function(k, v)
                if k:get() ~= 4 then return end
                v:get().AnimalBehaviours:ForEach(function(i, b) local n = b:get().AssociatedStateValue; if i == 1 and n and n > 0 then ANDAR[esp] = n end end)
            end)
        end)
    end
    return ANDAR[esp]
end

-- velocidade do passo e do trote deste bicho (MaxWalkSpeed, cm/s). Seguindo um caminho, o jogo anda a ela inteira (30/12 16h05: 315 -> 315)
local function ritmo(a)
    local passo, limite, trote = nil, nil, nil
    pcall(function()
        a.AnimDataComponent.SpeedAnimData:ForEach(function(_, s)
            local q = s:get()
            if q.bIsWalk then passo, limite, trote = q.CycleSpeed, q.SpeedLimit, nil
            elseif passo and not trote and q.CycleSpeed > 0 then trote = q.CycleSpeed end
        end)
    end)
    if not passo then return 80, 220, 60 end
    -- calmo: o passo que o bicho usa sozinho (a queixada, 43 cm/s), com um mínimo para não parecer parado
    -- passo: vivo, mas dentro do que o ciclo de andar acompanha (acima do SpeedLimit o jogo já mostra o trote).
    -- trote: perto do CycleSpeed dele a pata não escorrega; teto de 4 m/s (veado), com 1/3 de folga para quem só é empurrado
    return math.min(passo * 2, 150, limite * 0.9), math.max(limite * 1.15, math.min((trote or 0) * 0.95, 400)) / 0.75, math.min(math.max(passo, 60), 150, limite * 0.9)
end

-- o bando mais perto do comedouro b, entre os bichos que serve(especie) aceita. evitar[nome] = hora até a qual o bicho fica em paz
function C.escolher(b, serve, evitar)
    local todos, melhor = {}, nil
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            if not LG.ok(a) then return end
            local esp, c = a.SpeciesTag.TagName:ToString(), a.AnimalBehaviourComp
            if not serve(esp) or c.bIsDead or SUSTO[estado(c)] then return end
            local nome, l = LG.caminho(a), a:K2_GetActorLocation()
            if (evitar[nome] or 0) > os.time() then return end
            -- o bicho certo da missão passa na frente (o comedouro perde ele); fora isso, quem já conduz fica com ele
            local certo = b.ids ~= nil and b.ids[string.format("%d", a.EcoSimCreatureId)] == true
            if not certo and deOutro(nome, b.dono) then return end
            local d = LG.distancia(l, b.x, b.y)
            local r = { nome = nome, esp = esp, x = l.X, y = l.Y, d = d, certo = certo }
            todos[#todos + 1] = r
            if not melhor or (certo and not melhor.certo) or (certo == melhor.certo and d < melhor.d) then melhor = r end
        end)
    end
    if not melhor then return nil end
    local roda = b.roda or RODA
    local h = { esp = melhor.esp, d = melhor.d, animais = { melhor }, desde = os.time() }
    melhor.pego = true
    local i = 1
    while h.animais[i] and #h.animais < MAX do                  -- quem está a até 150 m de um do bando é do bando
        local p = h.animais[i]
        for _, q in ipairs(todos) do
            if not q.pego and q.esp == h.esp and #h.animais < MAX and (q.x - p.x) ^ 2 + (q.y - p.y) ^ 2 <= ELO * ELO then q.pego = true; h.animais[#h.animais + 1] = q end
        end
        i = i + 1
    end
    for k, p in ipairs(h.animais) do                            -- cada um tem o seu lugar na roda, do lado de onde vem
        local ang = math.atan(p.y - b.y, p.x - b.x) + math.rad(28) * ((k % 2 == 0) and k // 2 or -(k // 2))
        p.alvo = { X = b.x + roda * math.cos(ang), Y = b.y + roda * math.sin(ang), Z = b.z }
        if b.segura and p.d <= (b.volta or VOLTA) then p.chegou, h.chegou = true, h.chegou or os.time() end     -- já está na zona: não mexe nele
        _G.HS3_GUIADOS[p.nome] = { b.dono, os.clock() + OCUPA_S }
        local a = LG.ator(p.nome)
        if a then p.passo, p.trote, p.calmo = ritmo(a); p.andar = valorAndar(a, h.esp) end
        p.passo, p.trote, p.calmo, p.preso = p.passo or 80, p.trote or 220, p.calmo or 60, 0
    end
    return h
end

local function caminho(a, l, alvo)
    local r = {}
    pcall(function()
        local ns = StaticFindObject("/Script/NavigationSystem.Default__NavigationSystemV1")
        local p = ns:FindPathToLocationSynchronously(LG.jogador(), { X = l.X, Y = l.Y, Z = l.Z }, alvo, a, nil)
        if not LG.ok(p) or not p:IsValid() then return end
        p.PathPoints:ForEach(function(i, v) local q = v:get(); if i > 1 then r[#r + 1] = { X = q.X, Y = q.Y, Z = q.Z } end end)
    end)
    r[#r + 1] = alvo                                            -- caminho parcial (ou nenhum): o fim é em linha reta
    return r
end

-- 5 vezes por segundo: para onde cada um anda. Devolve nil, ou o motivo para soltar o bando ("susto", "vazio", "ficou", "não veio")
function C.passo(h, b)
    local agora, pediu = os.clock(), false
    local roda, volta = b.roda or RODA, b.volta or VOLTA
    for i = #h.animais, 1, -1 do
        local p = h.animais[i]
        local a = LG.ator(p.nome)
        local fora = a == nil and "sumiu" or deOutro(p.nome, b.dono) and "outro lugar" or nil      -- por que saiu do bando
        if not fora then
            _G.HS3_GUIADOS[p.nome] = { b.dono, agora + OCUPA_S }
            local okP, eP = pcall(function()
                local c, l = a.AnimalBehaviourComp, a:K2_GetActorLocation()
                local st, d = estado(c), LG.distancia(l, b.x, b.y)
                p.d = d
                if c.bIsDead then fora, h.morreu = "morreu", true; return end
                if SUSTO[st] then h.susto = st; p.dir = nil; return end
                if d > LONGE then fora = "longe"; return end
                if c.bIsAlerted then p.quieto = agora + 5 end          -- desconfiou: fica por conta dele
                p.comendo = st == 256                          -- comendo, o jogo o puxa de volta ao pasto: só a chamada tira dali
                local deitado = st == 512
                if deitado then p.deitado = true end
                if not deitado and agora - (p.viu or 0) > 1 then
                    p.viu, p.deitado = agora, false
                    pcall(function() local an = a.Mesh:GetAnimInstance(); p.deitado = an.bIsInLayingState == true or an.bIsResting == true or an.bIsSleeping == true end)
                end
                if deitado or p.deitado or (p.quieto or 0) > agora then
                    if p.dir and not deitado and not p.deitado then pcall(function() a:GetController():StopMovement() end) end   -- desconfiou: o caminho pedido por nós para também
                    p.dir, p.ponto = nil, nil
                    return
                end
                if p.chegou then
                    if d <= volta then p.dir = nil; return end
                    p.chegou, p.volta, p.rota = false, true, nil
                elseif d < roda - 100 or LG.distancia(l, p.alvo.X, p.alvo.Y) < 200 then
                    p.chegou, p.dir = true, nil
                    h.chegou = h.chegou or os.time()
                    return
                end
                if (not p.rota or agora - p.rotaEm > 20) and not pediu then     -- um caminho por passada
                    pediu, p.rotaEm, p.k, p.ponto = true, agora, 1, nil
                    p.rota = caminho(a, l, p.alvo)
                end
                if not p.rota then return end
                while p.rota[p.k + 1] do                               -- passou do canto do caminho, mesmo de lado: não volta para pisar nele
                    local q, s = p.rota[p.k], p.rota[p.k + 1]
                    local dq = LG.distancia(l, q.X, q.Y)
                    if dq >= 150 and (dq >= 500 or LG.distancia(l, s.X, s.Y) > LG.distancia(q, s.X, s.Y)) then break end
                    p.k = p.k + 1
                end
                local w = p.rota[p.k]
                local ang = math.atan(w.Y - l.Y, w.X - l.X)
                if agora - (p.vistoEm or 0) > 3 then                   -- andando e sem sair do lugar: caminho novo e um passo de lado
                    if p.dir and p.empurra and p.vx and (l.X - p.vx) ^ 2 + (l.Y - p.vy) ^ 2 < 60 ^ 2 then
                        p.preso, p.rota, p.ladoAte = p.preso + 1, nil, agora + 1.5
                        p.lado = math.rad(p.preso % 2 == 1 and 70 or -70)
                        if p.preso >= 15 then fora = "preso"; return end
                    elseif p.dir then p.preso = 0 end
                    p.vistoEm, p.vx, p.vy = agora, l.X, l.Y
                end
                if (p.ladoAte or 0) > agora then ang = ang + p.lado end
                p.dir = { X = math.cos(ang), Y = math.sin(ang), Z = 0 }
                if p.ax then p.andou = (p.andou or 0) + math.min(300, math.sqrt((l.X - p.ax) ^ 2 + (l.Y - p.ay) ^ 2)) end
                p.ax, p.ay = l.X, l.Y
                p.max = not b.anda and p.calmo or d <= b.anda and (b.manso and p.calmo or p.passo) or p.trote
                -- o caminho do jogo até um ponto adiante: é ele que faz as pernas andarem. Pede de novo quando o ponto muda ou quando o jogo o
                -- largou; se a simulação manda andar para outro canto, quem refaz é C.quadro, no mesmo quadro
                if not p.rota then return end                          -- acabou de se achar preso: caminho novo na próxima passada
                local k = p.k
                while p.rota[k + 1] and LG.distancia(l, p.rota[k].X, p.rota[k].Y) < ADIANTE do k = k + 1 end
                local faz = agora - (p.pedido or 0)
                if p.ponto ~= k or (c.PathFollowingStatus ~= 3 and faz > 0.3) then
                    p.pedido, p.ponto, p.quer = agora, k, p.rota[k]
                    a:GetController():MoveToLocation(p.rota[k], 50.0, false, false, false, false, nil, true)
                end
                local okA, anda = pcall(function() return a.Mesh:GetAnimInstance().bIsMoving end)
                if not okA or anda ~= false then p.parado = nil else p.parado = p.parado or agora end
                p.empurra = p.parado == nil or agora - p.parado > ESPERA_S        -- longe da vista a animação pode nem rodar: empurra assim mesmo
            end)
            if okP then p.erros = nil else p.erros, p.dir = (p.erros or 0) + 1, nil; if p.erros > 10 then fora = "erro " .. tostring(eP) end end
        end
        if fora then h.saiu = (h.saiu and h.saiu .. ", " or "") .. fora; table.remove(h.animais, i) end
    end
    if h.susto or h.morreu then return "susto" end
    if #h.animais == 0 then return "vazio" end
    if h.avisa then                                             -- quem mais andou grita: ao aceitar e a cada 100 m (quem toca é o comedouro)
        local q = nil
        for _, p in ipairs(h.animais) do if p.dir and (not q or (p.andou or 0) > (q.andou or 0)) then q = p end end
        if q and (q.andou or 0) >= (h.gritoCm or 0) and agora - (h.gritoEm or -99) >= GRITO_S then
            h.gritou, h.gritoEm, h.gritoCm = (h.gritou or 0) + 1, agora, (q.andou or 0) - (q.andou or 0) % GRITO + GRITO
            h.grita = q.nome
        end
    end
    if b.segura then return nil end
    -- 30/12 17h11 (dono: "o ideal é só parar de chamar quando todos chegarem"): os minutos de visita contam de quando chegou o último
    local todos = true
    for _, p in ipairs(h.animais) do if not p.chegou then todos = false; break end end
    if todos then h.todos = h.todos or os.time() end
    if h.todos and os.time() - h.todos >= (b.fica_s or C.FICA_S) then return "ficou" end
    -- faltou alguém: não espera para sempre, mas quem chegou também tem a visita inteira
    if not h.todos and os.time() - h.desde >= (b.vem_s or C.VEM_S) and (not h.chegou or os.time() - h.chegou >= (b.fica_s or C.FICA_S)) then return h.chegou and "ficou" or "não veio" end
    return nil
end

-- a cada quadro: empurra quem está vindo e segura o grito de resposta à chamada (29/12 17h56; o jogo religa a chave a cada mudança de
-- estado, por isso a cada quadro). Grito de alarme (4 e 5) passa.
function C.quadro(h, grita, b)
    for _, p in ipairs(h.animais) do
        local a = LG.ator(p.nome)
        if a then
            pcall(function()
                local c = a.AnimalBehaviourComp
                local v = c.Vocalization
                if grita then v = nil
                elseif v == 4 or v == 5 then
                    if not c.bCanExecuteVocalization then c.bCanExecuteVocalization = true end
                else
                    if c.bCanExecuteVocalization then c.bCanExecuteVocalization = false end
                    if v ~= 255 then c.Vocalization = 255 end
                end
                if p.dir and not SUSTO[estado(c)] then
                    -- 30/12 17h25 (dono: "tentam voltar e são forçados… viram para trás e depois para frente"): a simulação troca o destino do
                    -- bicho pelo dela (o pasto, a uns 400 m) e ele ia para lá até o nosso pedido seguinte, às vezes por 16 s
                    if p.quer then
                        local ai = a:GetController()
                        local q = ai:GetImmediateMoveDestination()
                        if (q.X - p.quer.X) ^ 2 + (q.Y - p.quer.Y) ^ 2 > 200 ^ 2 then ai:MoveToLocation(p.quer, 50.0, false, false, false, false, nil, true) end
                    end
                    if c.BehaviourStateValue ~= (p.andar or 2) then c.BehaviourStateValue = p.andar or 2 end
                    a.CharacterMovement.MaxWalkSpeed = p.max
                    if p.empurra then a:AddMovementInput(p.dir, 1.0, true) end
                elseif p.chegou and b and not SUSTO[estado(c)] then
                    -- já chegou: passeia por perto, mas o caminho que o tiraria da roda não começa (antes ele saía e era trazido de volta)
                    local ai = a:GetController()
                    local q = ai:GetImmediateMoveDestination()
                    if (q.X ~= 0 or q.Y ~= 0) and LG.distancia(q, b.x, b.y) > (b.volta or VOLTA) then ai:StopMovement() end
                end
            end)
        end
    end
end

return C
