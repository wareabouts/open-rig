import {controls,arrivals,distanceSamples} from './curves.mjs';
import {sample,total,distanceFactor,motionPlan,aimPoints} from './sequence.mjs';
// Orthographic 3D renderer. Dimensions in metres; only wheel diameter is calibrated.
export function mountRoute(canvas,{select,canEdit=()=>true,commit=()=>{},preview=()=>{},cancel=()=>{},contextMenu=()=>{},selectionPosition=()=>{}}){
 const ctx=canvas.getContext('2d');let yaw=-.55,pitch=.85,zoom=1,pan=[0,0],last=null,drag=null,hits=[];
 let cachedDoc=null,cachedPath=[],cachedAim=[],distancePath=[],badPath=[],renderKey=null,geometry=null,draft=null,handleHits=[];let following=false,onion=false,onionBefore=1,onionAfter=1,onionSpacing=.5,targetHits=[],aimAxis='xy',selectionKind='base',gizmoHits=[];
 const colors={grid:'#303641',text:'#aeb9c8',path:'#73c8c1',rig:'#c3cbd6',wheel:'#555d6e',home:'#e8edf4'};
 function draw(doc,pose,selected,home,time=0){
  last=[doc,pose,selected,home,time];const r=canvas.getBoundingClientRect(),w=r.width,h=r.height,dpr=devicePixelRatio||1;
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);}
  const nextKey=[w,h,dpr,yaw,pitch,zoom,following,onion,onion?time:0,...pan,pose.x,pose.y,pose.heading,pose.pan,pose.tilt,pose.roll,pose.tx,pose.ty,pose.tz,selected,home?.x,home?.y,doc.units].join('|');
  if(cachedDoc===doc&&renderKey===nextKey)return;
  renderKey=nextKey;
  if(cachedDoc!==doc){
   cachedDoc=doc;cachedPath=[];cachedAim=[];distancePath=[];badPath=[];
   const bad=new Set((motionPlan(doc)?.issues||[]).filter(issue=>issue.track!=='gimbal').map(issue=>issue.index));
   // Sample every segment, so a long hold cannot consume all spatial resolution.
   const times=arrivals(doc),sampleTimes=new Set([0,total(doc)]);
   for(const points of [doc.points,...(doc.gimbalPoints?[doc.gimbalPoints]:[])]){const times=arrivals({points});points.forEach((p,i)=>{sampleTimes.add(times[i]);sampleTimes.add(times[i]+p.wait);if(i)for(let j=1;j<64;j++)sampleTimes.add(times[i-1]+points[i-1].wait+p.duration*j/64);});}
   if(doc.points.length||doc.gimbalPoints?.length)for(const t of [...sampleTimes].sort((a,b)=>a-b)){
    const s=sample(doc,t),p=s.pose,next=[p.x,p.y,.015],previous=cachedPath.at(-1);
    if(bad.has(s.index)&&previous)badPath.push([previous,next]);
    distancePath.push({t,distance:(distancePath.at(-1)?.distance||0)+(previous?Math.hypot(next[0]-previous[0],next[1]-previous[1]):0)});
    cachedPath.push(next);if(doc.rig?.aimMode==='target'&&[p.tx,p.ty,p.tz].every(Number.isFinite))cachedAim.push([p.tx,p.ty,p.tz]);
   }
  }
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);if(!w||!h)return;
  const pts=[...doc.points,...(doc.rig?.aimMode==='target'?aimPoints(doc).filter(p=>Number.isFinite(p.tx)).map(p=>({x:p.tx,y:p.ty})):[]),pose,home||{x:0,y:0}],range=following?2.6:Math.max(2,...pts.map(p=>Math.max(Math.abs(p.x),Math.abs(p.y))))+.6;
  const scale=drag?.edit?drag.geometry.scale:Math.min(w/(range*2.6),h/(range*1.6+1.5))*zoom;
  geometry={scale,yaw,pitch};
  const project=([x,y,z=0])=>{if(following){x-=pose.x;y-=pose.y;}let a=x*Math.cos(yaw)-y*Math.sin(yaw),b=x*Math.sin(yaw)+y*Math.cos(yaw);return [w/2+a*scale+pan[0],h*.67-b*Math.sin(pitch)*scale-z*Math.cos(pitch)*scale+pan[1]];};
  let ghostColor=null;
  function line(points,color,width=1,fill){if(ghostColor){color=ghostColor;if(fill)fill=ghostColor;}ctx.beginPath();points.forEach((p,i)=>{const [x,y]=project(p);i?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.strokeStyle=color;ctx.lineWidth=width;if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill();}ctx.stroke();}
  function label(p,text,color=colors.text){const [x,y]=project(p);ctx.fillStyle=color;ctx.fillText(text,x+5,y-5);}
  ctx.font='11px Gabarito, sans-serif';
  const unit=distanceFactor(doc.units),pathExtent=Math.max(2,...cachedPath.map(p=>Math.max(Math.abs(p[0]),Math.abs(p[1])))),step=unit*Math.max(1,Math.ceil(pathExtent/(unit*10)));
  // Fade only the ground layer. The mask is a world-space circle, projected
  // with the floor, so navigation does not turn it into a screen-space vignette.
  const ground=[...cachedPath,[pose.x,pose.y,0]],xs=ground.map(p=>p[0]),ys=ground.map(p=>p[1]);
  const cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2;
  const radius=Math.max(2,...ground.map(p=>Math.hypot(p[0]-cx,p[1]-cy)))+2;
  const gridStep=step*Math.max(1,Math.ceil(radius/step/45));
  const loX=Math.floor((cx-radius)/gridStep)*gridStep,hiX=cx+radius,loY=Math.floor((cy-radius)/gridStep)*gridStep,hiY=cy+radius;
  for(let x=loX;x<=hiX;x+=gridStep)line([[x,loY,0],[x,hiY,0]],colors.grid);
  for(let y=loY;y<=hiY;y+=gridStep)line([[loX,y,0],[hiX,y,0]],colors.grid);
  const center=project([cx,cy,0]),ex=project([cx+1,cy,0]),ey=project([cx,cy+1,0]);
  ctx.save();ctx.globalCompositeOperation='destination-in';
  ctx.transform(ex[0]-center[0],ex[1]-center[1],ey[0]-center[0],ey[1]-center[1],center[0],center[1]);
  const fog=ctx.createRadialGradient(0,0,0,0,0,radius);
  if(fog){fog.addColorStop(0,'#000');fog.addColorStop(.55,'#000');fog.addColorStop(.8,'rgba(0,0,0,.55)');fog.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=fog;ctx.fillRect(-radius*3,-radius*3,radius*6,radius*6);}
  ctx.restore();
  line([[0,0,0],[unit,0,0]],'#d67d7d',2);label([unit,0,0],'X');line([[0,0,0],[0,unit,0]],'#8fb995',2);label([0,unit,0],'Y · forward');
  if(cachedPath.length)line(cachedPath,colors.path,2);for(const segment of badPath)line(segment,'#e5b16b',2);
  if(cachedAim.length)line(cachedAim,'#d296ed',1.5);
  hits=[];doc.points.forEach(p=>{const [x,y]=project([p.x,p.y,.03]);hits.push({x,y,id:p.id});ctx.beginPath();ctx.arc(x,y,p.id===selected?6:4,0,Math.PI*2);ctx.fillStyle=p.id===selected?'#fff':colors.path;ctx.fill();label([p.x,p.y,.05],p.name);});
  handleHits=[];
  const selectedIndex=doc.points.findIndex(p=>p.id===selected);
  for(const [index,side] of [[selectedIndex,2],[selectedIndex+1,0]]){
   if(selectedIndex<0||index<1||index>=doc.points.length)continue;
   const a=doc.points[index-1],b=doc.points[index];if(b.curveMix?.x||b.curveMix?.y)continue;const anchor=side===0?a:b;
   const hx=anchor.x+controls(a,b,'x')[side+1],hy=anchor.y+controls(a,b,'y')[side+1];
   line([[anchor.x,anchor.y,.035],[hx,hy,.035]],colors.text,1);
   let [sx,sy]=project([hx,hy,.035]);const [ax,ay]=project([anchor.x,anchor.y,.035]);if(Math.hypot(sx-ax,sy-ay)<18){sx=ax+(side===0?22:-22);sy=ay-12;ctx.beginPath();ctx.moveTo(ax,ay);ctx.lineTo(sx,sy);ctx.strokeStyle=colors.text;ctx.stroke();}ctx.beginPath();ctx.arc(sx,sy,5,0,Math.PI*2);ctx.fillStyle=colors.rig;ctx.fill();ctx.strokeStyle=colors.path;ctx.stroke();
   handleHits.push({x:sx,y:sy,worldX:hx,worldY:hy,index,side});
  }
  targetHits=[];
  if(doc.rig?.aimMode==='target'){
   const aimList=aimPoints(doc),aimIndex=aimList.findIndex(p=>p.id===selected);
   for(const p of aimList){
    if(![p.tx,p.ty,p.tz].every(Number.isFinite))continue;
    const target=[p.tx,p.ty,p.tz],[x,y]=project(target);targetHits.push({x,y,id:p.id});
    sphere(p);label(target,'Aim '+p.name,'#d296ed');
    if(p.id===selected){ctx.beginPath();ctx.arc(x,y,10,0,Math.PI*2);ctx.strokeStyle='#fff';ctx.stroke();const at=sample(doc,arrivals({points:aimList})[aimList.indexOf(p)]).pose;line([[at.x,at.y,1.1],target],colors.text);}
   }
   for(const [index,side] of [[aimIndex,2],[aimIndex+1,0]]){
    if(aimIndex<0||index<1||index>=aimList.length)continue;
    const a=aimList[index-1],b=aimList[index],anchor=side===0?a:b;
    if(b.curveMix?.tx||b.curveMix?.ty){label([anchor.tx,anchor.ty,anchor.tz+.15],'Compound aim curve: choose a graph preset to edit handles','#d296ed');continue;}
    const world=['tx','ty','tz'].map(k=>anchor[k]+controls(a,b,k)[side+1]);
    if(!world.every(Number.isFinite))continue;
    line([[anchor.tx,anchor.ty,anchor.tz],world],'#d296ed');
    let [x,y]=project(world);const [ax,ay]=project([anchor.tx,anchor.ty,anchor.tz]);
    if(Math.hypot(x-ax,y-ay)<20){x=ax+(side===0?26:-26);y=ay-18;ctx.beginPath();ctx.moveTo(ax,ay);ctx.lineTo(x,y);ctx.strokeStyle='#d296ed';ctx.stroke();}
    ctx.beginPath();ctx.arc(x,y,6,0,Math.PI*2);ctx.fillStyle='#d296ed';ctx.fill();
    handleHits.push({x,y,index,side,aim:true,worldX:world[0],worldY:world[1],worldZ:world[2]});
   }
  }
  if(home){line([[home.x-.12,home.y,0],[home.x+.12,home.y,0]],colors.home,2);line([[home.x,home.y-.12,0],[home.x,home.y+.12,0]],colors.home,2);label([home.x,home.y,0],'Home');}
  function sphere(p,alpha=1){
   if(doc.rig?.aimMode!=='target'||![p.tx,p.ty,p.tz].every(Number.isFinite))return;
   const [x,y]=project([p.tx,p.ty,p.tz]),radius=Math.max(5,Math.min(12,scale*.1));
   ctx.save();ctx.globalAlpha=alpha;ctx.beginPath();ctx.arc(x,y,radius,0,Math.PI*2);ctx.fillStyle=ghostColor||colors.path;ctx.fill();ctx.strokeStyle=ghostColor||'#bcebe7';ctx.lineWidth=1;ctx.stroke();
   ctx.beginPath();ctx.ellipse(x,y,radius*.45,radius,0,0,Math.PI*2);ctx.strokeStyle=ghostColor||'#3b7773';ctx.stroke();ctx.beginPath();ctx.arc(x-radius*.3,y-radius*.3,radius*.22,0,Math.PI*2);ctx.fillStyle=ghostColor||'#e4fffd';ctx.fill();ctx.restore();
  }
  function rig(pose,alpha=1,tint=null){const previousTint=ghostColor;ghostColor=tint;ctx.save();ctx.globalAlpha=alpha;
  const angle=pose.heading*Math.PI/180;
  const local=([x,y,z])=>[pose.x+x*Math.cos(angle)+y*Math.sin(angle),pose.y-x*Math.sin(angle)+y*Math.cos(angle),z];
  // Tripod feet, 80 mm wheels and head. Other dimensions are illustrative.
  const track=doc.rig?.track||.6,offset=doc.rig?.offset||.22,radius=(doc.rig?.wheel||.08)/2;const feet=[[-track/2,offset,radius],[track/2,offset,radius],[0,-.34,radius]];line([local(feet[0]),local(feet[1])],colors.text,1);
  feet.forEach(foot=>{line([local(foot),local([0,0,.85])],colors.rig,4);const rim=[];for(let i=0;i<=20;i++){const a=i/20*Math.PI*2;rim.push(local([foot[0],foot[1]+radius*Math.sin(a),radius+radius*Math.cos(a)]));}line(rim,colors.wheel,4);});
  line([local([0,0,.85]),local([0,0,1.08])],colors.rig,6);
  const cameraPoint=([x,y,z])=>{const roll=(pose.roll||0)*Math.PI/180,tilt=pose.tilt*Math.PI/180,panAngle=pose.pan*Math.PI/180;const rx=x*Math.cos(roll)-z*Math.sin(roll),rz=x*Math.sin(roll)+z*Math.cos(roll);const ty=y*Math.cos(tilt)-rz*Math.sin(tilt),tz=y*Math.sin(tilt)+rz*Math.cos(tilt);return local([rx*Math.cos(panAngle)+ty*Math.sin(panAngle),-rx*Math.sin(panAngle)+ty*Math.cos(panAngle),1.1+tz]);};
  const box=[[-.09,-.08,-.06],[.09,-.08,-.06],[.09,.12,-.06],[-.09,.12,-.06],[-.09,-.08,.06],[.09,-.08,.06],[.09,.12,.06],[-.09,.12,.06]].map(cameraPoint);
  for(const face of [[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])line(face.map(i=>box[i]),colors.rig,1,'#394551');
  // Illustrative 16:9 camera frustum, horizontal FOV 50°, not a calibrated lens.
  const depth=.9,halfWidth=depth*Math.tan(25*Math.PI/180),halfHeight=halfWidth*9/16;
  const frame=[[-halfWidth,depth+.12,-halfHeight],[halfWidth,depth+.12,-halfHeight],[halfWidth,depth+.12,halfHeight],[-halfWidth,depth+.12,halfHeight]].map(cameraPoint);
  line([...frame,frame[0]],colors.path,1.5);
  for(const corner of frame)line([cameraPoint([0,.12,0]),corner],colors.path,1);
  line([cameraPoint([-.08,depth+.12,halfHeight]),cameraPoint([0,depth+.12,halfHeight+.10]),cameraPoint([.08,depth+.12,halfHeight])],colors.path,1.5);
  line([local([0,0,.02]),local([0,.55,.02])],'#fff',2);
  sphere(pose,alpha);ctx.restore();ghostColor=previousTint;}
  if(onion&&doc.points.length>1){
   for(const ghost of distanceSamples(distancePath,time,onionSpacing,onionBefore,onionAfter)){
    const p=sample(doc,ghost.time).pose,fade=1/ghost.step;const tint=ghost.sign<0?'#70aaff':'#ff8585';rig(p,(ghost.sign<0?.16:.26)*fade,tint);
    ctx.save();ctx.globalAlpha=.55*fade;label([p.x,p.y,.9],(ghost.sign<0?'−':'+')+Number((ghost.step*onionSpacing/unit).toFixed(2))+' '+doc.units,tint);ctx.restore();
   }
  }
  rig(pose);
  const chosen=doc.points.find(p=>p.id===selected)||aimPoints(doc).find(p=>p.id===selected),isAim=doc.gimbalPoints?doc.gimbalPoints.some(p=>p.id===selected):selectionKind==='aim';
  const anchor=chosen?(isAim&&doc.rig?.aimMode==='target'?[chosen.tx,chosen.ty,chosen.tz]:[chosen.x,chosen.y,.03]):null;
  gizmoHits=[];
  if(chosen&&doc.rig?.aimMode==='target'&&isAim){
   const origin=[chosen.tx,chosen.ty,chosen.tz],start=project(origin);
   for(const [axis,k,color] of [[0,'tx','#ee8585'],[1,'ty','#8cdb9b'],[2,'tz','#82afff']]){
    const world=[...origin];world[axis]+=1;const q=project(world);let vx=q[0]-start[0],vy=q[1]-start[1];
    // Top view collapses Z; expose a diagonal height handle instead.
    if(Math.hypot(vx,vy)<scale*.12){vx=scale*.7;vy=scale*.7;}
    const length=Math.hypot(vx,vy),dx=vx/length,dy=vy/length,end=[start[0]+dx*62,start[1]+dy*62];
    ctx.beginPath();ctx.moveTo(start[0]+dx*14,start[1]+dy*14);ctx.lineTo(...end);ctx.strokeStyle=color;ctx.lineWidth=3;ctx.stroke();
    ctx.beginPath();ctx.moveTo(...end);ctx.lineTo(end[0]-dx*10-dy*5,end[1]-dy*10+dx*5);ctx.lineTo(end[0]-dx*10+dy*5,end[1]-dy*10-dx*5);ctx.closePath();ctx.fillStyle=color;ctx.fill();ctx.fillText(['X','Y','Z'][axis],Math.max(5,Math.min(w-15,end[0]+5)),Math.max(12,Math.min(h-5,end[1]-5)));
    gizmoHits.push({id:chosen.id,k,x:start[0],y:start[1],dx,dy,vx,vy});
   }
  }
  selectionPosition(anchor&&!drag?{id:chosen.id,name:chosen.name,point:project(anchor),width:w,height:h}:null);
  ctx.fillStyle=colors.text;ctx.fillText(`Grid ${Number((gridStep/unit).toFixed(2))} ${doc.units} · wheels ${Math.round((doc.rig?.wheel||.08)*1000)} mm · estimated rig`,12,20);ctx.fillText(doc.rig?.aimMode==='target'?`Aim ball / handle: ${aimAxis==='z'?'height':'XY'} · empty: orbit · right-drag: pan`:'Point / handle: drag XY · empty: orbit · right-drag: pan',12,h-12);ctx.fillText('Frame guide: 16:9 · 50° (illustrative)',12,35);
  if(drag?.edit&&draft){const target=drag.edit==='target'?aimPoints(draft).find(p=>p.id===drag.id):null;const p=target?{x:target.tx,y:target.ty,z:target.tz}:drag.edit==='point'?draft.points.find(p=>p.id===drag.id):drag.position;if(p)ctx.fillText(`X ${(p.x/unit).toFixed(2)} · Y ${(p.y/unit).toFixed(2)}${p.z===undefined?'':' · Z '+(p.z/unit).toFixed(2)} ${doc.units} · Esc cancels`,12,50);}
 }
 canvas.tabIndex=0;
 canvas.onpointerdown=e=>{
  if(!last||(e.button!==undefined&&![0,2].includes(e.button)))return;canvas.focus?.();canvas.setPointerCapture(e.pointerId);
  if(e.button===2){e.preventDefault();drag={right:true,x:e.clientX,y:e.clientY,pan:[...pan],moved:false};return;}
  const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
  const gizmo=!e.shiftKey&&gizmoHits.find(p=>{const dx=x-p.x,dy=y-p.y,along=dx*p.dx+dy*p.dy;return along>16&&along<72&&Math.abs(dx*p.dy-dy*p.dx)<9;});
  const target=!gizmo&&!e.shiftKey&&[...targetHits].sort((a,b)=>Math.hypot(a.x-x,a.y-y)-Math.hypot(b.x-x,b.y-y)).find(p=>Math.hypot(p.x-x,p.y-y)<12);
  const handle=!gizmo&&!target&&!e.shiftKey&&handleHits.find(p=>Math.hypot(p.x-x,p.y-y)<10);
  const hit=!gizmo&&!target&&!handle&&!e.shiftKey&&[...hits].sort((a,b)=>Math.hypot(a.x-x,a.y-y)-Math.hypot(b.x-x,b.y-y)).find(p=>Math.hypot(p.x-x,p.y-y)<12);
  if((gizmo||target||handle||hit)&&!canEdit())return;
  if(target){selectionKind='aim';select(target.id);}else if(hit){selectionKind='base';select(hit.id);}
  drag={x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY,yaw,pitch,pan:[...pan],shift:e.shiftKey,aimAxis,gizmo,geometry:{...geometry},edit:gizmo?'gizmo':target?'target':handle?'handle':hit?'point':null,id:gizmo?.id||target?.id||hit?.id,handle,moved:false,original:last[0]};
 };
 canvas.oncontextmenu=e=>{if(!e.altKey)e.preventDefault();};
 function openVertexMenu(e){
  if(!last)return;
  const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
  const nearest=list=>[...list].sort((a,b)=>Math.hypot(a.x-x,a.y-y)-Math.hypot(b.x-x,b.y-y)).find(p=>Math.hypot(p.x-x,p.y-y)<13);
  const aim=nearest(targetHits),hit=aim||nearest(hits);
  if(!hit||!canEdit())return;
  selectionKind=aim?'aim':'base';select(hit.id);contextMenu({id:hit.id,aim:!!aim,x:e.clientX,y:e.clientY});
 };
 canvas.onpointermove=e=>{
  if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(drag.right){if(Math.hypot(dx,dy)<4&&!drag.moved)return;drag.moved=true;pan=[drag.pan[0]+dx,drag.pan[1]+dy];renderKey=null;if(last)draw(...last);return;}
  if(drag.edit){
   if(Math.hypot(dx,dy)<4&&!drag.moved)return;drag.moved=true;
   const g=drag.geometry,a=dx/g.scale,b=-dy/(Math.sin(g.pitch)*g.scale),wx=a*Math.cos(g.yaw)+b*Math.sin(g.yaw),wy=-a*Math.sin(g.yaw)+b*Math.cos(g.yaw);
   draft=structuredClone(drag.original);const clamp=v=>Math.max(-1000,Math.min(1000,v));
   if(drag.edit==='gizmo'){const p=aimPoints(draft).find(p=>p.id===drag.id),old=aimPoints(drag.original).find(p=>p.id===drag.id),g=drag.gizmo;p[g.k]=clamp(old[g.k]+(dx*g.vx+dy*g.vy)/(g.vx*g.vx+g.vy*g.vy));drag.position={x:p.tx,y:p.ty,z:p.tz};}
   else if(drag.edit==='target'){const p=aimPoints(draft).find(p=>p.id===drag.id),old=aimPoints(drag.original).find(p=>p.id===drag.id);if(drag.aimAxis==='z')p.tz=clamp(old.tz-dy/g.scale);else{p.tx=clamp(old.tx+wx);p.ty=clamp(old.ty+wy);}}
   else if(drag.edit==='point'){const p=draft.points.find(p=>p.id===drag.id),old=drag.original.points.find(p=>p.id===drag.id);p.x=clamp(old.x+wx);p.y=clamp(old.y+wy);}
   else if(drag.handle.aim){
    const {index,side,worldX,worldY,worldZ}=drag.handle,a=aimPoints(draft)[index-1],b=aimPoints(draft)[index],anchor=side===0?a:b;
    const world=drag.aimAxis==='z'?[worldX,worldY,clamp(worldZ-dy/g.scale)]:[clamp(worldX+wx),clamp(worldY+wy),worldZ];
    const timing=controls(a,b,'tx');b.curves??={};
    ['tx','ty','tz'].forEach((k,j)=>{const c=[...controls(a,b,k)];c[0]=timing[0];c[2]=timing[2];c[side+1]=world[j]-anchor[k];b.curves[k]=c;if(b.curveMix)delete b.curveMix[k];});
    drag.position={x:world[0],y:world[1],z:world[2]};
   }
   else {
    const {index,side,worldX,worldY}=drag.handle,a=draft.points[index-1],b=draft.points[index],anchor=side===0?a:b;
    const x=clamp(worldX+wx),y=clamp(worldY+wy);drag.position={x,y};
    const cx=[...controls(a,b,'x')],cy=[...controls(a,b,'y')];
    // Shared time handles give X/Y one spatial Bézier segment.
    cy[0]=cx[0];cy[2]=cx[2];cx[side+1]=x-anchor.x;cy[side+1]=y-anchor.y;b.curves??={};b.curves.x=cx;b.curves.y=cy;if(b.curveMix){delete b.curveMix.x;delete b.curveMix.y;}
   }
   preview(draft);draw(draft,last[1],last[2],last[3],last[4]);return;
  }
  if(drag.shift)pan=[drag.pan[0]+dx,drag.pan[1]+dy];else{yaw=drag.yaw+dx*.008;pitch=Math.max(.15,Math.min(Math.PI/2,drag.pitch+dy*.008));}if(last)draw(...last);
 };
 function finish(abort=false){if(!drag)return;if(drag.right){const right=drag;drag=null;if(!abort&&!right.moved)openVertexMenu({clientX:right.x,clientY:right.y});renderKey=null;if(last)draw(...last);return;}const edited=drag.edit&&drag.moved,next=draft,type=drag.handle?.aim?'aim-handle':drag.edit;drag=null;draft=null;if(edited&&!abort)commit(next,type==='aim-handle'?'Reshaped aim curve · XYZ handle timing linked':['target','gizmo'].includes(type)?'Moved aim target':type==='point'?'Moved pose X/Y':'Reshaped path · X/Y handle timing linked');else if(edited)cancel();else{renderKey=null;if(last)draw(...last);}}
 canvas.onpointerup=()=>finish();canvas.onpointercancel=()=>finish(true);canvas.onlostpointercapture=()=>finish(true);canvas.onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();finish(true);}};
 canvas.onwheel=e=>{e.preventDefault();zoom=Math.max(.3,Math.min(6,zoom*Math.exp(-e.deltaY*.001)));if(last)draw(...last);};
 new ResizeObserver(()=>{if(last)draw(...last);}).observe(canvas);
 return {getState:()=>({yaw,pitch,zoom,pan,following,onion,onionBefore,onionAfter,onionSpacing,aimAxis}),setState(s){if(!s)return;if(Number.isFinite(s.yaw))yaw=s.yaw;if(Number.isFinite(s.pitch))pitch=Math.max(.15,Math.min(Math.PI/2,s.pitch));if(Number.isFinite(s.zoom))zoom=Math.max(.3,Math.min(6,s.zoom));if(Array.isArray(s.pan)&&s.pan.length===2&&s.pan.every(Number.isFinite))pan=s.pan;following=!!s.following;onion=!!s.onion;onionBefore=Math.max(0,Math.min(5,Number(s.onionBefore)||0));onionAfter=Math.max(0,Math.min(5,Number(s.onionAfter)||0));onionSpacing=Math.max(.01,Math.min(100,Number(s.onionSpacing)||.5));aimAxis=s.aimAxis==='z'?'z':'xy';renderKey=null;},draw,aimAxis(value){aimAxis=value==='z'?'z':'xy';renderKey=null;if(last)draw(...last);},onion(value,before=1,after=1,spacing=.5){onion=value;onionSpacing=Math.max(.01,Number(spacing)||.5);onionBefore=Math.max(0,Math.min(5,Math.round(before)||0));onionAfter=Math.max(0,Math.min(5,Math.round(after)||0));renderKey=null;if(last)draw(...last);},follow(value){following=value;pan=[0,0];renderKey=null;if(last)draw(...last);},getPreview:()=>draft,invalidate(){cachedDoc=null;renderKey=null;},view(kind){if(kind==='top'){pitch=Math.PI/2;yaw=0;}else if(kind==='orbit'){pitch=.85;yaw=-.55;}else{zoom=1;pan=[0,0];}if(last)draw(...last);}};
}
