from pathlib import Path
import json,csv,numpy as np
s=Path('docs/assembly-r8/source');w=s.parent;v=s/'draw';audit=w/'audit'
def edit(p,*pairs):
 a=p.read_text(encoding='utf-8-sig')
 for x,y in pairs:a=a.replace(x,y)
 p.write_text(a,encoding='utf8')
import trimesh
from scipy.spatial import cKDTree
from motion import G,sdf,dense,LEGS,roty
routes=json.load(open(w/'routes.json'))
frames=json.load(open(s/'motion.json'))
cover=sdf(G[2],2)
rows=[]
for k,L in LEGS.items():
 h=np.arange(90,181) if L['hs']==135 else np.arange(101 if k=='RR' else 91)
 p=np.array(frames[k])[h].reshape(-1,3)
 rd=cover(p)-.575
 near=p[rd<1.8]
 if len(near):
    exact=min(G[2].nearest.on_surface(x)[1].min() for x in np.array_split(near,1+len(near)//200))-.575
 else:exact=None
 print(k,'cover estimate',rd.min(),'near',len(near),'surface',exact,flush=True)
 for tag in [L['hipn'],L['footn']]:
    for net in ['GND','5V','PWM']:
        m=G[{'L1':8,'L2':11,'L3':6,'L4':13,'R1':9,'R2':10,'R3':7,'R4':12}[tag]]
        e=np.array(routes[tag+'-Lead-'+net][1][-1])
        ray=m.ray.intersects_location([e+[0,30,0]],[[0,-1,0]],multiple_hits=False)[0]
        assert len(ray) and abs(e[1]-ray[0,1])<.15
 for name,(d,pts) in routes.items():
    if '-Lead-' in name:continue
    if np.max(np.array(pts)[:,1])<32:continue
    dist=cKDTree(dense(np.array(pts))).query(p)[0].min()-.575-d*.5
    rows.append([k,name,round(dist,3)])
print('closest stationary non-servo wire',min(rows,key=lambda x:x[-1]))
print('24 servo ends on proxy surfaces')
