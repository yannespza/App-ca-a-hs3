-- Um "jogo" de mentira para o painel dentro do jogo: carrega Scripts/painel_tela.lua de verdade e imita só o que ele
-- usa do UE4SS (objetos, laços, HUD). Uso: lua tools/jogo_falso_painel.lua <pasta do mod com / no fim> <segundos>
-- Anota em <pasta>falso.log o que o script fez. <pasta>falso_ctl.txt = "menu" (janela do jogo aberta) ou "abate".
local DIR, SEGUNDOS = arg[1], tonumber(arg[2]) or 10
SEM_PEDIDO = arg[3] == "erro" and "erro" or arg[3] == "nada" or nil      -- o jogo não aceita o tamanho pedido
local logf = assert(io.open(DIR .. "falso.log", "w"))
local function anota(...)
    local c = { ... }
    for i = 1, #c do c[i] = type(c[i]) == "number" and string.format("%.0f", c[i]) or tostring(c[i]) end
    logf:write(table.concat(c, "\t"), "\n"); logf:flush()
end
local function obj(t) t = t or {}; t.IsValid = function(eu) return not eu.morto end; return t end

local filhos = {}
local function imagem(nome)
    local slot = obj({ SetHorizontalAlignment = function(_, v) anota("slot", nome, "h", v) end,
                       SetVerticalAlignment = function(_, v) anota("slot", nome, "v", v) end,
                       SetPadding = function(_, p) anota("slot", nome, "margem", p.Left, p.Top) end })
    return obj({ Slot = slot,
        GetFName = function() return { ToString = function() return nome end } end,
        SetVisibility = function(_, v) anota("visivel", nome, v) end,
        SetBrushFromTexture = function(_, tex, casar) anota("foto", nome, tex.arquivo, tex.bytes, casar and "casada" or "livre") end,
        SetDesiredSizeOverride = function(eu, t)
            if SEM_PEDIDO == "erro" then error("funcao nao existe") end
            if SEM_PEDIDO then return end                  -- existe mas não faz nada: a imagem fica com 32
            eu.pedido = t; anota("tamanho", nome, t.X, t.Y)
        end,
        GetDesiredSize = function(eu) return eu.pedido or { X = 32, Y = 32 } end,
        SetRenderScale = function(_, t) anota("escala", nome, string.format("%.3f", t.X), string.format("%.3f", t.Y)) end })
end
local raiz = obj({ GetChildrenCount = function() return #filhos end, GetChildAt = function(_, k) return filhos[k + 1] end,
                   AddChildToOverlay = function(_, img) filhos[#filhos + 1] = img; return img.Slot end })
local hud = obj({ WidgetTree = obj({ RootWidget = raiz }) })
local pc = obj({ Pawn = obj(), bShowMouseCursor = false })
local estaticos = {
    ["/Script/UMG.Image"] = obj({ classe = true }),
    ["/Script/UMG.Default__WidgetLayoutLibrary"] = obj({ GetViewportScale = function() return 1 end }),
    ["/Script/Engine.Default__KismetRenderingLibrary"] = obj({ ImportFileAsTexture2D = function(_, _, arq)
        local f = io.open(arq, "rb"); if not f then anota("sem_arquivo", arq); return nil end
        local d = f:read("*a"); f:close()
        if d:sub(1, 2) ~= "\255\216" or d:sub(-2) ~= "\255\217" then anota("jpeg_ruim", arq, #d); return nil end
        return obj({ arquivo = arq:match("[^\\/]+$"), bytes = #d, Blueprint_GetSizeX = function() return 64 end, Blueprint_GetSizeY = function() return 48 end })
    end }),
    ["/Script/Engine.Default__KismetSystemLibrary"] = obj({ CollectGarbage = function() anota("limpeza") end }),
    ["/Script/UMG.Default__WidgetBlueprintLibrary"] = obj({
        SetInputMode_UIOnlyEx = function() anota("mouse", "solto") end,
        SetInputMode_GameOnly = function() anota("mouse", "preso") end,
        SetInputMode_GameAndUIEx = function() anota("mouse", "menu") end }),
}
function FindFirstOf(n) if n == "W_HS3DefaultHUDLayout_C" then return hud elseif n == "HS3PlayerController" then return pc end end
function FindAllOf() return {} end
function StaticFindObject(c) return estaticos[c] end
function StaticConstructObject(_, _, nome) return imagem(nome) end
function FName(s) return s end
local lacos, prox = {}, 0
function HS3_LOOP(ms, fn) prox = prox + 1; lacos[prox] = { ms = ms / 1000, fn = fn, em = 0 }; return prox end
function HS3_PARAR(h) lacos[h] = nil end

local M = dofile(DIR .. "Scripts/painel_tela.lua")
local ctx = { DIR = DIR, log = function(t) anota("LOG", t) end }
-- o script usa "cards\\..." (Windows): aqui a barra invertida vira a normal
local abre = io.open
io.open = function(c, m) return abre((c:gsub("\\", "/")), m) end
local apaga = os.remove
os.remove = function(c) return apaga((c:gsub("\\", "/"))) end

local t0, passo, agora = os.time(), 0, 0
local hudNovo = false
while os.time() - t0 < SEGUNDOS do
    os.execute("sleep 0.03")
    agora = agora + 0.03
    passo = passo + 1
    if passo % 3 == 0 then
        local f = abre(DIR .. "falso_ctl.txt", "r")
        local c = f and f:read("*a") or ""; if f then f:close() end
        local menu = c:find("menu") ~= nil
        if menu and not pc.menu then pc.bShowMouseCursor = true end
        if not menu and pc.menu then pc.bShowMouseCursor = false end
        pc.menu = menu
        _G.HS3_TELA_ABATE = c:find("abate") ~= nil or nil
        local novo = c:find("hud_novo") ~= nil                 -- o jogo refez o HUD (troca de reserva): as imagens de antes morrem
        if novo and not hudNovo then
            for _, f in ipairs(filhos) do f.morto = true end
            filhos = {}
            anota("hud_novo")
        end
        hudNovo = novo
        M.passo(ctx)
    end
    for h, l in pairs(lacos) do
        if agora - l.em >= l.ms then l.em = agora; l.fn() end
    end
end
anota("fim")
