from pathlib import Path
import json,csv,numpy as np
s=Path('docs/assembly-r8/source');w=s.parent;v=s/'draw';audit=w/'audit'
def edit(p,*pairs):
 a=p.read_text(encoding='utf-8-sig')
 for x,y in pairs:a=a.replace(x,y)
 p.write_text(a,encoding='utf8')
m=json.load(open(s/'motion.json'));r=list(csv.DictReader(open(s/'angles.csv')));f=np.load(s/'footgap.npz')
for k in m:
 data=[[float(row[v]) for v in ('excess','min_radius','fixed_gap','strand_gap','length_error')] for row in r if row['leg']==k]
 m[k]=[np.array(m[k])[:,:,::2].tolist(),data,np.round(f[k].astype(float),3).tolist()]
cmd={}
for row in csv.reader(open(audit/'commands.csv',encoding='utf-8-sig')):
 if row[0]!='command':cmd.setdefault(row[0],[]).append(row[1:])
a=Path('docs/assembly-r7/Sesame-R7-Motion.html').read_text(encoding='utf8')
a=a[:a.index('const data=')]+'const actions='+json.dumps(cmd)+';const data='+json.dumps(m,separators=(',',':'))+a[a.index(';\nconst el='):]
a=a.replace('R7','R8').replace('Math.abs(a-c)>15',"(c===45?a>(k==='RR'?100:90):a<90)").replace('超出建議斷電試擺區間','超出內建動作髖角範圍').replace('只供斷電試擺，仍需核對實物','髖角在命令範圍內，須核對實物').replace('<select id="leg">','''<select id="action"></select> <select id="leg">''').replace('<p>髖角','''<p>指令　<input type="range" id="step" min="1" value="1"><b id="status"></b></p><div id="readout"></div><p>髖角''')
a=a[:a.index("el('home').onclick")]+"""
let labels='前進 後退 左轉 右轉 休息 站立 揮手 跳舞 游泳 指向 伏地挺身 鞠躬 賣萌 搞怪 蠕動 搖擺 聳肩 裝死 螃蟹'.split(' ');
Object.keys(actions).forEach((k,i)=>el('action').add(new Option(labels[i]+' / '+k,k)));
function replay(){
let k=el('leg').value,rows=actions[el('action').value],step=el('step');
step.max=rows.length;
let [ms,ch,deg,...p]=rows[step.value-1], [i,j]={FL:[2,6],FR:[0,5],RL:[3,7],RR:[1,4]}[k];
el('hip').value=p[i];el('knee').value=p[j];
el('status').textContent=step.value+' / '+rows.length;
el('readout').textContent=ms+' ms　寫入 '+ch+' = '+deg+'°　｜　'+'R1 R2 L1 L2 R4 R3 L3 L4'.split(' ').map((n,x)=>n+' '+p[x]+'°').join('　');
draw(false)}
el('leg').onchange=el('step').oninput=replay;
el('action').onchange=()=>{el('step').value=1;replay()};
el('home').onclick=()=>{el('action').value='stand';el('step').max=8;el('step').value=8;replay()};
el('hip').oninput=el('knee').oninput=()=>{el('status').textContent='自訂';el('readout').textContent='手動位置未必是韌體命令';draw(false)};
replay()
</script></html>"""
(w/'Sesame-R8-Motion.html').write_text(a,encoding='utf8')
