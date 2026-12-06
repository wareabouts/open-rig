import {validateCameraTrack,cameraDuration,scaleCameraTime} from './camera-track.mjs';
import {compileMotion,sampleMotion,validateRig,pivotPose} from './motion.mjs';
import {channels,curveValue,validateCurves,rotateCurvePair,arrivals} from './curves.mjs';
// Pure planning model. Coordinates are metres/degrees; this module never sends hardware commands.
export const MAX_POINTS=32;
export const origin=()=>({x:0,y:0,heading:0,pan:0,tilt:0,roll:0});
export const blank=()=>({version:1,name:'Untitled shot',units:'ft',points:[]});
export const distanceFactor=units=>units==='ft'?0.3048:1;
export function validate(doc){
  validateCameraTrack(doc?.cameraTrack);
  if(!doc||![1,2].includes(doc.version)||typeof doc.name!=='string'||doc.name.length>80||!['ft','m'].includes(doc.units)||!Array.isArray(doc.points)||doc.points.length>MAX_POINTS)throw Error('Use a version 1 or 2 shot file with at most 32 keys per track.');
  if(doc.version===1&&doc.gimbalPoints!==undefined)throw Error('Independent tracks require a version 2 shot.');
  validateRig(doc.rig);
  if(doc.version===2){
    if(!Array.isArray(doc.gimbalPoints))throw Error('This shot is missing its gimbal track. Use Recover previous save in Settings.');
    validate({...doc,version:1,points:doc.gimbalPoints,gimbalPoints:undefined});
    if(doc.gimbalPoints.some(p=>doc.points.some(b=>b.id===p.id)))throw Error('Base and gimbal key IDs must be distinct.');
  }
  const ids=new Set();
  for(const [i,p] of doc.points.entries()){
    if(!p||typeof p.id!=='string'||!p.id||p.id.length>80||ids.has(p.id)||typeof p.name!=='string'||p.name.length>60)throw Error('Point '+(i+1)+' has an invalid name or duplicate ID.');
    ids.add(p.id);validateCurves(p);if(doc.version!==2&&doc.rig?.aimMode==='target'&&['tx','ty','tz'].some(k=>!Number.isFinite(p[k])))throw Error('Each pose needs an aim target. Switch to axis mode or add target coordinates.');for(const k of ['tx','ty','tz'])if(p[k]!==undefined&&(!Number.isFinite(p[k])||Math.abs(p[k])>1000))throw Error('Aim target must be within 1000 metres.');if(p.motion!==undefined&&!['path','pivot'].includes(p.motion))throw Error('Unsupported point motion type.');
    for(const k of ['x','y','heading','pan','tilt','duration','wait'])if(typeof p[k]!=='number'||!Number.isFinite(p[k]))throw Error('Point '+(i+1)+': '+k+' must be a finite number.');
    if(Math.abs(p.x)>1000||Math.abs(p.y)>1000||Math.abs(p.heading)>36000||Math.abs(p.pan)>180||Math.abs(p.tilt)>90||p.duration<.1||p.duration>600||p.wait<0||p.wait>600||!['smooth','linear'].includes(p.easing))throw Error('Point '+(i+1)+' is outside planning limits. Check position, aim and timing.');
  }return doc;
}
export function point(pose,id,name){return {...pose,id,name,duration:3,wait:0,easing:'smooth'};}
export function relative(pose,kind,value){
  if(!Number.isFinite(value))throw Error('Enter a distance or angle.');
  const p={...pose},angle=p.heading*Math.PI/180;
  if(kind==='turn')p.heading+=value;
  else if(kind==='forward'){p.x+=Math.sin(angle)*value;p.y+=Math.cos(angle)*value;}
  else throw Error('Choose Forward or Turn.');
  return p;
}
export const trackTotal=points=>points.reduce((n,p,i)=>n+(i?p.duration:0)+p.wait,0);
export const total=doc=>Math.max(trackTotal(doc.points),trackTotal(doc.gimbalPoints||[]),cameraDuration(doc));
export const aimPoints=doc=>doc.gimbalPoints||doc.points;
export const trackDoc=(doc,track)=>({...doc,version:1,points:track==='gimbal'?aimPoints(doc):doc.points,gimbalPoints:undefined});
export function independentTracks(doc){
 if(doc.version===2)return doc;
 const ids=new Set(doc.points.map(p=>p.id));doc.gimbalPoints=doc.points.map((p,i)=>{let id='g-'+i+'-'+p.id.slice(0,65);while(ids.has(id))id='g'+id;ids.add(id);return {...structuredClone(p),id};});
 if(Array.isArray(doc.originalTiming))doc.originalTiming.push(...doc.gimbalPoints.flatMap((p,i)=>{const old=doc.originalTiming.find(t=>t.id===doc.points[i].id);return old?[{...old,id:p.id}]:[];}));
 doc.version=2;return doc;
}
export function insertTrackKey(doc,track,time,pose,id){
 independentTracks(doc);const list=track==='gimbal'?doc.gimbalPoints:doc.points;
 if(list.length>=MAX_POINTS)throw Error('This track has 32 keys. Delete a key before capturing another.');
 const times=arrivals({points:list});let t=Math.max(0,time);
 const near=times.findIndex(v=>Math.abs(v-t)<.1);
 if(near>=0)throw Error('A key already exists here. Select it to edit, or move the playhead at least 0.1 s away.');
 const p=point({...origin(),...pose,curves:{},curveMix:{},motion:'path'},id,track==='gimbal'?'Aim '+(list.length+1):'Base '+(list.length+1));
 if(!list.length){list.push({...p,name:p.name+' start'});if(t>=.1)list.push({...p,id:id+'-at',duration:t});return list.at(-1).id;}
 const index=times.findIndex(v=>v>t),i=index<0?list.length:index;
 const start=times[i-1]+list[i-1].wait;
 if(t<start+.1)throw Error('The playhead is inside a hold. Move it after the hold or shorten the hold first.');
 p.duration=t-start;if(p.duration>600)throw Error('Keep the next key within 600 seconds of this track.');
 if(i<list.length){const duration=times[i]-t;if(duration<.1)throw Error('Leave at least 0.1 s before the next key.');list[i].duration=duration;}
 list.splice(i,0,p);return p.id;
}
export function removeTrackKey(doc,id){
 const list=doc.gimbalPoints?.some(p=>p.id===id)?doc.gimbalPoints:doc.points;
 const i=list.findIndex(p=>p.id===id);if(i<0)return;
 // Keep later arrival times when removing an interior key.
 if(i>0&&i+1<list.length)list[i+1].duration+=list[i].duration+list[i].wait;
 list.splice(i,1);
}
const ease=(t,kind)=>kind==='smooth'?t*t*(3-2*t):t;
export function sampleRaw(doc,seconds){
 const base=sampleTrack(doc,seconds);
 if(!doc.gimbalPoints)return {...base,done:seconds>=total(doc)};
 const aim=sampleTrack({...doc,points:doc.gimbalPoints,rig:undefined},seconds);
 const pose={...base.pose};for(const k of ['pan','tilt','roll','tx','ty','tz'])pose[k]=aim.pose[k]||0;
 return {...base,pose,gimbalIndex:aim.index,phase:base.done?aim.phase:base.phase,done:seconds>=total(doc)};
}
function sampleTrack(doc,seconds){
  if(!doc.points.length)return {pose:origin(),index:0,done:true,phase:'empty'};
  let current=doc.points[0],remaining=Math.max(0,seconds);
  for(let i=0;i<doc.points.length;i++){
    const p=doc.points[i];
    if(i){
      if(remaining<p.duration){
        const t=ease(remaining/p.duration,p.easing),pose={};
        for(const k of channels)pose[k]=(p.curves?.[k]||p.curveMix?.[k])?curveValue(current,p,k,remaining/p.duration):(current[k]||0)+((p[k]||0)-(current[k]||0))*t;
        if(p.motion==='pivot'&&doc.rig){const q=pivotPose(current,pose.heading-current.heading,doc.rig.offset);pose.x=q.x;pose.y=q.y;}
        return {pose,index:i,done:false,phase:'moving'};
      } remaining-=p.duration;current=p;
    }
    if(remaining<p.wait)return {pose:{...current},index:i,done:false,phase:'waiting'};
    remaining-=p.wait;
  }return {pose:{...current},index:doc.points.length-1,done:true,phase:'complete'};
}
export function stepManual(pose,drive,turn,aimX,aimY,dt,speed,aimSpeed){
  let p=relative(pose,'turn',turn*60*dt);
  p=relative(p,'forward',drive*speed*dt);
  p.pan=Math.max(-180,Math.min(180,p.pan+aimX*aimSpeed*dt));
  p.tilt=Math.max(-90,Math.min(90,p.tilt-aimY*aimSpeed*dt));
  return p;
}

const plans=new WeakMap();
export function invalidateMotion(doc){plans.delete(doc);}
export function motionPlan(doc){if(!doc.rig)return null;if(!plans.has(doc))plans.set(doc,compileMotion(doc,sampleRaw,total(doc)));return plans.get(doc);}
export function sample(doc,t){return doc.rig&&(doc.points.length||doc.gimbalPoints?.length)?sampleMotion(motionPlan(doc),t):sampleRaw(doc,t);}

// Uniform time dilation preserves every spatial/aim curve and their relative phase.
// Keep a bounded pass count and the original timing for an explicit restore action.
export function fitTiming(doc){
 if(!doc.rig||doc.rig.autoTiming===false||Math.max(doc.points.length,doc.gimbalPoints?.length||0)<2)return {adjusted:false};
 const lists=[doc.points,...(doc.gimbalPoints?[doc.gimbalPoints]:[])],before=lists.flat().map(p=>({id:p.id,duration:p.duration,wait:p.wait}));let changed=false;
 for(let pass=0;pass<6;pass++){
  invalidateMotion(doc);const plan=motionPlan(doc);if(plan.requiredScale<=1.001)break;
  const factor=plan.requiredScale*1.03;
  if(!Number.isFinite(factor)||lists.some(list=>list.some((p,i)=>(i&&p.duration*factor>600)||p.wait*factor>600)))break;
  if(doc.cameraTrack&&!doc.originalCameraTiming)doc.originalCameraTiming=doc.cameraTrack.keys.map(k=>({id:k.id,time:k.time}));
  scaleCameraTime(doc,factor);lists.forEach(list=>list.forEach((p,i)=>{if(i)p.duration*=factor;p.wait*=factor;}));changed=true;
 }
 invalidateMotion(doc);
 if(changed)doc.originalTiming??=before;
 return {adjusted:changed,remaining:motionPlan(doc).issues.length};
}

// Place a reusable shot at the new home: its first compiled pose becomes local
// origin and forward. Pan/tilt/roll remain joint-relative; world targets rotate.
export function anchorPathAtHome(source){
 const d=structuredClone(source);if(!d.points.length)return d;
 const first=sample(source,0).pose,angle=first.heading*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle);
 const xy=(x,y)=>({x:c*(x-first.x)-s*(y-first.y),y:s*(x-first.x)+c*(y-first.y)});
 d.points.forEach((p,i)=>{
  if(i)for(const [x,y] of [['x','y'],['tx','ty']]){
   if(x==='tx'&&!Number.isFinite(p.tx))continue;
   const pair=rotateCurvePair(source.points[i-1],source.points[i],x,y,c,s);p.curves??={};p.curveMix??={};delete p.curves[x];delete p.curves[y];delete p.curveMix[x];delete p.curveMix[y];Object.assign(p.curves,pair.curves);Object.assign(p.curveMix,pair.mix);
  }
  const q=xy(p.x,p.y);p.x=q.x;p.y=q.y;p.heading-=first.heading;
  if(Number.isFinite(p.tx)){const t=xy(p.tx,p.ty);p.tx=t.x;p.ty=t.y;}
 });
 if(d.gimbalPoints)d.gimbalPoints.forEach((p,i)=>{
  if(i&&Number.isFinite(p.tx)){const pair=rotateCurvePair(source.gimbalPoints[i-1],source.gimbalPoints[i],'tx','ty',c,s);p.curves??={};p.curveMix??={};for(const k of ['tx','ty']){delete p.curves[k];delete p.curveMix[k];}Object.assign(p.curves,pair.curves);Object.assign(p.curveMix,pair.mix);}
  if(Number.isFinite(p.tx)){const t=xy(p.tx,p.ty);p.tx=t.x;p.ty=t.y;}
 });
 if(d.rig)d.rig.worldAim-=first.heading;
 return validate(d);
}
