from pathlib import Path
import json,csv,numpy as np
s=Path('docs/assembly-r8/source');w=s.parent;v=s/'draw';audit=w/'audit'
def edit(p,*pairs):
 a=p.read_text(encoding='utf-8-sig')
 for x,y in pairs:a=a.replace(x,y)
 p.write_text(a,encoding='utf8')
import re,hashlib
fw=Path('firmware')
main=(fw/'sesame-firmware-main.ino').read_text(encoding='utf8')
head=(fw/'movement-sequences.h').read_text(encoding='utf8')
cmd=dict(re.findall(r'cmd == "(\w+)"\)\s*\{?\s*run(\w+)\(',main))
assert len(cmd)==19,cmd
channels=re.findall(r'"([LR][1-4])"',re.search(r'ServoNames\[\]=\{(.*?)\}',head)[1])
assert channels==['R1','R2','L1','L2','R4','R3','L3','L4']
assert re.search(r'servoSubtrim\[8\] = \{0, 0, 0, 0, 0, 0, 0, 0\}',main)
bodies=dict(re.findall(r'inline void run(\w+)\([^)]*\)\s*\{(.*?)\n\}',head,re.S))
assert set(bodies)==set(cmd.values())
frame,delay=[int(re.search(r'int '+v+r' = (\d+)',main)[1]) for v in ['frameDelay','motorCurrentDelay']]
def events(code):
 code=re.sub(r'//.*','',code)
 code=re.sub(r'for\s*\(int i = 0; i < 8; i\+\+\) setServoAngle\(i, 90\);',''.join('setServoAngle('+k+', 90);' for k in channels),code)
 code=re.sub(r'for\s*\(int i\s*=\s*0;\s*i\s*<\s*(\d+);\s*i\+\+\)\s*\{([^{}]+)\}',lambda m:m[2]*int(m[1]),code)
 code=re.sub(r'while \(currentCommand == "\w+"\) \{([^{}]+)\}',lambda m:m[1]*2,code)
 assert not re.search(r'\b(?:for|while)\s*\(',code)
 code=re.sub(r'runStandPose\([01]\);',lambda _:bodies['StandPose'],code)
 code=re.sub(r'pressingCheck\("\w+", frameDelay\)','delayWithFace('+str(frame)+')',code)
 seq=re.findall(r'setServoAngle\((\w+),\s*(\d+)\)|delayWithFace\((\d+)\)',code)
 assert len(seq)==code.count('setServoAngle(')+code.count('delayWithFace(')
 for ch,val,wait in seq:
    if ch:yield channels.index(ch),int(val)
    else:yield -1,int(wait)
stand=[135,45,45,135,0,180,0,180]
def replay(name,init):
 pose=init.copy();time=0; path=[pose.copy()];rows=[]
 for i,a in events(bodies[cmd[name]]):
    if i<0:time+=a;continue
    assert 0<=a<=180
    start=pose[i]
    for value in range(start+(1 if a>start else -1),a+(1 if a>start else -1),1 if a>start else -1):
        pose[i]=value;path.append(pose.copy())
    rows.append([name,time,channels[i],a,*pose])
    time+=delay
 return rows,np.array(path)
def write(n,data):
 with (audit/n).open('w',encoding='utf-8-sig',newline='') as file:csv.writer(file).writerows(data)
legs={'FL':(2,6),'FR':(0,5),'RL':(3,7),'RR':(1,4)}
def inputs(p):
 a=list(csv.DictReader(open(p/'angles.csv')))
 return {k:np.array([[float(r[t]) for t in ('excess','min_radius','fixed_gap','strand_gap','length_error')] for r in a if r['leg']==k]) for k in legs},dict(np.load(p/'footgap.npz'))
old=inputs(Path('docs/assembly-r7/audit'));new=inputs(s)
def test(path,data):
 tab,foot=data
 values=[]
 for k,(i,j) in legs.items():
    h=path[:,i];n=path[:,j]
    values.append(np.column_stack((tab[k][h],foot[k][h,n])))
 ar=np.stack(values)
 bad=((ar[:,:,[2,3,5]].min(2)<0)|(ar[:,:,4]>.01)).any(0)
 return [int(bad.sum()),*np.round(ar.min((0,1))[:4],3),round(ar[:,:,5].min(),3),ar[:,:,4].max()]
rows=[['command','time_ms','channel','angle',*channels]]
summary=[['command','writes','samples',*channels,'old_conflict_samples','new_conflict_samples','reserve','radius','solid_gap','strand_gap','foot_gap','length_error']]
allpaths=[]
for name in cmd:
 writes,path=replay(name,[90]*8 if name=='stand' else stand)
 rows+=writes;allpaths.append(path)
 summary.append([name,len(writes),len(path),*[f'{min(a)}-{max(a)}' for a in path.T],test(path,old)[0],*test(path,new)])
 print(name,len(writes),summary[-1][-8:-6])
write('commands.csv',rows);write('actions.csv',summary)
print('range',np.vstack(allpaths).min(0),np.vstack(allpaths).max(0),'totals',len(rows)-1,len(np.vstack(allpaths)),test(np.vstack(allpaths),new))
write('firmware.csv',[['file','sha256']]+[[p.name,hashlib.sha256(p.read_bytes()).hexdigest()] for p in [fw/'sesame-firmware-main.ino',fw/'movement-sequences.h']])

