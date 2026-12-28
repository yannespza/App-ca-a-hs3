import sys,desenhos as d,cv2,numpy as np,planta as p,time
for id in sys.argv[1:]:
    t=time.time();T=getattr(d,id)();r=T.salvar(f's_{id}.png')[:,:,::-1];print(id,time.time()-t)
    A=p.vista(r,'esq',1700,560,3,(15,118),False);B=p.vista(r,'cima',1700,780,3,(15,0),False);C=np.hstack([p.vista(r,'frente',850,560,3,(0,118),False),p.vista(r,'tras',850,560,3,(0,118),False)]);D=p.vista(r,'dir',1700,560,3,(-15,118),False)
    cv2.imwrite(f'o_{id}.jpg',np.vstack([A,B,C,D]))
