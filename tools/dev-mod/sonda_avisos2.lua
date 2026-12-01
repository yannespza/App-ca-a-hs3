-- Sonda 2: lê os TEXTOS dos cards de som e de indício (TextBlock:GetText) e o nome do asset da espécie.
local DIR = "ue4ss\\Mods\\HS3Discovery\\"
pcall(function() local d = debug.getinfo(1, "S").source:match("^@(.*\\)dev\\"); if d then DIR = d end end)
local OUT = DIR .. "dev\\sonda_avisos2.txt"
local f = io.open(OUT, "w"); if f then f:write("sonda_avisos2 " .. os.date() .. "\n"); f:close() end
local function log(s) local g = io.open(OUT, "a"); if g then g:write(s .. "\n"); g:close() end end
local CAMPOS = {
  W_AnimalVocalizationNotification_C = { "TypeText", "DistanceText", "CallTypeText" },
  B_HS3TraceDiscoveryNotification_C = { "TraceTypeHead", "TraceType", "TraceDiscoveryHeader", "AnimalTypeHead", "AnimalType" },
  B_AnimalTrackNotification_C = { "TrackType", "TrackAnimal", "AnimalType", "AnimalSex", "AnimalAge", "TrackAge", "Heading", "TrackAmount_Value", "TrackSize_Value" },
}
local vistos, fim = {}, os.time() + 240
local function txt(w, campo)
  local r = "?"
  pcall(function() local o = w[campo]; if o and o:IsValid() then r = o:GetText():ToString() end end)
  return r
end
local function passo()
  if os.time() > fim then return end
  local z = FindFirstOf("B_NotificationZoneSingle_C")
  if not (z and z:IsValid()) then return end
  local n = 0; pcall(function() n = z.SpawnedNotificationWidgets:GetArrayNum() end)
  if n == 0 then return end
  pcall(function()
    z.SpawnedNotificationWidgets:ForEach(function(_, e)
      local w = e:get()
      if not (w and w:IsValid()) then return end
      local nome = w:GetFName():ToString()
      local cls = w:GetClass():GetFName():ToString()
      local campos = CAMPOS[cls]
      if not campos then return end
      -- o jogo preenche os textos logo depois de criar: espera 2 leituras iguais
      local partes = {}
      for _, c in ipairs(campos) do partes[#partes + 1] = c .. "=" .. txt(w, c) end
      local linha = table.concat(partes, " | ")
      if vistos[nome] == linha then return end
      vistos[nome] = linha
      local extra = ""
      pcall(function() local a = w.ActualAnimalType; if a and a:IsValid() then extra = " tipo=" .. a:GetFullName() end end)
      pcall(function() local a = w.ActualDistance; if a then extra = extra .. " dist=" .. tostring(a) end end)
      log(os.date("%H:%M:%S") .. " " .. cls .. " " .. nome .. " :: " .. linha .. extra)
    end)
  end)
end
if LoopInGameThreadWithDelay then LoopInGameThreadWithDelay(150, function() pcall(passo) end)
else LoopAsync(150, function() ExecuteInGameThread(function() pcall(passo) end); return os.time() > fim end) end
return "sonda 2 ligada por 4 min"
