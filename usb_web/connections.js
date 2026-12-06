export function connectionStatus(s){
 if(s?.usb==='error')return s.error||'Connection failed. Select the rig and retry Connect Wi-Fi or Connect USB.';
 if(s?.usb==='connected'&&s.board?.rig_id&&s.board_age!==null&&s.board_age<3)return 'Connected over '+(s.transport==='wifi'?'Wi-Fi':'USB')+' · verified rig '+s.board.rig_id+'.';
 if(s?.usb==='connected')return 'Rig feedback is stale. Release controls; if this persists, disconnect and reconnect the rig.';
 if(s?.usb==='connecting')return 'Waiting for verified rig status…';
 return 'Disconnected. Select a rig and connect.';
}
export function wifiSetupStatus(snapshot, attempt, now=Date.now()){
 const board=snapshot?.board;
 const feedback=snapshot?.usb==='connected' && board?.rig_id && Number.isFinite(snapshot.board_age) && snapshot.board_age<3;
 if(!feedback)return {message:'Waiting for fresh rig feedback. Open the OpenRig menu and connect USB to check Wi-Fi setup.'};
 const elapsed=attempt?now-attempt.started:0;
 if(attempt && (attempt.id!==board.rig_id || snapshot.transport!=='usb'))
  return {message:'The rig connection changed. Reconnect the intended rig over USB to check its saved network.'};
 if(attempt && attempt.boot!==undefined && board.boot_id!==attempt.boot)
  return {message:'The rig restarted during setup. Resend the network over USB to confirm this attempt.'};
 if(attempt && board.wifi_attempt!==undefined && board.wifi_attempt===attempt.previous)
  return {message:elapsed<6000?'Sent over USB. Waiting for the rig to accept the settings…':'The rig did not acknowledge these settings. Keep USB connected and retry.'};
 const errors={
  pair_first:'Open Upgrade to install cloud-capable firmware, reconnect USB, then add Wi-Fi again.',
  busy:'The rig was busy. Select Simulated in Remote Control or exit Teach move, wait for the rig to stop, then resend the network.',
  invalid:'The rig rejected these settings. Check the network name and password lengths and retry.',
  save_failed:'The rig could not save the network to flash. Keep USB connected and retry.',
  start_failed:'The Wi-Fi radio could not start the connection. Restart the ESP32 with USB power and retry.'
 };
 if(errors[board.wifi_setup])return {message:errors[board.wifi_setup]};
 const address=board.wifi_ip;
 if(board.wifi_connected && address && address!=='0.0.0.0'){
  if(attempt && board.wifi_attempt===undefined && attempt.wasConnected)
   return {message:'Wi-Fi is connected at '+address+'. This firmware cannot confirm which network accepted the new settings.'};
  return {joined:true,message:'Wi-Fi joined · '+address+'. To control over Wi-Fi, choose Disconnect in the OpenRig menu, then Refresh / search and Connect Wi-Fi.'};
 }
 if(board.wifi_setup==='unconfigured')return {message:'Enter your 2.4 GHz Wi-Fi name and password, then send them over USB.'};
 if(board.wifi_setup==='searching')return {message:'Searching for the saved network…'};
 if(board.wifi_visible===0)return {message:'The selected network wasn’t visible. Check the name and 2.4 GHz coverage, or add the current network.'};
 const reason=board.wifi_reason;
 if(reason===201)return {message:'The rig cannot find the network. Check the exact name and that 2.4 GHz is enabled, then retry.'};
 if([210,211].includes(reason))return {message:'The rig found no compatible security mode. Check that the network supports WPA2-Personal on 2.4 GHz, then retry.'};
 if(reason===212)return {message:'The network signal is too weak. Move the rig closer to the access point and retry.'};
 if([2,15,23,202,204].includes(reason))return {message:'Wi-Fi authentication failed or timed out. Re-enter the password and check the router’s security mode, then retry.'};
 if(attempt && elapsed<15000)return {message:'Waiting for the rig to join Wi-Fi and receive an address. Leave USB connected.'};
 return {message:'The rig has no Wi-Fi address yet.'+(reason?' Radio reason '+reason+'.':'')+' Check the 2.4 GHz network name and password, then retry over USB.'};
}
export function mountConnections({api,openSettings,openLive,getSnapshot}){
 document.getElementById('upgrade').onclick=()=>window.open('https://openrig-cd7c9.web.app/?upgrade=1','_blank','noopener');
 const chip=document.getElementById('esp-status'),root=document.createElement('section');root.className='connection-popover';root.hidden=true;root.setAttribute('aria-label','Rig connections');root.innerHTML='<div class="tools"><strong>OpenRig</strong><button data-close title="Close connection menu">×</button></div><div class="tools"><button data-scan title="Search Bonjour for rigs on this local network">Refresh / search</button><button data-disconnect title="Request Stop and disconnect the current rig">Disconnect</button></div><label>Local rigs<select data-rigs aria-label="Discovered ESP32 rigs"><option value="">Search for rigs…</option></select></label><button data-connect title="Authenticate the selected paired rig">Connect Wi-Fi</button><strong>MAKE SURE RIG IS OFF AND/OR BATTERY IS REMOVED</strong><label>USB ports<select data-usb aria-label="USB ports"></select></label><button data-usb-connect title="Connect the selected USB ESP32">Connect USB</button><button data-live title="Open the separate live gimbal controls">Live gimbal controls</button><p data-status role="status"></p><button data-settings title="Connect by IP address">Manual address…</button>';
 document.body.append(root);const $=s=>root.querySelector('[data-'+s+']');let rigs=[],tracking=false,statusBusy=false;
 async function refreshStatus(){if(!tracking||statusBusy)return;statusBusy=true;try{const s=await api('/api/state');$('status').textContent=connectionStatus(s);}catch(e){$('status').textContent='Controller unavailable. Retry the connection after the local server responds. '+e.message;}finally{statusBusy=false;}}
 setInterval(()=>{if(!root.hidden)refreshStatus();},500);
 async function action(fn){tracking=false;try{$('status').textContent='Updating connection…';await fn();tracking=true;await refreshStatus();}catch(e){$('status').textContent=e.message;}}
 async function scan(){tracking=false;const b=$('scan');if(b.disabled)return;b.disabled=true;b.setAttribute('aria-busy','true');$('connect').disabled=true;$('status').textContent='Searching this local network…';try{const state=await api('/api/state');$('usb-connect').disabled=!state.ports.length;$('usb').replaceChildren(...state.ports.map(p=>new Option(p.label+' · '+p.path,p.path)));const result=await api('/api/rigs');rigs=result.rigs;$('rigs').replaceChildren(new Option(rigs.length?'Select a rig':'No rigs found',''),...rigs.map((r,i)=>new Option(r.name+(r.paired?'':' · USB pairing needed'),String(i))));$('status').textContent=result.detail;}catch(e){$('status').textContent=e.message;}finally{b.disabled=false;b.setAttribute('aria-busy','false');}}
 $('rigs').onchange=()=>{$('connect').disabled=$('rigs').value===''||!rigs[Number($('rigs').value)]?.paired;};
 $('connect').onclick=()=>{const rig=rigs[Number($('rigs').value)];if(rig)action(()=>api('/api/connect_wifi',{host:rig.host,id:rig.id}));};
 $('usb-connect').onclick=()=>action(()=>api('/api/connect_usb',{port:$('usb').value}));$('disconnect').onclick=()=>action(()=>api('/api/disconnect_usb',{}));$('scan').onclick=scan;function close(){root.hidden=true;chip.setAttribute('aria-expanded','false');}
 $('close').onclick=close;$('settings').onclick=()=>{root.hidden=true;openSettings('network-settings');};$('live').onclick=()=>{root.hidden=true;openLive();};
 chip.setAttribute('aria-expanded','false');chip.onclick=()=>{root.hidden=!root.hidden;chip.setAttribute('aria-expanded',String(!root.hidden));if(!root.hidden){const r=chip.getBoundingClientRect();root.style.left=Math.max(8,Math.min(innerWidth-root.offsetWidth-8,r.left))+'px';root.style.top=Math.min(r.bottom+6,innerHeight-160)+'px';scan();}};document.addEventListener('pointerdown',e=>{if(!root.contains(e.target)&&!chip.contains(e.target))close();});document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
 if(location.hash==='#pair-this-mac'){
   chip.click();
   const port=$('usb'),button=$('usb-connect');
   port.classList.add('pairing-target');button.classList.add('pairing-target');
   const note=document.createElement('p');note.textContent='First pairing on this Mac: select your ESP32 USB port, then choose Connect USB.';
   note.setAttribute('role','note');port.closest('label').before(note);
   button.addEventListener('click',()=>{note.remove();port.classList.remove('pairing-target');button.classList.remove('pairing-target');},{once:true});
 }
 const panel=wifiForm(getSnapshot,b=>api('/api/provision_wifi',b));
 $('usb-connect').after(panel);
 const settings=document.createElement('section');settings.id='network-settings';settings.innerHTML='<div class="panel-label">Rig on local Wi-Fi</div><button data-add>Add Wi-Fi network</button><p data-result role="status"></p><details><summary>Manual connection</summary><label>Rig ID<input data-id placeholder="12 hex digits"></label><label>Rig address<input data-host placeholder="open-rig-….local"></label><button data-manual>Connect paired rig</button></details><p class="muted">Requires the new Wi-Fi firmware. Keys are stored privately on this Mac. Use Live base with base firmware or Live gimbal with gimbal firmware. Planned moves and subject following stay simulated.</p>';
 document.getElementById('drawer').append(settings);
 settings.querySelector('[data-add]').onclick=()=>{
  document.getElementById('close-settings').click();if(root.hidden)chip.click();panel.open=true;
 };
 settings.querySelector('[data-manual]').onclick=async()=>{try{await api('/api/connect_wifi',{host:settings.querySelector('[data-host]').value.trim(),id:settings.querySelector('[data-id]').value.trim()});settings.querySelector('[data-result]').textContent='Connecting. Watch the OpenRig connection menu for verified status.';}catch(e){settings.querySelector('[data-result]').textContent=e.message;}};
}

export function wifiFields({ssid,password}){
 const hex=str=>Array.from(new TextEncoder().encode(str),b=>b.toString(16).padStart(2,'0')).join('');
 const name=hex(ssid),secret=hex(password);
 if(!name||name.length>64||secret.length<16||secret.length>126)
   throw Error('Use a name up to 32 bytes and an 8–63 byte password.');
 return name+' '+secret;
}
export function wifiForm(getSnapshot,provision,hosted=false){
 const settings=document.createElement('details');settings.className='wifi-form';
 settings.innerHTML='<summary>Add Wi-Fi network</summary><p>Connect USB above, then enter a 2.4 GHz network. The rig keeps four. Adding a fifth replaces the least recently used one.</p><form><label>Network name<input name="ssid" maxlength="32" required autocomplete="off"></label><label>Wi-Fi password<input name="password" type="password" minlength="8" maxlength="63" required autocomplete="new-password"></label><button class="primary">Save and join</button></form><p data-result role="status"></p><p data-board role="status"></p>';
 const form=settings.querySelector('form'), submit=form.querySelector('button');
 const boardStatus=settings.querySelector('[data-board]'), result=settings.querySelector('[data-result]');
 let attempt=null, edited=false;
 function refreshWifi(){
  const state=wifiSetupStatus(getSnapshot(),attempt);
  boardStatus.textContent=hosted&&state.joined?'Wi-Fi joined · '+getSnapshot().board.wifi_ip+'. Pair the USB rig under Cloud control before unplugging USB.':state.message;
  if(attempt && state.joined){
   if(!edited)form.elements.password.value='';
   attempt=null;
  }
 }
 form.addEventListener('input',()=>{edited=true;});
 setInterval(()=>{if(settings.open)refreshWifi();},1000);
 form.onsubmit=async event=>{
  event.preventDefault();
  const snapshot=getSnapshot(),board=snapshot?.board||{};
  const submitted={id:board.rig_id,boot:board.boot_id,previous:board.wifi_attempt,
                   wasConnected:board.wifi_connected,started:Date.now()};
  submit.disabled=true;
  edited=false;
  attempt=null;
  result.textContent='Sending settings over USB…';
  try{
   await provision({ssid:form.elements.ssid.value,password:form.elements.password.value});
   attempt=submitted;
   result.textContent='';
   refreshWifi();
  }catch(error){
   result.textContent=error.message;
  }finally{submit.disabled=false;}
 };

 settings.ontoggle=()=>{if(settings.open){refreshWifi();settings.scrollIntoView({block:'nearest'})}};
 return settings;
}
