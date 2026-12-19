from motion import *
import itertools
from carrier import tube
scene=trimesh.load_scene(src/'models/Sesame.glb')
routes=json.loads((q/'routes.json').read_text())
legs=json.loads((q/'legs.json').read_text())
tr=json.loads((q/'traces.json').read_text())
wires={}
for key,(d,pts) in routes.items():
    if key in tr:pts=tr[key][1]+pts
    if key.startswith('SM-'):pts=[[-3.85,23.8,C-(6.4 if 'GND' in key else 4.4)]]+pts
    if key.startswith('Pod-S3'):pts=[[37,65,C+(-1.6 if key.endswith('0') else 1.6)]]+pts
    if key.startswith('PH-Pod'):pts=pts+[[37,51,C+(-1.6 if key.endswith('0') else 1.6)]]
    pts=np.array(pts)
    x,y,z=pts.T
    if key=='L-5V-Feed':
        k=len(tr[key][1])
        pts=np.vstack([pts[:k],[-2.5,19.5,13.95],[-1.72,20.5,14.0],[-1.72,22.6,14.5],pts[k+4:]])
    if key in ['SM-KCD','SM-LM-GND']:
        # Route under the servo wires, alongside the PCB.
        d=1.30
        if key=='SM-KCD': z+=.60*np.exp(-((x+.7)/1.5)**2)*np.exp(-((z+5.4)/2)**2)
    if key=='OLED-SDA':y+=.36*np.exp(-((x+.4)/2)**2)
    if key=='LM-MP-IN1':z-=.21*np.exp(-((x-43.4)/1.5)**2)
    if "GPIO" in key:
        k=len(tr[key][1])
        pts=np.vstack([pts[:k-1],pts[k-1]-[0,1.55,0] if key[0]=="L" else pts[k-1]+[0,0,1.6],pts[k+5:]])
    if key.startswith('R-') and 'Feed' in key:
        k=len(tr[key][1])
        pts=np.vstack([pts[:k-1],pts[k+5:]])
    if key=="L-5V-Feed":
        pts[abs(pts[:,1]-22.6)<.05,0]-=.36
    if key=="SS1-PH-5V":pts=np.array([[27.65,49.65,6.36],[28.5,49.65,6.28],[29.1,49.65,5.98]])
    from scipy.ndimage import gaussian_filter1d
    if key.startswith("PH-Pod"):
        pts=np.array([[35.32,49.35,pts[-1,2]],[36.3,49.65,pts[-1,2]],[36.84,50.15,pts[-1,2]],pts[-1]])
    if len(pts)>2 and (key in tr or radius(pts)<d*1.7) and not key.startswith("PH-Pod"):
        k0=0
        changes=pts[k0:]
        l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(changes,axis=0),axis=1))]
        scale=.15
        tmp=np.column_stack([np.interp(np.linspace(0,l[-1],int(l[-1]/scale)+1),l,v) for v in changes.T])
        extra=30
        ext=np.vstack([tmp[0]+np.arange(extra,0,-1)[:,None]*(tmp[0]-tmp[1]),tmp,tmp[-1]+np.arange(1,extra+1)[:,None]*(tmp[-1]-tmp[-2])])
        sigma=(1.53 if d>.8 else .94) if key in tr else (.9 if d>.8 else .46)
        new=gaussian_filter1d(ext,sigma/scale,axis=0)[extra:-extra]
        new+=np.linspace(tmp[0]-new[0],tmp[-1]-new[-1],len(tmp))
        if key in tr:
            # Retain the straight solder tail at the first pin.
            new=tmp+(new-tmp)*np.sin(.5*np.pi*np.minimum(1,np.arange(len(tmp))[:,None]/34))**2
        pts=np.vstack([pts[:k0],new])
    if key in tr:
        x,y,z=pts.T
        if key.startswith("L4-"): z+=.42*np.exp(-((y-23.7)/1.3)**2)
        if key.startswith("L1-"): z+=.62*np.exp(-((y-23.7)/1.5)**2)
        if key.startswith("L2-"): z-=.36*np.exp(-((y-23.6)/1.4)**2)
        if key.startswith("R4-"): y+=.92*np.exp(-((x+1.8)/1.6)**2)*np.exp(-((y-27.5)/1.5)**2)
        if key=="R-5V-Feed": z-=.47*np.exp(-((x+1.6)/1.5)**2)*np.exp(-((z+10.1)/2)**2)
        if key.startswith("R1-"): y+=.68*np.exp(-((x+.94)/1.6)**2)*np.exp(-((z+8.75)/1.9)**2)
    if key in tr: print(key, round(float(radius(pts)),2))
    wires[key]=(d,pts)
for k,v in legs.items():wires[k]=(1.15,np.array(v))
# Three isolated storage leads of the battery. No pin assignment is inferred.
for i in range(3):
    z=4.2+1.24*i
    ang=np.linspace(0,np.pi/2,12)
    pts=[[42,-3.8,z]]+[[44-2*np.cos(h),-1.3+2*np.sin(h),z] for h in ang]+[[51,0.7,z]]+[[51+1.3*np.sin(h),2-1.3*np.cos(h),z] for h in ang[1:]]+[[52.3,6.7,z],[51.8,7.6,z],[51,8,z],[50.25,8,z]]
    wires["Aux-"+str(i)]=(.85,np.array(pts))
for i,name in enumerate(['PackLead0','PackLead1']):
    z=C-6.4+i*2
    wires['Pack-End'+str(i)]=(1.55,np.array([[51.8,10,z],[51.8,10.2,z],[51.4,11.,z],[50.95,11.25,z],[50.25,11.25,z]]))
def nodes(k):
    if '-Lead-' in k:return (k[:2]+'-Plug',list(scene.geometry)[{'L1':8,'L2':11,'L3':6,'L4':13,'R1':9,'R2':10,'R3':7,'R4':12}[k[:2]]])
    for prefix,pair in (('Aux-',('Balance3','Battery')),('Pack-End',('SM2','Battery')),('LM-MP',('LM2596','MP1584')),('MP-SS',('MP1584','SS34-'+k[-1])),('CapA',('Cap0','LM2596')),('CapB',('Cap1','MP1584')),('PH-Pod',('PH2','Power'+k[-1])),('Pod-S3',('Power'+k[-1],'S3')),('OLED',('OLED','S2')),('MAX',('MAX98357','S3')),('SPK',('Speaker','MAX98357')),('MIC-LR',('Mic','Mic')),('MIC',('Mic','S3')),('STOP',('Stop','S3'))):
        if k.startswith(prefix):return pair
    if 'GPIO' in k:return k[:2]+'-SignalPin','S2'
    if 'Feed' in k:return k.replace('Feed','Rail'),'LM2596'
    return {'SM-KCD':('SwitchLead1','KCD1'),'SM-LM-GND':('SwitchLead0','LM2596'),'KCD-LM-IN':('KCD1','LM2596'),'SS0-S2-5V':('SS34-0','S2'),'SS1-PH-5V':('SS34-1','PH2'),'MP-S2-GND':('MP1584','S2'),'MP-PH-GND':('MP1584','PH2'),'BAT-DIV':('KCD1','Divider1'),'DIV-ADC':('Divider1','S2'),'DIV-link':('Divider1','Divider0'),'DIV-GND':('Divider0','S2')}[k]
anchors={}
for k,(d,pts) in wires.items():
    pair=nodes(k)
    if '-Lead-' in k or k.startswith(('Aux','Pack-End')):continue
    for ix,obj in enumerate(pair):
        if ix==0 and (k in tr or k.startswith(('SM-','Pod-'))):continue
        if ix==1 and k.startswith('PH-Pod'):continue
        tip=pts[-ix]
        pad=trimesh.proximity.closest_point(scene.geometry[obj],[tip])[0][0]
        if obj=='KCD1' and k!='KCD-LM-IN':
            pad=trimesh.proximity.closest_point(scene.geometry[obj],[[52.4,35,tip[2]]])[0][0]
        if np.linalg.norm(tip-pad)>.03:
            anchors['Pad-'+str(ix)+'-'+k]=(k,obj,tip,pad)
from voice_pod import box,union
fixtures={}
# Adhesive supports and thin lacing bands. Pads selected to miss screw heads.
for side,sign,zbase,xmid in [('L',1,21.07523,26.07),('R',-1,-16.30877,25.7)]:
    def span(l,h):return sorted((C+sign*l,C+sign*h))
    fixtures[side+'-FixedPad']=box(xmid-1.23,xmid+1.23,33.8,36.8,*sorted((zbase,C+sign*22.42)))
    # Lacing is modelled as a bonded collar with 0.12 wall.
    fixtures[side+'-Collar']=box(xmid-1.54,xmid+1.54,34.1,36.8,*span(22.42,26.8))-box(xmid-1.445,xmid+1.445,34.,37,*span(22.51,26.59))
    for index,key in enumerate([side+'3',side+'4']):
        L=LEGS[('R' if index else 'F')+side]
        xx,zz=L['hax']
        xx+=(-1 if index else 1)*1.72
        fixtures[key+'-MovingPad']=box(xx-1.4,xx+1.4,39.42,41.39,zz-2.1,zz+2.1)
        # A low tie point along the upper section of the moving limb.
        fixtures[key+'-Tie']=box(xx-.43,xx+.43,41.24,42.78,zz-2.27,zz+2.27)-box(xx-.48,xx+.48,41.39,42.66,zz-2.11,zz+2.11)
def build():
    bodies={};bounds={};report=[]
    for i,(k,m) in enumerate(scene.geometry.items()):
        if k in wires or k.startswith(('AudioBus','LidBus')):continue
        if 6<=i<=13:
            from voice_pod import union
            bodies[k]=union([from_trimesh(b if b.is_volume else b.convex_hull) for b in m.split(only_watertight=False) if len(b.faces)>5 and b.extents.min()>.01])
            continue
        try:bodies[k]=from_trimesh(m if m.is_volume else m.convex_hull)
        except:bodies[k]=from_trimesh(m.convex_hull)
    for k,(d,pts) in wires.items():
        try:bodies[k]=tube(pts,d)
        except Exception as e: print("invalid",k,e);continue
        if bodies[k].is_empty(): print('empty',k)
    for k,(parent,obj,p1,p2) in anchors.items():
        bodies[k]=tube([p1,p2],min(.32,wires[parent][0]*.62))
    bodies.update(fixtures)
    for k,o in bodies.items():bounds[k]=np.array(o.bounding_box()).reshape(2,3)
    for k in list(wires)+list(anchors)+list(fixtures):
        if k not in bodies:continue
        for name,o in bodies.items():
            if k in fixtures and name in fixtures and k[:2]==name[:2]:continue
            if k in anchors and (name in anchors[k][:2] or name in anchors and name>k):continue
            if name in anchors and k in wires:continue
            if k==name or (name in wires and k>name):continue
            if (bounds[k][1]<=bounds[name][0]).any() or (bounds[name][1]<=bounds[k][0]).any():continue
            obj=bodies[k]^o
            v=obj.volume()
            if v>.001:
                if name.startswith('SG90') and k in wires:
                    # Confirm the terminal on the STEP surface. Hull material above it is a proxy.
                    idx={'L1':8,'L2':11,'L3':6,'L4':13,'R1':9,'R2':10,'R3':7,'R4':12}.get(k[:2])
                    if idx is not None and list(scene.geometry)[idx]==name:
                        p=wires[k][1][-1]
                        ray=G[idx].ray.intersects_location([p+[0,30,0]],[[0,-1,0]],multiple_hits=False)[0]
                        if len(ray) and abs(p[1]-ray[0,1])<.15:continue
                if (k,name) in {('SM-KCD','SwitchLead1'),('SM-LM-GND','SwitchLead0'),('PH-Pod0','Power0'),('PH-Pod1','Power1'),('Pod-S3-0','Power0'),('Pod-S3-1','Power1'),('Pack-End0','PackLead0'),('Pack-End1','PackLead1')}:continue
                report.append((k,name,v))
                print(k,name[:19],round(v,4),np.round(np.mean(np.array(obj.bounding_box()).reshape(2,3),axis=0),2))
    print('overlaps',len(report))
    return bodies
if __name__=='__main__':build()
