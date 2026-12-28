import numpy as np,cv2,ctypes as C,pos,cairocffi as cairo,os
_r=C.CDLL('./ruido.so');_f=np.ctypeslib.ndpointer
_r.fbm.argtypes=[_f('f4'),C.c_int,_f('f4'),C.c_float,C.c_int,C.c_float,C.c_int]
N=4096
def hexc(h): h=h.lstrip('#'); return np.array([int(h[i:i+2],16) for i in(0,2,4)],'f4')
def preparar():
    if os.path.exists('pts.npz'):
        z=np.load('pts.npz'); return {k:z[k] for k in z.files}
    o=pos.pos(N);(m0,p0,n0),(m1,p1,n1)=o[0],o[1]
    m=m0|m1;p=np.where(m0[...,None],p0,p1);n=np.where(m0[...,None],n0,n1);esp=m0&m1
    bc=cv2.imread('tx_Body_BC.png').astype('f4');azul=np.median(bc[(bc[:,:,0]-bc[:,:,1:].max(2))>90],0);print('azul',azul)
    al=np.clip((bc[:,:,0]-np.maximum(bc[:,:,1],bc[:,:,2]))/(azul[0]-max(azul[1],azul[2])),0,1);al[al<.12]=0;al[al>.88]=1
    # cor da peça sem o azul que vazou
    a4=cv2.resize(al,(N,N),interpolation=cv2.INTER_CUBIC).clip(0,1); usa=m&(cv2.dilate((a4>0).astype('u1'),np.ones((5,5)))>0)
    y,x=np.nonzero(usa);np.savez('pts.npz',y=y,x=x,P=p[usa],Nn=n[usa],esp=esp[usa],a4=(a4*255).astype('u1'),cob=m); 
    z=np.load('pts.npz'); return {k:z[k] for k in z.files}
_p=preparar();P=_p['P'].astype('f4');Nn=_p['Nn'];esp=_p['esp'];X,Y,Z=P.T;AY=np.abs(Y);NX,NY,NZ=Nn.T
def ruido(q,esc,oit=4,g=.5,s=1):
    q=np.ascontiguousarray(q,'f4');o=np.empty(len(q),'f4');_r.fbm(q,len(q),o,esc,oit,g,s);return o
def ruido_sim(esc,oit=4,g=.5,s=1,est=(1,1,1),Q=None,centro=(30,62)):
    """ruído igual dos dois lados do carro e livre no meio do capô, sem degrau entre os dois"""
    Q=P if Q is None else Q
    a=ruido(np.stack([Q[:,0]*est[0],np.sqrt(Q[:,1]**2+64)*est[1],Q[:,2]*est[2]],1),esc,oit,g,s)
    k=np.clip((centro[1]-AY)/(centro[1]-centro[0]),0,1);k=k*k*(3-2*k);k=np.where(esp,0,k)
    k=np.where((NZ>.5)&(X>140),k,0) if True else k
    if k.any():
        m=k>0;b=ruido(np.stack([Q[m,0]*est[0],Q[m,1]*est[1]+500,Q[m,2]*est[2]],1),esc,oit,g,s+901);km=k[m];a[m]=(a[m]*(1-km)+b*km)/np.sqrt(km*km+(1-km)**2)
    return a
def borda(d,larg=.16): # d>0 dentro, em cm
    return np.clip(d/larg*.5+.5,0,1)
class Tela:
    def __init__(s,cor): s.c=np.repeat(hexc(cor)[None],len(P),0)
    def cor(s,cor,a):
        c=hexc(cor) if isinstance(cor,str) else cor; a=np.asarray(a,'f4')[:,None]; s.c+= (c-s.c)*a
    def figura(s,im,u,v,larg,alt,onde,op=1):
        """im = RGBA (alfa reto); u,v em cm a partir do centro da figura (v p/ baixo)"""
        H,W=im.shape[:2];x=(u/larg+.5)*W-.5;y=(v/alt+.5)*H-.5;m=onde&(x>-1)&(x<W)&(y>-1)&(y<H)
        if not m.any(): print('figura fora');return
        pm=im.astype('f4');pm[:,:,:3]*=pm[:,:,3:]/255
        n=int(m.sum());w=4096;q=-(-n//w)*w;mx=np.full(q,-9,'f4');my=mx.copy();mx[:n]=x[m];my[:n]=y[m]
        r=cv2.remap(pm,mx.reshape(-1,w),my.reshape(-1,w),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT).reshape(-1,4)[:n]
        a=r[:,3:]/255*op;s.c[m]=s.c[m]*(1-a)+r[:,:3]*op
    def salvar(s,saida,tom=None,q=95):
        """tom: função que muda as peças que não são pintura (plásticos)"""
        T=np.zeros((N,N,3),'f4');M=np.zeros((N,N),'u1');T[_p['y'],_p['x']]=s.c;M[_p['y'],_p['x']]=1
        a4=_p['a4'].astype('f4')/255
        # sangria: cor da pintura mais próxima para fora de cada peça
        ok=(M>0)&(a4>.5);_,lab=cv2.distanceTransformWithLabels((~ok).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        yy,xx=np.nonzero(ok);lut=np.zeros((lab.max()+1,3),'f4');lut[lab[yy,xx]]=T[yy,xx];cheio=lut[lab]
        T2=cv2.resize(cheio,(2048,2048),interpolation=cv2.INTER_AREA);al=cv2.resize(a4,(2048,2048),interpolation=cv2.INTER_AREA)[...,None]
        o=cv2.cvtColor(cv2.imread('tx_Body_BC.png'),cv2.COLOR_BGR2RGB).astype('f4')
        cob=cv2.resize(_p['cob'].astype('u1'),(2048,2048),interpolation=cv2.INTER_NEAREST)
        # peça sem pintura mais próxima, para não sobrar fio azul na borda
        np_=(al[...,0]<.02)&(np.abs(o-o.mean(2,keepdims=True)).max(2)<14)|((al[...,0]<.02)&(o[:,:,2]<o[:,:,0]+20))
        _,lb=cv2.distanceTransformWithLabels((~np_).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL);yy,xx=np.nonzero(np_);l2=np.zeros((lb.max()+1,3),'f4');l2[lb[yy,xx]]=o[yy,xx];fixo=l2[lb]
        fixo=np.where(np_[...,None],o,fixo)
        if tom: fixo=tom(fixo)
        r=np.clip(T2*al+fixo*(1-al),0,255).astype('u1')
        cv2.imwrite(saida,r[:,:,::-1],[1,q] if saida.endswith('jpg') else [16,3]);return r
# ---- figuras (cairo)
def fig(larg,alt,desenho,px=14):
    W,H=int(larg*px),int(alt*px);sf=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H);c=cairo.Context(sf);c.scale(px,px);c.translate(larg/2,alt/2);desenho(c)
    a=np.frombuffer(bytes(sf.get_data()),'u1').reshape(H,sf.get_stride()//4,4)[:,:W].astype('f4');al=a[:,:,3:]
    rgb=np.where(al>0,a[:,:,2::-1]*255/np.maximum(al,1),0);return np.dstack([rgb,al]).clip(0,255)
def rgb(c,h,a=1): v=hexc(h)/255;c.set_source_rgba(*[float(q) for q in v],a)
_ft={}
def texto(c,t,fonte,alt,x=0,y=0,cor='#ffffff',esp=0,larg=None,contorno=None,incl=0):
    """texto por contornos da fonte; alt = altura das maiúsculas em cm; centrado em x,y; larg = cabe nesta largura"""
    from fontTools.ttLib import TTFont
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    if fonte not in _ft:
        f=TTFont('fontes/'+fonte+'.ttf');_ft[fonte]=(f,f.getGlyphSet(),f.getBestCmap())
    f,gs,cm=_ft[fonte];ch=f['OS/2'].sCapHeight or 700;k=alt/ch;adv=[gs[cm[ord(q)]].width*k+esp for q in t];tot=sum(adv)-esp
    e=min(1,larg/tot) if larg else 1
    c.save();c.translate(x-tot*e/2,y+alt*e/2);c.scale(e,e);c.new_path()
    q0=0
    if incl: c.transform(cairo.Matrix(1,0,-incl,1,0,0))
    for q,a in zip(t,adv):
        rp=DecomposingRecordingPen(gs);gs[cm[ord(q)]].draw(rp);cp=None
        for op,ar in rp.value:
            pt=[(q0+p[0]*k,-p[1]*k) for p in ar if p is not None]
            if op=='moveTo': c.move_to(*pt[0]);cp=pt[0]
            elif op=='lineTo': c.line_to(*pt[0]);cp=pt[0]
            elif op=='curveTo': c.curve_to(*pt[0],*pt[1],*pt[2]);cp=pt[2]
            elif op=='qCurveTo':
                off=pt[:-1];fim=pt[-1]
                for i,o in enumerate(off):
                    en=fim if i==len(off)-1 else ((o[0]+off[i+1][0])/2,(o[1]+off[i+1][1])/2)
                    c.curve_to(cp[0]+2/3*(o[0]-cp[0]),cp[1]+2/3*(o[1]-cp[1]),en[0]+2/3*(o[0]-en[0]),en[1]+2/3*(o[1]-en[1]),*en);cp=en
            elif op in('closePath','endPath'): c.close_path()
        q0+=a
    if contorno: rgb(c,contorno[0]);c.set_line_width(contorno[1]*2);c.set_line_join(cairo.LINE_JOIN_ROUND);c.stroke_preserve()
    rgb(c,cor);c.fill();c.restore();return tot*e
