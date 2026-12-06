import {bridgePanel} from './bridge-panel.mjs';
export function wifiLink({live,changed,host}){
 let port,seq=0,board;
 const pending=new Map();
 const panel=bridgePanel('wifi',host,changed,channel=>{
   port=channel;port.onmessage=event=>pending.get(event.data.id)?.(event.data);
   changed('Verifying the rig…');
 },()=>{
   port?.close();port=null;board=null;
   for(const reply of pending.values())reply({error:'Wi-Fi disconnected. Reconnect the rig.'});
 });
 async function request(path,body){
   if(!port||!panel.linked)throw Error('Wi-Fi link closed. Reconnect in OpenRig.');
   if(body?.action==='heartbeat'&&!live())return;
   if(['start','update'].includes(body?.kind)&&(!live()||!board||board.teach_active||board.menu_open))
     throw Error('Close the menus, select Live base and retry.');
   if(body?.kind==='configure')throw Error('Use USB for wheel configuration.');
   const id=++seq;
   const response=await new Promise(resolve=>{
     const timer=setTimeout(()=>pending.get(id)?.({error:'Bridge reply timed out. Release controls and reconnect.'}),1200);
     pending.set(id,r=>{clearTimeout(timer);pending.delete(id);resolve(r)});
     port.postMessage({id,path,body,at:Date.now()});
   });
   if(response.error)throw Object.assign(Error(response.error),{ended:response.ended===true});
   return response.value;
 }
 async function status(){
   const channel=port;
   try{
     const started=performance.now(),s=await request('/api/state');
     if(s.board_age!=null)s.board_age+=(performance.now()-started)/1000;
     board=s.board;
     const age=s.board_age;
     if(s.usb==='connected'&&Number.isFinite(age)&&age<.5)changed('Wi-Fi connected · '+board.wifi_ip);
     else if(s.usb==='connected'&&Number.isFinite(age))changed('Local Wi-Fi linked · last rig reading '+age.toFixed(1)+' s ago. Release controls and wait for fresh feedback.');
     else changed(s.error||'Checking for the first rig reading…');
     return s;
   }catch(e){if(port===channel){board=null;if(e.ended)panel.close();changed(e.message)}return {usb:'error',error:e.message,board:{},board_age:null}}
 }
 return {
   open(){if(!port)panel.open()},
   async close(){
     try{if(port)await request('disconnect',{});}
     finally{panel.close();}
   },status,request,
   pause:async()=>{if(port&&board&&!board.teach_active)await request('/api/action',{action:'stop'})},
   get linked(){return panel.linked},
   get active(){return !!port&&panel.linked}
 };
}
