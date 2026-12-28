import json
from indice import Toc
t=Toc('pakchunk0-Windows.utoc')               # o índice; o .ucas de 13 GB não precisa vir
B='../../../HS3/Plugins/GameFeatures/HS3Vehicles/Content/Vehicles/FordF150/'
nomes=['SM_FordF150Raptor_Body.uasset','SM_FordF150Raptor_Body.ubulk','SM_FordF150Raptor_Tire_BL.uasset','SM_FordF150Raptor_Tire_FL.uasset','SKM_FordF150Raptor.uasset','MI_Ford_F150_Body.uasset']+[f'T_FordF150Raptor_{x}.ubulk' for x in('Body_N','Body_ARM','Body_BC','Rim_BC','Rim_N','Tire_BC','Lights_BC','Glass_BC','Body_a_GrimeMask')]
L=[];tot=0
for n in nomes:
    u=t.files[B+n]; o,l=t.ol[u]; a=o//t.cbs; b=(o+l-1)//t.cbs; cb=t.cb[a:b+1]
    ini=cb[0][0]; fim=max(c[0]+((c[1]+15)&~15) for c in cb); ok=all(cb[i+1][0]>=cb[i][0] for i in range(len(cb)-1))
    L.append(dict(nome=n,ini=ini,tam=fim-ini,off=o%t.cbs,len=l,blocos=[(c[0]-ini,c[1],c[2],c[3]) for c in cb])); tot+=fim-ini; print(n,ini,fim-ini,len(cb),ok)
json.dump(L,open('trechos.json','w')); print('total MB',tot/1e6)
lua='-- Só leitura: copia pedaços do arquivo do jogo (modelo da F-150) para a pasta dev\nlocal PAK = "D:\\\\SteamLibrary\\\\steamapps\\\\common\\\\HS3\\\\HS3\\\\Content\\\\Paks\\\\pakchunk0-Windows.ucas"\nlocal L = {\n'+''.join(f'    {{ "{x["nome"].replace(".","_")}", {x["ini"]}, {x["tam"]} }},\n' for x in L)+'''}
local s = io.open(HS3.dir .. "dev\\\\f150_saida.txt", "w")
local f, e = io.open(PAK, "rb")
if not f then s:write("nao abriu " .. tostring(e)); s:close(); return "nao abriu" end
for _, t in ipairs(L) do
    local p, e2 = f:seek("set", t[2])
    local d = p == t[2] and f:read(t[3])
    local o = d and io.open(HS3.dir .. "dev\\\\f150_" .. t[1] .. ".bin", "wb")
    if o then o:write(d); o:close() end
    s:write(t[1], " ", tostring(p), " ", tostring(d and #d), " ", tostring(e2), "\\n")
end
f:close(); s:write("fim"); s:close()
return "feito"
'''
open('f150_ler.lua','w').write(lua); open('cmd.txt','w').write('script f150_ler.lua\n')
