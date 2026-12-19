import trimesh as t,numpy as np,base64,json
from pathlib import Path
W=Path(__file__).parent
d=Path('docs/assembly-r8')
a=t.load_scene('docs/assembly-r8/Sesame-R8-Assembled.glb')
b=t.load_scene(d/'Sesame-R8-Exploded.glb')
wires=set(t.load_scene(d/'Sesame-R8-Cables.glb').geometry)
assert len(b.geometry)==321 and set(a.geometry)==set(b.geometry)
meta={}
for i,(k,m) in enumerate(a.geometry.items()):
 g=b.geometry[k]
 shift=g.vertices-m.vertices
 assert np.max(shift.ptp(0) if hasattr(shift,'ptp') else np.ptp(shift,0))<.001
 meta[k]=dict(wire=k in wires,group=3 if 6<=i<=53 else 1 if 3<=i<=5 or 58<=i<=84 else 2,d=shift.mean(0).round(3).tolist(),col=(g.visual.face_colors[0,:3]/255).round(3).tolist())
import re
s=Path('firmware/face-bitmaps.h').read_text(encoding='utf8')
data=s.split('epd_bitmap_idle [] PROGMEM = {')[1].split('}')[0]
idle=np.unpackbits(np.array([int(v,16) for v in re.findall(r'0x([0-9a-fA-F]+)',data)],dtype='u1')).reshape(64,128)
pix=[]
for row,col in np.argwhere(idle):
 v=np.array([[0,0],[1,0],[1,1],[0,1]])
 h=(32-row-v[:,1])*.17
 pp=np.stack([-6.66+h*.342,41.84+h*.9397,2.36+(col+v[:,0]-64)*.17],1)
 pix.extend(pp[[[0,1,2],[0,2,3]]])
html=(W/'view.tpl').read_text(encoding='utf8').replace('PIXEL_DATA',json.dumps(np.array(pix).round(5).flatten().tolist())).replace('METADATA',json.dumps(meta)).replace('DATAFILE',base64.b64encode((d/'Sesame-R8-Exploded.glb').read_bytes()).decode())
(d/'Sesame-R8-Viewer.html').write_bytes(html.encode())
from playwright.sync_api import sync_playwright
with sync_playwright() as api:
 browser=api.chromium.launch(channel='msedge',headless=True,args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
 page=browser.new_page(viewport=dict(width=820,height=720))
 page.on('pageerror',lambda exc:print(exc))
 page.goto((d/'Sesame-R8-Viewer.html').resolve().as_uri())
 for i in range(6):
    if i==1:page.click('#outward')
    if i>1:page.select_option('#mode',index=i-1)
    page.wait_for_timeout(250)
    print(page.evaluate('[gl.getError(),parts.length,level.value,mode.selectedIndex]'))
    page.screenshot(path=str(W/f'html{i}.png'))
 page.mouse.move(360,340);page.mouse.down();page.mouse.move(423,360);page.mouse.up()
 page.click('#plus');page.click('#home')
 assert page.evaluate("gl.getError()===0 && parts.length===321")
 page.goto((d/'Sesame-R8-Motion.html').resolve().as_uri())
 for i in range(19):
    page.select_option('#action',index=i)
    for leg in ('FL','FR','RL','RR'):
        page.select_option('#leg',leg)
        page.evaluate("el('step').value=el('step').max; replay()")
        assert page.locator('polyline').count()==4 and 'NaN' not in page.inner_html('#plot')
 page.select_option('#action','point')
 page.select_option('#leg','RR')
 page.evaluate("el('step').value=3; replay()")
 print(page.inner_text('#stats'))
 page.screenshot(path=str(W/'motion_test.png'))
 browser.close()
