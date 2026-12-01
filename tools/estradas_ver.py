import sys,json
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
png,gj,out,box=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4] if len(sys.argv)>4 else None
g=json.load(open(gj)); im=Image.open(png).convert('RGB'); N=im.size[0]; W=1224200 if 'Colorado' in png else 1224000
S=2048 if not box else None
if box:
    x0,y0,s=map(int,box.split(',')); im=im.crop((x0,y0,x0+s,y0+s)); sc=1400/s; im=im.resize((1400,1400)); off=(x0,y0)
else:
    sc=S/N; im=im.resize((S,S)); off=(0,0)
im=Image.eval(im, lambda v:int(v*0.55))
d=ImageDraw.Draw(im)
def P(p): return (((p[0]+W/2)/W*N-off[0])*sc, ((p[1]+W/2)/W*N-off[1])*sc)
for a,b,w,pts in g['arestas']:
    line=[g['nos'][a]]+pts+[g['nos'][b]]
    d.line([P(p) for p in line], fill=(80,255,80), width=2)
for p in g['nos']:
    x,y=P(p); d.ellipse((x-1.5,y-1.5,x+1.5,y+1.5), fill=(255,60,200))
im.save(out)
