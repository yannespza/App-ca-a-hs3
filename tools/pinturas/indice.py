import struct,sys
class Toc:
    def __init__(s,p):
        d=open(p,'rb').read(); s.p=p
        assert d[:16]==b'-==--==--==--==-'
        ver=d[16]; (hs,ne,ncb,cbes,nm,ml,cbs,dis,parts)=struct.unpack_from('<9I',d,20)
        s.cont=struct.unpack_from('<Q',d,56)[0]; s.guid=d[64:80]; s.flags=d[80]
        seeds,=struct.unpack_from('<I',d,84); s.psize,=struct.unpack_from('<Q',d,88); noph,=struct.unpack_from('<I',d,96)
        s.info=dict(ver=ver,hs=hs,n=ne,blocos=ncb,cbs=cbs,dis=dis,partes=parts,flags=s.flags,seeds=seeds,noph=noph)
        o=hs; s.ids=[d[o+12*i:o+12*i+12] for i in range(ne)]; o+=12*ne
        s.ol=[(int.from_bytes(d[o+10*i:o+10*i+5],'big'),int.from_bytes(d[o+10*i+5:o+10*i+10],'big')) for i in range(ne)]; o+=10*ne
        o+=4*seeds+4*noph
        s.cb=[]
        for i in range(ncb):
            b=d[o+12*i:o+12*i+12]; s.cb.append((int.from_bytes(b[:5],'little'),int.from_bytes(b[5:8],'little'),int.from_bytes(b[8:11],'little'),b[11]))
        o+=12*ncb; s.met=[d[o+ml*i:o+ml*i+ml].split(b'\0')[0].decode() for i in range(nm)]; o+=ml*nm
        if s.flags&4: h,=struct.unpack_from('<I',d,o); o+=4+2*h+20*ncb
        s.cbs=cbs; s.files={}
        if s.flags&8 and dis: s.dir(d[o:o+dis])
    def dir(s,b):
        q=[0]
        def I(): v,=struct.unpack_from('<I',b,q[0]); q[0]+=4; return v
        def S():
            n,=struct.unpack_from('<i',b,q[0]); q[0]+=4
            if n<0: t=b[q[0]:q[0]-2*n].decode('utf-16le'); q[0]+=-2*n
            else: t=b[q[0]:q[0]+n].decode('latin1'); q[0]+=n
            return t.rstrip('\0')
        s.mount=S(); D=[(I(),I(),I(),I()) for _ in range(I())]; F=[(I(),I(),I()) for _ in range(I())]; T=[S() for _ in range(I())]
        st=[(0,s.mount)]; N=0xffffffff
        while st:
            i,p=st.pop(); nm,ch,sib,ff=D[i]
            p2=p+(T[nm]+'/' if nm!=N else '')
            while ff!=N: a,nx,u=F[ff]; s.files[p2+T[a]]=u; ff=nx
            while ch!=N: st.append((ch,p2)); ch=D[ch][2]
if __name__=='__main__':
    import pickle
    P='/mnt/user-data/uploads/Paks/'; r={}
    for c in('pakchunk0-Windows','pakchunk1-Windows','pakchunk2-Windows','global'):
        t=Toc(P+c+'.utoc'); print(c,t.info,t.met,len(t.files)); r[c]=t
    pickle.dump(r,open('toc.pkl','wb'))
    for c,t in r.items():
        for f,u in sorted(t.files.items()):
            if 'f150' in f.lower() or 'fordf' in f.lower(): print(c,f,u,t.ol[u])
