// Video is independent of simulation and USB commands. Never store stream credentials.
export function mountCameraMonitor(){
 const $=id=>document.getElementById(id);
 let token='',visible=false,running=false,lastFrame=0,objectURL='',setup=null,generation=0,demanded=false,frameSerial=null,frameReceived=0,requestMs=0,decodeAge=0;
 async function request(path,body,retry=true){
  if(!token){const r=await fetch('/api/session');token=(await r.json()).token;}
  const r=await fetch(path,{method:body?'POST':'GET',headers:{'X-Session-Token':token,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(5000)});
  if(r.status===403&&retry){token='';return request(path,body,false);}
  if(!r.ok){if(r.status===403)token='';throw Error((await r.json()).error||'Video request failed. Retry the receiver.');}
  return r;
 }
 function message(text){$('camera-status').textContent=text;const summary=document.querySelector('[data-summary]');if(summary)summary.textContent=text;}
 function openSettings(){$('stream-status').click();addresses();status();}
 $('camera-config').onclick=openSettings;$('camera-stale').onclick=openSettings;
 $('stream-status').addEventListener('click',()=>{
   if(!$('camera-address').options.length)addresses();
 });
 document.addEventListener('camera-demand',e=>{demanded=!!e.detail;});
 const metrics=document.createElement('p');metrics.className='muted';metrics.id='camera-metrics';$('stream-settings').append(metrics);

 $('camera-expand').onclick=()=>{const expanded=$('camera-monitor').classList.toggle('expanded');$('camera-expand').setAttribute('aria-expanded',String(expanded));$('camera-expand').title=expanded?'Shrink camera preview':'Expand camera preview';$('camera-expand').setAttribute('aria-label',$('camera-expand').title);};
 $('camera-hide').onclick=()=>$('view-camera').click();
 function stale(){const old=!lastFrame||performance.now()-lastFrame>2000;$('camera-stale').hidden=!old;$('camera-image').classList.toggle('stale',old);}
 async function addresses(){try{const data=await(await request('/api/video/addresses')).json();$('camera-address').replaceChildren(...data.addresses.map(ip=>new Option(ip,ip)));if(!data.addresses.length)message('No network address. Join the same Wi-Fi as the Pixel, then refresh addresses.');}catch(e){message(e.message);}}
 $('view-camera').onclick=()=>{visible=!visible;$('camera-monitor').hidden=!visible;$('view-camera').classList.toggle('active',visible);$('view-camera').setAttribute('aria-pressed',String(visible));if(visible){addresses();status();}};
 $('camera-refresh').onclick=addresses;
 $('camera-start').onclick=async()=>{const b=$('camera-start');b.disabled=true;try{setup=await(await request('/api/video/start',{address:$('camera-address').value})).json();running=true;lastFrame=0;clearImage();$('camera-password').value=setup.password;$('camera-connection').hidden=false;message('Listening. Start the Pixel’s custom SRT stream using these settings.');}catch(e){message(e.message);}finally{b.disabled=false;}};
 $('camera-stop').onclick=async()=>{generation++;running=false;lastFrame=0;clearImage();try{await request('/api/video/stop',{});running=false;lastFrame=0;clearImage();message('Receiver stopped. Phone streaming can be stopped separately.');}catch(e){message(e.message);}};
 $('camera-show-password').onclick=()=>{const input=$('camera-password');input.type=input.type==='password'?'text':'password';$('camera-show-password').textContent=input.type==='password'?'Show':'Hide';};
 $('camera-download').onclick=()=>{if(!setup)return;const url=URL.createObjectURL(new Blob([setup.xml],{type:'application/xml'})),a=document.createElement('a');a.href=url;a.download='Open-Gimbal-Stream.xml';a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);message('Import the XML on the Pixel and choose Open Gimbal Local. Then fill its Live Stream Passphrase from the value shown here; Android may not import that field.');};
 $('camera-copy').onclick=async()=>{if(!setup)return;try{await navigator.clipboard.writeText(setup.url);message('SRT destination copied, including the stream passphrase.');}catch{message('Clipboard unavailable. Enter the displayed address, port 8890 and stream passphrase on the phone.');}};
 function clearImage(){if(objectURL)URL.revokeObjectURL(objectURL);objectURL='';$('camera-image').removeAttribute('src');$('camera-image').hidden=true;stale();}
 async function status(){try{const state=await(await request('/api/video')).json();const recovery=state.frames>0?'Video stopped arriving. Click Start / retry, then restart streaming on the phone.':state.error;running=state.running;const label=state.state==='live'?'Live':running?'Waiting':'Off';$('stream-status').textContent='Phone · '+label;$('stream-status').dataset.state=state.state;$('camera-mini-status').textContent=label;$('camera-detail').textContent=state.detail||'No receiver errors';if(!state.frames&&objectURL){lastFrame=0;clearImage();}if(!running){lastFrame=0;message(recovery||'Receiver off. Choose the Mac address and click Start / retry.');}else if(state.state!=='live'){message(recovery||'Waiting for video. Check phone destination, passphrase, same Wi-Fi and SRT output.');}else{message('Receiving · up to 12 fps · no audio');}}catch(e){running=false;$('stream-status').textContent='Phone · offline';$('stream-status').dataset.state='off';$('camera-mini-status').textContent='Offline';message(e.message);}stale();}
 async function frame(){const current=generation;if((visible||demanded)&&running&&!document.hidden)try{const started=performance.now(),r=await request('/api/video/frame');requestMs=performance.now()-started;if(r.status===200){const serial=r.headers.get('X-Frame-Number');decodeAge=Number(r.headers.get('X-Frame-Age-Ms'))||0;if(serial!==frameSerial){frameSerial=serial;frameReceived=performance.now()-decodeAge;}const blob=await r.blob();if(current===generation&&running){const next=URL.createObjectURL(blob),old=objectURL;objectURL=next;$('camera-image').src=next;if(old)URL.revokeObjectURL(old);}}else lastFrame=0;}catch{lastFrame=0;}if(visible)stale();setTimeout(frame,85);}
 $('camera-image').onload=()=>{$('camera-image').hidden=false;lastFrame=running?frameReceived:0;metrics.textContent='Local frame request '+Math.round(requestMs)+' ms · decoded frame age '+Math.round(performance.now()-frameReceived)+' ms. These exclude camera capture and encoding; not end-to-end latency.';document.dispatchEvent(new CustomEvent('camera-frame',{detail:{image:$('camera-image'),receivedAt:lastFrame}}));stale();};
 $('camera-image').onerror=()=>{lastFrame=0;stale();};
 async function poll(){await status();setTimeout(poll,1000)}poll();frame();
 window.addEventListener('pagehide',clearImage);
}
