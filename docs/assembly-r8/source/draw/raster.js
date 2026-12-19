const fs=require('fs'), [f,w,h]=process.argv.slice(2),m=+w,n=+h
let b=fs.readFileSync(f),t=new Float32Array(b.buffer,b.byteOffset,b.length/4),z=new Float32Array(m*n).fill(-1e6),rgb=new Uint8Array(3*m*n)
for(let k=0;k<t.length;k+=12){
 let x=t[k],y=t[k+1],a=t[k+3]-x,b=t[k+4]-y,c=t[k+6]-x,d=t[k+7]-y,det=a*d-b*c
 if(Math.abs(det)<1e-6)continue
 let x0=Math.max(0,Math.ceil(x+Math.min(a,c,0))),x1=Math.min(m-1,Math.floor(x+Math.max(a,c,0))),y0=Math.max(0,Math.ceil(y+Math.min(b,d,0))),y1=Math.min(n-1,Math.floor(y+Math.max(b,d,0)))
 for(let j=y0;j<=y1;j++)for(let i=x0;i<=x1;i++){
  let u=((i-x)*d-(j-y)*c)/det,v=((j-y)*a-(i-x)*b)/det
  if(u< -1e-6||v< -1e-6||u+v>1.000001)continue
  let r=m*j+i,h=t[k+2]*(1-u-v)+t[k+5]*u+t[k+8]*v
  if(h>z[r]){z[r]=h;for(let s=0;s<3;s++)rgb[3*r+s]=t[k+9+s]}
 }
}
fs.writeFileSync(f+'.rgb',rgb);fs.writeFileSync(f+'.z',new Uint8Array(z.buffer))
