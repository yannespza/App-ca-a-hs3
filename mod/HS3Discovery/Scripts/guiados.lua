-- Animais no lugar certo (30/12, dono: "3, 7, pensei na espreita também... forçar o animal a ficar na zona escolhida até eu chegar no ponto.
-- Depois o controle sai"; "se o bando não estiver na zona, o controle leva eles até lá"). Quem anda com os bichos é conduzir.lua.
--  * guiados.txt (o app escreve, guiados.py): "#versao <v> <reserva>" e, por TAB: id, x, y, z, roda e volta (m), segura (1 = até o app tirar
--    a ordem; 0 = chega, fica uns minutos e é solto), espécies (com vírgula) e números dos bichos certos ("-" = qualquer um da espécie);
--  * só com os bichos que o jogo já criou (a até uns 800 m de você). Susto solta na hora e só pega de novo 90 s depois;
--  * guiados_estado.txt (o app lê): id, situação (procura, vindo, na_zona, susto, visita), quantos, quantos chegaram, distância do mais longe.
local M = {}
local LG, CD = nil, nil
local SUSTO_S, VISITA_S, PROCURA_S, ACORDA_S, ACORDA_M = 90, 300, 5, 45, 850

local ordens, bandos = {}, {}       -- id -> ordem; id -> bando
local proximo, situacao, acordou = {}, {}, {}
local nivelVisto, versao, escrito, escritoEm = nil, nil, nil, 0

local function ler(DIR, nivel)
    local f = io.open(DIR .. "guiados.txt", "rb")
    if not f then return "", {} end
    local v, nv = (f:read("*l") or ""):match("^#versao%s+(%S+)%s+(%S+)")
    if nv ~= nivel then f:close(); return "", {} end
    if v == versao then f:close(); return v, ordens end
    local l = {}
    for linha in f:lines() do
        local id, x, y, z, roda, volta, segura, esps, ids = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t(%d+)\t(%d+)\t([01])\t([^\t]+)\t([%d,%-]+)")
        if id then
            local o = { id = id, dono = id, x = tonumber(x), y = tonumber(y), z = tonumber(z), roda = tonumber(roda) * 100, volta = tonumber(volta) * 100,
                segura = segura == "1", fica_s = 480, vem_s = 1500, especies = {} }
            o.anda = o.roda + 1900          -- aqui o trote vai até perto da zona (ir só andando é do comedouro)
            for e in esps:gmatch("[^,]+") do o.especies[#o.especies + 1] = e end
            for n in ids:gmatch("%d+") do o.ids = o.ids or {}; o.ids[n] = true end
            local a = ordens[id]            -- mesma ordem de antes: a altura já medida continua valendo
            if a and a.x == o.x and a.y == o.y then o.z, o.medido = a.z, a.medido end
            l[id] = o
        end
    end
    f:close()
    return v, l
end

local function serve(o, esp)
    for _, t in ipairs(o.especies) do if esp == t or esp:sub(1, #t + 1) == t .. "." then return true end end
    return false
end

local function anotar(ctx)
    local t = {}
    for id, o in pairs(ordens) do
        local h, n, ch, longe = bandos[id], 0, 0, 0
        if h then
            for _, p in ipairs(h.animais) do n = n + 1; if p.chegou then ch = ch + 1 end; longe = math.max(longe, p.d or 0) end
        end
        local s = h and (ch > 0 and "na_zona" or "vindo") or situacao[id] or "procura"
        t[#t + 1] = string.format("%s\t%s\t%d\t%d\t%.0f", id, s, n, ch, longe / 100)
    end
    table.sort(t)
    local txt = table.concat(t, "\n")
    if txt == escrito and os.time() - escritoEm < 10 then return end
    local f = io.open(ctx.DIR .. "guiados_estado.txt", "wb")
    if not f then return end
    f:write(string.format("#ts %d\n%s\n", os.time(), txt)); f:close()
    escrito, escritoEm = txt, os.time()
end

-- dorme ou come longe da zona: a chamada do jogo, sem som, faz levantar e largar o pasto (o empurrão não mexe em quem está deitado, e quem
-- come é puxado de volta: 30/12 13h20, só 1 de 5 veados chegou). Até 850 m, o alcance medido da chamada: com 400, em 02/01/2027 5 coiotes
-- dormindo a 517 m da zona foram escolhidos e nunca levantaram
local function acordar(id, o, h, ctx, pawn)
    if not ctx.comedouro or os.time() - (acordou[id] or 0) < ACORDA_S then return end
    local d = 0
    for _, p in ipairs(h.animais) do if p.deitado and not p.chegou then d = math.max(d, p.d or 0) end end
    if d == 0 or d > ACORDA_M * 100 then return end
    acordou[id] = os.time()
    local foi, e = ctx.comedouro.chamada(o, h.esp, d / 100 + 5, ctx, pawn)
    if e == "item" then acordou[id] = os.time() - ACORDA_S + 3 elseif foi then ctx.log("guiados " .. id .. ": acordou " .. h.esp) end
end

-- 1 vez por segundo (main.lua); ctx = { DIR, log, nivel, so_apagar, comedouro }
function M.sincronizar(ctx)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if not CD then CD = ctx.CD or assert(loadfile(ctx.DIR .. "Scripts\\conduzir.lua"))(); CD.usar(LG) end
    if ctx.nivel ~= nivelVisto then ordens, bandos, proximo, situacao, acordou, versao, nivelVisto = {}, {}, {}, {}, {}, nil, ctx.nivel end
    if ctx.so_apagar or _G.HS3_CAMFOTO then bandos = {}; return end
    versao, ordens = ler(ctx.DIR, ctx.nivel)
    local agora = os.time()
    for id, h in pairs(bandos) do
        local o = ordens[id]
        if not o or not serve(o, h.esp) then
            bandos[id] = nil
            if not o then proximo[id], situacao[id] = nil, nil end
            ctx.log("guiados " .. id .. ": solto")
        elseif h.fim then
            bandos[id] = nil
            proximo[id] = agora + (h.fim == "susto" and SUSTO_S or h.fim == "ficou" and VISITA_S or PROCURA_S)
            situacao[id] = h.fim == "susto" and "susto" or h.fim == "ficou" and "visita" or "procura"
            ctx.log("guiados " .. id .. ": solto (" .. h.fim .. (h.susto and " " .. tostring(h.susto) or "") .. ")" .. (h.saiu and "; antes saíram: " .. h.saiu or ""))
        end
    end
    if not next(ordens) then
        if escrito ~= "" then anotar(ctx) end
        return
    end
    local pc, pawn = LG.jogador()
    if not pc then return end
    for id, o in pairs(ordens) do
        if not bandos[id] and agora >= (proximo[id] or 0) then
            proximo[id] = agora + PROCURA_S
            if not o.medido then
                local z = LG.terreno(pawn, o.x, o.y, pawn:K2_GetActorLocation().Z + 40000, -120000)
                if z then o.z, o.medido = z, true end
            end
            local h = CD.escolher(o, function(esp) return serve(o, esp) end, {})
            if h then
                bandos[id], situacao[id] = h, nil
                ctx.log(string.format("guiados %s: bando de %d (%s) a %.0f m%s", id, #h.animais, h.esp, h.d / 100, h.animais[1].certo and ", com o bicho certo" or ""))
            elseif situacao[id] ~= "visita" then situacao[id] = "procura" end
            break                                               -- uma escolha por passada
        end
    end
    for id, h in pairs(bandos) do acordar(id, ordens[id], h, ctx, pawn) end
    anotar(ctx)
end

-- a cada quadro (main.lua)
local passoEm = 0
function M.quadro()
    if not next(bandos) then return end
    local anda = os.clock() - passoEm >= 0.2
    if anda then passoEm = os.clock() end
    for id, h in pairs(bandos) do
        if anda and not h.fim and ordens[id] then h.fim = CD.passo(h, ordens[id]) end
        if not h.fim then CD.quadro(h, true, ordens[id]) end
    end
end

return M
