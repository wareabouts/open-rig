let overlayExpiry = null;
const overlayHold = new OverlayHold();
const frameClock = new FrameClock($('preview'));
function clearTrackerOverlay(reset=true){
  if(reset)overlayHold.reset();
  clearTimeout(overlayExpiry);
  const canvas=$('trackerOverlay');
  canvas.getContext('2d').clearRect(0,0,canvas.width,canvas.height);
}
function drawTrackerOverlay(result){
  clearTrackerOverlay(false);
  if((!$('showTrackerOverlay').checked && !$('showCubeTwin').checked) || !hasCamera() || !tracking)return;
  const display=overlayHold.sample(result,Date.now(),$('showPrediction').checked);
  const source=result;
  result=display.pose;
  if(Date.now()-result.capture_epoch_ms>=500)return;
  const canvas=$('trackerOverlay'), [w,h]=result.frame_size;
  canvas.width=w;canvas.height=h;
  const ctx=canvas.getContext('2d'), scale=w/640;
  ctx.globalAlpha=display.alpha;
  ctx.lineWidth=2*scale;ctx.font=`600 ${12*scale}px sans-serif`;
  function label(text,x,y,color){
    const width=ctx.measureText(text).width;
    x=Math.max(4,Math.min(w-width-8,x));y=Math.max(18*scale,Math.min(h-4,y));
    ctx.fillStyle='#101613e6';ctx.fillRect(x-3,y-14*scale,width+6,18*scale);
    ctx.fillStyle=display.held?'#ffd080':color;ctx.fillText(text,x,y);
  }
  const twin=(result.valid || display.held) && $('showCubeTwin').checked && result.cube_overlay;
  if(twin){
    for(const face of twin.faces){
      ctx.setLineDash(face.front?[]:[4*scale,4*scale]);
      ctx.strokeStyle=display.held?'#ffd080':face.front?'#74e7ff':'#74e7ff55';
      ctx.fillStyle=display.held?'#eeb94f22':'#49b9da22';
      ctx.beginPath();face.pixels.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
      if(face.front)ctx.fill();ctx.stroke();
      if(face.front){const c=face.pixels.reduce((a,p)=>[a[0]+p[0]/4,a[1]+p[1]/4],[0,0]);label(`Face ${face.id}`,c[0],c[1],'#b7f4ff');}
    }
    ctx.setLineDash([]);
    const [origin,...ends]=twin.axes;
    ends.forEach((end,i)=>{ctx.strokeStyle=['#ff8b82','#8cde9b','#7bcfff'][i];ctx.beginPath();ctx.moveTo(...origin);ctx.lineTo(...end);ctx.stroke();label(['Cube X','Cube Y','Cube Z'][i],end[0]+4*scale,end[1],ctx.strokeStyle);});
    label(`Position mm · X ${twin.position_mm[0].toFixed(0)}  Y ${twin.position_mm[1].toFixed(0)}  Z ${twin.position_mm[2].toFixed(0)}`,12*scale,24*scale,'#b7f4ff');
  }
  for(const detection of ($('showTrackerOverlay').checked?result.detections:[])||[]){
    const accepted=result.valid && (result.target!=='cube'?detection.id===0:result.visible_ids.includes(detection.id));
    const color=!detection.target?'#b1bab5':accepted?'#a4ee91':'#ffd080';
    const pts=detection.corners;
    ctx.strokeStyle=color;ctx.setLineDash(detection.target?[]:[5*scale,4*scale]);
    ctx.beginPath();pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.stroke();ctx.setLineDash([]);
    // Dot identifies the decoded top-left corner, independent of screen rotation.
    ctx.fillStyle=color;ctx.beginPath();ctx.arc(...pts[0],3*scale,0,2*Math.PI);ctx.fill();
    label(`ID ${detection.id}${!detection.target?' · other':accepted?'':' · pose unavailable'}`,pts[0][0],pts[0][1]-8*scale,color);
  }
  for(const axes of ($('showTrackerOverlay').checked?result.overlay_axes:[])||[]){
    const [origin,...ends]=axes.pixels;
    ends.forEach((end,i)=>{
      const color=['#ff8b82','#8cde9b','#7bcfff'][i], dx=end[0]-origin[0],dy=end[1]-origin[1],angle=Math.atan2(dy,dx);
      ctx.strokeStyle=color;ctx.fillStyle=color;
      ctx.beginPath();ctx.moveTo(...origin);ctx.lineTo(...end);ctx.stroke();
      if(Math.hypot(dx,dy)>3*scale){
        ctx.beginPath();ctx.moveTo(...end);
        for(const a of [angle-.45,angle+.45])ctx.lineTo(end[0]-8*scale*Math.cos(a),end[1]-8*scale*Math.sin(a));
        ctx.closePath();ctx.fill();
      }else{ctx.beginPath();ctx.arc(...end,4*scale,0,2*Math.PI);ctx.stroke();}
      label(['X','Y','N'][i],end[0]+5*scale,end[1]-4*scale,color);
    });
  }
  if(display.held)label(`${display.predicted?'PREDICTED':'HELD'} · ${Math.round(display.age)} ms · display only`,12*scale,46*scale,'#ffd080');
  // Animate fading even when responses stop arriving.
  overlayExpiry=setTimeout(()=>drawTrackerOverlay(source),33);
}
$('showTrackerOverlay').onchange=()=>{clearTrackerOverlay();};
$('showPrediction').onchange=()=>{clearTrackerOverlay();};
$('showCubeTwin').onchange=()=>{clearTrackerOverlay();};
setInterval(()=>{if(!hasCamera() || !tracking || !online)clearTrackerOverlay();},200);

let trackingGeneration = 0, sampleCount = 0, savedCalibration = null;
let activeCubeLayout = null, targetBusy = false;
const captureTips = ['Center, board facing camera','Left side of frame','Right side of frame','Top of frame','Bottom of frame','Center, tilt left','Center, tilt right','Center, tilt top away','Center, tilt bottom away','Closer, all corners visible','Farther away, corners still clear','Upper left, tilted','Upper right, tilted','Lower left, tilted','Lower right, tilted'];
function visionControls(){
  for(const id of ['captureBackend','cameraSelect','cameraResolution','cameraRate'])$(id).disabled=cameraBusy || experimentRunning || visionBusy;
  $('camera').disabled=cameraBusy || experimentRunning || (!online && $('captureBackend').value==='native');
  for(const id of ['usePrintedCube','useFlatMarker','cubeLayoutFile'])$(id).disabled=!online || tracking || visionBusy || targetBusy || experimentRunning;
  for(const id of ["testPattern","testMode","testProfile","testOpcode","testDuration","testValue"])$(id).disabled=experimentRunning;
  const geometry=cameraGeometry(),available=geometry.available,currentCamera=geometry.camera;
  const matches=savedCalibration && [savedCalibration.camera,...(savedCalibration.camera_aliases||[])].includes(currentCamera) && geometry.width===savedCalibration.size[0] && geometry.height===savedCalibration.size[1];
  $('cameraCalibrationHelp').textContent=available && !matches?'This camera needs calibration. Open Camera calibration and printable targets below, collect checkerboard views, then Solve calibration. Do not reuse another camera’s calibration.':matches?'Calibration matches this camera and resolution.':'';
  $('reuseProfile').disabled=!online || !available || !$('savedProfile').value || visionBusy || tracking;
  $('reuseCamera').disabled=!online || !available || !savedCalibration || !!matches || visionBusy || tracking;
  $('positionMinus').disabled=$('positionPlus').disabled=!ready() || !tracking || !measurements.at(-1)?.valid || experimentRunning;
  $('experiment').disabled=!ready() || !tracking || !measurements.at(-1)?.valid || experimentRunning;
  $('sample').disabled=!online || !available || visionBusy || cameraBusy || tracking;
  $('solve').disabled=!online || sampleCount<15 || visionBusy || cameraBusy || tracking;
  $('resetSamples').disabled=$('undoSample').disabled=!online || sampleCount===0 || visionBusy || cameraBusy || tracking;
  $('tracking').disabled=!online || visionBusy || targetBusy || (!tracking && (!available || !matches));
  $('tracking').dataset.disabledReason=!online?'Start the backend.':visionBusy||targetBusy?'Wait for camera settings to finish.':!available?'Select a camera and click Enable camera.':!matches?'Open Camera calibration and use a matching saved profile or capture 15 views and solve calibration.':'';
  $('reference').disabled=!tracking || !measurements.at(-1)?.valid;
  $('exportTrack').disabled=measurements.length===0;
  $('captureProgress').setAttribute('aria-valuenow',Math.min(15,sampleCount));
  $('captureProgress').replaceChildren(...Array.from({length:15},(_,i)=>{const dot=document.createElement('span');dot.className='capture-dot'+(i<sampleCount?' filled':'');dot.textContent=i<sampleCount?'✓':i+1;return dot;}));
  $('solve').title=tracking?'Stop tracking below the rotation graph to edit or solve calibration again.':sampleCount<15?'Capture at least 15 varied checkerboard views first.':'';
  $('captureGuide').textContent=tracking?'Calibration controls are locked while tracking. Click Stop tracking below the rotation graph to edit them.':sampleCount>=15?`${sampleCount} views saved. Solve is ready; additional varied views are welcome.`:`${sampleCount} / 15 saved. Next suggestion: ${captureTips[sampleCount]}. Hold still, keep all corners visible, then capture.`;
}
setInterval(visionControls,300);

let tracking = false, measurements = [], visionBusy = false;
async function visionRequest(action, data={}) {
  const r=await fetch('/api/vision/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Control-Token':token},body:JSON.stringify(data)});
  const result=await r.json(); if(!r.ok)throw Error(result.error); return result;
}
function frame() {
  if(nativeActive)return {native:true};
  const video=$('preview');
  if(!cameraStream || video.readyState<2 || !video.videoWidth)throw Error('Enable the camera and wait for a live image first.');
  const canvas=document.createElement('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight;
  canvas.getContext('2d').drawImage(video,0,0);
  return {image:canvas.toDataURL('image/jpeg',.85).split(',')[1],capture_epoch_ms:Date.now(),camera:cameraStream.getVideoTracks()[0].getSettings().deviceId || cameraStream.getVideoTracks()[0].label};
}
function calibrationInfo(r) {
  if(r.profiles){const selected=$('savedProfile').value;$('savedProfile').replaceChildren(new Option('Choose a saved profile',''),...r.profiles.map(p=>new Option(`${p.camera.startsWith('native:')?'Native '+p.camera.slice(7):'Browser '+p.camera.slice(0,8)} · ${p.size.join(' × ')} · RMS ${Number(p.rms||0).toFixed(3)} px`,p.key)));if(r.profiles.some(p=>p.key===selected))$('savedProfile').value=selected;}

  if(r.target!==undefined){
    activeCubeLayout=r.cube_layout;
    $('targetStatus').textContent=activeCubeLayout?`Cube ${activeCubeLayout.cube_id} · ${activeCubeLayout.spec.size} mm · IDs ${activeCubeLayout.faces.map(f=>f.id).join(', ')} · marker ${activeCubeLayout.spec.marker_size.toFixed(3)} mm`:'Flat ID 0 · 50 mm marker';
    $('cubeFaces').textContent=activeCubeLayout?'Visible faces: waiting for tracking.':'';
  }
  sampleCount=r.samples ?? sampleCount;
  if(r.calibration!==undefined)savedCalibration=r.calibration;
  const c=savedCalibration;
  visionControls();
  $('calibrationStatus').textContent=`${r.samples ?? 0} board views collected. `+(c?`Saved calibration: ${c.size.join(' × ')}, RMS ${c.rms.toFixed(3)} px. Recalibrate after changing camera, resolution or zoom.`:'Capture at least 15 varied board views, then solve.');
}
async function calibrationAction(action) {
  if(visionBusy||tracking)return;
  visionBusy=true;
  for(const id of ['sample','solve','resetSamples'])$(id).disabled=true;
  try {
    const r=await visionRequest(action,action==='sample'?frame():{});
    calibrationInfo(r);
    if(action==='sample')$('calibrationStatus').textContent=r.message;
  }catch(e){$('calibrationStatus').textContent=e.message;}
  finally{visionBusy=false;visionControls();}
}
$('undoSample').onclick=()=>calibrationAction('undo');
$('sample').onclick=()=>calibrationAction('sample');$('solve').onclick=()=>calibrationAction('solve');$('resetSamples').onclick=()=>calibrationAction('reset');
$('reference').onclick=async()=>{try{await visionRequest('reference');measurements=[];$('trackingStatus').textContent='Next valid frame becomes the reference.';}catch(e){$('trackingStatus').textContent=e.message;}};
function plotMeasurements(){
  const ctx=$('plot').getContext('2d'),w=900,h=200;ctx.clearRect(0,0,w,h);
  const data=measurements.slice(-150),valid=data.filter(x=>x.valid);
  const bound=Math.max(5,...valid.flatMap(x=>x.relative_rotation_deg.map(Math.abs)));
  ctx.strokeStyle='#394a37';ctx.beginPath();ctx.moveTo(0,h/2);ctx.lineTo(w,h/2);ctx.stroke();
  ['#ee997f','#c5ee94','#8bc5ff'].forEach((color,axis)=>{ctx.strokeStyle=color;ctx.beginPath();let drawing=false;data.forEach((r,i)=>{if(!r.valid){drawing=false;return;}const x=i*w/149,y=h/2-r.relative_rotation_deg[axis]/bound*80;if(drawing)ctx.lineTo(x,y);else ctx.moveTo(x,y);drawing=true;});ctx.stroke();});
  ctx.fillStyle='#b5c2b3';ctx.font='12px sans-serif';ctx.fillText(`±${bound.toFixed(1)}° / last ${data.length} samples`,10,18);
}
function consumePose(r,overlay=true){
 if(overlay)drawTrackerOverlay(r);
 measurements.push(r);if(measurements.length>10000)measurements.shift();
 if(r.target==='cube')$('cubeFaces').textContent=`Visible faces: ${r.visible_ids.length?r.visible_ids.join(', '):'none'}${r.face_changed?' · face visibility changed':''}${r.ignored_ids.length?' · unrelated IDs ignored: '+r.ignored_ids.join(', '):''}`;
 $('trackingStatus').textContent=r.message+(r.valid?` X ${r.relative_rotation_deg[0].toFixed(2)}° / Y ${r.relative_rotation_deg[1].toFixed(2)}° / Z ${r.relative_rotation_deg[2].toFixed(2)}° · fit ${r.reprojection_px.toFixed(2)} px`:'');
}
async function trackLoop(generation,frameMetadata={}){
  if(!tracking || generation!==trackingGeneration)return;
  const loopStarted=performance.now();
  try {
    const captureStarted=performance.now();
    const captured={...frame(),video_frame:frameMetadata};
    const captureMs=performance.now()-captureStarted;
    const r=await visionRequest('track',{...captured,save_frame:$('saveFrames').checked});
    if(generation!==trackingGeneration)return;
    const elapsed=performance.now()-loopStarted;
    const recent=measurements.slice(-29);
    const fps=recent.length && r.capture_epoch_ms>recent[0].capture_epoch_ms?1000*recent.length/(r.capture_epoch_ms-recent[0].capture_epoch_ms):0;
    $('trackingPerformance').textContent=`${fps.toFixed(1)} tracking fps · ${frameMetadata.clock||'starting'} · quality ${r.measurement_quality?.level||'unknown'} · ${Math.round(elapsed)} ms capture-to-result · capture ${captureMs.toFixed(1)} ms · server ${Math.max(0,r.processed_epoch_ms-r.received_epoch_ms).toFixed(1)} ms`;
    consumePose(r,true);plotMeasurements();
  }catch(e){if(generation!==trackingGeneration)return;tracking=false;clearTrackerOverlay();$('trackingStatus').textContent=e.message+' Fix this and click Start tracking again.';}
  $('tracking').textContent=tracking?'Stop tracking':'Start tracking';
  if(tracking && generation===trackingGeneration)frameClock.next(meta=>trackLoop(generation,meta));
}
$('tracking').onclick=async()=>{if(visionBusy)return;
 if(nativeActive){try{const enabled=!tracking;await nativeRequest('tracking',{enabled,save_frame:$('saveFrames').checked});tracking=enabled;nativeAfter=0;trackingGeneration++;clearTrackerOverlay();$('tracking').textContent=tracking?'Stop tracking':'Start tracking';}catch(e){$('trackingStatus').textContent=e.message;}return;}
tracking=!tracking;trackingGeneration++;frameClock.cancel();if(tracking){const generation=trackingGeneration;frameClock.next(meta=>trackLoop(generation,meta));}else {clearTrackerOverlay();$('tracking').textContent='Start tracking';$('trackingStatus').textContent='Tracking paused. Saved measurements remain available. Start tracking to resume observation.';}};
$('exportTrack').onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(measurements,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='gimbal-camera-measurements.json';a.click();URL.revokeObjectURL(url);};
async function loadCalibration(){if(!token){setTimeout(loadCalibration,300);return;}try{calibrationInfo(await visionRequest('info'));}catch(e){$('calibrationStatus').textContent=e.message;}}
loadCalibration();

async function selectTrackingTarget(data){
  if(tracking || experimentRunning || targetBusy)return;
  targetBusy=true;visionControls();$('targetError').hidden=true;
  try{
    calibrationInfo(await visionRequest('target',data));
    clearTrackerOverlay();measurements=[];plotMeasurements();
    $('trackingStatus').textContent='Target selected. Start tracking; the next valid pose becomes the reference.';
  }catch(e){$('targetError').hidden=false;$('targetError').textContent=e.message;}
  finally{targetBusy=false;visionControls();}
}
$('usePrintedCube').onclick=()=>selectTrackingTarget({target:'cube',printed_cube:true});
$('useFlatMarker').onclick=()=>selectTrackingTarget({target:'flat'});
$('cubeLayoutFile').onchange=async()=>{
  const file=$('cubeLayoutFile').files[0];if(!file)return;
  try{
    if(file.size>100000)throw Error('Layout file is too large. Choose layout.json from the cube print folder, not the 3MF or G-code.');
    let layout;try{layout=JSON.parse(await file.text());}catch{throw Error('This file is not valid JSON. Choose layout.json from the cube print folder. Your current target is preserved.');}
    await selectTrackingTarget({target:'cube',layout});
  }catch(e){$('targetError').hidden=false;$('targetError').textContent=e.message;}
  finally{$('cubeLayoutFile').value='';}
};


$('reuseCamera').onclick=async()=>{try{calibrationInfo(await visionRequest('adopt',{...frame(),same_physical_camera:true}));}catch(e){$('calibrationStatus').textContent=e.message;}};
let experimentRunning=false, experimentCancelled=false;
const originalStop=stop;
stop=async function(){experimentCancelled=true;return originalStop();};
$("stop").onclick=()=>stop();
$('experiment').onclick=async()=>{
  if(!ready() || !tracking || !measurements.at(-1)?.valid || experimentRunning)return;
  experimentRunning=true;experimentCancelled=false;pending=true;controls();
  const value=Number($('testValue').value), duration=Number($("testDuration").value);
  let id,seq=0;
  const pattern=$("testPattern").value;
  const start=Date.now();
  $('experimentStatus').textContent=`Testing pan ${value} for up to ${duration} seconds. Stop remains available.`;
  try{
    const result=await command('live/start',{profile:$('testProfile').value, opcode:$('testOpcode').value, telemetry:true, test_mode:$('testMode').value});if(!result)throw Error('Could not start hold.');id=result.live_id;
    const motionStart=Date.now();
    while(Date.now()-motionStart<duration*1000 && !experimentCancelled){
      const pose=measurements.at(-1);
      if(!tracking || !pose?.valid || Date.now()-pose.capture_epoch_ms>500)throw Error('Tracking lost, ambiguous, or stale. Test stopped.');
      const elapsed=(Date.now()-motionStart)/1000;
      let sample=value;
      if(pattern==='dither')sample=value-Math.sign(value)*(seq%2);
      if(pattern==='ramp')sample=Math.round(value*Math.sin(Math.PI*Math.min(1,elapsed/duration))**2);
      if(!await command('live/update',{id,sequence:seq++,value:sample,tilt:0}))throw Error('Control update failed.');
      await new Promise(resolve=>setTimeout(resolve,90));
    }
    $('experimentStatus').textContent=experimentCancelled?'Test cancelled.':'Hold complete. Stopping and saving measurement summary.';
  }catch(e){$('experimentStatus').textContent=e.message;}
  finally{
    await command('stop');experimentRunning=false;pending=false;controls();
    const data=measurements.filter(x=>x.capture_epoch_ms>=start);
    $('experimentStatus').textContent+=` ${data.filter(x=>x.valid).length} valid frames logged.`;
  }
};

async function positionProbe(direction){
  const pose=measurements.at(-1);
  if(!ready() || !tracking || !pose?.valid || Date.now()-pose.capture_epoch_ms>500)return;
  pending=true;controls();
  try{await command('position-probe',{direction});}
  finally{pending=false;controls();}
}
$('positionMinus').onclick=()=>positionProbe(-1);
$('positionPlus').onclick=()=>positionProbe(1);

$('reuseProfile').onclick=async()=>{try{calibrationInfo(await visionRequest('reuse_profile',{...frame(),profile:$('savedProfile').value,same_physical_camera:true}));$('profileStatus').textContent='Selected calibration copied to this camera profile. The original remains saved.';}catch(e){$('profileStatus').textContent=e.message;}};
