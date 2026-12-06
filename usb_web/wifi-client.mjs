// Approval is local and tied to a single paired rig and socket. No raw
// serial commands, keys, other devices or provisioning APIs cross the port.
export function permitted(path,body){
 if(path==='/api/state')return !body;
 if(path==='/api/action')return ['heartbeat','stop','connect_gimbal','disconnect_gimbal'].includes(body?.action);
 if(path==='/api/base'||path==='/api/joystick')
   return ['start','end','stop','update'].includes(body?.kind);
 return false;
}
function mount(){
 const $=id=>document.getElementById(id),status=$('status'),allow=$('allow'),scan=$('scan'),list=$('rigs');
 let token,lease,rigs=[];
 $('close').onclick=()=>window.parent.postMessage('bridge-dismiss','https://openrig-cd7c9.web.app');
 if(window.parent===window){status.textContent='Start from OpenRig → Connect Wi-Fi on the website.';return}
 window.parent.postMessage('bridge-mounted','https://openrig-cd7c9.web.app');
 async function call(path,body,keepalive=false){
  const r=await fetch(path,{method:body?'POST':'GET',redirect:'error',keepalive,
    headers:{'X-Session-Token':token},body:body?JSON.stringify(body):undefined});
  const value=await r.json();if(!r.ok)throw Object.assign(Error(value.error),{status:r.status});return value;
 }
 window.addEventListener('pagehide',()=>{
   if(lease)call('/api/site-rig',{lease,path:'disconnect'},true).catch(()=>{});
 });
 scan.onclick=async()=>{
   allow.disabled=scan.disabled=true;status.textContent='Searching this network…';
   try{
    token=(await call('/api/session')).token;
    rigs=(await call('/api/rigs')).rigs.filter(r=>r.paired);
    list.replaceChildren(...rigs.map(r=>new Option(r.name,r.id)));
    allow.disabled=!rigs.length;
    status.textContent=rigs.length?'Select the rig, then allow control.':'No paired rig found. Check the rig Wi-Fi menu, join the same network and search again. First pairing requires USB on this Mac.';
   }catch(e){status.textContent=e.message+' Try Search again.'}
   finally{scan.disabled=false}
 };
 allow.onclick=async()=>{
   const rig=rigs[list.selectedIndex];allow.disabled=scan.disabled=list.disabled=true;
   status.textContent='Authenticating rig…';
   try{
    ({lease}=await call('/api/site-pair',{id:rig.id,host:rig.host}));
    const {port1,port2}=new MessageChannel();
    port1.onmessage=async({data:{id,path,body,at}})=>{
      if(path==='disconnect'){
       try{await call('/api/site-rig',{lease,path:'disconnect'});lease=null;port1.postMessage({id,value:{}});}
       catch(e){port1.postMessage({id,error:e.message});}
       return;
      }
      if(!permitted(path,body))return;
      try{
       const value=await call('/api/site-rig',{lease,path,body,at});
       port1.postMessage({id,value});
      }catch(e){port1.postMessage({id,error:e.message,ended:path==='/api/state'&&[403,409].includes(e.status)})}
    };
    window.parent.postMessage('rig-ready','https://openrig-cd7c9.web.app',[port2]);
    status.textContent='Connected. Close the device menu to drive.';
    $('close').textContent='Disconnect';
   }catch(e){status.textContent=e.message+' Search again to retry.';scan.disabled=list.disabled=false}
 };
 scan.click();
}
if(globalThis.document)mount();
