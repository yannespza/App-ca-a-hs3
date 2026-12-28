-- Ficha do app dentro do jogo: no lugar do card "Animal avistado" aparece a ficha do Painel do Caçador.
-- Liga/desliga: card_jogo.txt ("1" liga). Só é instalado ao abrir o jogo com ele ligado.
--
-- Caminho da ficha (rápido, ~0,3 s):
--  1. o gancho do binóculo (main.lua) anota o animal em _G.HS3_CARDJ.pend (com os números do binóculo);
--  2. aqui, no laço do jogo, escrevemos cards\pedido.txt e escondemos na hora a área de avisos do jogo
--     (o card do jogo não chega a piscar);
--  3. o app desenha a ficha (Pillow, sem navegador) e escreve cards\pronto.txt = "<id>\t<arquivo.png>";
--  4. a ficha aparece no HUD do jogo, à direita, por TEMPO segundos. Se o app não responder em 1,5 s,
--     a área de avisos volta e o card do jogo aparece normal.
--
-- Segurança (testes de 29/11):
--  * a ficha fica no HUD (W_HS3DefaultHUDLayout_C), não dentro do card do jogo: o jogo cria um card novo
--    a cada marcação e some com ele sozinho.
--  * um gancho só (o do binóculo); todo objeto checado com IsValid antes de cada chamada;
--    nada de varrer todas as imagens do jogo; nada de tabela Lua como estrutura do jogo.
local M = {}
_G.HS3_CARDJ = _G.HS3_CARDJ or { pend = nil, instalado = false }
local C = _G.HS3_CARDJ
local VISIVEL_SEM_TOQUE, RECOLHIDO = 4, 1
local DIREITA, CENTRO = 3, 2          -- EHorizontalAlignment / EVerticalAlignment (0 = esticar)
local TEMPO = 10                      -- segundos que a ficha fica na tela (02/12: o usuário pediu 10)
local ESPERA = 2.5                    -- sem resposta do app nesse tempo: devolve o card do jogo
local LIMITE_ZONA = 12                -- segundos no máximo esperando o card do jogo sumir sozinho

local function ok(o) return o ~= nil and o:IsValid() end
local function existe(p) local f = io.open(p, "rb"); if f then f:close(); return true end; return false end
local function ler(p) local f = io.open(p, "rb"); if not f then return nil end; local v = f:read("*a"); f:close(); return v end

local function ligado(DIR) local v = ler(DIR .. "card_jogo.txt"); return v ~= nil and v:find("1") ~= nil end

-- área de avisos do jogo (onde nasce o card "Animal avistado"): some/volta pela opacidade
local function zonaVisivel(sim)
    local z = FindFirstOf("B_NotificationZoneSingle_C")
    if ok(z) then z:SetRenderOpacity(sim and 1.0 or 0.0) end
end

-- o card do jogo ainda está na área de avisos? (ele vive mais que a nossa ficha; se a área voltasse antes,
-- o card original aparecia por um instante no fim — relatado em 30/11)
local function zonaOcupada()
    local z = FindFirstOf("B_NotificationZoneSingle_C")
    if not ok(z) then return false end
    local n = 0
    pcall(function() n = z.SpawnedNotificationWidgets:GetArrayNum() end)
    return n > 0
end

-- a nossa imagem no HUD do jogo (criada uma vez)
local function imagemHud(nomeImg, alinhH)
    nomeImg = nomeImg or "HS3CardHud"
    local hud = FindFirstOf("W_HS3DefaultHUDLayout_C"); if not ok(hud) then return nil end
    local tree = hud.WidgetTree; if not ok(tree) then return nil end
    local raiz = tree.RootWidget; if not ok(raiz) then return nil end
    local n = raiz:GetChildrenCount()
    for k = 0, n - 1 do
        local c = raiz:GetChildAt(k)
        if ok(c) and c:GetFName():ToString():find(nomeImg, 1, true) then return c end
    end
    local img = StaticConstructObject(StaticFindObject("/Script/UMG.Image"), tree, FName(nomeImg))
    if not ok(img) then return nil end
    img:SetVisibility(RECOLHIDO)
    local slot = raiz:AddChildToOverlay(img)
    if ok(slot) then
        pcall(function() slot:SetHorizontalAlignment(alinhH or DIREITA) end)
        pcall(function() slot:SetVerticalAlignment(CENTRO) end)
    end
    return img
end

local function esconderFicha(nomeImg)
    local img = imagemHud(nomeImg); if ok(img) then img:SetVisibility(RECOLHIDO) end
end


local function pintar(arquivo, nomeImg, alinhH)
    local img = imagemHud(nomeImg, alinhH); if not ok(img) then return false end
    local pc = FindFirstOf("HS3PlayerController"); if not ok(pc) then return false end
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"); if not ok(krl) then return false end
    local tex = krl:ImportFileAsTexture2D(pc, arquivo); if not ok(tex) then return false end
    img:SetBrushFromTexture(tex, true)
    img:SetVisibility(VISIVEL_SEM_TOQUE)
    return true
end

-- seta viva (02/12): o ponteiro do rumo/vento é uma imagem à parte, posta sobre o anel do card de situação e girada
-- com a câmera a cada volta do laço (como o GPS do jogo). O app manda a posição do anel e o rumo da bússola.
local function esconderSeta()
    local img = imagemHud("HS3SitSeta"); if ok(img) then img:SetVisibility(RECOLHIDO) end
end
local function esconderAnel()
    local img = imagemHud("HS3SitAnel"); if ok(img) then img:SetVisibility(RECOLHIDO) end
end
local function esconderSit() esconderFicha("HS3SitHud"); esconderSeta(); esconderAnel() end

-- info = { w, h, cx, cy, lado, rumo } em pixels do card (o card fica à direita, no meio da altura)
local function porSeta(DIR, info)
    if not existe(DIR .. "cards\\seta.png") then return false end
    local img = imagemHud("HS3SitSeta"); if not ok(img) then return false end
    if not pintar(DIR .. "cards\\seta.png", "HS3SitSeta") then return false end
    local slot = img.Slot
    if ok(slot) then
        -- alinhado ao meio: no jogo a margem de cima desloca a imagem inteira (02/12: com 2*dy a seta ficou
        -- dy abaixo do anel, medido na foto)
        local dy = info.cy - info.h / 2
        pcall(function()
            slot:SetPadding({ Left = 0, Right = info.w - info.cx - info.lado / 2,
                              Top = dy > 0 and dy or 0, Bottom = dy < 0 and -dy or 0 })
        end)
    end
    pcall(function() img:SetRenderTransformPivot({ X = 0.5, Y = 0.5 }) end)
    return true
end

-- rumo da bússola (0 = norte) -> ângulo na tela (0 = para cima, cresce no sentido horário). Yaw do jogo:
-- 0 = leste (+X), 90 = sul (+Y); então bússola da câmera = yaw + 90
-- roda a cada 50 ms: nada de FindFirstOf aqui (varre o jogo todo); controle e imagem ficam guardados e são
-- conferidos com IsValid (widgets e atores podem ser guardados; só texturas não — ver descobertas)
local SETA = {}

-- anel do "segure E" (02/12): o card de pegada leva um anel com a letra E; enquanto você segura E, o mod lê o
-- tempo segurado (HS3PlayerControllerComponent_InteractionManager:GetCurrentHoldInteractionTime) e troca os quadros
-- cards\anel_00..12.png por cima do anel, como o círculo que enche no jogo. Uma imagem nova só quando o quadro muda.
local ANEL_QUADROS = 12
-- 02/12 (2ª versão): o tempo segurado vem do próprio aviso do jogo. GetCurrentHoldInteractionTime() ficou em 0 enquanto
-- o usuário segurava E; o aviso de interação do jogo (W_HS3InteractionPrompt) recebe o tempo em
-- OnCurrentHoldTimeUpdated(float), que é o que enche o círculo dele. O gancho só lê o número (nada é escrito no jogo).
local function ganchoSegura()
    if _G.HS3_SEGURA_GANCHO then return end
    if not (_G.HS3_NA_RESERVA and _G.HS3_NA_RESERVA()) then return end     -- 28/12: gancho só dentro da reserva
    local w = FindFirstOf("W_HS3InteractionPrompt_C")
    if not ok(w) then return end
    _G.HS3_SEGURA_GANCHO = true
    print("[HS3Companion] gancho do segure E: ligando\n")
    local okH, err = pcall(RegisterHook, "/HS3Core/UI/Interaction/W_HS3InteractionPrompt.W_HS3InteractionPrompt_C:OnCurrentHoldTimeUpdated",
        function(_, t)
            local v = 0
            pcall(function() v = t:get() end)
            _G.HS3_SEGURA = { t = tonumber(v) or 0, em = (C.voltas or 0) * 0.05 }
            if (_G.HS3_SEGURA_LOG or 0) < 6 and v and v > 0 then
                _G.HS3_SEGURA_LOG = (_G.HS3_SEGURA_LOG or 0) + 1
                print("[HS3Companion] segure E: " .. string.format("%.2f", v) .. " s\n")
            end
        end)
    print("[HS3Companion] gancho do segure E: " .. tostring(okH) .. (okH and "" or (" " .. tostring(err))) .. "\n")
end

function encherAnel(DIR, a)
    if not SETA.anelLog then SETA.anelLog = true; print("[HS3Companion] anel do E: ativo\n") end
    pcall(ganchoSegura)
    if not ok(SETA.im) then SETA.im = FindFirstOf("HS3PlayerControllerComponent_InteractionManager") end
    if not SETA.total then
        pcall(function() SETA.total = FindFirstOf("GA_HS3Interact_C").HoldTimeForHoldInteract end)
        if not SETA.total or SETA.total <= 0 then pcall(function() SETA.total = FindFirstOf("HS3GameplayAbility_Interact").HoldTimeForHoldInteract end) end
        if not SETA.total or SETA.total <= 0 then SETA.total = 0.5 end
    end
    local t = 0
    local sg = _G.HS3_SEGURA
    if sg and (C.voltas or 0) * 0.05 - sg.em <= 0.3 then
        t = sg.t                                   -- valor do aviso do jogo (atualizado enquanto segura)
    elseif ok(SETA.im) then
        pcall(function() t = SETA.im:GetCurrentHoldInteractionTime() or 0 end)
    end
    -- 3ª versão (02/12): o gancho do aviso não disparou e o tempo do gerenciador ficou em 0 nos testes do usuário.
    -- Agora o mod mede direto quanto tempo a tecla E está apertada (PlayerController:GetInputKeyTimeDown, só leitura).
    local tk = 0
    if not ok(SETA.pc) then SETA.pc = FindFirstOf("HS3PlayerController") end
    if ok(SETA.pc) then
        if not SETA.teclaE then SETA.teclaE = { KeyName = FName("E") } end
        local okT, errT = pcall(function() tk = SETA.pc:GetInputKeyTimeDown(SETA.teclaE) or 0 end)
        if not SETA.avisouTecla then
            SETA.avisouTecla = true
            print("[HS3Companion] leitura da tecla E: " .. (okT and "ok" or tostring(errT)) .. "\n")
        end
    end
    if tk > t then t = tk end
    -- registro curto para conferir (só as 6 primeiras vezes): quanto tempo segurou e o que cada leitura deu
    if tk > 0 then
        SETA.segurando = tk
    elseif SETA.segurando then
        if (_G.HS3_SEGURA_LOG2 or 0) < 6 then
            _G.HS3_SEGURA_LOG2 = (_G.HS3_SEGURA_LOG2 or 0) + 1
            print(string.format("[HS3Companion] E solto depois de %.2f s (total do jogo %.2f s; aviso %s)\n",
                SETA.segurando, SETA.total or 0, sg and string.format("%.2f", sg.t) or "nada"))
        end
        SETA.segurando = nil
    end
    local q = 0
    if t > 0 then q = math.min(ANEL_QUADROS, math.max(1, math.floor(t / SETA.total * ANEL_QUADROS + 0.5))) end
    if q == a.anel.q then return end
    a.anel.q = q
    local img = imagemHud("HS3SitAnel")
    if not ok(img) then return end
    if q == 0 then img:SetVisibility(RECOLHIDO); return end
    if not pintar(DIR .. string.format("cards\\anel_%02d.png", q), "HS3SitAnel") then return end
    if not a.anel.posto then
        a.anel.posto = true
        pcall(function()
            local dy = a.anel.cy - a.anel.h / 2
            img.Slot:SetPadding({ Left = 0, Right = a.anel.w - a.anel.cx - a.anel.lado / 2,
                                  Top = dy > 0 and dy or 0, Bottom = dy < 0 and -dy or 0 })
        end)
    end
end
local function girarSeta(a)
    if not ok(SETA.pc) then SETA.pc = FindFirstOf("HS3PlayerController") end
    if not ok(a.setaImg) then a.setaImg = imagemHud("HS3SitSeta") end
    if not ok(SETA.pc) or not ok(a.setaImg) then return end
    local yaw = SETA.pc:GetControlRotation().Yaw
    local ang = ((a.seta.rumo - (yaw + 90)) % 360 + 360) % 360
    if a.setaAng and math.abs(ang - a.setaAng) < 0.5 then return end
    a.setaAng = ang
    a.setaImg:SetRenderTransformAngle(ang)
end

local function num(v) return v == nil and "" or tostring(v) end

local function pedir(DIR, p)
    local d = p.dados or {}
    local pos = d.pos or {}
    local linha = table.concat({ num(p.id), num(d.especie), num(d.sexo), num(d.genetica), num(d.potencial),
        num(d.idade_dias), num(d.lendario), num(pos.x), num(pos.y), num(pos.z), tostring(C.voltas or 0) }, "\t")
    local f = io.open(DIR .. "cards\\pedido.tmp", "wb")
    if f then f:write(linha); f:close(); os.remove(DIR .. "cards\\pedido.txt"); os.rename(DIR .. "cards\\pedido.tmp", DIR .. "cards\\pedido.txt") end
end

function C.passo(DIR)
    local p = C.pend
    if not p then return end
    -- relógio do laço (50 ms por volta): os.clock() conta tempo de CPU e corre mais rápido que o relógio de verdade
    local agora = (C.voltas or 0) * 0.05
    p.t0 = p.t0 or agora
    if p.ligado == nil then
        p.ligado = ligado(DIR)
        if not p.ligado then
            zonaVisivel(true); esconderFicha(); C.pend = nil
            return
        end
    end
    if p.novo then
        p.novo = false
        pedir(DIR, p)
        zonaVisivel(false)                   -- o card do jogo nem aparece
    end
    -- a ficha pronta (ou atualizada: o app reescreve com o peso quando ele chega)
    local pronto = ler(DIR .. "cards\\pronto.txt")
    if pronto then
        local id, arq = pronto:match("^(%-?%d+)\t(.+)$")
        if id == tostring(p.id) and arq and arq ~= p.arquivo then
            local caminho = DIR .. "cards\\" .. arq
            if existe(caminho) and pintar(caminho) then
                p.arquivo = arq
                p.desde = p.desde or agora
            end
        end
    end
    if p.fim then
        -- nossa ficha já saiu; a área de avisos só volta quando o card do jogo terminar de sumir
        if not zonaOcupada() or agora - p.fim > LIMITE_ZONA then zonaVisivel(true); C.pend = nil end
        return
    end
    if p.desde then
        zonaVisivel(false)                   -- o jogo pode ter mostrado outro aviso por cima
        if agora - p.desde > TEMPO then
            esconderFicha(); p.fim = agora
        end
    elseif agora - p.t0 > ESPERA then
        zonaVisivel(true)                    -- o app não respondeu: card do jogo normal
        if agora - p.t0 > 4 then esconderFicha(); C.pend = nil end
    end
end

-- ===== Cards de situação (01/12): som dos animais e indício descoberto ==================================
-- Sem gancho: a cada volta do laço olhamos os avisos que o jogo pôs na área de avisos (lista de objetos, sem
-- structs). Aviso de som ou de indício: some na hora (só ele: SetRenderOpacity 0), lemos os textos que o próprio
-- jogo escreveu nele e pedimos o nosso card ao app (cards\sit_pedido.txt). Nada de guardar objeto do jogo no Lua
-- entre uma volta e outra: só o nome do aviso.
local SIT_CLASSES = { { "W_AnimalVocalizationNotification_C", "som" }, { "B_HS3TraceDiscoveryNotification_C", "zona" },
    { "B_AnimalTrackNotification_C", "rastro" } }
-- campos do card de rastro (o jogo deixa "{...}" nos que não usa, como a quantidade de sangue numa pegada)
local RASTRO = { "AnimalSex", "AnimalAge", "TrackAge", "Heading", "TrackAmount_Value", "TrackSize_Value", "Organ_Value" }
local S = { vistos = {}, fila = {}, atual = nil, seq = 0, ligado = false, lidoEm = -99, limpoEm = 0 }
C.sit = S
local TEMPO_SIT, ESPERA_SIT = 7, 2.5          -- 02/12: 10 -> 7 s

local function sitLigado(DIR) local v = ler(DIR .. "card_jogo.txt"); return v ~= nil and v:find("s") ~= nil end
-- card de abate (02/12): o app desenha quando um animal alvejado por você morre e avisa em cards\abate_pronto.txt
local function abateLigado(DIR) local v = ler(DIR .. "card_jogo.txt"); return v ~= nil and v:find("a") ~= nil end
-- tipos de card desligados no app (" -som -rastro -zona"): o aviso do jogo aparece normal (02/12)
local function tiposDesligados(DIR)
    local v, off = ler(DIR .. "card_jogo.txt") or "", {}
    for t in v:gmatch("%-(%a+)") do off[t] = true end
    return off
end
local TEMPO_ABATE = 8                           -- 02/12: 10 -> 8 s

local function textoDe(w, campo)
    local r = ""
    pcall(function() local o = w[campo]; if o and o:IsValid() then r = o:GetText():ToString() end end)
    return r or ""
end

-- 02/12: o aviso de rastro do jogo é quem cuida do "segure E para rastrear" (a pegada fica azul). Recolhido
-- (SetVisibility), ele parava de contar o E e o rastrear não ligava. Agora ele continua vivo e só fica
-- transparente pela cor (ColorAndOpacity alfa 0); os outros avisos seguem recolhidos como antes.
local function sumirAviso(w, cat)
    if cat == "rastro" then
        pcall(function() w:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 }) end)
    else
        if w:GetVisibility() ~= RECOLHIDO then w:SetVisibility(RECOLHIDO) end
    end
end
local function voltarAviso(w, cat)
    if cat == "rastro" then pcall(function() w:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 1.0 }) end) end
    w:SetVisibility(VISIVEL_SEM_TOQUE); w:SetRenderOpacity(1.0)
end
-- uma vez por sessão: os nomes dos campos e funções do aviso de rastro vão para o registro (só leitura), para
-- achar onde o jogo guarda o tempo do "segure E" e animar o anel do nosso card
local function listarAviso(w)     -- luacheck: ignore (guardado para diagnóstico)
    if _G.HS3_AVISO_LISTADO then return end
    _G.HS3_AVISO_LISTADO = true
    local nomes = {}
    pcall(function()
        w:GetClass():ForEachProperty(function(pr)
            local n = pr:GetFName():ToString()
            local v = nil
            pcall(function() v = w[n] end)
            nomes[#nomes + 1] = n .. ((type(v) == "number" or type(v) == "boolean") and ("=" .. tostring(v)) or "")
        end)
    end)
    local fns = {}
    pcall(function() w:GetClass():ForEachFunction(function(f) fns[#fns + 1] = f:GetFName():ToString() end) end)
    print("[HS3Companion] aviso de rastro, campos: " .. table.concat(nomes, ", ") .. "\n")
    print("[HS3Companion] aviso de rastro, funções: " .. table.concat(fns, ", ") .. "\n")
end

local function categoria(nome)
    for _, par in ipairs(SIT_CLASSES) do
        if nome:find(par[1], 1, true) == 1 then return par[2] end
    end
end

-- 07/12: o bicho do último chamado (main.lua guarda o nome do ator no gancho do aviso de chamado): sexo e id
local function sexoDoChamado()
    local ch = _G.HS3_CHAMADO
    if not ch or not ch.ator or os.clock() - ch.t > 4 then return "" end
    local partes = {}
    pcall(function()
        local a = StaticFindObject(ch.ator:match("%s(.+)$") or ch.ator)
        if not ok(a) then return end
        local alvo = ch.ator
        -- se o que veio é o VocalizationActor (o som do chamado), o bicho está em .Animal (07/12 10h45)
        pcall(function() local an = a.Animal; if an and an:IsValid() then a = an; alvo = an:GetFullName() end end)
        pcall(function() partes[#partes + 1] = "CreatureId=" .. string.format("%d", a.EcoSimCreatureId) end)
        -- teste no jogo (07/12): a.CosmeticsComponent... devolve um objeto vazio (TrivialObject), não o número; o sexo
        -- vem do AnimalCosmeticsComponent cujo dono é o ator (como na sonda sexo 2)
        local sexo = nil
        for _, c in ipairs(FindAllOf("AnimalCosmeticsComponent") or {}) do
            if type(sexo) ~= "number" then
                pcall(function() if c:GetOwner():GetFullName() == alvo then sexo = c.ReplicatedCosmeticInfo.Sex end end)
            end
        end
        if type(sexo) == "number" then partes[#partes + 1] = "Sexo=" .. string.format("%d", sexo) end
    end)
    return table.concat(partes, ";")
end

local function sitVarrer(agora)
    -- FindFirstOf varre todos os objetos do jogo: 20 vezes por segundo pesaria. A área de avisos vive o jogo
    -- inteiro no HUD; procuramos de novo a cada 3 s (ou se ela deixar de valer, ao trocar de reserva).
    -- (02/12: sem a área — menu, tela inicial — procurava a cada volta, 20 vezes por segundo: engasgava o ESC)
    local z = S.zona
    if (not ok(z) and agora - (S.zonaEm or -99) > 3) or (ok(z) and agora - (S.zonaEm or -99) > 3) then
        z = FindFirstOf("B_NotificationZoneSingle_C"); S.zona = z; S.zonaEm = agora
    end
    if not ok(z) then return end
    local n = 0
    pcall(function() n = z.SpawnedNotificationWidgets:GetArrayNum() end)
    if n == 0 then return end
    z.SpawnedNotificationWidgets:ForEach(function(_, e)
        local w = e:get()
        if not ok(w) then return end
        local nome = w:GetFName():ToString()
        local cat = categoria(nome)
        if not cat or (S.off and S.off[cat]) then return end
        local reg = S.vistos[nome]
        if reg and reg.estado == "devolver" then           -- o app não respondeu: o aviso do jogo volta
            voltarAviso(w, cat); reg.estado = "feito"; reg.oculto = false; return
        end
        -- o jogo anima o aviso (mexe na opacidade) e ele voltava por trás do nosso card (01/12): recolhido
        -- (some e não ocupa lugar), reaplicado enquanto o aviso existir
        if reg and reg.oculto then sumirAviso(w, cat) end
        if reg and reg.estado == "feito" then return end
        if not reg then
            reg = { estado = "lendo", t0 = agora, oculto = true }
            S.vistos[nome] = reg
            sumirAviso(w, cat)
            -- (listarAviso serviu para achar o segure E em 02/12; desligado: não precisa varrer os campos toda sessão)
        end
        local tipo, esp, dist, extra = nil, nil, "", ""
        if cat == "som" then
            tipo, esp, dist = textoDe(w, "CallTypeText"), textoDe(w, "ActualAnimalType"), textoDe(w, "ActualDistance")
            extra = sexoDoChamado()
        elseif cat == "zona" then
            tipo, esp = textoDe(w, "TraceType"), textoDe(w, "AnimalType")
        else
            tipo, esp = textoDe(w, "TrackType"), textoDe(w, "AnimalType")
            if esp == "" then esp = "?" end            -- o jogo pode esconder a espécie de um rastro velho
            local partes = {}
            for _, c in ipairs(RASTRO) do
                local v = textoDe(w, c)
                if v ~= "" and not v:find("{", 1, true) then partes[#partes + 1] = c .. "=" .. v end
            end
            local cid = nil
            pcall(function() cid = w.CreatureId end)
            if type(cid) == "number" then partes[#partes + 1] = "CreatureId=" .. string.format("%d", cid) end
            extra = table.concat(partes, ";")
        end
        if tipo ~= "" and esp ~= "" then
            reg.estado = "feito"
            local chave = tipo .. "|" .. esp .. "|" .. extra:gsub("TrackAge=[^;]*", "")
            local a = S.atual
            if a and a.chave == chave then return end                  -- o mesmo aviso repetido: um card basta
            -- vale sempre o último (02/12, pedido do usuário): o aviso novo toma o lugar do que estiver na fila
            S.fila = { { cat = cat, tipo = tipo, esp = esp, dist = dist, extra = extra, chave = chave, nome = nome } }
        elseif agora - reg.t0 > 1 then
            reg.estado = "feito"; reg.oculto = false; voltarAviso(w, cat)   -- sem texto: deixa o do jogo
        end
    end)
end

local function sitPedir(DIR, a)
    local limpo = function(v) return (tostring(v or ""):gsub("[\t\r\n]", " ")) end
    local linha = table.concat({ tostring(a.seq), a.cat, limpo(a.tipo), limpo(a.esp), limpo(a.dist), limpo(a.extra) }, "\t")
    local f = io.open(DIR .. "cards\\sit_pedido.tmp", "wb")
    if f then
        f:write(linha); f:close()
        os.remove(DIR .. "cards\\sit_pedido.txt"); os.rename(DIR .. "cards\\sit_pedido.tmp", DIR .. "cards\\sit_pedido.txt")
    end
end

local function sitPasso(DIR, agora)
    if agora - S.lidoEm > 5 then S.lidoEm = agora; S.ligado = sitLigado(DIR); S.abateOn = abateLigado(DIR); S.off = tiposDesligados(DIR) end
    if not S.ligado and not S.abateOn and not S.atual then return end
    -- card de abate pronto? entra na frente da fila. A 1ª leitura só anota o que já estava lá (para não mostrar
    -- um antigo); sem arquivo na 1ª leitura, anota "" — antes ficava nil e o 1º abate da sessão sumia (02/12)
    if S.abateOn and agora - (S.abateLido or -99) > 0.5 then
        S.abateLido = agora
        local sq, arq = (ler(DIR .. "cards\\abate_pronto.txt") or ""):match("^(%d+)\t(.+)$")
        if S.abateSeq == nil then
            S.abateSeq = sq or ""
        elseif sq and sq ~= S.abateSeq then
            S.fila = { { abate = true, arq = arq, nome = "abate" .. sq } }   -- o último vale (troca na hora, abaixo)
            S.abateSeq = sq
        end
    end
    -- tela de abate do jogo aberta (popup de recolher, main.lua liga HS3_TELA_ABATE): nenhum card por cima do
    -- painel do jogo. A fila espera; volta quando você sai do lugar (o personagem não anda com a tela aberta)
    if _G.HS3_TELA_ABATE then
        -- a tela de abate (bala em 3D) é pesada: aqui nada de FindFirstOf (varre o jogo todo) a cada volta.
        -- Controle guardado e posição conferida 2 vezes por segundo (02/12: estava 20 vezes por segundo)
        if S.tela and agora - (S.tela.lidoEm or -99) < 0.5 then return end
        local p = nil
        if not ok(SETA.pc) then SETA.pc = FindFirstOf("HS3PlayerController") end
        pcall(function() local l = SETA.pc.Pawn:K2_GetActorLocation(); p = { x = l.X, y = l.Y } end)
        if not S.tela then
            S.tela = { t0 = agora, p = p }
            esconderSit()
            if S.atual then
                if S.atual.abate then S.atual.desde = nil; table.insert(S.fila, 1, S.atual) end
                S.atual = nil
            end
        end
        S.tela.lidoEm = agora
        if p and not S.tela.p then S.tela.p = p end
        local andou = p and S.tela.p and math.sqrt((p.x - S.tela.p.x) ^ 2 + (p.y - S.tela.p.y) ^ 2) > 150
        if andou or agora - S.tela.t0 > 300 then
            _G.HS3_TELA_ABATE = nil; S.tela = nil
        else
            if S.ligado then sitVarrer(agora) end
            return
        end
    end
    if agora - S.limpoEm > 60 then        -- esquece os avisos antigos
        S.limpoEm = agora
        for k, v in pairs(S.vistos) do if agora - v.t0 > 60 then S.vistos[k] = nil end end
    end
    if S.ligado then sitVarrer(agora) end
    -- O que chegou por último entra na hora (02/12): ficha do animal marcado, som, pegada, zona ou abate.
    -- Ficha nova (você marcou um animal): tira o card de situação e esquece a fila.
    if C.pend and C.pend ~= S.fichaVista then
        S.fichaVista = C.pend
        if S.atual then esconderSit(); S.atual = nil end
        S.fila = {}
    end
    if #S.fila > 0 then
        local p = C.pend
        if p and not p.fim then esconderFicha(); p.fim = agora end   -- aviso depois da ficha: a ficha sai
        if S.atual then
            -- troca sem piscar: a imagem atual fica até a nova ficar pronta (ou some se a nova falhar)
            esconderSeta(); esconderAnel(); S.atual = nil; S.trocando = true
        end
    end
    local a = S.atual
    if a then
        if a.abate then
            if not a.desde then
                if existe(DIR .. "cards\\" .. a.arq) and pintar(DIR .. "cards\\" .. a.arq, "HS3SitHud") then
                    a.desde = agora; S.trocando = nil
                else
                    if S.trocando then esconderSit(); S.trocando = nil end
                    S.atual = nil
                end
            elseif agora - a.desde > TEMPO_ABATE then
                esconderSit(); S.atual = nil
            end
            return
        end
        if not a.pedido then sitPedir(DIR, a); a.pedido = true; a.t0 = agora end
        if not a.desde then
            local pr = ler(DIR .. "cards\\sit_pronto.txt")
            local sq, arq, resto = (pr or ""):match("^(%d+)\t([^\t]+)\t?(.*)$")
            if sq == tostring(a.seq) and existe(DIR .. "cards\\" .. arq) and pintar(DIR .. "cards\\" .. arq, "HS3SitHud") then
                a.desde = agora; S.trocando = nil
                local w, h, cx, cy, lado, rumo = (resto or ""):match("^(%d+)\t(%d+)\t(%d+)\t(%d+)\t(%d+)\t([%w%.%-]+)")
                esconderSeta(); esconderAnel()
                if w and tonumber(rumo) then
                    local info = { w = tonumber(w), h = tonumber(h), cx = tonumber(cx), cy = tonumber(cy),
                                   lado = tonumber(lado), rumo = tonumber(rumo) }
                    if pcall(porSeta, DIR, info) then a.seta = info; girarSeta(a) end
                end
                local ex, ey = (resto or ""):match("E=(%d+),(%d+)")
                if w and ex then
                    a.anel = { w = tonumber(w), h = tonumber(h), cx = tonumber(ex), cy = tonumber(ey), lado = tonumber(lado), q = -1 }
                end
            elseif agora - a.t0 > ESPERA_SIT then
                S.vistos[a.nome] = { estado = "devolver", t0 = agora }; S.atual = nil
                if S.trocando then esconderSit(); S.trocando = nil end
            end
        elseif agora - a.desde > TEMPO_SIT then
            esconderSit(); S.atual = nil
        else
            if a.seta then pcall(girarSeta, a) end
            if a.anel then pcall(encherAnel, DIR, a) end
        end
        return
    end
    if C.pend and not C.pend.fim then return end
    local prox = table.remove(S.fila, 1)
    if prox then S.seq = S.seq + 1; prox.seq = S.seq; S.atual = prox end
end

-- 20/12 (usuário: "colocar os cards da história dentro do jogo como faz com a ficha. Sempre que finalizar uma missão,
-- aparece o card do app na tela do jogo. Centralizada na tela mesmo. Uns 15 s"): o app desenha o card da missão
-- (bridge/historia_png.py) e avisa em cards\historia_pronto.txt = "<seq>\t<arq1>\t<seg1>\t<arq2>\t<seg2>...": os cards
-- vêm um atrás do outro (a tela "Missão cumprida" e depois a missão nova). Imagem própria (HS3HistHud), no MEIO da
-- tela, sem mexer nas fichas da direita. Espera a tela de abate do jogo fechar.
-- 21/12 19h27 (usuário: "Faça a voz do Earl vir junto com o card"): quando o card ENTRA na tela, o mod avisa em
-- cards\historia_na_tela.txt = "<seq>\t<nº do card>\n" e o app começa a voz nessa hora. O app responde em
-- cards\historia_tempo.txt = "<seq>\t<nº>\t<segundos>\n": até quando o card fica (o fim da voz).
local HIST = { seq = nil, lidoEm = -99, fila = {} }
local function histAvisa(DIR, txt)
    pcall(function()
        local f = io.open(DIR .. "cards\\historia_na_tela.txt", "wb")
        if f then f:write(txt .. "\n"); f:close() end
    end)
end
local MEIO = 2                        -- EHorizontalAlignment centro
local function histPasso(DIR, agora)
    if agora - HIST.lidoEm >= 0.5 then
        HIST.lidoEm = agora
        local linha = ler(DIR .. "cards\\historia_pronto.txt") or ""
        local sq, resto = linha:match("^(%d+)\t(.*)$")
        if HIST.seq == nil then
            HIST.seq = sq or ""               -- o que já estava lá ao abrir o jogo não aparece
        elseif sq and sq ~= HIST.seq then
            HIST.seq = sq
            HIST.fila = {}
            local campos = {}
            for c in (resto .. "\t"):gmatch("([^\t]*)\t") do campos[#campos + 1] = c end
            for i = 1, #campos - 1, 2 do
                if campos[i] ~= "" then
                    HIST.fila[#HIST.fila + 1] = { arq = campos[i], seg = tonumber(campos[i + 1]) or 15, n = (i - 1) // 2 }
                end
            end
            if HIST.atual then esconderFicha("HS3HistHud"); HIST.atual = nil end
        end
    end
    if HIST.atual and agora - (HIST.atual.tempoEm or -99) >= 0.5 then
        HIST.atual.tempoEm = agora
        local sq, n, seg = (ler(DIR .. "cards\\historia_tempo.txt") or ""):match("^(%d+)\t(%d+)\t(%d+)\n")
        if sq == HIST.seq and tonumber(n) == HIST.atual.n then HIST.atual.seg = math.min(tonumber(seg), 120) end
    end
    -- os.time(): segundos de verdade (as voltas do laço atrasam quando o jogo está pesado, e o card passava da hora)
    if HIST.atual and os.time() - HIST.atual.desde > HIST.atual.seg then
        esconderFicha("HS3HistHud"); HIST.atual = nil
    end
    if not HIST.atual and #HIST.fila > 0 and not _G.HS3_TELA_ABATE then
        local f = table.remove(HIST.fila, 1)
        if existe(DIR .. "cards\\" .. f.arq) and pintar(DIR .. "cards\\" .. f.arq, "HS3HistHud", MEIO) then
            HIST.atual = { desde = os.time(), seg = f.seg, n = f.n }
            histAvisa(DIR, tostring(HIST.seq) .. "\t" .. f.n)
        end
    end
end

function M.instalar(ctx)
    if C.instalado then return true end
    -- roda na linha do jogo (ver loopJogo no main.lua): nada de linha paralela mexendo no Lua
    local function passo()
        C.voltas = (C.voltas or 0) + 1
        local okS, eS = pcall(sitPasso, ctx.DIR, C.voltas * 0.05)
        if not okS then
            S.atual = nil
            if ctx.log and not S.erroLogado then S.erroLogado = true; ctx.log("card de situação: " .. tostring(eS)) end
        end
        local okH, eH = pcall(histPasso, ctx.DIR, C.voltas * 0.05)
        if not okH then
            HIST.atual = nil; HIST.fila = {}
            if ctx.log and not HIST.erroLogado then HIST.erroLogado = true; ctx.log("card da história: " .. tostring(eH)) end
        end
        if not C.pend then return end
        local okP, e = pcall(C.passo, ctx.DIR)
        if not okP then
            C.pend = nil
            pcall(zonaVisivel, true)
            if ctx.log then ctx.log("card no jogo: " .. tostring(e)) end
        end
    end
    if _G.HS3_LOOP then _G.HS3_LOOP(50, passo)
    else LoopAsync(50, function() if C.pend then ExecuteInGameThread(passo) end; return false end) end
    C.instalado = true
    histAvisa(ctx.DIR, "0\t0")          -- diz ao app que este mod avisa quando o card aparece
    if ctx.log then ctx.log("card do app no jogo: pronto") end
    return true
end

return M
