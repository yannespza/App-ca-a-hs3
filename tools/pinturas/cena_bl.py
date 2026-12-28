import bpy,numpy as np,math,sys,os
from mathutils import Vector,Matrix
import carro3d as c3
D=os.getcwd()+'/'
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
def img(p,cor=True):
    i=bpy.data.images.load(D+p,check_existing=True); i.colorspace_settings.name='sRGB' if cor else 'Non-Color'; return i
def mat(nome,bc=None,cor=(.03,.03,.03),rug=.5,met=0,n=None,arm=None,vidro=False,coat=0,tinta=False):
    m=bpy.data.materials.new(nome); m.use_nodes=True; T=m.node_tree; b=T.nodes['Principled BSDF']; L=T.links.new
    b.inputs['Roughness'].default_value=rug; b.inputs['Metallic'].default_value=met; b.inputs['Base Color'].default_value=(*cor,1); b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=.06
    def tx(p,c=True):
        t=T.nodes.new('ShaderNodeTexImage'); t.image=img(p,c); return t
    if bc:
        t=tx(bc); t.name='BC'; ultimo=t.outputs['Color']
        if arm:
            a=tx(arm,False); s=T.nodes.new('ShaderNodeSeparateColor'); L(a.outputs['Color'],s.inputs['Color'])
            mx=T.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'; mx.inputs[0].default_value=.6
            L(ultimo,mx.inputs[6]); L(s.outputs['Red'],mx.inputs[7]); ultimo=mx.outputs[2]
            if tinta: # verniz só onde é pintura (metal da original)
                q=T.nodes.new('ShaderNodeMath');q.operation='MULTIPLY';q.inputs[1].default_value=coat;q.name='VERNIZ';L(s.outputs['Blue'],q.inputs[0]);L(q.outputs[0],b.inputs['Coat Weight'])
                r=T.nodes.new('ShaderNodeMapRange');r.name='RUG';L(s.outputs['Blue'],r.inputs[0]);r.inputs[3].default_value=.65;r.inputs[4].default_value=rug;L(r.outputs[0],b.inputs['Roughness'])
        L(ultimo,b.inputs['Base Color'])
    if n:
        t=tx(n,False); s=T.nodes.new('ShaderNodeSeparateColor');L(t.outputs['Color'],s.inputs[0]);j=T.nodes.new('ShaderNodeCombineColor')
        v=T.nodes.new('ShaderNodeMath');v.operation='SUBTRACT';v.inputs[0].default_value=1;L(s.outputs['Green'],v.inputs[1]);L(s.outputs['Red'],j.inputs[0]);L(v.outputs[0],j.inputs[1]);j.inputs[2].default_value=1
        k=T.nodes.new('ShaderNodeNormalMap');k.inputs['Strength'].default_value=.8;L(j.outputs[0],k.inputs['Color']);L(k.outputs['Normal'],b.inputs['Normal'])
        if tinta: pass
    if vidro: b.inputs['Transmission Weight'].default_value=.85; b.inputs['Base Color'].default_value=(.10,.13,.13,1); b.inputs['Roughness'].default_value=0; b.inputs['IOR'].default_value=1.1; b.inputs['Specular IOR Level'].default_value=1
    return m
def malha_bl(nome,L,ini,nt,m,sub=None):
    I=L['idx'][ini:ini+3*nt].reshape(-1,3); u,inv=np.unique(I,return_inverse=True); P=L['pos'][u]*[1,-1,1]/100
    me=bpy.data.meshes.new(nome); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); inv=inv.ravel()
    me.loops.add(len(inv)); me.loops.foreach_set('vertex_index',inv.astype('i4')); me.polygons.add(nt); me.polygons.foreach_set('loop_start',np.arange(0,3*nt,3,dtype='i4')); 
    uv=me.uv_layers.new(name='UV'); q=L['uv'][:,0][I.ravel()].copy(); q[:,1]=1-q[:,1]; uv.data.foreach_set('uv',q.ravel()); me.update(calc_edges=True)
    n=L['T'][:,1,:3][I.ravel()]*[1,-1,1]; n/=np.linalg.norm(n,axis=1)[:,None]; me.normals_split_custom_set(n.tolist())
    me.materials.append(m); o=bpy.data.objects.new(nome,me); S.collection.objects.link(o); return o
B=c3.carrega()
LAT=mat('lataria','tx_Body_BC.png',rug=.42,coat=.35,n='tx_Body_N.png',arm='tx_Body_ARM.png',tinta=True)
ms={0:LAT,4:mat('vidro',vidro=True),6:mat('chassi','carro_T_FordF150Raptor_UnderBody_BC.png',rug=.6),7:mat('interior','carro_T_FordF150Raptor_Interior_BC.png',rug=.7),8:mat('farol','tx_Lights_BC.png',rug=.25),13:mat('painel','carro_T_FordF150Raptor_UnderInterior_BC.png',rug=.7),14:mat('vidro2',vidro=True)}
for m,f,n in c3.SEC: malha_bl('sec%d'%m,B,f,n,ms[m])
PN=mat('pneu','tx_Tire_BC.png',rug=.85); RO=mat('roda','tx_Rim_BC.png',rug=.4,met=.2,coat=.3,n='tx_Rim_N.png')
W=c3.pneu('FL')
for x in(1.71,-1.71):
    for l in(-1,1):
        for o in(malha_bl('pn',W,0,3840,PN),malha_bl('ro',W,11520,4906,RO)):
            o.location=(x,-l*.93,.50); o.rotation_euler=(0,.3*x,math.pi*(l>0))
# chão e luz
bpy.ops.mesh.primitive_plane_add(size=3000,location=(0,0,.09)); ch=bpy.context.object; mc=bpy.data.materials.new('chao'); mc.use_nodes=True; T=mc.node_tree; b=T.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.95
no=T.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=9000; no.inputs['Detail'].default_value=8; cr=T.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color=(.085,.085,.05,1); cr.color_ramp.elements[1].color=(.24,.21,.13,1); T.links.new(no.outputs[0],cr.inputs[0]); T.links.new(cr.outputs[0],b.inputs['Base Color']); ch.data.materials.append(mc)
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; T=w.node_tree; bg=T.nodes['Background']
tc=T.nodes.new('ShaderNodeTexCoord'); sp=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(tc.outputs['Generated'],sp.inputs[0]); r=T.nodes.new('ShaderNodeValToRGB'); T.links.new(sp.outputs[2],r.inputs[0]); e=r.color_ramp.elements
e[0].position=0;e[0].color=(.17,.19,.17,1);e[1].position=1;e[1].color=(.25,.42,.78,1)
for p,c in((.015,(.10,.12,.08)),(.05,(.16,.20,.13)),(.075,(.86,.90,.94)),(.40,(.50,.66,.92))): k=e.new(p);k.color=(*c,1)
T.links.new(r.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.9
su=bpy.data.objects.new('sol',bpy.data.lights.new('sol','SUN')); su.data.energy=4.2; su.data.angle=.02; su.data.color=(1,.94,.85); su.rotation_euler=(math.radians(48),0,math.radians(118)); S.collection.objects.link(su)
ca=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); S.collection.objects.link(ca); S.camera=ca
S.render.engine='CYCLES'; C=S.cycles; C.device='CPU'; C.use_denoising=True; C.denoiser='OPENIMAGEDENOISE'; C.max_bounces=6; C.transmission_bounces=4; C.use_adaptive_sampling=True
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.render.image_settings.file_format='PNG'; S.render.threads_mode='FIXED'; S.render.threads=2
V={'frente34':((7.0,6.1,1.75),(.0,0,.98),33),'tras34':((-7.3,-5.8,1.95),(-.1,0,.98),33),'lado':((-.1,10.2,1.25),(-.1,0,1.1),35),'direita':((7.0,-6.4,1.8),(0,0,.98),33),'capo':((4.6,.0,2.75),(1.95,0,1.2),32),'dobra':((3.1,3.7,1.85),(1.15,.75,1.1),36),'cacamba':((-3.3,4.3,1.75),(-1.55,.75,1.08),38),'traseira':((-7.2,.9,1.65),(-2.5,0,1.1),24),'alto':((-6.2,3.2,4.6),(-.1,0,.9),36)}
def pintar(bc,roda=None,verniz=.35,rug=.42):
    for m,p in((LAT,bc),(RO,roda or 'tx_Rim_BC.png')):
        i=bpy.data.images.load(p if p[0]=='/' else D+p); m.node_tree.nodes['BC'].image=i
    LAT.node_tree.nodes['VERNIZ'].inputs[1].default_value=verniz; LAT.node_tree.nodes['RUG'].inputs[4].default_value=rug
def foto(vista,saida,w=1280,h=720,spp=48):
    o,a,f=V[vista]; ca.location=o; ca.rotation_euler=(Vector(a)-Vector(o)).to_track_quat('-Z','Y').to_euler(); ca.data.angle=math.radians(f)
    S.render.resolution_x=w;S.render.resolution_y=h;C.samples=spp;S.render.filepath=saida if saida[0]=='/' else D+saida; bpy.ops.render.render(write_still=True)
