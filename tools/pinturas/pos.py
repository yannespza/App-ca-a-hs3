import numpy as np,cv2,carro3d as c3,sys
def pos(N):
    L=c3.carrega();I=L['idx'].reshape(-1,3);z=np.load('assado_%d.npz'%N);o={}
    for c in(0,1):
        t=z['t%d'%c];b=z['b%d'%c];m=t>=0;tr=I[t[m]];w=np.c_[b[m],1-b[m].sum(1)][...,None]
        p=np.zeros((N,N,3),'f4');n=p.copy();p[m]=(L['pos'][tr]*w).sum(1);q=(L['T'][tr][:,:,1,:3]*w).sum(1);n[m]=q/np.linalg.norm(q,axis=1)[:,None]
        o[c]=(m,p,n)
    return o
