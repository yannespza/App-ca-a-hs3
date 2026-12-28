import numpy as np, malha
SEC=[(0,0,41176),(4,123528,4559),(6,137205,19254),(7,194967,27766),(8,278265,1890),(13,283935,38127),(14,398316,502)]
def carrega():
    d,r=malha.ler('SM_FordF150Raptor_Body.uasset'); o,n=r[0]; return malha.lod(d,o,n)
def pneu(q):
    d,r=malha.ler('SM_FordF150Raptor_Tire_%s.uasset'%q); return malha.lod(d,*r[0])
