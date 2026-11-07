'use strict';
const $=id=>document.getElementById(id);
const fields=['kind','size','wall','start_id'];
let doc=null, view='flat', revision=0, timer=null, yaw=.65, pitch=-.4, drag=null;
const canvas=$('drawing'),ctx=canvas.getContext('2d');
try { const saved=JSON.parse(localStorage.getItem('cube-tag-settings')||'{}'); for(const k of fields)if(saved[k]!==undefined)$(k).value=saved[k]; } catch {}
function parameters(){return Object.fromEntries(fields.map(k=>[k,$(k).value]));}
function fail(message){$('error').hidden=false;$('error').textContent=message;$('retry').hidden=false;$('download').disabled=true;for(const k of fields)$(k).setAttribute('aria-invalid',String(message.startsWith(k+':')));}
async function refresh(){
 const current=++revision;$('download').disabled=true;
 try {
  const values=parameters();localStorage.setItem('cube-tag-settings',JSON.stringify(values));
  const response=await fetch('/api/cube/preview?'+new URLSearchParams(values));
  const result=await response.json();if(current!==revision)return;
  if(!response.ok)throw new Error(result.error||'Preview failed. Retry with the same settings.');
  doc=result;$('error').hidden=true;$('retry').hidden=true;for(const k of fields)$(k).removeAttribute('aria-invalid');
  $('download').disabled=false;$('identity').textContent=doc.cube_id+' / LAYOUT V1';
  $('previewTitle').textContent=doc.spec.kind==='cube'?'Six faces. One target.':'Hinge first.';
  $('kindHelp').textContent=doc.spec.kind==='cube'?'Six faces with unique IDs. Pen-weld the plain seams after folding.':'Two 25 mm nominal faces. Same hinge and wall construction as the cube.';
  $('dimensions').textContent=doc.spec.extent.map(x=>x.toFixed(1)).join(' × ')+' mm · fits P1S with 5 mm margins';
  $('ids').textContent=doc.faces.map(f=>f.id).join(' / ');$('markerSize').textContent=doc.spec.marker_size.toFixed(3)+' mm black square';draw();
 } catch(e){if(current===revision)fail(e.message==='Failed to fetch'?'Local generator unavailable. Start controller_server.py, then use Retry preview. Your settings are preserved.':e.message);}
}
for(const k of fields)$(k).addEventListener('input',()=>{revision++;$('download').disabled=true;clearTimeout(timer);timer=setTimeout(refresh,180);});
$('settings').addEventListener('submit',e=>e.preventDefault());$('retry').onclick=refresh;
for(const mode of ['flat','folded'])$(mode).onclick=()=>{view=mode;for(const v of ['flat','folded']){$(v).classList.toggle('active',v===view);$(v).setAttribute('aria-pressed',String(v===view));}draw();};
$('download').onclick=async()=>{
 const exportDoc=doc;const snapshot=JSON.stringify(parameters());$('download').disabled=true;$('download').textContent='Building meshes…';
 try{
  const response=await fetch('/api/cube/download?'+new URLSearchParams(JSON.parse(snapshot)));
  if(!response.ok){const error=await response.json();throw new Error(error.error||'Mesh generation failed. Retry the download.');}
  const blob=await response.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`${exportDoc.spec.kind}-${exportDoc.cube_id}.zip`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }catch(e){fail('Download failed: '+e.message+'. Your settings are preserved; retry the preview and download again.');}
 finally{$('download').textContent='Download print kit ↓';if(snapshot===JSON.stringify(parameters())&&$('error').hidden)$('download').disabled=false;}
};
function polygon(points,color){ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.closePath();ctx.fillStyle=color;ctx.fill();}
function draw(){
 ctx.clearRect(0,0,1000,720);ctx.fillStyle='#f1f3e9';ctx.fillRect(0,0,1000,720);
 ctx.fillStyle='#d9decc';for(let x=20;x<1000;x+=24)for(let y=20;y<720;y+=24){ctx.beginPath();ctx.arc(x,y,1,0,Math.PI*2);ctx.fill();}
 if(!doc)return;
 $('viewHelp').textContent=view==='flat'?'Top view · outside patterns are mirrored on the bed.':'Ideal 90° folds · drag to rotate · labels are inside.';
 if(view==='flat')drawFlat();else drawFolded();
}
function drawFlat(){
 const s=doc.spec,p=s.pitch,f=p-.4,scale=Math.min(810/s.extent[0],560/s.extent[1]);
 const ox=(1000-s.extent[0]*scale)/2,oy=(720+s.extent[1]*scale)/2;
 const pt=(x,y)=>[ox+x*scale,oy-y*scale];
 const edges=s.kind==='cube'?[[0,1],[0,2],[0,3],[0,4],[2,5]]:[[0,1]];
 ctx.strokeStyle='#b7c797';ctx.lineWidth=4;
 for(const [a,b] of edges){const ga=doc.faces[a].grid,gb=doc.faces[b].grid;ctx.beginPath();ctx.moveTo(...pt(ga[0]*p+f/2,ga[1]*p+f/2));ctx.lineTo(...pt(gb[0]*p+f/2,gb[1]*p+f/2));ctx.stroke();}
 for(const face of doc.faces){
  const x=face.grid[0]*p,y=face.grid[1]*p;
  polygon([pt(x,y),pt(x+f,y),pt(x+f,y+f),pt(x,y+f)],'#fff');
  ctx.strokeStyle='#c3cbb5';ctx.lineWidth=1;ctx.stroke();
  const a=s.marker_size,cell=a/6,margin=(f-a)/2;
  for(let r=0;r<6;r++)for(let c=0;c<6;c++)if(face.bits[r][c]===0){const px=x+margin+(5-c)*cell,py=y+margin+(5-r)*cell;polygon([pt(px,py),pt(px+cell,py),pt(px+cell,py+cell),pt(px,py+cell)],'#172015');}
  ctx.fillStyle='#5d6b50';ctx.font='12px system-ui';ctx.textAlign='center';ctx.fillText('ID '+face.id,...pt(x+f/2,y+f-1.3));
 }
 ctx.textAlign='left';ctx.fillStyle='#77836a';ctx.font='12px system-ui';ctx.fillText('PATTERN PREVIEW · hinge gaps exaggerated on screen',32,690);
}
function rotate(v){const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);const x=v[0]*cy+v[2]*sy,z=-v[0]*sy+v[2]*cy;return[x,v[1]*cp-z*sp,v[1]*sp+z*cp];}
function drawFolded(){
 const s=doc.spec,scale=390/s.size;const project=v=>{const q=rotate(v);return[500+q[0]*scale,360-q[1]*scale];};
 const point=(face,x,y)=>face.center_mm.map((v,i)=>v+x*face.right[i]+y*face.down[i]);
 const faces=doc.faces.filter(f=>rotate(f.outward)[2]>0).sort((a,b)=>rotate(a.center_mm)[2]-rotate(b.center_mm)[2]);
 for(const face of faces){
  const h=(s.pitch-.4)/2;const corners=[[-h,-h],[h,-h],[h,h],[-h,h]].map(([x,y])=>project(point(face,x,y)));
  const brightness=Math.round(225+25*rotate(face.outward)[2]);polygon(corners,`rgb(${brightness},${brightness+1},${brightness-3})`);ctx.strokeStyle='#a2ac94';ctx.lineWidth=1;ctx.stroke();
  const a=s.marker_size,cell=a/6;
  for(let r=0;r<6;r++)for(let c=0;c<6;c++)if(face.bits[r][c]===0){const x=-a/2+c*cell,y=-a/2+r*cell;polygon([[x,y],[x+cell,y],[x+cell,y+cell],[x,y+cell]].map(([u,v])=>project(point(face,u,v))),'#162013');}
 }
 ctx.fillStyle='#77836a';ctx.font='12px system-ui';ctx.textAlign='left';ctx.fillText('OUTSIDE VIEW · ideal assembly, not a measured calibration',32,690);
}
canvas.addEventListener('pointerdown',e=>{if(view!=='folded')return;drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);});
canvas.addEventListener('pointermove',e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*.008;pitch+=(e.clientY-drag[1])*.008;drag=[e.clientX,e.clientY];draw();});
canvas.addEventListener('pointerup',()=>drag=null);canvas.addEventListener('pointercancel',()=>drag=null);
refresh();
