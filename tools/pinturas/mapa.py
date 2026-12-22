# 22/12: ferramentas que fizeram as pinturas da F-150 (precisam das fotos de medição do jogo: tools/dev-mod/carro_uv.lua e
# carro_uv2.lua). Caminhos do sandbox; servem de referência para criar pintura nova.
import numpy as np, cv2
D='/mnt/user-data/uploads/HS3Discovery/dev/uvc_'
def dec(v):
    I=[cv2.imread(f'{D}{v}_{i:02d}.png')[:,:,:3] for i in range(8)]
    m=(I[1].min(2)>200)&(I[0].max(2)<60)
    B=[]
    for k in range(6):
        B+= [I[2+k][:,:,c]>128 for c in range(3)]
    def val(bs):
        g=np.zeros(bs[0].shape,np.int32)
        acc=np.zeros(bs[0].shape,bool)
        for b in bs: acc=acc^b; g=(g<<1)|acc
        return g*4+2
    return m,val(B[:9]),val(B[9:]),I[0]
if __name__=='__main__':
    N=2048; cob={}
    for v in('esq','dir','frente','tras','cima'):
        m,u,w,_=dec(v); ys,xs=np.nonzero(m); print(v,m.sum(),'caixa',xs.min(),xs.max(),ys.min(),ys.max())
        c=np.zeros((512,512),bool); c[w[m]//4,u[m]//4]=1; cob[v]=c
        np.savez_compressed(f'/tmp/sk/map_{v}.npz',m=m,u=u.astype(np.int16),v=w.astype(np.int16))
    b=cv2.imread('/mnt/user-data/uploads/HS3Discovery/dev/carro_T_FordF150Raptor_Body_BC.png')[:,:,:3].astype(int)
    az=(b[:,:,0]-np.maximum(b[:,:,1],b[:,:,2]))>40; az=cv2.resize(az.astype(np.uint8),(512,512),interpolation=cv2.INTER_AREA)>0
    t=np.zeros_like(az)
    for k,c in cob.items(): print(k,'azul coberto',(c&az).sum()/az.sum()); t|=c
    print('total',(t&az).sum()/az.sum(),'esq&dir',(cob['esq']&cob['dir']).sum()/cob['esq'].sum())
    # reconstrói a original vista de lado p/ conferir
    m,u,w,base=dec('esq'); o=base.copy(); o[m]=b[w[m],u[m]].astype(np.uint8)
    m2,u2,w2,b2=dec('cima'); o2=b2.copy(); o2[m2]=b[w2[m2],u2[m2]].astype(np.uint8)
    cv2.imwrite('/tmp/sk/conf.png',cv2.convertScaleAbs(np.hstack([o,o2])[::2,::2],alpha=2))
