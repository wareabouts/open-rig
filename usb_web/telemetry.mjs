export function telemetryState(frame,now,previous){
 if(!frame)return {state:'disconnected',reason:'No measured feedback. Connect a rig or start the telemetry demo.'};
 if(frame.schema!==1||!Number.isFinite(frame.receivedAt)||!Number.isFinite(frame.uptimeMs)||typeof frame.bootId!=='string')return {state:'invalid',reason:'Unsupported telemetry. Update firmware to telemetry schema 1.'};
 if(previous&&frame.bootId===previous.bootId&&frame.uptimeMs<previous.uptimeMs)return {state:'invalid',reason:'Out-of-order feedback. Reconnect the rig before teaching.'};
 if(now-frame.receivedAt>1500)return {state:'stale',reason:'Feedback is stale. Check the connection and retry; teaching is disabled.'};
 if(previous&&frame.bootId!==previous.bootId)return {state:'unreferenced',reason:'Rig restarted. Establish a new physical reference.'};
 if(frame.fault)return {state:'fault',reason:frame.fault};
 if(!frame.reference?.valid)return {state:'unreferenced',reason:'Physical reference is not established. Calibrate before teaching.'};
 return {state:'ready',reason:(frame.source==='simulation'?'Fresh simulated feedback.':'Fresh measured feedback.')+' Physical motion remains disabled in the planner.'};
}
export function demoTelemetry(pose,now,options={}){
 const wheel=.08,counts=4096,travel=pose.y/(Math.PI*wheel)*counts;
 return {schema:1,source:'simulation',bootId:options.bootId||'demo-boot',uptimeMs:now,receivedAt:now,reference:{valid:options.reference!==false},wheels:{left:Math.round(travel+pose.heading*4),right:Math.round(travel-pose.heading*4),countsPerRevolution:counts},gimbal:{raw:null,orientationDeg:{pan:pose.pan,tilt:pose.tilt,roll:pose.roll}},pose:{...pose},fault:options.fault||null};
}
export function mountTelemetry({getPose}){
 const root=document.createElement('section');root.id='telemetry-panel';root.innerHTML='<div class="panel-label">Measured feedback preparation</div><p>Demo values are simulated, not encoder readings. Live wheel telemetry is not available in this firmware.</p><div class="tools"><button data-demo="start">Start demo</button><button data-demo="stale">Freeze feedback</button><button data-demo="restart">Simulate reboot</button><button data-demo="fault">Simulate encoder fault</button><button data-demo="stop">Stop demo</button></div><p role="status"></p><pre></pre>';
 document.getElementById('drawer').append(root);let enabled=false,frozen=false,frame=null,previous=null,bootId='demo-boot',reference=true,fault=null;
 root.querySelectorAll('button').forEach(b=>b.onclick=()=>{const action=b.dataset.demo;if(action==='stop'){enabled=false;frame=previous=null;}else{enabled=true;frozen=action==='stale';if(action==='restart'){bootId='demo-'+Date.now();reference=false;}if(action==='start'){reference=true;fault=null;}if(action==='fault')fault='Demo: left encoder disagrees with commanded travel. Stop, inspect wiring and re-reference.';}draw();});
 function draw(){const now=performance.now();if(enabled&&!frozen){previous=frame;frame=demoTelemetry(getPose(),now,{bootId,reference,fault});}const status=telemetryState(frame,now,previous);root.querySelector('[role=status]').textContent=(enabled?'SIMULATED · ':'')+status.state+' · '+status.reason;root.querySelector('pre').textContent=frame?JSON.stringify({source:frame.source,ageMs:Math.round(now-frame.receivedAt),wheels:frame.wheels,gimbal:frame.gimbal,reference:frame.reference},null,2):'No measured base data';}
 setInterval(()=>{if(!document.getElementById('drawer').hidden)draw();},250);draw();
}
