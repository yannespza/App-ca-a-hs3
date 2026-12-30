local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local f = io.open(HS3.dir .. "dev\\chao2.txt", "ab")
f:write("== " .. os.date("%H:%M:%S") .. "\n")
for _, c in ipairs(FindAllOf("SceneCaptureComponent2D") or {}) do pcall(function()
    f:write(string.format("captura %s cada quadro %s ao mover %s ativo %s alvo %s\n", c:GetFullName(), tostring(c.bCaptureEveryFrame), tostring(c.bCaptureOnMovement), tostring(c:IsActive()), tostring(c.TextureTarget and c.TextureTarget:IsValid() and c.TextureTarget:GetFullName()))) end) end
for _, c in ipairs(FindAllOf("TextureRenderTarget2D") or {}) do pcall(function() f:write(string.format("alvo %s %dx%d\n", c:GetFullName(), c.SizeX, c.SizeY)) end) end
for _, v in ipairs(FindAllOf("RuntimeVirtualTexture") or {}) do pcall(function() f:write(string.format("%s: %s x %s ladrilhos de %s, tabela %s\n", v:GetFullName(), tostring(v:GetSize()), tostring(v:GetTileCount()), tostring(v:GetTileSize()), tostring(v:GetPageTableSize()))) end) end
local n, dono = 0, {}
for _, tipo in ipairs({ "StaticMeshComponent", "SkeletalMeshComponent", "DynamicMeshComponent" }) do for _, c in ipairs(FindAllOf(tipo) or {}) do pcall(function()
    if #c.RuntimeVirtualTextures > 0 then local o = c:GetOwner():GetClass():GetFName():ToString(); dono[o] = (dono[o] or 0) + 1 end end) end end
for k, v in pairs(dono) do f:write("escreve no chao: " .. k .. " = " .. v .. "\n") end
-- o que o mod criou aqui e o que cada peca faz com a textura do chao
for _, a in ipairs(FindAllOf("StaticMeshActor") or {}) do pcall(function()
    if a.Tags and #a.Tags > 0 then local t = a.Tags[1]:ToString(); local c = a.StaticMeshComponent; n = n + 1; f:write(string.format("ator %s marca %s rvt %d malha %s\n", a:GetFName():ToString(), t, #c.RuntimeVirtualTextures, c.StaticMesh:GetFName():ToString())) end end) end
f:close()
