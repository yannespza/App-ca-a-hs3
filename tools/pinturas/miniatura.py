# miniaturas do app: mesma posição para todas, fundo transparente
import sys,cena_bl as c,cv2,numpy as np,roda
from foto_cores import R,FOSCO
c.S.render.film_transparent=True;c.ch.is_shadow_catcher=True;c.S.render.image_settings.color_mode='RGBA'
c.V['mini']=((7.6,6.5,2.3),(-.03,0,.93),29)
import os;os.makedirs('mini',exist_ok=True)
for id in sys.argv[1:]:
    if id=='original': c.pintar('tx_Body_BC.png',None,.6,.4)
    else: roda.roda(R[id],f'rd_{id}.png');c.pintar(f's_{id}.png',f'rd_{id}.png',0 if id=='preto' else .3 if id in FOSCO else .6,.62 if id=='preto' else .5 if id in FOSCO else .36)
    c.foto('mini',f'mini/{id}_g.png',1170,730,40);i=cv2.imread(f'mini/{id}_g.png',cv2.IMREAD_UNCHANGED).astype('f4');i[:,:,:3]*=i[:,:,3:]/255;i=cv2.resize(i,(585,365),interpolation=cv2.INTER_AREA);i[:,:,:3]=i[:,:,:3]*255/np.maximum(i[:,:,3:],1);cv2.imwrite(f'mini/{id}.png',np.clip(i,0,255).astype('u1'))
