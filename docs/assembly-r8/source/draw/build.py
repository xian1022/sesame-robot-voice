import numpy as np, trimesh as t, sys, re, subprocess, json
from pathlib import Path
from PIL import Image, ImageColor
from scipy.ndimage import gaussian_filter, maximum_filter,minimum_filter
W=Path(__file__).parent
D=Path('docs/assembly-r8')
G=t.load_scene('docs/assembly-r8/Sesame-R8-Assembled.glb').geometry
K=list(G)
cables=set(t.load_scene(D/'Sesame-R8-Cables.glb').geometry)
wires=[i for i,k in enumerate(K) if k in cables]
for i,m in enumerate(G.values()):
 print(i,K[i] if len(K[i])<24 else K[i][-9:],m.bounds.mean(axis=0).round(1))
colors=['405979','8CA6C0','E5E9EC','CCD9E6','5D93DB','E7A340']+['374C69']*8+['E2E8ED']*4+['A2BAD6']*4+['B17E42']*32+['14283F','324C68','26AB9C','45597B','2B998A','31445C','EBA54A','F4C16B','926BBA','2BA78C','F5B44F','798FA4','FB603D','F4BC67','E49B42']+['BA8240']*9+['ED6C43','E7A83F','E7A83F','BA8240','2A6D86','DB7635','DF7531','31997C','6B76C0','394C6F','E39748','A45745','394C6F','E39748','A45745','EEBE70','AB8562']+['385979']*8+['FDAD60']
colors=colors[:94]+[bytes(g.visual.face_colors[0,:3]).hex() for g in list(G.values())[94:]]
def group(i):
 if i in [6,7,12,13] or 14<=i<=21 or 22<=i<54:
    x,y,z=G[K[i]].centroid
    return np.sign(x-25),np.sign(z-2)
def raw_delta(i):
 if i>=173 or K[i] in cables:return [0,6,0]
 x,y,z=G[K[i]].centroid
 if group(i):
    a,b=group(i)
    if 22<=i<54:
        if abs(z-2)<40:
            if i>=38:return [a*7,5,b*29]
            return [a*34,32,b*37]
        if i>=38:return [a*58,np.sign(y-10)*15,b*67]
        return [a*90,-22,b*81]
    if i>=18:return [a*94,-32,b*72]
    if i>=14:return [a*34,14,b*37]
    return [a*58,-6,b*54]
 if i in range(8,12):return [0,0,np.sign(z-2)*15]
 if i in [54,55]:return [(-30 if i==54 else 29),78,0]
 if i==168:return [0,-75,0]
 if i in (94,165,166,167) or 97<=i<=130 or i>=169:return [0,-60,0]
 
 
 if i==57:return [0,-27,0]
 if i==1:return [0,-48,0]
 if i==0:return [0,0,0]
 if i==2:return [0,78,0]
 if i==3:return [0,100,0]
 if i==4:return [0,195,0]
 if i==5:return [0,168,0]
 if i==58:return [0,150,0]
 if i in [59,62]:return [0,132,0]
 if i in [60,61]:return [0,127,0]
 if i in [63,64,65]:return [-10,{63:168,64:177,65:185}[i],0]
 if i==66:return [0,181,0]
 if i in [67,68]:return [-12,155,0]
 if 69<=i<=72:return [0,85,0]
 if 73<=i<=76:return [0,210,0]
 if i in (77,81):return [0,162,0]
 if i in (78,82):return [0,119,0]
 if i in (79,83):return [0,140,0]
 if i in (80,84):return [0,158,0]
 if i==85:return [0,28,0]
 if i in (86,87,90):return [0,40,0]
 if i in (88,91,93):return [0,49,0]
 if i in [95,96]:return [0,3,0]
 return [0,13,0]
def delta(i):
 v=raw_delta(i)
 if group(i):
    a,b=group(i)
    if a*b<0 and abs(v[2])>=37:
        v[0]+=a*33
        v[1]-=b*13
 return v
scene=t.Scene()
for i,k in enumerate(K):
 m=G[k].copy()
 m.visual.face_colors=[*bytes.fromhex(colors[i]),255]
 m.apply_translation(delta(i))
 scene.add_geometry(m,node_name=k,geom_name=k)
scene.apply_transform(np.diag([.001,.001,.001,1]))
scene.export(D/'Sesame-R8-Exploded.glb')
s=Path('firmware/face-bitmaps.h').read_text(encoding='utf8')
data=re.search(r'epd_bitmap_idle\s*\[\]\s*PROGMEM\s*=\s*\{([^}]+)',s).group(1)
idle=np.unpackbits(np.array([int(v,16) for v in re.findall(r'0x([0-9a-fA-F]+)',data)],dtype='u1')).reshape(64,128)
pix=[]
for row,col in np.argwhere(idle):
 v=np.array([[0,0],[1,0],[1,1],[0,1]])
 h=(32-row-v[:,1])*.17
 pp=np.stack([-6.66+h*.342,41.84+h*.9397,2.36+(col+v[:,0]-64)*.17],1)
 pix.extend(pp[[[0,1,2],[0,2,3]]])
def render(name,items,view,wh,shifts={},up=[0,1,0]):
 if name in ('body','exp','cell','cards','frame','wire','bay'):items=[i for i in items if K[i] not in cables]
 if len(sys.argv)>1 and name not in sys.argv[1:]:return
 m,n=wh
 eye=t.unitize(view)
 right=t.unitize(np.cross(up,eye))
 rot=np.stack([right,np.cross(right,eye),eye],1)
 alltri=[]
 bounds={}
 for i in items:
    mesh=G[K[i]]
    q=(mesh.vertices+shifts.get(i,[0,0,0]))@rot
    bounds[i]=[q.min(0)[:2],q.max(0)[:2]]
    norm=mesh.face_normals@rot
    bright=.66+np.maximum(norm@[-.45,-.77,.47],0)*.40+norm[:,2]*.08
    rgb=np.minimum(bright[:,None]*list(bytes.fromhex(colors[i])),255)
    alltri.append(np.column_stack((q[mesh.faces].reshape(-1,9),rgb)))
    if i==54:
        alltri.append(np.column_stack((((np.array(pix)+shifts.get(i,[0,0,0]))@rot).reshape(-1,9),np.full((len(pix),3),252))))
 ar=np.vstack(alltri)
 xyz=ar[:,:9].reshape(-1,3,3)
 low=xyz.min((0,1))[:2];high=xyz.max((0,1))[:2]
 scale=min((m-16)/(high[0]-low[0]),(n-16)/(high[1]-low[1]))
 def point(v):return (v-(low+high)/2)*scale+[m/2,n/2]
 xyz[:,:,:2]=point(xyz[:,:,:2]);xyz[:,:,2]*=scale
 f=str(W/'v')
 ar.astype('f').tofile(f)
 subprocess.run(['node',str(W/'raster.js'),f,str(m),str(n)],check=True)
 z=np.fromfile(f+'.z','f').reshape(n,m)
 rgb=np.fromfile(f+'.rgb','u1').reshape(n,m,3)
 valid=z>-1e5
 shade=np.zeros_like(z)
 for d,wgt in [(2,.32),(7,.16),(19,.1),(46,.08)]:
    near=maximum_filter(z,size=d*2+1)
    shade+=np.clip((near-z)/d-1.45,0,1)*wgt
 shade+=.48*(minimum_filter(z,5)<z-12)
 a=np.dstack([(rgb*(1-shade[:,:,None])).clip(0,255).astype('u1'),valid.astype('u1')*255])
 Image.fromarray(a).save(W/(name+'.png'))
 (W/(name+'.json')).write_text(json.dumps({k:point(np.array(b)).round().tolist() for k,b in bounds.items()}))
 print(name)
allparts=list(range(len(K)))
render('hero',allparts,[-1,.49,.83],(3020,2170))
render('front',allparts,[-1,0,0],(960,860))
render('side',allparts,[0,0,1],(960,860))
render('back',allparts,[1,0,0],(960,860))
render('exp',allparts,[-.31,.41,1],(3040,3370),{i:delta(i) for i in allparts})
pod=[3,4,5,58,59,60,61,62,63,64,65,66,67,68,73,74,75,76,77,81]
ps={3:0,4:125,5:92,58:54,59:34,60:28,61:28,62:34,63:93,64:165,65:114,66:106,67:76,68:70,77:79,81:79}
for i in range(73,77):ps[i]=141
render('pod',pod,[-.26,.29,1],(1550,3170),{k:[-8 if k in (63,64,65) else 0,v,0] for k,v in ps.items()})
render('under',[4,5,63,64,65,66,77,81],[0,-1,.01],(1200,550),up=[0,0,1])
render('well',[3,59,60,61,62],[0,1,.01],(1200,550),up=[0,0,-1])
body=[0,1,2,54,55,56,57,*range(69,73),*range(85,173)]
offs={0:[0,0,0],1:[0,-52,0],57:[0,-26,0],54:[-23,118,0],55:[25,118,0],2:[0,118,0],56:[0,26,0],85:[0,45,0],86:[0,65,0],87:[0,65,0],90:[0,65,0],88:[0,76,0],91:[0,76,0],93:[9,76,0],89:[0,37,0],92:[0,37,0],103:[0,26,0]}
for k in range(94,165):offs[k]=[0,26,0]
for k in range(69,73):offs[k]=[0,76,0]
for k in [88,91,93]:offs[k]=[-15,76,0]
offs.update({i: [0,-53,0] for i in [94,*range(97,131),*range(165,173)]})

render('body',body,[-.28,.34,1],(1720,3200),offs)
render('frame',[0,56,*[95,96,*range(131,165)]],[0,1,0],(1280,650),up=[0,0,-1])
render('roof',[2,54,55,*range(69,73)],[-.23,-1,.25],(1280,650),up=[0,0,1])
render('plan',allparts,[0,1,0],(1920,1860),up=[-1,0,0])
leg=[6,8,14,18]+[i for i in range(22,54) if group(i)==(-1,1)]

def legshift(i):
 x,y,z=G[K[i]].centroid
 if i==8: return [0,0,-100]
 if i==14:return [0,-2,-70]
 if i==6:return [0,7,-23]
 if i==18:return [0,16,29]
 if i<38:
    return [0,12,-70] if y>30 else [0,7,17]
 return [0,14,-100] if z<40 else [0,7+np.sign(y-12)*13,-23]
render('leg',leg,[-1,.4,.13],(2400,1340),{i:legshift(i) for i in leg})


upper=[95,96,*range(131,165)]
lower=[*range(97,131),165,166]
tray=[94,*lower,*range(167,173)]
render('cards',upper,[-1,.42,.6],(2350,1130),{i:[0,-5,0] for i in (95,96)})
render('wire',tray,[0,1,0],(1900,1200),up=[0,0,-1])
render('cell',[1,57,*tray],[-.34,.45,1],(2400,1830),{57:[0,22,0],**{i:[0,-18,0] for i in tray},168:[0,-36,0]})
render('bay',tray,[-.28,.92,.4],(1700,880))

render('routes',[*wires,57,56,85,97,131,8,9,10,11,14,15,16,17],[-.33,.35,1],(2700,1320))
render('loop',[i for i in wires if K[i].startswith(('L1-Lead','L3-','L-Fixed','L-Collar'))]+[14,6,8],[.26,.38,1],(1700,1300))
render('rise',[i for i in wires if K[i].startswith('L')]+[97,57,95,165,56,85],[-.15,.16,1],(2100,1320))
