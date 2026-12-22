-- Teste (22/12): estampa nossa na camiseta e na calça que o caçador está usando. Só material em memória.
local DIR = HS3.dir .. "dev\\"
local function ok(o) local a, v = pcall(function() return o ~= nil and o:IsValid() end); return a and v end
local pc = FindFirstOf("HS3PlayerController")
if not ok(pc) or not ok(pc.Pawn) then return "sem jogador" end
local K = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
local ARQ = { SK_Top = "roupa_camiseta.jpg", SK_FP_Sleeves = "roupa_camiseta.jpg", SK_Bottom = "roupa_calca.jpg" }
local feito = {}
local L = pc.Pawn:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.SkeletalMeshComponent"))
for i = 1, #L do
    local c = L[i]; pcall(function() if type(c.get) == "function" then c = c:get() end end)
    local n = ok(c) and c:GetFName():ToString()
    if n and ARQ[n] then
        local a, e = pcall(function()
            local t = K:ImportFileAsTexture2D(pc, DIR .. ARQ[n]); if not ok(t) then error("imagem") end
            local m = c:GetMaterial(0)
            if not m:GetFullName():find("^MaterialInstanceDynamic ") then m = c:CreateDynamicMaterialInstance(0, nil, FName("None")) end
            m:SetTextureParameterValue(FName("BC"), t)
        end)
        feito[#feito + 1] = n .. (a and " ok" or (" " .. tostring(e)))
    end
end
return table.concat(feito, ", ")
