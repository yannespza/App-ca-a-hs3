-- Diagnóstico: por que a tela não virou barraca com o mod (01/12 20:54). Só leitura, exceto se ACHAR a malha:
-- aí faz a troca como o barraca3d.lua faz. Resultado em dev\barraca3d_diag.txt.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\barraca3d_diag.txt"
local f0 = io.open(OUT, "w"); if f0 then f0:write("barraca3d_diag " .. os.date() .. "\n"); f0:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(tostring(s) .. "\n"); g:close() end end
local function ok(o) return o ~= nil and type(o) == "userdata" and o:IsValid() end
local function nome(o) local s = "?"; pcall(function() s = o:GetFullName() end); return s end
local TENDA = "/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_a.SM_CanvasWallTent_a"

local t1 = nil; pcall(function() t1 = StaticFindObject(TENDA) end)
log("1) StaticFindObject: " .. (ok(t1) and "achou" or "não"))
local t2, e2 = nil, nil
local okL = pcall(function() t2 = LoadAsset(TENDA) end)
log("2) LoadAsset: chamada " .. tostring(okL) .. " -> " .. (ok(t2) and nome(t2) or tostring(t2)))
local t3 = nil; pcall(function() t3 = StaticFindObject(TENDA) end)
log("3) StaticFindObject depois: " .. (ok(t3) and "achou" or "não"))
local t4 = nil
local ok4, e4 = pcall(function()
    local KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local sp = KSL:MakeSoftObjectPath(TENDA)
    local ref = KSL:Conv_SoftObjPathToSoftObjRef(sp)
    t4 = KSL:LoadAsset_Blocking(ref)
end)
log("4) LoadAsset_Blocking: " .. tostring(ok4) .. " " .. tostring(e4) .. " -> " .. (ok(t4) and nome(t4) or "nada"))

local CLS = StaticFindObject("/Script/Engine.StaticMeshComponent")
log("classe: " .. nome(CLS))
for _, a in ipairs(FindAllOf("B_DeployableBlind_C") or {}) do
    log("tela " .. nome(a))
    local l = {}
    local okC, eC = pcall(function()
        local r = a:K2_GetComponentsByClass(CLS)
        log("  tipo da volta: " .. type(r))
        if type(r) == "table" then
            for _, c in ipairs(r) do local okg, v = pcall(function() return c:get() end); l[#l + 1] = (okg and v) or c end
        else
            r:ForEach(function(_, c) l[#l + 1] = c:get() end)
        end
    end)
    log("  componentes: " .. #l .. " " .. (okC and "" or tostring(eC)))
    for _, c in ipairs(l) do
        local m = "?"; pcall(function() m = c.StaticMesh:GetFullName() end)
        log("   - " .. nome(c) .. " | " .. m)
    end
end
-- roda o barraca3d.lua novo uma vez (o mod em execução ainda tem o antigo na memória até reabrir o jogo)
local ch, eCh = loadfile(DIR .. "Scripts\\barraca3d.lua")
if ch then
    local okR, eR = pcall(function() ch().sincronizar({ DIR = DIR, log = log, nivel = "Texas_a" }) end)
    log("barraca3d novo: " .. (okR and "rodou" or tostring(eR)))
else log("barraca3d novo: " .. tostring(eCh)) end
local fz = io.open(DIR .. "barracas_fisicas.txt", "rb"); if fz then log(fz:read("*a")); fz:close() end
return "ok"
