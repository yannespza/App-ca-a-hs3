-- 30/12 14h20 (dono: "Faca"): teste ao vivo da memoria da textura do chao. Le dev\console.txt (um comando por linha) e anota antes e depois.
local LG = assert(loadfile(HS3.dir .. "Scripts\\lugar.lua"))()
local K = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local pc = LG.jogador()
local s = io.open(HS3.dir .. "dev\\console_saida.txt", "ab")
local e = io.open(HS3.dir .. "dev\\console.txt", "rb")
for l in e:lines() do
    l = l:gsub("%s+$", "")
    local n = l:match("^(%S+)")
    if n and pc then
        local a, d = "?", "?"
        pcall(function() a = K:GetConsoleVariableStringValue(n):ToString() end)
        local okC, er = pcall(function() K:ExecuteConsoleCommand(pc, l, pc) end)
        pcall(function() d = K:GetConsoleVariableStringValue(n):ToString() end)
        s:write(os.date("%H:%M:%S ") .. l .. " | " .. a .. " -> " .. d .. " | " .. tostring(okC) .. " " .. tostring(er) .. "\n")
    end
end
e:close(); s:close()
