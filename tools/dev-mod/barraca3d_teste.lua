-- Teste visual da barraca 3D: na tela de camuflagem colocada no chão (Esconderijos portáteis), troca a malha pela
-- barraca do acampamento, com metade do tamanho e lona verde. Muda só o objeto que está no mundo agora:
-- recolher a tela (E) ou recarregar o jogo desfaz. Resultado em dev\barraca3d_teste.txt.
-- A sonda (01/12) mostrou: a lona da barraca não tem parâmetro de cor; a cor vem da textura "BC" do material 0
-- (MI_CanvasWallTent_01, MM_Cloth). Então a lona verde é uma textura nossa (icones\barraca_lona_verde.png).
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\barraca3d_teste.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("barraca3d_teste " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function nome(o) local s = "?"; pcall(function() s = o:GetFullName() end); return s end

local LETRA = "a"          -- a, b ou c: qual das barracas do acampamento usar
local ESCALA = 0.5

local caminho = "/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_" .. LETRA .. ".SM_CanvasWallTent_" .. LETRA
local tenda = nil
pcall(function() tenda = StaticFindObject(caminho) end)
if not ok(tenda) then pcall(function() tenda = LoadAsset(caminho) end) end
if not ok(tenda) then pcall(function() tenda = StaticFindObject(caminho) end) end
if not ok(tenda) then log("a malha da barraca não carregou"); return "sem malha" end
log("malha: " .. nome(tenda))

local lona = nil
pcall(function()
    local pc = FindFirstOf("HS3PlayerController")
    local krl = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    lona = krl:ImportFileAsTexture2D(pc, DIR .. "icones\\barraca_lona_verde.png")
end)
log("lona verde: " .. (ok(lona) and nome(lona) or "não carregou"))

local CLS_SM = StaticFindObject("/Script/Engine.StaticMeshComponent")
local function malhasDo(ator)
    local l = {}
    pcall(function()
        local r = {}
        ator:K2_GetComponentsByClass(CLS_SM, r)
        for _, c in ipairs(r) do l[#l + 1] = c:get() end
    end)
    if #l == 0 then   -- plano B: procura pelos componentes do mundo cujo dono é este ator
        pcall(function()
            for _, c in ipairs(FindAllOf("StaticMeshComponent") or {}) do
                if c:GetOwner():GetFullName() == ator:GetFullName() then l[#l + 1] = c end
            end
        end)
    end
    return l
end

local telas = FindAllOf("B_DeployableBlind_C") or {}
if #telas == 0 then log("nenhuma tela de camuflagem no chão: coloque uma perto de você e rode de novo"); return "sem tela" end
local feitas = 0
for _, a in ipairs(telas) do
    log("tela " .. nome(a))
    local ms = malhasDo(a)
    log("  componentes de malha: " .. #ms)
    for _, bm in ipairs(ms) do
        local atual = "?"
        pcall(function() atual = nome(bm.StaticMesh) end)
        log("   - " .. nome(bm) .. " | " .. atual)
        if atual:find("CamouflageWall") then
            local okM, eM = pcall(function()
                local s = bm.RelativeScale3D
                bm:SetStaticMesh(tenda)
                bm:SetRelativeScale3D({ X = s.X * ESCALA, Y = s.Y * ESCALA, Z = s.Z * ESCALA })
            end)
            log("     malha trocada: " .. (okM and "OK" or tostring(eM)))
            if ok(lona) then
                local okP, eP = pcall(function()
                    local mid = bm:CreateDynamicMaterialInstance(0, nil, FName("None"))
                    if not ok(mid) then error("sem cópia do material") end
                    mid:SetTextureParameterValue(FName("BC"), lona)
                    mid:SetScalarParameterValue(FName("Detail Base Color Amount"), 0.05)
                end)
                log("     lona pintada: " .. (okP and "OK" or tostring(eP)))
            end
            feitas = feitas + 1
        end
    end
end
log("telas trocadas: " .. feitas)
return "ok " .. feitas
