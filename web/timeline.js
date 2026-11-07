let keys=[],selected=0,timelineRunning=false,timelineCancelled=false;
let timelineLength=Math.max(1,Math.min(60,Number(localStorage.getItem("gimbalTimelineLength"))||7));
$("timelineLength").value=timelineLength;
try{const saved=JSON.parse(localStorage.getItem('gimbalTimelineV1')||'[]');if(Array.isArray(saved))keys=saved.filter(p=>Number.isFinite(p.time)&&Number.isFinite(p.pan)).slice(0,8);}catch{}
const curveDefault=()=>[.33,0,.67,1];
function syncKeyInputs(){
 timelineMessage('Draft saved. Playback checks the keyframe times, span, and starting angle.');
 const length=Number($("timelineLength").value);if(Number.isFinite(length)&&length>=1&&length<=60){timelineLength=length;localStorage.setItem("gimbalTimelineLength",length);}
 document.querySelectorAll('#keyframes .key-row').forEach((row,i)=>{const inputs=row.querySelectorAll('input');if(keys[i]&&inputs.length===2){const pan=Number(inputs[1].value);if(keys[i].pan!==pan)keys[i].captured=false;keys[i].time=Number(inputs[0].value);keys[i].pan=pan;}});saveTimeline();
}
function saveTimeline(){localStorage.setItem('gimbalTimelineV1',JSON.stringify(keys));}
function timelineMessage(text){$('timelineHelp').textContent=text;}
function renderKeys(){
 selected=Math.max(0,Math.min(selected,keys.length-1));
 $('keyframes').replaceChildren(...keys.map((p,i)=>{
  const row=document.createElement('div');row.className='key-row'+(i===selected?' selected':'')+(p.issue?' invalid':'');
  const pick=document.createElement('button');pick.className='quiet';pick.textContent='◆ '+(i+1);pick.setAttribute('aria-label','Select keyframe '+(i+1));pick.onclick=()=>{syncKeyInputs();selected=i;renderKeys();};
  const time=document.createElement('input');time.type='number';time.min=0;time.max=timelineLength;time.step=.1;time.value=p.time;time.disabled=i===0||timelineRunning;time.setAttribute('aria-label','Keyframe '+(i+1)+' time');
  const angle=document.createElement('input');angle.type='number';angle.min=-180;angle.max=180;angle.step=.1;angle.value=Math.round(p.pan*1000)/1000;angle.disabled=timelineRunning;angle.setAttribute('aria-label','Keyframe '+(i+1)+' pan');
  const note=document.createElement('span');note.className='hint';note.textContent=p.captured?'Captured pose':'Edited pan';
  const remove=document.createElement('button');remove.className='quiet';remove.textContent='Remove';remove.disabled=timelineRunning;remove.setAttribute('aria-label','Remove keyframe '+(i+1));remove.onclick=()=>{syncKeyInputs();keys.splice(i,1);if(keys.length)keys[0].time=0;saveTimeline();renderKeys();};
  time.oninput=time.onchange=()=>{p.time=Number(time.value);saveTimeline();drawTimeline();};angle.oninput=angle.onchange=()=>{p.pan=Number(angle.value);p.captured=false;saveTimeline();drawTimeline();};
  row.append(pick,time,angle,note,remove);return row;
 }));
 $('curveLabel').textContent=keys.length?'Keyframe '+(selected+1)+' · drag its incoming/outgoing handles in the graph':'Add two keyframes to edit easing';
 drawTimeline();
}
function bezierPoint(t,c){return {x:3*(1-t)**2*t*c[0]+3*(1-t)*t*t*c[2]+t**3,y:3*(1-t)**2*t*c[1]+3*(1-t)*t*t*c[3]+t**3};}
function timelineBounds(){const base=keys[0]?.pan||0,angles=keys.map(k=>base+panDifference(k.pan,base));return {angles,lo:Math.min(base,...angles)-1,hi:Math.max(base,...angles)+1};}
function drawTimeline(){
 const canvas=$('timelinePlot'),ctx=canvas.getContext('2d');ctx.clearRect(0,0,900,240);ctx.font='12px sans-serif';ctx.fillStyle='#9eae9c';
 for(let t=0;t<=timelineLength;t+=Math.max(1,Math.ceil(timelineLength/10))){const x=45+t/timelineLength*820;ctx.strokeStyle='#354333';ctx.beginPath();ctx.moveTo(x,20);ctx.lineTo(x,210);ctx.stroke();ctx.fillText(t+'s',x-5,230);}
 const b=graphDrag?.bounds||timelineBounds(),y=a=>200-(a-b.lo)/(b.hi-b.lo)*165;
 ctx.strokeStyle='#c5ee94';ctx.lineWidth=2;ctx.beginPath();
 keys.forEach((p,i)=>{if(!i){ctx.moveTo(45+p.time/timelineLength*820,y(b.angles[i]));return;}const prev=keys[i-1];for(let n=1;n<=50;n++){const q=bezierPoint(n/50,p.curve||curveDefault());ctx.lineTo(45+(prev.time+(p.time-prev.time)*q.x)/timelineLength*820,y(b.angles[i-1]+(b.angles[i]-b.angles[i-1])*q.y));}});ctx.stroke();
 keys.forEach((p,i)=>{ctx.fillStyle=i===selected?'#f4b58e':'#c5ee94';ctx.beginPath();ctx.arc(45+p.time/timelineLength*820,y(b.angles[i]),6,0,Math.PI*2);ctx.fill();});
 ctx.fillStyle='#d8e3cd';ctx.fillText('Pan · '+b.lo.toFixed(1)+'° to '+b.hi.toFixed(1)+'°',12,14);
 drawHandles(ctx,b,y);
 if(timelineRunning&&Number.isFinite(state?.position?.elapsed)){const x=45+Math.min(timelineLength,visualElapsed())/timelineLength*820;ctx.strokeStyle='#8bc5ff';ctx.beginPath();ctx.moveTo(x,20);ctx.lineTo(x,210);ctx.stroke();}
}
$('timelineLinear').onclick=()=>{if(keys[selected]&&selected){keys[selected].curve=[.33,.33,.67,.67];saveTimeline();renderKeys();}};
$('timelineSmooth').onclick=()=>{if(keys[selected]&&selected){keys[selected].curve=curveDefault();saveTimeline();renderKeys();}};
$('captureKey').onclick=async()=>{
 syncKeyInputs();
 if(!ready())return;pending=true;controls();const r=await command('pan/read');pending=false;controls();const pose=r?.telemetry?.['84']?.encoder_deg;if(!pose)return;
 if(keys.length>=8||keys.at(-1)?.time>=timelineLength){timelineMessage('Timeline is full. Remove a keyframe or reduce its time before capturing another.');return;}
 keys.push({time:keys.length?Math.min(timelineLength,keys.at(-1).time+2):0,pan:pose.pan,pose:{...pose},curve:curveDefault(),captured:true});selected=keys.length-1;saveTimeline();renderKeys();timelineMessage('Pose captured. Pan is played back; tilt/roll readings are saved as reference.');
};
$('duplicateKey').onclick=()=>{syncKeyInputs();if(!keys.length||keys.length>=8)return;const p=keys.at(-1);if(p.time>=timelineLength){timelineMessage('Reduce the last time below the timeline length before adding another keyframe.');return;}keys.push({...p,time:Math.min(timelineLength,p.time+2),curve:curveDefault(),captured:false});selected=keys.length-1;saveTimeline();renderKeys();};
$('timelineStop').onclick=()=>{timelineCancelled=true;stop();};
function validateTimeline(){
 keys.forEach((p,i)=>{p.issue=!Number.isFinite(p.pan)||Math.abs(p.pan)>180||!Number.isFinite(p.time)||p.time<0||p.time>timelineLength||(i===0?p.time!==0:p.time-keys[i-1].time<.5);});
 if(keys.length&&Math.max(...timelineBounds().angles)-Math.min(...timelineBounds().angles)>10+1e-6)keys.forEach(p=>p.issue=true);
 const bad=keys.findIndex(p=>p.issue);if(bad>=0){selected=bad;renderKeys();timelineMessage('Fix the highlighted keyframe: pan within ±180°, first time 0, at least 0.5 s between points, end within the selected length, and total pan span ≤10°.');return false;}return true;
}
$('timelinePlay').onclick=async()=>{
 syncKeyInputs();
 if(!ready()||keys.length<2||!validateTimeline())return;
 timelineRunning=true;timelineCancelled=false;pending=true;controls();renderKeys();
 try{
  const r=await command('position/start',{points:keys.map(p=>({time:p.time,pan:p.pan,curve:p.curve||curveDefault()})),speed:Number($('panSpeed').value),duration:timelineLength,require_camera:false});
  if(!r){if($('error').textContent.includes('first keyframe')){keys[0].issue=true;selected=0;}throw Error('Playback could not start. '+$('error').textContent+' Your keyframes are saved.');}
  const id=r.position.id;let seq=0;
  while(state.position?.id===id&&state.position.active){
   if(timelineCancelled){await command('stop');break;}
   if(!await command('position/heartbeat',{id,sequence:seq++}))break;
   timelineMessage('Playing pan timeline. Measured position appears in the feedback chart.');drawTimeline();await new Promise(r=>setTimeout(r,90));
  }
  timelineMessage(state.position?.message||'Playback stopped.');
 }catch(e){timelineMessage(e.message);}finally{timelineRunning=false;pending=false;controls();renderKeys();}
};
const timelinePreviousStop=stop;stop=async function(){timelineCancelled=true;return timelinePreviousStop();};$('stop').onclick=()=>stop();
function timelineBlocker(){
 if(timelineRunning)return '';
 if(!online)return 'Backend unavailable. Restart the local server, then reconnect.';
 if(!state?.connected)return 'Connect the gimbal to play. Your keyframes are saved.';
 if(!ready())return 'Wait for the current motion to stop.';
 if(keys.length<2)return 'Add at least two keyframes.';
 const b=timelineBounds();
 if(Math.max(...b.angles)-Math.min(...b.angles)>10+1e-6)return 'This path spans '+(Math.max(...b.angles)-Math.min(...b.angles)).toFixed(1)+'°. Reduce the pan span to 10° or use Fit span to preserve its shape.';
 if(keys.some((p,i)=>!Number.isFinite(p.pan)||Math.abs(p.pan)>180||!Number.isFinite(p.time)||p.time>timelineLength||p.time<0||(i===0?p.time!==0:p.time-keys[i-1].time<.5)))return 'Correct the highlighted times/angles: start at 0, leave 0.5 s between keys, and stay within the timeline length.';
 return '';
}
setInterval(()=>{
 const disabled=!ready()||timelineRunning,reason=timelineBlocker();
 $('captureKey').disabled=disabled;$('duplicateKey').disabled=timelineRunning||!keys.length||keys.length>=8;
 $('timelinePlay').disabled=!!reason||timelineRunning;$('timelinePlay').title=reason;
 $('timelineBlocker').textContent=reason;
 $('timelineStop').disabled=!timelineRunning;$('timelineFit').disabled=timelineRunning||keys.length<2;$('timelineAlign').disabled=disabled||!keys.length;$('timelineLength').disabled=timelineRunning;
 $('timelineLinear').disabled=$('timelineSmooth').disabled=timelineRunning||selected<1;
 document.querySelectorAll('#keyframes .key-row').forEach((row,i)=>{const p=keys[i];row.classList.toggle('invalid',!!reason&&(reason.startsWith('This path')||!Number.isFinite(p?.pan)||Math.abs(p?.pan)>180||p?.time>timelineLength||i>0&&p.time-keys[i-1].time<.5));});
},100);
$('timelineLength').oninput=$('timelineLength').onchange=()=>{
 syncKeyInputs();const n=Number($('timelineLength').value);
 if(!Number.isFinite(n)||n<1||n>60){timelineMessage('Enter a timeline length from 1 to 60 seconds.');$('timelineLength').value=timelineLength;return;}
 timelineLength=n;localStorage.setItem('gimbalTimelineLength',n);renderKeys();
};
function graphPoint(e){const r=$('timelinePlot').getBoundingClientRect();return {x:(e.clientX-r.left)*900/r.width,y:(e.clientY-r.top)*240/r.height};}
function handlePoints(b=timelineBounds()){
 if(!keys[selected])return [];
 const segments=[];if(selected>0)segments.push({segment:selected,j:2});if(selected+1<keys.length)segments.push({segment:selected+1,j:0});
 return segments.map(({segment,j})=>{const a=keys[segment-1],z=keys[segment],h=z.curve||curveDefault();return {segment,j,x:45+(a.time+(z.time-a.time)*h[j])/timelineLength*820,y:200-(b.angles[segment-1]+(b.angles[segment]-b.angles[segment-1])*h[j+1]-b.lo)/(b.hi-b.lo)*165};});
}
function drawHandles(ctx,b,y){
 const handles=handlePoints(b);if(!handles.length)return;
 ctx.strokeStyle='#f4b58e';ctx.lineWidth=1;
 for(const h of handles){ctx.beginPath();ctx.moveTo(45+keys[selected].time/timelineLength*820,y(b.angles[selected]));ctx.lineTo(h.x,h.y);ctx.stroke();ctx.fillStyle='#f4b58e';ctx.fillRect(h.x-5,h.y-5,10,10);}
}
let graphDrag=null;
$('timelinePlot').onpointerdown=e=>{
 if(timelineRunning||!keys.length)return;syncKeyInputs();const q=graphPoint(e),b=timelineBounds();
 const handle=handlePoints(b).find(h=>Math.hypot(q.x-h.x,q.y-h.y)<14);
 if(handle){graphDrag={kind:'handle',j:handle.j,segment:handle.segment,bounds:b};}
 else {let nearest=-1,distance=18;keys.forEach((p,i)=>{const d=Math.hypot(q.x-(45+p.time/timelineLength*820),q.y-(200-(b.angles[i]-b.lo)/(b.hi-b.lo)*165));if(d<distance){distance=d;nearest=i;}});if(nearest<0)return;selected=nearest;graphDrag={kind:'key',index:nearest,bounds:b};renderKeys();}
 e.currentTarget.setPointerCapture(e.pointerId);
};
$('timelinePlot').onpointermove=e=>{
 if(!graphDrag)return;const q=graphPoint(e),b=graphDrag.bounds;
 if(graphDrag.kind==='handle'){
  const index=graphDrag.segment,p=keys[index],a=keys[index-1],j=graphDrag.j,h=p.curve||(p.curve=curveDefault());
  const t=(q.x-45)/820*timelineLength,angle=b.lo+(200-q.y)/165*(b.hi-b.lo),change=b.angles[index]-b.angles[index-1];
  h[j]=Math.max(j?h[0]:0,Math.min(j?1:h[2],(t-a.time)/(p.time-a.time)));
  if(Math.abs(change)>.001)h[j+1]=Math.max(j?h[1]:0,Math.min(j?1:h[3],(angle-b.angles[index-1])/change));
 }else{
  const i=graphDrag.index,p=keys[i];if(i)p.time=Math.round(Math.max(keys[i-1].time+.5,Math.min(keys[i+1]?keys[i+1].time-.5:timelineLength,(q.x-45)/820*timelineLength))*10)/10;
  p.pan=Math.round(wrapPan(b.lo+(200-q.y)/165*(b.hi-b.lo))*10)/10;p.captured=false;
 }
 drawTimeline();
};
$('timelinePlot').onpointerup=$('timelinePlot').onpointercancel=()=>{if(graphDrag){graphDrag=null;saveTimeline();renderKeys();}};
let clockRun=null,clockStart=0,clockOffset=0,clockLast=0;
function visualElapsed(){
 const p=state?.position,now=performance.now();
 if(clockRun!==p?.id){clockRun=p?.id;clockStart=now;clockOffset=p?.elapsed||0;clockLast=clockOffset;}
 const estimate=p?.status==='moving'?Math.min((p.elapsed||0)+.35,clockOffset+(now-clockStart)/1000):(p?.elapsed||0);
 clockLast=Math.max(clockLast,estimate);return clockLast;
}
function animateTimeline(){if(timelineRunning)drawTimeline();requestAnimationFrame(animateTimeline);}
renderKeys();requestAnimationFrame(animateTimeline);
$('timelineFit').onclick=()=>{if(timelineRunning)return;syncKeyInputs();const b=timelineBounds(),span=Math.max(...b.angles)-Math.min(...b.angles);if(span>10){keys.forEach((p,i)=>{p.pan=wrapPan(b.angles[0]+(b.angles[i]-b.angles[0])*10/span);p.captured=false;});saveTimeline();renderKeys();timelineMessage('Path scaled to a 10° span around its first keyframe.');}};
$('timelineAlign').onclick=async()=>{if(!ready())return;syncKeyInputs();pending=true;controls();const r=await command('pan/read');pending=false;controls();const pan=r?.telemetry?.['84']?.encoder_deg?.pan;if(Number.isFinite(pan)&&keys.length){const shift=panDifference(pan,keys[0].pan);keys.forEach(p=>{p.pan=wrapPan(p.pan+shift);p.captured=false;});saveTimeline();renderKeys();timelineMessage('Path shifted to start at the current encoder angle. No motor movement was sent.');}};
