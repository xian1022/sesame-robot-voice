"""R8 cable study. Coordinates millimetres, hip angles in CAD convention."""
from pathlib import Path
import sys,json,csv
import numpy as np,trimesh as t
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt,map_coordinates
from PIL import Image,ImageDraw
from carrier import tube,C
from voice_pod import from_trimesh,to_trimesh
q=Path(sys.argv[1])
src=Path(__file__).parent
exec((src/'sweep.py').read_text().split('pod = np.array')[0])
G=list(trimesh.load_scene(src/'models/Sesame.glb').geometry.values())
traces=json.loads((q/'traces.json').read_text())
def length(a):return np.linalg.norm(np.diff(a,axis=-2),axis=-1).sum(-1)
def radius(a):
    d=np.diff(a,axis=-2)
    return (np.linalg.norm(d[...,:-1,:],axis=-1)*np.linalg.norm(d[...,1:,:],axis=-1)*np.linalg.norm(d[...,:-1,:]+d[...,1:,:],axis=-1)/(2*np.linalg.norm(np.cross(d[...,:-1,:],d[...,1:,:]),axis=-1)+1e-12)).min(-1)
def sdf(m,index):
    st=.4
    base=m.bounds[0]-3
    path=q/('sdf%d.npy'%index)
    if not path.exists():
        solid=from_trimesh(m if m.is_volume else m.convex_hull).rotate([90,0,0])
        sz=np.ceil((m.extents+6)/st).astype(int)
        mask=np.zeros(sz,bool)
        for i in range(sz[1]):
            im=Image.new('1',(int(sz[0]),int(sz[2])))
            draw=ImageDraw.Draw(im)
            for shape in solid.slice(base[1]+i*st).decompose():
                for j,poly in enumerate(shape.to_polygons()):
                    poly=(np.array(poly)*[1,-1]-base[[0,2]])/st
                    if len(poly)>=3:draw.polygon([tuple(p) for p in np.rint(poly).astype(int).tolist()],fill=int(j==0))
            mask[:,i,:]=np.asarray(im).T
        np.save(path,distance_transform_edt(~mask).astype('f')*st)
    f=np.load(path)
    return lambda p:map_coordinates(f, np.moveaxis((p-base)/st,-1,0),order=1,cval=3.0)-.2
def dense(a):
    l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
    return np.array([np.interp(np.arange(0,l[-1],.35),l,d) for d in a.T]).T
def bez(p,a,b,r,u):
    return (1-u)**3*p+3*(1-u)**2*u*a+3*(1-u)*u*u*b+u**3*r
def run():
    result={};rows=[];points={};frames={};candidates={}
    for ix,(name,L) in enumerate(LEGS.items()):
        side=1 if name[1]=='L' else -1
        dx=-1 if name[0]=='F' else 1
        h=L['hs'];ang=np.arange(181)
        R=np.stack([roty(L['dphi'](j),L['hax'])[0] for j in ang])
        o=np.array([L['hax'][0],0,L['hax'][1]])
        iarm=[14,16,15,17][ix]
        iservo=[6,7,13,12][ix]
        ifoot=[18,20,19,21][ix]
        Atest=sdf(G[iarm],iarm);Stest=sdf(G[iservo],iservo);Ftest=sdf(G[ifoot],ifoot)
        arc=np.linspace(0,np.pi/2,18)
        offset=np.array([dx,0,side])/np.sqrt(2)
        end=G[iservo].vertices[G[iservo].vertices[:,1]>G[iservo].bounds[1,1]-.05].mean(0)
        end[1]=G[iservo].bounds[1,1]
        # Hip motors stay on chassis. Knee motor case moves only with the upper limb.
        def guide_trunk(base):
            if side<0:return base
            y=np.arange(15,29,.25)
            pts=np.tile(base[-1],(len(y),1))
            pts[:,1]=y
            pts[:,0]-=.39*np.sin(np.pi*(y-15)/14)**2
            return np.vstack((base[:-1],pts,base[-1]))
        fixed=[];flex=[];moving=[];rads=[];dist=[];slack=[]
        for j,net in enumerate(['GND','5V','PWM']):
            tag=L['hipn']+'-Lead-'+net
            base=guide_trunk(np.array(traces[tag][1]))
            x,y,z=base[-1]
            apex=33.1 if side==1 else 35.12
            r=3.58 if side==1 else 2.85
            a=np.array([[x+dx*r*(1-np.cos(v)),apex-r+r*np.sin(v),z] for v in arc])
            b=np.array([[x+dx*(r+.35+r*np.sin(v)),apex-r*(1-np.cos(v)),z] for v in arc])
            path=np.vstack((base[:-1],a,b,[b[-1,0],28.68,z]))
            fixed.append(dense(path))
            result[tag]=path.tolist()
            tag=L['footn']+'-Lead-'+net
            base=guide_trunk(np.array(traces[tag][1]))
            x,y,z=base[-1]
            p=np.array([x,36.8,z])
            base[-1]=p
            fixed.append(dense(base))
            width=(j-1)*-1.45
            anchor=o+[0,42,C+side*24.55-o[2]+side*width]
            anchor[2]=o[2]+side*width
            anchor[0]-=dx*2.0
            tip=end+np.array([dx*(-1),-4.75,side*4.5])
            vec=tip-anchor;vec[1]=0;vec/=np.linalg.norm(vec)
            rr=5.0
            bend=tip+[0,42-tip[1],0]-vec*rr
            guide=anchor+[dx*6,0,-side*width]
            vec=tip-guide;vec[1]=0;vec/=np.linalg.norm(vec)
            bend=tip+[0,42-tip[1],0]-vec*rr
            zero=anchor-[0,0,side*width]
            turn=bez(zero,zero+[dx*5,0,0],guide+vec*1,guide+vec*7,np.linspace(0,1,28)[:,None])
            tail=np.vstack((turn,[bend+rr*np.sin(v)*vec+[0,-rr*(1-np.cos(v)),0] for v in arc],tip))
            tangent=np.gradient(tail,axis=0)
            tangent[0]=[dx,0,0]
            tangent[-1]=vec
            tangent[:,1]=0
            tangent/=np.linalg.norm(tangent,axis=1)[:,None]
            tail+=width*dx*side*np.stack([-tangent[:,2],tangent[:,1],tangent[:,0]],axis=1)
            moving.append(dense(tail))
            finish=(anchor-o)@R.transpose(0,2,1)+o
            aim=np.array([dx,0.,0])@R.transpose(0,2,1)
            lo=np.zeros((181,1));hi=lo+36
            u=np.linspace(0,1,61)[None,:,None]
            target=29.5
            for _ in range(17):
                b0=(lo+hi)/2
                c=bez(p,(p+b0*[0,1,0])[:,None,:],(finish-aim*10)[:,None,:],finish[:,None,:],u)
                fan=side*width*.98
                away=side*(.85 if name=="RR" else .4 if name=="FL" else 0)*np.clip((np.abs(ang-h)-22)/23,0,1)
                c[:,:,2]+=(fan+away[:,None])*np.sin(np.pi*u[:,:,0])**2
                flag=length(c)<target
                lo=np.where(flag[:,None],b0,lo);hi=np.where(flag[:,None],hi,b0)
            flex.append(c);dist.append(np.linalg.norm(finish-p,axis=-1));slack.append(target-dist[-1])
            rads.append(radius(np.concatenate([np.broadcast_to(p-[0,.5,0],(181,1,3)),c,(finish+aim*.5)[:,None,:]],1)))
            result[tag]=np.vstack([base,c[h,1:],tail[1:]]).tolist()
        fixed=np.vstack(fixed);moving=np.vstack(moving);flex=np.stack(flex,axis=1)
        local=(fixed-o)@R+o
        gap=np.minimum(Atest(local).min(1),Stest(local).min(1))-.575
        foots=np.stack([rod(L['d'],L['fsign']*np.radians(abs(f-L['fst']))) for f in ang])
        fp=np.array(L['fp'])
        print("taildist",min(cKDTree(moving[:len(moving)//3-12]).query(moving[len(moving)//3+12:])[0].min(),10),"foot",Ftest((moving-fp)@foots+fp).min(),"closest",moving[Ftest(moving).argmin()],"servo",Stest(moving).min(),flush=True)
        pts=G[iservo].vertices
        ix0=np.where((pts[:,1]>13)&(pts[:,1]<26.5))[0]
        pts=pts[ix0]
        if len(pts)>800:pts=pts[::len(pts)//800+1]
        clear=np.minimum(Ftest((pts-fp)@foots+fp).min(0),Atest(pts))
        
        footgap=Ftest((moving-fp)@foots+fp).min(1)-.575
        # Fixed wires can reach the rotating foot only within its swept sphere.
        radiusFoot=np.linalg.norm(L['foot_pts']-fp,axis=1).max()+1.2
        Fgap=np.broadcast_to(footgap,(181,181)).copy()
        for z in ang:
            test=np.vstack([local[z],(flex[z].reshape(-1,3)-o)@R[z]+o])
            near=test[np.linalg.norm(test-fp,axis=-1)<radiusFoot]
            if len(near):
                for j in range(0,len(near),75):
                    Fgap[z]=np.minimum(Fgap[z],Ftest((near[j:j+75]-fp)@foots+fp).min(1)-.575)
        # Transform flex and moving upper run into the rotating frame for clip and body checks.
        f=flex.reshape(181,-1,3)
        gap=np.minimum(gap,Atest((f-o)@R+o).min(1)-.575)
        board=sdf(G[2],2)
        mbody=(moving-o)@R.transpose(0,2,1)+o
        gap=np.minimum(gap,board(np.concatenate((mbody,f),axis=1)).min(1)-.575)
        # Distinct swept legs cannot hit a flex portion if below the lowest arc point.
        print("height",name,f[:,:,1].min(),max((fp+(L["foot_pts"]-fp)@U.T)[:,1].max() for U in foots))
        gap=np.minimum(gap,np.array([cKDTree(fixed).query(v)[0].min()-1.15 for v in mbody]))
        rr=np.min(rads,axis=0)
        error=np.max(abs(length(flex)-29.5),axis=1)
        strands=np.array([min(cKDTree(v[j]).query(v[k])[0].min() for j,k in [(0,1),(1,2),(0,2)])-1.15 for v in flex])
        # Exclude the first and last 3 mm near intentional end connections.
        for idx,v in enumerate(flex):
            for wire in v:
                l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(wire,axis=0),axis=1))]
                mid=wire[(l>3)&(l<l[-1]-3)]
                gap[idx]=min(gap[idx],cKDTree(np.vstack([fixed,mbody[idx]])).query(mid)[0].min()-1.15)
        print(name,'tip',end.round(1),'tail clearance',Atest(moving).min()-.575,'stand',gap[h],footgap[L['fst']],rr[h],strands[h],'range',rr.min(),rr.max(),gap.min(),Fgap.min(),strands.min(),flush=True)
        for i in (0,45,75,90,100,105,135,180):
            if abs(i-h)<=55:print(name,i,round(rr[i],2),round(gap[i],2),round(strands[i],2),np.round(fixed[Atest(local[i]).argmin()],2),round(Atest(local[i]).min()-.575,2),round(Stest(local[i]).min()-.575,2))
        print("usable" ,ang[(gap>.3)&(strands>0)&(rr>2.5)&(Fgap.min(1)>.3)][::10],flush=True)
        for z in ang:
            rows.append([name,z,round(max(d[z] for d in dist),3),round(min(d[z] for d in slack),3),round(rr[z],3),round(gap[z],3),round(strands[z],3),round(Fgap[z].min(),3),int((Fgap[z]<.3).sum()),round(error[z],4)])
        frames[name]=flex.round(3).tolist()
        points[name]=(fixed,moving,flex,R,o)
        candidates[name]=Fgap
    # Pairwise cable clearance over all independent poses in the central ±15 degrees.
    trees={}
    for name,(fixed,moving,flex,R,o) in points.items():
        h=LEGS[name]["hs"]
        sel=slice(90,181) if h==135 else slice(0,101 if name=='RR' else 91)
        trees[name]=np.vstack([fixed,flex[sel].reshape(-1,3),((moving-o)@R[sel].transpose(0,2,1)+o).reshape(-1,3)])
    for i,k in enumerate(trees):
        for m in list(trees)[i+1:]:
            print("cable pair",k,m,round(cKDTree(trees[k]).query(trees[m])[0].min()-1.15,3))
    np.savez_compressed(q/'footgap.npz',**candidates)
    (q/'legs.json').write_text(json.dumps(result))
    (q/'motion.json').write_text(json.dumps(frames))
    with (q/'angles.csv').open('w',newline='') as f:csv.writer(f).writerows([['leg','hip','longest_chord','excess','min_radius','fixed_gap','strand_gap','foot_min','foot_warning_count','length_error'],*rows])
if __name__=='__main__':run()
