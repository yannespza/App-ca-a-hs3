import sys, json, numpy as np, networkx as nx
from PIL import Image
from scipy import ndimage as nd
from skimage.morphology import skeletonize, remove_small_objects
Image.MAX_IMAGE_PIXELS=None
png, meta, out = sys.argv[1:4]
info=json.load(open(meta)); N=info['pixels']; W=info['tamanho_mundo']
a=np.asarray(Image.open(png).convert('RGB')).astype(np.int16)
r,g,b=a[...,0],a[...,1],a[...,2]
k = N/8192
red=(r>100)&(g<50)&(b<45)&(r-g>70)
ora=(r>190)&(g>55)&(g<130)&(b<50)
mx=np.maximum(np.maximum(r,g),b); mn=np.minimum(np.minimum(r,g),b)
sat=(mx-mn)/np.maximum(mx,1)
tan=(r>g+22)&(g>b+22)&(mx>85)&~ora&~red
lum=(r+g+b)//3
med=nd.uniform_filter(lum.astype(np.float32), size=int(15*max(k,0.5)))
tan&=(lum-med)>12      # mais claro que o entorno: linha, não terreno
op=max(3,int(round(7*k))) 
area=nd.binary_dilation(nd.binary_opening(tan, structure=np.ones((op,op))), iterations=2)
tan&=~area
# regiões com textura clara demais (floresta do Texas): sem trilha confiável, só estradas
dens=nd.uniform_filter(tan.astype(np.float32), size=int(81*k)+1)
tan&=dens<0.09
water=(b>r+30)&(b>g+20)
main=red|ora
main=nd.binary_closing(main, iterations=2)
main=remove_small_objects(main, int(200*k*k))
tan=nd.binary_closing(tan, iterations=1)
tan=remove_small_objects(tan, int(300*k*k))   # tira os cacos
roads=main|tan
sk=skeletonize(roads)
cell=W/N   # cm por pixel
ys,xs=np.nonzero(sk)
idx={ (y,x):i for i,(y,x) in enumerate(zip(ys,xs)) }
G=nx.Graph()
kind=np.where(main[ys,xs],0,1)
for i,(y,x) in enumerate(zip(ys,xs)):
    G.add_node(i)
    for dy,dx in ((0,1),(1,0),(1,1),(1,-1)):
        j=idx.get((y+dy,x+dx))
        if j is not None:
            d=(dx*dx+dy*dy)**.5*cell
            f=1.0 if (kind[i]==0 and kind[j]==0) else 1.6
            G.add_edge(i,j,w=d*f,d=d)
# drop tiny components
for c in list(nx.connected_components(G)):
    if len(c) < 25*k*4: G.remove_nodes_from(c)
# gap bridging from endpoints: connect to nearest node of ANOTHER component (or far along same) within R
from scipy.spatial import cKDTree
nodes=np.array(list(G.nodes)); P=np.stack([xs[nodes],ys[nodes]],1).astype(float)
tree=cKDTree(P); pos={n:i for i,n in enumerate(nodes)}
comp={}
for ci,c in enumerate(nx.connected_components(G)):
    for n in c: comp[n]=ci
def direcao(n):
    # vetor saindo da ponta: da posição 10 passos para dentro até a ponta
    prev=None; cur=n
    for _ in range(10):
        nb=[q for q in G.neighbors(cur) if q!=prev]
        if not nb: break
        prev,cur=cur,nb[0]
    v=P[pos[n]]-P[pos[cur]]; L=np.hypot(*v)
    return v/L if L>0 else None
def agua(p0,p1):
    t=np.linspace(0,1,max(2,int(np.hypot(*(p1-p0)))))
    return water[(p0[1]+(p1[1]-p0[1])*t).astype(int),(p0[0]+(p1[0]-p0[0])*t).astype(int)].mean()>0.5
ends=[n for n in G.nodes if G.degree(n)==1]
endset=set(ends)
R1=60*100/cell; R2=250*100/cell
added=0
for n in ends:
    p=P[pos[n]]; dv=direcao(n)
    best=None
    for j in tree.query_ball_point(p, R2):
        m=nodes[j]
        if m==n: continue
        v=P[j]-p; dd=np.hypot(*v)
        if dd>R1:
            # longe: só ponta com ponta, seguindo a direção (ponte, trecho apagado)
            if m not in endset or dv is None or np.dot(v/dd,dv)<0.8: continue
            dm=direcao(m)
            if dm is None or np.dot(-v/dd,dm)<0.6: continue
        if comp[m]==comp[n]:
            try:
                if nx.shortest_path_length(G,n,m,weight='d') < 3*dd*cell+3000: continue
            except nx.NetworkXNoPath: pass
        if best is None or dd<best[0]: best=(dd,m,j)
    if best:
        if agua(p,P[best[2]]) and best[0]<=R1: continue
        d=best[0]*cell
        G.add_edge(n,best[1],w=d*(1.5 if best[0]>R1 else 4),d=d); added+=1
# keep largest components only (>=1 km)
keep=[c for c in nx.connected_components(G) if sum(G.edges[e]['d'] for e in G.subgraph(c).edges)>100000]
G=G.subgraph(set().union(*keep)).copy()
# simplify: contract degree-2 chains, keep polyline
def wc(n): return (float(xs[n])+0.5)/N*W - W/2, (float(ys[n])+0.5)/N*W - W/2
keyn=[n for n in G.nodes if G.degree(n)!=2]
seen=set(); E=[]
for s in keyn:
    for nb in G.neighbors(s):
        if (s,nb) in seen: continue
        path=[s,nb]; w=G.edges[s,nb]['w']; prev=s; cur=nb
        while G.degree(cur)==2:
            nxt=[q for q in G.neighbors(cur) if q!=prev][0]
            w+=G.edges[cur,nxt]['w']; path.append(nxt); prev,cur=cur,nxt
        seen.add((path[-1],path[-2])); seen.add((s,nb))
        E.append((path,w))
# polyline decimation (Douglas-Peucker-ish: every 4th point)
idn={}; NODES=[]
def nid(n):
    if n not in idn: idn[n]=len(NODES); NODES.append([round(v) for v in wc(n)])
    return idn[n]
EDGES=[]
for path,w in E:
    if path[0]==path[-1] and len(path)<4: continue
    pts=[wc(n) for n in path[1:-1]][::4]
    EDGES.append([nid(path[0]),nid(path[-1]),round(w), [[round(x),round(y)] for x,y in pts]])
json.dump({"v":1,"mapa":info['nivel'],"nos":NODES,"arestas":EDGES},open(out,'w'),separators=(',',':'))
print(info['nivel'], 'nos',len(NODES),'arestas',len(EDGES),'pontes',added, 'kb', len(open(out).read())//1024)
np.save(out+'.main.npy', main); np.save(out+'.tan.npy', tan)
