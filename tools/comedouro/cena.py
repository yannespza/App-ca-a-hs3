# Tambor de grãos: cena de apresentação (modelos feitos aqui, não são os do jogo)
import os, bpy, math, random, sys, numpy as np
from mathutils import Vector, Matrix, noise
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
def novo(nome, v, f, mat=None, liso=False):
    m = bpy.data.meshes.new(nome); m.from_pydata(v, [], f); m.update()
    o = bpy.data.objects.new(nome, m); S.collection.objects.link(o)
    if mat: m.materials.append(mat)
    if liso:
        for p in m.polygons: p.use_smooth = True
    return o
def chanfro(o, w, s=2):
    b = o.modifiers.new('b', 'BEVEL'); b.width = w; b.segments = s; b.limit_method = 'ANGLE'; return o
def material(nome, cor, cor2, esc=6, rug=.8, met=0, relevo=.3, estica=(1,1,1), corte=(.35,.65), coord='Object'):
    m = bpy.data.materials.new(nome); m.use_nodes = True; T = m.node_tree; N = T.nodes.new; L = T.links.new
    b = T.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = rug; b.inputs['Metallic'].default_value = met
    c = N('ShaderNodeTexCoord'); mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = estica; L(c.outputs[coord], mp.inputs[0])
    n = N('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = esc; n.inputs['Detail'].default_value = 10; n.inputs['Roughness'].default_value = .65; L(mp.outputs[0], n.inputs['Vector'])
    r = N('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = corte[0]; r.color_ramp.elements[1].position = corte[1]
    r.color_ramp.elements[0].color = (*cor, 1); r.color_ramp.elements[1].color = (*cor2, 1); L(n.outputs[0], r.inputs[0]); L(r.outputs[0], b.inputs['Base Color'])
    n2 = N('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = esc*6; n2.inputs['Detail'].default_value = 6; L(mp.outputs[0], n2.inputs['Vector'])
    bp = N('ShaderNodeBump'); bp.inputs['Strength'].default_value = relevo; bp.inputs['Distance'].default_value = .01; L(n2.outputs[0], bp.inputs['Height']); L(bp.outputs[0], b.inputs['Normal'])
    return m
MADEIRA = material('madeira', (.075,.048,.03), (.27,.19,.125), 5, .85, 0, .7, (5,5,.35))
TABUA = material('tabua', (.12,.08,.05), (.36,.27,.18), 5, .85, 0, .6, (.5,6,6))
TINTA = material('tinta', (.045,.085,.06), (.075,.13,.09), 3, .5, .1, .15)
SACO = material('saco', (.30,.215,.12), (.50,.385,.235), 9, .95, 0, .5)
PALHA = material('palha', (.50,.34,.10), (.88,.68,.30), 14, .8, 0, .2)
BALDE = material('balde', (.22,.23,.24), (.48,.49,.50), 5, .38, .9, .15)
CORDA = material('corda', (.25,.17,.08), (.45,.33,.18), 40, .9, 0, .6)
TERRA = material('terra', (.075,.052,.032), (.20,.145,.09), 3, 1, 0, .8)
# ferrugem por cima da tinta do barril
def ferrugem(m):
    T = m.node_tree; N = T.nodes.new; L = T.links.new; b = T.nodes['Principled BSDF']; base = b.inputs['Base Color'].links[0].from_socket
    c = N('ShaderNodeTexCoord'); n = N('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 5.5; n.inputs['Detail'].default_value = 13; n.inputs['Roughness'].default_value = .72; L(c.outputs['Object'], n.inputs['Vector'])
    s = N('ShaderNodeSeparateXYZ'); L(c.outputs['Object'], s.inputs[0]); a = N('ShaderNodeMath'); a.operation = 'ABSOLUTE'; L(s.outputs['Z'], a.inputs[0])
    p = N('ShaderNodeMath'); p.operation = 'MULTIPLY_ADD'; p.inputs[1].default_value = .32; L(a.outputs[0], p.inputs[0]); L(n.outputs[0], p.inputs[2])
    r = N('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .60; r.color_ramp.elements[1].position = .67; L(p.outputs[0], r.inputs[0])
    n3 = N('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 30; n3.inputs['Detail'].default_value = 8; L(c.outputs['Object'], n3.inputs['Vector'])
    r3 = N('ShaderNodeValToRGB'); r3.color_ramp.elements[0].color = (.07,.022,.010,1); r3.color_ramp.elements[1].color = (.30,.105,.035,1); r3.color_ramp.elements[0].position=.3; r3.color_ramp.elements[1].position=.7; L(n3.outputs[0], r3.inputs[0])
    x = N('ShaderNodeMix'); x.data_type = 'RGBA'; L(r.outputs[0], x.inputs[0]); L(base, x.inputs[6]); L(r3.outputs[0], x.inputs[7]); L(x.outputs[2], b.inputs['Base Color'])
    g = N('ShaderNodeMapRange'); L(r.outputs[0], g.inputs[0]); g.inputs[3].default_value = .42; g.inputs[4].default_value = .92; L(g.outputs[0], b.inputs['Roughness'])
ferrugem(TINTA)
def h(x, y):      # relevo do chão
    r = math.hypot(x, y)
    return .10*noise.noise(Vector((x*.35, y*.35, 0)))*min(1, r/2.2) + .02*noise.noise(Vector((x*2.2, y*2.2, 3))) + max(0, r-16)**1.3*.03
def torno(nome, perfil, mat, n=72):
    v, f = [], []
    for r, z in perfil:
        for i in range(n): a = 2*math.pi*i/n; v.append((r*math.cos(a), r*math.sin(a), z))
    for j in range(len(perfil)-1):
        for i in range(n): f.append((j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i))
    return novo(nome, v, f, mat, True)
def caixa(nome, dx, dy, dz, mat, seg=1, torto=0):
    v, f = [], []
    for k in range(seg+1):
        z = dz*(k/seg-.5)
        for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1)): v.append((dx/2*sx+random.uniform(-torto,torto), dy/2*sy+random.uniform(-torto,torto), z))
    f.append((3,2,1,0)); t = seg*4; f.append((t,t+1,t+2,t+3))
    for k in range(seg):
        for i in range(4): f.append((k*4+i, k*4+(i+1)%4, k*4+4+(i+1)%4, k*4+4+i))
    return chanfro(novo(nome, v, f, mat), min(dx,dy,dz)*.09)
# ---------------- tambor: 58 x 88 cm sobre estrado a 1,30 m
ALT = 1.30
pe = []
for i, (sx, sy) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1))):
    o = caixa(f'mourao{i}', .115, .115, 1.62, MADEIRA, 9, .006)
    topo = Vector((.46*sx, .38*sy, ALT-.02)); base = Vector((.62*sx, .54*sy, -.28)); d = topo-base
    o.matrix_world = Matrix.Translation((topo+base)/2) @ d.to_track_quat('Z','Y').to_matrix().to_4x4() @ Matrix.Rotation(random.uniform(-.1,.1),4,'Z')
for i in range(3): o = caixa(f'trav{i}', .095, 1.02, .095, TABUA, 3, .003); o.location = (-.5+.5*i, 0, ALT+.045)
for i in range(7): o = caixa(f'tab{i}', 1.18, .115, .022, TABUA, 1, .002); o.location = (random.uniform(-.008,.008), -.45+.15*i, ALT+.105); o.rotation_euler.z = random.uniform(-.012,.012)
for i in range(3): o = caixa(f'tabb{i}', 1.18, .115, .022, TABUA, 1, .002); o.location = (0, -.45+.45*i, ALT-.012)
R = .29; H = .88
p = [(0,-H/2+.012),(R-.02,-H/2+.012),(R-.012,-H/2-.0),(R+.006,-H/2),(R+.008,-H/2+.014),(R,-H/2+.022)]
for z0 in (-H/6, H/6):
    p += [(R,z0-.028),(R+.004,z0-.016),(R+.013,z0-.006),(R+.013,z0+.006),(R+.004,z0+.016),(R,z0+.028)]
p.insert(6,(R,-.30)); p += [(R,.30),(R,H/2-.022),(R+.008,H/2-.014),(R+.006,H/2),(R-.012,H/2),(R-.018,H/2-.014),(0,H/2-.014)]
b = torno('barril', p, TINTA, 96); b.location = (0,0,ALT+.118+H/2); b.rotation_euler.z = 2.2
t = torno('bujao', [(0,.018),(.03,.018),(.034,.012),(.034,0)], BALDE, 24); t.location = (-.12,-.13,ALT+.118+H-.014)
# sacos de trigo
def saco(nome, pos, rot, L_=.74, W=.42, T_=.20):
    v, f = [], []; nu, nv = 60, 32; sd = random.random()*50
    for i in range(nu+1):
        u = i/nu*2-1; e = (1-abs(u)**5)**.5 if abs(u)<1 else 0; e = max(e,.20)
        for j in range(nv):
            a = 2*math.pi*j/nv; c, s = math.cos(a), math.sin(a)
            y = W/2*(1 if c>0 else -1)*abs(c)**.75*(.86+.14*e); z = T_/2*(1 if s>0 else -1)*abs(s)**.8*e
            q = Vector((u*L_/2*3+sd, y*7, z*7)); w = noise.noise(q)*.022 + noise.noise(q*2.6)*.010
            z = z + w*(1 if z>0 else .25); v.append((u*L_/2 + .012*noise.noise(q*1.5), y+w*.6, max(z,-T_/2*.72)))
    for i in range(nu):
        for j in range(nv): f.append((i*nv+j, (i+1)*nv+j, (i+1)*nv+(j+1)%nv, i*nv+(j+1)%nv))
    f.append(tuple(range(nv))); f.append(tuple(reversed(range(nu*nv,(nu+1)*nv))))
    o = novo(nome, v, f, SACO, True); o.location = pos; o.rotation_euler = rot; return o
saco('saco1', (1.12,-.52,h(1.12,-.52)+.065), (0,.02,.45)); saco('saco2', (1.20,-.08,h(1.2,-.08)+.07), (.02,0,.10)); saco('saco3', (1.15,-.33,h(1.15,-.3)+.235), (.05,-.05,.9), .70,.40,.19)
# balde embaixo
bl = torno('balde', [(0,.004),(.105,.004),(.112,0),(.14,.25),(.148,.256),(.148,.264),(.136,.262),(.110,.02),(0,.02)], BALDE, 56); bl.location = (-.93,-.60,h(-.93,-.6)+.01); bl.rotation_euler = (.03,.04,0)
# grãos: montinho e soltos em volta
def monte(r): return .15*math.exp(-(r/.36)**2)
from bpy import data as _d
bm=__import__('bmesh').new(); __import__('bmesh').ops.create_icosphere(bm, subdivisions=1, radius=1); GV=[tuple(q.co) for q in bm.verts]; GF=[[q.index for q in f_.verts] for f_ in bm.faces]; bm.free()
v, f = [], []
def grao_em(x, y, z):
    k=len(v); s_=random.uniform(.85,1.15); m=Matrix.Rotation(random.uniform(0,6.283),3,'Z') @ Matrix.Rotation(random.gauss(0,.5),3,'X') @ Matrix.Rotation(random.gauss(0,.4),3,'Y')
    for p_ in GV:
        q=m @ Vector((p_[0]*.0066*s_*(1-.18*p_[0]), p_[1]*.0050*s_, p_[2]*.0032*s_)); v.append((x+q.x,y+q.y,z+q.z))
    f.extend([[i+k for i in t_] for t_ in GF])
for _ in range(30000):                       # o monte, coberto
    r=.66*math.sqrt(random.random()); a=random.uniform(0,6.283); x,y=r*math.cos(a),r*math.sin(a)*.95
    if r>.44 and random.random()<(r-.44)/.22: continue
    grao_em(x,y,h(x,y)+monte(r)+random.uniform(.001,.007))
for _ in range(4200):                        # soltos
    r=.5+abs(random.gauss(0,.30)); a=random.uniform(0,6.283); x,y=r*math.cos(a),r*math.sin(a); grao_em(x,y,h(x,y)+monte(r)+.004)
GRAO=material('grao',(.50,.235,.025),(.86,.53,.10),90,.42,0,.05,corte=(.30,.70)); novo('graos',v,f,GRAO,True)
# chão
N = 300; v, f = [], []
for i in range(N+1):
    for j in range(N+1):
        a = (i/N*2-1); c = (j/N*2-1); x = 60*a*abs(a)**1.4; y = 60*c*abs(c)**1.4; z = h(x,y)+(monte(math.hypot(x,y))*1.0 if math.hypot(x,y)<1.5 else 0); v.append((x,y,z))
for i in range(N):
    for j in range(N): f.append((i*(N+1)+j,(i+1)*(N+1)+j,(i+1)*(N+1)+j+1,i*(N+1)+j+1))
novo('chao', v, f, TERRA, True)
T=TERRA.node_tree; N_=T.nodes.new; L=T.links.new; b=T.nodes['Principled BSDF']; base=b.inputs['Base Color'].links[0].from_socket
g=N_('ShaderNodeNewGeometry'); ln=N_('ShaderNodeVectorMath'); ln.operation='LENGTH'; L(g.outputs['Position'],ln.inputs[0]); mr=N_('ShaderNodeMapRange'); mr.inputs[1].default_value=6; mr.inputs[2].default_value=15; L(ln.outputs['Value'],mr.inputs[0])
nz=N_('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=1.6; nz.inputs['Detail'].default_value=12; L(g.outputs['Position'],nz.inputs['Vector']); rr=N_('ShaderNodeValToRGB'); rr.color_ramp.elements[0].position=.35; rr.color_ramp.elements[1].position=.65; rr.color_ramp.elements[0].color=(.15,.135,.05,1); rr.color_ramp.elements[1].color=(.40,.32,.15,1); L(nz.outputs[0],rr.inputs[0])
x=N_('ShaderNodeMix'); x.data_type='RGBA'; L(mr.outputs[0],x.inputs[0]); L(base,x.inputs[6]); L(rr.outputs[0],x.inputs[7]); L(x.outputs[2],b.inputs['Base Color'])
# capim: touceiras instanciadas
def capim(nome, cor, cor2, alt, nl):
    m = bpy.data.materials.new(nome); m.use_nodes=True; T=m.node_tree; b=T.nodes['Principled BSDF']; o=T.nodes.new('ShaderNodeObjectInfo'); r=T.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color=(*cor,1); r.color_ramp.elements[1].color=(*cor2,1); T.links.new(o.outputs['Random'], r.inputs[0]); T.links.new(r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value=.7; b.inputs['Transmission Weight'].default_value=0; b.inputs['Subsurface Weight'].default_value=.0
    v,f=[],[]
    for _ in range(nl):
        a=random.uniform(0,6.283); x,y=random.gauss(0,.05),random.gauss(0,.05); H_=alt*random.uniform(.45,1); q=random.uniform(.1,.55)*H_; w=random.uniform(.0022,.0042); k=len(v)
        for s in range(5):
            t=s/4; cx=x+math.cos(a)*q*t*t; cy=y+math.sin(a)*q*t*t; ww=w*(1-t*.92); v += [(cx-math.sin(a)*ww,cy+math.cos(a)*ww,H_*t*(1-.18*t)),(cx+math.sin(a)*ww,cy-math.cos(a)*ww,H_*t*(1-.18*t))]
        for s in range(4): f.append((k+2*s,k+2*s+1,k+2*s+3,k+2*s+2))
    me=bpy.data.meshes.new(nome); me.from_pydata(v,[],f); me.materials.append(m); return me
C=[capim('seco',(.38,.29,.12),(.55,.44,.21),.42,46),capim('verde',(.10,.135,.035),(.21,.23,.07),.32,46),capim('baixo',(.24,.21,.08),(.40,.33,.14),.17,54)]
cont=0
while cont<21000:
    a=random.uniform(0,6.283); r=abs(random.gauss(0,1))**1.0*10; x,y=r*math.cos(a),r*math.sin(a)
    d=math.hypot(x,y*1.05); dens=noise.noise(Vector((x*.55,y*.55,9)))
    if d<1.25 and random.random()>(d/1.25)**5*.5: continue
    if math.hypot(x-1.15,y+.3)<.55 or math.hypot(x+.93,y+.6)<.2: continue
    if dens<-.18 and random.random()<.8: continue
    me=C[2] if d<1.9 and random.random()<.75 else random.choices(C,(.45,.25,.3))[0]
    o=bpy.data.objects.new('c',me); o.location=(x,y,h(x,y)-.01); e=random.uniform(.7,1.35); o.scale=(e,e,e*random.uniform(.8,1.15)); o.rotation_euler=(random.uniform(-.12,.12),random.uniform(-.12,.12),random.uniform(0,6.28)); S.collection.objects.link(o); cont+=1
# pinheiros ao fundo
AG=material('agulha',(.030,.055,.026),(.085,.130,.055),3,.9,0,0); TR=material('tronco',(.06,.04,.03),(.16,.11,.08),5,.95,0,.6,(4,4,.5))
def pinheiro(sd):
    rnd=random.Random(sd); v,f=[],[]; A=1.0
    for z_ in np.linspace(.14,.99,58):
        comp=.21*(1-z_)**.85+.012
        for _ in range(int(9+8*(1-z_))):
            a=rnd.uniform(0,6.283); c=comp*rnd.uniform(.65,1.12); dr=Vector((math.cos(a),math.sin(a),-.28+rnd.uniform(-.1,.12))); la=Vector((-math.sin(a),math.cos(a),0))
            for s in range(11):
                t=(s+1)/11; o=Vector((0,0,z_))+dr*c*t
                for sg in (-1,1):
                    d=(la*sg+dr*.8+Vector((0,0,rnd.uniform(-.4,.25))))*c*.27*(1.15-t*.8); w=dr*.0065; k=len(v); v+= [o-w,o+w,o+d]; f.append((k,k+1,k+2))
    me=bpy.data.meshes.new('pin'); me.from_pydata([tuple(q) for q in v],[],f); me.materials.append(AG); return me
P=[pinheiro(s) for s in range(3)]
tp=torno('tr',[(.014,0),(.010,.5),(.002,1)],TR,10); tm=tp.data; bpy.data.objects.remove(tp)
rnd=random.Random(3)
for i in range(210):
    a=rnd.uniform(.12,math.pi-.12)+0; r=rnd.uniform(34,58); x,y=r*math.cos(a),r*math.sin(a)
    al=rnd.uniform(7,14); rz=rnd.uniform(0,6.28)
    for me in (P[i%3],tm):
        o=bpy.data.objects.new('p',me); o.location=(x,y,h(x,y)-.2); o.scale=(al*1.05,al*1.05,al); o.rotation_euler.z=rz; S.collection.objects.link(o)
# luz: fim de tarde
W=bpy.data.worlds.new('w'); S.world=W; W.use_nodes=True; T=W.node_tree; sk=T.nodes.new('ShaderNodeTexSky')
tipos=[e.identifier for e in sk.bl_rna.properties['sky_type'].enum_items]; print(tipos)
sk.sky_type='MULTIPLE_SCATTERING' if 'MULTIPLE_SCATTERING' in tipos else tipos[0]
sk.sun_elevation=math.radians(17); sk.sun_rotation=math.radians(218); sk.sun_disc=False
T.links.new(sk.outputs[0],T.nodes['Background'].inputs[0]); T.nodes['Background'].inputs[1].default_value=.17
l=bpy.data.lights.new('sol','SUN'); l.energy=4.2; l.angle=.012; l.color=(1,.80,.56); lo=bpy.data.objects.new('sol',l); S.collection.objects.link(lo); lo.rotation_euler=Vector((.75,.62,-.36)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); S.collection.objects.link(co); S.camera=co
def foto(nome, pos, alvo, lente, w, he, am, fs=3.2):
    co.location=pos; d=Vector(alvo)-Vector(pos); co.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); cam.lens=lente; cam.dof.use_dof=True; cam.dof.focus_distance=d.length; cam.dof.aperture_fstop=fs
    S.render.engine='CYCLES'; S.cycles.samples=am; S.cycles.use_adaptive_sampling=True; S.cycles.adaptive_threshold=.03; S.cycles.max_bounces=5; S.cycles.use_denoising=True
    try: S.cycles.denoiser='OPENIMAGEDENOISE'
    except Exception: S.cycles.use_denoising=False
    S.render.resolution_x=w; S.render.resolution_y=he; S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.view_settings.exposure=.35
    S.render.image_settings.file_format='PNG'; S.render.filepath=os.path.join(os.getcwd(),nome); bpy.ops.render.render(write_still=True)
if __name__=='__main__':
    q=sys.argv[1]; w,he,am=[int(x) for x in sys.argv[2].split('x')]
    V={'frente':((-2.9,-4.5,1.45),(.16,.0,1.16),40),'graos':((-1.55,-2.75,1.18),(.10,-.02,.42),35)}
    foto(q+'.png',*V[q],w,he,am)
