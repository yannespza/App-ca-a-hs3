import struct,sys,numpy as np
def ler(nome):
    d=open('cru/'+nome,'rb').read(); a=np.frombuffer(d[:len(d)//4*4],'<i4'); res=[]
    for s in range(4):
        b=np.frombuffer(d[s:s+(len(d)-s)//4*4],'<i4')
        i=np.where((b[:-3]==12)&(b[2:-1]==12)&(b[1:-2]==b[3:])&(b[1:-2]>3))[0]
        for k in i: res.append((s+4*int(k),int(b[k+1])))
    return d,sorted(res)
def lod(d,o,n):
    p=o+16; pos=np.frombuffer(d,'<f4',n*3,p).reshape(-1,3); p+=12*n
    sf=d[p:p+2]; p+=2
    nt,nv,full,hi=struct.unpack_from('<4i',d,p); p+=16
    assert nv==n,(sf,nt,nv,full,hi)
    es,ct=struct.unpack_from('<2i',d,p); p+=8; tan=(p,es,ct); p+=es*ct
    eu,cu=struct.unpack_from('<2i',d,p); p+=8; uvp=p; p+=eu*cu
    uv=np.frombuffer(d,'<f4' if full else '<f2',cu*2,uvp).reshape(n,nt,2).astype('f8')
    if es==8: T=np.frombuffer(d,'i1',ct*8,tan[0]).reshape(n,2,4)/127.
    else: T=np.frombuffer(d,'<i2',ct*8,tan[0]).reshape(n,2,4)/32767.
    csf=d[p:p+2]; p+=2; cs,cn=struct.unpack_from('<2i',d,p); p+=8; 
    cor=None
    if cn: 
        ce,cc=struct.unpack_from('<2i',d,p); p+=8; cor=np.frombuffer(d,'u1',ce*cc,p).reshape(cc,ce); p+=ce*cc
    b32,ee,ec=struct.unpack_from('<3i',d,p); p+=12
    idx=np.frombuffer(d,'<u4' if b32 else '<u2',ec*ee//(4 if b32 else 2),p); p+=ec*ee
    return dict(pos=pos,uv=uv,T=T,cor=cor,idx=idx,nt=nt,full=full,fim=p)
def secoes(d,o,nidx):
    # acha a lista de seções antes de o: cada seção = mat,first,ntri,minv,maxv + 6 bools
    for tam in (36,40,44,48,52):
        for n in range(1,40):
            q=o-2-12-n*tam-4
            if q<0: break
            if struct.unpack_from('<i',d,q)[0]!=n: continue
            S=[struct.unpack_from('<5i',d,q+4+i*tam) for i in range(n)]
            if S[0][1]==0 and all(S[i][1]==S[i-1][1]+3*S[i-1][2] for i in range(1,n)): return tam,S
if __name__=='__main__':
    d,r=ler(sys.argv[1])
    for o,n in r:
        try: L=lod(d,o,n)
        except Exception as e: print(o,n,'erro',repr(e)[:80]); continue
        print(o,n,'uv',L['nt'],L['full'],'tri',len(L['idx'])//3,'max',L['idx'].max(),L['pos'].min(0),L['pos'].max(0),'uv0',L['uv'][:,0].min(0),L['uv'][:,0].max(0)); print(secoes(d,o,len(L['idx'])))
