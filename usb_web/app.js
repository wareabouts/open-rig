'use strict';
const el = id => document.getElementById(id);
let token = '', snapshot = null, requestError = '', dismissed = '', busy = false, moveUntil = 0;
let bridgeReachable = false, portsSignature = '', heartbeatPending = false;

async function request(path, payload) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
  try {
    const response = await fetch(path, {signal: controller.signal, ...(payload === undefined ? {} : {
      method: 'POST', headers: {'Content-Type':'application/json','X-Session-Token':token}, body: JSON.stringify(payload)
    })});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Request failed. Retry the affected connection.');
    return result;
  } catch(error) {
    if (error.name === 'AbortError' || error instanceof TypeError) throw new Error('The local USB bridge is not responding. Restart Start USB Control.command, then reload this page.');
    throw error;
  } finally { clearTimeout(timer); }
}

function updatePorts(ports) {
  const signature = JSON.stringify(ports);
  if (signature === portsSignature) return;
  portsSignature = signature;
  const selected = el('port').value;
  el('port').replaceChildren();
  if (!ports.length) el('port').add(new Option('No USB device found', ''));
  for (const port of ports) el('port').add(new Option(`${port.label} · ${port.path.split('/').pop()}`, port.path));
  if (ports.some(p=>p.path === selected)) el('port').value = selected;
}
function dot(id, on, pending = false) { el(id).className = 'dot' + (on ? ' on' : pending ? ' busy' : ''); }
function render() {
  const s = snapshot || {usb:'disconnected', board:{}, events:[], ports:[]};
  const b = {...s.board};
  if(b.firmware==='base-remote-v1'){b.status_fresh=b.gimbal_status_fresh;b.moving=b.gimbal_moving;b.stopping=b.gimbal_stopping;b.error=b.gimbal_error;}
  const usb = bridgeReachable && s.usb === 'connected';
  const usbBusy = s.usb === 'connecting';
  const live = usb && s.board_age !== null && s.board_age < 1.5;
  const connected = live && b.gimbal === 'connected';
  const connecting = ['scanning','connecting','disconnecting'].includes(b.gimbal);
  const moving = !!b.moving, stopping = !!b.stopping;
  const ready = connected && b.status_fresh;
  const canMove = ready && !moving && !stopping && Date.now() > moveUntil && !busy;
  const usbError = s.usb === 'error' || !bridgeReachable;
  const gimbalError = b.gimbal === 'error' || connected && !b.status_fresh;
  updatePorts(s.ports);
  el('usb-summary').textContent = usb ? 'Connected over '+(s.transport==='wifi'?'Wi-Fi':'USB') : usbBusy ? 'Checking firmware…' : 'Not connected';
  el('gimbal-summary').textContent = connected ? (b.status_fresh ? 'Connected · status verified' : 'Connected · status stale') :
    b.gimbal === 'scanning' ? 'Scanning nearby…' : b.gimbal === 'connecting' ? 'Checking status…' : b.gimbal === 'disconnecting' ? 'Disconnecting…' : 'Not connected';
  dot('usb-dot',usb,usbBusy); dot('gimbal-dot',ready,connecting);
  el('esp-node').classList.toggle('fault',usbError);
  el('gimbal-node').classList.toggle('fault',!!gimbalError);
  el('connect-usb').hidden = usb || usbBusy;
  el('connect-usb').disabled = busy || !el('port').value || !bridgeReachable;
  el('disconnect-usb').hidden = !usb && !usbBusy;
  el('port').disabled = usb || usbBusy;
  el('connect-gimbal').hidden = connected || connecting;
  el('connect-gimbal').disabled = !usb || busy || !live;
  el('disconnect-gimbal').hidden = !connected && !connecting;
  el('disconnect-gimbal').textContent = connecting && b.gimbal !== 'disconnecting' ? 'Cancel connection' : 'Disconnect gimbal';
  el('disconnect-gimbal').disabled = busy || b.gimbal === 'disconnecting';
  el('usb-help').textContent = usb ? (s.transport==='wifi'?'Authenticated Wi-Fi is ready.':'USB is ready.')+' The ESP32 handles Bluetooth.' : usbBusy ? 'Waiting for the ESP32 firmware handshake…' :
    s.ports.length ? 'Choose the ESP32 port, then connect.' : 'Plug in the ESP32 with a data-capable USB cable, then refresh ports.';
  el('gimbal-help').textContent = ready ? 'Status verified. Bluetooth stays connected between moves.' : connecting ? 'Scanning can take about 10 seconds. You can cancel here.' :
    connected ? 'Waiting for a fresh status reply. Motion is paused.' : usb ? 'Connect to your known gimbal. Nearby devices are ignored.' : 'Connect the ESP32 first.';
  el('joystick').setAttribute('aria-disabled', String(!(ready && b.protocol === 3 && !stopping && !busy && (!moving || !!hold))));
  if (hold && (!ready || stopping)) endHold();
  for(const id of ['speed','acceleration','deceleration'])el(id).disabled=!!hold || moving || stopping;
  el('stop').disabled = !usb;
  el('motion-state').textContent = stopping ? (b.releasing ? 'EASING OUT' : 'STOPPING') : moving ? 'MOVING' : ready ? 'READY' : connected ? 'STATUS STALE' : 'OFFLINE';
  el('motion-state').classList.toggle('ready',ready);

  el('control-help').textContent = stopping ? (b.releasing ? 'Easing to a stop. Press Stop to stop immediately.' : 'Sending stop requests. Wait before starting another move.') : moving ? 'Hold to move. Release to ease out; Space or Stop stops immediately.' :
    ready ? 'Hold and drag to pan and tilt. Distance from center controls speed.' : usb && connected ? 'Status is stale. Wait for a reply or reconnect the gimbal.' : 'Connect your ESP32 and gimbal to enable motion.';
  el('status-age').textContent = connected && b.status_count ? `Status ${Math.max(0, b.status_age_ms / 1000).toFixed(1)}s ago` : 'No live gimbal status';
  el('status-count').textContent = b.status_count || 0;
  el('mode').textContent = b.status_count ? b.mode_code : '—';
  el('journal').textContent = s.journal || '—';
  const eventSignature = JSON.stringify(s.events);
  if (el('events').dataset.signature !== eventSignature) {
    el('events').dataset.signature = eventSignature;
    el('events').replaceChildren();
    for (const event of s.events.slice(0,12)) {
      const li = document.createElement('li'), time = document.createElement('time'), text = document.createElement('span');
      time.textContent = event.time; text.textContent = event.message;
      li.append(time,text); el('events').append(li);
    }
    if (!s.events.length) { const li=document.createElement('li'); li.className='empty-event'; li.textContent='Connection and motion updates will appear here.'; el('events').append(li); }
  }
  const error = requestError || s.error || b.error || (connected && !b.status_fresh ? 'Gimbal status is stale. Motion is disabled until a new reply arrives. If it does not recover, disconnect and reconnect the gimbal.' : '');
  el('alert').hidden = !error || error === dismissed;
  el('alert-text').textContent = error;
}
async function refresh() {
  try { snapshot = await request('/api/state'); bridgeReachable = true; }
  catch(error) { bridgeReachable = false; requestError = error.message; }
  render();
}
async function perform(path,payload) {
  if (busy) return;
  busy=true; requestError=''; dismissed=''; render();
  try { await request(path,payload); }
  catch(error) { requestError=error.message; }
  finally { busy=false; await refresh(); }
}
async function stop() {
  // Stop bypasses the ordinary action lock, including a pending move request.
  endHold();
  moveUntil=Date.now()+1000;
  try { await request('/api/action',{action:'stop'}); }
  catch(error) { requestError=error.message; }
  render();
}
el('connect-usb').onclick=()=>perform('/api/connect_usb',{port:el('port').value});
el('disconnect-usb').onclick=()=>perform('/api/disconnect_usb',{});
el('connect-gimbal').onclick=()=>perform('/api/action',{action:'connect_gimbal'});
el('disconnect-gimbal').onclick=()=>perform('/api/action',{action:'disconnect_gimbal'});
el('refresh').onclick=refresh;
el('port').onchange=render;
el('dismiss').onclick=()=>{dismissed=el('alert-text').textContent;el('alert').hidden=true;};
el('stop').onclick=stop;
document.addEventListener('keydown',event=>{
  if (event.code==='Space' && !['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)) {
    event.preventDefault(); if(snapshot?.usb==='connected') stop();
  }
});
function backgroundStop() {
  endHold();
  if (snapshot?.usb === 'connected' && token) fetch('/api/action',{method:'POST',keepalive:true,
    headers:{'Content-Type':'application/json','X-Session-Token':token},body:JSON.stringify({action:'stop'})}).catch(()=>{});
}
document.addEventListener('visibilitychange',()=>{if(document.hidden) backgroundStop();});
window.addEventListener('pagehide',backgroundStop);
window.addEventListener('blur',backgroundStop);
let hold = null;
const joy = el('joystick');
let vector = {x:0,y:0};
function drawJoystick() {
  const radius=joy.clientWidth/2-28;
  el('joy-thumb').style.transform=`translate(${vector.x*radius}px,${vector.y*radius}px)`;
  const limit=hold ? hold.limit : Number(el('speed').value);
  el('speed-value').textContent=`${limit} / ${el('speed').max}`;
  el('speed-note').hidden=limit<=400;
  el('pan-value').textContent=Math.trunc(vector.x*limit);
  el('tilt-value').textContent=Math.trunc(-vector.y*limit);
}
function point(event) {
  const box=joy.getBoundingClientRect(), radius=box.width/2-28;
  let x=(event.clientX-box.left-box.width/2)/radius, y=(event.clientY-box.top-box.height/2)/radius;
  const length=Math.hypot(x,y);
  if(length>1){x/=length;y/=length;}
  if(length<.08){x=0;y=0;}
  vector={x,y};drawJoystick();
}
async function startHold() {
  const current={gesture:crypto.randomUUID(),sequence:0,ready:false,pending:false,limit:Number(el('speed').value)};
  hold=current;joy.classList.add('holding');requestError='';dismissed='';
  try {
    await request('/api/joystick',{kind:'start',gesture:current.gesture,acceleration_ms:Math.round(Number(el('acceleration').value)*1000),deceleration_ms:Math.round(Number(el('deceleration').value)*1000),max_speed:current.limit});
    if(hold!==current)return;
    current.ready=true;sendJoystick();
  } catch(error) {
    if(hold===current){requestError=error.message;endHold();render();}
  }
}
function endHold(smooth=false) {
  const old=hold;hold=null;vector={x:0,y:0};joy.classList.remove('holding');drawJoystick();
  if(!old)return;
  fetch('/api/joystick',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-Session-Token':token},
    body:JSON.stringify({kind:'end',gesture:old.gesture,smooth})}).catch(()=>{});
}
async function sendJoystick() {
  const current=hold;
  if(!current || !current.ready || current.pending)return;
  current.pending=true;
  const limit=hold ? hold.limit : Number(el('speed').value);
  try {
    await request('/api/joystick',{kind:'update',gesture:current.gesture,sequence:++current.sequence,
      pan:Math.trunc(vector.x*limit),tilt:Math.trunc(-vector.y*limit)});
  } catch(error) {
    if(hold===current){requestError=error.message;endHold();render();}
  } finally {current.pending=false;}
}
joy.addEventListener('pointerdown',event=>{
  if(event.button!==0 || hold || joy.getAttribute('aria-disabled')==='true')return;
  event.preventDefault();joy.focus();joy.setPointerCapture(event.pointerId);point(event);startHold();
});
joy.addEventListener('pointermove',event=>{if(hold && joy.hasPointerCapture(event.pointerId))point(event);});
joy.addEventListener('pointerup',()=>endHold(true));
for(const name of ['pointercancel','lostpointercapture'])joy.addEventListener(name,()=>endHold());
const heldKeys=new Set();
function keyVector(){let x=Number(heldKeys.has('ArrowRight'))-Number(heldKeys.has('ArrowLeft'));let y=Number(heldKeys.has('ArrowDown'))-Number(heldKeys.has('ArrowUp'));const n=Math.max(1,Math.hypot(x,y));vector={x:x/n,y:y/n};drawJoystick();}
joy.addEventListener('keydown',event=>{
  if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key))return;
  event.preventDefault();if(event.repeat)return;
  if(!hold && joy.getAttribute('aria-disabled')==='true')return;
  heldKeys.add(event.key);keyVector();if(!hold)startHold();
});
joy.addEventListener('keyup',event=>{heldKeys.delete(event.key);if(!heldKeys.size)endHold(true);else keyVector();});
joy.addEventListener('blur',()=>{heldKeys.clear();endHold();});
el('speed').addEventListener('input',drawJoystick);
for(const id of ['acceleration','deceleration'])el(id).addEventListener('input',()=>{el(id+'-value').textContent=Number(el(id).value).toFixed(1)+' s';});
setInterval(sendJoystick,100);
drawJoystick();
async function poll() { await refresh(); setTimeout(poll,300); }
setInterval(async()=>{
  if(!token || document.hidden || snapshot?.usb!=='connected' || heartbeatPending) return;
  heartbeatPending=true;
  try { await request('/api/action',{action:'heartbeat'}); } catch(error) { requestError=error.message; render(); }
  finally { heartbeatPending=false; }
},250);
(async()=>{
  try { token=(await request('/api/session')).token; }
  catch(error) { requestError=error.message; }
  poll();
})();

import('./preferences.mjs').then(({applyPreferences})=>applyPreferences());
