-- Só leitura: copia pedaços do arquivo do jogo (modelo da F-150) para a pasta dev
local PAK = "D:\\SteamLibrary\\steamapps\\common\\HS3\\HS3\\Content\\Paks\\pakchunk0-Windows.ucas"
local L = {
    { "SM_FordF150Raptor_Body_uasset", 1592786944, 2543392 },
    { "SM_FordF150Raptor_Body_ubulk", 11515663680, 114016 },
    { "SM_FordF150Raptor_Tire_BL_uasset", 1584790720, 155696 },
    { "SM_FordF150Raptor_Tire_FL_uasset", 1584634624, 156096 },
    { "SKM_FordF150Raptor_uasset", 1592492992, 153520 },
    { "MI_Ford_F150_Body_uasset", 1584248608, 5856 },
    { "T_FordF150Raptor_Body_N_ubulk", 11457789952, 1369952 },
    { "T_FordF150Raptor_Body_ARM_ubulk", 11096031232, 841824 },
    { "T_FordF150Raptor_Body_BC_ubulk", 11357241616, 307792 },
    { "T_FordF150Raptor_Rim_BC_ubulk", 11090788352, 452384 },
    { "T_FordF150Raptor_Rim_N_ubulk", 11302600704, 1115424 },
    { "T_FordF150Raptor_Tire_BC_ubulk", 11349786624, 381328 },
    { "T_FordF150Raptor_Lights_BC_ubulk", 11418650416, 154736 },
    { "T_FordF150Raptor_Glass_BC_ubulk", 11117361840, 84000 },
    { "T_FordF150Raptor_Body_a_GrimeMask_ubulk", 11143217152, 2386416 },
}
local s = io.open(HS3.dir .. "dev\\f150_saida.txt", "w")
local f, e = io.open(PAK, "rb")
if not f then s:write("nao abriu " .. tostring(e)); s:close(); return "nao abriu" end
for _, t in ipairs(L) do
    local p, e2 = f:seek("set", t[2])
    local d = p == t[2] and f:read(t[3])
    local o = d and io.open(HS3.dir .. "dev\\f150_" .. t[1] .. ".bin", "wb")
    if o then o:write(d); o:close() end
    s:write(t[1], " ", tostring(p), " ", tostring(d and #d), " ", tostring(e2), "\n")
end
f:close(); s:write("fim"); s:close()
return "feito"
