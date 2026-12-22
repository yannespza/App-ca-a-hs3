# 22/12: ferramentas que fizeram as pinturas da F-150 (precisam das fotos de medição do jogo: tools/dev-mod/carro_uv.lua e
# carro_uv2.lua). Caminhos do sandbox; servem de referência para criar pintura nova.
import sys; sys.path.insert(0,'/tmp/sk')
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from skins import C, F, FONTE, L, S, Z, base0, dB, lin, mm, orig, roda, tinta, u, v
import os
OUT='/mnt/user-data/outputs/pc/pinturas/'; os.makedirs(OUT,exist_ok=True)
lum=L[0].mean(2); H,W=lum.shape
br=(lum>2500).astype(np.uint8); ff=np.zeros((H+2,W+2),np.uint8); br2=br.copy(); cv2.floodFill(br2,ff,(5,5),2); alfa=1-(br2==2).astype(np.float32)
alfa=cv2.GaussianBlur(alfa,(3,3),0)
aro=(base0[:,:,1].astype(int)-base0[:,:,2]>18)&(~mm)&(np.arange(H)[:,None]>480)
faceP=F[v,u]; zP=Z[v,u]
amb=np.where(faceP==5,.85,np.where(faceP==3,.62,.50)).astype(np.float32); amb+=np.where(faceP==5,0,(zP-90)/90*.13)
amb=cv2.GaussianBlur(amb,(9,9),0)
sol=np.clip(dB.mean(2)/np.percentile(dB[mm],97),0,1.1)*.55
sh=(amb+sol)[...,None]
esc=np.clip(L[0]/5200,0,1)                                            # vidro, faróis e plásticos já com a luz do jogo
def fazer(id):
    nome,img,rh=S[id]; tx=np.clip(img*tinta[...,None]+orig.astype(np.float32)*(1-tinta[...,None]),0,255)
    rd=roda(rh)
    cv2.imwrite(OUT+f'{id}_lataria.png',tx.astype(np.uint8)); cv2.imwrite(OUT+f'{id}_roda.jpg',rd.astype(np.uint8),[1,92])
    a=lin(cv2.remap(tx,u.astype(np.float32),v.astype(np.float32),cv2.INTER_LINEAR)/255)
    c=esc.copy(); c[mm]=(a*sh)[mm]*1.12+esc[mm]*.25; k=lin(C(rh)/255)*.6; c[aro]=k*(base0[aro][:,1:2]/60.0).clip(0,1)
    g=np.clip(c,0,1)**(1/2.2); p=np.dstack([g*255,alfa*255]).astype(np.uint8)[150:880,190:1360]
    p=cv2.resize(p,(585,365),interpolation=cv2.INTER_AREA); cv2.imwrite(OUT+f'{id}.png',p); return p
if __name__=='__main__':
    fo=ImageFont.truetype(FONTE,24); ids=list(S); sheet=Image.new('RGB',(5*420,2*320),(236,228,204))
    for n,id in enumerate(ids):
        p=fazer(id); im=Image.fromarray(cv2.cvtColor(p,cv2.COLOR_BGRA2RGBA)).resize((400,250)); x,y=(n%5)*420+10,(n//5)*320+10
        sheet.paste(im,(x,y),im); ImageDraw.Draw(sheet).text((x+10,y+256),S[id][0],font=fo,fill=(50,34,20))
    sheet.save('/tmp/sk/colecao.png')
