import numpy as np, ctypes as C, carro3d as c3
lib=C.CDLL('./rast.so'); fp=np.ctypeslib.ndpointer
lib.raster.argtypes=[fp('f4'),fp('i4'),C.c_int,C.c_int,C.c_int,fp('f4'),fp('i4'),fp('f4'),C.c_int,C.c_int]
lib.assa.argtypes=[fp('f4'),fp('i4'),C.c_int,C.c_int,fp('i4'),fp('f4'),fp('u1')]
def cam(olho,alvo,fov,W,H,cima=(0,0,1)):
    # UE: X frente, Y direita, Z cima (mão esquerda)
    e=np.array(olho,float);f=np.array(alvo,float)-e;f/=np.linalg.norm(f);r=np.cross(np.array(cima,float),f);r/=np.linalg.norm(r);u=np.cross(f,r)
    return e,r,u,f,W/2/np.tan(np.radians(fov)/2),W,H
def proj(P,cm):
    e,r,u,f,k,W,H=cm;d=P-e;z=d@f;zz=np.where(z>1e-3,z,1e-3)
    return np.stack([W/2+k*(d@r)/zz,H/2-k*(d@u)/zz,z],1).astype('f4')
def buffers(pos,idx,cm):
    W,H=cm[5:];zb=np.zeros(W*H,'f4');t=np.full(W*H,-1,'i4');b=np.zeros(2*W*H,'f4')
    lib.raster(np.ascontiguousarray(proj(pos,cm)),np.ascontiguousarray(idx.astype('i4')),len(idx)//3,W,H,zb,t,b,0,0)
    return zb.reshape(H,W),t.reshape(H,W),b.reshape(H,W,2)
