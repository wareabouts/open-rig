// Only the approved parent gets this message channel. The bridge session
// token never leaves loopback. No controller or file endpoints are exposed.
export function permitted(path,post){
 return (post?['/api/video/start','/api/video/stop']:
              ['/api/video','/api/video/frame','/api/video/addresses']).includes(path);
}
function mount(){
 const allow=document.getElementById('allow'),status=document.getElementById('status');
 document.getElementById('close').onclick=()=>window.parent.postMessage('bridge-dismiss','https://openrig-cd7c9.web.app');
 if(window.parent===window){
   allow.disabled=true;status.textContent='Use Phone → Connect receiver on the OpenRig website.';return;
 }
 window.parent.postMessage('bridge-mounted','https://openrig-cd7c9.web.app');
 allow.onclick=async()=>{
  allow.disabled=true;
  try{
   const {token}=await (await fetch('/api/session',{signal:AbortSignal.timeout(4000)})).json();
   const {port1,port2}=new MessageChannel();
   port1.onmessage=async({data})=>{
    const {id,path,body}=data;
    if(!permitted(path,!!body))return;
    try{
     const r=await fetch(path,{method:body?'POST':'GET',redirect:'error',
       headers:{'X-Session-Token':token},body:body?JSON.stringify({address:body.address}):undefined,
       signal:AbortSignal.timeout(6000)});
     if(!r.ok)throw Error((await r.json()).error);
     const bytes=await r.arrayBuffer();
     port1.postMessage({id,bytes,status:r.status,headers:Object.fromEntries(r.headers)},[bytes]);
    }catch(e){port1.postMessage({id,error:e.message})}
   };
   window.parent.postMessage('receiver-ready','https://openrig-cd7c9.web.app',[port2]);
   status.textContent='Receiver connected.';
   allow.hidden=true;
  }catch{status.textContent='Start the OpenRig bridge on this Mac and retry.';allow.disabled=false}
 };
}
if(globalThis.document)mount();
