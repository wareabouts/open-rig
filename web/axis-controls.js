let probeRun=false;
$('axisProbe').onclick=async()=>{
 if(!ready()||!positionCameraReady())return;
 probeRun=true;pending=true;controls();
 try{
  const start=await command('axis/start',{axis:$('probeAxis').value,speed:Number($('probeSpeed').value),duration:Number($('probeDuration').value)});
  if(!start)throw Error('Pulse could not start. Check the selected axis, raw value and duration.');
  let seq=0;const id=start.position.id;
  while(state.position?.id===id&&state.position.active){
   if(!positionCameraReady()){await command('stop');throw Error('Tracking lost. Face the marker toward the camera and restart tracking.');}
   if(!await command('position/heartbeat',{id,sequence:seq++}))break;
   await new Promise(r=>setTimeout(r,90));
  }
  const r=state.position;
  $('probeHelp').textContent=r.message+(r.encoder_delta?' Encoder change: '+Object.entries(r.encoder_delta).map(([a,v])=>a+' '+v.toFixed(2)+'°').join(' / '):'');
 }catch(e){$('probeHelp').textContent=e.message;}
 finally{probeRun=false;pending=false;controls();}
};
setInterval(()=>{$('axisProbe').disabled=!ready()||!positionCameraReady()||probeRun;for(const id of ['probeAxis','probeSpeed','probeDuration'])$(id).disabled=probeRun;},100);
$('stickPlane').onchange=()=>{document.querySelector('#joystick .axis.top').textContent=$('stickPlane').value==='pan_roll'?'ROLL +':'TILT +';setAim(0);};
$('probeAxis').onchange=()=>{const roll=$('probeAxis').value==='roll';$('probeSpeed').min=roll?-50:-100;$('probeSpeed').max=roll?50:100;$('probeDuration').max=roll?.5:1.5;if(roll){$('probeSpeed').value=Math.max(-50,Math.min(50,Number($('probeSpeed').value)));$('probeDuration').value=Math.min(.5,Number($('probeDuration').value));}};

$('rangeSurvey').onclick=async()=>{
 if(!ready()||!tracking)return;
 probeRun=true;pending=true;controls();
 try{
  const start=await command('axis/survey',{axis:$('probeAxis').value,speed:Number($('probeSpeed').value),duration:Number($('surveyDuration').value)});
  if(!start)throw Error('Sweep could not start. Use ±10 to ±50 raw, a 1–30 second budget, and start camera tracking.');
  let seq=0;const id=start.position.id;
  while(state.position?.id===id&&state.position.active){
   if(!tracking){await command('stop');throw Error('Camera tracking was stopped. Restart it before another sweep.');}
   if(!await command('position/heartbeat',{id,sequence:seq++}))break;
   $('probeHelp').textContent=state.position.message;
   await new Promise(r=>setTimeout(r,90));
  }
  const r=state.position;
  $('probeHelp').textContent=r.message+(r.encoder_delta?' Encoder travel: '+Object.entries(r.encoder_delta).map(([a,v])=>a+' '+v.toFixed(2)+'°').join(' / '):'');
 }catch(e){$('probeHelp').textContent=e.message;}
 finally{probeRun=false;pending=false;controls();}
};
setInterval(()=>{$('rangeSurvey').disabled=!ready()||!tracking||probeRun;$('surveyDuration').disabled=probeRun;},100);

$('speedPair').onclick=async()=>{
 if(!ready()||!positionCameraReady())return;
 probeRun=true;pending=true;controls();
 try{
  const start=await command('axis/speed',{axis:$('probeAxis').value,speed:Number($('speedLevel').value)});
  if(!start)throw Error('Speed test could not start. Keep the marker tracked and start tilt near level.');
  const id=start.position.id;let sequence=0;
  while(state.position?.id===id&&state.position.active){
   if(!positionCameraReady()){await command('stop');throw Error('Tracking lost. Restore a clear marker view and use a lower speed.');}
   if(!await command('position/heartbeat',{id,sequence:sequence++}))break;
   $('probeHelp').textContent=state.position.message;
   await new Promise(r=>setTimeout(r,90));
  }
  $('probeHelp').textContent=state.position.message;
 }catch(e){$('probeHelp').textContent=e.message;}
 finally{probeRun=false;pending=false;controls();}
};
setInterval(()=>{$('speedPair').disabled=!ready()||!positionCameraReady()||probeRun;$('speedLevel').disabled=probeRun;},100);
