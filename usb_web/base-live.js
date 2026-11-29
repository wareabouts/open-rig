export function mountBaseRemote({api,openSettings,onModeChange}){
const $=id=>document.getElementById('base-test-'+id);
let active=false,simSpeed='.2';
const speed=document.getElementById('base-speed');
const section=document.createElement('section');section.id='base-direction-settings';
section.style.cssText='padding:12px;display:grid;gap:10px';
section.innerHTML='<div class="row"><strong>Live base</strong><span id="base-test-state">Connecting to bridge…</span><button id="base-test-stop" class="danger" title="Stop the current move; release controls before starting another">Stop</button></div>\n<p id="base-test-message" role="status">Use the ESP32 chip above to connect USB or paired Wi-Fi. Connecting makes the controls ready. Hold a direction to move; release or press Stop to stop.</p>\n<section class="box"><div class="row"><strong>1 · Check wheel directions with wheels lifted</strong></div><p>Left/right are viewed from behind, facing forward between the two driven legs. Labels have been swapped from the earlier diagnostic.</p>\n<div class="row"><button data-test="left" title="Hold to turn only the physical left wheel at 100 steps/s">Hold: left forward</button><label>Left forward DIR<select id="base-test-left-dir" title="Flip if the left wheel turns backward"><option value="0">LOW</option><option value="1">HIGH</option></select></label><label><input id="base-test-left-ok" type="checkbox">Left turns forward</label></div>\n<div class="row"><button data-test="right" title="Hold to turn only the physical right wheel at 100 steps/s">Hold: right forward</button><label>Right forward DIR<select id="base-test-right-dir" title="Flip if the right wheel turns backward"><option value="0">LOW</option><option value="1">HIGH</option></select></label><label><input id="base-test-right-ok" type="checkbox">Right turns forward</label></div>\n<div class="row"><button id="base-test-apply" title="Stop, apply directions and require new checks">Apply directions</button><button id="base-test-confirm" title="Stop and save the directions you have physically checked">Confirm both checked</button><span id="base-test-calibration"></span></div></section>\n';
document.getElementById('drawer').append(section);
const diagnostics=document.createElement('details');diagnostics.innerHTML='<summary>Connection diagnostics</summary><pre id="base-diagnostics" style="white-space:pre-wrap"></pre>';section.append(diagnostics);
for(const row of section.querySelectorAll('.row'))row.style.cssText='display:flex;flex-wrap:wrap;gap:8px;align-items:center';
for(const label of section.querySelectorAll('label'))label.style.cssText='display:flex;gap:4px;align-items:center';
const setup=document.createElement('button');setup.textContent='Wheel directions';setup.title='Open physical wheel-direction calibration in Settings';setup.onclick=()=>openSettings('base-direction-settings');document.querySelector('.manual-actions').append(setup);
const status=document.createElement('p');status.id='base-live-status';status.className='muted';status.style.gridColumn='1 / -1';status.setAttribute('role','status');document.getElementById('manual-overlay').querySelector('.manual-title').after(status);

const smoothing=document.createElement('div');smoothing.id='base-smoothing';smoothing.hidden=true;
smoothing.innerHTML='<label for="base-start-ramp">Start ramp <output id="base-start-ramp-value"></output></label><input id="base-start-ramp" type="range" min="0" max="2000" step="50" value="1000"><label for="base-release-ramp">Release ramp <output id="base-release-ramp-value"></output></label><input id="base-release-ramp" type="range" min="0" max="2000" step="50" value="300"><p class="muted" id="base-ramp-help">Ramp changes apply on the next press. Stop is immediate.</p><p class="muted" id="base-rate-readout" aria-live="off"></p>';
speed.after(smoothing);
for(const id of ['base-start-ramp','base-release-ramp']){
 const input=document.getElementById(id);input.title=id==='base-start-ramp'?'Time from zero to selected speed':'Time from release to stopped; Stop bypasses this ramp';
 try{const saved=localStorage.getItem(id);if(saved!==null&&Number.isInteger(Number(saved))&&Number(saved)>=0&&Number(saved)<=2000)input.value=saved;}catch{}
 const refresh=()=>{document.getElementById(id+'-value').textContent=Number(input.value)===0?'Immediate':(Number(input.value)/1000).toFixed(2)+' s';};
 refresh();input.oninput=()=>{refresh();try{localStorage.setItem(id,input.value);}catch{}};
}

let board={},age=Infinity,connected=false,hold=null,busy=false,requesting=false,initial=true,releaseOutstanding=false,keys=new Set();
const message=text=>{if(/failed to fetch|load failed/i.test(text))text='Control bridge unavailable. Reconnect using the ESP32 chip; use the physical Stop if needed.';$('message').textContent=text;document.getElementById('drive-message').textContent=text;};
function rateLimit(){const n=Number(board.max_step_rate);return Number.isInteger(n)&&n>0?Math.min(n,10000):200;}
function ready(){return connected&&age<.5&&board.armed&&board.status_fresh;}
function stopHold(smooth=false){const h=hold;hold=null;keys.clear();if(h)api('/api/base',{kind:'end',gesture:h.gesture,smooth:smooth===true}).catch(e=>message(e.message));else if(smooth!==true&&releaseOutstanding)api('/api/base',{kind:'stop'}).catch(e=>message(e.message));releaseOutstanding=smooth===true&&!!h;}
async function start(mode){
 if(hold||requesting||!ready()){if(!ready()){keys.clear();message(board.error||'Waiting for the rig. Connect using the ESP32 chip.');}return;}
 if(mode==='drive'&&!board.calibrated){keys.clear();message('First test both wheels and save their forward directions.');return;}
 releaseOutstanding=false;const h={gesture:crypto.randomUUID(),mode,sequence:0,started:false};hold=h;requesting=true;
 try{await api('/api/base',{kind:'start',gesture:h.gesture,mode,arm_id:board.arm_id,...(mode==='drive'&&board.rc_smoothing?{start_ms:Number(document.getElementById('base-start-ramp').value),release_ms:Number(document.getElementById('base-release-ramp').value),speed:Number(speed.value)}:{})});if(hold===h){h.started=true;message('');send();}else await api('/api/base',{kind:'end',gesture:h.gesture});}
 catch(e){if(hold===h)stopHold();message(e.message);}finally{requesting=false;}
}
async function send(){
 const h=hold;if(!h?.started||busy)return;
 if(!ready()){stopHold();return;}
 let left=0,right=0;
 if(h.mode==='left')left=100;else if(h.mode==='right')right=100;
 else{const wheelRate=Number(speed.value),forward=Number(keys.has('w'))-Number(keys.has('s')),turn=Number(keys.has('d'))-Number(keys.has('a'));left=forward+turn;right=forward-turn;const scale=Math.max(1,Math.abs(left),Math.abs(right));left=Math.round(left/scale*wheelRate);right=Math.round(right/scale*wheelRate);}
 busy=true;try{await api('/api/base',{kind:'update',gesture:h.gesture,sequence:++h.sequence,left,right});}catch(e){stopHold();message(e.message);}finally{busy=false;}
}
setInterval(send,75);
for(const b of section.querySelectorAll('[data-test]')){
 b.addEventListener('pointerdown',e=>{if(e.button!==0)return;e.preventDefault();b.setPointerCapture(e.pointerId);start(b.dataset.test);});
 for(const ev of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(ev,stopHold);
}
for(const event of ['blur','pagehide'])window.addEventListener(event,stopHold);
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopHold();});
$('stop').onclick=async()=>{stopHold();try{await api('/api/base',{kind:'stop'});message('Stopped. Release controls, then press a direction to move again.');}catch(e){message(e.message);}};
async function configure(confirmed){stopHold();try{if(confirmed&&(!$('left-ok').checked||!$('right-ok').checked))throw Error('Check each wheel with the hold controls, then tick both confirmations.');await api('/api/base',{kind:'configure',left:$('left-dir').value==='1',right:$('right-dir').value==='1',confirmed});message(confirmed?'Saving directions. Controls will be ready when the rig confirms.':'Directions applied. Hold a wheel check to test again.');}catch(e){message(e.message);}}
$('apply').onclick=()=>configure(false);$('confirm').onclick=()=>configure(true);
for(const id of ['left-dir','right-dir'])$(id).onchange=()=>{$('left-ok').checked=$('right-ok').checked=false;message('Apply directions before testing this new selection.');};

let polling=false,lastFault='';
async function poll(){if(polling||document.hidden)return;polling=true;try{
 const s=await api('/api/state');const previousArm=board.arm_id;board=s.board||{};if(hold&&previousArm!==board.arm_id)stopHold();age=s.board_age??Infinity;connected=s.usb==='connected'&&board.firmware==='base-remote-v1';
 if(connected)await api('/api/action',{action:'heartbeat'});
 smoothing.hidden=!active;for(const id of ['base-start-ramp','base-release-ramp'])document.getElementById(id).disabled=!board.rc_smoothing;
 document.getElementById('base-ramp-help').textContent=board.rc_smoothing?'Ramp changes apply on the next press. Stop is immediate.':connected?'Connect USB to install firmware with adjustable ramps.':'Connect the rig to adjust ramps.';
 document.getElementById('base-rate-readout').textContent=connected?`Pulse rate L ${board.left_rate??0} / R ${board.right_rate??0} steps/s${board.releasing?' · slowing to stop':''}`:'';
 if(active){speed.max=String(rateLimit());speed.title='Live speed range: 25–'+rateLimit()+' steps/s';if(Number(speed.value)>rateLimit()){stopHold();speed.value=String(rateLimit());document.getElementById('base-speed-value').textContent=speed.value+' steps/s';}}
 $('state').textContent=!connected?'Connect base firmware':age>.5?'Status stale':board.armed?'Ready':'Stopped';
 $('calibration').textContent=board.calibrated?'Directions confirmed':'Directions unconfirmed';
 if(initial&&connected){$('left-dir').value=board.left_forward_high?'1':'0';$('right-dir').value=board.right_forward_high?'1':'0';initial=false;}
 for(const b of section.querySelectorAll('[data-test]'))b.disabled=!ready();
 status.hidden=!active;status.textContent=active?(!connected?(s.error||'Connect the ESP32 using its status chip.'):age>=.5?'Feedback delayed · release controls; reconnect using the ESP32 chip if it persists.':!board.calibrated?'Directions not saved · open Wheel directions and Confirm both checked.':!board.connect_enables_drive?'Firmware update needed · connect USB.':!board.armed?(board.error||'Waiting for healthy rig feedback. Release the stop button.'):board.encoder_sample_ok===false?'Encoder read interrupted · retrying for up to 0.5 s. Brief gaps keep driving active.':board.oled_ok===false?'Display update failed · driving remains available; stop and power off before checking its cable.':'Ready · hold WASD to drive. Release to stop.'):'';
 if(hold&&(!ready()||(hold.mode!=='drive'&&document.getElementById('drawer').hidden)))stopHold();

 if(board.error&&!board.armed)message(board.error);
 else if(board.armed&&document.getElementById('drive-message').textContent===lastFault)message('');
 lastFault=!board.armed?board.error||'':'';
 if(board.local_log_ok===false&&board.armed)message('Onboard logging unavailable. Laptop journal is recording; reconnect USB after stopping to repair logging.');
 else if(board.local_log_ok&&document.getElementById('drive-message').textContent.startsWith('Onboard logging unavailable.'))message('');
 document.getElementById('base-diagnostics').textContent=[`Onboard log: ${board.local_log_ok?'recording events; recent samples saved on stop':'unavailable'} · errors ${board.local_log_errors??0}`,`Firmware: ${board.build||'unknown'} · ${s.transport||'disconnected'}`,`Status age: ${Number.isFinite(age)?Math.round(age*1000)+' ms':'unavailable'}`,`Encoders: ${board.encoder_sample_ok===false?'retrying a missed read':board.status_fresh?'healthy':'not ready'} · OLED: ${board.oled_ok?'healthy':'not ready'}`,`Encoder read errors: ${JSON.stringify(board.encoder_errors||[])} · last valid age: ${JSON.stringify(board.encoder_age_ms||[])} ms`,`Last encoder issue: ${(board.encoder_last_error||[]).map(x=>['none','I²C read failed','magnet status invalid'][x]||'unknown').join(' / ')}`,`Position recording: ${board.position_continuous===false?'uncertain across a missed reading; re-establish reference before playback':'no recorded read gaps'}`,`I²C operation: ${['idle','left encoder','right encoder','display'][board.io_phase]||'unknown'} · age ${board.io_phase_age_ms??0} ms`,`Physical stop: ${board.stop_button_pressed?'pressed':'released'}`,`Last stop: ${board.last_stop||'none'} · count ${board.stop_count??0}`,`Inactive serial bytes ignored: ${board.serial_ignored_bytes??0}`,`Invalid serial lines: ${board.serial_invalid_lines??0} · rejected commands: ${board.rejected_commands??0}`,`Maximum loop gap: ${board.max_loop_us??0} µs · command gap: ${board.max_update_gap_ms??0} ms`,`Network drops: ${board.network_drops??0} · last: ${board.last_network_drop||'none'}`,`Journal: ${s.journal||'unavailable'}`].join('\n');
 }catch(e){connected=false;stopHold();message(e.message);}finally{polling=false;}}
setInterval(poll,250);poll();

function refresh(){
 if(!active)return;
 for(const id of ['reference','return-home','capture','aim-pad','aim-speed','live-tab'])document.getElementById(id).disabled=active;
 document.getElementById('reference-status').hidden=active;
 document.getElementById('manual-overlay').dataset.live=String(active);
 if(active)status.textContent='Route preview is simulated; physical position is not calibrated.';
}
return {
 refresh,
 get active(){return active;},
 press(k){if(!active)return;keys.add(k);if(!hold)start('drive');},
 release(k,smooth=true){const held=keys.delete(k);if(held&&!keys.size)stopHold(smooth);},
 stop:stopHold,
 setActive(value){if(value===active)return;stopHold();if(active)api('/api/base',{kind:'stop'}).catch(e=>message(e.message));active=value;
 if(value){simSpeed=speed.value;Object.assign(speed,{min:'25',max:String(rateLimit()),step:'25',value:'200'});}else Object.assign(speed,{min:'.05',max:'1',step:'.05',value:simSpeed});
 document.getElementById('base-speed-value').textContent=speed.value+(value?' steps/s':' m/s');
 document.querySelector('.manual-title span').textContent=value?'Controls · live base':'Controls · simulated';
 document.getElementById('base-sim-tab').setAttribute('aria-pressed',String(!value));
 document.getElementById('base-mode-switch').dataset.mode=value?'live':'simulated';
 document.getElementById('drive-message').textContent='';
 document.getElementById('base-live-tab').setAttribute('aria-pressed',String(value));
 for(const id of ['reference','return-home','capture','aim-pad','aim-speed','live-tab'])document.getElementById(id).disabled=value;
 smoothing.hidden=!value;status.hidden=!value;document.getElementById('manual-overlay').dataset.live=String(value);document.getElementById('reference-status').hidden=value;refresh();onModeChange();if(value&&connected&&!board.calibrated)openSettings('base-direction-settings');
 }
};
}
