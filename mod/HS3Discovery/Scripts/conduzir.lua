-- Condução de um bando até o comedouro (30/12, dono: "tente assumir o controle de um coiote e levar ele direto pro comedouro"; "faça para
-- todas as espécies de comedouros, opção trote; mantenha a percepção deles e os sustos; escolhe um bando que está mais próximo").
-- Receita medida em docs/descobertas-tecnicas-hs3.md ("Assumir o controle de um bicho"):
--  * a cada quadro, MaxWalkSpeed + AddMovementInput na direção do próximo ponto do caminho. O cérebro do bicho (simulação do jogo) segue
--    ligado: ele continua vendo, ouvindo e sentindo cheiro. Assustou, atacou ou fugiu: o bando inteiro é solto na hora;
--  * o caminho vem da malha de navegação do jogo (desvia de pedra, cerca e barranco). Sem caminho, linha reta;
--  * o trote é o de cada bicho: o primeiro ciclo de animação depois do passo (AnimDataComponent.SpeedAnimData).
--  * a mais de uns 400 m de você o jogo usa um andar simplificado, de velocidade fixa (1,1 a 2,1 m/s, medido 30/12 12h54); o trote aparece
--    quando o bando chega mais perto.
-- Nada de UObject guardado: só o nome do ator (texto) e números.
-- 30/12 13h10: usado também por guiados.lua (Espreita, ameaças e História). O lugar b pode trazer: ids = { ["123"] = true } (bichos certos,
-- pelo número do jogo), dono (quem conduz), roda e volta (cm), fica_s e vem_s, segura (fica na zona até alguém tirar a ordem) e grita
-- (não cala a resposta à chamada).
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
local ELO, MAX = 10000, 10                      -- cm: distância entre dois do mesmo bando; quantos conduz
local RODA, VOLTA, LONGE = 600, 1900, 200000     -- cm: onde cada um para em volta do comedouro; saiu disso, volta no passo; perdeu-se
local SUSTO = { [8] = true, [16] = true, [32] = true, [64] = true, [128] = true, [2048] = true }    -- fugindo, espreitando, atacando, investindo, voando, acuado
C.FICA_S, C.VEM_S = 480, 1500                    -- quanto o bando fica por perto; desiste de quem não chega
local LG = nil
function C.usar(lg) LG = lg end

local function estado(b) local v = b.AnimalState; return v and v >= 0 and v & 4095 or 0 end

-- velocidade do passo e do trote deste bicho (cm/s); a do jogo sai 3/4 do MaxWalkSpeed (medido: 59 -> 44, 220 -> 165)
local function ritmo(a)
    local passo, limite, trote = nil, nil, nil
    pcall(function()
        a.AnimDataComponent.SpeedAnimData:ForEach(function(_, s)
            local q = s:get()
            if q.bIsWalk then passo, limite, trote = q.CycleSpeed, q.SpeedLimit, nil
            elseif passo and not trote and q.CycleSpeed > 0 then trote = q.CycleSpeed end
        end)
    end)
    if not passo then return 80, 220 end
    -- acima do SpeedLimit do passo o jogo já mostra o trote; perto do CycleSpeed do trote a pata não escorrega. Teto de 4 m/s (veado)
    return passo * 1.2 / 0.75, math.max(limite * 1.15, math.min((trote or 0) * 0.95, 400)) / 0.75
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
    while h.animais[i] and #h.animais < MAX do                  -- quem está a até 100 m de um do bando é do bando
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
        if a then p.passo, p.trote = ritmo(a) end
        p.passo, p.trote, p.preso = p.passo or 80, p.trote or 220, 0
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
        local fora = a == nil or deOutro(p.nome, b.dono)
        if not fora then
            _G.HS3_GUIADOS[p.nome] = { b.dono, agora + OCUPA_S }
            local okP = pcall(function()
                local c, l = a.AnimalBehaviourComp, a:K2_GetActorLocation()
                local st, d = estado(c), LG.distancia(l, b.x, b.y)
                p.d = d
                if c.bIsDead then fora, h.morreu = true, true; return end
                if SUSTO[st] then h.susto = true; p.dir = nil; return end
                if d > LONGE then fora = true; return end
                if c.bIsAlerted then p.quieto = agora + 5 end          -- desconfiou: fica por conta dele
                p.comendo = st == 256                          -- comendo, o jogo o puxa de volta ao pasto: só a chamada tira dali
                local deitado = st == 512
                if deitado then p.deitado = true end
                if not deitado and agora - (p.viu or 0) > 1 then
                    p.viu, p.deitado = agora, false
                    pcall(function() local an = a.Mesh:GetAnimInstance(); p.deitado = an.bIsInLayingState == true or an.bIsResting == true or an.bIsSleeping == true end)
                end
                if deitado or p.deitado or (p.quieto or 0) > agora then p.dir = nil; return end
                if p.chegou then
                    if d <= volta then p.dir = nil; return end
                    p.chegou, p.volta, p.rota = false, true, nil
                elseif d < roda - 100 or LG.distancia(l, p.alvo.X, p.alvo.Y) < 200 then
                    p.chegou, p.dir = true, nil
                    h.chegou = h.chegou or os.time()
                    return
                end
                if (not p.rota or agora - p.rotaEm > 20) and not pediu then     -- um caminho por passada
                    pediu, p.rotaEm, p.k = true, agora, 1
                    p.rota = caminho(a, l, p.alvo)
                end
                if not p.rota then return end
                while p.rota[p.k + 1] and LG.distancia(l, p.rota[p.k].X, p.rota[p.k].Y) < 150 do p.k = p.k + 1 end
                local w = p.rota[p.k]
                local ang = math.atan(w.Y - l.Y, w.X - l.X)
                if agora - (p.vistoEm or 0) > 3 then                   -- andando e sem sair do lugar: caminho novo e um passo de lado
                    if p.dir and p.vx and (l.X - p.vx) ^ 2 + (l.Y - p.vy) ^ 2 < 60 ^ 2 then
                        p.preso, p.rota, p.ladoAte = p.preso + 1, nil, agora + 1.5
                        p.lado = math.rad(p.preso % 2 == 1 and 70 or -70)
                        if p.preso >= 15 then fora = true; return end
                    elseif p.dir then p.preso = 0 end
                    p.vistoEm, p.vx, p.vy = agora, l.X, l.Y
                end
                if (p.ladoAte or 0) > agora then ang = ang + p.lado end
                p.dir = { X = math.cos(ang), Y = math.sin(ang), Z = 0 }
                p.max = (p.volta or d < roda + 1900) and p.passo or p.trote
                -- a simulação mandou andar para outro canto: o pedido dela perde para o nosso ponto
                if st == 4 and c.PathFollowingStatus == 3 and agora - (p.pedido or 0) > 1 then
                    p.pedido = agora
                    a:GetController():MoveToLocation(w, 100.0, false, false, false, false, nil, true)
                end
            end)
            if not okP then p.erros, p.dir = (p.erros or 0) + 1, nil; if p.erros > 10 then fora = true end end
        end
        if fora then table.remove(h.animais, i) end
    end
    if h.susto or h.morreu then return "susto" end
    if #h.animais == 0 then return "vazio" end
    if b.segura then return nil end
    if h.chegou and os.time() - h.chegou >= (b.fica_s or C.FICA_S) then return "ficou" end
    if not h.chegou and os.time() - h.desde >= C.VEM_S then return "não veio" end
    return nil
end

-- a cada quadro: empurra quem está vindo e segura o grito de resposta à chamada (29/12 17h56; o jogo religa a chave a cada mudança de
-- estado, por isso a cada quadro). Grito de alarme (4 e 5) passa.
function C.quadro(h, grita)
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
                if p.dir then
                    a.CharacterMovement.MaxWalkSpeed = p.max
                    a:AddMovementInput(p.dir, 1.0, true)
                end
            end)
        end
    end
end

return C
