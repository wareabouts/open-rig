import {bridgePanel} from './bridge-panel.mjs';
export function receiverLink(onConnect){
 const controls=document.createElement('div');
 controls.innerHTML='<button class="primary">Connect receiver</button><p role="status">Use this Mac’s OpenRig bridge to receive the phone stream. Video stays off Firebase.</p>';
 const button=controls.firstElementChild,hint=controls.lastElementChild;
 document.getElementById('stream-settings').prepend(controls);
 let port,seq=0;
 const requests=new Map();
 function reset(){
  port?.close();port=null;
  for(const cancel of requests.values())cancel({error:'Receiver disconnected. Connect again.'});
  button.textContent='Connect receiver';
  document.getElementById('camera-connection').hidden=true;
 }
 const panel=bridgePanel('camera',controls,text=>{hint.textContent=text},channel=>{
   port=channel;port.onmessage=event=>requests.get(event.data.id)?.(event.data);
   hint.textContent='Mac receiver connected. Use the stream settings below.';
   button.textContent='Reconnect receiver';onConnect();
 },()=>{reset();button.disabled=false;});
 button.onclick=()=>panel.open();
 return async function request(path,body){
   if(!port)throw Error('Select Connect receiver above to enable the stream controls.');
   const id=++seq;
   const result=await new Promise(resolve=>{
     const timer=setTimeout(()=>requests.get(id)?.({error:'No reply. Check the bridge and reconnect the receiver.'}),7500);
     requests.set(id,data=>{clearTimeout(timer);requests.delete(id);resolve(data)});
     port.postMessage({id,path,body});
   });
   if(result.error)throw Error(result.error);
   return new Response(result.status===204?null:result.bytes,{status:result.status,headers:result.headers});
 };
}
