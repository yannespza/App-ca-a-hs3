-- so leitura: configuracoes de textura do jogo e quem escreve na textura virtual do chao perto do cacador
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local f = io.open(HS3.dir .. "dev\\chao.txt", "ab")
f:write("== " .. os.date("%H:%M:%S") .. "\n")
local K = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
for _, n in ipairs({ "sg.TextureQuality", "sg.ViewDistanceQuality", "sg.ShadowQuality", "sg.GlobalIlluminationQuality", "sg.EffectsQuality", "sg.FoliageQuality", "sg.LandscapeQuality", "sg.ResolutionQuality", "r.Streaming.PoolSize", "r.Streaming.MipBias", "r.Streaming.LimitPoolSizeToVRAM", "r.Streaming.FullyLoadUsedTextures",
    "r.Streaming.Boost", "r.Streaming.UseFixedPoolSize", "r.VT.MaxUploadsPerFrame", "r.VT.MaxUploadsPerFrameInEditor", "r.VT.MaxUploadsPerFrame.Streaming", "r.VT.MaxContinuousUpdatesPerFrame", "r.VT.MaxAnisotropy", "r.VT.PoolSizeScale", "r.VT.RVT.PoolSizeScale", "r.VT.Residency.Notify", "r.VT.Residency.Show", "r.VT.Residency.UpperBound",
    "r.VT.Residency.LowerBound", "r.VT.Residency.LockedUpperBound", "r.VT.PoolAutoGrow", "r.VT.PageFreeThreshold", "r.VT.RVT.TileCountBias", "r.VT.RVT.HighQualityPerPixelHeight", "r.VT.RVT.DirectCompress", "r.VT.FeedbackFactor", "r.VirtualTexturedLightmaps", "r.VirtualTexture", "r.Nanite.Streaming.StreamingPoolSize", "r.ScreenPercentage", "r.MipMapLODBias", "t.MaxFPS", "r.VSync", "gc.TimeBetweenPurgingPendingKillObjects" }) do
    pcall(function() f:write(string.format("%s = %s (%.2f)\n", n, K:GetConsoleVariableStringValue(n):ToString(), K:GetConsoleVariableFloatValue(n))) end)
end
local _, pawn = LG.jogador()
local l = pawn:K2_GetActorLocation()
f:write(string.format("eu %.0f %.0f %.0f\n", l.X, l.Y, l.Z))
for _, v in ipairs(FindAllOf("RuntimeVirtualTexture") or {}) do pcall(function()
    f:write(string.format("RVT %s tiles %s tam %s borda %s mat %s adapt %s cont %s remove %s\n", v:GetFullName(), tostring(v.TileCount), tostring(v.TileSize), tostring(v.TileBorderSize), tostring(v.MaterialType), tostring(v.bAdaptive), tostring(v.bContinuousUpdate), tostring(v.RemoveLowMips))) end) end
local cont = {}
for _, tipo in ipairs({ "StaticMeshComponent", "InstancedStaticMeshComponent", "HierarchicalInstancedStaticMeshComponent", "SkeletalMeshComponent" }) do
    for _, c in ipairs(FindAllOf(tipo) or {}) do pcall(function()
        local n = #c.RuntimeVirtualTextures
        if n > 0 then
            local p = c:K2_GetComponentLocation()
            local d = LG.distancia(p, l.X, l.Y) / 100
            cont[tipo] = (cont[tipo] or 0) + 1
            if d < 150 and cont[tipo] < 40 then local m = "?"; pcall(function() m = c.StaticMesh:GetFName():ToString() end); f:write(string.format("  escreve no chao: %s a %.0f m, mobil %s\n", m, d, tostring(c.Mobility))) end
        end
    end) end
end
for k, v in pairs(cont) do f:write(k .. " com RVT: " .. v .. "\n") end
for _, n in ipairs({ "SceneCaptureComponent2D", "TextureRenderTarget2D", "Texture2D", "Texture2DDynamic" }) do f:write(n .. ": " .. #(FindAllOf(n) or {}) .. "\n") end
f:close()
