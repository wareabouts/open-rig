import {operator,googleLogin,signOut,deviceIdentity,db} from './cloud-auth.mjs';
import {isolated} from './serial.mjs';
export function mountCloud(panel,link,getRig,localBusy){
 panel.innerHTML='<h3>Cloud control</h3><p>Use your Google account to drive over the internet. The Mac bridge is optional.</p><button class="primary" data-login>Sign in with Google</button> <button data-signout hidden>Sign out</button><fieldset hidden><legend>Your rigs</legend><label>Rig <select aria-label="Cloud rig"></select></label><button data-refresh>Refresh rigs</button> <button data-connect>Connect cloud</button> <button data-cloud-disconnect hidden>Disconnect cloud</button><hr><button data-pair>Pair USB rig to my account</button><p>With rig power off, choose Connect USB, open Add Wi-Fi network, then pair it here. Unplug USB before switching on motor power.</p></fieldset><p role="status"></p><details data-history><summary>Connection history</summary><p data-saved></p><ol data-rows></ol><button data-sync type="button">Retry saving history</button></details>';
 const $=s=>panel.querySelector(s),msg=t=>{$('[role=status]').textContent=t;};
 const history=link.history,historyBox=$('[data-history]');
 function renderHistory(){
  if(!history||!historyBox.open)return;
  const a=history.attempts()[0],list=$('[data-rows]');list.replaceChildren();
  $('[data-saved]').textContent=!a?'No connection attempts recorded in this browser.':a.saved===a.version?'Saved to Firebase.':history.syncError?'Saved in this browser. Check internet access and sign in, then retry saving.':'Saved in this browser. Waiting to sync with Firebase.';
  for(const r of (a?.rows||[]).slice(-10).reverse()){
   const li=document.createElement('li');
   const state=r.event==='observed'?(r.mine?(r.fresh?'Connected':'Feedback delayed'):'Awaiting controller acknowledgement'):r.event.replaceAll('_',' ');
   li.textContent=new Date(r.at).toLocaleTimeString()+' · '+state+(r.reason?' · '+r.reason.replaceAll('_',' '):'')+(Number.isFinite(r.age)?' · report age '+r.age+' ms':'');
   list.append(li);
  }
 }
 if(history){history.changed=renderHistory;historyBox.ontoggle=renderHistory;$('[data-sync]').onclick=()=>history.sync();}else historyBox.hidden=true;
 const action=(selector,fn)=>$(selector).onclick=async()=>{const b=$(selector);b.disabled=true;try{await fn();}catch(e){msg(e.message);}finally{b.disabled=false;sync();}};
 let working=false;
 function sync(){
  const u=operator();$('[data-login]').hidden=!!u;$('[data-signout]').hidden=!u;$('fieldset').hidden=!u;
  $('[data-signout]').textContent=u?'Sign out · '+u.email:'Sign out';
  $('[data-connect]').disabled=working||link.active||localBusy()||!$('select').value;
  $('[data-cloud-disconnect]').hidden=!link.active;$('[data-pair]').disabled=working||!isolated(getRig()?.board)||!getRig()?.fresh||link.active;
 }
 async function list(prefer){
  const all=await db('rigRegistry')||{},select=$('select'),previous=prefer||select.value;
  select.replaceChildren(...Object.entries(all).map(([id,board])=>new Option('OpenRig · '+board,id)));
  if(all[previous])select.value=previous;sync();return all;
 }
 action('[data-login]',googleLogin);
 action('[data-signout]',async()=>{try{await link.close();}finally{signOut();$('select').replaceChildren();msg('Signed out.');}});
 action('[data-refresh]',async()=>{const all=await list();msg(Object.keys(all).length?'Choose your rig.':'Connect your rig by USB and pair it here.');});
 action('[data-cloud-disconnect]',()=>link.close());
 action('[data-connect]',async()=>{if(localBusy())throw Error('Disconnect USB or the Mac bridge before connecting cloud control.');
  working=true;try{msg('Connecting to rig…');await link.connect($('select').value);msg('Waiting for the rig to confirm cloud control…');}finally{working=false;}
 });
 action('[data-pair]',async()=>{
  const rig=getRig();
  if(!rig?.fresh||!isolated(rig.board))throw Error('Use USB power only, stop motion, then retry.');
  if(!rig.board.cloud_boot)throw Error('Use Upgrade to install cloud-capable firmware first.');
  working=true;
  try{
   const all=await list(),board=rig.board.rig_id,old=rig.board.cloud_unit;
   if(old&&all[old]===board&&!/auth failed|access denied/.test(rig.board.cloud_state||'')){msg('Already paired. Disconnect the browser USB session and choose Connect cloud. USB can stay plugged in to power the ESP32.');return;}
   msg('Creating a device-only credential…');const credentials=await deviceIdentity();
   const id=credentials.localId;
   if(!/^[A-Za-z0-9]{20,36}$/.test(id)||!/^[-.\w]{40,660}$/.test(credentials.refreshToken))throw Error('Unexpected device credential. Nothing was sent over USB.');
   if(!rig.fresh||!isolated(rig.board)||rig.board.rig_id!==board)throw Error('USB rig changed. Pair again.');
   // Commit the registry entry only after the physical rig confirms its identity.
   await rig.send('CLOUD '+id+' '+credentials.refreshToken);
   await rig.wait(b=>b.cloud_unit===id,18000);
   await db('rigRegistry/'+id,'PUT',board);
   if(old&&old!==id&&all[old]===board)await db('rigRegistry/'+old,'DELETE');
   await list(id);msg('Paired. Disconnect the browser USB session and choose Connect cloud. Leave the cable plugged in for a head-only test.');
  }finally{working=false;}
 });
 sync();if(operator())list().then(all=>msg(Object.keys(all).length?'Choose your rig.':'Connect USB to pair your first rig.')).catch(e=>msg(e.message));
 return {sync,notice:msg};
}
