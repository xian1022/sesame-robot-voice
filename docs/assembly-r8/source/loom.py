"""R8 harness route study, mm. Run after assembly, using same work folder."""
import sys, json, csv, time
from pathlib import Path
import numpy as np, trimesh as t
from scipy.ndimage import distance_transform_edt,gaussian_filter1d
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw
from skimage.graph import MCP_Geometric
from voice_pod import C,from_trimesh,to_trimesh,box
from carrier import tube
q=Path(sys.argv[1])
folder=Path(__file__).parent/'models'
g=t.load_scene(folder/'Sesame.glb').geometry
G={k:m for i,(k,m) in enumerate(g.items()) if not k.startswith(('AudioBus','LidBus'))}
step=.32
start=np.array([-12,18,-17.0])
sz=np.array([245,201,122])
def pos(p):return np.rint((np.array(p)-start)/step).astype(int)
def loc(p):return np.array(p)*step+start
def raster():
    mask=np.zeros(sz,bool)
    for key,mesh in G.items():
        if mesh.bounds[1,1]<18 or mesh.bounds[0,1]>82 or mesh.bounds[0,2]>22 or mesh.bounds[1,2]<-17:continue
        if not mesh.is_volume:mesh=mesh.convex_hull
        try:m=from_trimesh(mesh).rotate([90,0,0])
        except:m=from_trimesh(mesh.convex_hull).rotate([90,0,0])
        lo,hi=pos(mesh.bounds)[:,1]
        for i in range(max(0,lo),min(hi+1,sz[1])):
            im=Image.new('1',(int(sz[0]),int(sz[2])))
            draw=ImageDraw.Draw(im)
            for shape in m.slice(18+i*step).decompose():
                for j,poly in enumerate(shape.to_polygons()):
                    poly=(np.array(poly)*[1,-1]-start[[0,2]])/step
                    if len(poly)>=3:draw.polygon([tuple(p) for p in np.rint(poly).astype(int).tolist()],fill=int(j==0))
            mask[:,i,:]|=np.asarray(im).T
    x,y,z=np.ogrid[0:sz[0],0:sz[1],0:sz[2]]
    X,Y,Z=x*step-12,y*step+18,abs(z*step-17-C)
    mask|=(Z>16.45)|(Y<22)|(Y>81.6)|(X>64.1)|((Y>54)&(X>57.6))|((X<-5)&(Y<53))
    return distance_transform_edt(~mask).astype('f')*step
if not (q/'field.npy').exists():
    np.save(q/'field.npy',raster())
field=np.load(q/'field.npy')
print(field.shape,field.max(),flush=True)

traces=json.loads((q/'traces.json').read_text())
requests=[]
def req(key,d,p,r):requests.append((key,d,np.array(p),np.array(r)))
for k,(d,path) in traces.items():
    if 'Feed' in k:
        req(k,d,path[-1],[4 if 'GND' in k else 8,30.35,12.9 if k[0]=='L' else -8.2])
for i in range(2):
    req('SM-KCD' if i else 'SM-LM-GND',1.55,[-3.85,23.8,C-6.4+2*i],[49,32,-6] if i else [41,30.3,-8])
req('KCD-LM-IN',1.55,[53,32,7],[45,30.35,10])
for i in range(2):
    req('LM-MP-IN'+str(i),1.1,[45-i*4,33.9,12-i*20],[44.8,45,9-13*i])
    for j in (0,1):
        req('CapA-'+str(i) if not j else 'CapB-'+str(i),1.1,[20.3,46+2*i,C+(2*j-1)*5.35],[16+3*i,34,-10.1] if not j else [23+2*i,42.65,10.5])
    req('MP-SS'+str(i),1.05,[29,48.9,C+(-1 if not i else 1)*6],[27.8,50,C+(-1 if not i else 1)*5.35])
req('SS0-S2-5V',1.05,[20,50,-3],[43,28,-9])
req('MP-S2-GND',1.05,[40,46,-7],[46,28,-9])
req('SS1-PH-5V',1.1,[26,50,5],[27,50,6.1])
req('MP-PH-GND',1.1,[33,44,-6.9],[33,49.9,-1.5])
for i in range(2):
    req('PH-Pod'+str(i),1.2,[35.4,50.5,C+1.6*(2*i-1)],[37,51,C+1.6*(2*i-1)])
    req('Pod-S3-'+str(i),1.05,[37,65,C+1.6*(2*i-1)],[35,71,(-7.5 if i==0 else 12.2)])
for k,(d,path) in traces.items():
    if 'GPIO' in k:req(k,d,path[-1],[31+int(k[1])*2.54,28,14 if k.startswith("L") else -9])
for i,k in enumerate(['3V3','GND','SCL','SDA']):
    req('OLED-'+k,.48,[-1,37+i*1.6,10.5],[32+i*2.54,27.95,10.8])
for k,p,r in [('BAT-DIV',[50,32,8],[36.5,27,7]),('DIV-ADC',[34,28,7],[38,28,11]),('DIV-link',[34,28,6],[34,28,-2]),('DIV-GND',[34,28,-3],[40,28,-7])]:
    req(k,.48,p,r)
for i,k in enumerate(['DIN','BCLK','LRC','SD','5V','GND']):
    req('MAX-'+k,.48 if i<4 else .85,[40.3+i*2.54,66,-7.95],[41+i*2.54,71.4,-7.55])
for i in range(2):req('SPK'+str(i),.85,[34,62+2*i,7],[38,65+i,8])
for i,k in enumerate(['VDD','GND','WS','SCK','SD']):
    req('MIC-'+k,.45,[9+2.2*i,78.5,9.7],[8+i*2.54,74.45,12.2])
req('MIC-LR-GND',.45,[9,78.5,9.2],[11.2,78.5,9.2])
for i in range(2):req('STOP-'+str(i),.45,[28+4*i,78,6],[27+5*i,75,12.2])
routes={}
def cells(p,r):
    return tuple(slice(max(0,int(a)),min(n,int(b)+1)) for a,b,n in zip(p-r,p+r,sz))
def nearby(p,r):
    centre=pos(p)
    s=cells(centre,18)
    points=np.argwhere(field[s]>r)+np.array([j.start for j in s])
    if not len(points):raise ValueError('no contact')
    return points[np.argmin(np.linalg.norm(loc(points)-p,axis=1))]
def solve(p,q,d):
    for margin,pad in [(0.29,7),(.18,15),(.08,50)]:
        try:
            a,b=nearby(p,d/2+margin),nearby(q,d/2+margin)
            s=cells((a+b)/2,abs(a-b)/2+pad/step)
            off=[i.start for i in s]
            f=field[s]
            cost=np.where(f>d/2+margin,1+.22/(f+.05),-1)
            m=MCP_Geometric(cost)
            m.find_costs([a-off],[b-off])
            path=loc(np.array(m.traceback(b-off))+off)
            if len(path)<2:return np.array([loc(a),loc(a)+[.15,0,0]])
            for sigma in [5,3,2,1.1,.6]:
                pts=gaussian_filter1d(path,sigma,axis=0,mode='nearest')
                pts[0],pts[-1]=path[0],path[-1]
                if field[tuple(pos(pts).T)].min()>d/2+.07:break
            return pts
        except ValueError:continue
    raise ValueError('unroutable')
def reserve(pts,d):
    a,b=pos(pts.min(0)),pos(pts.max(0))
    s=cells((a+b)/2,abs(a-b)/2+7)
    sub=field[s]
    buf=np.ones_like(sub,bool)
    buf[tuple((pos(pts)-[i.start for i in s]).T)]=0
    sub[:]=np.minimum(sub,distance_transform_edt(buf)*step-d/2)
for key,d,p,r in requests:
    try:
        pts=solve(p,r,d)
        reserve(pts,d)
        routes[key]=[d,pts.tolist()]
        print(key,len(pts),round(np.linalg.norm(pts[0]-p),2),round(np.linalg.norm(pts[-1]-r),2),flush=True)
    except Exception as ex:print("FAILED",key,ex,flush=True)
(q/'routes.json').write_text(json.dumps(routes))

