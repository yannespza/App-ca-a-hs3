-- Sonda carro 1 (22/12, só leitura): materiais, texturas e cores da caminhonete e exporta as imagens de cor (BC) para
-- dev\carro\. Nada é mudado no carro. Entre um passo e outro só ficam guardados nomes (texto).
local ARQ = HS3.dir .. "dev\\sonda_carro1.txt"
local PASTA = HS3.dir .. "dev"
local f0 = io.open(ARQ, "w"); if f0 then f0:close() end
local function p(s) local f = io.open(ARQ, "a"); if f then f:write(tostring(s) .. "\n"); f:close() end end
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local function cl(o) if not ok(o) then return "-" end local s = "?"; pcall(function() local c = o:GetClass(); if ok(c) then s = c:GetFName():ToString() end end); return s end
local function nm(o) if not ok(o) then return "-" end local s = "?"; pcall(function() s = o:GetFName():ToString() end); return s end
local function cam(o) local s = nil; pcall(function() s = o:GetFullName():match("^%S+%s+(.+)$") end); return s end
local fila, visto = {}, {}
local function params(m, rec)
    for nivel = 1, 5 do
        if not ok(m) then return end
        p(rec .. "nivel " .. nivel .. ": " .. nm(m) .. " [" .. cl(m) .. "]")
        if not cl(m):find("Instance") then return end
        pcall(function()
            local t = m.TextureParameterValues
            for i = 1, math.min(#t, 40) do
                local e = t[i]; local n = "?"; pcall(function() n = e.ParameterInfo.Name:ToString() end)
                local tx = e.ParameterValue
                local w, h = "?", "?"; pcall(function() w, h = tx:Blueprint_GetSizeX(), tx:Blueprint_GetSizeY() end)
                p(rec .. "   T " .. n .. " = " .. nm(tx) .. " " .. tostring(w) .. "x" .. tostring(h))
                local c = ok(tx) and cl(tx) == "Texture2D" and cam(tx)
                if c and nm(tx):find("Ford") and (nm(tx):find("_BC") or nm(tx):find("Grime")) and not visto[c] then visto[c] = true; fila[#fila + 1] = c end
            end
        end)
        pcall(function()
            local t = m.ScalarParameterValues
            for i = 1, math.min(#t, 60) do p(rec .. "   S " .. t[i].ParameterInfo.Name:ToString() .. " = " .. string.format("%.3f", t[i].ParameterValue)) end
        end)
        pcall(function()
            local t = m.VectorParameterValues
            for i = 1, math.min(#t, 40) do local v = t[i].ParameterValue; p(rec .. "   V " .. t[i].ParameterInfo.Name:ToString() .. string.format(" = %.3f %.3f %.3f %.3f", v.R, v.G, v.B, v.A)) end
        end)
        local pai; pcall(function() pai = m.Parent end); m = pai
    end
end
local function comp(c, nome)
    if not ok(c) then return end
    local n = 0; pcall(function() n = c:GetNumMaterials() end)
    local malha = "-"; pcall(function() malha = nm(c.StaticMesh) end)
    if malha == "-" then pcall(function() malha = nm(c:GetSkeletalMeshAsset()) end) end
    p("COMP " .. nome .. " " .. nm(c) .. " [" .. cl(c) .. "] malha=" .. malha .. " materiais=" .. tostring(n))
    for i = 0, math.min(n, 24) - 1 do
        local m; pcall(function() m = c:GetMaterial(i) end)
        p("  slot " .. i .. ": " .. nm(m)); params(m, "    ")
    end
end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local achou = 0
for _, a in ipairs(FindAllOf("HS3WheeledVehiclePawn") or {}) do
    if ok(a) and not nm(a):find("Default__", 1, true) and not nm(a):find("GEN_VARIABLE", 1, true) then
        achou = achou + 1
        p("CARRO " .. nm(a) .. " [" .. cl(a) .. "]")
        pcall(function() local l = a:K2_GetActorLocation(); p(string.format("  pos %.0f %.0f %.0f", l.X, l.Y, l.Z)) end)
        pcall(function() p("  slot da lataria: " .. a.VehicleBodyMaterialSlotName:ToString() .. " sujeira: " .. a.VehicleBodyDirtMaterialInstanceParameterName:ToString() .. " dano: " .. a.VehicleBodyDamageMaterialInstanceParameterName:ToString()) end)
        local vistos = {}
        for _, k in ipairs({ "StaticMeshComponent", "SkeletalMeshComponent" }) do
            local L; local okL, e = pcall(function() L = a:K2_GetComponentsByClass(StaticFindObject("/Script/Engine." .. k)) end)
            if not okL then p("  componentes: " .. tostring(e)) end
            pcall(function()
                for i = 1, #L do
                    local c = L[i]; pcall(function() if type(c.get) == "function" then c = c:get() end end)
                    if ok(c) and not vistos[nm(c)] then vistos[nm(c)] = true; comp(c, k) end
                end
            end)
        end
        if not next(vistos) then pcall(function() comp(a.Mesh, "Mesh") end) end
    end
end
p("carros: " .. achou .. " texturas: " .. #fila)
for _, c in ipairs(fila) do p("  " .. c) end
if #fila == 0 then return achou .. " carros, sem texturas" end
for _, c in ipairs(fila) do pcall(function() local t = StaticFindObject(c); if ok(t) then t:SetForceMipLevelsToBeResident(60.0, 0) end end) end
local i, volta, h = 0, 0, nil
h = _G.HS3_LOOP(1000, function()
    volta = volta + 1
    if volta < 6 then return end
    i = i + 1
    local c = fila[i]
    if not c then _G.HS3_PARAR(h); p("fim"); return end
    local a, e = pcall(function()
        local pc2 = FindFirstOf("HS3PlayerController")
        local t = StaticFindObject(c); if not ok(t) then error("textura sumiu") end
        local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
        local W, H = t:Blueprint_GetSizeX(), t:Blueprint_GetSizeY()
        local rt = K:CreateRenderTarget2D(pc2, W, H, 2, { R = 0, G = 0, B = 0, A = 0 }, false, false)
        local canvas, sz, x = {}, {}, {}
        K:BeginDrawCanvasToRenderTarget(pc2, rt, canvas, sz, x)
        local cv = canvas.Canvas or canvas
        cv:K2_DrawTexture(t, { X = 0, Y = 0 }, { X = W, Y = H }, { X = 0, Y = 0 }, { X = 1, Y = 1 }, { R = 1, G = 1, B = 1, A = 1 }, 0, 0.0, { X = 0.5, Y = 0.5 })
        K:EndDrawCanvasToRenderTarget(pc2, x.Context or x)
        K:ExportRenderTarget(pc2, rt, PASTA, "carro_" .. nm(t) .. ".png")
    end)
    p("export " .. c:match("[^%.]+$") .. " " .. tostring(a) .. " " .. tostring(e or ""))
end)
return achou .. " carros, " .. #fila .. " texturas a exportar"
