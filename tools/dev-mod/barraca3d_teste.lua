-- Teste visual da barraca 3D: na tela de camuflagem colocada no chão (Esconderijos portáteis), troca a malha pela
-- barraca do acampamento, com metade do tamanho e pintada de verde. Muda só o objeto que está no mundo agora:
-- recolher a tela (E) ou recarregar o jogo desfaz. Resultado em dev\barraca3d_teste.txt.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\barraca3d_teste.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("barraca3d_teste " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function nome(o) local s = "?"; pcall(function() s = o:GetFullName() end); return s end

local LETRA = "a"          -- a, b ou c: qual das barracas do acampamento usar
local ESCALA = 0.5
local VERDE = { R = 0.10, G = 0.28, B = 0.08, A = 1.0 }

local caminho = "/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_" .. LETRA .. ".SM_CanvasWallTent_" .. LETRA
local tenda = nil
pcall(function() tenda = StaticFindObject(caminho) end)
if not ok(tenda) then pcall(function() tenda = LoadAsset(caminho) end) end
if not ok(tenda) then pcall(function() tenda = StaticFindObject(caminho) end) end
if not ok(tenda) then log("a malha da barraca não carregou"); return "sem malha" end
log("malha: " .. nome(tenda))

local telas = FindAllOf("B_DeployableBlind_C") or {}
if #telas == 0 then log("nenhuma tela de camuflagem no chão: coloque uma perto de você e rode de novo"); return "sem tela" end
local feitas = 0
for _, a in ipairs(telas) do
    local bm = nil
    pcall(function() bm = a.BlindMesh end)
    if ok(bm) then
        log("tela " .. nome(a))
        local okM, eM = pcall(function()
            local s = bm.RelativeScale3D
            bm:SetStaticMesh(tenda)
            bm:SetRelativeScale3D({ X = s.X * ESCALA, Y = s.Y * ESCALA, Z = s.Z * ESCALA })
        end)
        log("  malha trocada: " .. (okM and "OK" or tostring(eM)))
        -- pinta: cria uma cópia de cada material só para esta barraca e muda os parâmetros de cor que existirem
        local n = 0
        pcall(function() n = tenda.StaticMaterials:GetArrayNum() end)
        for i = 0, n - 1 do
            local okP, eP = pcall(function()
                local mid = bm:CreateDynamicMaterialInstance(i, nil, FName("None"))
                if not ok(mid) then error("sem cópia do material") end
                local nomes, ids, pintou = {}, {}, {}
                mid:GetAllVectorParameterInfo(nomes, ids)
                for _, inf in ipairs(nomes) do
                    local pn = inf:get().Name:ToString()
                    local low = pn:lower()
                    if low:find("color") or low:find("colour") or low:find("tint") or low:find("albedo") or low:find("base") or low:find("diffuse") then
                        mid:SetVectorParameterValue(FName(pn), VERDE)
                        pintou[#pintou + 1] = pn
                    end
                end
                log("  material " .. i .. ": " .. nome(mid) .. " | pintado: " .. (#pintou > 0 and table.concat(pintou, ", ") or "nenhum parâmetro de cor"))
            end)
            if not okP then log("  material " .. i .. ": " .. tostring(eP)) end
        end
        feitas = feitas + 1
    end
end
log("telas trocadas: " .. feitas)
return "ok " .. feitas
