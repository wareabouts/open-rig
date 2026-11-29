export function mountBaseRemote({api,openSettings,onModeChange}){
const $=id=>document.getElementById('base-test-'+id);
let active=false,simSpeed='.2';
const speed=document.getElementById('base-speed');
const section=document.createElement('section');section.id='base-direction-settings';
section.style.cssText='padding:12px;display:grid;gap:10px';
section.innerHTML='<div class="row"><strong>Live base · bench speed</strong><span id="base-test-state">Connecting to bridge…</span><button id="base-test-stop" class="danger" title="Immediately stop and disarm the physical base">Stop / disarm</button></div>\n<p id="base-test-message" role="status">Use the ESP32 chip above to connect USB or paired Wi-Fi. Enable controls here; the physical button always stops movement.</p>\n<section class="box"><div class="row"><strong>1 · Check wheel directions with wheels lifted</strong></div><p>Left/right are viewed from behind, facing forward between the two driven legs. Labels have been swapped from the earlier diagnostic.</p>\n<div class="row"><button data-test="left" title="Hold to turn only the physical left wheel at 100 steps/s">Hold: left forward</button><label>Left forward DIR<select id="base-test-left-dir" title="Flip if the left wheel turns backward"><option value="0">LOW</option><option value="1">HIGH</option></select></label><label><input id="base-test-left-ok" type="checkbox">Left turns forward</label></div>\n<div class="row"><button data-test="right" title="Hold to turn only the physical right wheel at 100 steps/s">Hold: right forward</button><label>Right forward DIR<select id="base-test-right-dir" title="Flip if the right wheel turns backward"><option value="0">LOW</option><option value="1">HIGH</option></select></label><label><input id="base-test-right-ok" type="checkbox">Right turns forward</label></div>\n<div class="row"><button id="base-test-apply" title="Stop, apply directions and require new checks">Apply directions</button><button id="base-test-confirm" title="Stop and save the directions you have physically checked">Confirm both checked</button><span id="base-test-calibration"></span></div></section>\n';
document.getElementById('drawer').append(section);
for(const row of section.querySelectorAll('.row'))row.style.cssText='display:flex;flex-wrap:wrap;gap:8px;align-items:center';
for(const label of section.querySelectorAll('label'))label.style.cssText='display:flex;gap:4px;align-items:center';
const setup=document.createElement('button');setup.textContent='Wheel directions';setup.title='Open physical wheel-direction calibration in Settings';setup.onclick=()=>openSettings('base-direction-settings');document.querySelector('.manual-actions').append(setup);
const enable=document.createElement('button');enable.id='base-enable';enable.hidden=true;enable.textContent='Enable driving';enable.className='primary';enable.title='Enable manual controls without moving the rig. Stop disables them again.';document.getElementById('base-mode-switch').after(enable);
const enableCheck=document.createElement('button');enableCheck.textContent='Enable wheel checks';enableCheck.title='Enable hold-to-move wheel checks without touching the rig';section.prepend(enableCheck);
async function enableDriving(){stopHold();try{await api('/api/base',{kind:'enable',enable_id:board.enable_id});message('Enable requested. Wait for Ready, then hold a direction.');}catch(e){message(e.message);}}
enable.onclick=enableCheck.onclick=enableDriving;
const status=document.createElement('p');status.className='muted';status.style.gridColumn='1 / -1';status.setAttribute('role','status');document.getElementById('manual-overlay').querySelector('.manual-title').after(status);

let board={},age=Infinity,connected=false,hold=null,busy=false,requesting=false,initial=true,keys=new Set();
const message=text=>{if(/failed to fetch|load failed/i.test(text))text='Control bridge unavailable. Reconnect using the ESP32 chip; use the physical Stop if needed.';$('message').textContent=text;document.getElementById('drive-message').textContent=text;};
function ready(){return connected&&age<.5&&board.armed&&board.status_fresh;}
function stopHold(){const h=hold;hold=null;keys.clear();if(h)api('/api/base',{kind:'end',gesture:h.gesture}).catch(e=>message(e.message));}
async function start(mode){
 if(hold||requesting||!ready()){if(!ready()){keys.clear();message('Connect the rig, then click Enable driving.');}return;}
 if(mode==='drive'&&!board.calibrated){keys.clear();message('First test both wheels and save their forward directions.');return;}
 const h={gesture:crypto.randomUUID(),mode,sequence:0,started:false};hold=h;requesting=true;
 try{await api('/api/base',{kind:'start',gesture:h.gesture,mode,arm_id:board.arm_id});if(hold===h){h.started=true;message('');}else await api('/api/base',{kind:'end',gesture:h.gesture});}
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
$('stop').onclick=async()=>{stopHold();try{await api('/api/base',{kind:'stop'});message('Stopped. Click Enable driving when ready.');}catch(e){message(e.message);}};
async function configure(confirmed){stopHold();try{if(confirmed&&(!$('left-ok').checked||!$('right-ok').checked))throw Error('Check each wheel with the hold controls, then tick both confirmations.');await api('/api/base',{kind:'configure',left:$('left-dir').value==='1',right:$('right-dir').value==='1',confirmed});message(confirmed?'Directions saved request sent. Wait for confirmed status, then click Enable driving.':'Directions applied. Click Enable wheel checks to test again.');}catch(e){message(e.message);}}
$('apply').onclick=()=>configure(false);$('confirm').onclick=()=>configure(true);
for(const id of ['left-dir','right-dir'])$(id).onchange=()=>{$('left-ok').checked=$('right-ok').checked=false;message('Apply directions before testing this new selection.');};

let polling=false;
async function poll(){if(polling||document.hidden)return;polling=true;try{
 const s=await api('/api/state');board=s.board||{};age=s.board_age??Infinity;connected=s.usb==='connected'&&board.firmware==='base-remote-v1';
 if(connected)await api('/api/action',{action:'heartbeat'});
 $('state').textContent=!connected?'Connect base firmware':age>.5?'Status stale':board.armed?'ARMED · live':'Disarmed';
 enable.hidden=!active;enable.disabled=!connected||age>=.5||!board.status_fresh||board.armed||!board.calibrated;enable.textContent=board.armed?'Driving enabled':'Enable driving';enableCheck.disabled=!connected||age>=.5||!board.status_fresh||board.armed;
 $('calibration').textContent=board.calibrated?'Directions confirmed':'Directions unconfirmed';
 if(initial&&connected){$('left-dir').value=board.left_forward_high?'1':'0';$('right-dir').value=board.right_forward_high?'1':'0';initial=false;}
 for(const b of section.querySelectorAll('[data-test]'))b.disabled=!ready();
 status.hidden=!active;status.textContent=active?(!connected?'Connect the ESP32 using its status chip.':!board.calibrated?'Directions not saved · open Wheel directions and Confirm both checked.':!board.armed?'Stopped · click Enable driving.':'Ready · hold WASD to drive. Release to stop.'):'';
 if(hold&&(!ready()||(hold.mode!=='drive'&&document.getElementById('drawer').hidden)))stopHold();
 if(!board.armed&&document.getElementById('drive-message').textContent.startsWith('Ready.'))message('Stopped. Click Enable driving when ready.');
 if(board.armed&&document.getElementById('drive-message').textContent.startsWith('Enable requested.'))message('Ready. Hold WASD or a direction button; release to stop.');
 if(board.error&&board.error!=='Hold button 1s to arm')$('message').textContent=board.error;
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
 release(k){keys.delete(k);if(!keys.size)stopHold();},
 stop:stopHold,
 setActive(value){if(value===active)return;stopHold();if(active)api('/api/base',{kind:'stop'}).catch(e=>message(e.message));active=value;
 if(value){simSpeed=speed.value;Object.assign(speed,{min:'25',max:'200',step:'25',value:'25'});}else Object.assign(speed,{min:'.05',max:'1',step:'.05',value:simSpeed});
 document.getElementById('base-speed-value').textContent=speed.value+(value?' steps/s':' m/s');
 document.querySelector('.manual-title span').textContent=value?'Controls · live base':'Controls · simulated';
 document.getElementById('base-sim-tab').setAttribute('aria-pressed',String(!value));
 document.getElementById('base-mode-switch').dataset.mode=value?'live':'simulated';
 document.getElementById('drive-message').textContent='';
 document.getElementById('base-live-tab').setAttribute('aria-pressed',String(value));
 for(const id of ['reference','return-home','capture','aim-pad','aim-speed','live-tab'])document.getElementById(id).disabled=value;
 enable.hidden=!value;status.hidden=!value;document.getElementById('manual-overlay').dataset.live=String(value);document.getElementById('reference-status').hidden=value;refresh();onModeChange();if(value&&!board.calibrated)openSettings('base-direction-settings');
 }
};
}
