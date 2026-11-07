let positioningRun=null, positionSamples=[], positionResultId=null, positionStopReason=null;
const wrapPan=x=>((x+180)%360+360)%360-180;
const panDifference=(a,b)=>wrapPan(a-b);
function positionCameraReady(){const p=measurements.at(-1);return tracking&&p?.valid&&Date.now()-p.capture_epoch_ms<500;}
function positionControls(){
  const active=!!positioningRun;
  for(const id of ['readPan','panMinus','panPlus'])$(id).disabled=!ready()||active;
  for(const id of ['panTarget','panSpeed','panEasing','panCoordinate'])$(id).disabled=active;
  $('positionGo').disabled=!ready()||active||!positionCameraReady()||$('panTarget').value==='';
  $('positionStop').disabled=!online||(!active&&state?.phase!=='positioning');
  const encoder=state?.telemetry?.['84']?.encoder_deg?.pan;
  if(Number.isFinite(encoder))$('positionCurrent').textContent=encoder.toFixed(1)+'°';
  const mapped=$('panCoordinate').value!=='encoder',map=selectedPanMap();
  $('panTargetLabel').textContent=mapped?'Target physical pan (° from map zero)':'Target pan angle (encoder °)';
  $('panMapHelp').textContent=mapped?(map?`Measured range ${map.physical_nodes[0].toFixed(2)}° to ${map.physical_nodes.at(-1).toFixed(2)}°. Zero = encoder +170°. ${$('panCoordinate').value==='horizontal'?'Horizontal':'Vertical'} setup only; keep tilt/roll and base unchanged. Timeline still uses encoder degrees.`:'No map available. Select Encoder coordinates.'):'';
  $('panTarget').min=mapped&&map?map.physical_nodes[0]:-180;
  $('panTarget').max=mapped&&map?map.physical_nodes.at(-1):180;
  $('panRangeHelp').textContent=mapped?'Targets use measured physical degrees. No extrapolation; each move stays within 10 encoder degrees.':'Within 10° of current. Wraps at ±180°; this is not compass heading.';
  const r=state?.position;
  if(r && Number.isFinite(r.target)){
    $('positionBadge').textContent=r.status;
    if(r.id!==positionResultId){positionResultId=r.id;positionSamples=[];}
    if(r.active && Number.isFinite(r.elapsed) && positionSamples.at(-1)?.time!==r.elapsed){positionSamples.push({time:r.elapsed,angle:r.angle,target:r.target,reference:r.reference});drawPositionPlot();}
    const err=r.physical_error ?? r.final_error ?? (Number.isFinite(r.error)?-r.error:null);
    if(Number.isFinite(err))$('positionError').textContent=(err>=0?'+':'')+err.toFixed(2)+'°';
    $('positionCamera').textContent=Number.isFinite(r.camera_rotation_deg)?r.camera_rotation_deg.toFixed(2)+'°':'—';
    if(!r.active&&Number.isFinite(r.final_angle)&&positionSamples.at(-1)?.time!==r.duration){const base=positionSamples[0]?.angle??r.start_angle;positionSamples.push({time:r.duration,angle:base+panDifference(r.final_angle,base),target:r.target,reference:base+panDifference(r.target,base)});drawPositionPlot();}
    if(['reached','missed','stopped'].includes(r.status))$('positionHelp').textContent=(positionStopReason||r.message)+' Target and speed settings are preserved.';
    else if(active)$('positionHelp').textContent=r.status==='preparing'?'Reading encoder and verifying Pan Follow.':r.status==='settling'?'Stopping and measuring final error in Pan Follow.':`${r.braking ? "Braking before" : "Moving toward"} ${r.target.toFixed(1)}°. Stop remains available.`;
  }else if(!active){
    $('positionHelp').textContent=!state?.connected?'Connect the gimbal to begin.':!positionCameraReady()?'Enable the camera and Start tracking with the marker visible. Then read the current angle.':'Read the current angle or choose a ±3° target, then move.';
  }
}
function drawPositionPlot(){
 const ctx=$('positionPlot').getContext('2d');ctx.clearRect(0,0,900,220);
 if(!positionSamples.length)return;
 const d=positionSamples,base=d[0].angle,points=d.map(p=>({...p,target:base+panDifference(p.target,base)}));
 const values=points.flatMap(p=>[p.angle,p.target,p.reference]);const lo=Math.min(...values)-.5,hi=Math.max(...values)+.5,maxT=Math.max(1,d.at(-1).time);
 for(const [field,color] of [['target','#ee997f'],['reference','#8bc5ff'],['angle','#c5ee94']]){ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();points.forEach((p,i)=>{const x=40+p.time/maxT*840,y=190-(p[field]-lo)/(hi-lo)*160;i?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();}
 ctx.fillStyle='#d8e3cd';ctx.font='13px sans-serif';ctx.fillText('Target: coral · Planned: blue · Encoder: green',12,18);ctx.fillText(`${lo.toFixed(1)}° to ${hi.toFixed(1)}° · ${maxT.toFixed(1)} seconds`,12,210);
}
async function readPanTarget(offset=0){
 pending=true;controls();
 const r=await command('pan/read');pending=false;controls();
 const angle=r?.telemetry?.['84']?.encoder_deg?.pan;
 if(Number.isFinite(angle)){const value=$('panCoordinate').value!=='encoder'?mappedPan(angle)+offset:wrapPan(angle+offset);if(!Number.isFinite(value)){$('positionHelp').textContent='Current angle is outside the measured map. Select Encoder coordinates to return to +164° through +179°.';return;}$('panTarget').value=value.toFixed(2);$('panTarget').removeAttribute('aria-invalid');}
 positionControls();
}
$('readPan').onclick=()=>readPanTarget();$('panMinus').onclick=()=>readPanTarget(-3);$('panPlus').onclick=()=>readPanTarget(3);
$('positionStop').onclick=()=>stop();
$('positionGo').onclick=async()=>{
 if(!ready()||!positionCameraReady()||positioningRun)return;
 const target=Number($('panTarget').value),speed=Number($('panSpeed').value),easing=$('panEasing').value;
 const validTarget=$('panTarget').value!==''&&Number.isFinite(target)&&target>=Number($('panTarget').min)&&target<=Number($('panTarget').max);
 const validSpeed=Number.isInteger(speed)&&speed>=5&&speed<=50;
 $('panTarget').setAttribute('aria-invalid',String(!validTarget));$('panSpeed').setAttribute('aria-invalid',String(!validSpeed));
 if(!validTarget||!validSpeed){$('positionHelp').textContent=`Enter a target between ${Number($('panTarget').min).toFixed(2)}° and ${Number($('panTarget').max).toFixed(2)}° and a whole speed limit from 5 to 50.`;return;}
 positionStopReason=null;
 const run={id:null,sequence:0};positioningRun=run;pending=true;controls();positionControls();
 try{
   const r=await command('position/start',{target,speed,easing,coordinate:$('panCoordinate').value==='encoder'?'encoder':'corrected',map_profile:$('panCoordinate').value==='horizontal'?'horizontal':'vertical'});if(!r)throw Error('Could not start. Read the current angle, check the highlighted inputs and retry.');
   run.id=r.position.id;
   while(positioningRun===run){
     const status=state?.position;
     if(status?.id===run.id&&['reached','missed','stopped'].includes(status.status))break;
     if(!positionCameraReady()){positionStopReason='Camera tracking stopped or became stale. Start tracking with the marker visible, then retry.';await command('stop');throw Error(positionStopReason);}
     const beat=await command('position/heartbeat',{id:run.id,sequence:run.sequence++});
     if(!beat){if(!['reached','missed','stopped'].includes(state?.position?.status))await command('stop');break;}
     await new Promise(resolve=>setTimeout(resolve,90));
   }
 }catch(e){$('positionHelp').textContent=e.message;}
 finally{positioningRun=null;pending=false;controls();positionControls();}
};
setInterval(positionControls,100);

function mappedPan(angle){
 const map=selectedPanMap();if(!map)return NaN;const x=map.encoder_nodes,y=map.physical_nodes;
 if(angle<x[0]||angle>x.at(-1))return NaN;
 let i=0;while(i<x.length-2&&angle>x[i+1])i++;
 return y[i]+(angle-x[i])/(x[i+1]-x[i])*(y[i+1]-y[i]);
}
$('panCoordinate').onchange=()=>{$('panTarget').value='';positionControls();};

function selectedPanMap(){return state?.pan_maps?.[$('panCoordinate').value==='horizontal'?'horizontal':'vertical'] || ($('panCoordinate').value!=='horizontal'?state?.pan_map:null);}
