# 28/12: as 10 pinturas da F-150, desenhadas no carro em 3D (medidas em cm do próprio jogo). Ver LEIA-ME.md desta pasta.
import numpy as np,math
from tinta import (AY, NX, NY, NZ, Nn, P, Tela, X, Y, Z, borda, cairo, esp, fig,
                   hexc, rgb, ruido_sim, texto)
def suave(t): t=np.clip(t,0,1);return t*t*(3-2*t)
def escudo(c,l,a):
    c.new_path();c.move_to(0,-a/2);c.curve_to(l*.18,-a*.43,l*.36,-a*.42,l*.5,-a*.44);c.curve_to(l*.5,-a*.05,l*.5,a*.2,0,a/2);c.curve_to(-l*.5,a*.2,-l*.5,-a*.05,-l*.5,-a*.44);c.curve_to(-l*.36,-a*.42,-l*.18,-a*.43,0,-a/2);c.close_path()
def pinheiro(c,x,b,h,cor):
    rgb(c,cor);c.new_path();c.move_to(x,b-h)
    n=5;L=[]
    for i in range(n):
        t=(i+1)/n;w=h*.30*(.28+.72*t);y=b-h+h*.90*t;L.append((w,y));
    for i,(w,y) in enumerate(L):
        c.line_to(x+w,y); 
        if i<n-1: c.line_to(x+w*.45,y-h*.012)
    c.line_to(x+h*.035,L[-1][1]);c.line_to(x+h*.035,b);c.line_to(x-h*.035,b);c.line_to(x-h*.035,L[-1][1])
    for i in range(n-1,-1,-1):
        w,y=L[i]
        if i<n-1: c.line_to(x-w*.45,y-h*.012)
        c.line_to(x-w,y)
    c.close_path();c.fill()
def galhada(c,x,y,s,cor,lw=.075):
    """galhada de cervo simétrica, base em x,y, para cima"""
    rgb(c,cor);c.set_line_cap(cairo.LINE_CAP_ROUND);c.set_line_join(cairo.LINE_JOIN_ROUND)
    for d in(-1,1):
        def pt(a,b): return x+d*a*s,y-b*s
        def cv(p,w):
            c.new_path();c.move_to(*pt(*p[0]));c.curve_to(*pt(*p[1]),*pt(*p[2]),*pt(*p[3]));c.set_line_width(w*s);c.stroke()
        cv([(.07,0),(.18,.30),(.62,.22),(.70,.62)],lw);cv([(.70,.62),(.74,.80),(.66,.95),(.55,1.05)],lw*.8)
        cv([(.12,.10),(.10,.26),(.14,.36),(.22,.46)],lw*.72);cv([(.36,.27),(.33,.45),(.36,.58),(.40,.70)],lw*.78);cv([(.58,.38),(.55,.55),(.56,.70),(.52,.82)],lw*.72)
LADO=np.abs(NY)>.35;TOPO=NZ>.35;ATRAS=(NX<-.45)&(X<-240)
def capo_dome(): return 30+(243-X)*(8/95)-AY          # >0 dentro do painel central
def brasao(verde='#1d4a30',ouro='#d9a93a',claro='#f3efe2',l=30,a=35):
    """escudo simétrico: sol, serra, mata e galhada"""
    def d(c):
        escudo(c,l,a);rgb(c,ouro);c.fill();escudo(c,l*.95,a*.955);rgb(c,'#10291b');c.fill();escudo(c,l*.885,a*.90);rgb(c,ouro);c.fill();escudo(c,l*.85,a*.868);c.clip()
        g=cairo.LinearGradient(0,-a/2,0,a*.2);g.add_color_stop_rgb(0,.92,.76,.42);g.add_color_stop_rgb(1,.98,.94,.80);c.set_source(g);c.paint()
        rgb(c,'#ffffff',.5)
        for k in range(-8,9):
            t=math.radians(k*11);c.new_path();c.move_to(0,a*.10);c.line_to(math.sin(t-.045)*a,a*.10-math.cos(t-.045)*a);c.line_to(math.sin(t+.045)*a,a*.10-math.cos(t+.045)*a);c.close_path();c.fill()
        def poli(p,cor): rgb(c,cor);c.new_path();[c.line_to(x*l,y*a) for x,y in p];c.close_path();c.fill()
        poli([(-.6,.10),(-.36,-.16),(-.22,-.03),(-.10,-.20),(0,-.10),(.10,-.20),(.22,-.03),(.36,-.16),(.6,.10)],'#7c9c92')
        poli([(-.6,.12),(-.3,.0),(0,.06),(.3,.0),(.6,.12),(.6,.6),(-.6,.6)],'#3b7a52')
        for x,h in((-.38,.22),(.38,.22),(-.25,.33),(.25,.33)): pinheiro(c,x*l,.12*a,h*a,'#28603f')
        rgb(c,verde);c.rectangle(-l,.105*a,2*l,a);c.fill()
        pinheiro(c,0,.12*a,.50*a,verde)
        rgb(c,ouro);c.rectangle(-l,.105*a,2*l,.014*a);c.fill()
        galhada(c,0,.385*a,.225*a,ouro,.085)
    return fig(l,a,d,px=20)
def mancha(c,sm=.012): return np.clip(c/sm*.5+.5,0,1)
def _arco():
    # comprimento real da lateral da caçamba, para a letra não esticar na curva do ombro
    m=(X<-150)&(X>-200)&(Z>108)&(Z<134)&(NX<.5)&(np.abs(NY)>.15)&(AY>88);zz=np.arange(109,133,1.);yy=np.array([np.median(AY[m&(np.abs(Z-q)<.6)]) if (m&(np.abs(Z-q)<.6)).sum()>5 else np.nan for q in zz])
    ok=~np.isnan(yy);zz,yy=zz[ok],yy[ok];yy=np.convolve(np.pad(yy,2,'edge'),np.ones(5)/5,'valid');s=np.r_[0,np.cumsum(np.hypot(np.diff(zz),np.diff(yy)))];return zz,s,yy
_z,_s,_y=_arco()
def altura_cac(z0): return np.interp(Z,_z,_s,left=-50,right=60)-np.interp(z0,_z,_s)      # cm sobre a chapa a partir de z0
def na_cacamba(T,f,l,a,x0,z0): T.figura(f,np.where(Y<0,-(X-x0),X-x0),-altura_cac(z0),l,a,(np.abs(NY)>.12)&(X<-100)&(X>-265)&(AY>85))
def no_capo(T,f,l,a,x0): T.figura(f,-Y,X-x0,l,a,(X>150)&TOPO&(AY<62)&(Z>108))
def na_porta(T,f,l,a,x0,z0): T.figura(f,-(X-x0),-(Z-z0),l,a,LADO&(X>-95)&(X<105))
def na_tampa(T,f,l,a,z0): T.figura(f,Y,-(Z-z0),l,a,ATRAS)
def letra(t,alt,cor,esp=1.2,fonte='barlow-condensed-latin-700-normal',larg=None,l=150,a=None,**k):
    a=a or alt*1.7;return fig(l,a,lambda c:texto(c,t,fonte,alt,cor=cor,esp=esp,larg=larg,**k),px=22),l,a
def guarda():
    verde,ouro,branco='#1c4a31','#d8a531','#eeeee6'
    T=Tela(branco);zl=57+78*suave((28-X)/150);d=(zl-Z)*.88;cap=(X<=112)
    T.cor(verde,borda(d)*cap)
    for a,b,cor in((1.2,3.4,ouro),(4.6,5.3,verde)): T.cor(cor,borda(np.minimum(-d-a,b+d))*cap)
    T.cor(verde,(X<-99)*1.)
    dm=capo_dome();fr=(X>120)&TOPO&(AY<62)&(Z>108);T.cor(verde,borda(dm)*fr);T.cor(ouro,borda(np.minimum(-dm-1,2.8+dm))*fr)
    no_capo(T,brasao(l=22,a=26),22,26,212.5)
    f,l,a=letra('GUARDA-FLORESTAL',6.4,'#f3efe2',.5,larg=55,l=62);no_capo(T,f,l,a,235.5)
    na_porta(T,brasao(l=34,a=39.5),34,39.5,46,88)
    f,l,a=letra('GUARDA-FLORESTAL',7.6,'#f3efe2',1.4);na_cacamba(T,f,l,a,-176,120.5)
    f,l,a=letra('GUARDA-FLORESTAL',8.4,'#f3efe2',1.6);na_tampa(T,f,l,a,78.5);return T
TETO=((Z>172)&(NZ>.3)&(X<75))|((Z>182)&(X<72)&(X>-92))
def teto(T,cor,meio=66.3): T.cor(cor,borda(meio-AY,.3)*TETO)
class _sub:
    """troca os pontos globais por uma amostra, para testar sementes rápido"""
    def __init__(s,n): s.i=np.random.default_rng(3).integers(0,len(P0['P']),n)
    def __enter__(s): _poe(s.i)
    def __exit__(s,*a): _poe(None)
import tinta as _t
P0=dict(P=P,Nn=Nn,esp=esp)
def _poe(i):
    g=globals()
    for q in(g,_t.__dict__):
        p,n,e=(P0['P'],P0['Nn'],P0['esp']) if i is None else (P0['P'][i],P0['Nn'][i],P0['esp'][i])
        q.update(P=p,Nn=n,esp=e,X=p[:,0],Y=p[:,1],Z=p[:,2],AY=np.abs(p[:,1]),NX=n[:,0],NY=n[:,1],NZ=n[:,2])
def camo_idx(cob,esc,semente,est,t1,t2):
    w=[ruido_sim(1/52,2,.5,semente+70+i*7) for i in range(3)];f=[ruido_sim(1/15,2,.5,semente+170+i*7) for i in range(3)]
    Q=P+np.stack(w,1)*t1+np.stack(f,1)*t2;v=np.random.default_rng(1).integers(0,len(P),min(len(P),150000));c=np.zeros(len(P),'u1')
    for i,q in enumerate(cob):
        n=ruido_sim(esc*(1+.22*i),3,.42,semente+11*i,est,Q);c[n>np.quantile(n[v],1-q)]=i+1
    return c
def melhor_semente(cob,esc,est,t1,t2,ini=1,n=60):
    alvo=[];r=1
    for q in cob[::-1]: alvo.append(q*r);r*=1-q
    alvo=np.array([r]+alvo[::-1]);best=(9,0)
    with _sub(60000):
        R=[(X>105)&(X<215)&(AY>80),(X>45)&(X<105)&(Z<125)&(AY>80),(X>-15)&(X<45)&(Z<125)&(AY>80),(X>-60)&(X<-15)&(Z<125)&(AY>80),(X>-100)&(X<-60)&(AY>80),(X<-100)&(X>-190)&(AY>80),(X<-190)&(AY>75),(X>195)&(AY<55)&(NZ>.5),(X>140)&(AY>35)&(NZ>.5)&(Y<0),(X>140)&(AY>35)&(NZ>.5)&(Y>0)]
        for s in range(ini*1000,ini*1000+n*300,300):
            c=camo_idx(cob,esc,s,est,t1,t2);e=max(np.abs(np.bincount(c[m],minlength=len(alvo))/m.sum()-alvo).max() for m in R)
            if e<best[0]: best=(e,s)
    print('semente',best);return best[1]
def camo(cores,cob,esc=1/62,est=(.55,1.0,1.15),t1=26,t2=2.2,ini=1,semente=None):
    s=semente or melhor_semente(cob,esc,est,t1,t2,ini);c=camo_idx(cob,esc,s,est,t1,t2);T=Tela(cores[0]);T.c=np.stack([hexc(k) for k in cores])[c];T.idx=c;return T
def safari():
    T=camo(('#8c815c','#47532f','#573f2a','#1e1f1a'),(.50,.33,.21));teto(T,'#1b1c19');return T
S=Z-AY                                   # "desenrola" a chapa: contínuo na dobra entre lado, capô e teto
CAPO=(~esp)&(NZ>.3)&(X>104)&(AY<92)&(Z>108)
def deserto():
    T=camo(('#c2a77c','#9c7a50','#d9c7a2','#5b4631'),(.46,.24,.13),esc=1/58,est=(.30,1.0,1.35),t1=20,t2=2.6,ini=3);teto(T,'#c2a77c');return T
def neve():
    T=camo(('#e6e9ea','#b9c0c5','#f3f5f5','#4c5459'),(.40,.22,.14),esc=1/52,est=(.5,1.0,1.2),t1=30,t2=3.4,ini=7);teto(T,'#e9ecec');return T
def _folha(c,x,y,r,ang,cor,tipo,rng):
    c.save();c.translate(x,y);c.rotate(ang);c.scale(r,r)
    def forma():
        c.new_path()
        if tipo==0:      # carvalho
            c.move_to(0,.55);L=[(.10,.42),(.30,.40),(.16,.22),(.44,.12),(.20,-.02),(.42,-.22),(.17,-.28),(.26,-.46),(0,-.62)]
            pr=(0,.55)
            for i,(a,b) in enumerate(L): m=((pr[0]+a)/2+(.07 if i%2 else -.02),(pr[1]+b)/2);c.curve_to(*m,*m,a,b);pr=(a,b)
            for i,(a,b) in enumerate([(-a,b) for a,b in L[::-1]][1:]+[(0,.55)]): m=((pr[0]+a)/2-(.07 if i%2 else -.02),(pr[1]+b)/2);c.curve_to(*m,*m,a,b);pr=(a,b)
        elif tipo==1:    # faia
            c.move_to(0,.55);c.curve_to(.40,.30,.36,-.25,0,-.62);c.curve_to(-.36,-.25,-.40,.30,0,.55)
        else:            # bordo
            P_=[(0,.40),(.10,.22),(.38,.30),(.30,.14),(.58,-.06),(.40,-.10),(.44,-.34),(.22,-.20),(.18,-.36),(0,-.64)]
            for a,b in P_+[(-a,b) for a,b in P_[::-1]][1:]: c.line_to(a,b)
        c.close_path()
    c.save();c.translate(.05,.08);forma();c.set_source_rgba(0,0,0,.42);c.fill();c.restore()
    v=hexc(cor)/255;g=cairo.LinearGradient(-.45,-.4,.45,.4);k=rng.uniform(.85,1.12)
    for p,q in((0,1.20),(.49,1.0),(.52,.80),(1,.66)): g.add_color_stop_rgb(p,*[float(min(1,z*q*k)) for z in v])
    forma();c.set_source(g);c.fill()
    c.set_source_rgba(*[float(z*.42) for z in v],.75);c.set_line_width(.028);c.move_to(0,.78);c.line_to(0,-.56);c.stroke();c.set_line_width(.014)
    for t in(-.34,-.14,.06,.26):
        for d in(-1,1): c.move_to(0,t+.10);c.line_to(d*.27,t-.10);c.stroke()
    c.restore()
def _painel_mata(px=9):
    LA,AL=600,330;rng=np.random.default_rng(12)
    def d(c):
        rgb(c,'#2b2a1c');c.paint()
        for i in range(420):                      # fundo desfocado: capim e sombra
            x,y=rng.uniform(-LA/2,LA/2),rng.uniform(-AL/2,AL/2);rgb(c,rng.choice(['#3b3a22','#1f2016','#4a3a22','#33391f']),.55);c.save();c.translate(x,y);c.rotate(rng.uniform(-.5,.5));c.scale(rng.uniform(4,12),rng.uniform(14,38));c.arc(0,0,1,0,7);c.restore();c.fill()
        for i in range(150):                      # galhos
            x,y=rng.uniform(-LA/2,LA/2),rng.uniform(-AL/2,AL/2);a=rng.uniform(-.9,.9)+math.pi/2;co=rng.choice(['#6d5a40','#4b3b29','#83705a']);w=rng.uniform(.8,3.4)
            for tw,cc,o in((w*1.25,'#0f0e0a',.5),(w,co,1),(w*.35,'#a8957a',.45)):
                r2=np.random.default_rng(i);xx,yy,aa=x+o*.0,y+(.6 if cc=='#0f0e0a' else -.25*w if cc=='#a8957a' else 0),a;c.new_path();c.move_to(xx,yy);c.set_line_cap(cairo.LINE_CAP_ROUND)
                for k in range(9): aa+=r2.uniform(-.22,.22);xx+=math.cos(aa)*8;yy+=math.sin(aa)*8;c.line_to(xx,yy)
                rgb(c,cc,o);c.set_line_width(tw);c.stroke()
        cs=['#8a4b20','#a8642a','#c08a35','#5f6a33','#75783c','#6b3a1f','#93803f','#4c5a2f'];pr=np.array([.17,.15,.13,.17,.13,.09,.09,.07])
        for i in range(4200):
            x,y=rng.uniform(-LA/2,LA/2),rng.uniform(-AL/2,AL/2);f=i/4200;_folha(c,x,y,rng.uniform(8,12)+5*f*rng.random(),rng.uniform(0,6.28),rng.choice(cs,p=pr/pr.sum()),int(rng.choice([0,0,1,2])),rng) if rng.random()<.62 else None
    return fig(LA,AL,d,px=px),LA,AL
def outono():
    T=Tela('#3b3a22');f,l,a=_painel_mata()
    fr=np.abs(NX)>.72
    T.figura(f,-(X+15),-(S-70),l,a,~CAPO&~fr);T.figura(f,Y+120,-(Z-S.min()-180)*1.,l,a,fr&~CAPO);T.figura(f,Y-90,X-180,l,a,CAPO)
    teto(T,'#2b2a1d');return T
def expedicao():
    sand,graf,lar='#c9b083','#26292c','#e0661a'
    T=Tela(sand);k=.55;d=(X-(38+(Z-85)*k))/math.hypot(1,k)
    # curvas de nível, tom sobre tom
    n=ruido_sim(1/75,3,.45,77);f=np.abs(((n*9)%1)-.5)
    T.cor(graf,borda(d));T.cor('#3d4246',borda(d)*np.clip((f-.44)/.02,0,1));T.cor('#b89c6c',borda(-d-22)*np.clip((f-.445)/.02,0,1)*(X>-400))
    for a,b,cor in((3,11,lar),(14,17,graf),(19.5,20.6,lar)): T.cor(cor,borda(np.minimum(-d-a,b+d)))
    d2=(-(X+214)-(Z-90)*k)/math.hypot(1,k);T.cor(graf,borda(d2)*(X<-150));T.cor(lar,borda(np.minimum(-d2-2.4,7+d2))*(X<-150))
    teto(T,graf);cor=CAPO|((NZ>.3)&(X>104))
    f,l,a=letra('07',27,lar,1.0,'saira-condensed-latin-900-normal',l=60);no_capo(T,f,l,a,223)
    f,l,a=letra('EXPEDIÇÃO',8.4,graf,2.2);na_cacamba(T,f,l,a,-160,120.3)
    f,l,a=letra('07',21,lar,.6,'saira-condensed-latin-900-normal',l=40);T.figura(f,np.where(Y<0,-(X+241),X+241),-(Z-93),l,a,(np.abs(NY)>.3)&(X<-216)&(AY>70))
    f,l,a=letra('EXPEDIÇÃO  07',8.2,lar,1.8);na_tampa(T,f,l,a,78.5);return T
def boia(l=36):
    def d(c):
        r=l/2;rgb(c,'#ffffff');c.arc(0,0,r*.98,0,7);c.fill();rgb(c,'#8f1512');c.arc(0,0,r*.93,0,7);c.fill();rgb(c,'#ffffff');c.arc(0,0,r*.88,0,7);c.fill()
        for k in range(4):
            a=math.pi/4+k*math.pi/2;c.new_path();c.arc(0,0,r*.88,a-.36,a+.36);c.arc_negative(0,0,r*.58,a+.36,a-.36);c.close_path();rgb(c,'#c8221c');c.fill()
        rgb(c,'#8f1512');c.arc(0,0,r*.60,0,7);c.fill();c.new_path();c.arc(0,0,r*.56,0,7);c.clip();rgb(c,'#dfe9ee');c.paint()
        def poli(p,cor): rgb(c,cor);c.new_path();[c.line_to(x*r,y*r) for x,y in p];c.close_path();c.fill()
        poli([(-.7,.6),(-.7,.10),(-.34,-.18),(-.18,.0),(0,-.42),(.18,.0),(.34,-.18),(.7,.10),(.7,.6)],'#33485a');poli([(0,-.42),(-.095,-.195),(-.04,-.15),(0,-.20),(.04,-.15),(.095,-.195)],'#ffffff')
        for q in(-1,1): poli([(q*.34,-.18),(q*.27,-.10),(q*.33,-.07),(q*.40,-.08),(q*.42,-.12)],'#ffffff')
        poli([(-.7,.22),(.7,.22),(.7,.7),(-.7,.7)],'#c8221c');poli([(-.7,.22),(.7,.22),(.7,.25),(-.7,.25)],'#ffffff')
        w=.055;rgb(c,'#ffffff');c.rectangle(-w*r,.29*r,2*w*r,.22*r);c.fill();c.rectangle(-.11*r,.345*r,.22*r,.11*r);c.fill()
    return fig(l,l,d,px=20)
def resgate():
    ver,br,am='#b81c18','#f1f1ee','#e6e233'
    T=Tela(ver);k=.42
    lat=(X<112)
    # faixa refletiva baixa que vira três cortes atrás da cabine
    T.cor(br,borda(np.minimum(Z-50,64-Z))*lat*(X>-78));T.cor(am,borda(np.minimum(Z-54.5,59.5-Z))*lat*(X>-70))
    u=(X-(-62+(Z-57)*-k))/math.hypot(1,k)
    for a,b in((-17,0),(-27,-20),(-32.5,-30)): T.cor(br,borda(np.minimum(u-a,b-u))*(Z>50)*(X<60)*(X>-140))
    dm=capo_dome();fr=(X>120)&TOPO&(AY<62)&(Z>108);T.cor(br,borda(dm-1.5)*fr);T.cor(am,borda(np.minimum(-dm-1.0,3.2+dm))*fr)
    f,l,a=letra('RESGATE',12.5,ver,1.0,'barlow-condensed-latin-800-normal',larg=54,l=62);no_capo(T,f,l,a,222.5)
    na_porta(T,boia(36),36,36,44,91)
    f,l,a=letra('RESGATE',9.2,br,2.6,'barlow-condensed-latin-800-normal');na_cacamba(T,f,l,a,-188,120)
    # zebrado em V na tampa
    q=((AY*.9+Z)%22);T.cor(am,(borda(np.minimum(q,11-q)))*(ATRAS&(AY<90)&(Z<92)))
    teto(T,br);return T
def emblema_lago(l=36):
    def d(c):
        r=l/2;rgb(c,'#efe3c4');c.arc(0,0,r*.98,0,7);c.fill();rgb(c,'#123f4d');c.arc(0,0,r*.92,0,7);c.fill();rgb(c,'#e0a63c');c.arc(0,0,r*.885,0,7);c.fill();c.new_path();c.arc(0,0,r*.84,0,7);c.clip();rgb(c,'#efe3c4');c.paint()
        for i,(q,co) in enumerate(((.62,'#f0cf8a'),(.48,'#ecb657'),(.34,'#e0892f'))): rgb(c,co);c.arc(0,.02*r,q*r,0,7);c.fill()
        def poli(p,cor): rgb(c,cor);c.new_path();[c.line_to(x*r,y*r) for x,y in p];c.close_path();c.fill()
        poli([(-1,.12),(-.72,-.14),(-.55,.0),(-.30,-.30),(0,.08),(.30,-.30),(.55,.0),(.72,-.14),(1,.12)],'#2d6c7c')
        for x,h in((-.70,.40),(.70,.40),(-.50,.30),(.50,.30),(-.86,.34),(.86,.34)): pinheiro(c,x*r,.13*r,h*r,'#123f4d')
        poli([(-1,.12),(1,.12),(1,1),(-1,1)],'#1f6073')
        for i in range(6):
            y=.20+i*.115;w=.30+.10*(i%2)-.02*i;rgb(c,'#efe3c4' if i%2 else '#e0a63c');c.set_line_cap(cairo.LINE_CAP_ROUND);c.set_line_width(.035*r)
            for x0 in((0,) if i%2==0 else (-.42,.42)): c.move_to((x0-w/2)*r,y*r);c.curve_to((x0-w/4)*r,(y-.05)*r,(x0+w/4)*r,(y-.05)*r,(x0+w/2)*r,y*r);c.stroke()
    return fig(l,l,d,px=20)
def preto():
    T=Tela('#0b0c0d');n=ruido_sim(1/80,3,.45,31);f=np.abs(((n*8)%1)-.5)
    k=.55;d=(-(X+30)-(Z-85)*-k)/math.hypot(1,k)
    T.cor('#25282b',np.clip((f-.43)/.02,0,1)*suave((d+10)/60)*(X<60))
    ve='#c81e18';T.cor(ve,borda(np.minimum(Z-60.2,62.6-Z))*(X<112)*(X>-101)*(np.abs(NY)>.3))
    dm=capo_dome();fr=(X>120)&TOPO&(AY<62)&(Z>108);T.cor('#1a1c1e',borda(dm)*fr);T.cor(ve,borda(np.minimum(-dm-.8,2.0+dm))*fr)
    g=fig(26,26,lambda c:galhada(c,0,11,21,ve,.085),px=24);no_capo(T,g,26,26,219);return T
def lago():
    az,cr,ou,tu='#17505f','#ece0c3','#d99a34','#5fa3a6'
    T=Tela(az);t=suave((-38-X)/68);zc=87+33.5*t;e=1-.52*t;dz=33.5/68*1.5*4*t*(1-t)*.67;v=(Z-zc)/np.hypot(1,dz)
    for a,b,co in((-11,3,cr),(5,9.5,ou),(11.5,13.5,tu)): T.cor(co,borda(np.minimum(v/e-a,b-v/e)*e)*(X<112))
    dm=capo_dome();fr=(X>120)&TOPO&(AY<62)&(Z>108)
    for a,b,co in((-1,4,cr),(5.5,7.2,ou)): T.cor(co,borda(np.minimum(-dm-a,b+dm))*fr)
    na_porta(T,emblema_lago(37),37,37,44,87)
    f,l,a=letra('21',27,cr,1.0,'saira-condensed-latin-900-normal',l=60);no_capo(T,f,l,a,222)
    f,l,a=letra('21',21,cr,.6,'saira-condensed-latin-900-normal',l=40);T.figura(f,np.where(Y<0,-(X+241),X+241),-(Z-92),l,a,(np.abs(NY)>.3)&(X<-216)&(AY>70))
    f,l,a=letra('LAGO AZUL',8.4,cr,2.4);na_tampa(T,f,l,a,78.5);teto(T,cr);return T
def _listras(px=7):
    """listras de tigre: nascem no dorso, engrossam no ombro, abrem em dois e somem em ponta; outras sobem da barriga"""
    LA,AL=600,360;rng=np.random.default_rng(21)
    def fita(c,pts,w):
        # contorno suave com fiapos, por baixo da ponta
        p=np.array(pts);d=np.gradient(p,axis=0);n=np.stack([-d[:,1],d[:,0]],1);n/=np.linalg.norm(n,axis=1)[:,None]
        e,f=p+n*w[:,None]/2,p-n*w[:,None]/2;c.new_path()
        for q in e: c.line_to(*q)
        for q in f[::-1]: c.line_to(*q)
        c.close_path();c.fill()
    def ris(c,x0,s0,s1,w0,pend,fork=0,ini=.35):
        n=90;t=np.linspace(0,1,n);r=rng.uniform(0,6.28,6)
        x=x0+pend*t**1.4+4.2*np.sin(t*3.2+r[0])*t+1.6*np.sin(t*8+r[1])+.5*np.sin(t*23+r[2])
        g=ini+(1-ini)*np.clip(t/.32,0,1)**.8;w=w0*g*np.clip(1-t,0,1)**.62*(1+.16*np.sin(t*11+r[3])+.07*np.sin(t*37+r[4]))+.05
        y=-(s0+(s1-s0)*t-70);P_=np.stack([x,y],1);fita(c,P_,w)
        if fork:
            i=int(n*rng.uniform(.30,.45));m=n-i;u=np.linspace(0,1,m);sg=rng.choice([-1,1]);x2=x[i]+sg*(w0*.95*np.sin(np.minimum(u*2.2,1.57))+3*u);y2=y[i]+(y[-1]-y[i])*u*rng.uniform(.7,1.05)
            fita(c,np.stack([x2,y2],1),w[i]*.72*(1-u)**.6*np.clip(.5+u*4,0,1)+.05)
    def d(c):
        rgb(c,'#15110d');x=-290.
        while x<290:
            w=rng.uniform(8.5,14);p=rng.uniform(-14,4)
            cp=x<-122                     # frente: no capô as listras saem do meio e as do para-lama nascem em ponta
            if cp: ris(c,x,131,rng.uniform(72,88),w*1.05,p*.8,rng.random()<.5,.75);ris(c,x+rng.uniform(8,13),rng.uniform(80,96),rng.uniform(-20,0),w,p,rng.random()<.6,.02)
            else: ris(c,x,200,95,w*.9,p*.6,rng.random()<.6);ris(c,x+rng.uniform(-3,3),62,rng.uniform(-26,-4),w,p,rng.random()<.65,.55)
            ris(c,x+rng.uniform(9,13),-66,rng.uniform(-24,-6),rng.uniform(7,11),-p*.7,rng.random()<.35,.8)
            if rng.random()<.7 and not cp: ris(c,x+rng.uniform(9,13),60,rng.uniform(22,38),rng.uniform(4,6.5),p*.4,0,.6);ris(c,x+rng.uniform(9,13),190,rng.uniform(140,160),rng.uniform(4,6.5),p*.4,0,.6)
            x+=rng.uniform(21,29)
    return fig(LA,AL,d,px=px),LA,AL
def tigre():
    T=Tela('#dd7a1c');T.cor('#bf5a10',suave((S-10)/70)*.75);T.cor('#eeb45e',suave((-22-S)/26)*.85);T.cor('#f3e3c6',suave((-40-S)/14)*.9)
    f,l,a=_listras();fr=(np.abs(NX)>.72)&((X>235)|(X<-240))
    T.figura(f,-(X+15),-(S-70),l,a,~fr);T.figura(f,(AY-30)*1.,-(Z-145),l,a,fr);return T
