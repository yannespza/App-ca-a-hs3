-- Sonda (só leitura): nome do jogador no jogo. Saída: dev\sonda_nome.txt
local out = {}
local function p(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end out[#out + 1] = table.concat(t, " ") end
local pc = FindFirstOf("HS3PlayerController")
pcall(function() p("GetPlayerName:", pc.PlayerState:GetPlayerName():ToString()) end)
pcall(function() p("PlayerNamePrivate:", pc.PlayerState.PlayerNamePrivate:ToString()) end)
pcall(function() p("classe PlayerState:", pc.PlayerState:GetClass():GetFName():ToString()) end)
local f = io.open(HS3.dir .. "dev\\sonda_nome.txt", "w")
if f then f:write(table.concat(out, "\n")); f:close() end
return #out .. " linhas"
