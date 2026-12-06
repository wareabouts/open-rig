import {CloudHistory} from './cloud-history.mjs';
import {db,operator} from './cloud-auth.mjs';
import {CloudLink} from './cloud-link.mjs';
import {mountCloud} from './cloud-panel.mjs';
import {wifiLink} from './wifi-link.mjs';
import {wifiFields,wifiForm} from './connections.js';
import {SerialRig,isolated} from './serial.mjs';
import {Commands} from './commands.mjs';
import {update} from './flash.mjs';
import release from './release.mjs';

const $=id=>document.getElementById(id);
let rig,commands,wireless,cloud,cloudPanel,busy=false;
const recoveryKey='openrig-update-pending';
function pending(){try{return localStorage.getItem(recoveryKey);}catch{return null;}}
function live(){
  return !busy && document.hasFocus() && !document.hidden && !$('usb-panel').open &&
    document.body.dataset.workspace==='remote' && $('base-live-tab').getAttribute('aria-pressed')==='true' &&
    $('rc-source').value!=='preview';
}
export function recordHeadEdge(source,direction,edge,gate,edgeAt){
 const history=cloud?.history,attempt=history?.current;
 if(!attempt||(!cloud.active&&Date.now()-(cloud.endedAt||0)>8000))return;
 // Enqueue after the input handler. History serialization never precedes the
 // actual keyup/pointerup stop, and edgeAt retains the original event time.
 queueMicrotask(()=>{if(history.current===attempt)try{history.headEdge(cloud,source,direction,edge,gate,edgeAt);}catch{}});
}
export function cloudHeadStatus(){
 if(!cloud?.active)return null;
 return {board:cloud.board,age:cloud.age(),session:cloud.frame.session,
  owned:live()&&cloud.confirmed&&!cloud.idleWriteFailures&&!cloud.frame.closing&&cloud.board?.cloud_owner===true&&cloud.board.cloud_session===cloud.frame.session};
}
export function status(){return cloud?.active?cloud.status():wireless?.active?wireless.status():state()}
export function state(){
  if(busy)return {usb:'connecting',board:{},board_age:null};
  if(!rig?.board||rig.failure)return {usb:rig?.failure?'error':'disconnected',board:{},board_age:null,error:rig?.failure};
  return {usb:'connected',transport:'usb',board:rig.board,board_age:(performance.now()-rig.at)/1000};
}
export function command(path,b){
  if(cloud?.active)return cloud.request(path,b);
  if(wireless?.active)return wireless.request(path,b);
  if(busy||!commands)throw Error('USB unavailable. Select OpenRig and connect with a USB data cable.');
  return commands.request(path,b);
}
export function mountConnections(){
  const dialog=document.createElement('dialog');
  dialog.id='usb-panel';dialog.setAttribute('aria-labelledby','usb-title');
  dialog.innerHTML=`
    <header><h2 id="usb-title">OpenRig USB</h2><button id="usb-close">Close</button></header>

    <section id="wifi-link"><h3>Local Wi-Fi</h3><p>Drive on the same network using the Mac bridge. <a href="/#bridge" target="_blank" rel="noopener">Mac bridge setup and download ↗</a></p><button id="wifi-pick">Connect Wi-Fi</button>
    <button id="wifi-end" hidden>Disconnect Wi-Fi</button>
    <p id="wifi-state" role="status">For driving, unplug USB before switching on the rig. Use the same network as the paired Mac.</p></section>
    <section id="cloud-controls"></section>
    <p><strong>MAKE SURE RIG IS OFF AND/OR BATTERY IS REMOVED</strong><br>Switch off any bench supply. Close other controllers, then connect a USB data cable.</p>
    <p id="usb-device"></p>
    <button id="usb-pick" class="primary">Connect USB</button>
    <button id="usb-disconnect">Disconnect</button>
    <p>Unplug USB before switching on rig power. For battery-powered driving, choose Connect Wi-Fi for the local Mac bridge or Connect cloud for internet control.</p>
    <section id="firmware-tools"><hr>
    <h3>Firmware update</h3>
    <p id="usb-release"></p>
    <p>For an existing OpenRig with the classic ESP32 and matching wiring. Settings and logs stay on the board. Keep this tab open and USB attached until verification finishes.</p>
    <label><input type="checkbox" id="usb-isolated">I’ve checked that USB is the only power source.</label>
    <p id="usb-reason"></p>
    <button id="usb-install">Install firmware</button>
    <button id="usb-retry" hidden>Recover interrupted update</button>
    <progress id="usb-progress" hidden max="100" aria-label="Firmware installation"></progress>
    </section><p id="usb-result" role="status"></p>`;
  document.body.append(dialog);
  const pick=$('usb-pick'),disconnect=$('usb-disconnect'),install=$('usb-install'),retry=$('usb-retry'),
    check=$('usb-isolated'),result=$('usb-result'),bar=$('usb-progress'),close=$('usb-close');
  const supported=!!navigator.serial;
  wireless=wifiLink({live,host:$('wifi-link'),changed:text=>{$('wifi-state').textContent=text}});
  cloud=new CloudLink(live,text=>cloudPanel.notice(text));
  const labels=new Map([['OpenRig · Cloud','cloud'],['OpenRig · connecting','connecting'],['OpenRig · feedback delayed','feedback_delayed'],['OpenRig · disconnected','disconnected'],['Connect base firmware','disconnected'],['Status stale','feedback_delayed'],['Ready','ready'],['Stopped','stopped']]);
  const shown=()=>{
   const source=$('rc-source')?.value,pan=document.querySelector('[data-gimbal="left"]'),test=$('rc-gimbal-test-left');
   return {chip:labels.get($('esp-status')?.firstElementChild?.textContent)||'other',drive:labels.get($('base-test-state')?.textContent)||'other',
    source:['keyboard','controller','preview'].includes(source)?source:'unknown',panEnabled:pan?!pan.disabled:null,panTestEnabled:test?!test.disabled:null};
  };
  const history=new CloudHistory(localStorage,db,()=>({...shown(),hidden:document.hidden,focus:document.hasFocus(),dialog:dialog.open,live:live(),online:navigator.onLine}));
  cloud.history=history;
  window.addEventListener('openrig-bench-input',e=>{
    const {edge,side}=e.detail||{};
    if(history.current&&['down','up','cancel'].includes(edge)&&['left','right'].includes(side))cloud.trace('bench_'+edge,side);
  });
  const uiObserver=new MutationObserver(()=>{
   if(cloud.active||(cloud.endedAt&&Date.now()-cloud.endedAt<8000))cloud.trace('screen','',false);
  });
  for(const el of [$('esp-status'),$('base-test-state')])if(el)uiObserver.observe(el,{childList:true,characterData:true,subtree:true});
  const syncHistory=()=>{if(operator())void history.sync();};
  setInterval(syncHistory,5000);window.addEventListener('online',syncHistory);syncHistory();
  const note=event=>{if(cloud.active)cloud.trace(event);};
  for(const name of ['focus','blur','online','offline','pagehide'])window.addEventListener(name,()=>note(name));
  document.addEventListener('visibilitychange',()=>note(document.hidden?'hidden':'visible'));
  dialog.addEventListener('close',()=>note('dialog_closed'));
  cloudPanel=mountCloud($('cloud-controls'),cloud,()=>rig,()=>!!rig||wireless.linked||busy);
  $('wifi-pick').onclick=()=>{if(!busy&&!rig&&!cloud.active)wireless.open();refresh()};
  $('wifi-end').onclick=async()=>{
    try{await wireless.close();$('wifi-state').textContent='Wi-Fi disconnected.';}
    catch{$('wifi-state').textContent='Link closed. Stop could not be verified. Press the rig button if it is still moving.';}
    refresh();
  };
  let linked=false;
  function refresh(){

    linked=wireless.linked;
    $('wifi-pick').disabled=busy||!!rig||wireless.active||cloud.active;
    $('wifi-end').hidden=!linked;
    $('wifi-pick').textContent=wireless.active?'Wi-Fi linked':linked?'Retry Wi-Fi':'Connect Wi-Fi';
    const b=rig?.board;
    const reason=!supported?'Open this site in desktop Chrome or Edge for USB.':
      busy?'':!rig?'Connect the rig first.':!rig.fresh?'Feedback missing. Check the USB cable and reconnect.':
      Number(/^combined-rc-v(\d+)$/.exec(b?.build)?.[1])>Number(/^combined-rc-v(\d+)$/.exec(release.build)?.[1])?'Your rig already has newer firmware than this published release.':
      !isolated(b)?'Stop motion, exit Teach and disconnect external power. Wait for the battery reading to clear.':
      !check.checked?'Confirm USB-only power above to enable installation.':'';
    $('usb-device').textContent=linked?'Disconnect Wi-Fi before opening USB.':busy?'USB in use':!rig?'USB disconnected':!rig.fresh?'Waiting for rig status':
      b.build+' · '+(b.battery_valid?b.battery_voltage+' V':'No battery sensed')+' · OLED '+(b.oled_ok?'OK':'check wiring')+
      ' · Encoders '+(b.encoder_sample_ok?'OK':'check wiring')+(b.cloud_state?' · Cloud '+b.cloud_state:'');
    $('usb-release').textContent='Available · '+release.build+(b?.build===release.build?' · Already installed':'');
    $('usb-reason').textContent=reason;
    pick.disabled=cloud.active||linked||busy||!supported||!!rig;disconnect.disabled=busy||!rig;
    install.disabled=busy||!!reason;install.textContent=b?.build===release.build?'Reinstall firmware':'Install firmware';
    check.disabled=busy||!supported;close.disabled=busy;
    cloudPanel.sync();retry.hidden=!pending()||!!rig;retry.disabled=linked||busy||!check.checked||!supported;
  }
  function message(text,error=false){result.dataset.error=String(error);result.textContent=text;}
  const halt=async()=>{if(cloud.active)await cloud.pauseManual();if(wireless.active)await wireless.pause();if(commands&&!busy)await commands.stop();};
  // A modal, background tab or lost focus ends the current manual gesture.
  const pause=()=>halt().catch(()=>message('Stop unconfirmed. Use the rig button if motion continues.',true));
  window.addEventListener('blur',pause);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});
  window.addEventListener('beforeunload',e=>{if(busy){e.preventDefault();e.returnValue=true;}});
  dialog.oncancel=e=>{if(busy)e.preventDefault();};
  dialog.addEventListener('keydown',e=>e.stopPropagation());
  close.onclick=()=>dialog.close();
  const wifi=wifiForm(state,async fields=>{
    if(!rig?.fresh||busy)throw Error('Connect USB above and retry.');
    if(!isolated(rig.board))throw Error('Stop the rig, exit Teach and use USB power only. Retry after the status updates.');
    if(!('wifi_visible' in rig.board))throw Error('Close this panel and use Upgrade to install v32 or newer.');
    await rig.send('WADD '+wifiFields(fields));
  },true);
  disconnect.after(wifi);
  const open=(upgrade=false)=>{
    pause();check.checked=false;refresh();
    $('cloud-controls').hidden=upgrade;$('wifi-link').hidden=upgrade;$('firmware-tools').hidden=!upgrade;wifi.hidden=upgrade;
    $('usb-title').textContent=upgrade?'OpenRig upgrade':'OpenRig connections';
    dialog.style.margin=upgrade?'auto':'0';
    dialog.showModal();note('dialog_opened');
    const r=$('esp-status').getBoundingClientRect();
    const top=Math.min(r.bottom+5,innerHeight/5);
    dialog.style.top=upgrade?'0':top+'px';
    dialog.style.left=upgrade?'0':Math.max(4,Math.min(r.left,innerWidth-dialog.offsetWidth-8))+'px';
    dialog.style.maxHeight=upgrade?'88dvh':'calc(100dvh - '+(top+10)+'px)';
  };
  $('esp-status').onclick=()=>open();
  $('upgrade').onclick=()=>open(true);
  if(new URLSearchParams(location.search).has('upgrade'))open(true);
  setInterval(()=>{
    // Presence is independent of the motor heartbeat and cannot arm the rig.
    if(!busy&&rig?.fresh&&!rig.updating&&'wifi_visible' in rig.board)
      Promise.resolve().then(()=>rig.send('SITE')).catch(()=>{});
  },1000);
  async function drop(){
    const current=rig;commands=null;rig=null;
    if(current)await current.close();
  }
  async function run(fn){
    if(busy)return;
    busy=true;bar.hidden=true;refresh();
    try{await fn();}
    catch(e){
      message(e.name==='NotFoundError'?'No port selected. Choose Connect USB to try again.':
        e.message+' Check your cable and close other apps using this port.',true);
      await drop().catch(()=>{});
    }finally{busy=false;check.checked=false;refresh();}
  }
  async function connect(recover=false){
    message('Choose the rig’s USB serial port in the browser.');
    rig=new SerialRig(await navigator.serial.requestPort());
    await rig.open();
    message('Waiting for OpenRig identification…');
    if(!recover)await rig.wait();
    commands=new Commands(rig,live);
  }
  async function flash(recovery){
    message('Downloading and checking the release…');bar.hidden=false;bar.removeAttribute('value');
    const response=await fetch('/firmware.bin',{cache:'no-store',signal:AbortSignal.timeout(30000)});
    if(!response.ok)throw Error('Download failed. Check internet access and retry.');
    const image=new Uint8Array(await response.arrayBuffer());
    await update(rig,image,release,{confirmed:check.checked,recovery,
      save:id=>id?localStorage.setItem(recoveryKey,id):localStorage.removeItem(recoveryKey),
      progress:(label,pct)=>{bar.value=pct;const text=label+' · '+pct+'%';if(result.textContent!==text)message(text);}
    });
    commands=new Commands(rig,live);
  }
  pick.onclick=()=>run(async()=>{await connect();message('Connected. Close this panel to return to the controller.');});
  disconnect.onclick=()=>run(async()=>{await commands?.stop();await drop();message('USB disconnected.');});
  install.onclick=()=>run(()=>flash());
  retry.onclick=()=>run(async()=>{const id=pending();if(!id)throw Error('Connect normally first.');await connect(true);await flash(id);});
  check.onchange=refresh;
  setInterval(()=>{if(dialog.open)refresh();},250);
}
