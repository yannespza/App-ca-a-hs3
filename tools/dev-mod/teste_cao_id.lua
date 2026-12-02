-- Teste: Server_SetCompanionCommandById(tag, {0}) com Callback (cão vem). Resultado no log do mod.
local comp = FindFirstOf("HS3PlayerStateComponent_Companion")
if not comp or not comp:IsValid() then return "sem comp" end
local okA, eA = pcall(function()
    comp:Server_SetCompanionCommandById({ TagName = FName("Companion.Commands.Callback") }, { 0 })
end)
return "ById: " .. (okA and "OK" or tostring(eA))
