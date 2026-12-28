# mapa da pintura: cada pixel da imagem -> ponto(s) 3D da lataria
import numpy as np,cv2,carro3d as c3,cena,sys
N=int(sys.argv[1]) if len(sys.argv)>1 else 2048
L=c3.carrega();f,n=0,41176;I=L['idx'][:3*n].reshape(-1,3).astype('i4');P=L['pos'];NN=L['T'][:,1,:3];UV=L['uv'][:,0]
c=UV[I].mean(1); 
base=np.floor(c[:,0]); print('u celula',np.unique(base,return_counts=True),'v',c[:,1].min(),c[:,1].max())
lado=P[I].mean(1)[:,1]
for b in(0,1): 
    s=lado[base==b]; print(b,'y<-1',(s<-1).sum(),'y>1',(s>1).sum())
cam=[]
uvw=UV.copy(); 
vis=np.ones(n,bool)
resto=np.arange(n); k=0
def assa(sel):
    U=np.zeros((3*len(sel),2),'f4'); U[:]=((UV[I[sel]]-np.stack([base[sel],0*base[sel]],1)[:,None])*N).reshape(-1,2)
    t=np.full(N*N,-1,'i4');b=np.zeros(2*N*N,'f4');q=np.zeros(N*N,'u1')
    cena.lib.assa(U,np.arange(3*len(sel),dtype='i4'),len(sel),N,t,b,q); return t.reshape(N,N),b.reshape(N,N,2),q.reshape(N,N)
res={}
for b in(0,1):
    sel=np.where(base==b)[0]; t,bc,q=assa(sel); print('celula',b,'pixels',(t>=0).sum(),'sobreposto',(q>1).sum(), np.bincount(q.ravel())[:8])
    res[b]=(np.where(t>=0,sel[t],-1),bc,q)
a,b=res[0][0]>=0,res[1][0]>=0; print('so0',(a&~b).sum(),'so1',(b&~a).sum(),'ambos',(a&b).sum())
np.savez('assado_%d.npz'%N,t0=res[0][0],b0=res[0][1],q0=res[0][2],t1=res[1][0],b1=res[1][1],q1=res[1][2])
