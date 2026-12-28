# 27/12: monta o pacote para o dono editar as pinturas (modelo, guias, PSD em camadas). Precisa de skins.py e das medições.
import sys; sys.path.insert(0,'/tmp/sk')
from skins import *
import os,shutil
from psd_tools import PSDImage
R='/home/claude/yannespza/app-ca-a-hs3/bridge/web/pinturas/'; O='/home/claude/Caminhonete_F150/'; shutil.rmtree(O,ignore_errors=True)
for d in('1_Modelo','2_Pinturas','3_Rodas','4_Como_fica'): os.makedirs(O+d)
pintar=lambda img: np.clip(img*tinta[...,None]+orig*(1-tinta[...,None]),0,255).astype(np.uint8)
cob=cv2.morphologyEx((cv2.resize(melhor,(N,N),interpolation=cv2.INTER_LINEAR)>0).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))>0
# peças: face + distância da frente (cm)
nomes=['Não aparece nas vistas de fora','Capô','Para-lama da frente','Porta da frente','Porta de trás e cabine','Lateral da caçamba','Teto','Frente','Traseira']
cor_=['#4b4b4b','#f0c93a','#f08a3c','#4fa3e0','#6fd0c5','#6cc04a','#b98be0','#e0607e','#a5794f']
PC=np.zeros((N,N),np.uint8); lado=(F==1)|(F==2)
PC[lado]=np.select([X[lado]<150,X[lado]<279,X[lado]<359],[2,3,4],5)
PC[TOP]=np.select([X[TOP]<150,X[TOP]<359],[1,6],5); PC[TOP&(X<150)&(np.abs(Y)>78)]=2
PC[F==3]=7; PC[F==4]=8; PC[~cob]=0
PC=cv2.medianBlur(PC,9); pinta=tinta>.4
pal=np.array([[int(h[i:i+2],16) for i in(5,3,1)] for h in cor_],np.float32)
def cinza(a): l=a.mean(2,keepdims=True); return np.repeat(l,3,2)
g=pal[PC]; g=np.where(pinta[...,None],g,orig*.55+14)
b=(cv2.morphologyEx(PC,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0)&pinta; g[b]=g[b]*.55
im=Image.fromarray(cv2.cvtColor(g.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2RGB)); d=ImageDraw.Draw(im); fo=ImageFont.truetype(FONTE,26); fp=ImageFont.truetype(FONTE,19)
gx=cv2.Sobel(cv2.GaussianBlur(X,(0,0),4),cv2.CV_32F,1,0); gy=cv2.Sobel(cv2.GaussianBlur(X,(0,0),4),cv2.CV_32F,0,1)
for p in range(0,9):
    n,lab,st,ce=cv2.connectedComponentsWithStats(((PC==p)&pinta).astype(np.uint8))
    for k in range(1,n):
        x,y,w,h,a=st[k]
        if a<5200 or min(w,h)<30: continue
        dt=cv2.distanceTransform((lab==k).astype(np.uint8),cv2.DIST_L2,5); _,r,_,(cx,cy)=cv2.minMaxLoc(dt)
        if r<15: continue
        if p==0 and r<40: continue
        t=nomes[p]; f_=fo if r>40 else fp; bb=d.textbbox((cx,cy),t,font=f_,anchor='mm')
        dx,dy=min(0,N-8-bb[2])+max(0,8-bb[0]),0; bb=(bb[0]+dx-6,bb[1]-4,bb[2]+dx+6,bb[3]+4); d.rectangle(bb,fill=(255,255,255)); d.text((cx+dx,cy),t,font=f_,anchor='mm',fill=(20,20,20))
        if p in(1,2,3,4,5,6) and r>40:                       # seta: para que lado fica a frente do carro
            m=(lab==k)&(dt>10)&(cv2.resize(melhor,(N,N),interpolation=cv2.INTER_NEAREST)>0); py,px=np.nonzero(m)
            for _ in range(4):                             # reta que melhor explica a distância da frente, sem os pontos fora da curva
                Aq=np.c_[px,py,np.ones(len(px))]; sol_,*_r=np.linalg.lstsq(Aq,X[py,px],rcond=None); e_=np.abs(Aq@sol_-X[py,px]); ok_=e_<=max(np.percentile(e_,85),3); px,py=px[ok_],py[ok_]
            vx,vy=-sol_[0],-sol_[1]; q=np.hypot(vx,vy); print(nomes[p],(cx,cy),'seta',round(vx/q,2),round(vy/q,2),'cm/px',round(q,3),'erro',round(float(np.median(e_)),1))
            if abs(vx)>.93*q: vy=0
            if abs(vy)>.93*q: vx=0
            q=np.hypot(vx,vy)
            if q>1e-3:
                vx,vy=vx/q,vy/q; s=26; ax,ay=cx,cy+54; A=(ax-vx*s,ay-vy*s); B=(ax+vx*s,ay+vy*s)
                d.line([A,B],fill=(20,20,20),width=6); d.polygon([(B[0]+vx*14,B[1]+vy*14),(B[0]-vy*12,B[1]+vx*12),(B[0]+vy*12,B[1]-vx*12)],fill=(20,20,20))
im.save(O+'1_Modelo/guia_das_pecas.png'); guia=im.convert('RGBA')
# vistas
def vista(tx,v,fundo=235):
    m=V[v]['m']; o=np.full((*m.shape,3),fundo,np.uint8); o[m]=tx[V[v]['v'][m],V[v]['u'][m]]; return o
def folha(tx,titulo):
    f=np.full((1520,2000,3),235,np.uint8); a=vista(tx,'esq')[640:1260,180:1940]; c=np.rot90(vista(tx,'cima'))[620:1440,180:1940]
    fr,tr=vista(tx,'frente')[640:1230,610:1430],vista(tx,'tras')[640:1230,610:1430]
    z=lambda q,l: cv2.resize(q,(l,int(q.shape[0]*l/q.shape[1])),interpolation=cv2.INTER_AREA)
    a,c,fr,tr=z(a,1240),z(c,1240),z(fr,640),z(tr,640)
    for q,x,y in((a,40,90),(c,40,120+a.shape[0]+60),(fr,1320,110),(tr,1320,700)): f[y:y+q.shape[0],x:x+q.shape[1]]=q
    f=f[:1330]; q=Image.fromarray(f[:,:,::-1]); e=ImageDraw.Draw(q); e.text((40,24),titulo,font=ImageFont.truetype(FONTE,44),fill=(40,30,20)); return q
gu=folha(cv2.cvtColor(np.asarray(im0:=Image.fromarray(cv2.cvtColor(g.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2RGB))),cv2.COLOR_RGB2BGR),'Onde fica cada peça'); e=ImageDraw.Draw(gu)
for i,nm in enumerate(nomes[1:]): x,y=40+(i%4)*330,1210+(i//4)*52; e.rectangle((x,y,x+34,y+34),fill=cor_[i+1]); e.text((x+46,y+2),nm,font=fo,fill=(40,30,20))
gu.save(O+'1_Modelo/guia_no_carro.png')
cv2.imwrite(O+'1_Modelo/lataria_original.png',orig.clip(0,255).astype(np.uint8))
branco=pintar(np.full((N,N,3),205,np.float32)); cv2.imwrite(O+'1_Modelo/lataria_em_branco.png',branco)
cima=np.dstack([orig.clip(0,255),(1-tinta)*255]).astype(np.uint8); cv2.imwrite(O+'1_Modelo/pecas_fixas_por_cima.png',cima)
cv2.imwrite(O+'3_Rodas/roda_original.png',roda0.clip(0,255).astype(np.uint8))
psd=PSDImage.new('RGB',(N,N),color=(205,205,205)); rgb=lambda a: Image.fromarray(cv2.cvtColor(a,cv2.COLOR_BGR2RGB))
psd.create_pixel_layer(rgb(np.full((N,N,3),205,np.uint8)),name='Fundo em branco')
for id,(nm,img,rh) in S.items():
    tx=pintar(img); cv2.imwrite(O+f'2_Pinturas/{id}_lataria.png',tx); shutil.copy(R+f'{id}_roda.jpg',O+'3_Rodas/'); folha(tx,nm).save(O+f'4_Como_fica/{id}.jpg',quality=88)
    l=psd.create_pixel_layer(rgb(img.clip(0,255).astype(np.uint8)),name=nm); l.visible=(id=='safari')
psd.create_pixel_layer(Image.fromarray(cv2.cvtColor(cima,cv2.COLOR_BGRA2RGBA)),name='PEÇAS FIXAS (não pintar, deixar por cima)')
l=psd.create_pixel_layer(guia,name='GUIA DAS PEÇAS (esconder antes de salvar)',opacity=150); l.visible=False
psd.save(O+'caminhonete_em_camadas.psd')
open(O+'LEIA.txt','w',encoding='utf-8-sig',newline='\r\n').write('''CAMINHONETE F-150: MODELO E PINTURAS

O MAIS PRÁTICO
Abra caminhonete_em_camadas.psd no Photoshop. Cada pintura é uma camada. Mostre a que quer melhorar,
pinte nela e deixe a camada PEÇAS FIXAS sempre por cima. A camada GUIA DAS PEÇAS mostra que parte do
carro é cada pedaço (a seta aponta para a frente do carro). Esconda a guia antes de salvar.

O QUE TEM
1_Modelo       lataria original, em branco, peças fixas (fundo transparente) e as duas guias
2_Pinturas     as 10 latarias, 2048 x 2048
3_Rodas        a roda original e a de cada pintura
4_Como_fica    cada pintura vista de lado, de cima, de frente e de trás

REGRAS DO JOGO
- Mantenha 2048 x 2048 na lataria. Não mude nada de lugar: cada pedaço tem o seu ponto no carro.
- Os dois lados do carro usam o mesmo pedaço da imagem: o que você pinta num lado aparece espelhado no
  outro. O mesmo vale para as duas metades do teto. Texto só fica certo dos dois lados no capô.
- No capô, o texto fica de cabeça para baixo na imagem. Veja o "07" na Expedição.
- Pinte passando um pouco da borda de cada pedaço: evita risco de outra cor na emenda.
- Brilho e reflexo não estão na imagem, são do jogo.

PARA DEVOLVER
Salve em PNG ou JPG com o mesmo nome (exemplo: safari_lataria.png) e mande no chat.
''')
