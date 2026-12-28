import cv2,numpy as np
def roda(cor,saida,brilho=1.0):
    o=cv2.cvtColor(cv2.imread('tx_Rim_BC.png'),cv2.COLOR_BGR2RGB).astype('f4')
    l=o.mean(2);claro=np.clip((l-95)/60,0,1)[...,None];c=np.array([int(cor[i:i+2],16) for i in(1,3,5)],'f4')
    r=c*(l/200)[...,None]*brilho;r=r*claro+np.minimum(o*.62,c*.8+14)*(1-claro);cv2.imwrite(saida,np.clip(r,0,255).astype('u1')[:,:,::-1],[1,93])
