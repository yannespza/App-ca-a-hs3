# 22/12: ferramentas que fizeram as pinturas da F-150 (precisam das fotos de medição do jogo: tools/dev-mod/carro_uv.lua e
# carro_uv2.lua). Caminhos do sandbox; servem de referência para criar pintura nova.
import numpy as np, cv2, OpenEXR
from PIL import Image, ImageDraw, ImageFont
import sys; sys.path.insert(0,'/tmp/sk')
D='/mnt/user-data/uploads/HS3Discovery/dev/'; CM=680/2048; N=2048
C=lambda h: np.array([int(h[i:i+2],16) for i in (5,3,1)],np.float32)      # BGR
orig=cv2.imread(D+'carro_T_FordF150Raptor_Body_BC.png')[:,:,:3]; f=orig.astype(np.int16)
tinta=np.clip((f[:,:,0]-np.maximum(f[:,:,1],f[:,:,2])-10)/50,0,1).astype(np.float32)
roda0=cv2.imread(D+'carro_T_FordF150Raptor_Rim_BC.png')[:,:,:3].astype(np.float32)
cod=lambda a:(np.where(a<=.0031308*255,a*12.92,(1.055*np.power(np.maximum(a,0)/255,1/2.4)-.055)*255)).astype(np.float32)   # o jogo exporta em valor linear
orig=cod(orig.astype(np.float32)); roda0=cod(roda0)
# --- posição 3D (cm) de cada célula de 4 px da pintura
G=512; V={v:np.load(f'/tmp/sk/map_{v}.npz') for v in('esq','dir','frente','tras','cima')}
ys,xs=np.mgrid[0:N,0:N].astype(np.float32)
CH=1330                                                              # chão (pixel) nas vistas de lado
m=V['esq']['m']; topo=np.full(700,0,np.float32)
Xl=(xs-227)*CM; Zl=(CH-ys)*CM
for c in range(227,1899):
    r=np.nonzero(m[:,c])[0]
    if len(r): X=int((c-227)*CM); topo[X]=max(topo[X],(CH-r[0])*CM)
topo=cv2.GaussianBlur(topo[None],(9,1),0)[0]
def acc(mask,u,v,vals):
    # pedaço da imagem usado em mais de um lugar: fica com um lugar só (o mais à frente), sem fazer média entre os dois
    k=(v[mask].astype(np.int64)//4)*G+(u[mask].astype(np.int64)//4); x=vals[0][mask]
    mn=np.full(G*G,1e9,np.float32); np.minimum.at(mn,k,x); g=x<mn[k]+12; k=k[g]
    n=np.bincount(k,minlength=G*G).astype(np.float32)
    return n.reshape(G,G),[(np.bincount(k,weights=a_[mask][g],minlength=G*G)/np.maximum(n,1)).reshape(G,G).astype(np.float32) for a_ in vals]
melhor=np.zeros((G,G),np.float32); P=np.zeros((3,G,G),np.float32); face=np.zeros((G,G),np.uint8)
Yt=(xs-1028.5)*CM; Xt=(ys-241)*CM; Yt=np.where((Xt>150)|(np.abs(Yt)>60),-np.abs(Yt),Yt)
tz=topo[np.clip(Xt,0,699).astype(int)]
for i,(v,vals,peso) in enumerate((('esq',(Xl,xs*0+100,Zl),1.0),('dir',((1820-xs)*CM,xs*0+100,Zl),0.02),('frente',(xs*0+8,(1018.5-xs)*CM,Zl),0.04),('tras',(xs*0+548,(xs-1028.5)*CM,Zl),0.04),('cima',(Xt,Yt,tz),0.8))):
    n,(a,b,c)=acc(V[v]['m'],V[v]['u'],V[v]['v'],vals); n=cv2.GaussianBlur(np.minimum(n,40),(9,9),0)*peso*(n>0)
    s=n>melhor; melhor[s]=n[s]; P[0][s]=a[s];P[1][s]=b[s];P[2][s]=c[s]; face[s]=i+1
falta=(melhor==0).astype(np.uint8); _,lab=cv2.distanceTransformWithLabels(falta,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
idx=np.zeros(lab.max()+1,np.int64); z=np.nonzero(falta.ravel()==0)[0]; idx[lab.ravel()[z]]=z; near=idx[lab]
P0=np.stack([p.ravel()[near] for p in P]); face=face.ravel()[near]
# alisa a posição só entre vizinhos da mesma peça (sem misturar pedaços separados da imagem)
r=4; so=np.zeros((3,G,G),np.float32); sw=np.zeros((G,G),np.float32); ok=(melhor>0).astype(np.float32)
for dy in range(-r,r+1):
    for dx in range(-r,r+1):
        Q=np.roll(P0,(dy,dx),(1,2)); q=np.roll(ok,(dy,dx),(0,1)); d=np.abs(Q-P0).max(0); w=q*np.exp(-(dx*dx+dy*dy)/8)*(d<14)
        so+=Q*w; sw+=w
P=np.where(sw>.3,so/np.maximum(sw,1e-6),P0)
up=lambda a,i=cv2.INTER_LINEAR: cv2.resize(a.astype(np.float32),(N,N),interpolation=i)
X,Y,Z=(up(p) for p in P); F=up(face,cv2.INTER_NEAREST).astype(int); TOP=(F==5)
T=np.where(TOP,Y+100,Z-topo[np.clip(X,0,699).astype(int)])           # desdobrado: ombro=0, teto positivo, lados negativos
def ruido(esc,sem,a=1.0):
    k=1024; r=np.random.default_rng(sem); o=np.zeros((k,k),np.float32); p=1.0          # 1024 = 1024 cm
    for j in range(4):
        g=max(4,int(k/(esc/2**j))); o+=p*cv2.resize(r.random((g,g),dtype=np.float32),(k,k),interpolation=cv2.INTER_CUBIC); p*=.45
    o=(o-o.mean())/o.std(); w1=cv2.resize(r.random((60,60),dtype=np.float32),(k,k),interpolation=cv2.INTER_CUBIC)*14
    return cv2.remap(o,(X*a+60+cv2.remap(w1,X+60,T+320,1)).astype(np.float32),(T+320+cv2.remap(w1,T+320,X+60,1)).astype(np.float32),cv2.INTER_LINEAR)
liso=lambda d,s=0.6: np.clip(d/s+0.5,0,1)[...,None]                    # borda de ~0,6 cm
def camo(base,cam):
    i=np.ones((N,N,3),np.float32)*C(base)
    for c,esc,sem,lim in cam: w=np.clip((ruido(esc,sem,.75)-lim)*14+.5,0,1)[...,None]; i=i*(1-w)+C(c)*w
    return i
def cor(h): return np.ones((N,N,3),np.float32)*C(h)
def mist(i,h,w): return i*(1-w)+(C(h) if isinstance(h,str) else h)*w
def faixa(a,b,inc=0.0): k=X+inc*(Z-100); return liso(k-a)*liso(b-k)     # faixa inclinada, em cm a partir da frente
FONTE='/home/claude/app-ca-a-hs3/bridge/web/fontes/oswald-latin-700-normal.ttf'
def texto(t,cx,alt,cy=0,giro=0):
    """Texto no plano de cima (capô/teto), lido por quem olha da frente ou de trás. cx = cm a partir da frente."""
    fo=ImageFont.truetype(FONTE,400); b=fo.getbbox(t); im=Image.new('L',(b[2]-b[0]+20,b[3]-b[1]+20),0); ImageDraw.Draw(im).text((10-b[0],10-b[1]),t,font=fo,fill=255)
    a=np.asarray(im,np.float32)/255; e=(b[3]-b[1])/alt; s=-1 if giro==0 else 1
    q=cv2.remap(a,((Y-cy)*s*e+a.shape[1]/2).astype(np.float32),((X-cx)*s*e+a.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderValue=0)
    return (q*TOP)[...,None]
def roda(h):
    l=roda0.mean(2,keepdims=True)/255; k=np.clip((l-.52)/.12,0,1); return np.clip(C(h)*np.clip(l/.735,0,1.2)*k+roda0*(1-k),0,255)
S={}
S['safari']=('Safári',camo('#4a7d4d',[('#27492f',95,3,.35),('#a98256',80,17,.95),('#17190f',90,29,.75)]),'#3f8a55')
S['deserto']=('Deserto',camo('#b99a6b',[('#8f6f48',70,5,.25),('#dccaa4',62,8,.75),('#4d3a26',58,41,.95)]),'#5b4630')
S['outono']=('Mata de outono',camo('#5c5a34',[('#8a4b24',66,12,.4),('#2b2718',62,24,.6),('#b98a3e',50,38,.95)]),'#2b2b26')
S['neve']=('Neve',camo('#dfe3e4',[('#a9b1b5',70,6,.35),('#5d666c',60,15,.85)]),'#8d959a')
i=cor('#cdb88c'); i=mist(i,'#26282a',liso(118-X)*liso(400-X)); i=mist(i,'#26282a',faixa(392,470,.55)); i=mist(i,'#e0662a',faixa(376,392,.55)); i=mist(i,'#e0662a',faixa(470,480,.55)); i=mist(i,'#e0662a',liso(X-118)*liso(126-X)); i=mist(i,'#e0662a',texto('07',36,40))
S['expedicao']=('Expedição',i,'#e0662a')
i=cor('#ece8dc'); i=mist(i,'#24523a',liso(101-Z)*(~TOP)[...,None]); i=mist(i,'#c9a03f',liso(105-Z)*liso(Z-101)*(~TOP)[...,None]); i=mist(i,'#24523a',texto('GUARDA-FLORESTAL',38,10))
i=mist(i,'#24523a',(TOP&(X>150)&(X<370))[...,None]*liso(Y+100-68)*liso(100-18-(Y+100))) ; S['guarda']=('Guarda-florestal',i,'#d9d6cb')
i=cor('#c8371f'); i=mist(i,'#f1efe8',faixa(300,350,-.6)); i=mist(i,'#f1efe8',faixa(364,376,-.6)); i=mist(i,'#f1efe8',liso(72-Z)*(~TOP)[...,None]); i=mist(i,'#f1efe8',texto('RESGATE',38,17))
S['resgate']=('Resgate',i,'#f1efe8')
i=cor('#1f4e5f'); i=mist(i,'#e6dcc0',faixa(150,300,-.35)*liso(118-Z)*(~TOP)[...,None]); i=mist(i,'#d1a24a',faixa(138,146,-.35)); i=mist(i,'#e6dcc0',texto('21',36,40))
S['lago']=('Lago azul',i,'#d1a24a')
t=np.sin((X+14*ruido(60,9))/9.5+0.02*T); g=.35+.5*np.clip(-T/110,0,1); w=np.clip((t-g)*3.2+.5,0,1)[...,None]; w=np.where(TOP[...,None],np.clip((t-.2)*3.2+.5,0,1)[...,None],w)
S['tigre']=('Tigre',mist(cor('#d9822b'),'#17130f',w),'#17130f')
S['preto']=('Preto fosco',cor('#1b1c1d'),'#c8371f')
# --- miniatura com a luz do jogo
import mapa
mm,u,v,base0=mapa.dec('tq')
L=[OpenEXR.File(D+f'uvc_tq_{k}.exr').channels()['RGBA'].pixels[...,2::-1].astype(np.float32) for k in('08','09','10')]
dB,dR=np.clip(L[1]-L[0],0,None),np.clip(L[2]-L[0],0,None); fundo=base0
E={}
lin=lambda a: np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
if __name__=='__main__':
    print('dB',np.percentile(dB[mm],[5,50,95]),'dR',np.percentile(dR,[99,99.9])); 
    b=np.vstack([L[0],L[1],L[2]]); k=np.percentile(L[1][mm],90); cv2.imwrite('/tmp/sk/luz.png',np.uint8(255*np.clip(np.hstack([L[0],L[1]])/k,0,1)**(1/2.2))[::2,::2])
    np.savez('/tmp/sk/pos.npz',X=X,Y=Y,Z=Z,F=F,T=T)
