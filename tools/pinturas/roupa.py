# 22/12: ferramentas que fizeram as pinturas da F-150 (precisam das fotos de medição do jogo: tools/dev-mod/carro_uv.lua e
# carro_uv2.lua). Caminhos do sandbox; servem de referência para criar pintura nova.
import numpy as np, cv2
N=2048; O='/mnt/user-data/outputs/pc/'
C=lambda h: np.array([int(h[i:i+2],16) for i in (5,3,1)],np.float32)
def ruido(ex,ey,sem):
    r=np.random.default_rng(sem); o=np.zeros((N,N),np.float32); p=1.
    for j in range(4):
        o+=p*cv2.resize(r.random((max(4,int(N*2**j/ey)),max(4,int(N*2**j/ex))),dtype=np.float32),(N,N),interpolation=cv2.INTER_CUBIC); p*=.45
    return (o-o.mean())/o.std()
def camo(base,cam,s=1.0):
    i=np.ones((N,N,3),np.float32)*C(base)
    for c,ex,ey,sem,lim in cam: w=np.clip((ruido(ex*s,ey*s,sem)-lim)*12+.5,0,1)[...,None]; i=i*(1-w)+C(c)*w
    return i
if __name__=='__main__':
    t=camo('#5a3f2a',[('#2f4d33',330,170,3,.15),('#a89a63',300,110,9,.85),('#15160f',230,90,21,1.0)])
    t=np.ascontiguousarray(t.astype(np.uint8))
    for cx,l in ((512,'A'),(1536,'B')): cv2.putText(t,l,(cx-90,560),cv2.FONT_HERSHEY_SIMPLEX,9,(240,240,240),36,cv2.LINE_AA)
    cv2.imwrite(O+'roupa_camiseta.jpg',t.astype(np.uint8),[1,93])
    c=camo('#5a3f2a',[('#2f4d33',330,170,4,.15),('#a89a63',300,110,10,.85),('#15160f',230,90,22,1.0)]); cv2.imwrite(O+'roupa_calca.jpg',c.astype(np.uint8),[1,93])
