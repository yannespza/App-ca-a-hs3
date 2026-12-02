local comp = FindFirstOf("HS3PlayerStateComponent_Companion")
local okA, eA = pcall(function() comp:Server_SetCompanionCommandById({ TagName = FName("Companion.Commands.Stay") }, { 0 }) end)
return "ById Stay: " .. (okA and "OK" or tostring(eA))
