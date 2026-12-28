import numpy as np,cv2,carro3d as c3,cena
def orto(pos,idx,eixo,W,H,esc,cen):
    # eixo: 'esq' (visto do lado esquerdo), 'cima' (frente p/ esquerda), 'frente','tras'
    x,y,z=pos.T
    if eixo=='esq': a,b,d=-x,z,y+500
    if eixo=='dir': a,b,d=x,z,500-y
    if eixo=='cima': a,b,d=-x,y,1000-z
    if eixo=='frente': a,b,d=-y,z,1000-x
    if eixo=='tras': a,b,d=y,z,1000+x
    P=np.stack([W/2+(a-cen[0])*esc,H/2-(b-cen[1])*esc,1/(1e-3+ (2000-d)/2000.)],1).astype('f4') # raster usa 1/w
    P[:,2]=1/((2000-d)/2000.)
    zb=np.zeros(W*H,'f4');t=np.full(W*H,-1,'i4');bc=np.zeros(2*W*H,'f4')
    P2=P.copy();cena.lib.raster(np.ascontiguousarray(P2),np.ascontiguousarray(idx.astype('i4')),len(idx)//3,W,H,zb,t,bc,0,0)
    return t.reshape(H,W),bc.reshape(H,W,2)
L=c3.carrega();sec=np.zeros(len(L['idx'])//3,int)
for m,f,n in c3.SEC: sec[f//3:f//3+n]=m
def vista(tex,eixo,W,H,esc,cen,grade=True,nm=None):
    I=L['idx'];t,b=orto(L['pos'].astype(float),I,eixo,W,H,esc,cen);m=t>=0;tr=I.reshape(-1,3)[t[m]];w=np.c_[b[m],1-b[m].sum(1)][...,None]
    uv=(L['uv'][:,0][tr]*w).sum(1)%1;n=(L['T'][tr][:,:,1,:3]*w).sum(1);n/=np.linalg.norm(n,axis=1)[:,None]
    N=tex.shape[0];c=tex[(uv[:,1]*N).astype(int)%N,(uv[:,0]*N).astype(int)%N].astype(float);s=sec[t[m]];c[s!=0]=60;c[s==4]=(90,80,70)
    dr={'esq':(.3,-.8,.5),'dir':(.3,.8,.5),'cima':(.35,-.3,.9),'frente':(.85,-.3,.45),'tras':(-.85,.3,.45)}[eixo];q=.45+.6*np.clip(n@np.array(dr),0,1)
    o=np.full((H,W,3),255.);o[m]=np.clip(c*q[:,None],0,255);o=o.astype('u1').copy()
    if grade:
        sg=1 if eixo in('dir','tras') else -1
        for k in range(-300,301,10):
            x=int(W/2+(k-cen[0])*esc)
            if 0<=x<W: cv2.line(o,(x,0),(x,H),(0,0,255) if k%50==0 else (150,150,235),1); 
            if 0<=x<W and k%50==0: cv2.putText(o,str(sg*k),(x+2,12),0,.45,(0,0,200),1)
            y=int(H/2-(k-cen[1])*esc)
            if 0<=y<H: cv2.line(o,(0,y),(W,y),(0,0,255) if k%50==0 else (150,150,235),1)
            if 0<=y<H and k%50==0: cv2.putText(o,str(k),(2,y-2),0,.45,(0,0,200),1)
    return o
if __name__=='__main__':
    T=cv2.imread('tx_Body_BC.png')
    cv2.imwrite('p_esq.png',vista(T,'esq',1700,640,3,(15,115)));cv2.imwrite('p_cima.png',vista(T,'cima',1700,800,3,(15,0)));cv2.imwrite('p_ft.png',np.hstack([vista(T,'frente',850,640,3,(0,115)),vista(T,'tras',850,640,3,(0,115))]))
