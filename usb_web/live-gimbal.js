// Independent gimbal hold, shared transport. Releasing it does not stop the base.
export function mountLiveGimbal({api,container,schedule=setInterval}){
 const section=document.createElement('div');section.className='live-gimbal-controls';
 section.innerHTML='<div class="row"><button id="rc-gimbal-connect">Connect gimbal</button><span id="rc-gimbal-status" role="status">Gimbal disconnected</span></div><div class="gimbal-speed-controls"><label for="rc-gimbal-speed">Gimbal speed (raw) <output id="rc-gimbal-speed-value">20</output></label><input id="rc-gimbal-speed" type="range" min="1" max="480" step="1" value="20"><div class="row"><button data-gimbal="left">Pan left</button><button data-gimbal="right">Pan right</button><button data-gimbal="up">Tilt up</button><button data-gimbal="down">Tilt down</button></div></div><div id="rc-gimbal-bench" hidden><p>USB head test · one half-second pan with the wheels off.</p><button id="rc-gimbal-test-left">Test pan left</button> <button id="rc-gimbal-test-right">Test pan right</button><p id="rc-gimbal-test-result" role="status"></p></div><p id="rc-gimbal-message" class="muted" role="status"></p>';
 container.append(section);
 const $=id=>document.getElementById('rc-gimbal-'+id),speed=$('speed'),message=$('message');
 function measuredPan(b){return b.gimbal_angle_age_ms<1200&&Number.isFinite(b.gimbal_encoder_deg?.[0]);}
 const arrows=new Set(),edges=new Map();let test=null,testSerial=0;
 let pending=null,physicalPress=false,cloudTransport=false;
 let board={},fresh=false,waiting=false,enabled=false,hold=null,busy=false,requesting=false,vector={x:0,y:0},blocked=false,releaseOutstanding=false;
 speed.title='Raw gimbal command units. The preview estimates degrees per second from measured pan and tilt rates.';
 speed.oninput=()=>{$('speed-value').textContent=speed.value;};
 $('connect').onclick=async()=>{stop();try{await api('/api/action',{action:'connect_gimbal'});message.textContent='Looking for SX3S-B4R2WR. Keep Hohem Joy closed.';}catch(e){message.textContent=e.message;}};
 function input(){
  const c=api.cloudHeadStatus?.(),b=c?.board||board;
  const gate=!enabled?'inactive':b.stop_button_pressed?'physical_stop':b.menu_open?'menu_open':b.teach_active?'teaching':
   b.gimbal!=='connected'?'head_disconnected':!b.gimbal_status_fresh?'head_feedback_old':
   (api.cloudHeadStatus&&cloudTransport&&!c)||(c&&!c.owned)?'no_control':'';
  const ok=!gate;
  const age=c?.age;
  // A fresh press may wait up to 250 ms for a newer report. This grace
  // period never authorizes motion or extends an existing hold.
  const waitForPress=!!ok&&!!c&&age>=500&&age<1000;
  return {gate,waitForPress,settling:b.gimbal_stopping===true,ready:!!ok&&(c?age>=-100&&age<500:fresh),gap:!!ok&&(c?age>=500&&age<725:waiting),
   cloud:c,scope:c&&c.session+' '+b.cloud_boot};
 }
 function edge(source,direction,action){
  if(!api.recordHeadEdge||!['left','right','up','down'].includes(direction))return;
  const id=source+'/'+direction;
  if(action==='down'){
   if(!enabled||edges.has(id))return;edges.set(id,[source,direction]);
  }else if(!edges.delete(id))return;
  try{
   const s=input(),gate=s.gate||(s.settling?'head_settling':s.ready?'ready':s.waitForPress?'wait_report':'stale_report');
   api.recordHeadEdge(source,direction,action,gate,Date.now());
  }catch{/* Diagnostics cannot prevent a release. */}
 }
 function ready(){return input().ready;}
 function canPress(){const s=input();return s.ready||s.waitForPress;}
 function pauseOnly(){return !!hold&&input().gap;}
 function awaitReport(s){
  if(!physicalPress||!s.waitForPress)return false;
  pending??={until:Date.now()+Math.min(250,1000-s.cloud.age),scope:s.scope};
  message.textContent='Waiting for fresh feedback. Keep holding to pan or release to cancel.';
  return true;
 }
 function axes(limit){const scale=Math.max(1,Math.hypot(vector.x,vector.y));return {pan:Math.trunc(vector.x/scale*limit),tilt:Math.trunc(vector.y/scale*limit)};}
 function stop(smooth=false){for(const [src,dir] of edges.values())edge(src,dir,'cancel');pending=null;physicalPress=false;arrows.clear();vector={x:0,y:0};const h=hold;hold=null;blocked=!smooth;if(h)api('/api/joystick',{kind:'end',gesture:h.gesture,smooth}).catch(e=>message.textContent=e.message);else if(!smooth&&releaseOutstanding)api('/api/joystick',{kind:'stop',gesture:'stop'}).catch(e=>message.textContent=e.message);releaseOutstanding=smooth&&!!h;}
 async function tick(){
  const st=input();
  if(pending&&(Date.now()>pending.until||st.scope!==pending.scope||(!st.ready&&!st.waitForPress))){stop();message.textContent='Feedback did not recover in time. Release and press again.';return;}
  if(!st.ready){
   if(!hold||!pauseOnly()){if(hold)stop();return;}
   if(!st.cloud)return;
   // The transport accepts a newly sampled direction here only if a rig
   // receipt confirms this same hold. It cannot start or re-arm one.
  }
  pending=null;
  if(!vector.x&&!vector.y){blocked=false;if(hold)stop(true);return;}
  if(blocked||busy||requesting)return;
  if(!hold){
   if(board.gimbal_stopping)return;
   const h={gesture:crypto.randomUUID(),sequence:1,limit:Number(speed.value)};hold=h;requesting=true;
   const first=axes(h.limit);
   try{await api('/api/joystick',{kind:'start',gesture:h.gesture,acceleration_ms:600,deceleration_ms:300,max_speed:h.limit,initial_pan:first.pan,initial_tilt:first.tilt});if(hold!==h)return;message.textContent='';}
   catch(e){if(hold===h&&e.code==='held_input_needs_report'){hold=null;if(awaitReport(input()))return;}if(hold===h||!hold)stop();message.textContent=e.message;return;}finally{requesting=false;}
  }
  const h=hold;if(!h)return;
  // Truncate to preserve the radial limit after quantization.
  busy=true;try{await api('/api/joystick',{kind:'update',gesture:h.gesture,sequence:++h.sequence,...axes(h.limit)});}catch(e){stop();message.textContent=e.message;}finally{busy=false;}
 }
 schedule(tick,75);
 for(const button of section.querySelectorAll('[data-gimbal]')){
  let pointer=null;
  button.onpointerdown=e=>{if(e.button!==0||pointer!==null)return;edge('pointer',button.dataset.gimbal,'down');if(enabled&&!canPress()){edge('pointer',button.dataset.gimbal,'cancel');return;}e.preventDefault();physicalPress=true;awaitReport(input());pointer=e.pointerId;button.setPointerCapture(e.pointerId);blocked=false;vector={left:{x:-1,y:0},right:{x:1,y:0},up:{x:0,y:1},down:{x:0,y:-1}}[button.dataset.gimbal];tick();};
  for(const event of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(event,e=>{if(pointer!==e.pointerId)return;pointer=null;edge('pointer',button.dataset.gimbal,event==='pointerup'?'up':'cancel');stop(event==='pointerup');});
 }
 for(const [direction,tag] of [['left',1],['right',2]]){
  $('test-'+direction).onclick=async()=>{
   if(test||!ready()||!measuredPan(board)||!board.head_pan_test||board.battery_valid!==false)return;
   const id=++testSerial;test={count:board.pan_test?.[0]??0,angle:board.gimbal_encoder_deg?.[0],dir:tag,at:Date.now(),boot:board.boot_id};
   $('test-result').textContent='Waiting for the rig to acknowledge the '+direction+' pan…';
   try{await api('/api/action',{action:'pan_'+direction});}
   catch(e){if(id===testSerial){test=null;$('test-result').textContent=e.message;}}
  };
 }
 return {canPress,key(k,down,origin='keyboard'){
  if(!['arrowleft','arrowright','arrowup','arrowdown'].includes(k))return;
  if(origin==='keyboard')edge('keyboard',k.slice(5),down?'down':'up');
  if(!down&&!arrows.has(k))return;
  if(down){if(!canPress()){
   const s=input();if(enabled&&!s.gate)message.textContent='Pan did not start. Rig feedback is delayed. Release the key and press again when the gimbal is ready.';
   return;
  }physicalPress=true;awaitReport(input());arrows.add(k);blocked=false;}else arrows.delete(k);
  vector={x:Number(arrows.has('arrowright'))-Number(arrows.has('arrowleft')),y:Number(arrows.has('arrowup'))-Number(arrows.has('arrowdown'))};
  if(!arrows.size)stop(true);else tick();
 },preview:()=>!enabled||ready()&&hold?({...vector}):({x:0,y:0}),stop,setVector(x,y){vector={x,y};},update(b,available,active,shortCloudGap=false,cloud=false){board=b;cloudTransport=cloud;fresh=available;waiting=shortCloudGap&&!available;enabled=active;section.hidden=false;
  $('status').textContent=b.gimbal==='connected'?(b.gimbal_status_fresh?(fresh?'Gimbal ready':'Gimbal connected · waiting for a fresh rig report'):'Gimbal feedback delayed'):'Gimbal '+(b.gimbal||'disconnected');
  $('connect').disabled=!available||['connected','scanning','connecting'].includes(b.gimbal);
  for(const button of section.querySelectorAll('[data-gimbal]'))button.disabled=active&&!canPress()&&!pauseOnly();
  $('bench').hidden=!active||b.battery_valid!==false||!b.head_pan_test;
  for(const side of ['left','right'])$('test-'+side).disabled=!!test||!ready()||!measuredPan(b)||b.armed||b.gimbal_moving||b.gimbal_stopping;
  if(test){
   const receipt=b.pan_test,elapsed=Date.now()-test.at;
   if(test.boot!==b.boot_id||!active){$('test-result').textContent='Pan test interrupted. Reconnect before retrying.';test=null;}
   else if(receipt?.[0]>test.count&&receipt[2]===test.dir&&receipt[3]!==1){$('test-result').textContent=b.gimbal_error||'Rig declined the pan test. Check the gimbal connection and retry.';test=null;}
   else if(receipt?.[0]>test.count&&receipt[2]===test.dir&&receipt[3]===1){
    const end=b.gimbal_encoder_deg?.[0],delta=((end-test.angle+540)%360)-180;
    const side=test.dir===1?'left':'right',change=Math.abs(delta);
    if(!b.gimbal_moving&&!b.gimbal_stopping&&available&&measuredPan(b)&&b.uptime_ms-b.gimbal_angle_age_ms>receipt[4]+500){
     $('test-result').textContent=change<.4?'No clear movement on the '+side+' test. Check clearance and gimbal mode.':(test.dir===1?delta>0:delta<0)?'Confirmed '+side+' pan · '+change.toFixed(1)+'°.':'Encoder moved '+change.toFixed(1)+'° in the opposite direction. Check head orientation before driving.';test=null;
    }else if(elapsed>7000){$('test-result').textContent='Rig accepted the test. Final angle feedback was unavailable. Release controls and check the head.';test=null;}
    else $('test-result').textContent='Rig accepted the pan test. Waiting for the final angle…';
   }else if(elapsed>5000){$('test-result').textContent='No pan acknowledgement from the rig. Wait for fresh feedback, then retry.';test=null;}
  }else if(b.gimbal_error)message.textContent=b.gimbal_error;
  if(!ready()&&hold&&!pauseOnly())stop();
  if(pending)void tick();
 }};
}
