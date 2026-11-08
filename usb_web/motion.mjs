// Offline planar differential-drive planning. Positions refer to the camera center,
// behind the powered front axle. This model never sends motor commands.
export const rigDefaults={track:.6,offset:.22,wheel:.08,baseMode:'follow',direction:'forward',aimMode:'relative',worldAim:0,maxWheelSpeed:.5,maxWheelAccel:1,maxYawRate:60,panMin:-120,panMax:210,tiltMin:-35,tiltMax:45,rollMin:-195,rollMax:135,maxAimRate:90};
const rad=Math.PI/180,deg=180/Math.PI;
const wrap=x=>((x+180)%360+360)%360-180;
const nearest=(angle,reference)=>reference+wrap(angle-reference);
export function validateRig(r){
 if(!r)return;
 if(r.autoTiming!==undefined&&typeof r.autoTiming!=='boolean')throw Error('Automatic timing must be enabled or disabled.');
 if(r.followTime!==undefined&&(!Number.isFinite(r.followTime)||r.followTime<.05||r.followTime>5))throw Error('Set follow smoothing between 0.05 and 5 seconds.');
 for(const k of Object.keys(rigDefaults))if(typeof rigDefaults[k]==='number'&&!Number.isFinite(r[k]))throw Error('Rig setting '+k+' must be a finite number.');
 if(r.track<.05||r.track>3||r.offset<.02||r.offset>2||r.wheel<.01||r.wheel>.5)throw Error('Check wheel spacing, axle offset and wheel diameter.');
 if(!['follow','keyed'].includes(r.baseMode)||!['auto','forward','reverse'].includes(r.direction)||!['relative','world','target','pov'].includes(r.aimMode))throw Error('Choose a supported base and aim mode.');
 for(const k of ['maxWheelSpeed','maxWheelAccel','maxYawRate','maxAimRate'])if(r[k]<=0||r[k]>1000)throw Error('Motion limits must be positive and at most 1000.');
 for(const axis of ['pan','tilt','roll'])if(r[axis+'Min']>=r[axis+'Max']||r[axis+'Min']< -360||r[axis+'Max']>360)throw Error('Check '+axis+' planning limits.');
 if(Math.abs(r.worldAim)>36000)throw Error('World aim is outside planning limits.');
}
export function pivotPose(p,delta,offset){const a=p.heading*rad,b=(p.heading+delta)*rad;return {...p,x:p.x+offset*(Math.sin(a)-Math.sin(b)),y:p.y+offset*(Math.cos(a)-Math.cos(b)),heading:p.heading+delta};}
export function manualStep(p,drive,turn,dt,speed,r){
 const q=pivotPose(p,turn*60*dt,r.offset),a=(p.heading+q.heading)*.5*rad;
 q.x+=drive*speed*dt*Math.sin(a);q.y+=drive*speed*dt*Math.cos(a);return q;
}
export function compileMotion(doc,rawSample,duration){
 const r={autoTiming:true,followTime:.6,...doc.rig},n=Math.max(1,Math.min(12000,Math.ceil(duration/.02))),dt=duration/n||.02;
 const raw=Array.from({length:n+1},(_,i)=>{const s=rawSample(doc,Math.min(duration,i*dt));return {t:i*dt,...s,pose:{...s.pose}};});
 function candidate(reverse){
  const frames=structuredClone(raw),issues=[],seen=new Set();
  const issue=(index,code,message,fix,gimbalIndex)=>{const track=doc.gimbalPoints&&gimbalIndex!==undefined?'gimbal':'base';if(track==='gimbal')index=gimbalIndex;const id=track+index+':'+code;if(!seen.has(id)){seen.add(id);issues.push({index,track,code,message,fix});}};
  // Integrate heading using Cdot·l + offset * headingDot = 0.
  // The camera lies behind the axle: forward paths are stable when solved backward,
  // reverse paths when solved forward. RK4 integrates the geometric constraint.
  function advance(theta,vx,vy,h){const f=a=>-(vx*Math.cos(a)-vy*Math.sin(a))/r.offset;const k1=f(theta),k2=f(theta+h*k1/2),k3=f(theta+h*k2/2),k4=f(theta+h*k3);return theta+h*(k1+2*k2+2*k3+k4)/6;}
  if(r.baseMode==='follow'){
   let start=0;
   while(start<frames.length){
    if(doc.points[frames[start].index]?.motion==='pivot'){start++;continue;}
    let end=start;while(end+1<frames.length&&doc.points[frames[end+1].index]?.motion!=='pivot')end++;
    const velocity=i=>({x:(frames[i+1].pose.x-frames[i].pose.x)/dt,y:(frames[i+1].pose.y-frames[i].pose.y)/dt});
    let anchor=reverse?start:end-1;while(anchor>=start&&anchor<end){const v=velocity(anchor);if(Math.hypot(v.x,v.y)>1e-7)break;anchor+=reverse?1:-1;}
    let theta=(frames[start].pose.heading+(reverse?180:0))*rad;
    if(anchor>=start&&anchor<end){const v=velocity(anchor);theta=Math.atan2(v.x,v.y)+(reverse?Math.PI:0);}
    if(reverse){frames[start].pose.heading=theta*deg;for(let i=start;i<end;i++){const v=velocity(i);theta=advance(theta,v.x,v.y,dt);frames[i+1].pose.heading=theta*deg;}}
    else{frames[end].pose.heading=theta*deg;for(let i=end-1;i>=start;i--){const v=velocity(i);theta=advance(theta,v.x,v.y,-dt);frames[i].pose.heading=theta*deg;}}
    start=end+1;
   }
  }
  let previousPan,followYaw;let requiredScale=1;const speedRatio=v=>{requiredScale=Math.max(requiredScale,v);};
  frames.forEach((frame,i)=>{
   const p=frame.pose;
   if(i)p.heading=nearest(p.heading,frames[i-1].pose.heading);
   if(r.aimMode==='target'||r.aimMode==='pov'||r.aimMode==='world'){
    let world=r.worldAim;
    if(r.aimMode==='target'){
     const dx=(p.tx??p.x)-p.x,dy=(p.ty??p.y+2)-p.y,dz=(p.tz??1.1)-1.1;
     if(Math.hypot(dx,dy,dz)<.001)issue(frame.index,'target','Aim target coincides with the camera.','Move the target away from the camera.',frame.gimbalIndex);
     world=Math.atan2(dx,dy)*deg;p.tilt=Math.atan2(dz,Math.hypot(dx,dy))*deg;
    }
    if(r.aimMode==='pov'){const desired=p.heading+p.pan;followYaw=followYaw===undefined?desired:followYaw+wrap(desired-followYaw)*(1-Math.exp(-dt/(r.followTime||.6)));world=followYaw;}
    let desired=world-p.heading;
    const equivalents=Array.from({length:7},(_,k)=>desired+360*(k-3)).filter(v=>v>=r.panMin&&v<=r.panMax);
    if(equivalents.length)desired=equivalents.sort((a,b)=>Math.abs(a-(previousPan??0))-Math.abs(b-(previousPan??0)))[0];
    p.pan=desired;previousPan=desired;
   }
   for(const axis of ['pan','tilt','roll'])if((p[axis]||0)<r[axis+'Min']-.001||(p[axis]||0)>r[axis+'Max']+.001)issue(frame.index,axis,`${axis} exceeds the configured range.`,axis==='pan'?'Change world aim, try the other travel direction, or edit the path.':'Reduce the '+axis+' curve or change its planning limits after calibration.',frame.gimbalIndex);
   if(!i)return;const prev=frames[i-1].pose,h=(p.heading-prev.heading)*rad/dt,angle=(p.heading+prev.heading)*.5*rad;
   const vx=(p.x-prev.x)/dt,vy=(p.y-prev.y)/dt,v=vx*Math.sin(angle)+vy*Math.cos(angle),lateral=vx*Math.cos(angle)-vy*Math.sin(angle)+r.offset*h;
   frame.left=v+r.track*h/2;frame.right=v-r.track*h/2;frame.lateral=lateral;
   if(Math.abs(lateral)>Math.max(.00001,.025*(Math.hypot(vx,vy)+r.offset*Math.abs(h))))issue(frame.index,'slip','This transition requires sideways wheel motion.','Smooth the path at this pose, remove an abrupt turn, or use an axle-pivot step.');
   speedRatio(Math.abs(h)*deg/r.maxYawRate);speedRatio(Math.max(Math.abs(frame.left),Math.abs(frame.right))/r.maxWheelSpeed);
   if(i>1)speedRatio(Math.sqrt(Math.max(Math.abs(frame.left-frames[i-1].left),Math.abs(frame.right-frames[i-1].right))/dt/r.maxWheelAccel));
   for(const k of ['pan','tilt','roll'])speedRatio(Math.abs((p[k]||0)-(prev[k]||0))/dt/r.maxAimRate);
   if(Math.abs(h)*deg>r.maxYawRate)issue(frame.index,'yaw','Base turn rate exceeds its planning limit.','Lengthen this transition or soften its curve.');
   if(Math.max(Math.abs(frame.left),Math.abs(frame.right))>r.maxWheelSpeed)issue(frame.index,'wheel','Wheel speed exceeds its planning limit.','Lengthen the transition or reduce its distance.');
   if(i>1&&Math.max(Math.abs(frame.left-frames[i-1].left),Math.abs(frame.right-frames[i-1].right))/dt>r.maxWheelAccel)issue(frame.index,'accel','Wheel acceleration exceeds its planning limit.','Lengthen the transition or use smooth handles.');
   if(['pan','tilt','roll'].some(k=>Math.abs((p[k]||0)-(prev[k]||0))/dt>r.maxAimRate))issue(frame.index,'aimRate','Gimbal rate exceeds its planning limit.','Lengthen the transition, change world aim or reduce the aim change.',frame.gimbalIndex);
  });
  return {frames,issues,requiredScale,direction:reverse?'reverse':'forward',duration,dt};
 }
 let plan=candidate(r.direction==='reverse');
 if(r.direction==='auto'&&r.baseMode==='follow'){const reverse=candidate(true);const geometric=p=>p.issues.filter(i=>['pan','tilt','roll','target','slip'].includes(i.code)).length;if(geometric(reverse)<geometric(plan))plan=reverse;}
 return plan;
}
export function sampleMotion(plan,t){
 const time=Math.max(0,Math.min(plan.duration,t)),i=Math.min(plan.frames.length-1,Math.floor(time/plan.dt)),a=plan.frames[i],b=plan.frames[Math.min(i+1,plan.frames.length-1)],f=Math.min(1,(time-a.t)/plan.dt),pose={...a.pose};
 for(const k of ['x','y','heading','pan','tilt','roll','tx','ty','tz'])pose[k]=(a.pose[k]||0)+((b.pose[k]||0)-(a.pose[k]||0))*f;
 return {...a,pose,done:t>=plan.duration};
}
