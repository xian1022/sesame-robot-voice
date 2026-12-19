from pathlib import Path
import json,csv,numpy as np
s=Path('docs/assembly-r8/source');w=s.parent;v=s/'draw';audit=w/'audit'
def edit(p,*pairs):
 a=p.read_text(encoding='utf-8-sig')
 for x,y in pairs:a=a.replace(x,y)
 p.write_text(a,encoding='utf8')
from replay import *
import sys,itertools
from functools import lru_cache
exec((s/'sweep.py').read_text().split('pod =')[0].replace('sys.argv[1]','s'))
@lru_cache(None)
def bounds(k,h,f):
 up,foot=pose(LEGS[k],h,f)
 p=np.vstack([up,foot])
 return p.min(0),p.max(0)
def clearance(paths):
 results={}
 for k,(i,j) in legs.items():
    results[k]=np.array([bounds(k,h,f) for h,f in paths[:,[i,j]]])
 sep=[]
 for u,v in itertools.combinations(results,2):
    x,y=results[u],results[v]
    sep.append(np.maximum(x[:,0]-y[:,1],y[:,0]-x[:,1]).max(1))
 return np.min(sep,axis=0)
totals=[['command','deg_per_s','samples','leg_box_sep','box_candidates','bad','reserve','radius','solid','strand','foot','error']]
for name in cmd:
 init=[90]*8 if name=='stand' else stand
 updates,path=replay(name,init)
 for speed in [0,300,500,700]:
    if speed:
        current=np.array(init,dtype=float);target=current.copy()
        t=0;path=[]
        for row in updates+[[name,updates[-1][1]+800,None,None]]:
            while t<row[1]:
                step=min(2,row[1]-t)
                t+=step
                current+=np.clip(target-current,-speed*step*.001,speed*step*.001)
                path.append(np.rint(current).astype(int))
            if row[2]:target[channels.index(row[2])]=row[3]
        path=np.array(path)
    sep=clearance(path)
    totals.append([name,speed,len(path),round(float(sep.min()),3),int((sep<=0).sum()),*test(path,new)])
write('concurrent.csv',totals)
print('bounds',min(x[3] for x in totals[1:]),sum(x[4] for x in totals[1:]),'warnings',sum(x[5] for x in totals[1:]),'timed',sum(x[2] for x in totals[1:] if x[1]))

