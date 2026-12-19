<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sesame R8 ｜ 互動組裝圖</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#152f48;background:#f5f8fb;font:16px "Microsoft JhengHei",sans-serif;display:flex;flex-direction:column;height:100dvh}
header,footer{padding:16px 4vw;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}header{border-bottom:1px solid #ccdae4}
strong{color:#006b72;letter-spacing:2px}main{flex:1;min-height:0;position:relative}canvas{width:100%;height:100%;touch-action:none;cursor:grab}canvas:active{cursor:grabbing}
footer{border-top:1px solid #ccdae4;background:white;justify-content:center}button,select{color:inherit;background:white;border:1px solid #b5c8d7;font:inherit;padding:7px 13px;border-radius:7px;cursor:pointer}
button:hover{background:#d2edec}input{accent-color:#006b72;width:min(360px,42vw)}small{display:block;text-align:center;color:#465e72;padding:4px 8px 11px}output{font-weight:bold;color:#006b72;min-width:52px}
</style>
<header><strong>SESAME　/　R8</strong><b>互動組裝與爆炸圖</b><select id="mode"><option>完整機器人</option><option>語音盒</option><option>機身與供電</option><option>四腿與舵機</option><option>線束及固定點</option></select></header>
<main><canvas id="model"></canvas></main>
<footer><button id="inward">組裝</button><input type="range" min="0" max="100" value="0" id="level" aria-label="分解程度"><button id="outward">爆炸</button><output id="percent">0%</output><button id="home">回到預設視角</button><button id="plus">＋</button><button id="minus">－</button></footer>
<small id="tip">拖曳旋轉　·　滾輪縮放　·　按住 Shift 拖曳平移　·　分解方向僅供辨識，實際裝配請見圖冊</small>
<script>
const by=id=>document.getElementById(id),cv=by('model'),gl=cv.getContext('webgl2',{antialias:true,alpha:false}),mode=by('mode'),level=by('level')
if(!gl){by('tip').textContent='需啟用 WebGL 2。也可直接查看同資料夾中的 PDF。';throw Error('WebGL2')}
const info=METADATA,buf=Uint8Array.from(atob('DATAFILE'),c=>c.charCodeAt(0)),dv=new DataView(buf.buffer),size=dv.getUint32(12,true),j=JSON.parse(new TextDecoder().decode(buf.subarray(20,20+size))),offset=28+size
const pg=gl.createProgram()
function shader(type,source){const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));gl.attachShader(pg,s)}
shader(gl.VERTEX_SHADER,`#version 300 es
layout(location=0) in vec3 pos;uniform vec3 shift,center;uniform mat3 rot;uniform vec2 scale,pan;out vec3 p;
void main(){p=rot*(pos-shift-center);gl_Position=vec4(p.xy*scale+pan,-p.z/650.,1.);}`)
shader(gl.FRAGMENT_SHADER,`#version 300 es
precision highp float;in vec3 p;uniform vec3 col;out vec4 color;
void main(){vec3 n=normalize(cross(dFdx(p),dFdy(p)));float k=.62+.42*max(dot(n,normalize(vec3(-.5,.8,.55))),0.)+.11*n.z;color=vec4(col*k,1.);}`)
gl.linkProgram(pg);if(!gl.getProgramParameter(pg,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pg));gl.useProgram(pg)
const loc=n=>gl.getUniformLocation(pg,n),gpu=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,gpu);gl.bufferData(gl.ARRAY_BUFFER,buf.subarray(offset),gl.STATIC_DRAW)
const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,buf.subarray(offset),gl.STATIC_DRAW)
function acc(i){const a=j.accessors[i],v=j.bufferViews[a.bufferView];return {...a,off:(v.byteOffset||0)+(a.byteOffset||0)}}
let parts=j.meshes.map(m=>{let a=m.primitives[0];return {...info[m.name],v:acc(a.attributes.POSITION),i:acc(a.indices)}})
const pixels=new Float32Array(PIXEL_DATA),screen=gl.createBuffer()
gl.bindBuffer(gl.ARRAY_BUFFER,screen);gl.bufferData(gl.ARRAY_BUFFER,pixels,gl.STATIC_DRAW)
let yaw,el,zoom,pan,drag
function reset(){yaw=mode.selectedIndex===0?(+level.value>40?1.27:.74):1.24;el=.37;zoom=1;pan=[0,0];draw()}
function draw(){
let w=cv.width,h=cv.height,k=+level.value/100;by('percent').textContent=level.value+'%'
let p=parts.filter(m=>!mode.selectedIndex||(mode.selectedIndex===4?m.wire:m.group===mode.selectedIndex))
let lo=[1e4,1e4,1e4],hi=lo.map(v=>-v)
for(let m of p)for(let a=0;a<3;a++){let s=m.d[a]*(1-k);lo[a]=Math.min(lo[a],m.v.min[a]-s);hi[a]=Math.max(hi[a],m.v.max[a]-s)}
let c=lo.map((v,i)=>(v+hi[i])/2),rad=hi.map((v,i)=>v-lo[i]),l=Math.sin(yaw),b=Math.cos(yaw),e=Math.sin(el),f=Math.cos(el)
let sc=1.82*zoom*Math.min(w/(Math.abs(l)*rad[0]+Math.abs(b)*rad[2]),h/(e*(Math.abs(b)*rad[0]+Math.abs(l)*rad[2])*Math.sign(e)+f*rad[1]))
gl.viewport(0,0,w,h);gl.clearColor(.96,.974,.985,1);gl.enable(gl.DEPTH_TEST);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
gl.uniformMatrix3fv(loc('rot'),false,[l,b*e,-b*f,0,f,e,b,-l*e,l*f]);gl.uniform3fv(loc('center'),c);gl.uniform2f(loc('scale'),sc/w,sc/h);gl.uniform2fv(loc('pan'),pan)
gl.enableVertexAttribArray(0);gl.bindBuffer(gl.ARRAY_BUFFER,gpu)
for(let m of p){gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,m.v.off);gl.uniform3fv(loc('shift'),m.d.map(x=>x*(1-k)));gl.uniform3fv(loc('col'),m.col);gl.drawElements(gl.TRIANGLES,m.i.count,m.i.componentType,m.i.off)}drawFace()
}
function drawFace(){
 if(mode.selectedIndex===0||mode.selectedIndex===2){
 gl.useProgram(pg);gl.bindBuffer(gl.ARRAY_BUFFER,screen);gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0)
 gl.uniform3fv(loc('shift'),info.OLED.d.map(x=>-x*level.value/100));gl.uniform3fv(loc('col'),[1.4,1.5,1.5]);gl.drawArrays(gl.TRIANGLES,0,pixels.length/3)
 }}
function sizeIt(){let r=Math.min(2,window.devicePixelRatio);cv.width=Math.max(1,cv.clientWidth*r);cv.height=Math.max(1,cv.clientHeight*r);draw()}
let limit=(v,a,b)=>Math.max(a,Math.min(b,v))
cv.onpointerdown=a=>{cv.setPointerCapture(a.pointerId);drag=[a.clientX,a.clientY]}
cv.onpointerup=cv.onpointercancel=()=>drag=null
cv.onpointermove=a=>{if(!drag)return;let x=a.clientX-drag[0],y=a.clientY-drag[1];drag=[a.clientX,a.clientY];if(a.shiftKey){pan[0]+=2*x/cv.clientWidth;pan[1]-=2*y/cv.clientHeight}else{yaw-=x*.009;el=limit(el+y*.008,-1.56,1.56)}draw()}
function magnify(q){zoom=limit(zoom*q,.4,7);draw()}
cv.onwheel=a=>{a.preventDefault();magnify(Math.exp(-a.deltaY*.001))}
by('plus').onclick=()=>magnify(1.2);by('minus').onclick=()=>magnify(.83);by('home').onclick=mode.onchange=reset
level.oninput=draw;by('inward').onclick=()=>{level.value=0;reset()};by('outward').onclick=()=>{level.value=100;reset()}
reset();new ResizeObserver(sizeIt).observe(cv)
</script></html>
