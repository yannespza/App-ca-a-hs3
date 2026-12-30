local f = io.open(HS3.dir .. "dev\\avt.txt", "ab")
f:write("== " .. os.date("%H:%M:%S") .. "\n")
local K = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
for _, n in ipairs({ "r.VT.PoolSizeScale", "r.VT.Residency.Show", "r.VT.Residency.Notify", "r.VT.AVT.AgeToFree", "r.VT.AVT.MaxPageResidency", "r.VT.AVT.MaxAllocPerFrame", "r.VT.AVT.MaxFreePerFrame", "r.VT.AVT.LevelIncrement", "r.VT.AVT.Enable", "r.VT.AVT.PageTableSize",
    "r.VT.MaxTilesProducedPerFrame", "r.VT.MaxReleasedPerFrame", "r.VT.MaxUploadMemory", "r.VT.PageUpdateFlushCount", "r.VT.CSCompress", "r.VT.RVT.MipColors", "r.VT.AsyncPageRequestTask", "r.VT.ParallelFeedbackTasks", "r.VT.MaxAdaptiveAllocations", "r.VT.Flush", "r.VT.RVT.StreamingMips",
    "r.VT.MaxUploadsPerFrameForStreamingVT", "r.VT.MaxRequestsPerFrame", "r.FidelityFX.FSR3.Enabled", "r.FidelityFX.FSR.Enabled", "r.VT.FeedbackFactor", "r.VT.SplitPhysicalPoolSize", "r.VT.EnableFeedback", "r.VT.VerboseSyncLoad" }) do
    pcall(function() local v = K:GetConsoleVariableStringValue(n):ToString(); if v ~= "" then f:write(n .. " = " .. v .. "\n") end end)
end
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
for _, v in ipairs(FindAllOf("RuntimeVirtualTextureVolume") or {}) do pcall(function()
    local c = v.VirtualTextureComponent; local t = c:GetRelativeTransform(); f:write(string.format("volume %s lugar %.0f %.0f %.0f escala %.0f %.0f %.0f rot %.2f\n", v:GetFName():ToString(), t.Translation.X, t.Translation.Y, t.Translation.Z, t.Scale3D.X, t.Scale3D.Y, t.Scale3D.Z, t.Rotation.Z)) end) end
f:close()
