import struct,io,sys,numpy as np
from PIL import Image
def dds(nome,n,cc):
    d=open('cru/'+nome,'rb').read(); bl=8 if cc==b'DXT1' else 16; tam=(n//4)**2*bl
    h=b'DDS '+struct.pack('<7I',124,0x1007,n,n,tam,0,1)+b'\0'*44+struct.pack('<2I4s5I',32,4,cc,0,0,0,0,0)+struct.pack('<5I',0x1000,0,0,0,0)
    return Image.open(io.BytesIO(h+d[:tam]))
for a,cc in(('Body_BC',b'DXT1'),('Body_ARM',b'DXT1'),('Rim_BC',b'DXT1'),('Tire_BC',b'DXT1'),('Lights_BC',b'DXT1'),('Body_N',b'ATI2'),('Rim_N',b'ATI2'),('Glass_BC',b'DXT5')):
    im=dds(f'T_FordF150Raptor_{a}.ubulk',2048,cc); print(a,im.mode); im.convert('RGBA' if cc==b'DXT5' else 'RGB').save(f'tx_{a}.png')
