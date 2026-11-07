/* Recovery runs separately from BLE and camera readiness. No action resumes motion. */
let launcherToken='', launcherBusy=false, launcherAvailable=false;
function motionBlocker(){
  if(!online)return 'Start the backend using the recovery controls above.';
  if(!state?.connected)return 'Power on the gimbal, close Hohem Joy, then click Connect gimbal.';
  if(pending)return 'A command is pending. Wait for completion or use Stop movement.';
  if(state.phase!=='ready')return `Gimbal is ${state.phase}. Wait for completion or use Stop movement.`;
  return '';
}
function trackingBlocker(){
  if(!online)return 'Start the backend using the recovery controls above.';
  if(cameraBusy||visionBusy||targetBusy)return 'Camera or tracking settings are updating. Wait for completion.';
  if(!hasCamera())return 'Select a camera and click Enable camera.';
  const g=cameraGeometry();
  if(!savedCalibration || ![savedCalibration.camera,...(savedCalibration.camera_aliases||[])].includes(g.camera) || savedCalibration.size[0]!==g.width || savedCalibration.size[1]!==g.height)
    return 'Calibration does not match this camera and resolution. Open Camera calibration: select a matching saved profile, or capture 15 checkerboard views and Solve calibration.';
  return '';
}
function poseBlocker(){return !tracking?'Click Start tracking below the camera view.':!positionCameraReady()?'Put the selected cube in view and wait for a fresh accepted pose.':'';}
function disabledReason(el){
  const id=el.id;
  if(id==='backendStart'||id==='backendRestart')return launcherBusy?'Backend recovery is in progress.':!launcherAvailable?'Double-click Start Motion Lab.command in the project folder to start the local launcher.':'Backend is already running.';
  if(id==='tracking')return trackingBlocker();
  if(id==='exportTrack')return 'Start tracking to collect measurements before exporting.';
  if(id==='reference')return poseBlocker();
  if(id==='timelineStop')return 'No timeline playback is running.';
  if(id==='positionStop')return !online?motionBlocker():'No positioning move is running.';
  if(id==='connect')return !online?motionBlocker():state?.connected?'The gimbal is already connected.': 'A connection or command is pending. Wait for it to finish.';
  if(id==='disconnect')return !online?motionBlocker():pending?'Wait for the pending command, or use Stop movement.':'The gimbal is already disconnected.';
  if(id==='stickPlane')return 'Release the joystick and wait for the current command before changing axes.';
  if(['usbRead','usbApply','usbRestore','usbMode','usbMs'].includes(id))return !online?motionBlocker():usbBusy?'USB settings are updating. Wait for completion.':experimentRunning?'Stop the current test before changing exposure.':!usbCamera()?'Enable the USB camera first.':'Click Read USB settings for the currently selected camera first.';
  if(id==='camera'&&!online)return motionBlocker();
  if(['camera','captureBackend','cameraSelect','cameraResolution','cameraRate'].includes(id))return experimentRunning?'Stop the current test before changing cameras.':'Camera settings are updating. Wait for completion.';
  if(['sample','solve','undoSample','resetSamples','reuseProfile','reuseCamera','usePrintedCube','useFlatMarker','cubeLayoutFile'].includes(id)){
    if(!online)return motionBlocker();
    if(tracking)return 'Click Stop tracking before changing calibration or the tracking target.';
    if(visionBusy||cameraBusy||targetBusy||experimentRunning)return 'Wait for the current camera operation or stop the test.';
    if(id==='solve')return `Capture ${Math.max(0,15-sampleCount)} more checkerboard views to reach 15, then solve.`;
    if(id==='undoSample'||id==='resetSamples')return 'No calibration views to remove. Capture a board view first.';
    if(!hasCamera())return 'Select a camera and click Enable camera.';
    if(id==='reuseProfile')return 'Choose a saved profile for this physical camera and resolution.';
    if(id==='reuseCamera')return 'Use the matching calibration, or capture new views for this camera.';
  }
  if(id.startsWith('test'))return 'Stop the current test before editing its settings.';
  if(['probeAxis','probeSpeed','probeDuration','surveyDuration','speedLevel'].includes(id))return 'Stop the current measured motion before changing test settings.';
  if(['panTarget','panSpeed','panEasing','panCoordinate'].includes(id))return 'Stop positioning before changing the target or trajectory.';
  if(['duplicateKey','timelineFit','timelineLinear','timelineSmooth','timelineLength'].includes(id)||el.closest('#keyframes')){
    if(timelineRunning)return 'Stop timeline playback before editing keyframes.';
    if(el.closest('#keyframes'))return 'The first keyframe starts at 0 seconds. Edit later keyframe times to change timing.';
    if(id==='duplicateKey')return keys.length>=8?'Eight keyframes is the limit. Remove one before adding another.':'Capture a starting pose first.';
    if(id==='timelineFit')return 'Add at least two keyframes.';
    return 'Select a keyframe after the first to edit its incoming curve.';
  }
  if(id==='timelinePlay')return timelineRunning?'Timeline playback is already running.':timelineBlocker();
  if(id==='timelineAlign'&&!keys.length)return 'Capture a starting keyframe first.';
  const motion=motionBlocker();if(motion)return motion;
  if(['positionGo','axisProbe','speedPair','rangeSurvey','experiment','positionMinus','positionPlus'].includes(id))return poseBlocker() || (id==='positionGo'&&$('panTarget').value===''?'Click Read current angle or enter a target pan angle.':'Stop the current motion before starting another.');
  return 'Wait for the current operation to finish or use Stop movement.';
}
let reasonCounter=0;
function updateDisabledHelp(){
  document.querySelectorAll('button,select,input,[aria-disabled]').forEach(el=>{
    const disabled=el.disabled || el.getAttribute('aria-disabled')==='true';
    const reason=disabled?disabledReason(el):'';
    if(el.dataset.recoveryReason===reason)return;
    el.dataset.recoveryReason=reason;
    let hint=el._disabledHint;
    if(!hint&&reason){hint=document.createElement('small');hint.className='disabled-help';hint.id='disabled-help-'+(++reasonCounter);el.insertAdjacentElement('afterend',hint);el._disabledHint=hint;el.setAttribute('aria-describedby',[(el.getAttribute('aria-describedby')||''),hint.id].filter(Boolean).join(' '));}
    if(hint){hint.textContent=reason;hint.hidden=!reason||el.hidden;}
    if(reason)el.title=reason;else if(hint)el.removeAttribute('title');
  });
  $('backendStatus').textContent=online?'Backend running':'Backend unavailable';
  $('backendHelp').textContent=online?'Local service is responding. Bluetooth and camera readiness are separate.':'Motion and tracking are unavailable. Start the backend below; this page will reconnect automatically. Your saved work is retained.';
  $('backendStart').disabled=launcherBusy||!launcherAvailable||online;
  $('backendRestart').disabled=launcherBusy||!launcherAvailable;
}
async function launcherPoll(){
  try{const r=await fetch('http://127.0.0.1:8766/status',{signal:AbortSignal.timeout(1500)});if(!r.ok)throw Error();const s=await r.json();launcherToken=s.token;launcherAvailable=true;}
  catch{launcherAvailable=false;}
  if(!launcherBusy)$('launcherHelp').textContent=launcherAvailable?'Local launcher ready. Restart stops motion and camera capture; reconnect devices afterward.':'Local launcher unavailable. Double-click Start Motion Lab.command in the Open Gimbal folder, then retry here.';
  updateDisabledHelp();setTimeout(launcherPoll,3000);
}
async function recoverBackend(action){
  launcherBusy=true;updateDisabledHelp();$('launcherHelp').textContent=action==='restart'?'Stopping devices and restarting the backend…':'Starting the backend…';
  try{const r=await fetch('http://127.0.0.1:8766/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Launcher-Token':launcherToken},body:'{}',signal:AbortSignal.timeout(45000)});const s=await r.json();if(!r.ok)throw Error(s.error);$('launcherHelp').textContent='Backend ready. Connect the gimbal and enable the camera when needed.';}
  catch(e){$('launcherHelp').textContent='Recovery failed: '+e.message+' Double-click Start Motion Lab.command to retry locally.';}
  finally{launcherBusy=false;updateDisabledHelp();}
}
$('backendStart').onclick=()=>recoverBackend('start');$('backendRestart').onclick=()=>recoverBackend('restart');
setInterval(updateDisabledHelp,300);launcherPoll();
