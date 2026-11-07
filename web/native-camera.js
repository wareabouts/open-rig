// Native acquisition owns measurement timing; UI polls batches and matched previews.
let nativeActive=null,nativeGeneration=0,nativeAfter=0,nativePreviewSequence=0;
let nativeDisplayTimes=[],nativeDisplayAge=0;
let nativeStopping=Promise.resolve();
function hasCamera(){return !!cameraStream || !!nativeActive;}
function cameraGeometry(){return nativeActive?{available:true,camera:nativeActive.camera,width:nativeActive.width,height:nativeActive.height}:{available:!!cameraStream && $('preview').readyState>=2,camera:cameraStream?.getVideoTracks()[0]?.getSettings().deviceId || cameraStream?.getVideoTracks()[0]?.label,width:$('preview').videoWidth,height:$('preview').videoHeight};}
async function nativeRequest(action,data={}){
 const r=await fetch('/api/native/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Control-Token':token},body:JSON.stringify(data)});
 const result=await r.json();if(!r.ok)throw Error(result.error);return result;
}
async function listNativeCameras(){
 try{
  const r=await fetch('/api/native/cameras'),data=await r.json();if(!r.ok)throw Error(data.error);
  const selected=localStorage.getItem('gimbal-native-camera');
  $('cameraSelect').replaceChildren(...data.cameras.map(d=>new Option(d.label,d.id)));
  if(data.cameras.some(d=>d.id===selected))$('cameraSelect').value=selected;
  else {const preferred=data.cameras.find(d=>d.label.includes('StreamCam'));if(preferred)$('cameraSelect').value=preferred.id;}
  if(selected && !data.cameras.some(d=>d.id===selected) && data.cameras.length)$('cameraStatus').textContent='Your previously selected webcam is not connected. Plug it in and click Refresh cameras, or choose another camera and use its matching calibration.';
  if(!data.cameras.length)$('cameraStatus').textContent='No native cameras found. Connect a webcam, then click Refresh cameras.';
 }catch(e){$('cameraStatus').textContent=e.message+' Click Refresh cameras to retry.';}
}
async function stopNative(){
 nativeGeneration++;nativeActive=null;nativeAfter=0;nativePreviewSequence=0;
 $('nativePreview').hidden=true;$('nativePreview').removeAttribute('src');$('preview').hidden=false;
 nativeStopping=nativeRequest('stop').catch(e=>{$('cameraStatus').textContent=e.message;});
 await nativeStopping;
}
async function startNative(){
 if(cameraBusy)return;cameraBusy=true;visionControls();
 try{
  await stopCamera();await nativeStopping;
  const [width,height]=$('cameraResolution').value.split('x').map(Number),fps=Number($('cameraRate').value),device=$('cameraSelect').value;
  $('cameraStatus').textContent='Opening native camera and applying device frame timing…';
  const r=await nativeRequest('start',{device,width,height,fps});
  nativeActive=r;localStorage.setItem('gimbal-native-camera',device);nativeAfter=0;
  $('preview').hidden=true;$('nativePreview').hidden=false;$('camera').textContent='Turn camera off';
  calibrationInfo(r.vision);
  $('cameraStatus').textContent=`Native ${r.label} · ${width} × ${height} · requested ${fps} fps. Preview follows captured frames, up to 60 fps. Grayscale uses the camera luminance plane for efficient tracking.`;
  $('exposureInfo').textContent='Use USB exposure settings for this native camera.';
  $('trackingStatus').textContent=savedCalibration?'Saved native calibration restored. Ready to track.':'This native camera mode needs calibration. Capture board views, then Solve calibration. Browser calibrations remain saved separately.';
  const generation=++nativeGeneration;nativePoll(generation);nativePreviewLoop(generation);
 }catch(e){$('cameraStatus').textContent=e.message+' Retry Enable camera after correcting the settings. Saved calibration is preserved.';}
 finally{cameraBusy=false;visionControls();}
}
async function nativePoll(generation){
 if(generation!==nativeGeneration || !nativeActive)return;
 try{
  const response=await fetch('/api/native/status?after='+nativeAfter+'&session='+nativeActive.session);const s=await response.json();if(!response.ok)throw Error(s.error);
  if(generation!==nativeGeneration)return;
  $('cameraFps').textContent=`Native capture ${Number(s.capture_fps||0).toFixed(1)} fps · full pose pipeline ${Number(s.pose_fps||0).toFixed(1)} fps · ${Number(s.processing_ms||0).toFixed(1)} ms processing · ${s.capture_drops||0} capture drops · preview ${nativeDisplayRate().toFixed(1)} fps · ${nativeDisplayAge.toFixed(0)} ms image age`;
  if(!s.active)throw Error(s.error||'Native camera stopped. Click Enable camera to reconnect.');
  if(tracking && !s.tracking){tracking=false;clearTrackerOverlay();$('tracking').textContent='Start tracking';$('trackingStatus').textContent=s.error||'Native tracking stopped. Capture or select a matching calibration, then retry.';}
  if(tracking){
   for(const r of s.results||[]){if(r.sequence<=nativeAfter)continue;nativeAfter=r.sequence;consumePose(r,false);}
   if(s.results?.length)plotMeasurements();
   $('trackingPerformance').textContent=`${s.pose_fps.toFixed(1)} full pose fps · ${s.processing_ms.toFixed(1)} ms processing · ${s.valid}/${s.processed} valid poses · native timestamps`;
  }

 }catch(e){if(generation!==nativeGeneration)return;nativeActive=null;tracking=false;clearTrackerOverlay();$('camera').textContent='Enable camera';$('cameraStatus').textContent=e.message;return;}
 setTimeout(()=>nativePoll(generation),50);
}
$('captureBackend').onchange=async()=>{const active=hasCamera();await stopCamera();await listCameras();if(active)await startCamera();};
$('cameraSelect').onchange=()=>{localStorage.setItem($('captureBackend').value==='native'?'gimbal-native-camera':'gimbal-camera',$('cameraSelect').value);if(hasCamera())startCamera();};
listCameras();

$('saveFrames').addEventListener('change',()=>{if(nativeActive)nativeRequest('recording',{save_frame:$('saveFrames').checked}).catch(e=>{$('trackingStatus').textContent=e.message;});});

function nativeDisplayRate(){
 const t=nativeDisplayTimes;
 return t.length>1 && performance.now()-t[t.length-1]<1000 ? (t.length-1)*1000/(t[t.length-1]-t[0]) : 0;
}
async function nativePreviewLoop(generation){
 nativeDisplayTimes=[];
 const canvas=$('nativePreview'),ctx=canvas.getContext('2d');
 while(generation===nativeGeneration && nativeActive){
  let bitmap;
  try{
   const response=await fetch('/api/native/frame?after='+nativePreviewSequence+'&session='+nativeActive.session);
   if(response.status===204){await new Promise(r=>setTimeout(r,2));continue;}
   if(!response.ok)throw Error('Preview delivery failed');
   const buffer=await response.arrayBuffer(),length=new DataView(buffer).getUint32(0,true);
   const meta=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,4,length)));
   bitmap=await createImageBitmap(new Blob([buffer.slice(4+length)],{type:'image/jpeg'}));
   await new Promise(requestAnimationFrame);
   if(generation!==nativeGeneration || !nativeActive)break;
   if(canvas.width!==bitmap.width || canvas.height!==bitmap.height){canvas.width=bitmap.width;canvas.height=bitmap.height;}
   ctx.drawImage(bitmap,0,0);nativePreviewSequence=meta.sequence;
   if(tracking && meta.pose)drawTrackerOverlay(meta.pose);else clearTrackerOverlay();
   nativeDisplayAge=Date.now()-meta.capture_epoch_ms;
   nativeDisplayTimes.push(performance.now());if(nativeDisplayTimes.length>180)nativeDisplayTimes.shift();
  }catch(e){
   if(generation!==nativeGeneration)break;
   $('cameraStatus').textContent=e.message+'. Retrying preview; measurements continue. If this persists, turn camera off and enable it again.';
   await new Promise(r=>setTimeout(r,500));
  }finally{bitmap?.close();}
 }
}
