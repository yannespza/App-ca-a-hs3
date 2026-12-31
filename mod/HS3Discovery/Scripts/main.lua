-- HS3 Companion - mod UE4SS para Hunting Simulator 3
-- Grava o estado do jogo em state.json (a cada 1 s) e os eventos em events.jsonl.
-- Recebe comandos do HS3Companion.exe pelo arquivo cmd.txt.

local function scriptDir()
    local src = debug.getinfo(1, "S").source:gsub("^@", "")
    return (src:match("^(.*[\\/])Scripts[\\/][^\\/]*$")) or ""
end

local okDir, DIR = pcall(scriptDir)
if not okDir or DIR == "" then
    DIR = [[D:\SteamLibrary\steamapps\common\HS3\HS3\Binaries\Win64\ue4ss\Mods\HS3Discovery\]]
end
local LOG_FILE = DIR .. "output.txt"
local STATE_FILE = DIR .. "state.json"
local EVENTS_FILE = DIR .. "events.jsonl"
local CMD_FILE = DIR .. "cmd.txt"
-- Cache dos objetos únicos do jogo (02/12). FindFirstOf varre todos os objetos do jogo a cada chamada e o mod fazia
-- dezenas por segundo (só o controle do jogador: 30 lugares); quando o objeto não existe (menu, tela inicial) a
-- varredura vai até o fim, e o jogo engasgava ao abrir o ESC. Agora: achado vale 10 s (conferido com IsValid a cada
-- uso); não achado espera 2 s antes de procurar de novo. Troca de mapa limpa tudo (HS3_LIMPAR_CACHE).
-- Só guarda atores e componentes, que podem ser guardados; texturas nunca (ver descobertas).
local FindFirstOfJogo = FindFirstOf
local cacheObj = {}
-- 09/12 21h45 (3ª queda 0x34 ao entrar na reserva, sempre na 1ª leitura de lista do save depois das barracas): logo
-- depois de carregar, a memória ainda tem a cópia velha dos objetos do save (do menu/rancho), à espera do jogo apagar,
-- e o FindFirstOf devolve a mais antiga. Para os objetos do save, a cópia mais nova (a última da lista), nunca o modelo.
local SO_O_MAIS_NOVO = { NavigationSaveData = true, HS3StoreSaveGame = true, HS3ReputationSaveSlotChunk = true,
    HS3WeaponSaveSlotChunk = true, HS3CharacterAssetSaveGame = true }
local function maisNovo(nome)
    local achado = nil
    for _, o in ipairs(FindAllOf(nome) or {}) do
        if o ~= nil and o:IsValid() and not o:GetFullName():find("Default__", 1, true) then achado = o end
    end
    return achado
end
function FindFirstOf(nome)
    local agora = os.time()
    local c = cacheObj[nome]
    if c then
        if c.o then
            if agora - c.t < 10 and c.o:IsValid() then return c.o end
        elseif agora - c.t < 2 then
            return nil
        end
    end
    local o
    if SO_O_MAIS_NOVO[nome] then o = maisNovo(nome) else o = FindFirstOfJogo(nome) end
    if o ~= nil and not o:IsValid() then o = nil end
    cacheObj[nome] = { o = o, t = agora }
    return o
end
_G.HS3_LIMPAR_CACHE = function() cacheObj = {} end

local climaCache = { t = 0 }  -- 07/12: clima e previsão (só números/texto), relidos a cada 30 s
local ventoCache = { t = 0 }   -- vento e ruído do caçador (números), relidos a cada 3 s
local nomeJogador = nil           -- nome do caçador no jogo (PlayerState:GetPlayerName)
local VENDOR = "NPC.Vendor.SportsShooter"

------------------------------------------------------------------ utilidades
local function log(msg)
    print("[HS3Companion] " .. msg .. "\n")
    local f = io.open(LOG_FILE, "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S ") .. msg .. "\n"); f:close() end
end

local function jsonEncode(v)
    local t = type(v)
    if t == "nil" then return "null"
    elseif t == "boolean" then return v and "true" or "false"
    elseif t == "number" then
        if v ~= v or v == math.huge or v == -math.huge then return "null" end
        if math.type and math.type(v) == "integer" then return tostring(v) end
        return string.format("%.4f", v)
    elseif t == "string" then
        return '"' .. v:gsub('[%c"\\]', function(c)
            local map = { ['"'] = '\\"', ['\\'] = '\\\\', ['\n'] = '\\n', ['\r'] = '\\r', ['\t'] = '\\t' }
            return map[c] or string.format("\\u%04x", c:byte())
        end) .. '"'
    elseif t == "table" then
        if #v > 0 or next(v) == nil then
            local parts = {}
            for i = 1, #v do parts[i] = jsonEncode(v[i]) end
            return "[" .. table.concat(parts, ",") .. "]"
        end
        local parts = {}
        for k, val in pairs(v) do parts[#parts + 1] = jsonEncode(tostring(k)) .. ":" .. jsonEncode(val) end
        return "{" .. table.concat(parts, ",") .. "}"
    end
    return "null"
end

local function tagName(tag)
    local ok, s = pcall(function() return tag.TagName:ToString() end)
    return ok and s or nil
end

local function valid(o) return o ~= nil and o:IsValid() end

-- 28/12 (dono: "tudo relacionado ao mod só seria lido após entrar na reserva e uns segundos depois e não no menu, porque
-- esse tipo de erro já havia dado antes"; às 10h55 o jogo caiu no menu principal no 1º segundo depois dos 60 s de calma,
-- com os ganchos já ligados ali). Regra: no MENU PRINCIPAL (mapa do rancho sem o save aberto) o mod só confere em que
-- mapa está. Ganchos, e o que depende dos bichos, só dentro de uma RESERVA, ESPERA_MUNDO_S depois de entrar. O casarão
-- (mesmo mapa do menu, mas com o save aberto) só tem as leituras leves e a sala de troféus, também depois da espera.
local MUNDO = { mapa = nil, desde = 0, ok = false, okDesde = 0 }
local ESPERA_MUNDO_S = 20
local function ehReserva(m) return type(m) == "string" and not m:find("Hub") and not m:find("Menu") end
local function naReserva(seg) return ehReserva(MUNDO.mapa) and os.time() - MUNDO.desde >= (seg or ESPERA_MUNDO_S) end
local function noMundo(seg) return MUNDO.ok and os.time() - MUNDO.okDesde >= (seg or ESPERA_MUNDO_S) end
local function anotarMundo(st)
    local m = type(st) == "table" and st.mapa or nil
    if m ~= MUNDO.mapa then MUNDO.mapa = m; MUNDO.desde = os.time() end
    local ok = type(st) == "table" and st.ok == true
    if ok ~= MUNDO.ok then MUNDO.ok = ok; MUNDO.okDesde = os.time() end
end
_G.HS3_NA_RESERVA = naReserva

-- 23/12 (usuário: "rode o jogo e o mod à procura de erros, falhas e otimização"): quanto cada parte do mod gasta da
-- linha do jogo. Tudo aqui roda entre dois quadros: 50 ms numa parte = uma travadinha na tela. Soma por nome
-- (vezes, total e a pior vez), grava em tempos.json a cada minuto e avisa no registro a parte que passou de 50 ms
-- (no máximo 1 aviso por minuto de cada uma). os.clock() no Windows conta o relógio de parede, de 1 em 1 ms.
local TEMPO = { partes = {}, ordem = {}, desde = os.time(), aviso = {} }
function TEMPO.soma(nome, seg)
    local p = TEMPO.partes[nome]
    if not p then p = { n = 0, s = 0, max = 0 }; TEMPO.partes[nome] = p; TEMPO.ordem[#TEMPO.ordem + 1] = nome end
    p.n = p.n + 1; p.s = p.s + seg
    if seg > p.max then p.max = seg end
    if seg >= 0.05 and os.time() - (TEMPO.aviso[nome] or 0) >= 60 then
        TEMPO.aviso[nome] = os.time()
        log(string.format("lento: %s levou %d ms", nome, math.floor(seg * 1000 + 0.5)))
    end
end
-- mede do instante t0 até agora e devolve o agora (para medir a parte seguinte)
function TEMPO.marca(nome, t0)
    local t = os.clock()
    TEMPO.soma(nome, t - t0)
    return t
end
function TEMPO.gravar(arquivo)
    local lista = {}
    for _, nome in ipairs(TEMPO.ordem) do
        local p = TEMPO.partes[nome]
        lista[#lista + 1] = { nome = nome, vezes = p.n, total_ms = math.floor(p.s * 1000 + 0.5), max_ms = math.floor(p.max * 1000 + 0.5) }
    end
    local f = io.open(arquivo, "w")
    if f then f:write(jsonEncode({ ts = os.time(), desde = TEMPO.desde, partes = lista })); f:close() end
end
local zonasFeitas = nil
local calmoAte = os.time() + 60   -- os.time(): até quando evitar leituras extras (jogo abrindo, mapa carregando, viagem)
-- 09/12 (usuário: "precisa ser 90 s? não pode ser 20, 30?"): depois de uma VIAGEM, as leituras leves voltam antes.
-- leveAte: cão, chão e estrutura (só posição/números do próprio ator, como a posição do caçador, que nunca para): 10 s.
-- animaisAte: posição dos animais em volta (o jogo cria os da região nova nesses segundos): 30 s.
-- O resto (barracas 3D, ícones no mapa do jogo, listas do save, contratos, pontos, peso) continua nos 90 s do calmoAte.
-- Ao abrir o jogo, trocar de mapa e passar o tempo, os três andam juntos (o jogo inteiro está carregando).
local leveAte, animaisAte = calmoAte, calmoAte
-- 10/12 08h11 (usuário: "sei dos riscos… queria os cães chegarem mais rápido no app"): o cão tem prazo próprio. Ao
-- entrar na reserva e depois de uma viagem, 15 s (antes 90 s). As quedas 0x34 vinham da lista de descobertas do save,
-- que segue nos 5 min (ver descobertas); a leitura do cão é só posição e números dos próprios cães.
local caoAte = calmoAte
local caoAlcanceAplicado = nil   -- 10/12: texto do cao_alcance.txt já posto no jogo (aplicarAlcanceCao)
local CAO_ESPERA_S = 15
local function calmoTudo(ate)
    calmoAte = ate
    leveAte, animaisAte = math.max(leveAte, ate), math.max(animaisAte, ate)
    caoAte = math.max(caoAte, ate)
end
-- 07/12 (queda 0x34 às 06:38, 7 s depois do fim do calmo de um teleporte, com 12 ícones e 6 barracas 3D postos no
-- mesmo instante): leituras de lista dentro de lista (descobertas do save, reputação, pontos, contratos, horários,
-- troféus, calibres) só 30 s depois do fim do calmo e 15 s depois que o mod mexeu no mapa do jogo (barracas.lua e
-- barraca3d.lua anotam _G.HS3_MAPA_MEXEU). Ícones e barracas vêm primeiro; as leituras pesadas, depois.
-- 08/12 19h22 (mesma queda 0x34 ao entrar na reserva, v0.1.377): 12 barracas 3D postas uma a cada 2 s e, 15 s depois
-- da última, três leituras pesadas em 3 s (horários, contratos, pontos e zonas). Agora: 45 s depois de mexer no mapa
-- e uma leitura de lista dentro de lista por vez, com pelo menos 4 s entre elas (vezDaLista).
local function listasLivres()
    local agora = os.time()
    return agora > calmoAte + 30 and agora - (_G.HS3_MAPA_MEXEU or 0) >= 45
end
-- leituras leves de lista (clima, moedas): esperam 2 s depois de uma pesada, sem tomar a vez das pesadas
local function listaSossegada()
    return listasLivres() and os.time() - (_G.HS3_LISTA_LIDA or 0) >= 2
end
local function vezDaLista()
    if not listasLivres() or os.time() - (_G.HS3_LISTA_LIDA or 0) < 4 then return false end
    _G.HS3_LISTA_LIDA = os.time()
    return true
end
-- 09/12 22h (4ª queda 0x34 ao entrar na reserva, lista dentro de lista): nos primeiros 5 min depois de entrar numa
-- reserva, cada leitura pesada deixa o nome no registro ANTES de começar; se o jogo cair, a última linha diz qual foi.
_G.HS3_ENTROU_EM = 0
local function marcaLeitura(nome)
    if os.time() - (_G.HS3_ENTROU_EM or 0) < 300 then log("lendo: " .. nome) end
end
_G.HS3_MARCA_LEITURA = marcaLeitura

local seq = 0
local function emit(kind, data)
    seq = seq + 1
    data.tipo = kind
    data.seq = seq
    data.ts = os.time()
    local f = io.open(EVENTS_FILE, "a")
    if f then f:write(jsonEncode(data) .. "\n"); f:close() end
end

------------------------------------------------------------------ leitura do estado
-- Listas dentro de listas (pontos de campo por mapa, reputação por mapa e vendedor) são lidas só a cada
-- 10 s e guardadas como números: ler esse tipo de dado o tempo todo já fechou o jogo (ver mochila.lua).
local lentos = { quando = 0, pontos_campo = nil, reputacao = nil }
local caoCache = { nomes = nil, ultimo = nil, lista = nil, tick = 0 }   -- só números/texto: nunca guardar objeto do jogo entre leituras
local estrCache = { tick = 0, dentro = nil, mapa = nil, mapaDesde = 0 }   -- estrutura de caça em que o caçador está (só texto/números)
-- 19/12 08h40 (queda ao viajar da Sede para o Colorado: ACCESS_VIOLATION lendo 0x18, laço do jogo → 5 pcall →
-- função de UObject): o caçador voltou à reserva dentro de uma torre; a procura da estrutura rodou no 1º segundo do
-- mapa novo (o readState roda antes do periodic, que é quem liga o período calmo) e pediu GetClass/GetFName de uma
-- estrutura que o jogo ainda montava. Agora a procura espera o mapa ficar 20 s igual, e cada objeto é conferido antes.
local ESTR_ESPERA_S = 20
-- 28/12 14h12 (medido com o jogo aberto, dev\menu_ver.lua): o menu principal e a tela de título são o próprio rancho, com
-- o caçador lá dentro. Na 1ª vez o save ainda não está aberto, mas VOLTANDO de uma reserva ele continua aberto, e a
-- v0.1.587 tratava esse menu como o casarão: lia tudo ali (estado com ok = true, mochila, sala de troféus).
-- O que distingue: no menu a câmera é outra (o controle olha por um CineCameraActor, não pelo caçador) e a janela
-- W_HS3MainMenu_C está ativa; andando no casarão a vista é o próprio caçador e essa janela não está ativa.
-- Na dúvida (leitura falhou) é menu: nada é lido.
local function menuNaTela(pc)
    local menu = true
    pcall(function()
        local pawn, vista = pc.Pawn, pc:GetViewTarget()
        if not valid(pawn) or not valid(vista) then return end
        if vista:GetFullName() ~= pawn:GetFullName() then return end
        local w = FindFirstOf("W_HS3MainMenu_C")
        if valid(w) and w:IsActivated() then return end
        menu = false
    end)
    return menu
end

local function readState()
    local s = { ok = false, ts = os.time() }
    local pc = FindFirstOf("HS3PlayerController")
    if not valid(pc) then return s end

    -- mapa atual. Nunca chamar GetClass() no corpo aqui: vazio (jogo abrindo) isso derruba o jogo.
    pcall(function()
        local pawn = pc.Pawn
        if not valid(pawn) then return end
        local full = pawn:GetFullName()
        s.mapa_caminho = full:match("%s(/[^%.]+)%.")
        s.mapa = s.mapa_caminho and s.mapa_caminho:match("([^/]+)$")
    end)
    -- 19/12: mapa novo visto aqui (o readState roda antes do periodic): as leituras leves (cão, chão, estrutura) já
    -- esperam o período calmo neste mesmo segundo, em vez de rodar uma vez com o mapa ainda montando
    if s.mapa and s.mapa ~= estrCache.mapaEstado then
        if estrCache.mapaEstado ~= nil then calmoTudo(math.max(calmoAte, os.time() + 60)) end
        estrCache.mapaEstado = s.mapa
    end

    -- menu principal: daqui para baixo nada é lido (regra de 28/12)
    local store = FindFirstOf("HS3StoreSaveGame")
    if not ehReserva(s.mapa) and (not valid(store) or menuNaTela(pc)) then return s end

    -- nome do caçador no jogo (o mesmo da tela de abate, "Atirador"): lido uma vez e guardado como texto (02/12)
    if not nomeJogador then
        pcall(function()
            local n = pc.PlayerState:GetPlayerName():ToString()
            if n and n ~= "" then nomeJogador = n end
        end)
    end
    s.jogador = nomeJogador

    -- posição e direção
    pcall(function()
        local loc = pc.Pawn:K2_GetActorLocation()
        s.pos = { x = loc.X, y = loc.Y, z = loc.Z }
        local rot = pc:GetControlRotation()
        s.yaw = rot.Yaw
    end)
    -- vento (para o card de som: o vento leva o seu cheiro até o animal?) e o quanto você está sendo ouvido
    -- (02/12). Lidos a cada 3 s (FindFirstOf varre os objetos do jogo); só os números ficam guardados.
    if os.time() - (ventoCache.t or 0) >= 3 then
        ventoCache.t = os.time()
        pcall(function()
            local env = FindFirstOf("EnvironmentManagerComponent")
            if env and env:IsValid() then
                ventoCache.vento = { angulo = env.WindAngle }
            end
        end)
        pcall(function()
            local d = FindFirstOf("HS3AttributeSet_Detection")
            if d and d:IsValid() then
                ventoCache.ruido = d.SoundDetectionFactor.CurrentValue
                -- 07/12 (usuário): como os bichos te percebem agora (roupa + postura), para o mostrador do mapa
                ventoCache.percepcao = { visao = d.VisualDetectionFactor.CurrentValue, som = d.SoundDetectionFactor.CurrentValue,
                    cheiro = d.SmellDetectionFactor.CurrentValue, estrutura = d.InHuntingStructure.CurrentValue }
            end
        end)
    end
    s.vento, s.ruido, s.percepcao = ventoCache.vento, ventoCache.ruido, ventoCache.percepcao
    -- 07/12 (usuário: card do clima): clima de agora, previsão (início e fim em minutos desde o ano 1, como o
    -- DateTime do jogo) e a data do jogo. Lista de structs: a cada 30 s e só com as listas livres.
    -- 07/12 12h39 (queda no MENU, ACCESS_VIOLATION lendo 0x18): no menu o clima atual é um objeto vazio e GetFName() em
    -- objeto vazio lê o nome no endereço 0x18 e derruba o jogo (pcall não segura). Só na reserva e só com objeto válido.
    local naReserva = s.mapa and not s.mapa:find("Hub") and not s.mapa:find("Menu")
    if not naReserva then climaCache.v = nil end
    if naReserva and os.time() - (climaCache.t or 0) >= 30 and listaSossegada() then
        climaCache.t = os.time()
        pcall(function()
            local env = FindFirstOf("EnvironmentManagerComponent")
            if not (env and env:IsValid()) then return end
            local c = { data = { env.Year, env.Month, env.Day }, relogio = env.InGameClockSpeed, prev = {} }
            local w = env.CurrentWeatherCondition
            if w and type(w) == "userdata" and w:IsValid() then
                pcall(function() c.atual = w:GetFName():ToString() end)
            end
            pcall(function() c.transicao = env.bIsTransitioning end)
            env.CurrentWeatherForecast.Entries:ForEach(function(_, e)
                local x = e:get()
                if #c.prev < 12 then
                    c.prev[#c.prev + 1] = { c = x.WeatherConditionAssetId.PrimaryAssetName:ToString(),
                        ini = x.StartDateInTicks // 600000000, fim = x.EndDateInTicks // 600000000 }
                end
            end)
            climaCache.v = c
        end)
    end
    s.clima = climaCache.v

    -- moedas
    if valid(store) then
        s.moedas = {}
        pcall(function()
            store.CurrencyTypeList:ForEach(function(_, e)
                local it = e:get()
                local n = tagName(it.CurrencyType)
                if n then s.moedas[n] = it.CurrencyAmount end
            end)
        end)
    end
    local lerLentos = os.time() - lentos.quando >= 10 and listaSossegada()   -- listas dentro de listas: nunca durante carregamento
    if lerLentos and valid(store) then
        marcaLeitura("pontos de campo e reputação")
        local pontos = {}
        pcall(function()
            store.LevelSpecificCurrencies:ForEach(function(k, v)
                local name = k:get().PrimaryAssetName:ToString()
                v:get().Currencies:ForEach(function(_, e)
                    local it = e:get()
                    if tagName(it.CurrencyType) == "Currency.Level.FieldPoints" then
                        pontos[name] = it.CurrencyAmount
                    end
                end)
            end)
        end)
        lentos.pontos_campo = pontos
    end

    -- reputação por mapa
    local rep = lerLentos and FindFirstOf("HS3ReputationSaveSlotChunk")
    if rep and valid(rep) then
        local lista = {}
        pcall(function()
            rep.ReputationSaveDataPerMap:ForEach(function(k, v)
                local name = k:get().PrimaryAssetName:ToString()
                v:get().ReputationPerVendor:ForEach(function(vk, vv)
                    local d = vv:get()
                    lista[#lista + 1] = {
                        mapa = name, vendedor = tagName(vk:get()),
                        valor = d.Reputation, sequencia = d.ReputationStreak }
                end)
            end)
        end)
        lentos.reputacao = lista
    end
    if lerLentos then lentos.quando = os.time() end
    s.pontos_campo, s.reputacao = lentos.pontos_campo, lentos.reputacao

    pcall(function()
        local nav = FindFirstOf("NavigationPlayerStateComponent")
        if not valid(nav) then return end
        local q = nav.QuickWaypoint
        local t = q.Transform.Translation
        -- sem pino o jogo deixa Hash -1 (ou 0) e a posição zerada
        if q.Hash == 0 or q.Hash == -1 or (t.X == 0 and t.Y == 0) then return end
        -- 20/12 (usuário: "quando eu tiro o pino no jogo ele permanece no app"; sonda_pino1): tirado pelo jogo, o pino
        -- some da tela mas o QuickWaypoint fica com o mesmo Hash e a posição. O que some é o marcador no mundo
        -- (InWorldMarkers com o mesmo Hash). Pino de verdade = existe esse marcador.
        local tem = false
        pcall(function()
            nav.InWorldMarkers:ForEach(function(_, el)
                if not tem and el:get().ActorData.Hash == q.Hash then tem = true end
            end)
        end)
        if tem then s.pino_jogo = { x = t.X, y = t.Y, z = t.Z } end
    end)
    pcall(function()
        -- 1 = andando no chão (MOVE_Walking); 3 = caindo. O app só guarda "último local" com o caçador no chão
        local pawn = FindFirstOf("HS3PlayerController").Pawn
        if not valid(pawn) or os.time() <= leveAte then return end
        local mm = pawn.CharacterMovement.MovementMode
        s.chao = (mm == 1 or mm == 2)
    end)
    -- dentro de estrutura de caça (torre, esconderijo): a cada 2 s; o tipo só é procurado ao entrar
    pcall(function()
        if s.mapa ~= estrCache.mapa then estrCache.mapa = s.mapa; estrCache.mapaDesde = os.time(); estrCache.dentro = nil end
        if os.time() <= leveAte or not s.mapa or os.time() - estrCache.mapaDesde < ESTR_ESPERA_S then return end
        estrCache.tick = estrCache.tick + 1
        if estrCache.tick % 2 ~= 0 then if estrCache.dentro then s.estrutura = estrCache.dentro end; return end
        local d = FindFirstOf("HS3AttributeSet_Detection")
        if not valid(d) or (d.InHuntingStructure.CurrentValue or 0) <= 0 then estrCache.dentro = nil; return end
        if not estrCache.dentro then
            local pawn = FindFirstOf("HS3PlayerController").Pawn
            if not valid(pawn) then return end
            local p = pawn:K2_GetActorLocation()
            local melhor, md, mz = nil, 1e18, 0
            local lista = FindAllOf("HuntingStructureActor") or {}
            for i, a in ipairs(lista) do
                if i > 200 then break end
                pcall(function()
                    if not valid(a) then return end
                    local cl = a:GetClass()
                    if not valid(cl) then return end
                    local t = a:K2_GetActorLocation()
                    local dd = (t.X - p.X) ^ 2 + (t.Y - p.Y) ^ 2
                    if dd < md then md, melhor, mz = dd, cl:GetFName():ToString(), t.Z end
                end)
            end
            estrCache.dentro = { classe = melhor, altura_m = math.floor((p.Z - mz) / 10 + 0.5) / 10, dist_m = math.floor(math.sqrt(md) / 100) }
        end
        s.estrutura = estrCache.dentro
    end)
    pcall(function()
        local e = FindFirstOf("EnvironmentManagerComponent")
        if e and e:IsValid() then
            s.hora = e.CurrentSolarTime
        end
    end)
    -- cão em campo (só leitura; sonda 28/11): posição, estado, raça, energia e nome.
    -- 09/12 (Advanced Dogs: até 3 cães; sonda_caes1): todos os cães em campo em s.caes, com o ferimento de cada um
    -- (CompanionBehaviourComponent.CompanionInjury: 0 nenhum, 1 esquerda, 2 direita); s.cao continua sendo o primeiro.
    pcall(function()
        if os.time() <= caoAte or not s.mapa or s.mapa:find("Hub") or s.mapa:find("Menu") then caoCache.ultimo = nil; caoCache.lista = nil; return end
        caoCache.tick = caoCache.tick + 1
        if caoCache.tick % 2 == 0 and caoCache.ultimo then s.cao, s.caes = caoCache.ultimo, caoCache.lista; return end   -- lê a cada 2 s
        caoCache.nomes = caoCache.nomes or {}
        local lista = {}
        for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
            if #lista < 3 and c:IsValid() and not c:GetFullName():find("Default__", 1, true) then
                local t = c:K2_GetActorLocation()
                local cao = { x = t.X, y = t.Y, z = t.Z, estado = c.CompanionState, energia = c.CompanionEnergy }
                pcall(function() cao.raca = c.CompanionBreed.TagName:ToString() end)
                pcall(function() local b = c.CompanionBehaviourComponent; if b and b:IsValid() then cao.ferido = b.CompanionInjury end end)
                local quem = tostring(cao.raca) .. "|" .. c:GetFName():ToString()
                cao.id = quem
                if not caoCache.nomes[quem] then pcall(function() caoCache.nomes[quem] = c:GetCompanionName():ToString() end) end
                cao.nome = caoCache.nomes[quem]
                -- 12/12 (sonda_colete1; usuário: "um ícone pra cada cão na cor do colete"): CompanionData.Cosmetics tem
                -- HS3ClothingDataAsset:D_DogVest_Browning_ProtectPro_Yellow etc. Guarda o nome do colete (ou da coleira, sem colete).
                caoCache.coletes = caoCache.coletes or {}
                if caoCache.coletes[quem] == nil then
                    local colete, coleira = false, false
                    pcall(function()
                        c.CompanionData.Cosmetics:ForEach(function(_, e)
                            local n = ""
                            pcall(function() n = e:get().PrimaryAssetName:ToString() end)
                            if n:find("DogVest", 1, true) then colete = n elseif n:find("DogCollar", 1, true) then coleira = n end
                        end)
                    end)
                    caoCache.coletes[quem] = colete or coleira
                end
                if caoCache.coletes[quem] then cao.colete = caoCache.coletes[quem] end
                lista[#lista + 1] = cao
            end
        end
        if #lista == 0 then caoCache.ultimo, caoCache.lista = nil, nil; return end
        caoCache.ultimo, caoCache.lista = lista[1], lista
        s.cao, s.caes = lista[1], lista
    end)
    s.ok = s.moedas ~= nil
    return s
end

-- qual save está carregado (o app guarda uma carreira para cada save). Lido a cada 10 s; só leitura.
local slotSave, slotLidoEm, slotLogado = nil, 0, false
local function lerSlot()
    -- não lê durante o carregamento (os saves do jogo estão sendo montados) nem mais de 1 vez a cada 10 s
    if os.time() - slotLidoEm < 10 or os.time() <= calmoAte or not noMundo() then return slotSave end
    slotLidoEm = os.time()
    local achados = {}
    pcall(function()
        for _, o in ipairs(FindAllOf("LocalPlayerSaveGame") or {}) do
            if valid(o) then
                local n = ""
                pcall(function() n = o.SaveSlotName:ToString() end)
                local cls = "?"
                pcall(function() if o == nil or not o:IsValid() then return end; local cl0 = o:GetClass(); if cl0 == nil or not cl0:IsValid() then return end; cls = cl0:GetFName():ToString() end)
                achados[#achados + 1] = cls .. "=" .. n
                if n:lower():find("^saveslot_%d+$") then slotSave = n end
            end
        end
    end)
    if not slotLogado then
        slotLogado = true
        log("save carregado: " .. tostring(slotSave) .. " (" .. table.concat(achados, ", ") .. ")")
    end
    return slotSave
end

local function writeState()
    local ok, st = pcall(readState)
    if not ok then st = { ok = false, erro = tostring(st), ts = os.time() } end
    anotarMundo(st)
    st.slot = lerSlot()
    local tmp = STATE_FILE .. ".tmp"
    local f = io.open(tmp, "w")
    if not f then return end
    f:write(jsonEncode(st)); f:close()
    os.remove(STATE_FILE)
    os.rename(tmp, STATE_FILE)
end

------------------------------------------------------------------ ações (recompensas)
local function credits()
    local v
    pcall(function()
        FindFirstOf("HS3StoreSaveGame").CurrencyTypeList:ForEach(function(_, e)
            local it = e:get()
            if tagName(it.CurrencyType) == "Currency.Credits" then v = it.CurrencyAmount end
        end)
    end)
    return v
end

-- referências já pagas (evita pagar duas vezes o mesmo contrato). 04/12: ficam gravadas em pagos.txt, para valer
-- também depois de fechar e abrir o jogo (o app reenvia pagamento sem confirmação), e dinheiro/reputação só contam
-- como pagos quando deram certo (antes, uma falha marcava a referência e o reenvio era ignorado como "repetido").
local PAGOS_FILE = DIR .. "pagos.txt"
local pagos = {}
do
    local f = io.open(PAGOS_FILE, "r")
    if f then
        local linhas = {}
        for l in f:lines() do
            if l ~= "" then pagos[l] = true; linhas[#linhas + 1] = l end
        end
        f:close()
        if #linhas > 3000 then     -- guarda só as 1500 mais novas
            local g = io.open(PAGOS_FILE, "w")
            if g then
                pagos = {}
                for i = #linhas - 1499, #linhas do pagos[linhas[i]] = true; g:write(linhas[i] .. "\n") end
                g:close()
            end
        end
    end
end
local function jaFeito(recurso, ref)
    if not ref or ref == "" then return false end
    local k = recurso .. ":" .. ref
    if pagos[k] then log("pagamento repetido ignorado: " .. k); return true end
    return false
end
local function marcarPago(recurso, ref)
    if not ref or ref == "" then return end
    local k = recurso .. ":" .. ref
    if pagos[k] then return end
    pagos[k] = true
    local f = io.open(PAGOS_FILE, "a")
    if f then f:write(k .. "\n"); f:close() end
end
local function jaPago(recurso, ref)      -- confere e já marca (cobranças, licença, munição)
    if jaFeito(recurso, ref) then return true end
    marcarPago(recurso, ref)
    return false
end

local function giveCredits(amount, ref)
    if jaFeito("creditos", ref) then
        emit("recompensa", { recurso = "creditos", valor = amount, ok = true, ref = ref, repetido = true }); return
    end
    local before = credits()
    local lib = StaticFindObject("/Script/HS3CoreRuntime.Default__HS3StoreFunctionLibrary")
    local pc = FindFirstOf("HS3PlayerController")
    local ok, err = pcall(function()
        lib:TryAddCurrency(pc, { TagName = FName("Currency.Credits") }, amount)
    end)
    local after = credits()
    local success = ok and before ~= nil and after ~= nil and after > before
    if success or (ok and (before == nil or after == nil)) then marcarPago("creditos", ref) end   -- sem como conferir: conta como pago
    log(string.format("add_credits %d: %s (%s -> %s)", amount, success and "OK" or "FALHOU", tostring(before), tostring(after)))
    emit("recompensa", { recurso = "creditos", valor = amount, ok = success, antes = before, depois = after, ref = ref, erro = (not ok) and tostring(err) or nil })
end

local function repSalva(mapaCurto, vendedor)
    -- reputação gravada no save (por mapa) para o vendedor
    local chunk = FindFirstOf("HS3ReputationSaveSlotChunk")
    local alvo
    chunk.ReputationSaveDataPerMap:ForEach(function(k, v)
        if k:get().PrimaryAssetName:ToString():find(mapaCurto, 1, true) then
            v:get().ReputationPerVendor:ForEach(function(vk, vv)
                if tagName(vk:get()) == (vendedor or VENDOR) then alvo = vv:get() end
            end)
        end
    end)
    return alvo
end

local function giveReputation(amount, ref, vendedor)
    if jaFeito("reputacao", ref) then
        emit("recompensa", { recurso = "reputacao", valor = amount, ok = true, ref = ref, repetido = true }); return
    end
    -- agente que recebe os pontos (o contrato do Earl diz qual); sem agente: Atirador esportivo
    if not (vendedor and vendedor:match("^NPC%.Vendor%.%w+$")) then vendedor = VENDOR end
    local rm = FindFirstOf("HS3PlayerControllerComponent_ReputationManager")
    local tag = { TagName = FName(vendedor) }
    local before, after
    pcall(function() before = rm:GetReputationForVendor(tag) end)
    local ok, err = pcall(function() rm:Client_AddReputationForVendor(tag, amount) end)
    pcall(function() after = rm:GetReputationForVendor(tag) end)
    local metodo = "oficial"
    if not (before and after and after ~= before) then     -- (negativo = penalidade de contrato abortado)
        -- plano B: escreve direto na reputação salva do mapa atual (o jogo grava no save normalmente)
        local okB, errB = pcall(function()
            local pw = FindFirstOf("HS3PlayerController").Pawn
            if not valid(pw) then error("sem personagem") end
            local mapa = pw:GetFullName():match("/([^/%.]+)%.")
            local d = repSalva(mapa, vendedor)
            d.Reputation = d.Reputation + amount
        end)
        pcall(function() after = rm:GetReputationForVendor(tag) end)
        metodo = "direto"
        if not okB then err = errB end
    end
    local success = before ~= nil and after ~= nil and after ~= before
    if success or (ok and (before == nil or after == nil)) then marcarPago("reputacao", ref) end
    log(string.format("add_rep %d (%s): %s (%s -> %s)", amount, metodo, success and "OK" or "FALHOU", tostring(before), tostring(after)))
    emit("recompensa", { recurso = "reputacao", valor = amount, ok = success, antes = before, depois = after, ref = ref, erro = (not success) and tostring(err) or nil })
end

------------------------------------------------------------------ eventos: binóculo
local cardTentado = false
local especiePorId = {}   -- id do animal -> tag da espécie (vinda do binóculo)
local marcadosPendentes = {}
local semPeso = {}          -- marcados sem peso (período calmo ou animal ainda não carregado): tenta de novo depois
local function pesoDe(id)
    local kg
    pcall(function()
        for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
            if c:IsValid() then
                local ok, cid = pcall(function() return c:GetOwner().EcoSimCreatureId end)
                if ok and cid == id then kg = c.ReplicatedCosmeticInfo.WeightG / 1000; break end
            end
        end
    end)
    return kg
end
local function soltarMarcados()
    -- peso que faltou: tenta por até 3 min, fora do período calmo, uma busca a cada 3 s
    if #semPeso > 0 and os.time() > calmoAte and os.time() % 3 == 0 then
        local resto = {}
        for _, x in ipairs(semPeso) do
            local kg = pesoDe(x.id)
            if kg then emit("peso_marcado", { id = x.id, peso_kg = kg })
            elseif os.time() - x.desde < 180 then resto[#resto + 1] = x end
        end
        semPeso = resto
    end
    if #marcadosPendentes == 0 then return end
    local lista = marcadosPendentes
    marcadosPendentes = {}
    for _, m in ipairs(lista) do
        if not m.peso_kg and os.time() > calmoAte then m.peso_kg = pesoDe(m.id) end
        if not m.peso_kg and #semPeso < 30 then semPeso[#semPeso + 1] = { id = m.id, desde = os.time() } end
        emit("marcado", m)
    end
end

-- 29/12 (queda das 11h21, a 3ª no gancho de funções de Blueprint do UE4SS): o binóculo é lido SEM gancho, pelo card que o
-- jogo põe na área de avisos (Scripts\avisos.lua). Aqui fica só o que recebe o animal lido.
local function marcarAvistado(m)
    -- 29/12 14h24: tem que ser um FName de verdade. Esta espécie é entregue ao jogo no abate (IsCaliberCompatibleWithAnimal);
    -- na v0.1.605 ia uma tabela Lua no lugar do nome e o jogo fechava ao recolher um animal marcado (o pcall não segura).
    especiePorId[m.id] = { TagName = FName(m.especie) }
    marcadosPendentes[#marcadosPendentes + 1] = m
    -- ficha do app no jogo (Scripts\card.lua): mostra este animal no lugar do card "Animal avistado"
    if _G.HS3_CARDJ then _G.HS3_CARDJ.pend = { id = m.id, t = os.clock(), novo = true, dados = m } end
end
local AVISOS, avisosErro = nil, false
local function avisosMod()
    if AVISOS then return AVISOS end
    local ch, e = loadfile(DIR .. "Scripts\\avisos.lua")
    if not ch then
        if not avisosErro then avisosErro = true; log("avisos.lua: " .. tostring(e)) end
        return nil
    end
    AVISOS = ch()
    return AVISOS
end
-- o chamado também sem gancho: card.lua pergunta aqui quem chamou, na hora em que o aviso de chamado aparece
_G.HS3_CHAMADO_AGORA = function()
    local av = avisosMod()
    if not av or not naReserva() then return nil end
    local okC, r = pcall(av.chamado)
    if okC and r then _G.HS3_CHAMADO = r end
    return okC and r or nil
end
-- ficha do app no lugar do card "Animal avistado" (Scripts\card.lua; desliga pelo app em card_jogo.txt):
-- só instala dentro da reserva e se estiver ligada no app (card_jogo.txt com "1", "s" ou "a")
local function tryCard()
    if cardTentado then return true end
    if not naReserva() then return false end
    cardTentado = true
    local fc = io.open(DIR .. "card_jogo.txt", "rb")
    local cardLigado = false
    if fc then local v = fc:read("*a") or ""; cardLigado = v:find("1") ~= nil or v:find("s") ~= nil or v:find("a") ~= nil; fc:close() end
    if cardLigado then
        pcall(function()
            local ch = loadfile(DIR .. "Scripts\\card.lua")
            if ch then ch().instalar({ DIR = DIR, log = log }) end
        end)
    end
    return true
end

local ticks = 0
-- 19/12 7h52 (usuário: "linkar com o jogo o momento em que registra a leitura da pegada e pegar no mesmo momento"):
-- durante missão de pegadas da história (o app grava pegadas_missao.txt = "1"), o aviso de pegada do jogo na área
-- de avisos agenda leituras do contador de pegadas (carreira.json) 2, 8 e 20 s depois, fora da leitura de cada
-- minuto. Sem gancho novo: só olha a lista de avisos, como o card de rastro (card.lua) já faz.
local PEG = { ligada = false, lidoEm = -99, zona = nil, zonaEm = -99, vistos = {}, agenda = {} }
local function pegadasOlhar(agora)
    if agora - PEG.lidoEm >= 5 then
        PEG.lidoEm = agora
        local f = io.open(DIR .. "pegadas_missao.txt", "rb")
        local v = ""
        if f then v = f:read("*a") or ""; f:close() end
        PEG.ligada = v:find("1", 1, true) ~= nil
        if not PEG.ligada then PEG.vistos = {}; PEG.agenda = {} end
    end
    if not PEG.ligada then return end
    local z = PEG.zona
    if not valid(z) and agora - PEG.zonaEm >= 3 then
        z = FindFirstOf("B_NotificationZoneSingle_C"); PEG.zona = z; PEG.zonaEm = agora
    end
    if not valid(z) then return end
    local agoraVistos = {}
    pcall(function()
        z.SpawnedNotificationWidgets:ForEach(function(_, e)
            local w = e:get()
            if not valid(w) then return end
            local nome = w:GetFName():ToString()
            if not nome:find("AnimalTrackNotification", 1, true) then return end
            -- o mesmo aviso pode ser reaproveitado para a pegada seguinte: a chave leva também o que ele mostra
            local chave = nome
            pcall(function() chave = chave .. "|" .. string.format("%d", w.CreatureId) end)
            for _, c in ipairs({ "TrackType", "TrackAge", "Heading" }) do
                pcall(function() local o = w[c]; if o and o:IsValid() then chave = chave .. "|" .. o:GetText():ToString() end end)
            end
            agoraVistos[chave] = true
            if not PEG.vistos[chave] then
                PEG.agenda = { agora + 2, agora + 8, agora + 20 }
            end
        end)
    end)
    PEG.vistos = agoraVistos
end
-- hora de uma leitura agendada pela pegada? (tira da agenda as que já passaram)
local function pegadasHora(agora)
    local deve, resto = false, {}
    for _, t in ipairs(PEG.agenda) do
        if t <= agora then deve = true else resto[#resto + 1] = t end
    end
    if deve then PEG.agenda = resto end
    return deve
end
local mortosAssinatura = nil
local trofeusAntes = nil
local alvejadosAssinatura = nil
local alvej = { n = nil, nivel = nil, mudouEm = 0, lidoEm = 0, ferido = false }   -- quando ler os alvejados (02/12)

------------------------------------------------------------------ eventos: abates
local function readKill(info)
    local t = {}
    pcall(function() t.id = info.AnimalId end)
    pcall(function() t.zona = tagName(info.Zone) end)
    pcall(function() t.regiao = info.Region:ToString() end)
    pcall(function() t.genetica = info.ScoreInfo.GeneticScore end)
    -- ficha completa da carcaça (v0.1.41): peso, idade, potencial, pontuação, lendário, área
    pcall(function() t.potencial = info.ScoreInfo.MaxGeneticPotential end)
    pcall(function() t.creditos_jogo = info.ScoreInfo.Credits end)
    pcall(function() t.xp_jogo = info.ScoreInfo.XP end)
    pcall(function() t.area = info.Area.PrimaryAssetName:ToString() end)
    pcall(function()
        local c = info.AnimalCosmeticInfo
        t.especie_jogo = tagName(c.AnimalTag)
        t.sexo = c.Sex
        t.lendario = c.LegendaryStatus
        t.faixa_idade = c.AgeGroup
        t.idade_dias = c.AgeDays
        t.peso_kg = c.WeightG / 1000
    end)
    pcall(function()
        local e = info.ScoreInfo.AnimalScoreSummary.Entries
        local pts, maxp = 0, 0
        for j = 1, #e do pts = pts + (e[j].ScoreModifier or 0); maxp = maxp + (e[j].ScoreMax or 0) end
        t.pontos_trofeu, t.pontos_max = pts, maxp
    end)
    pcall(function() t.morte_ticks = info.TimeOfDeath.Ticks end)
    pcall(function()
        local an = info.Animal
        if not valid(an) then return end
        local cl = an:GetClass()
        if valid(cl) then t.classe = cl:GetFName():ToString() end
    end)
    pcall(function()
        local a = info.Animal:K2_GetActorLocation()
        t.pos = { x = a.X, y = a.Y, z = a.Z }
    end)
    pcall(function() t.tiros = info.InfoList:GetArrayNum() end)
    pcall(function() t.atraido = info.bIsUnderAttractionInfluence end)
    pcall(function()
        local shot = info.InfoList[1]
        t.arma = shot.WeaponId.PrimaryAssetName:ToString()
        t.municao = shot.ProjectileId.PrimaryAssetName:ToString()
        t.parte = shot.ComponentName:ToString()
        t.torre = shot.bWasShotFromHuntingStand
        t.estado_animal = shot.AnimalState
        t.postura = shot.PlayerStance
        pcall(function()
            local lib = StaticFindObject("/Script/HS3WeaponsRuntime.Default__HS3ProjectileFunctionLibrary")
            local cal = lib:GetCaliberTagFromPrimaryAssetId(shot.ProjectileId)
            t.calibre = tagName(cal)
            local esp = especiePorId[t.id]
            if esp and type(esp.TagName) == "userdata" and t.calibre then        -- só nome do jogo de verdade vai para o jogo
                local comp = StaticFindObject("/Script/HS3AnimalsRuntime.Default__CaliberCompatibilityFunctionLibrary")
                t.calibre_compativel = comp:IsCaliberCompatibleWithAnimal({ TagName = FName(t.calibre) }, esp)
                t.especie = tagName(esp)
            end
        end)
        -- acessórios da arma no tiro (luneta ou mira aberta)
        pcall(function()
            local at, luneta = shot.WeaponAttachments, false
            for j = 1, #at do
                local tg = at[j].PartGameplayTag.TagName:ToString()
                local id = at[j].PartId.PrimaryAssetName:ToString()
                if tg:find("Scope") or id:find("Scope") then luneta = true end
            end
            t.tem_luneta = luneta
            t.acessorios_tiro = #at
        end)
        -- primeiro impacto: hora do tiro (tempo até a morte) e velocidade do animal (alvo em movimento)
        pcall(function()
            local h = shot.SingleHits[1]
            t.tiro_ticks = h.TimeOfShot.Ticks
            -- 19/12: a distância que a bala percorreu (a mesma da ficha, lida do save depois). A conta antiga
            -- (origem do tiro até onde o corpo está agora) errava quando o cão buscava ou o bicho corria.
            pcall(function()
                local dd = h.DistanceTraveledCm
                if type(dd) == "number" and dd > 0 then t.dist_bala = dd / 100 end
            end)
            local v = h.AnimalVelocity
            t.vel_animal = math.sqrt(v.X * v.X + v.Y * v.Y) / 100
        end)
        -- 22/12: para a ficha do app na tela de abate (o save com estes dados só chega minutos depois)
        pcall(function()
            local w = shot.WindVelocity
            t.vento_ms = math.sqrt(w.X * w.X + w.Y * w.Y) / 100
        end)
        pcall(function()
            local l = shot.SingleHits[1].AnimalLocation
            if t.pos then t.correu_m = math.sqrt((t.pos.x - l.X) ^ 2 + (t.pos.y - l.Y) ^ 2) / 100 end
        end)
        local o = shot.ProjectileOrigin
        t.origem = { x = o.X, y = o.Y, z = o.Z }
    end)
    -- órgãos atingidos (o mesmo que o jogo mostra na ficha ao recolher): seções que cada projétil atravessou
    pcall(function()
        local vistos, lista = {}, {}
        local nTiros = math.min(info.InfoList:GetArrayNum(), 6)
        for i = 1, nTiros do
            pcall(function()
                local hits = info.InfoList[i].SingleHits
                for j = 1, math.min(hits:GetArrayNum(), 4) do
                    pcall(function()
                        local secs = hits[j].PenetrationResolution.ExitPropertiesPerSection
                        for k = 1, math.min(secs:GetArrayNum(), 24) do
                            local nome = tagName(secs[k].OrganType)
                            if nome and nome ~= "" and nome ~= "None" and not vistos[nome] then
                                vistos[nome] = true
                                lista[#lista + 1] = nome
                            end
                        end
                    end)
                end
            end)
        end
        t.orgaos = lista
    end)
    if t.morte_ticks and t.tiro_ticks and t.morte_ticks >= t.tiro_ticks then
        t.segundos_ate_morte = (t.morte_ticks - t.tiro_ticks) / 1e7
    end
    if t.dist_bala then
        t.distancia_m = t.dist_bala
    elseif t.pos and t.origem then
        local dx, dy, dz = t.pos.x - t.origem.x, t.pos.y - t.origem.y, t.pos.z - t.origem.z
        t.distancia_m = math.sqrt(dx * dx + dy * dy + dz * dz) / 100
    end
    return t
end

teclaF9, teclaF8, teclaF7, teclaF6, teclaF5, teclaF3 = false, false, false, false, false, false
-- F9 sem interface (02/12, ideia 61): esconde o HUD do jogo (e os cards do app, que moram nele) na hora da foto.
-- Volta quando o app avisa que tirou (comando hud_volta) ou em 4 s.
local hudFoto = nil
local function hudVolta()
    if hudFoto then
        pcall(function() if hudFoto.w:IsValid() then hudFoto.w:SetRenderOpacity(hudFoto.op or 1.0) end end)
        hudFoto = nil
    end
end
_G.HS3_HUD_VOLTA = hudVolta
local function emitirTeclas()
    if teclaF9 then
        teclaF9 = false
        pcall(function()
            local w = FindFirstOf("W_HS3DefaultHUDLayout_C")
            if w and w:IsValid() and not hudFoto then
                hudFoto = { w = w, op = w:GetRenderOpacity(), ate = os.time() + 4 }
                w:SetRenderOpacity(0.0)
            end
        end)
        emit("foto_trofeu", { sem_hud = hudFoto ~= nil })
    end
    if hudFoto and os.time() >= hudFoto.ate then hudVolta() end
    if teclaF8 then teclaF8 = false; emit("tecla", { tecla = "carro" }) end
    if teclaF7 then teclaF7 = false; emit("tecla", { tecla = "marca" }) end
    if teclaF5 then teclaF5 = false; emit("tecla", { tecla = "camera" }) end      -- 23/12: pôr uma câmera de trilha
    if teclaF3 then teclaF3 = false; emit("tecla", { tecla = "comedouro" }) end   -- 29/12: comedouro (a tela de escolha, 30/12)
    if teclaF6 then              -- 04/12: andar sozinho pela rota do GPS do app (F6 de novo para)
        teclaF6 = false
        local A = _G.HS3_AUTO
        if A and A.handle and _G.HS3_AUTO_MOD then _G.HS3_AUTO_MOD.parar("f6")
        else emit("tecla", { tecla = "andar" }) end
    end
end

-- F9: print rápido para a Sala de troféus (o app do PC tira o print). Só grava um evento.
pcall(function()
    -- teclas: só anotam o pedido (número simples); quem grava o evento é o laço da linha do jogo
    RegisterKeyBind(Key.F9, function() teclaF9 = true end)
    RegisterKeyBind(Key.F8, function() teclaF8 = true end)   -- trazer o carro para perto
    RegisterKeyBind(Key.F7, function() teclaF7 = true end)   -- marcar este lugar no app
    RegisterKeyBind(Key.F6, function() teclaF6 = true end)   -- andar sozinho pela rota do app
    RegisterKeyBind(Key.F5, function() teclaF5 = true end)   -- pôr uma câmera de trilha do app
    RegisterKeyBind(Key.F3, function() teclaF3 = true end)   -- escolher um comedouro do app (F4 não: Alt+F4 fecha o jogo)
end)

local abateHooked = false
local function tryHookAbate()
    if abateHooked or not naReserva() then return end
    abateHooked = true
    pcall(function()
    RegisterHook("/Script/HS3AnimalsRuntime.AnimalBaggingHandlerComponent:Client_ShowBagPopupWithInfo", function(_, info)
        _G.HS3_TELA_ABATE = true          -- card.lua segura os cards enquanto a tela de abate estiver aberta
        local ok, t = pcall(readKill, info:get())
        if ok then emit("abate", t) else log("erro abate: " .. tostring(t)) end
        -- 22/12: ficha do app no lugar da do jogo (Scripts\painel_abate.lua); aqui só anota o id, o laço faz o resto
        if ok and t.id and _G.HS3_PAINEL_ABRIR then pcall(_G.HS3_PAINEL_ABRIR, t.id) end
        _G.HS3_CONTRATOS_LER = os.time() + 6      -- contratos do jogo: confere uns segundos depois do abate
    end)
    log("Hook de abate ativo")
    end)
end

-- Observação: o hook em Client_OnBagRequestFinished derrubava o jogo ao vender o animal.
-- O abate é registrado pelo popup (acima); a ponte ignora popups repetidos do mesmo animal.


------------------------------------------------------------------ mapa, névoa, pontos de interesse e animais
local function writeFile(path, data, mode)
    local tmp = path .. ".tmp"
    local f = io.open(tmp, mode or "w")
    if not f then return false end
    f:write(data); f:close()
    os.remove(path)
    os.rename(tmp, path)
    return true
end

local function currentLevel()
    local nav = FindFirstOf("LevelNavigationDataAsset")
    if not valid(nav) then return nil end
    local nome = nav.MapName:ToString()          -- /HS3DefaultMaps/Maps/Texas/Texas_a
    return nav, nome, nome:match("([^/]+)$")
end

local function exportMap()
    local nav, _, curto = currentLevel()
    if not nav then return log("exportar mapa: nível não encontrado") end
    local pc = FindFirstOf("HS3PlayerController")
    local KRL = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    local tex = nav.MapBrush.ResourceObject
    local size = 4096
    pcall(function() size = tex:Blueprint_GetSizeX() end)
    local rt = KRL:CreateRenderTarget2D(pc, size, size, 2, { R = 0, G = 0, B = 0, A = 1 }, false, false)
    local canvas, sz, ctx = {}, {}, {}
    KRL:BeginDrawCanvasToRenderTarget(pc, rt, canvas, sz, ctx)
    local cv = canvas.Canvas or canvas
    cv:K2_DrawTexture(tex, { X = 0, Y = 0 }, { X = size, Y = size }, { X = 0, Y = 0 }, { X = 1, Y = 1 },
        { R = 1, G = 1, B = 1, A = 1 }, 0, 0.0, { X = 0.5, Y = 0.5 })
    KRL:EndDrawCanvasToRenderTarget(pc, ctx.Context or ctx)
    KRL:ExportRenderTarget(pc, rt, DIR, "mapa_" .. curto .. ".png")
    local info = { nivel = curto, tamanho_mundo = nav.MapSize.X, pixels = size }
    writeFile(DIR .. "mapa_" .. curto .. ".json", jsonEncode(info))
    log("mapa exportado: " .. curto)
end

local zonasOk = nil          -- reserva cujas zonas já foram gravadas nesta sessão
local geo = {}               -- {curto, pois, zonas}: posições lidas uma vez por reserva
local function exportPois()
    local _, nome, curto = currentLevel()
    if not nome then return end
    -- 09/12 22h: as quedas 0x34 ao entrar na reserva (08/12 e 2× em 09/12) foram todas nesta leitura, que nunca
    -- terminava. As posições de pontos e zonas não mudam: o app grava geo_<reserva>.lua (das leituras que deram certo)
    -- e o mod usa o arquivo em vez de reler as listas do jogo; o app apaga o arquivo quando o jogo atualiza.
    if geo.curto ~= curto then
        local okL, g = pcall(function()
            local f = loadfile(DIR .. "geo_" .. curto .. ".lua")
            return f and f()
        end)
        if okL and type(g) == "table" and type(g.pois) == "table" and type(g.zonas) == "table" and #g.zonas > 0 then
            geo = { curto = curto, pois = g.pois, zonas = g.zonas }
            log("pontos e zonas do arquivo do app: " .. #g.pois .. " pontos, " .. #g.zonas .. " zonas")
        end
    end
    -- 09/12 22h15 (4ª queda 0x34, o rastro novo mostrou: "lendo: descobertas do save" e o jogo caiu): a lista de
    -- descobertas (lista dentro de lista) derruba o jogo nos primeiros minutos depois de entrar. Nesses 5 min o mod
    -- usa as descobertas da última leitura (estão no geo_<reserva>.lua do app) e não lê a lista do jogo.
    if os.time() - (_G.HS3_ENTROU_EM or 0) < 300 then
        if geo.curto == curto then zonasOk = curto end
        return
    end
    marcaLeitura("descobertas do save (pontos e zonas)")
    local estados = {}
    local save = FindFirstOf("NavigationSaveData")
    if valid(save) then
        save.DiscoverStatusLists:ForEach(function(_, e)
            local d = e:get()
            if d.LevelName:ToString() == nome then
                d.DiscoveryStatesList:ForEach(function(_, st)
                    local s = st:get()
                    estados[s.ActorHash] = tagName(s.DiscoveryStatus)
                end)
            end
        end)
    end
    -- posições de pontos e zonas não mudam: lê os mapas de navegação do jogo UMA vez por reserva e guarda.
    -- Reler essas listas (mapa -> lista -> lista) logo depois de uma descoberta fechou o jogo (30/11, uapiti).
    -- Depois disso só o estado (descoberto ou não) é atualizado, pela lista de descobertas do save.
    if geo.curto ~= curto then
        if os.time() <= calmoAte then return end
        marcaLeitura("mapa de pontos e zonas do jogo (3 listas)")
        local content = FindFirstOf("NavigationContentComponent")
        if not valid(content) then return end
        local pois, zonas = {}, {}
        local okP = pcall(function()
            content.NavigationActorDataMap:ForEach(function(k, v)
                local tipo = k:get().PrimaryAssetName:ToString()
                if tipo ~= "DA_Herd_MapIconData" and tipo ~= "DA_Player_MapIconData" and tipo ~= "DA_PlayerSmell_NavigationIcon" then
                    v:get().ActorDataArray:ForEach(function(_, e)
                        local a = e:get()
                        local t = a.Transform.Translation
                        pois[#pois + 1] = { tipo = tipo, hash = a.Hash, x = t.X, y = t.Y, z = t.Z }
                    end)
                end
            end)
        end)
        -- zonas de necessidade do MAPA TODO: "filhas" dos ícones de bando (pai = bando; ExtraTags = espécie + tipo)
        local okZ = pcall(function()
            content.NavigationActorDataChildsMap:ForEach(function(k, v)
                local bando = k:get()
                v:get().ActorDataArray:ForEach(function(_, e)
                    local a = e:get()
                    local especie, tipo
                    pcall(function()
                        a.ExtraTags.GameplayTags:ForEach(function(_, tg)
                            local n = tg:get().TagName:ToString()
                            if n:find("^Animals%.Zone%.Type%.") then tipo = n:match("([^%.]+)$")
                            elseif n:find("^Animals%.Types%.") then especie = n end
                        end)
                    end)
                    if tipo and especie and (tipo == "Eating" or tipo == "Drinking" or tipo == "Sleeping" or tipo == "Roaming") then
                        local t = a.Transform.Translation
                        zonas[#zonas + 1] = { especie = especie, tipo = tipo, x = t.X, y = t.Y, grupo = bando, hash = a.Hash }
                    end
                end)
            end)
        end)
        if not (okP and okZ and #zonas > 0) then
            log("zonas: leitura falhou (o mapa ainda carregando?); tenta de novo em 10 s")
            return
        end
        geo = { curto = curto, pois = pois, zonas = zonas }
        log("pontos e zonas lidos: " .. #pois .. " pontos, " .. #zonas .. " zonas")
    end
    for _, p in ipairs(geo.pois) do p.estado = estados[p.hash] end
    for _, z in ipairs(geo.zonas) do z.descoberta = estados[z.hash] == "Map.UI.POI.Discovered" end
    writeFile(DIR .. "pois_" .. curto .. ".json", jsonEncode(geo.pois))
    writeFile(DIR .. "zonas_" .. curto .. ".json", jsonEncode(geo.zonas))
    zonasOk = curto
end

-- quantas coisas já estão descobertas neste mapa (só o tamanho da lista: barato). Mudou = exporta zonas na hora.
local descobertasAntes = nil
local exportarEm = nil       -- descoberta nova: exporta uns segundos depois (o jogo ainda está mexendo nas listas)
local calibresEm = nil       -- 08/12: tabela de calibres uns segundos depois dos pontos e zonas, nunca no mesmo segundo
-- 10/12 19h41 (primeira entrada no Texas, sem o geo_Texas_a.lua): enquanto as zonas não gravavam (lista de descobertas
-- pulada nos 5 primeiros min) o laço tentava de novo a cada ~30 s e relia os calibres toda vez (7 leituras de lista
-- dentro de lista na fase de risco). Agora os calibres são lidos uma vez por mapa.
local calibresFeito = nil
local function contarDescobertas()
    local _, nome = currentLevel()
    local save = FindFirstOf("NavigationSaveData")
    if not nome or not valid(save) then return nil end
    if os.time() - (_G.HS3_ENTROU_EM or 0) < 300 then return nil end      -- mesma lista: só 5 min depois de entrar
    marcaLeitura("contagem de descobertas")
    local n
    save.DiscoverStatusLists:ForEach(function(_, e)
        local d = e:get()
        if d.LevelName:ToString() == nome then n = d.DiscoveryStatesList:GetArrayNum() end
    end)
    return n
end

-- 04/12 (usuário: "a cada bando estudado descobrir a zona no meu mapa"): marca zonas como descobertas no estado de
-- descobertas do save (NavigationSaveData.DiscoverStatusLists[nível].DiscoveryStatesList). Sonda 04/12 09h39: item
-- NOVO de tabela Lua {ActorHash, DiscoveryStatus = Map.UI.POI.Discovered}; o mapa do jogo mostrou a zona. Nunca
-- copia item do jogo (crash 11). Zona que já está na lista com outro estado: troca só o estado.
local function descobrirZonas(hashes)
    if os.time() - (_G.HS3_ENTROU_EM or 0) < 300 then return 0 end         -- 09/12: lista de descobertas, só 5 min depois de entrar
    local _, nome = currentLevel()
    local save = FindFirstOf("NavigationSaveData")
    if not nome or not valid(save) then return 0 end
    local lista
    save.DiscoverStatusLists:ForEach(function(_, e)
        local d = e:get()
        if d.LevelName:ToString() == nome then lista = d.DiscoveryStatesList end
    end)
    if not lista then return 0 end
    local tag = "Map.UI.POI.Discovered"
    local quer, feitos = {}, 0
    for _, h in ipairs(hashes) do quer[h] = true end
    local trocar = {}
    lista:ForEach(function(i, st)
        local v = st:get()
        if quer[v.ActorHash] then
            quer[v.ActorHash] = nil
            if v.DiscoveryStatus.TagName:ToString() ~= tag then trocar[#trocar + 1] = i end
        end
    end)
    for _, i in ipairs(trocar) do
        if pcall(function() lista[i].DiscoveryStatus = { TagName = FName(tag) } end) then feitos = feitos + 1 end
    end
    for _, h in ipairs(hashes) do
        if quer[h] then
            quer[h] = nil
            local n = lista:GetArrayNum()
            local okA = pcall(function() lista[n + 1] = { ActorHash = h, DiscoveryStatus = { TagName = FName(tag) } } end)
            if not okA or lista:GetArrayNum() ~= n + 1 then break end
            feitos = feitos + 1
        end
    end
    return feitos
end

local function exportFog()
    local _, nome, curto = currentLevel()
    local save = FindFirstOf("NavigationSaveData")
    if not nome or not valid(save) then return end
    save.FogOfWarLists:ForEach(function(_, e)
        local f = e:get()
        if f.LevelName:ToString() == nome then
            local arr = f.FogArray
            local n = math.min(arr:GetArrayNum(), 524288)   -- 2048x2048 bits
            local parts, buf = {}, {}
            for i = 1, n do
                buf[#buf + 1] = string.char(arr[i])
                if #buf == 8192 then parts[#parts + 1] = table.concat(buf); buf = {} end
            end
            parts[#parts + 1] = table.concat(buf)
            writeFile(DIR .. "nevoa_" .. curto .. ".bin", table.concat(parts), "wb")
        end
    end)
end

local function exportCalibres()
    local tabela = {}
    for _, dt in ipairs(FindAllOf("DataTable") or {}) do
        pcall(function()
            local rst = dt.RowStruct
            if not valid(rst) then return end
            local rs = rst:GetFName():ToString()
            if rs == "CaliberCompatibility" then
                dt:ForEachRow(function(nome, linha)
                    local compat, incompat = {}, {}
                    pcall(function() linha.CompatibleCalibers.GameplayTags:ForEach(function(_, e) compat[#compat + 1] = tagName(e:get()) end) end)
                    pcall(function() linha.IncompatibleCalibers.GameplayTags:ForEach(function(_, e) incompat[#incompat + 1] = tagName(e:get()) end) end)
                    tabela[#tabela + 1] = { animal = tostring(nome), compativeis = compat, incompativeis = incompat }
                end)
            end
        end)
    end
    if #tabela > 0 then
        writeFile(DIR .. "calibres.json", jsonEncode(tabela))
        log("tabela de calibres exportada: " .. #tabela .. " linhas")
        return true
    end
    return false
end

-- 02/12 (sonda_destino, 19h50): o que cada bicho está fazendo e para onde está andando (só leitura).
-- AnimalBehaviourComp.BehaviourStateValue + nome amigável do enum (Eating, Walking, EatWalking, Sniffing...),
-- bIsAlerted e o destino do trecho que ele está andando (AIController:GetPathFollowingComponent():GetPathDestination()).
-- O bando anda em trechos de 25–150 m que apontam para a zona; o último termina dentro dela.
-- Só bichos médios e grandes (sem aves, coelhos e roedores) a até 800 m de você.
local nomeEstado = {}          -- "enum|valor" -> nome amigável (não muda: guarda)
local function comportamento(a)
    local r = {}
    pcall(function()
        local b = a.AnimalBehaviourComp
        local v = b.BehaviourStateValue
        r.alerta = b.bIsAlerted and true or false
        local en = b.BehaviourStateEnum
        if not valid(en) then return end
        local chave = tostring(en:GetFName():ToString()) .. "|" .. tostring(v)
        local nome = nomeEstado[chave]
        if nome == nil then
            nome = false
            pcall(function()
                local lib = StaticFindObject("/Script/Engine.Default__KismetNodeHelperLibrary")
                local n = lib:GetEnumeratorUserFriendlyName(en, v)
                nome = type(n) == "string" and n or n:ToString()
            end)
            nomeEstado[chave] = nome
        end
        r.comp = nome or tostring(v)
        if b.PathFollowingStatus == 3 then          -- 3 = andando um caminho
            local ctl = a:GetController()
            if valid(ctl) then
                local pf = ctl:GetPathFollowingComponent()
                if valid(pf) then
                    local d = pf:GetPathDestination()
                    if d and (d.X ~= 0 or d.Y ~= 0) then r.dx, r.dy = d.X, d.Y end
                end
            end
        end
    end)
    return r
end
local PEQUENO = { "Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel" }
-- 08/12 (missão "jovem com 48 kg ou mais": o save não guarda peso): o que o jogo sabe de cada bicho carregado perto,
-- sem precisar marcar no binóculo: peso, classe de idade (EAgeGroupDetailed 0–5), idade em dias, sexo (0 macho,
-- 1 fêmea) e genética. Vem do AnimalCosmeticsComponent do ator (os mesmos campos que pesoDe e o card já leem).
-- Uma busca a cada 20 s; no meio-tempo vale o que já foi lido de cada bicho.
local cosmeticos, cosmeticosEm = {}, 0
local animaisPerto = {}
local function lerCosmeticos()
    if os.time() - cosmeticosEm < 20 then return end
    cosmeticosEm = os.time()
    local novo = {}
    pcall(function()
        for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
            pcall(function()
                if not c:IsValid() then return end
                local dono = c:GetOwner()
                if not valid(dono) then return end
                local id = dono.EcoSimCreatureId
                local i = c.ReplicatedCosmeticInfo
                local g = i.WeightG
                if id and g and g > 0 then
                    novo[id] = { peso = g / 1000, faixa = i.AgeGroup, dias = i.AgeDays, sexo = i.Sex, gen = c.GeneticScore }
                    pcall(function() novo[id].escala = i.Scale end)   -- 14/12: "impressão digital" da caça pequena
                    pcall(function() novo[id].lend = i.LegendaryStatus end)   -- 14/12: pelagem rara (0 nenhuma, 1 albino, 2 melânico, 3 malhado)
                end
            end)
        end
    end)
    cosmeticos = novo
end
local function writeAnimals()
    pcall(lerCosmeticos)
    local lista = {}
    local eu
    pcall(function() eu = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation() end)
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            if not valid(a) then return end             -- 19/12: objeto conferido antes de GetClass (queda 0x18)
            local cl = a:GetClass()
            if not valid(cl) then return end
            local loc = a:K2_GetActorLocation()
            -- 23/12: enquanto uma câmera de trilha fotografa longe, o jogo cria bichos lá: não são bichos perto de você
            if (_G.HS3_CAMFOTO or _G.HS3_PUXANDO) and eu and (loc.X - eu.X) ^ 2 + (loc.Y - eu.Y) ^ 2 > 80000 ^ 2 then return end
            local rot = a:K2_GetActorRotation()
            local esp
            pcall(function() esp = a.SpeciesTag.TagName:ToString() end)
            local item = { id = a.EcoSimCreatureId, classe = cl:GetFName():ToString(), especie = esp,
                x = loc.X, y = loc.Y, z = loc.Z, yaw = rot.Yaw }
            local cs = cosmeticos[item.id]
            if cs then
                item.peso_kg, item.faixa_idade, item.idade_dias, item.genetica = cs.peso, cs.faixa, cs.dias, cs.gen
                item.escala = cs.escala
                -- 14/12 (conferência): a genética com 6 casas (o arquivo grava 4) para reconhecer o mesmo bicho pequeno
                if type(cs.gen) == "number" then item.gen6 = math.floor(cs.gen * 1000000 + 0.5) end
                if type(cs.lend) == "number" and cs.lend > 0 then item.lendario = cs.lend end
                if cs.sexo == 0 or cs.sexo == 1 then item.sexo = cs.sexo end
            end
            local pequeno = false
            for _, k in ipairs(PEQUENO) do if esp and esp:find(k) then pequeno = true end end
            if not pequeno and eu and ((loc.X - eu.X) ^ 2 + (loc.Y - eu.Y) ^ 2) <= 80000 ^ 2 then
                local c = comportamento(a)
                item.comp, item.alerta, item.dx, item.dy = c.comp, c.alerta, c.dx, c.dy
            end
            lista[#lista + 1] = item
        end)
    end
    local porId = {}
    for _, it in ipairs(lista) do if it.id then porId[it.id] = it end end
    animaisPerto = porId                 -- 29/12: o binóculo sem gancho acha aqui a espécie e o lugar do animal avistado
    writeFile(DIR .. "animais.json", jsonEncode({ ts = os.time(), animais = lista }))
end

local function setPin(x, y, z)
    local nav = FindFirstOf("NavigationPlayerStateComponent")
    local id = { PrimaryAssetType = { Name = FName("NavigationIconData") }, PrimaryAssetName = FName("DA_QuickWaypoint_MapIconData") }
    nav:Server_AddQuickWaypoint(id, { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = x, Y = y, Z = z }, Scale3D = { X = 1, Y = 1, Z = 1 } })
    log(string.format("pino no jogo: %.0f, %.0f", x, y))
end

local function clearPin()
    local nav = FindFirstOf("NavigationPlayerStateComponent")
    if not valid(nav) then return end
    pcall(function() nav:Server_ClearQuickWaypoint() end)
    -- o pedido acima não tira um pino posto pelo jogo: tira o marcador e zera o pino rápido direto
    if nav.QuickWaypoint.Hash ~= -1 then
        local q = nav.QuickWaypoint
        pcall(function() nav:RemoveInWorldMarker(q) end)
        pcall(function() nav:NavigationActorRemoved(q) end)
        nav.QuickWaypoint.Hash = -1
        nav.QuickWaypoint.Transform.Translation.X = 0
        nav.QuickWaypoint.Transform.Translation.Y = 0
        nav.QuickWaypoint.Transform.Translation.Z = 0
        pcall(function() nav:OnRep_QuickWaypoint() end)
    end
    log("pino removido do jogo")
end

-- passar o tempo (o mesmo que dormir na cama do acampamento): o jogo mostra a tela de tempo passando
local function passarTempo(horas)
    local e = FindFirstOf("EnvironmentManagerComponent")
    if not valid(e) then log("passar tempo: relógio não encontrado"); return end
    horas = math.max(0.25, math.min(23.5, horas))
    e:SkipSolarTime(horas)
    calmoTudo(os.time() + 45)      -- o jogo recria os animais depois de passar o tempo: 45 s sem leituras extras
    log(string.format("passar tempo: %.2f h (era %.2f h)", horas, e.CurrentSolarTime))
end


------------------------------------------------------------------ catálogo da loja, inventário, roupas e compras
local function pidStr(id) return id.PrimaryAssetType.Name:ToString() .. ":" .. id.PrimaryAssetName:ToString() end
local function idDe(str)
    local t, n = str:match("^([^:]+):(.+)$")
    return { PrimaryAssetType = { Name = FName(t) }, PrimaryAssetName = FName(n) }
end
local function texto(t) local ok, s = pcall(function() return t:ToString() end); return ok and s or "" end

local ATRIBUTOS = nil
local function atributosRoupa()
    if ATRIBUTOS then return ATRIBUTOS end
    local lista = {}
    pcall(function()
        FindFirstOf("HS3AttributeDataAsset").AttributeConfigs:ForEach(function(k, v)
            if v:get().bIsInfluencedByCosmetics then
                local a = k:get()
                lista[#lista + 1] = { nome = a.AttributeName:ToString(), ref = a }
            end
        end)
    end)
    if #lista > 0 then ATRIBUTOS = lista end
    return lista
end

local function statsRoupa(obj)
    local lib = StaticFindObject("/Script/HS3CoreRuntime.Default__HS3AttributeFunctionLibrary")
    local st = {}
    for _, a in ipairs(atributosRoupa()) do
        pcall(function() st[a.nome] = lib:GetAttributeValueFromAssetRaw(a.ref, obj) end)
    end
    return st
end

local catalogo = nil   -- exportação em lotes: { ids = {...}, i = 1, itens = {} }
local function iniciarCatalogo()
    local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local r = {}
    KSL:GetPrimaryAssetIdList({ Name = FName("HS3StoreItemAsset") }, r)
    local ids = {}
    for _, v in ipairs(r) do ids[#ids + 1] = v:get() end
    catalogo = { ids = ids, i = 1, itens = {} }
    log("catálogo: " .. #ids .. " itens da loja para ler")
end

local function passoCatalogo()
    if not catalogo then return end
    local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local proj = StaticFindObject("/Script/HS3WeaponsRuntime.Default__HS3ProjectileFunctionLibrary")
    local fim = math.min(catalogo.i + 39, #catalogo.ids)
    for i = catalogo.i, fim do
        pcall(function()
            local item = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(catalogo.ids[i]))
            if not valid(item) then return end
            local e = {
                id = item:GetFName():ToString(), tipo = tagName(item.ItemType), nome = texto(item.ItemName),
                descricao = texto(item.ItemDescription), preco = item.ItemCost, moeda = tagName(item.CurrencyType),
                marca = tagName(item.ItemBrand), item = pidStr(item.ItemAssetID), cargas = item.NumberOfChargesPerPurchase,
                desativado = item.bIsDisabled, padrao = item.bIsDefaultBought,
            }
            local tipoAsset = item.ItemAssetID.PrimaryAssetType.Name:ToString()
            if tipoAsset == "HS3ClothingDataAsset" or tipoAsset == "HS3BackpackDataAsset" then
                local roupa = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(item.ItemAssetID))
                if valid(roupa) then
                    e.stats = statsRoupa(roupa)
                    e.parte = tagName(roupa.CosmeticTypeTag)
                    if e.nome == "" then e.nome = texto(roupa.DisplayName) end
                end
            end
            pcall(function()
                local c = tagName(proj:GetCaliberTagFromPrimaryAssetId(item.ItemAssetID))
                if c and c ~= "None" then e.calibre = c end
            end)
            pcall(function()
                local tags = {}
                item.CompatibilityTags.GameplayTags:ForEach(function(_, t) tags[#tags + 1] = tagName(t:get()) end)
                if #tags > 0 then e.compat = tags end
            end)
            catalogo.itens[#catalogo.itens + 1] = e
        end)
    end
    catalogo.i = fim + 1
    if catalogo.i > #catalogo.ids then
        writeFile(DIR .. "catalogo_v2.json", jsonEncode(catalogo.itens))
        log("catálogo exportado: " .. #catalogo.itens .. " itens")
        catalogo = nil
    end
end

local maxMunicao = {}      -- máximo da reserva por arma (definição do jogo, não muda)
local function writeEquipamento()
    local eq = { ts = os.time(), mochila = {}, roupa = {}, comprados = {} }
    pcall(function()
        FindFirstOf("HS3InventoryManagerComponent").CachedInventoryList.Items:ForEach(function(_, e)
            local it = e:get()
            eq.mochila[#eq.mochila + 1] = { item = pidStr(it.SaveInfo.AssetId), tipo = tagName(it.SaveInfo.Type), idx = it.SaveInfo.SlotTypeIndex, cargas = it.Charges }
        end)
    end)
    pcall(function()
        FindFirstOf("HS3CharacterAssetSaveGame").SavedCharacterParts:ForEach(function(_, e)
            local p = e:get()
            local tipo = tagName(p.CosmeticType) or ""
            if tipo:find("Clothing") then eq.roupa[#eq.roupa + 1] = { item = pidStr(p.CosmeticId), tipo = tipo } end
        end)
    end)
    pcall(function()
        FindFirstOf("HS3StoreSaveGame").BoughtItems:ForEach(function(_, e)
            local b = e:get()
            eq.comprados[#eq.comprados + 1] = { id = b.AssetId.PrimaryAssetName:ToString(), cargas = b.Charges }
        end)
    end)
    pcall(function()
        local d = FindFirstOf("HS3AttributeSet_Detection")
        eq.deteccao = { visual = d.VisualDetectionFactor.CurrentValue, som = d.SoundDetectionFactor.CurrentValue,
                        cheiro = d.SmellDetectionFactor.CurrentValue, na_estrutura = d.InHuntingStructure.CurrentValue }
    end)
    -- munição de cada arma da mochila: reserva (Spare) e o que mais o jogo guardar com "Ammo" na tag; máximo da reserva
    pcall(function()
        eq.municao = {}
        for i, it in ipairs(FindAllOf("HS3InventoryItemInstance") or {}) do
            if i > 40 then break end
            pcall(function()
                -- 19/12 08h40 (queda ao viajar da Sede, ACCESS_VIOLATION 0x18 = GetFName num objeto vazio, 5 pcall):
                -- na viagem os itens são desmontados e ItemDef fica vazio; conferir o item e o ItemDef antes do nome
                if not valid(it) then return end
                local def = it.ItemDef
                if not valid(def) then return end
                local st = it.StatTags.Stacks
                local r = nil
                for j = 1, math.min(#st, 12) do
                    local nome = st[j].Tag.TagName:ToString()
                    if nome:find("Ammo") then
                        r = r or { arma = def:GetFName():ToString() }
                        r[nome:match("([^%.]+)$")] = st[j].StackCount
                    end
                end
                if r and maxMunicao[r.arma] then r.max = maxMunicao[r.arma] end
                if r and not r.max then
                    pcall(function()
                        local fr = it.ItemDef:GetCDO().Fragments
                        for j = 1, math.min(#fr, 12) do
                            pcall(function()
                                fr[j].InitialItemStats:ForEach(function(k, v)
                                    if k:get().TagName:ToString() == "Inventory.Weapon.Properties.Ammo.Spare" then r.max = v:get() end
                                end)
                            end)
                        end
                    end)
                    maxMunicao[r.arma] = r.max or false
                end
                if r then
                    if r.max == false then r.max = nil end
                    eq.municao[#eq.municao + 1] = r
                end
            end)
        end
    end)
    writeFile(DIR .. "equipamento.json", jsonEncode(eq))
end

local function comprar(nomeItem, ref)
    local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local item = KSL:LoadAsset_Blocking(KSL:GetSoftObjectReferenceFromPrimaryAssetId(idDe("HS3StoreItemAsset:" .. nomeItem)))
    local lib = StaticFindObject("/Script/HS3CoreRuntime.Default__HS3StoreFunctionLibrary")
    local pc = FindFirstOf("HS3PlayerController")
    local antes = credits()
    local ok, err = pcall(function() lib:TryPurchaseStoreItem(pc, item) end)
    local depois = credits()
    local success = ok and antes and depois and depois < antes
    log(string.format("compra %s: %s (%s -> %s)", nomeItem, success and "OK" or "FALHOU", tostring(antes), tostring(depois)))
    emit("compra", { item = nomeItem, ok = success, antes = antes, depois = depois, ref = ref, erro = (not ok) and tostring(err) or nil })
    pcall(writeEquipamento)
end

-- altura do chão num ponto (traço vertical; testado 27/11: bate com a altura que o jogo dá ao pino)
-- 07/12 (usuário: "ao teleportar fico no céu e sempre desmaio"; foto embaixo de uma torre): o traço de cima para baixo
-- parava na 1ª coisa tocada (copa de árvore, teto de torre, pedra) e o jogador nascia lá em cima. Sonda chão 1 (07/12,
-- no jogo): o terreno é LandscapeHeightfieldCollisionComponent; árvore = Foliage/InstancedStaticMesh; estrutura =
-- StaticMeshComponent do BP_HuntingBlind. Agora: desce de 1 em 1 m depois de cada toque que não é o terreno, até
-- tocar o terreno. Ponto com qualquer coisa a menos de 3 m acima do chão (dentro de estrutura, tronco, pedra) não
-- serve: procura em volta (4, 8, 12 e 16 m) um chão livre.
local function chaoTerreno(KSL, pawn, x, y)
    local cor = { R = 0, G = 0, B = 0, A = 0 }
    local z0, acima = 200000, nil
    for _ = 1, 120 do
        local hit = {}
        local ok = KSL:LineTraceSingle(pawn, { X = x, Y = y, Z = z0 }, { X = x, Y = y, Z = -200000 }, 0, false, {}, 0, hit, true,
            cor, cor, 0)
        if not ok or not hit.Location then return nil end
        local nome = ""
        pcall(function()
            local comp = hit.Component
            pcall(function() if comp.get then comp = comp:get() end end)       -- ponteiro fraco: :get()
            if comp and type(comp) == "userdata" and comp:IsValid() then nome = comp:GetFullName() end   -- vazio: 0x18
        end)
        if nome:find("Landscape", 1, true) then return hit.Location.Z, acima end
        acima = hit.Location.Z
        z0 = hit.Location.Z - 100
    end
    return nil
end

local function alturaChao(x, y)
    local rx, ry, rz
    pcall(function()
        local pc = FindFirstOf("HS3PlayerController")
        local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local pawn = pc.Pawn
        for _, raio in ipairs({ 0, 400, 800, 1200, 1600 }) do
            for k = 0, (raio == 0 and 0 or 7) do
                local a = k * math.pi / 4
                local px, py = x + math.cos(a) * raio, y + math.sin(a) * raio
                local z, acima = chaoTerreno(KSL, pawn, px, py)
                if z and (not acima or acima - z > 300) then rx, ry, rz = px, py, z; return end
            end
        end
    end)
    return rz, rx, ry
end
_G.HS3_ALTURA_CHAO = alturaChao

-- ===== comandos do cão (02/12) ==============================================================================
-- Nas estruturas de caça o jogo desliga a roda de comandos do cão: as zonas DA_OpenHuntingStructureZoneActionSet e
-- DA_EnclosedHuntingStructureZoneActionSet têm um GameplayAction_DisableCompanionCommands com todos os comandos
-- (sonda_cao, 02/12). Não mexemos nas zonas: chamamos a função da própria habilidade do comando
-- (GiveCommandToCompanions), que manda a ordem ao cão sem passar pela roda.
-- 02/12 (antes do Advanced Dogs de 9/12): qualquer comando que o jogo tenha como habilidade do cão vale (as novas
-- habilidades aparecem sozinhas em cao_comandos.txt); só nomes simples, para não mandar lixo ao jogo
local function caoComando(nome)
    if type(nome) ~= "string" or not nome:match("^[%a][%w_]*$") or #nome > 40 then return false, "comando desconhecido" end
    local tag = "Companion.Commands." .. nome
    local feito = false
    -- 09/12: a habilidade do cão em campo primeiro; o objeto modelo da classe (Default__) só se não houver outra
    local achadas = {}
    for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        if a:IsValid() and a.CommandTag.TagName:ToString() == tag then
            if a:GetFullName():find("Default__", 1, true) then achadas[#achadas + 1] = a else table.insert(achadas, 1, a) end
        end
    end
    -- 09/12 22h52 (sonda_caes8/9, logo depois de reabrir o jogo, sem usar a roda): o jeito da roda respondia "true" e os
    -- cães não se mexiam. O pedido direto ao componente dos cães do jogador funcionou de primeira: Vem (os 3 cães no
    -- estado 1) e Traz (o jogo escolheu o cão que busca; voltou com o bicho na boca). Carinho (Treat) segue pela habilidade.
    if nome ~= "Treat" then
        local okD = pcall(function()
            local comp
            for _, c in ipairs(FindAllOf("HS3PlayerStateComponent_Companion") or {}) do
                if c:IsValid() and not c:GetFullName():find("Default__", 1, true) then comp = comp or c end
            end
            local ids = {}
            for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
                if c:IsValid() and not c:GetFullName():find("Default__", 1, true) then
                    local i = comp:GetCompanionIndexFromPawn(c)
                    if type(i) == "number" and i >= 0 then ids[#ids + 1] = i end
                end
            end
            if #ids == 0 then error("sem cão em campo") end
            comp:Server_SetCompanionCommandById({ TagName = FName(tag) }, ids)
        end)
        if okD then
            pcall(function() FindFirstOf("HS3PlayerStateComponent_Companion"):SetLastPlayerRequestedCommand({ TagName = FName(tag) }) end)
            return true
        end
    end
    if achadas[1] then
        -- 09/12 22h35 (sonda_caes5, usuário com 3 cães): GiveCommandToCompanions na habilidade só vale depois que a
        -- roda do jogo usou aquele comando uma vez (logo depois de abrir o jogo, "OK" e nada). Acionar a habilidade
        -- pelo sistema de habilidades do jogador (o jeito da roda) funcionou em todos os comandos e nos 3 cães.
        local s
        for _, c in ipairs(FindAllOf("LyraAbilitySystemComponent") or {}) do
            pcall(function() if c:IsValid() and c:GetFullName():find("PlayerState") then s = s or c end end)
        end
        local okA, res = false, false
        if s then okA, res = pcall(function() return s:TryActivateAbilityByClass(achadas[1]:GetClass(), true) end) end
        if not (okA and res) then achadas[1]:GiveCommandToCompanions({ TagName = FName(tag) }) end
        feito = true
    end
    if not feito then return false, "sem a habilidade (cão não está com você?)" end
    pcall(function() FindFirstOf("HS3PlayerStateComponent_Companion"):SetLastPlayerRequestedCommand({ TagName = FName(tag) }) end)
    return true
end

-- ponto onde você está mirando (traço da câmera para a frente, até 300 m; começa 2 m à frente para não
-- bater na própria estrutura)
local function pontoDaMira()
    local r
    pcall(function()
        local pc = FindFirstOf("HS3PlayerController")
        local cam = pc.PlayerCameraManager
        local loc, rot = cam:GetCameraLocation(), cam:GetCameraRotation()
        local KML = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        local f = KML:GetForwardVector(rot)
        local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local a = { X = loc.X + f.X * 200, Y = loc.Y + f.Y * 200, Z = loc.Z + f.Z * 200 }
        local b = { X = loc.X + f.X * 30000, Y = loc.Y + f.Y * 30000, Z = loc.Z + f.Z * 30000 }
        local hit = {}
        local ok = KSL:LineTraceSingle(pc.Pawn, a, b, 0, false, {}, 0, hit, true,
            { R = 0, G = 0, B = 0, A = 0 }, { R = 0, G = 0, B = 0, A = 0 }, 0)
        if ok and hit.Location then r = { X = hit.Location.X, Y = hit.Location.Y, Z = hit.Location.Z } end
    end)
    return r
end

-- 02/12: arma na mão (só leitura). Sonda no jogo (dev\\sonda_arma.lua, 18h38): a barra do Lyra (LyraQuickBarComponent)
-- fica vazia no HS3; quem sabe é o inventário do jogador: HS3InventoryManagerComponent.EquippedInstance é o objeto
-- da arma equipada (B_GunInstance_Merkel_Helix_Speedster_C → item ID_Merkel_Helix_Speedster) e troca na hora com a
-- arma. CurrentSlotIndex é o espaço (0 = arma 1, 4 = arma 2 no layout de 9 espaços). Só lê; grava quando muda.
local armaMao = { antes = nil }
local function inventarioJogador()
    local im = FindFirstOf("HS3InventoryManagerComponent")
    if valid(im) then                                -- 19/12: IsValid antes de GetFullName (queda 0x18)
        local okN, fn = pcall(function() return im:GetFullName() end)
        if okN and not tostring(fn):find("Default__") then return im end
    end
    -- FindAllOf varre o jogo todo: no máximo a cada 30 s (o FindFirstOf costuma achar o do jogador)
    if os.time() - (armaMao.procurou or 0) < 30 then return nil end
    armaMao.procurou = os.time()
    local todos = {}
    pcall(function() todos = FindAllOf("HS3InventoryManagerComponent") or {} end)
    for _, o in ipairs(todos) do
        if valid(o) then
            local ok2, f2 = pcall(function() return o:GetFullName() end)
            if ok2 and not tostring(f2):find("Default__") then return o end
        end
    end
end
local function lerArmaMao()
    local im = inventarioJogador()
    if not im then return end
    local classe, idx = nil, nil
    pcall(function()
        local inst = im.EquippedInstance
        if valid(inst) then classe = inst:GetClass():GetFName():ToString() end
    end)
    pcall(function() idx = im.CurrentSlotIndex end)
    local item = nil
    if classe then
        local nome = classe:match("^B_%w-Instance_(.+)_C$") or classe:match("^(.+)_C$") or classe
        item = "ID_" .. nome
    end
    local chave = tostring(item) .. "|" .. tostring(idx)
    if chave ~= armaMao.antes then
        armaMao.antes = chave
        writeFile(DIR .. "arma_mao.json", jsonEncode({ ts = os.time(), item = item, classe = classe,
                                                       espaco = type(idx) == "number" and idx or nil, fonte = "EquippedInstance" }))
    end
end

-- comandos que o jogo tem para o cão agora (tags Companion.Commands.*), gravados quando mudam (só leitura)
local caoListaAntes = nil
local function listarComandosCao()
    local nomes, vistos = {}, {}
    for _, a in ipairs(FindAllOf("HS3GameplayAbility_CompanionCommand") or {}) do
        if a:IsValid() then
            local t = a.CommandTag.TagName:ToString()
            local n = t:match("^Companion%.Commands%.([%w_]+)$")
            if n and not vistos[n] then vistos[n] = true; nomes[#nomes + 1] = n end
        end
    end
    if #nomes == 0 then return end
    table.sort(nomes)
    local txt = table.concat(nomes, "\n")
    if txt ~= caoListaAntes then
        caoListaAntes = txt
        writeFile(DIR .. "cao_comandos.txt", txt .. "\n")
    end
end

local function caoIr(x, y, z)
    if not z then z = alturaChao(x, y) end
    if not z then return false, "sem altura do chão no destino" end
    local ok, e = pcall(function()
        FindFirstOf("HS3PlayerStateComponent_Companion"):Server_RequestCompanionsGoTo({ X = x, Y = y, Z = z })
    end)
    return ok, e
end

local function loopJogo(ms, fn, nome)
    nome = nome or ("outro laço de " .. ms .. " ms")
    local bruto = fn
    fn = function()
        local t0 = os.clock()
        bruto()
        TEMPO.soma(nome, os.clock() - t0)
    end
    if LoopInGameThreadWithDelay then
        return LoopInGameThreadWithDelay(ms, function() pcall(fn) end)
    end
    -- UE4SS antigo: o laço para quando a função devolve true (04/12: antes devolvia nada e não dava para parar)
    local h = { parado = false }
    LoopAsync(ms, function()
        if h.parado then return true end
        ExecuteInGameThread(function() if not h.parado then pcall(fn) end end)
        return false
    end)
    return h
end

-- 07/12 11h (usuário: "no TRAZER com você numa estrutura, o cão deve largar o bicho a uns 5 m dela, pra não brigar").
-- Teste no jogo (dev\sonda_cao_traz.lua, 11h12): com o bicho na boca, a ordem "ir até" faz o cão LARGAR o bicho na
-- hora, onde ele está, e ir ficar no ponto. Então: "Traz" dado com você numa estrutura (atributo do jogo ou uma
-- estrutura de caça a até 4 m: o esconderijo pequeno não liga o atributo) arma um vigia de 0,25 s; quando o cão volta
-- com o bicho e chega a 5,5 m de você, manda ele ir até onde está: ele larga ali (~5 m da estrutura) e fica.
local trazerVigia = nil
local function naEstrutura(pawn)
    local dentro = false
    pcall(function() dentro = (FindFirstOf("HS3AttributeSet_Detection").InHuntingStructure.CurrentValue or 0) > 0 end)
    if dentro then return true end
    pcall(function()
        local p = pawn:K2_GetActorLocation()
        for i, a in ipairs(FindAllOf("HuntingStructureActor") or {}) do
            if i > 300 or dentro then break end
            pcall(function()
                local t = a:K2_GetActorLocation()
                if (t.X - p.X) ^ 2 + (t.Y - p.Y) ^ 2 < 400 * 400 then dentro = true end
            end)
        end
    end)
    return dentro
end
local function pararTrazerVigia()
    local h = trazerVigia
    trazerVigia = nil
    if not h then return end
    if type(h) == "table" then h.parado = true
    elseif CancelDelayedAction then pcall(CancelDelayedAction, h) end
end
-- 09/12 21h33 (usuário com 3 cães: Labrador, Bávaro e Beagle; "traz" de dentro da estrutura não funcionava): o vigia
-- olhava o primeiro cão do jogo, que pode não ser o que busca. Agora: o cão que está buscando (estado 5) ou com bicho
-- na boca; se nenhum, o Labrador (Retriever); se não houver, o primeiro.
local function caoBuscador()
    local primeiro, retriever = nil, nil
    for _, c in ipairs(FindAllOf("HS3CompanionPawn") or {}) do
        if valid(c) and not c:GetFullName():find("Default__", 1, true) then
            primeiro = primeiro or c
            local busca = false
            pcall(function() busca = c.CompanionState == 5 end)
            if not busca then
                pcall(function() local g = c.CompanionPhysicsHandle.GrabbedComponent; busca = g ~= nil and g:IsValid() end)
            end
            if busca then return c end
            pcall(function() if not retriever and c.CompanionBreed.TagName:ToString():find("%.Retriever") then retriever = c end end)
        end
    end
    return retriever or primeiro
end

local function armarTrazerEstrutura()
    pararTrazerVigia()
    local pawn = FindFirstOf("HS3PlayerController").Pawn
    if not (valid(pawn) and naEstrutura(pawn)) then return false end
    -- 07/12 17h46 (usuário: "no jogo ele traz todos, um por vez, sem eu dar o comando de novo; pelo app traz um e
    -- para"): o "ir até" que faz o cão largar o bicho fora da estrutura troca o comando dele e acaba a sequência do
    -- jogo. Depois de largar, o mod pede "trazer" de novo (3 s depois) até não ter mais bicho. Se o cão pegar de novo
    -- um bicho que ele já largou (mesmo dono ou a até 4 m de onde largou), larga ali e para: sem vai e volta.
    local agora0 = os.time()
    local fim, prazo, pediuEm = agora0 + 600, agora0 + 150, agora0
    local pegou, pegouEm, proximo, n = false, nil, nil, 0
    local largados, pontos = {}, {}
    trazerVigia = loopJogo(250, function()
        if not trazerVigia then return end
        local agora = os.time()
        local cao = caoBuscador()
        local eu = FindFirstOf("HS3PlayerController").Pawn
        if agora > fim or agora > prazo or not (valid(cao) and valid(eu)) then pararTrazerVigia(); return end
        if proximo then                                   -- largou um: pede o próximo
            if agora < proximo then return end
            proximo = nil
            local okR, r1 = pcall(caoComando, "Retrieve")
            pegou, pegouEm, pediuEm, prazo = false, nil, agora, agora + 150
            log("trazer na estrutura: pedindo o próximo bicho (" .. tostring(okR and r1) .. ")")
            return
        end
        if cao.CompanionState ~= 5 then
            if pegou or agora > pediuEm + 10 then         -- terminou (ou não tem mais bicho: nem começou em 10 s)
                if n > 1 then log("trazer na estrutura: " .. n .. " bichos trazidos") end
                pararTrazerVigia()
            end
            return
        end
        local carrega, dono = false, nil
        pcall(function()
            local g = cao.CompanionPhysicsHandle.GrabbedComponent
            if g ~= nil and g:IsValid() then
                carrega = true
                pcall(function() local o = g:GetOwner(); if o and o:IsValid() then dono = o:GetFullName() end end)
            end
        end)
        if not carrega then return end
        local c, p = cao:K2_GetActorLocation(), eu:K2_GetActorLocation()
        if not pegou then pegou, pegouEm = true, { X = c.X, Y = c.Y } end
        local repetido = dono ~= nil and largados[dono]
        for _, q in ipairs(pontos) do
            if (pegouEm.X - q.X) ^ 2 + (pegouEm.Y - q.Y) ^ 2 < 400 * 400 then repetido = true end
        end
        if not repetido and (c.X - p.X) ^ 2 + (c.Y - p.Y) ^ 2 > 550 * 550 then return end     -- 5,5 m (11h14: "mais perto de mim")
        local okG = pcall(function()
            FindFirstOf("HS3PlayerStateComponent_Companion"):Server_RequestCompanionsGoTo({ X = c.X, Y = c.Y, Z = c.Z })
        end)
        emit("cao_comando", { comando = "LargarFora", ok = okG and true or false })
        if repetido then
            log("trazer na estrutura: o cão pegou de novo um bicho já trazido; larguei ali e parei (" .. n .. " trazidos)")
            pararTrazerVigia()
            return
        end
        n = n + 1
        if dono then largados[dono] = true end
        pontos[#pontos + 1] = { X = c.X, Y = c.Y }
        log("trazer na estrutura: cão largou o bicho " .. n .. " a ~5 m de você (" .. tostring(okG) .. ")")
        if n >= 10 then pararTrazerVigia(); return end
        proximo = agora + 3
    end)
    return true
end

local function teleportar(x, y, z)
    calmoAte = os.time() + 90
    -- 09/12 21h48 (usuário, depois da queda 0x34): volta a pausa de 90 s para tudo (cão e animais voltavam em 10/30 s)
    calmoTudo(os.time() + 90)
    caoAte = os.time() + CAO_ESPERA_S
    caoAlcanceAplicado = nil
    -- 07/12: sempre o chão do terreno, livre (nunca copa, teto ou dentro de estrutura).
    -- 07/12 12h17 (usuário: "toda hora tô teleportando no céu ou sem chão… tem que medir antes de chegar"; parar a
    -- queda depois não funciona): medido de LONGE, o chão vem da colisão grosseira do terreno ainda não carregado e sai
    -- metros errado. Com altura dada pelo app (ponto do mapa, barraca: medida com você lá) e o destino a mais de 300 m,
    -- vale a altura do app. O mod só mede quando você está a até 300 m (terreno carregado) ou quando o app não sabe a
    -- altura (aí o app vai em etapas de até 300 m).
    local longe = true
    pcall(function()
        local p = FindFirstOf("HS3PlayerController").Pawn:K2_GetActorLocation()
        longe = (p.X - x) ^ 2 + (p.Y - y) ^ 2 > 30000 * 30000
    end)
    local zc, xc, yc
    if not (z and longe) then zc, xc, yc = alturaChao(x, y) end
    if zc then
        x, y, z = xc, yc, zc
    elseif not z then
        log("viagem cancelada: sem chão livre no destino"); return
    end
    -- 08/12 (Scripts\pouso.lua): chega 2,5 m acima, fica parado no ar até o chão do destino carregar e só então pousa.
    -- zAlvo = altura do caçador de pé (o app manda assim; o chão medido aqui é o pé: + 88 cm)
    local zAlvo = zc and (zc + 88) or z
    local pouso = nil
    pcall(function()
        local ch = loadfile(DIR .. "Scripts\\pouso.lua")
        if ch then pouso = ch() end
    end)
    if pouso and not pouso.ligado(DIR) then pouso = nil end
    local nav = FindFirstOf("NavigationPlayerStateComponent")
    local zEnvio = pouso and (zAlvo + pouso.FOLGA) or (z + 60)
    nav:Server_SafeFastTravel({ { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = x, Y = y, Z = zEnvio }, Scale3D = { X = 1, Y = 1, Z = 1 } } })
    log(string.format("teleporte para %.0f, %.0f%s%s", x, y, zc and " (chão medido de perto)" or " (altura guardada do app)",
        pouso and " com pouso seguro" or ""))
    if pouso then
        local okP, eP = pcall(function() pouso.iniciar({ DIR = DIR }, x, y, zAlvo) end)
        if not okP then log("pouso: " .. tostring(eP)) end
    end
end

-- dados do jogo para a enciclopédia (fauna, cães, armas, roupas, itens + imagens): roda uma vez por versão
local exportador, exportando = nil, false
local function exportarDados(forcar)
    if exportando then return end
    do  -- recarrega sempre (permite atualizar exportar.lua sem reiniciar o jogo)
        local chunk, e = loadfile(DIR .. "Scripts\\exportar.lua")
        if not chunk then log("exportar.lua: " .. tostring(e)); return end
        exportador = chunk()
    end
    if not forcar then
        local f = io.open(DIR .. "jogo_dados.json", "rb")
        if f then
            local cab = f:read(40) or ""; f:close()
            if tonumber(cab:match('"versao":%s*(%d+)')) == exportador.VERSAO then return end
        end
    end
    local marca = io.open(DIR .. "img\\.ok", "rb")
    if marca then marca:close() else
        os.execute('mkdir "' .. DIR .. 'img" 2>nul')
        local m = io.open(DIR .. "img\\.ok", "wb"); if m then m:write("1"); m:close() end
    end
    exportando = true
    exportador.iniciar({ DIR = DIR, log = log, writeFile = writeFile, json = jsonEncode, tagName = tagName, valid = valid,
                         fim = function()
                             exportando = false
                             -- depois de ler os dados, refaz em alta resolução os ícones novos (img\nitidos.txt guarda os já feitos)
                             local ch = loadfile(DIR .. "Scripts\\nitido.lua")
                             if ch then pcall(function() ch().iniciar({ DIR = DIR, log = log }) end) end
                         end })
end

------------------------------------------------------------------ mochila e contratos do jogo
-- (Scripts\mochila.lua e Scripts\contratos.lua, recarregados a cada uso)
local filaMochila = {}
local mochilaMexeu = false
local function ctxScripts() return { DIR = DIR, log = log, emit = emit, writeFile = writeFile, json = jsonEncode, tagName = tagName } end
local function rodarMochila(fn)
    local chunk, e = loadfile(DIR .. "Scripts\\mochila.lua")
    if not chunk then log("mochila.lua: " .. tostring(e)); return end
    local ok, err = pcall(function() fn(chunk(), ctxScripts()) end)
    if not ok then log("mochila: " .. tostring(err)) end
end
local function passoMochila()
    if #filaMochila == 0 then
        if mochilaMexeu then mochilaMexeu = false; rodarMochila(function(mo, ctx) mo.salvar(ctx) end) end
        return
    end
    local line = table.remove(filaMochila, 1)
    local p = {}
    for w in line:gmatch("%S+") do p[#p + 1] = w end
    local acao = p[2]
    mochilaMexeu = true
    rodarMochila(function(mo, ctx)
        if acao == "por" and p[3] and p[4] and tonumber(p[5]) then mo.por(ctx, p[3], p[4], math.tointeger(tonumber(p[5])) or 0)
        elseif acao == "tirar" and p[3] then mo.tirar(ctx, p[3])
        elseif acao == "municao" and p[3] and p[4] then mo.municao(ctx, p[3], p[4])
        elseif acao == "acessorio" and p[3] and p[4] and mo.acessorio then mo.acessorio(ctx, p[3], p[4])
        elseif acao == "tirar_acessorio" and p[3] and p[4] and mo.tirarAcessorio then mo.tirarAcessorio(ctx, p[3], p[4])
        else log("mochila: comando inválido: " .. line) end
    end)
end
local contratosMod = nil    -- Scripts\\contratos.lua, carregado uma vez (antes era recompilado a cada 10 s)
-- 07/12 (usuário): contratos do jogo lidos ao entrar na reserva, logo depois de cada abate e quando um contrato novo
-- aparece (ou some, ou troca o rastreado). A cada 5 s só a assinatura barata (tamanho da lista + rastreado); a leitura
-- completa (contrato -> objetivos) só quando ela muda. Antes: leitura completa a cada 10 s.
local contratosAssin = nil
local function lerContratosJogo()
    if contratosMod == nil then
        local chunk, e = loadfile(DIR .. "Scripts\\contratos.lua")
        contratosMod = chunk and chunk() or false
        if not chunk then log("contratos.lua: " .. tostring(e)) end
    end
    if not contratosMod then return end
    local okA, assin = pcall(contratosMod.assinatura)
    if not okA or not assin then return end
    local depoisAbate = _G.HS3_CONTRATOS_LER and os.time() >= _G.HS3_CONTRATOS_LER
    if assin == contratosAssin and not depoisAbate then return end
    if not vezDaLista() then return end
    marcaLeitura("contratos")
    if pcall(contratosMod.ler, ctxScripts()) then
        contratosAssin = assin
        if depoisAbate then _G.HS3_CONTRATOS_LER = nil end
    end
end

local ultimoNivel = nil
local nivelBruto = false
local nivelDesde = os.time()
-- módulos de Scripts\\ carregados uma vez por sessão (antes hud/mortos/trofeus eram recompilados do disco a cada poucos s)
local modulos = {}
local function modulo(nome)
    local m = modulos[nome]
    if m == nil then
        local ch, e = loadfile(DIR .. "Scripts\\" .. nome)
        if ch then
            local okM, r = pcall(ch)
            m = okM and r or false
            if not okM then log(nome .. ": " .. tostring(r)) end
        else
            log(nome .. ": " .. tostring(e)); m = false
        end
        modulos[nome] = m
    end
    return m or nil
end
_G.HS3_PAINEL_ABRIR = function(id)
    local M = modulo("painel_abate.lua")
    if M then M.abrir({ DIR = DIR, log = log }, id) end
end
local relevoAtivo = false   -- 02/12: Scripts\\relevo.lua medindo o chão (comando "relevo")
local barracasMod = nil     -- Scripts\\barracas.lua (carregado na 1ª vez que há barraca)
local barraca3dMod = nil    -- Scripts\\barraca3d.lua (tela de camuflagem vira barraca de viagem; liga pelo app)
-- 10/12 11h21 (usuário: "vamos testar aumentar esses números: 300 m pra chamar animal, 200 m pra acuar e trazer").
-- sonda_acuar (11h17): DA_CompanionSettings guarda os alcances dos cães (cm). O app escreve cao_alcance.txt
-- ("faro=30000 ouvido=30000 visao=30000 trabalho=20000 acuar=20000 trazer=20000", ou os valores de fábrica para
-- voltar) e o mod põe esses números no objeto do jogo, só na memória (nada no save; ao reabrir o jogo volta ao de
-- fábrica até o mod aplicar de novo). Aplica ao entrar na reserva (depois do prazo do cão) e quando o arquivo muda.
local CAO_ALCANCE_CAMPOS = { trabalho = "OperationalRange", acuar = "BayingChaseDistance", trazer = "RetrieveDistanceMax" }
local CAO_ALCANCE_FOLLOW = { faro = "AnimalScentRange", ouvido = "AnimalAudibleRange", visao = "AnimalVisualRange" }
local function aplicarAlcanceCao(forcar)
    local f = io.open(DIR .. "cao_alcance.txt", "r")
    if not f then return end
    local txt = f:read("*a") or ""
    f:close()
    if not forcar and txt == caoAlcanceAplicado then return end
    local v = {}
    for k, n in txt:gmatch("(%a+)=(%d+)") do v[k] = tonumber(n) end
    local feitos = {}
    for _, c in ipairs(FindAllOf("CompanionSettings") or {}) do
        if c:IsValid() and not c:GetFullName():find("Default__", 1, true) then
            for k, campo in pairs(CAO_ALCANCE_CAMPOS) do
                if v[k] then c[campo] = v[k]; feitos[#feitos + 1] = k .. "=" .. math.floor((c[campo] or 0) / 100) .. "m" end
            end
            local fo = c.Follow
            for k, campo in pairs(CAO_ALCANCE_FOLLOW) do
                if v[k] then fo[campo] = v[k]; feitos[#feitos + 1] = k .. "=" .. math.floor((c.Follow[campo] or 0) / 100) .. "m" end
            end
        end
    end
    if #feitos > 0 then
        caoAlcanceAplicado = txt
        table.sort(feitos)
        log("alcance dos cães: " .. table.concat(feitos, " "))
    end
end

-- 10/12 (usuário: "escolher a tecla da voz, sugerindo as teclas livres do jogo"; sonda_teclas 08h41): para cada ação
-- do jogo (InputAction), as teclas ligadas agora (QueryKeysMappedToAction, já com o que o jogador mudou nos controles;
-- volta uma tabela do Lua). Uma lista simples por chamada. Grava teclas_jogo.txt ("IA_Acao = Tecla1,Tecla2").
-- Uma vez por sessão depois do calmo, e quando o app pede (comando "teclas").
local teclasLidas = false
local function exportarTeclas()
    local sub
    for _, s in ipairs(FindAllOf("EnhancedInputLocalPlayerSubsystem") or {}) do
        if s:IsValid() and not s:GetFullName():find("Default__", 1, true) then sub = sub or s end
    end
    if not sub then return false end
    local linhas = {}
    for _, a in ipairs(FindAllOf("InputAction") or {}) do
        pcall(function()
            if not a:IsValid() then return end
            local nome = a:GetFName():ToString()
            if nome:find("Default__", 1, true) then return end
            local arr = sub:QueryKeysMappedToAction(a)
            local teclas = {}
            if type(arr) == "table" then
                for _, k in ipairs(arr) do
                    -- 26/12: nesta versão a tecla vem embrulhada (LocalUnrealParam); sem o get() vinha "nil" em todas
                    if type(k) == "userdata" and k.get then pcall(function() k = k:get() end) end
                    local kn = k.KeyName
                    teclas[#teclas + 1] = type(kn) == "userdata" and kn:ToString() or tostring(kn)
                end
            end
            if #teclas > 0 then linhas[#linhas + 1] = nome .. " = " .. table.concat(teclas, ",") end
        end)
    end
    if #linhas == 0 then return false end
    local f = io.open(DIR .. "teclas_jogo.txt", "w")
    if f then f:write(table.concat(linhas, "\n")); f:close() end
    log("teclas do jogo lidas: " .. #linhas .. " ações")
    return true
end

local function periodic()
    ticks = ticks + 1
    local tm = os.clock()
    pcall(soltarMarcados)
    local _, _, curto = currentLevel()
    -- qualquer troca de mapa (menu, rancho, reserva): 60 s sem leituras extras enquanto o jogo carrega
    if curto ~= nivelBruto then
        nivelBruto = curto
        nivelDesde = os.time()
        contratosAssin = nil                  -- reserva nova: contratos lidos de novo depois do carregamento
        cacheObj = {}                         -- mapa novo: objetos novos
        if os.time() + 60 > calmoAte then calmoTudo(os.time() + 60) end
        caoCache.ultimo = nil
    end
    -- o acampamento (Hub) e o menu não são reservas: nada de exportar mapa/pontos/névoa ali
    if curto and (curto:find("Hub") or curto:find("Menu")) then curto = nil end
    if curto and curto ~= ultimoNivel and FindFirstOf("HS3PlayerController") then
        ultimoNivel = curto
        _G.HS3_ENTROU_EM = os.time()
        zonasFeitas = nil; geo = {}
        calmoTudo(os.time() + 90)
        caoAte = os.time() + CAO_ESPERA_S
        caoAlcanceAplicado = nil
        local f = io.open(DIR .. "mapa_" .. curto .. ".png", "rb")
        if f then f:close() else pcall(exportMap) end
        -- pontos e calibres (listas dentro de listas do save) só depois do período calmo, no bloco "zonasFeitas" abaixo:
        -- ler na entrada da reserva, com o save ainda carregando, fechou o jogo (30/11, ao trocar de save)
        local f2 = io.open(DIR .. "catalogo_v2.json", "rb")
        if f2 then f2:close() else pcall(iniciarCatalogo) end
    end
    tm = TEMPO.marca("· troca de mapa", tm)
    if catalogo then pcall(passoCatalogo) end
    tm = TEMPO.marca("· catálogo", tm)
    -- (cria widgets do jogo: só numa reserva já carregada; criar objeto durante carregamento fecha o jogo)
    -- (antes esperava o período calmo de 90 s; agora 10 s depois de o mapa trocar, com o jogador já no mundo)
    if ticks % 2 == 0 and curto and os.time() - nivelDesde >= 10 and valid(FindFirstOf("HS3PlayerController")) then
        -- contratos do app na caixa de objetivos do jogo (Scripts\hud.lua, recarregado a cada vez)
        local f = io.open(DIR .. "hud.txt", "rb")
        if f then
            f:close()
            local H = modulo("hud.lua")
            if H then
                local okH, errH = pcall(H.sincronizar, { DIR = DIR, log = log })
                if not okH and ticks % 60 == 0 then log("hud: " .. tostring(errH)) end
            end
        end
    end
    tm = TEMPO.marca("· caixa de objetivos (hud)", tm)
    -- barracas do app no mapa do jogo (Scripts\barracas.lua): só depois do carregamento, com o jogador no mundo
    if curto and os.time() > calmoAte and valid(FindFirstOf("HS3PlayerController")) then
        local f = io.open(DIR .. "barracas_jogo.txt", "rb")
        if f then
            f:close()
            if not barracasMod then
                local chunk, eB = loadfile(DIR .. "Scripts\\barracas.lua")
                if chunk then barracasMod = chunk() else log("barracas.lua: " .. tostring(eB)); barracasMod = false end
            end
            if barracasMod then
                local okB, errB = pcall(barracasMod.sincronizar, { DIR = DIR, log = log, nivel = curto })
                if not okB and ticks % 30 == 0 then log("barracas: " .. tostring(errB)) end
            end
        end
    end
    tm = TEMPO.marca("· barracas no mapa do jogo", tm)
    -- barraca 3D (Scripts\barraca3d.lua): cria a barraca de lona das barracas do app; só depois do calmo
    -- (criar objeto com a reserva carregando fecha o jogo). 07/12 12h10 (usuário: "pedi para desmontar a barraca e
    -- demorou muito para sumir"): o calmo de 90 s depois de cada teleporte segurava também o APAGAR; apagar vale já
    -- 10 s depois de entrar na reserva (só_apagar no calmo).
    local soApagar = os.time() <= calmoAte
    if curto and (not soApagar or os.time() - nivelDesde >= 10) and valid(FindFirstOf("HS3PlayerController")) then
        local f = io.open(DIR .. "barraca3d.txt", "rb")
        if f then
            f:close()
            if barraca3dMod == nil then
                local chunk, e3 = loadfile(DIR .. "Scripts\\barraca3d.lua")
                if chunk then barraca3dMod = chunk() else log("barraca3d.lua: " .. tostring(e3)); barraca3dMod = false end
            end
            if barraca3dMod then
                local ok3, err3 = pcall(barraca3dMod.sincronizar, { DIR = DIR, log = log, nivel = curto, so_apagar = soApagar })
                if not ok3 and ticks % 30 == 0 then log("barraca3d: " .. tostring(err3)) end
            end
        end
    end
    tm = TEMPO.marca("· barracas 3D", tm)
    -- câmeras de trilha (Scripts\\cameras.lua): mesma regra das barracas (criar só depois do calmo)
    if curto and (not soApagar or os.time() - nivelDesde >= 10) and valid(FindFirstOf("HS3PlayerController")) then
        local f = io.open(DIR .. "cameras_jogo.txt", "rb")
        if f then
            f:close()
            local mc = modulo("cameras.lua")
            if mc then
                if soApagar then mc.cancelar(ctxScripts()) end
                local okK, errK = pcall(mc.sincronizar, { DIR = DIR, log = log, nivel = curto, so_apagar = soApagar })
                if not okK and ticks % 30 == 0 then log("câmeras: " .. tostring(errK)) end
                if not soApagar then pcall(mc.ganchos, { log = log }) end
            end
        end
    end
    tm = TEMPO.marca("· câmeras de trilha", tm)
    -- comedouro (Scripts\\comedouro.lua, 29/12): só existe com comedouro.txt (chave em Ajustes, comedouros.py); falta testar no jogo
    if curto and (not soApagar or os.time() - nivelDesde >= 10) and valid(FindFirstOf("HS3PlayerController")) then
        local f = io.open(DIR .. "comedouro.txt", "rb")
        if f then
            f:close()
            local mc = modulo("comedouro.lua")
            if mc then
                local okC, errC = pcall(mc.sincronizar, { DIR = DIR, log = log, nivel = curto, so_apagar = soApagar })
                if not okC and ticks % 30 == 0 then log("comedouro: " .. tostring(errC)) end
            end
        end
        tm = TEMPO.marca("· comedouro", tm)
    end
    -- animais no lugar da Espreita, da ameaça e da História (Scripts\\guiados.lua, 30/12): só existe com guiados.txt (chave em Ajustes, guiados.py)
    if curto and valid(FindFirstOf("HS3PlayerController")) then
        local f = io.open(DIR .. "guiados.txt", "rb")
        if f then
            f:close()
            local mg = modulo("guiados.lua")
            if mg then
                local okG, errG = pcall(mg.sincronizar, { DIR = DIR, log = log, nivel = curto, so_apagar = soApagar or os.time() <= calmoAte, comedouro = modulo("comedouro.lua") })
                if not okG and ticks % 30 == 0 then log("guiados: " .. tostring(errG)) end
            end
        end
        tm = TEMPO.marca("· guiados", tm)
    end
    pcall(passoMochila)
    tm = TEMPO.marca("· mochila", tm)
    local calmo = os.time() <= calmoAte          -- jogo carregando / logo após viagem ou passar o tempo
    if curto and os.time() > caoAte and ticks % 5 == 3 then pcall(aplicarAlcanceCao) end
    if curto and not calmo and ticks % 3 == 1 then              -- 22/12: pintura da F-150 escolhida no app
        local mp = modulo("pintura.lua")
        if mp then
            local okP, eP = pcall(mp.passo, { DIR = DIR, log = log })
            if not okP and ticks % 60 == 1 then log("pintura: " .. tostring(eP)) end
        end
    end
    if curto and not calmo and not teclasLidas and ticks % 10 == 7 then
        local okT, r = pcall(exportarTeclas)
        teclasLidas = okT and r or teclasLidas
    end
    tm = TEMPO.marca("· cão, pintura e teclas", tm)
    if not calmo and ticks % 5 == 3 and #filaMochila == 0 then lerContratosJogo() end
    tm = TEMPO.marca("· contratos do jogo", tm)
    if not calmo and ticks % 15 == 0 then pcall(writeEquipamento) end
    tm = TEMPO.marca("· equipamento", tm)
    if os.time() > animaisAte and ticks % 2 == 0 then pcall(writeAnimals) end      -- posição dos animais a cada 2 s (antes 5 s)
    tm = TEMPO.marca("· animais perto", tm)
    -- pontos descobertos a cada 5 min (o app marca na hora as estruturas por onde você passa)
    -- v0.1.34 tinha um gancho na descoberta: fechou o jogo ao descobrir uma estrutura. Não usar.
    if curto and ticks % 120 == 0 and zonasOk == curto and vezDaLista() then pcall(exportPois) end
    -- zona descoberta agora: a lista de descobertas cresce; exporta em seguida (antes só a cada 5 min)
    if curto and ticks % 15 == 4 and vezDaLista() then
        pcall(function()
            local n = contarDescobertas()
            if n and descobertasAntes and n ~= descobertasAntes then exportarEm = os.time() + 5 end
            descobertasAntes = n
        end)
    end
    if exportarEm and os.time() >= exportarEm and vezDaLista() then exportarEm = nil; pcall(exportPois) end
    if calibresEm and os.time() >= calibresEm and vezDaLista() then
        calibresEm = nil
        marcaLeitura("calibres")
        local okC, feito = pcall(exportCalibres)
        if okC and feito then calibresFeito = curto end
    end
    tm = TEMPO.marca("· pontos, zonas e calibres", tm)
    -- 05/12: horários reais de comer/dormir de cada espécie (Scripts\horarios.lua, só leitura; o app usa no
    -- horário das zonas e da tocaia em vez da tabela padrão). O módulo só recalcula ao ver espécie nova ou a cada 10 min.
    if curto and ticks % 30 == 17 and vezDaLista() then
        pcall(function()
            marcaLeitura("horários")
            local Hr = modulo("horarios.lua")
            if Hr then Hr.exportar({ DIR = DIR, nivel = curto, json = jsonEncode, log = log }) end
        end)
    end
    tm = TEMPO.marca("· horários das espécies", tm)
    -- 19/12: pegada vista durante missão de pegadas da história -> leitura da carreira logo em seguida
    if curto and os.time() > calmoAte then pcall(pegadasOlhar, os.time()) end
    -- 07/12: carreira guardada pelo jogo (abates, armas, objetivos do diário, contratos de história) -> carreira.json
    local carreiraJa = curto and #PEG.agenda > 0 and PEG.agenda[1] <= os.time() and listasLivres()
    if curto and (ticks % 60 == 37 or carreiraJa) and vezDaLista() then
        if carreiraJa then pegadasHora(os.time()) end
        pcall(function()
            marcaLeitura("carreira")
            local Cr = modulo("carreira.lua")
            if Cr then local c = ctxScripts(); c.nivel = curto; Cr.exportar(c) end
        end)
    end
    tm = TEMPO.marca("· carreira e pegadas", tm)
    -- 14/12: tocas e áreas de comer da caça pequena que estão carregadas perto (Scripts\tocas.lua, só leitura).
    -- Junta o que vai aparecendo enquanto o caçador anda e só regrava quando aparece zona nova.
    if curto and ticks % 60 == 27 and os.time() > calmoAte and vezDaLista() then   -- 27: livre da fila de leituras
        pcall(function()
            marcaLeitura("tocas")
            local To = modulo("tocas.lua")
            if To then local c = ctxScripts(); c.nivel = curto; To.exportar(c) end
        end)
    end
    tm = TEMPO.marca("· tocas", tm)
    -- logo que o mapa termina de carregar (fim do período calmo), exporta pontos e zonas uma vez
    -- (se as zonas falharem, tenta de novo a cada 10 s até gravar)
    if curto and (zonasFeitas ~= curto or zonasOk ~= curto) and ticks % 10 == 0 and vezDaLista() then
        zonasFeitas = curto
        pcall(exportPois)                                -- névoa só quando o app pede (leitura pesada)
        if calibresFeito ~= curto then calibresEm = os.time() + 6 end
    end
    tm = TEMPO.marca("· pontos e zonas (entrada)", tm)
    -- 02/12: arma na mão (a cada 2 s). Pedido do usuário: começa 10 s depois de entrar na reserva, sem esperar o
    -- período calmo (é só ler uma propriedade de objeto do inventário; o que fechou o jogo no carregamento foram
    -- listas dentro de listas do save). Viagem rápida no mesmo mapa não recarrega nada: continua lendo.
    if curto and ticks % 2 == 1 and os.time() - nivelDesde >= 10 and valid(FindFirstOf("HS3PlayerController")) then
        pcall(lerArmaMao)
    end
    tm = TEMPO.marca("· arma na mão", tm)
    -- 02/12: comandos do cão que o jogo tem agora (para o app mostrar os novos do Advanced Dogs)
    if curto and naReserva() and ticks % 30 == 12 and os.time() > calmoAte then
        pcall(listarComandosCao)
    end
    -- sala de troféus: avisa quando aparece animal empalhado novo (o app tira print no PC)
    if nivelBruto and noMundo() and ticks % 45 == 20 and vezDaLista() and valid(FindFirstOf("HS3PlayerController")) then
        pcall(function()
            marcaLeitura("troféus")
            local T = modulo("trofeus.lua")
            if not T then return end
            local total, porNivel = T.contar()
            if not total then return end
            if trofeusAntes and total > trofeusAntes then
                emit("empalhado", { total = total, antes = trofeusAntes, por_nivel = porNivel })
            end
            trofeusAntes = total
        end)
    end
    tm = TEMPO.marca("· comandos do cão e troféus", tm)
    -- animais mortos no mapa (natural = sem tiro do jogador); só regrava quando a lista muda (v0.1.43)
    if curto and ticks % 30 == 5 and os.time() > calmoAte then
        pcall(function()
            local M = modulo("mortos.lua")
            if not M then return end
            local lista, ass = M.ler()
            if ass ~= mortosAssinatura then
                mortosAssinatura = ass
                writeFile(DIR .. "mortos.json", jsonEncode({ ts = os.time(), mortos = M.completar(lista) }))
            end
        end)
    end
    tm = TEMPO.marca("· mortos", tm)
    -- animais alvejados neste mapa (feridos ou mortos) para o card do app e o card de abate; só regrava quando muda.
    -- 02/12: a leitura completa (acertos de cada animal + todos os animais perto) a cada 4 s engasgava a tela de abate.
    -- Agora: a cada 4 s só conta os animais alvejados (barato); a leitura completa vai a cada 4 s só nos 3 min depois
    -- de um tiro novo (o card de abate precisa saber quando ele cai) ou com animal ferido por perto (até 10 min);
    -- fora disso, a cada 30 s. Com a tela de abate aberta, nada.
    if curto and ticks % 4 == 3 and os.time() > calmoAte and not _G.HS3_TELA_ABATE then
        pcall(function()
            local M = modulo("mortos.lua")
            if not M then return end
            local agora = os.time()
            local n = M.contar(curto)
            if n ~= alvej.n or curto ~= alvej.nivel then alvej.n, alvej.nivel, alvej.mudouEm = n, curto, agora end
            local recente = agora - alvej.mudouEm
            if not (recente <= 180 or (alvej.ferido and recente <= 600) or agora - alvej.lidoEm >= 30) then return end
            alvej.lidoEm = agora
            local ids = {}
            for _, m in ipairs((M.ler())) do ids[m.id] = true end
            local lista, ass = M.alvejados(curto, ids)
            alvej.ferido = false
            for _, t in ipairs(lista) do if t.vivo == true then alvej.ferido = true end end
            if ass ~= alvejadosAssinatura then
                alvejadosAssinatura = ass
                writeFile(DIR .. "alvejados.json", jsonEncode({ ts = os.time(), mapa = curto, lista = lista }))
            end
        end)
    end
    TEMPO.marca("· alvejados", tm)
end

-- utilidades disponíveis para scripts de desenvolvimento (pasta dev\)
HS3 = { log = log, emit = emit, json = jsonEncode, tagName = tagName, valid = valid, dir = DIR }

------------------------------------------------------------------ laços
-- Tudo roda na linha do jogo (LoopInGameThreadWithDelay, UE4SS 4). O LoopAsync antigo rodava numa linha
-- paralela que mexia no Lua ao mesmo tempo que os ganchos do jogo: com vários animais marcados de uma vez
-- isso corrompia o Lua e fechava o jogo (30/11 uapiti, 01/12 coelhos).
_G.HS3_LOOP = loopJogo
-- para um laço criado pelo HS3_LOOP (serve para os dois jeitos acima)
_G.HS3_PARAR = function(h)
    if h == nil then return end
    if type(h) == "table" and h.parado ~= nil then h.parado = true; return end
    if CancelDelayedAction then pcall(CancelDelayedAction, h) end
end

-- 10/12 09h48 (usuário: "tecla H que tira e põe a luneta da arma na mão"; teste no jogo com o Winchester 70): trocar o
-- acessório pelo save deixa a arma na mão com o modelo velho e sem o contador de munição até guardar e puxar de novo.
-- sonda_luneta: HolsterCurrentEquippedItem(sem animação, forçar) e, 0,8 s depois, EquipItemInSlot(mesmo espaço) = arma
-- de volta na mão já sem (ou com) a luneta e com o contador. "luneta <arma> <acessório> tirar|por" faz a troca na
-- hora (fora da fila da mochila) e puxa de novo; o save é gravado depois, como nas outras trocas. O inventário vem do
-- inventarioJogador() da arma na mão (já sem o objeto modelo).
local function trocarLuneta(arma, acessorio, modo)
    rodarMochila(function(mo, ctx)
        if modo == "tirar" then mo.tirarAcessorio(ctx, arma, acessorio) else mo.acessorio(ctx, arma, acessorio) end
    end)
    mochilaMexeu = true
    local im = inventarioJogador()
    if not im then return end
    local slot = im.CurrentSlotIndex
    if type(slot) ~= "number" or slot < 0 then return end
    im:HolsterCurrentEquippedItem(true, true)
    local n, h = 0, nil
    h = loopJogo(400, function()
        n = n + 1
        if n < 2 then return end
        _G.HS3_PARAR(h)
        local i2 = inventarioJogador()
        if i2 then i2:EquipItemInSlot(slot, false, true) end
    end)
end

-- 26/12: escolher a munição na tela do jogo (Scripts\municao_tela.lua; o app lê a tecla e o clique)
local function itemNaMao()
    local im = inventarioJogador()
    if not im or not valid(im.EquippedInstance) then return nil end
    local classe = im.EquippedInstance:GetClass():GetFName():ToString()
    return "ID_" .. (classe:match("^B_%w-Instance_(.+)_C$") or classe:match("^(.+)_C$") or classe)
end
local ctxMunicaoTela = { DIR = DIR, log = log, mao = itemNaMao, reler = lerArmaMao,
    trocar = function(arma, municao)      -- troca e guarda/puxa a arma na hora; o save vai no fim, como nas outras trocas
        rodarMochila(function(mo, ctx) mo.municao(ctx, arma, municao); mo.repuxar(ctx) end)
        mochilaMexeu = true
    end }

local function lerComandos()
    -- 04/12: primeiro troca o nome (cmd.txt -> cmd.lendo) e só depois lê. Antes lia e apagava: um comando escrito
    -- pelo app entre as duas coisas se perdia, e no Windows o apagar falhava com o app escrevendo, e os mesmos
    -- comandos rodavam de novo no segundo seguinte. Se o app estiver escrevendo, a troca falha e tenta no próximo.
    local LENDO = CMD_FILE .. ".lendo"
    local f0 = io.open(CMD_FILE, "r")
    if not f0 then return false end
    f0:close()
    os.remove(LENDO)
    if not os.rename(CMD_FILE, LENDO) then return false end
    local f = io.open(LENDO, "r")
    if not f then return false end
    local text = f:read("*a") or ""
    f:close()
    os.remove(LENDO)
    if text:match("^%s*$") then return false end
    for line in text:gmatch("[^\r\n]+") do
        local cmd, arg, ref = line:match("^(%S+)%s*(%S*)%s*(%S*)")
        local n = tonumber(arg)
        ExecuteInGameThread(function()
            local ok, err = pcall(function()
                if cmd == "add_credits" and n then giveCredits(n, ref)
                elseif cmd == "add_rep" and n then giveReputation(n, ref, line:match("^add_rep%s+%S+%s+%S+%s+(%S+)"))
                elseif cmd == "status" then log("status solicitado")
                elseif cmd == "pin" then
                    local x, y, z = line:match("^pin%s+(%S+)%s+(%S+)%s*(%S*)")
                    setPin(tonumber(x), tonumber(y), tonumber(z) or 0)
                elseif cmd == "unpin" then clearPin()
                elseif cmd == "dormir" and tonumber(arg) then passarTempo(tonumber(arg))
                elseif cmd == "comprar" and arg ~= "" then comprar(arg, ref)
                elseif cmd == "catalogo" then iniciarCatalogo()
                elseif cmd == "exportar_dados" then
                    local _, _, curto = currentLevel()
                    if not curto or curto:find("Hub") or curto:find("Menu") or not FindFirstOf("HS3PlayerController") then
                        log("exportar_dados: entre numa reserva primeiro")
                    else exportarDados(true) end
                elseif cmd == "relevo" then
                    -- 02/12: alturas do chão numa grade (só leitura) para a rota da tocaia
                    local id, x0, y0, nx, ny, passo = line:match("^relevo%s+(%S+)%s+(%S+)%s+(%S+)%s+(%S+)%s+(%S+)%s+(%S+)")
                    local m = modulo("relevo.lua")
                    if m then
                        m.pedir(ctxScripts(), id, tonumber(x0), tonumber(y0), tonumber(nx), tonumber(ny), tonumber(passo))
                        relevoAtivo = m.ativo()
                    end
                elseif cmd == "visada" then
                    -- 02/12: linhas de visada dos pontos de espera até a zona (só leitura)
                    local m = modulo("relevo.lua")
                    if m and arg ~= "" then
                        m.pedirVisada(ctxScripts(), arg)
                        relevoAtivo = m.ativo()
                    end
                elseif cmd == "teleport" then
                    local x, y, z = line:match("^teleport%s+(%S+)%s+(%S+)%s*(%S*)")
                    teleportar(tonumber(x), tonumber(y), tonumber(z))
                elseif cmd == "carro" then
                    -- carro x y [z] [espera]: traz para perto do ponto o carro que o jogo já criou (carro.lua);
                    -- "espera" = o jogador está perto da sede, onde o jogo cria o carro: aguarda uns segundos por ele
                    local x, y, z = line:match("^carro%s+(%S+)%s+(%S+)%s*(%S*)")
                    x, y, z = tonumber(x), tonumber(y), tonumber(z)
                    local m = x and y and modulo("carro.lua")
                    if m then m.trazer(ctxScripts(), x, y, z or alturaChao(x, y), line:find(" espera", 1, true) ~= nil) end
                elseif cmd == "carro_tem" then
                    -- só leitura: avisa o app se o jogo já criou o carro (evento "carro": tem / nao_tem)
                    local m = modulo("carro.lua")
                    if m then m.tem(ctxScripts()) end
                elseif cmd == "descobrir" then
                    -- descobrir <hash> <hash> ...: zonas de bandos aprendidos pelo app viram descobertas no mapa do jogo
                    local hs = {}
                    for h in line:sub(10):gmatch("%-?%d+") do hs[#hs + 1] = tonumber(h) end
                    -- 07/12: com listas ocupadas (logo depois de carregar ou de mexer no mapa) não faz nada; o app repete
                    local n = listasLivres() and descobrirZonas(hs) or 0
                    log("descobrir: " .. n .. " de " .. #hs .. " zonas")
                    emit("zonas_descobertas", { n = n, pedidas = #hs })
                elseif cmd == "autoandar" then
                    -- autoandar iniciar (lê rota_auto.txt) | autoandar parar <motivo>
                    local A = modulo("autoandar.lua")
                    _G.HS3_AUTO_MOD = A
                    if not A then log("autoandar.lua não carregou")
                    elseif arg == "iniciar" then
                        local _, _, curto = currentLevel()
                        A.iniciar({ DIR = DIR, nivel = curto })
                    else A.parar(ref ~= "" and ref or "app") end
                elseif cmd == "hud_volta" then
                    hudVolta()
                elseif cmd == "cao" then
                    -- cao <Comando>: Callback (vem), Heel (junto), Stay (fica), Retrieve (traz), Trail (rastrear), Treat
                    local okC, e = caoComando(arg)
                    log("cão " .. arg .. ": " .. (okC and "OK" or tostring(e)))
                    if okC and arg == "Retrieve" then
                        local okV, armado = pcall(armarTrazerEstrutura)
                        if okV and armado then log("trazer: você está numa estrutura, o cão vai largar o bicho a ~5 m dela") end
                    elseif okC then
                        pararTrazerVigia()
                    end
                    emit("cao_comando", { comando = arg, ok = okC and true or false, erro = (not okC) and tostring(e) or nil })
                elseif cmd == "cao_teleporte" then
                    -- traz o cão para o seu lado (a mesma função que o jogo usa depois de uma viagem rápida): para quando
                    -- ele está em "fica" e longe demais (mais de ~70 m o jogo ignora "vem", e em "fica" ignora "ir até")
                    local okC, e = pcall(function()
                        FindFirstOf("HS3PlayerStateComponent_Companion"):Server_TeleportCompanionToActor(FindFirstOf("HS3PlayerController").Pawn)
                    end)
                    log("cão trazido para perto: " .. (okC and "OK" or tostring(e)))
                    emit("cao_comando", { comando = "Teleporte", ok = okC and true or false, erro = (not okC) and tostring(e) or nil })
                elseif cmd == "cao_ir" or cmd == "cao_mira" then
                    -- cao_ir x y [z]: manda o cão até o ponto do mapa; cao_mira: até onde você está mirando
                    local x, y, z
                    if cmd == "cao_ir" then
                        x, y, z = line:match("^cao_ir%s+(%S+)%s+(%S+)%s*(%S*)")
                        x, y, z = tonumber(x), tonumber(y), tonumber(z)
                    else
                        local m = pontoDaMira()
                        if m then x, y, z = m.X, m.Y, m.Z end
                    end
                    local okC, e = false, "sem ponto"
                    if x and y then okC, e = caoIr(x, y, z) end
                    log(cmd .. ": " .. (okC and "OK" or tostring(e)))
                    emit("cao_comando", { comando = cmd == "cao_ir" and "GotoLocation" or "Mira", ok = okC and true or false,
                                          erro = (not okC) and tostring(e) or nil, x = x, y = y })
                elseif cmd == "cobrar" then
                    -- cobrar <créditos> <ref>: itens do app (barracas, câmeras...) pagos com o dinheiro do jogo
                    local valor, r = line:match("^cobrar%s+(%d+)%s*(%S*)")
                    valor = tonumber(valor)
                    if valor and not jaPago("cobrar", r) then
                        local alvo
                        pcall(function()
                            FindFirstOf("HS3StoreSaveGame").CurrencyTypeList:ForEach(function(_, e)
                                local it = e:get()
                                if tagName(it.CurrencyType) == "Currency.Credits" then alvo = it end
                            end)
                        end)
                        local ok = alvo ~= nil and alvo.CurrencyAmount >= valor
                        if ok then alvo.CurrencyAmount = alvo.CurrencyAmount - valor end
                        log(string.format("cobrança $%d: %s", valor, ok and "OK" or "FALHOU"))
                        emit("compra", { item = "app", ok = ok, ref = r, erro = (not ok) and "créditos insuficientes" or nil, depois = alvo and alvo.CurrencyAmount })
                    end
                elseif cmd == "camera_por" then
                    local r, alt = line:match("^camera_por%s+(%S+)%s*(%d*)")
                    local mc = modulo("cameras.lua")
                    if mc and r then mc.escolher(ctxScripts(), r, alt) end
                elseif cmd == "comedouro_lugar" then
                    -- comedouro_lugar <ref> <x> <y> <z> <giro> [modelo]: o chão serve? (o app só cobra depois)
                    local r, x, y, z, g, t = line:match("^comedouro_lugar%s+(%S+)%s+(%S+)%s+(%S+)%s+(%S+)%s+(%S+)%s*(%a*)")
                    local mc = modulo("comedouro.lua")
                    if r and os.time() <= calmoAte then emit("comedouro_lugar", { ref = r, ok = false, erro = "O jogo ainda está carregando. Tente de novo em alguns segundos." })
                    elseif mc and tonumber(g) then mc.conferir(ctxScripts(), r, tonumber(x), tonumber(y), tonumber(z), tonumber(g), t) end
                elseif cmd == "camera_foto" then
                    -- camera_foto <ref> <x> <y> <z> <yaw> <pitch> <espera> <ids|teste> [<x> <y> <z> do comedouro]
                    local t = {}
                    for v in line:gmatch("%S+") do t[#t + 1] = v end
                    local mc = modulo("cameras.lua")
                    if mc and t[2] then
                        if os.time() <= calmoAte then emit("camera_foto", { ref = t[2], ok = false, motivo = "calmo" })
                        else mc.fotografar(ctxScripts(), t[2], tonumber(t[3]), tonumber(t[4]), tonumber(t[5]), tonumber(t[6]), tonumber(t[7]), tonumber(t[8]), t[9], tonumber(t[10]), tonumber(t[11]), tonumber(t[12])) end
                    end
                elseif cmd == "nitido" then
                    local ch, e = loadfile(DIR .. "Scripts\\nitido.lua")
                    if ch then ch().iniciar({ DIR = DIR, log = log }) else log("nitido.lua: " .. tostring(e)) end
                elseif cmd == "export_map" then exportMap(); exportPois(); exportCalibres()
                elseif cmd == "nevoa" then
                    -- névoa do mapa: 524 mil leituras (lista dentro de lista) -> só quando você pede no app
                    local _, _, curto = currentLevel()
                    if curto and not curto:find("Hub") and not curto:find("Menu") then exportFog(); log("névoa exportada") end
                elseif cmd == "mochila" then
                    -- mochila ler | mochila por <item> <tipo> <idx> | mochila tirar <item> | mochila municao <arma> <municao>
                    -- leitura na hora; trocas vão para a fila (uma por segundo, depois salva e relê)
                    if arg == "ler" then if os.time() > calmoAte then rodarMochila(function(mo, ctx) mo.ler(ctx) end) end
                    elseif arg == "armas" then rodarMochila(function(mo, ctx) if mo.armas then mo.armas(ctx) end end)
                    else filaMochila[#filaMochila + 1] = line end
                elseif cmd == "luneta" then
                    local arma, acessorio, modo = line:match("^luneta%s+(%S+)%s+(%S+)%s+(%S+)")
                    if arma and (modo == "tirar" or modo == "por") then
                        local okL, eL = pcall(trocarLuneta, arma, acessorio, modo)
                        log("luneta: " .. modo .. " " .. acessorio .. " (" .. arma .. ")" .. (okL and "" or (" ERRO " .. tostring(eL))))
                    end
                elseif cmd == "licencas" or cmd == "licenca" then
                    -- licencas (lê) | licenca <tag da espécie> <preço> <ref> (compra/renova na reserva atual)
                    local ch, e = loadfile(DIR .. "Scripts\\licencas.lua")
                    if not ch then log("licencas.lua: " .. tostring(e)); return end
                    local li = ch()
                    if cmd == "licencas" then if os.time() > calmoAte then li.ler(ctxScripts()) end
                    else
                        local tag, preco, r = line:match("^licenca%s+(%S+)%s+(%d+)%s*(%S*)")
                        if tag and not jaPago("licenca", r) then li.comprar(ctxScripts(), tag, tonumber(preco), r) end
                    end
                elseif cmd == "municao" then
                    -- municao [créditos por bala] [ref]: enche a reserva das armas da mochila até o máximo do jogo
                    local ch, e = loadfile(DIR .. "Scripts\\municao.lua")
                    if not ch then log("municao.lua: " .. tostring(e)); return end
                    local preco, r = line:match("^municao%s*(%d*)%s*(%S*)")
                    if not jaPago("municao", r) then ch().recarregar(ctxScripts(), tonumber(preco) or 0, r) end
                elseif cmd == "vestir" then
                    -- 17/12 (modo história): vestir <etiqueta>=<Tipo:Nome> ... <ref>: roupa da missão, peças que o caçador já tem
                    local ch, e = loadfile(DIR .. "Scripts\\roupa.lua")
                    if not ch then log("roupa.lua: " .. tostring(e)); return end
                    ch().vestir(ctxScripts(), line)
                elseif cmd == "chamarizes" then
                    -- 17/12 (modo história): lê os chamarizes postos no chão (só leitura) para chamarizes.json
                    local ch, e = loadfile(DIR .. "Scripts\\chamariz.lua")
                    if not ch then log("chamariz.lua: " .. tostring(e)); return end
                    ch().ler(ctxScripts())
                elseif cmd == "cao_alcance" then
                    local okA, eA = pcall(aplicarAlcanceCao, true)
                    if not okA then log("alcance dos cães: ERRO " .. tostring(eA)) end
                elseif cmd == "teclas" then
                    local okT, r = pcall(exportarTeclas)
                    if not (okT and r) then log("teclas: " .. tostring(r)) end
                elseif cmd == "autoteste" then
                    -- compatibilidade depois de atualização do jogo (só leitura)
                    local ch, e = loadfile(DIR .. "Scripts\\autoteste.lua")
                    if not ch then log("autoteste.lua: " .. tostring(e)); return end
                    local c = ctxScripts()
                    ch().rodar(c)
                elseif cmd == "script" and arg ~= "" and arg:match("^[%w_%-]+%.lua$") then
                    local chunk, e = loadfile(DIR .. "dev" .. "\\" .. arg)
                    if not chunk then log("script erro ao carregar: " .. tostring(e)); return end
                    local okS, res = pcall(chunk)
                    log("script " .. arg .. ": " .. (okS and ("ok " .. tostring(res)) or ("ERRO " .. tostring(res))))
                else log("comando desconhecido: " .. line) end
            end)
            if not ok then log("ERRO comando: " .. tostring(err)) end
        end)
    end
    return false
end

loopJogo(3000, function() tryHookAbate(); tryCard() end, "gancho do abate e ficha no jogo")
-- 29/12: binóculo e chamado sem gancho (Scripts\avisos.lua). O gancho de funções de Blueprint do UE4SS, por onde eles
-- passavam, fechou o jogo 3 vezes (28/12 10h55 e 12h47, 29/12 11h21). A área de avisos é olhada a cada 50 ms, como o
-- card de situação já fazia: uma chamada leve quando não há aviso, e a ficha entra antes de o card do jogo acabar de surgir.
local ctxAvisos = {
    log = log, naReserva = naReserva, marcar = marcarAvistado,
    calmo = function() return os.time() <= calmoAte end,
    perto = function(id) return animaisPerto[id] end,
    cosmetico = function(id) return cosmeticos[id] end,
}
loopJogo(50, function()
    local av = avisosMod()
    if av then av.passo(ctxAvisos) end
end, "binóculo (card do jogo)")
loopJogo(1000, function()
    local t = os.clock()
    pcall(writeState); t = TEMPO.marca("estado (state.json)", t)
    pcall(periodic); t = TEMPO.marca("leituras de cada segundo", t)
    pcall(lerComandos); TEMPO.marca("comandos do app", t)
    if ticks % 60 == 50 then pcall(TEMPO.gravar, DIR .. "tempos.json") end
end, "laço de 1 s (inteiro)")
loopJogo(150, emitirTeclas, "teclas do app")          -- F7/F8/F9 respondem rápido
loopJogo(100, function()             -- 26/12: lista de munição na tela
    local mt = modulo("municao_tela.lua")
    if mt then mt.passo(ctxMunicaoTela) end
end, "munição na tela")
local ctxPainelTela = { DIR = DIR, log = log }
loopJogo(100, function()             -- 26/12: painel do app dentro do jogo (fotos da página, como os cards)
    local pt = modulo("painel_tela.lua")
    if pt then pt.passo(ctxPainelTela) end
end, "painel no jogo")
loopJogo(100, function()             -- 23/12: câmeras de trilha (tecla E e a foto em andamento)
    local mc = modulos["cameras.lua"]
    if not mc then return end
    pcall(mc.passoTecla, ctxScripts())
    if mc.fotografando() then
        local c = ctxScripts()
        c.comedouro = modulos["comedouro.lua"] or nil
        mc.passoFoto(c)
    end
end, "câmeras (tecla E e foto)")
loopJogo(15, function()              -- 29/12: comedouro: os bichos atraídos não ficam gritando (a cada quadro)
    local mc = modulos["comedouro.lua"]
    if mc then mc.calar() end
    local mg = modulos["guiados.lua"]
    if mg then mg.quadro() end
    local mf = modulos["cameras.lua"]
    if mf then mf.quadro() end
end, "comedouro (silêncio)")
-- 09/12 23h21 (usuário: "o ponteiro do jogador no mapa do app virar pra posição certa mais rápido"): posição e
-- direção num arquivo pequeno a cada 0,2 s, só quando mudam (o state.json completo segue a cada 1 s). Mesmas
-- leituras do writeState (controle do jogador guardado pelo FindFirstOf; nada de lista nem GetClass).
local POS_FILE = DIR .. "pos.txt"
local posUlt = nil
loopJogo(200, function()
    pcall(function()
        if not MUNDO.ok then return end              -- menu principal: nada é lido (regra de 28/12)
        local pc = FindFirstOf("HS3PlayerController")
        if not valid(pc) or not valid(pc.Pawn) then return end
        local loc = pc.Pawn:K2_GetActorLocation()
        local yaw = pc:GetControlRotation().Yaw
        local t = string.format("%.0f %.0f %.0f %.1f", loc.X, loc.Y, loc.Z, yaw)
        if t == posUlt then return end
        posUlt = t
        local f = io.open(POS_FILE, "w")
        if f then f:write(t); f:close() end
    end)
end, "posição (pos.txt)")
loopJogo(100, function()             -- 02/12: relevo para a tocaia, em pedaços (só quando o app pediu)
    if not relevoAtivo then return end
    local m = modulo("relevo.lua")
    if not m then relevoAtivo = false; return end
    m.passo()
    if not m.ativo() then relevoAtivo = false end
end, "relevo")

-- registro muito grande: guarda só o fim
do
    local f = io.open(LOG_FILE, "rb")
    if f then
        local tam = f:seek("end")
        if tam > 300000 then
            f:seek("set", tam - 60000)
            local fim = f:read("*a"); f:close()
            local g = io.open(LOG_FILE, "wb"); if g then g:write((fim:gsub("^[^\n]*\n", ""))); g:close() end
        else f:close() end
    end
end

-- eventos de sessões antigas (o app já leu): recomeça o arquivo quando passar de 1 MB
do
    local f = io.open(EVENTS_FILE, "rb")
    if f then
        local tam = f:seek("end"); f:close()
        if tam > 1000000 then os.remove(EVENTS_FILE) end
    end
end

-- comandos que sobraram de uma sessão anterior (jogo fechado) não são executados
do
    local f = io.open(CMD_FILE, "r")
    if f then f:close(); os.remove(CMD_FILE); log("cmd.txt antigo descartado ao iniciar") end
    os.remove(CMD_FILE .. ".lendo")
end
log("HS3 Companion carregado. Pasta: " .. DIR)
