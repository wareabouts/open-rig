// Bézier timing/value interpolation shared by the editor, playback and route preview.
export const channels=['x','y','heading','pan','tilt','roll','tx','ty','tz'];
export const channelNames={x:'Base X',y:'Base Y',heading:'Base rotation',pan:'Pan',tilt:'Tilt',roll:'Roll',tx:'Aim X',ty:'Aim Y',tz:'Aim height'};
const cubic=(a,b,c,d,t)=>{const s=1-t;return s*s*s*a+3*s*s*t*b+3*s*t*t*c+t*t*t*d;};
export function controls(a,b,channel){
 const start=a[channel]||0,end=b[channel]||0;
 const c=b.curves?.[channel];
 return c||[1/3,b.easing==='linear'?(end-start)/3:0,2/3,b.easing==='linear'?(start-end)/3:0];
}
export function curveValue(a,b,channel,fraction){
 const mix=b.curveMix?.[channel];
 if(mix){const start=a[channel]||0,end=b[channel]||0;return start+(end-start)*fraction+mix.reduce((sum,t)=>sum+t.weight*(curveValue({v:0},{v:t.delta,curves:{v:t.controls}},'v',fraction)-t.delta*fraction),0);}

 const [x1,d1,x2,d2]=controls(a,b,channel);let lo=0,hi=1;
 for(let i=0;i<40;i++){const t=(lo+hi)/2;if(cubic(0,x1,x2,1,t)<fraction)lo=t;else hi=t;}
 return cubic(a[channel]||0,(a[channel]||0)+d1,(b[channel]||0)+d2,b[channel]||0,(lo+hi)/2);
}
export function arrivals(doc){let t=0;return doc.points.map((p,i)=>{if(i)t+=p.duration;const arrival=t;t+=p.wait;return arrival;});}
export function retime(doc,index,time){
 const times=arrivals(doc);if(index===0)throw Error('The first pose stays at 0 seconds. Move a later keyframe.');
 const min=times[index-1]+doc.points[index-1].wait+.1;
 const max=index<doc.points.length-1?times[index+1]-doc.points[index].wait-.1:min+600-.1;
 if(time<min||time>max)throw Error('Keep this keyframe after the previous hold and before the next pose, with at least 0.1 s to move.');
 const delta=time-times[index];doc.points[index].duration+=delta;if(index+1<doc.points.length)doc.points[index+1].duration-=delta;
}
export function validateCurves(p){
 if(p.handleModes!==undefined&&(!p.handleModes||typeof p.handleModes!=='object'||Array.isArray(p.handleModes)||Object.entries(p.handleModes).some(([k,v])=>!channels.includes(k)||!['free','aligned','linked'].includes(v))))throw Error('Invalid handle linkage.');
 if(p.curveMix!==undefined){
  if(!p.curveMix||typeof p.curveMix!=='object'||Array.isArray(p.curveMix))throw Error('Invalid rotated curves.');
  for(const [k,terms] of Object.entries(p.curveMix)){
   if(!['x','y','tx','ty'].includes(k)||!Array.isArray(terms)||terms.length>32)throw Error('Invalid rotated curve channel.');
   for(const t of terms){if(!Number.isFinite(t.weight)||Math.abs(t.weight)>4||!Number.isFinite(t.delta)||Math.abs(t.delta)>4000)throw Error('Invalid rotated curve values.');validateCurves({curves:{[k]:t.controls}});}
  }
 }
 if(p.roll!==undefined&&(!Number.isFinite(p.roll)||Math.abs(p.roll)>180))throw Error('Roll must be between -180° and 180°.');
 if(p.curves!==undefined){
  if(!p.curves||typeof p.curves!=='object'||Array.isArray(p.curves))throw Error('Invalid curve handles.');
  for(const [channel,c] of Object.entries(p.curves))if(!channels.includes(channel)||!Array.isArray(c)||c.length!==4||c.some(n=>typeof n!=='number'||!Number.isFinite(n)||Math.abs(n)>36000)||c[0]<0||c[2]>1||c[0]>c[2])throw Error('Curve handles must run forward in time and contain finite values.');
 }
}

// A rotated pair with unequal Bezier time handles is not itself a single cubic.
// Retain its exact weighted residuals; explicit handle edits replace that channel.
export function rotateCurvePair(a,b,x,y,c,s){
 const cx=controls(a,b,x),cy=controls(a,b,y);
 if(!b.curveMix?.[x]&&!b.curveMix?.[y]&&cx[0]===cy[0]&&cx[2]===cy[2]){
  return {curves:{[x]:[cx[0],c*cx[1]-s*cy[1],cx[2],c*cx[3]-s*cy[3]],[y]:[cy[0],s*cx[1]+c*cy[1],cy[2],s*cx[3]+c*cy[3]]},mix:{}};
 }
 const terms=k=>b.curveMix?.[k]||[{weight:1,delta:(b[k]||0)-(a[k]||0),controls:controls(a,b,k)}];
 const combine=(wx,wy)=>{const map=new Map();for(const [list,w] of [[terms(x),wx],[terms(y),wy]])for(const t of list){const key=JSON.stringify([t.delta,t.controls]),item=map.get(key)||{...t,weight:0};item.weight+=t.weight*w;map.set(key,item);}return [...map.values()].filter(t=>Math.abs(t.weight)>1e-12);};
 return {curves:{},mix:{[x]:combine(c,-s),[y]:combine(s,c)}};
}

// Apply one time transform atomically; never retime selected axes twice.
export function retimeSelection(doc, ids, amount, scale=false){
 const times=arrivals(doc),chosen=new Set(ids);
 if(!Number.isFinite(amount)||(scale&&amount<=0))throw Error('Enter a positive timing scale.');
 const next=times.map((t,i)=>i&&chosen.has(doc.points[i].id)?(scale?t*amount:t+amount):t);
 const durations=next.map((t,i)=>i?t-next[i-1]-doc.points[i-1].wait:doc.points[0].duration);
 if(durations.some((d,i)=>i&&(d<.1-1e-8||d>600)))throw Error('Selected keys would cross another pose or hold. Select more keys or use a smaller timing change.');
 doc.points.forEach((p,i)=>{if(i)p.duration=durations[i];});
}

// Arc length lookup on cached sampled positions. Stationary intervals add no distance.
export function distanceSamples(path,time,spacing,before,after){
 if(path.length<2||!Number.isFinite(spacing)||spacing<=0)return [];
 let i=path.findIndex(p=>p.t>=time);if(i<0)i=path.length-1;
 const a=path[Math.max(0,i-1)],b=path[i],u=b.t===a.t?0:Math.max(0,Math.min(1,(time-a.t)/(b.t-a.t))),at=a.distance+(b.distance-a.distance)*u;
 const result=[];
 for(const [sign,count] of [[-1,before],[1,after]])for(let n=1;n<=count;n++){
  const distance=at+sign*n*spacing;if(distance<0||distance>path.at(-1).distance)break;
  const j=path.findIndex(p=>p.distance>=distance),q=path[Math.max(0,j-1)],r=path[j];
  const f=r.distance===q.distance?0:(distance-q.distance)/(r.distance-q.distance);
  result.push({time:q.t+(r.t-q.t)*f,step:n,sign});
 }
 return result;
}

// Presets affect the segments on either side of a pose, in only the named axes.
export function applyPreset(doc,id,axes,kind){
 const index=doc.points.findIndex(p=>p.id===id);
 if(index<0)throw Error('Select an existing pose before changing easing.');
 if(!['smooth','linear','in','out'].includes(kind)||axes.some(k=>!channels.includes(k)))throw Error('Unknown easing preset or channel.');
 if(kind==='smooth'&&axes.length>1){
  const current=doc.points[index],previous=doc.points[index-1],next=doc.points[index+1];
  const vector=(a,b)=>axes.map(k=>(b[k]||0)-(a[k]||0));
  const direction=vector(previous||current,next||current),length=Math.hypot(...direction);
  for(const [segment,side,neighbor] of [[index,2,previous],[index+1,0,next]]){
   if(!neighbor)continue;
   const a=doc.points[segment-1],b=doc.points[segment],span=Math.hypot(...vector(current,neighbor));
   b.curves??={};
   axes.forEach((k,j)=>{const c=[...controls(a,b,k)];c[0]=1/3;c[2]=2/3;c[side+1]=length>1e-12?(side===2?-1:1)*direction[j]/length*span/3:0;b.curves[k]=c;if(b.curveMix)delete b.curveMix[k];});
  }
  return;
 }
 for(const i of [index,index+1]){
  if(i<1||i>=doc.points.length)continue;
  const a=doc.points[i-1],b=doc.points[i];b.curves??={};
  for(const k of axes){const delta=(b[k]||0)-(a[k]||0);if(b.curveMix)delete b.curveMix[k];b.curves[k]=kind==='linear'?[1/3,delta/3,2/3,-delta/3]:kind==='in'?[.42,0,1,0]:kind==='out'?[0,0,.58,0]:[1/3,0,2/3,0];}
 }
}

// Couple the tangent at a key in actual seconds/value units, not normalized
// fractions; neighboring segments can have different durations.
export function editCurveHandle(doc,index,channel,side,timeFraction,valueDelta,mode='free'){
 const a=doc.points[index-1],b=doc.points[index];if(!a||!b)return;
 const c=[...controls(a,b,channel)];c[side]=Math.max(side===0?0:c[0],Math.min(side===0?c[2]:1,timeFraction));c[side+1]=valueDelta;b.curves??={};b.curves[channel]=c;if(b.curveMix)delete b.curveMix[channel];
 if(mode==='free')return;
 const otherIndex=side===0?index-1:index+1,oa=doc.points[otherIndex-1],ob=doc.points[otherIndex];if(!oa||!ob)return;
 const os=side===0?2:0,o=[...controls(oa,ob,channel)],dt=(side===0?c[0]:c[2]-1)*b.duration,oldDt=(os===0?o[0]:o[2]-1)*ob.duration;
 let opposite=mode==='linked'?-dt:Math.sign(-dt)*Math.abs(oldDt);
 const fraction=os===0?opposite/ob.duration:1+opposite/ob.duration;
 o[os]=Math.max(os===0?0:o[0],Math.min(os===0?o[2]:1,fraction));opposite=(os===0?o[0]:o[2]-1)*ob.duration;
 o[os+1]=Math.abs(dt)>1e-9?valueDelta/dt*opposite:mode==='linked'?-valueDelta:-Math.sign(valueDelta)*Math.abs(o[os+1]);
 ob.curves??={};ob.curves[channel]=o;if(ob.curveMix)delete ob.curveMix[channel];
}
