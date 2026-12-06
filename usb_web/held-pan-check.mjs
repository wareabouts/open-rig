// An opt-in hardware test uses the same key-down/key-up handlers as a person.
// It never claims a rig or sends commands by itself. Each click runs one hold.
export function mountHeldPanCheck({gimbal,state,host}){
 if(new URLSearchParams(location.search).get('bench')!=='1')return;
 const box=document.createElement('details'),status=document.createElement('p');
 box.innerHTML='<summary>USB-only held-pan check</summary><p>Keep the head clear. Each test holds one arrow key at raw speed 75 for 1.4 seconds, then releases it. The base must stay off.</p>';
 status.setAttribute('role','status');
 const slider=document.getElementById('rc-gimbal-speed');
 let pending=null,checking=false;
 const mark=(edge,side)=>window.dispatchEvent(new CustomEvent('openrig-bench-input',{detail:{edge,side}}));
 const end=(manual=false)=>{
  if(!pending)return;
  const {key,side,previous,timeout,before}=pending;clearTimeout(timeout);pending=null;
  mark(manual?'cancel':'up',side);
  if(manual)gimbal.stop();else gimbal.key(key,false,'bench');
  slider.value=previous;slider.oninput?.();
  status.textContent=manual?'Pan check cancelled.':'Key released. Checking the rig’s release receipt and final encoder reading…';
  if(!manual){
   checking=true;const until=Date.now()+4500;
   const observe=()=>{
    const b=state().board||{},expired=Date.now()>=until;
    let text='';
    if(b.cloud_session!==before.cloud_session||b.boot_id!==before.boot_id||!b.cloud_owner)
     text='Connection lost during the check. Keep the base off, reconnect Cloud, and wait for the gimbal to be ready.';
    else if(b.head_stop?.[0]>before.head_stop?.[0])
     text='The head stopped because its input expired. The run did not verify key release. Wait for fresh feedback before retrying.';
    else if(b.head_ok?.[2]>before.head_ok?.[2]&&!b.gimbal_moving&&!b.gimbal_stopping&&
      Number.isFinite(b.gimbal_encoder_deg?.[0])&&b.gimbal_angle_age_ms>=0&&b.gimbal_angle_age_ms<500&&b.uptime_ms-b.gimbal_angle_age_ms>b.head_ok[7]+300){
     const delta=(b.gimbal_encoder_deg[0]-before.gimbal_encoder_deg[0]+540)%360-180;
     text=(side==='left'?delta:-delta)>=.4?'Release confirmed. The encoder moved '+Math.abs(delta).toFixed(1)+'° '+side+'.':'Release received, but the encoder did not confirm the requested direction. Check head clearance before retrying.';
    }else if(expired)text=b.head_ok?.[0]===before.head_ok?.[0]?'The rig did not accept the press. Wait for fresh Cloud and gimbal feedback, then try once more.':'Timed out waiting for release and settled angle feedback. Keep the base off and check the gimbal connection.';
    if(text){checking=false;status.textContent=text;}else setTimeout(observe,150);
   };
   setTimeout(observe,150);
  }
 };
 for(const side of ['left','right']){
  const button=document.createElement('button');button.type='button';button.textContent='Hold and release '+side;box.append(button);
  button.onclick=()=>{
   if(pending||checking)return;
   const s=state(),b=s.board;
   if(!s.ready||!Number.isFinite(b?.gimbal_encoder_deg?.[0])||!Array.isArray(b.head_ok)||!Array.isArray(b.head_stop)||!document.hasFocus()||document.hidden||b?.cloud_owner!==true||b.armed!==false||b.battery_valid!==false||b.moving!==false||b.releasing||b.gimbal!=='connected'||!b.gimbal_status_fresh||b.gimbal_moving||b.gimbal_stopping||b.teach_active||b.menu_open||b.stop_button_pressed){
    status.textContent='Test did not start. Select Live base and Keyboard / buttons, connect cloud and the gimbal, and wait for fresh idle feedback with the base battery off.';return;
   }
   const previous=slider.value,key='arrow'+side;
   slider.value='75';slider.oninput?.();
   pending={side,key,previous,before:b,timeout:setTimeout(()=>end(false),1400)};
   mark('down',side);gimbal.key(key,true,'bench');status.textContent='Holding '+side+' at raw 75…';
  };
 }
 const cancel=document.createElement('button');cancel.type='button';cancel.textContent='Cancel pan check';cancel.onclick=()=>end(true);
 box.append(cancel,status);host.append(box);window.addEventListener('blur',()=>end(true));
 document.addEventListener('visibilitychange',()=>{if(document.hidden)end(true);});
}
