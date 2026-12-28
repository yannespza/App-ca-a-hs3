import sys,cena_bl as c,cv2,numpy as np,roda,time
from foto_cores import R,FOSCO
a=sys.argv;vs=a[2].split(',');w,h,s=[int(x) for x in a[3].split('x')]
for id in a[1].split(','):
    roda.roda(R.get(id,'#2a2a2a'),f'rd_{id}.png');c.pintar(f's_{id}.png',f'rd_{id}.png',0 if id=='preto' else .3 if id in FOSCO else .6,.62 if id=='preto' else .5 if id in FOSCO else .36)
    for v in vs: c.foto(v,f'f_{id}_{v}.png',w,h,s)
