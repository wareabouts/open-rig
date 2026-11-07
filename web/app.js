const $ = id => document.getElementById(id);
let hold = null, aimTilt = 0;
let state = null, token = '', online = false, pending = false, aim = 0, pointer = null, lastLog = 0;
const error = message => { $('error').textContent = message; $('error').hidden = !message; };
function ready() { return online && state?.connected && state.phase === 'ready' && !pending; }
function controls() {
  $("diagnostics").disabled=!ready();
  if(state?.telemetry && Object.keys(state.telemetry).length){
    $("telemetry").textContent=JSON.stringify(state.telemetry,null,2);
    const t=state.telemetry['84'], e=t?.encoder_deg;
    if(e)$("telemetrySummary").textContent=`Encoder pan ${e.pan.toFixed(1)}° · tilt ${e.tilt.toFixed(1)}° · roll ${e.roll.toFixed(1)}° | Battery ${t.voltage} V, ${t.battery_filled_bars}/${t.battery_total_bars} bars | Remote ${t.remote_connected?'connected':'not connected'} | Updated ${new Date(t.received_at).toLocaleTimeString()}`;
  }
  $('connect').disabled = !online || pending || state?.connected || state?.phase === 'connecting';
  $('disconnect').disabled = !online || pending || state?.phase === 'disconnected';
  $('left').disabled = $('right').disabled = !ready();
  $('joystick').setAttribute('aria-disabled', String(!ready() && !(hold && !hold.ended)));
  $('stop').disabled = !online;
  $('stickPlane').disabled=!!hold||pending;
}
let diagnosticSignature="";
function render(s) {
 const signature=JSON.stringify(s.diagnostics||{});if(signature!==diagnosticSignature){diagnosticSignature=signature;const rows=Object.values(s.diagnostics||{});$("diagnosticSummary").textContent=rows.length?`Query coverage: ${rows.filter(r=>r.status==='received').length}/${rows.length} replies · expand for results`:'Query coverage';$("diagnosticResults").replaceChildren(...Object.entries(s.diagnostics||{}).map(([name,r])=>{const row=document.createElement("div");row.textContent=name.replaceAll("_"," ")+": "+r.status+(r.message?" · "+r.message:"");return row;}));}
  state = s; token = s.token || token;
  $('connection').textContent = s.connected ? 'Bluetooth connected' : s.phase;
  $('connection').className = 'badge' + (s.connected ? ' ready' : '');
  $('phase').textContent = s.phase;
  $('statusDetail').textContent = s.connected ? `SX3S-B4R2WR · Mode ${["Pan Follow","Pan/Tilt Follow","All Lock","POV"][s.mode] || s.mode}. Control values are uncalibrated. Live hold: 10 s maximum; heartbeat timeout: 350 ms.` : 'Close Hohem Joy, keep the gimbal powered on, then connect. If connecting fails, power-cycle the gimbal and retry.';
  if (s.error) error(s.error);
  if (s.events.length && s.events.at(-1).id !== lastLog) {
    const panel = $('logs'), atBottom = panel.scrollHeight-panel.scrollTop-panel.clientHeight < 40;
    panel.replaceChildren(...s.events.map(e => {
      const row = document.createElement('div'); row.className = 'entry '+e.level;
      const time = document.createElement('time'); time.textContent = new Date(e.time).toLocaleTimeString();
      const text = document.createElement('span'); text.textContent = e.message;
      row.append(time,text); return row;
    }));
    if (atBottom || !lastLog) panel.scrollTop = panel.scrollHeight;
    lastLog = s.events.at(-1).id;
  }
  $('logPath').textContent = s.log_path;
  $('sync').textContent = 'Live · refreshes every 300 ms'; controls();
}
async function poll() {
  try {
    const response = await fetch('/api/state', {signal:AbortSignal.timeout(2000)});
    if (!response.ok) throw Error('Backend returned '+response.status);
    const snapshot=await response.json();
    const reconnected=!!token && token!==snapshot.token;
    const recovered=!online;
    online = true; render(snapshot);
    if(recovered && !snapshot.error)error('');
    if(reconnected){tracking=false;trackingGeneration++;frameClock.cancel();clearTrackerOverlay();$('tracking').textContent='Start tracking';$('trackingStatus').textContent='Backend restarted. Enable the camera if needed, then click Start tracking. Saved measurements remain available.';pending=false;lastLog=0; if(hold){hold.ended=true;clearTimeout(hold.timer);hold=null;} loadCalibration();}
  } catch(e) {
    online = false; controls(); $('connection').textContent = 'Backend unavailable'; $('sync').textContent = 'Connection lost';
    error('The local backend is unreachable. Controls are disabled. If motion continues, power off the gimbal. Use Start backend in the recovery panel above. If the launcher is unavailable, double-click Start Motion Lab.command in the project folder. Your settings are preserved.');
  } finally { setTimeout(poll,300); }
}
async function command(path, data={}) {
  try {
    const response = await fetch('/api/'+path, {method:'POST',headers:{'Content-Type':'application/json','X-Control-Token':token},body:JSON.stringify(data),keepalive:path==='stop'});
    const result = await response.json();
    if (!response.ok) throw Error(result.error || 'Command failed');
    error(''); render(result); return result;
  } catch(e) { error(e.message + ' Your settings are preserved. Retry when the connection is ready.'); return false; }
}
async function action(path) { pending = true; controls(); await command(path); pending = false; controls(); }
async function move(speed) {
  if (!ready() || speed === 0) return;
  pending = true; controls();
  await command('move', {axis:'pan',speed,duration:Number($('duration').value)});
  pending = false; controls();
}
function setAim(value, tilt=0) {
  aimTilt = tilt;
  aim = value; $('aim').textContent = `P ${value > 0 ? '+' : ''}${value} / ${$("stickPlane").value==='pan_roll'?'R':'T'} ${tilt > 0 ? '+' : ''}${tilt}`;
  $('joystick').setAttribute('aria-valuenow',value);
  $('knob').style.transform = `translate(${value / Number($('speed').value) * 90}px,${-tilt / Number($('speed').value) * 90}px)`;
}
function locate(e) {
  const r = $('joystick').getBoundingClientRect();
  const fraction = Math.max(-1,Math.min(1,(e.clientX-r.left-r.width/2)/90));
  const vertical = Math.max(-1,Math.min(1,(r.top+r.height/2-e.clientY)/90));
  const scale = Math.max(1, Math.hypot(fraction, vertical));
  const limit = Number($('speed').value);
  setAim(Math.abs(fraction)<.12 ? 0 : Math.round(fraction/scale*limit), Math.abs(vertical)<.12 ? 0 : Math.round(vertical/scale*limit));
}
async function beginHold(e) {
  if (!ready() || hold) return;
  e.preventDefault();
  pointer = e.pointerId;
  $('joystick').setPointerCapture(pointer);
  locate(e);
  const current = {id:null, sequence:0, ended:false};
  hold = current; pending = true; controls();
  const result = await command('live/start',{guarded:true,require_camera:false});
  if (!result || current.ended) {
    if (result) await command('stop');
    if (hold === current) hold = null;
    pending = false; controls(); return;
  }
  current.id = result.live_id;
  async function heartbeat() {
    if (current.ended) return;
    const ok = await command('live/update', {id:current.id, sequence:current.sequence++, value:aim, tilt:$("stickPlane").value==='pan_roll'?0:aimTilt, roll:$("stickPlane").value==='pan_roll'?aimTilt:0});
    if (!ok) { stop(); return; }
    if (!current.ended) current.timer = setTimeout(heartbeat, 100);
  }
  heartbeat();
}
$('joystick').addEventListener('pointerdown',beginHold);
$('joystick').addEventListener('pointermove',e=>{if(e.pointerId===pointer)locate(e);});
$('joystick').addEventListener('pointerup',e=>{if(e.pointerId===pointer)stop();});
$('joystick').addEventListener('pointercancel',()=>{if(hold)stop();});
$('joystick').addEventListener('lostpointercapture',()=>{if(hold&&!hold.ended)stop();});
$('joystick').addEventListener('keydown',e=>{
  if(!ready())return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();setAim(Math.max(-Number($('speed').value),Math.min(Number($('speed').value),aim+(e.key==='ArrowLeft'?-5:5))));}
  if(e.key==='Enter'&&!e.repeat){e.preventDefault();const speed=aim;setAim(0);move(speed);}
});
$('connect').onclick=()=>action('connect'); $('disconnect').onclick=()=>action('disconnect');
$('left').onclick=()=>move(-Number($('speed').value)); $('right').onclick=()=>move(Number($('speed').value));
async function stop(){
  const current = hold;
  if (current) { current.ended = true; clearTimeout(current.timer); }
  pointer=null; setAim(0);
  if(online) await command('stop');
  if (hold === current && (!current || current.id)) { hold=null; pending=false; }
  controls();
}
$('stop').onclick=stop;
document.addEventListener('keydown',e=>{if(e.code==='Space'){e.preventDefault();if(!e.repeat)stop();}});
window.addEventListener('blur',()=>{pointer=null;setAim(0);if(hold||state?.moving)stop();});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&(hold||state?.moving))stop();});
window.addEventListener('pagehide',()=>{if(hold||state?.moving)stop();});
$('speed').oninput=()=>{$('speedValue').textContent=$('speed').value;setAim(0);};
$('duration').oninput=()=>{$('durationValue').textContent=Number($('duration').value).toFixed(2)+' s';};
$('download').onclick=()=>{const blob=new Blob([JSON.stringify(state?.events||[],null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='gimbal-visible-events.json';a.click();URL.revokeObjectURL(url);};
poll();

let cameraStream = null, cameraBusy = false, cameraMeterGeneration = 0;
async function listCameras(){
  if($("captureBackend").value==="native"){if(typeof listNativeCameras==="function")return listNativeCameras();return;}
  try{
    const devices=(await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==='videoinput');
    const selected=localStorage.getItem('gimbal-camera') || ''; 
    $('cameraSelect').replaceChildren(new Option('Default camera',''),...devices.map((d,i)=>new Option(d.label||`Camera ${i+1} · enable camera to see name`,d.deviceId)));
    if(devices.some(d=>d.deviceId===selected))$('cameraSelect').value=selected;
    else if(selected){$('cameraSelect').add(new Option('Selected camera disconnected',selected));$('cameraSelect').value=selected;}
  }catch(e){$('cameraStatus').textContent=`Could not list cameras: ${e.message}. Click Refresh cameras to retry.`;}
}
async function stopCamera(){
  if(typeof nativeActive!=="undefined" && nativeActive)await stopNative();
  cameraMeterGeneration++;
  if(typeof tracking!=='undefined'){tracking=false;trackingGeneration++;frameClock.cancel();clearTrackerOverlay();$('tracking').textContent='Start tracking';}
  cameraStream?.getTracks().forEach(t=>t.stop());cameraStream=null;$('preview').srcObject=null;
  $('camera').textContent='Enable camera';$('cameraFps').textContent='';
  $('trackingStatus').textContent='Camera off. Saved calibration and measurements are preserved.';
}
function measureCameraFrames(){
  const video=$('preview'),generation=++cameraMeterGeneration;
  if(!video.requestVideoFrameCallback){$('cameraFps').textContent='Delivered-frame measurement unavailable in this browser.';return;}
  let started=null,count=0,lastMedia=null,startPresented=null,startDecoded=null;
  function tick(now,meta){
    if(generation!==cameraMeterGeneration || !cameraStream)return;
    if(started===null){started=now;startPresented=meta.presentedFrames;startDecoded=video.getVideoPlaybackQuality?.().totalVideoFrames;}
    else if(meta.mediaTime!==lastMedia)count++;
    lastMedia=meta.mediaTime;
    if(now-started>=1500){$('cameraFps').textContent=`Observed video delivery: ${(1000*count/(now-started)).toFixed(1)} unique frame callbacks/s · ${(1000*(meta.presentedFrames-startPresented)/(now-started)).toFixed(1)} presented frames/s${startDecoded!==undefined?' · '+(1000*(video.getVideoPlaybackQuality().totalVideoFrames-startDecoded)/(now-started)).toFixed(1)+' decoded frames/s':''}`;startDecoded=video.getVideoPlaybackQuality?.().totalVideoFrames;started=now;count=0;startPresented=meta.presentedFrames;startDecoded=video.getVideoPlaybackQuality?.().totalVideoFrames;}
    video.requestVideoFrameCallback(tick);
  }
  video.requestVideoFrameCallback(tick);
}
async function startCamera(){
  if($("captureBackend").value==="native")return startNative();
  if(cameraBusy)return;
  cameraBusy=true;$('camera').disabled=true;$('cameraSelect').disabled=true;
  const selected=$('cameraSelect').value;
  const [width,height]=$('cameraResolution').value.split('x').map(Number),fps=Number($('cameraRate').value);
  await stopCamera();
  $('cameraStatus').textContent=`Opening selected camera at ${width} × ${height}, requesting ${fps} fps…`;
  try {
    cameraStream=await navigator.mediaDevices.getUserMedia({video:{...(selected?{deviceId:{exact:selected}}:{}),width:{exact:width},height:{exact:height},frameRate:fps===60?{ideal:fps}:{ideal:fps,max:fps}},audio:false});
    const track=cameraStream.getVideoTracks()[0];
    await track.applyConstraints({frameRate:{exact:fps}});
    const settings=track.getSettings(),capabilities=track.getCapabilities?.()||{};
    $('preview').srcObject=cameraStream;$('camera').textContent='Turn camera off';
    if(settings.deviceId){localStorage.setItem('gimbal-camera',settings.deviceId);await listCameras();$('cameraSelect').value=settings.deviceId;}
    const keys=['exposureMode','exposureTime','exposureCompensation','brightness','iso','whiteBalanceMode','focusMode'].filter(k=>capabilities[k]!==undefined);
    $('exposureInfo').textContent=keys.length?'Camera controls exposed: '+keys.map(k=>`${k}: ${JSON.stringify(capabilities[k])}; current ${JSON.stringify(settings[k])}`).join(' · '):'This camera/browser exposes no exposure, ISO, focus, or white-balance controls. Exposure remains camera-managed.';
    $('cameraStatus').textContent=`Camera ready: ${track.label} · ${settings.width} × ${settings.height} · negotiated ${Number(settings.frameRate||0).toFixed(1)} fps · requested ${fps} fps · advertised maximum ${Number(capabilities.frameRate?.max||0).toFixed(1)} fps.`;
    $('trackingStatus').textContent='Loading calibration for this camera and resolution…';
    track.onended=()=>{if(cameraStream?.getVideoTracks()[0]!==track)return;stopCamera();$('cameraStatus').textContent='Camera disconnected. Reconnect it, click Refresh cameras, then Enable camera.';};
    calibrationInfo(await visionRequest('select',{camera:settings.deviceId||track.label,size:[settings.width,settings.height]}));
    $('trackingStatus').textContent=savedCalibration?'Saved calibration restored. Ready to track.':'No saved calibration for this camera and resolution. Capture board views, then Solve calibration.';
    measureCameraFrames();
  }catch(e){stopCamera();$('cameraStatus').textContent=`Cannot open ${width} × ${height} at ${fps} fps: ${e.message || e.name || "capture unavailable"}. Turn off previews in other tabs/apps and retry Enable camera, or select a lower resolution/FPS. Saved calibration is preserved.`;}
  finally{cameraBusy=false;$('camera').disabled=false;$('cameraSelect').disabled=false;}
}
$('camera').onclick=async()=>{if(hasCamera()){await stopCamera();$('cameraStatus').textContent='Camera off. Saved calibration is preserved.';}else startCamera();};
$('cameraSelect').onchange=()=>{localStorage.setItem('gimbal-camera',$('cameraSelect').value);if(hasCamera())startCamera();};
for(const id of ['cameraResolution','cameraRate']){
  const saved=localStorage.getItem(id);if(saved && [...$(id).options].some(o=>o.value===saved))$(id).value=saved;
  $(id).onchange=()=>{localStorage.setItem(id,$(id).value);if(hasCamera())startCamera();};
}
$('refreshCameras').onclick=listCameras;
navigator.mediaDevices.addEventListener('devicechange',listCameras);
listCameras();

$("diagnostics").onclick=()=>action("diagnostics");
