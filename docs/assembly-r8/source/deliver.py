from checkloom import *
from hashlib import sha256
out=Path('docs/assembly-r8')
objects=build()
full=trimesh.Scene()
wireonly=trimesh.Scene()
swap={'AudioBus0':'SPK0','AudioBus1':'SPK1','LidBus0':'STOP-0','LidBus1':'STOP-1'}
def color(k):
    if k in fixtures:return '#28B59A'
    if k in anchors:return '#CF9151'
    if 'GND' in k or k in ['SM-LM-GND','MP-PH-GND','PH-Pod0','Pod-S3-0']:return '#364869'
    if '5V' in k or k.startswith(('KCD','SM-','LM-','MP-','SS','PH','Pod-','Cap','Pack')):return '#DF533F'
    if 'Lead' in k:return '#F29C26'
    if 'GPIO' in k:return '#3984D7'
    return '#B363A3'
parts={}
for k,m in scene.geometry.items():
    key=swap.get(k,k)
    parts[key]=m.copy()
for k in list(wires)+list(fixtures)+list(anchors):
    parts[k]=to_trimesh(objects[k])
    parts[k].visual.face_colors=trimesh.visual.color.hex_to_rgba(color(k))
for k,m in parts.items():
    full.add_geometry(m,geom_name=k,node_name=k)
    if k in wires or k in fixtures or k in anchors or k.startswith(('SwitchLead','PackLead','Power')):
        wireonly.add_geometry(m.copy(),geom_name=k,node_name=k)
for s,name in [(full,'Assembled'),(wireonly,'Cables')]:
    s.apply_transform(np.diag([.001,.001,.001,1]))
    s.export(out/('Sesame-R8-'+name+'.glb'))
    assert len(trimesh.load_scene(out/('Sesame-R8-'+name+'.glb')).geometry)==len(s.geometry)
with (out/'lengths.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['route','from_proxy','to_proxy','OD_mm','model_length_mm','terminal_allowance_included_mm','min_sample_radius_mm','flex_included_mm','status'])
    for k,(d,p) in wires.items():
        extra=sum(np.linalg.norm(aa-bb) for parent,obj,aa,bb in anchors.values() if parent==k)
        w.writerow([k,*nodes(k),d,round(length(p)+extra,2),round(extra,2),round(radius(p),3) if len(p)>2 else '',29.5 if '-Lead-' in k and k[1] in '34' else 0,'verify on hardware'])
    for i in '01':
        for k,fr,to,l,r in [('Power','PH-Pod'+i,'Pod-S3-'+i,14,''),('SwitchLead','SM2',['SM-LM-GND','SM-KCD'][int(i)],40.34,3),('PackLead','SM2','Pack-End'+i,26.49,3)]:
            w.writerow([k+i,fr,to,1.6,l,0,r,0,'existing section / nominal'])
(out/'routes.json').write_text(json.dumps({k:[d,p.round(4).tolist()] for k,(d,p) in wires.items()}))
print('GLB',len(parts),len(wires),len(anchors),len(fixtures))

