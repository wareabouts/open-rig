// Keep bridge credentials on loopback. Accept a capability only from the frame
// we created, after its local approval step. Only the two named panels exist.
const local='http://127.0.0.1:8766';
const panels={wifi:['wifi-client.html','Nearby paired rigs','rig-ready'],camera:['receiver.html','Camera receiver permission','receiver-ready']};
export function bridgePanel(kind,host,notice,onPort,onClose){
 const [page,title,ready]=panels[kind];
 let frame,timer;
 function close(){
  clearTimeout(timer);
  frame?.remove();frame=null;onClose();
 }
 function receive(e){
  if(!frame||e.source!==frame.contentWindow||e.origin!==local)return;
  if(e.data==='bridge-mounted'){clearTimeout(timer);notice('');}
  if(e.data==='bridge-dismiss'){close();notice('Connection cancelled.');}
  if(e.data===ready&&!frame.hidden&&e.ports?.[0]){
   clearTimeout(timer);frame.hidden=true;onPort(e.ports[0]);
  }
 }
 window.addEventListener('message',receive);
 window.addEventListener('pagehide',close);
 return {open(){
   close();notice('Opening the Mac bridge…');
   frame=document.createElement('iframe');
   frame.title=title;frame.className='bridge-panel';frame.src=local+'/'+page;
   frame.setAttribute('sandbox','allow-scripts allow-same-origin');
   frame.setAttribute('allow','local-network-access; loopback-network');
   host.append(frame);
   timer=setTimeout(()=>{
    if(frame){close();notice('Mac bridge unavailable. On this Mac, download the bridge from Help and open Start OpenRig Bridge.command. Allow local network access for this site in Chrome, then select Connect again.');}
   },15000);
 },close,get linked(){return !!frame?.isConnected;}};
}
