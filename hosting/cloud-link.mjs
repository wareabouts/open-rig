import {db,watchReport} from './cloud-auth.mjs';
import {fault} from './cloud-history.mjs';
import {Commands} from './commands.mjs';
export class InputFrame{
 constructor(session,boot){this.session=session;this.boot=boot;this.seq=0;this.order=0;this.slots=new Map();}
 set(line,tick){
  const verb=line.split(' ')[0];
  if(!/^(?:[A-Z]+(?: -?\d+)*|PAN_LEFT|PAN_RIGHT)$/.test(line)||line.length>110)throw Error('Unsupported cloud control.');
  if(verb==='STOP'||verb==='BYE')this.slots.clear();
  const slot=({BRELEASE:'B',BEND:'B',JEND:'J',JSTOP:'J',DISCONNECT:'CONNECT',PAN_LEFT:'PAN',PAN_RIGHT:'PAN'})[verb]||verb;
  if(['BEND','BRELEASE'].includes(verb))this.slots.delete('BSTART');
  if(['JSTOP','JEND'].includes(verb)){this.slots.delete('headStartHeartbeat');this.slots.delete('JSTART');this.slots.delete('PAN');}
  this.slots.set(slot,{order:++this.order,tick:tick>>>0,line});
 }
 headStart(start,sample,tick){
  // The board may skip our first PUT. Keep the prerequisite with JSTART, even
  // if a subsequent normal heartbeat replaces the ordinary HEARTBEAT slot.
  this.slots.set('headStartHeartbeat',{order:++this.order,tick:tick>>>0,line:'HEARTBEAT'});
  this.set(start,tick);this.set(sample,tick);
 }
 packet(at,nowTick){
  // A queued PUT can wait behind a slow acknowledgement. Preserve the original
  // device tick and omit inputs that would already fail the board's age check.
  const events=[...this.slots.entries()].filter(([slot,e])=>{
   const age=(nowTick-e.tick)|0;
   return !Number.isFinite(nowTick)||!['headStartHeartbeat','HEARTBEAT','JSTART','J','BSTART','B','PAN'].includes(slot)||
    /^(JEND|JSTOP|BEND|BRELEASE)\b/.test(e.line)||(age>=-100&&age<=650);
  }).map(([,e])=>e).sort((a,b)=>a.order-b.order).map(e=>[e.order,e.tick,e.line].join(',')).join('|');
  return {session:this.session,seq:++this.seq,at,boot:this.boot,events};
 }
}
export class CloudLink{
 constructor(live,notice,request=db,watch=request===db?watchReport:null){this.watch=watch;this.live=live;this.notice=notice;this.db=request;}
 trace(event,reason,force){try{this.history?.record(this,event,reason,force);}catch{/* Diagnostics cannot interrupt control. */}}
 get active(){return !!this.frame;}
 get writing(){return this.frame?.writing;}
 idleReservation(){
  const b=this.board;
  return this.confirmed&&b.armed===false&&b.moving===false&&b.gimbal_moving===false&&
   !b.releasing&&!b.gimbal_stopping&&!b.teach_active&&!Object.keys(this.commands.holds).length&&Date.now()-this.lastMotionAt>=4000;
 }
 feedbackDeadline(){return this.idleReservation()?15000:1800;}
 get fresh(){if(this.idleWriteFailures)return false;const n=this.age();return n>=-100&&n<500;}
 age(){return this.board?Date.now()-this.board.cloud_time:Infinity;}
 tick(){return this.board.uptime_ms+Math.max(0,this.age());}
 async connect(unit){
  if(!/^[A-Za-z0-9]{20,36}$/.test(unit))throw Error('Select a paired rig.');
  this.unit=unit;this.path='rigLive/'+unit+'/';this.board=null;this.reportAt=this.readMs=this.writeMs=undefined;
  this.idleWriteFailures=0;this.heartbeats=0;this.lastBeatAt=undefined;this.history?.start(unit);this.trace('connect_requested');let v;const start=Date.now();
  try{v=await this.db(this.path+'report');}catch(e){this.trace('connect_failed',fault(e));throw e;}
  this.reportAt=v?.at;this.readMs=Date.now()-start;
  this.board=v?.board;
  if(!this.board||this.age()>15000||this.age()< -250){this.trace('connect_failed','no_recent_report');throw Error('No recent rig report. Check rig Wi-Fi and the computer clock, then retry.');}
  const id=[...crypto.getRandomValues(new Uint8Array(12))].map(x=>x.toString(16).padStart(2,'0')).join('');
  const frame=new InputFrame(id,this.board.cloud_boot);this.frame=frame;this.readFault='';this.commands=new Commands(this,this.live);
  this.frame.set('SESSION',this.tick());this.started=Date.now();this.lastPresenceAt=this.started;this.lastMotionAt=-Infinity;this.recoveryReadAt=-Infinity;this.waitingForFeedback=false;this.confirmed=false;this.lastError='';
  await this.flush();
  if(this.frame!==frame)return;
  this.streaming=false;
  this.unwatch=this.watch?.(this.path+'report',v=>{
   if(this.frame!==frame)return;
   try{this.streaming=true;this.acceptReport(v,frame);}catch(e){this.trace('report_failed',fault(e));this.clear();this.notice(e.message);}
  },(reason)=>{if(this.frame===frame){this.streaming=false;this.trace('stream_fallback',reason||'unavailable');}});
  this.timer=setInterval(()=>{if(this.frame!==frame||frame.closing)return;
   this.trace('observed','',false);
   const reserved=this.idleReservation(),feedbackDeadline=reserved?15000:1800;
   const reason=document.hidden?'Control paused because this tab was hidden. Return here and select Connect cloud.':
    !this.confirmed&&Date.now()-this.started>4500?'Rig did not acknowledge this controller. Check rig Wi-Fi, close any other controller, then select Connect cloud.':
    this.confirmed&&this.age()>feedbackDeadline?'No fresh rig feedback for '+(feedbackDeadline/1000)+' seconds. Keep the controls centered, check rig Wi-Fi, then select Connect cloud.':'';
   if(reason){this.close(reason).catch(()=>{});return;}
   if(this.confirmed&&!this.waitingForFeedback&&this.age()>1000){
    this.waitingForFeedback=true;this.notice('Waiting for rig feedback. Movement is paused while the controller retries. Keep the sticks centered.');
   }
   if(reserved&&Date.now()-this.lastPresenceAt<760)return;
   this.lastPresenceAt=Date.now();
   this.frame.set(this.confirmed?'PRESENT':'SESSION',this.tick());this.flush().catch(()=>{});
  },190);
 }
 captureAfterClose(){
  const attempt=this.history?.current?.id,path=this.path;
  if(!attempt)return;
  for(const ms of [1200,5000])setTimeout(async()=>{
   const same=()=>!this.active&&this.history?.current?.id===attempt;
   if(!same())return;
   try{
    const start=Date.now(),v=await this.db(path+'report');
    if(!same())return;
    const board=v?.board;
    this.history.record({board,reportAt:v?.at,readMs:Date.now()-start,fresh:Number.isFinite(board?.cloud_time)&&Date.now()-board.cloud_time<500},'after_disconnect');
   }catch(e){if(same())this.trace('after_read_failed',fault(e));}
  },ms);
 }
 clear(){if(this.frame){this.endedAt=Date.now();this.captureAfterClose();}this.unwatch?.();this.unwatch=null;this.streaming=false;clearInterval(this.timer);this.frame=null;this.commands=null;this.confirmed=false;}
 async flush(){
  const f=this.frame,path=this.path;
  if(f.queued)return f.queued;
  const write=async()=>{
   f.queued=null;
   if(this.frame!==f)throw Error('Cloud control ended. Reconnect before sending controls.');
   const start=Date.now(),packet=f.packet(start,this.board?this.tick():undefined);
   // Timestamp a pure idle presence envelope at the server. The original
   // rig tick is still checked on-device. No gesture or claim is restamped.
   const last=packet.events.split('|').at(-1);
   const presenceOnly=!f.closing&&this.idleReservation()&&last.endsWith(',PRESENT');
   if(presenceOnly){packet.events=last;packet.at={'.sv':'timestamp'};}
   try{await this.db(path+'control','PUT',packet);}
   catch(e){
    this.writeMs=Date.now()-start;
    const why=fault(e);
    if(this.frame===f&&presenceOnly&&!f.closing&&this.idleReservation()&&this.idleWriteFailures<1&&
       (['http_401','request_timeout','network_error','http_408','http_429'].includes(why)||/^http_5\d\d$/.test(why))){
     this.idleWriteFailures++;this.trace('idle_presence_failed',why);
     // Read permissions and the stored session must still match. Never reclaim another controller.
     let previous;
     try{previous=await this.db(path+'control');}catch{/* Use the normal disconnect on failed verification. */}
     if(this.frame===f&&!f.closing&&previous?.session===f.session&&previous.boot===f.boot&&this.idleReservation()&&this.age()<this.feedbackDeadline()){
      this.notice('Idle presence delayed. Controls are paused while the rig connection recovers.');
      return; // The next timer sends a new neutral presence. No prior command is retried.
     }
    }
    if(this.frame===f){this.lastError=e.message;this.trace('control_write_failed',fault(e));this.clear();this.notice(e.message+' Reconnect cloud control to retry.');}
    throw e;
   }
   if(this.frame===f){
    this.writeMs=Date.now()-start;
    if(this.idleWriteFailures&&presenceOnly){this.idleWriteFailures=0;this.trace('idle_presence_restored');this.notice('Cloud connection restored.');}
    try{this.history?.written?.(this,packet);}catch{/* Logging cannot fail a delivered command. */}
   }
  };
  // One in-flight packet and one coalesced successor. Each caller waits only
  // for the packet containing its update, even with continuous presence writes.
  const work=f.writing?(f.queued=f.writing.then(write)):write();
  f.writing=work;
  try{return await work;}finally{
   if(f.writing===work)f.writing=null;
   if(f.queued===work)f.queued=null;
  }
 }
 async close(reason){
  const f=this.frame;if(!f||f.closing)return f?.writing;
  f.closing=true;clearInterval(this.timer);this.trace('disconnect_requested',reason?fault(reason):'operator_disconnect');f.set('BYE',this.tick());
  try{await this.flush();if(this.frame===f)this.trace('bye_delivered');}
  finally{if(this.frame===f){this.clear();this.trace('closed',reason?fault(reason):'operator_disconnect');this.notice(reason||'Cloud disconnected. Select Connect cloud to reconnect.');}}
 }
 async pauseManual(){
  if(!this.confirmed||this.board?.teach_active)return;
  // A modal or focus change on a fresh, neutral rig has no gesture to cancel.
  if(this.fresh&&this.idleReservation())return;
  return this.request('/api/action',{action:'stop'});
 }
 get canSendStop(){return this.active&&this.confirmed;}
 startHead(start,sample){
  if(!this.frame||this.frame.closing||!this.confirmed||!this.fresh)throw Error('Rig feedback delayed. Release the controls and retry.');
  this.lastMotionAt=this.lastBeatAt=Date.now();this.heartbeats++;
  this.frame.headStart(start,sample,this.tick());this.scheduleHeadWrite();
 }
 scheduleHeadWrite(){
  // Input sampling must not wait for the network ACK. flush already owns one
  // in-flight PUT and at most one successor, which reads the newest slots.
  if(!this.frame.queued)void this.flush().catch(()=>{}); // flush records the failure and closes control.
 }
 continueHead(hold){
  const b=this.board,ok=b?.head_ok;
  return this.canWaitForHeadReport(hold)&&ok?.length===8&&[1,2].includes(ok[4])&&ok[5]===hold.id&&
   (!b.head_stop||b.head_stop[2]<=ok[7])&&(!b.head_rej||b.head_rej[3]!==hold.id||b.head_rej[5]<=ok[7]);
 }
 stageHeadUpdate(line,hold){
  if(!this.frame||this.frame.closing||!this.confirmed||!this.live()||(!this.fresh&&!this.continueHead(hold)))throw Error('Rig feedback delayed. Release and press again.');
  const tick=this.tick(),now=Date.now();
  if(now-this.lastBeatAt>=250){this.frame.set('HEARTBEAT',tick);this.heartbeats++;this.lastBeatAt=now;}
  this.lastMotionAt=now;this.frame.set(line,tick);this.scheduleHeadWrite();
 }
 canWaitForHeadReport(hold){
  return this.confirmed&&!this.idleWriteFailures&&!this.frame?.closing&&this.age()>=500&&this.age()<725&&
   Number.isFinite(hold?.issuedAt)&&Date.now()-hold.issuedAt<300&&this.live()&&
   this.board?.gimbal==='connected'&&this.board.gimbal_status_fresh&&!this.board.stop_button_pressed&&!this.board.menu_open&&!this.board.teach_active;
 }
 send(line){if(!this.frame||this.frame.closing||!this.confirmed||(!this.fresh&&!['STOP','JSTOP'].includes(line)))throw Error('Rig feedback delayed. Release controls and reconnect if it persists.');
  if(line==='HEARTBEAT'){this.heartbeats++;this.lastBeatAt=Date.now();}
  if(line==='STOP'||line==='JSTOP')this.trace('stop_requested',line==='STOP'?'base_and_head':'head');
  if(/^(BSTART|B|BRELEASE|BEND|JSTART|J|JEND|STOP|JSTOP|PAN_LEFT|PAN_RIGHT)( |$)/.test(line))this.lastMotionAt=Date.now();
  this.frame.set(line,this.tick());return this.flush();}
 async status(){
  const frame=this.frame;
  if(frame&&this.streaming&&this.fresh)return this.snapshot();
  if(frame&&this.pendingStatus?.frame===frame)return this.pendingStatus.work;
  if(frame&&this.streaming){
   if(Date.now()-this.recoveryReadAt<1500)return this.snapshot();
   this.recoveryReadAt=Date.now();
  }
  const work=this.readStatus();this.pendingStatus={frame,work};
  try{return await work;}finally{if(this.pendingStatus?.work===work)this.pendingStatus=null;}
 }
 acceptReport(v,f){
  const board=v?.board;
  if(!board||board.cloud_boot!==f.boot)throw Error('Rig restarted or stopped reporting. Check its power and select Connect cloud.');
  if(!Number.isFinite(board.cloud_time)||!Number.isFinite(board.uptime_ms))throw Error('Invalid rig timestamp. Reconnect cloud control.');
  if(this.board&&board.uptime_ms<this.board.uptime_ms)return;
  this.board=board;this.reportAt=v.at;
  if(board.moving||board.releasing||board.gimbal_moving||board.gimbal_stopping||board.teach_active)this.lastMotionAt=Date.now();
  if(this.readFault){this.readFault='';this.trace('report_read_recovered');}
  if(board.cloud_owner&&board.cloud_session===f.session){
   if(!this.confirmed)this.notice('Cloud connected. Close this menu and select Remote Control → Live base. The gimbal can operate with the base battery off.');
   this.confirmed=true;
   if(this.waitingForFeedback&&this.fresh){
    this.waitingForFeedback=false;this.notice('Rig feedback restored. Cloud control is connected.');
   }
  }else if(this.confirmed){
   this.trace('owner_lost',fault(board.last_stop));throw Error((board.last_stop||'Rig released cloud control')+'. Center both sticks and select Connect cloud again.');
  }
  this.trace('observed','',false);
 }
 snapshot(){
  const age=this.age()/1000;
  return {usb:this.confirmed?'connected':'connecting',transport:'firebase',board:this.board,board_age:age<0?Infinity:age,error:this.confirmed?'':'Waiting for rig acknowledgement…'};
 }
 async readStatus(){
  const f=this.frame;if(!f)return {usb:'disconnected',board:{}};
  let report;
  const start=Date.now();
  try{report=await this.db(this.path+'report');}
  catch(e){
   if(this.frame!==f)return this.active?this.snapshot():{usb:'disconnected',board:{}};
   this.readMs=Date.now()-start;
   const why=fault(e),transient=['network_error','request_timeout','http_408','http_429'].includes(why)||/^http_5\d\d$/.test(why);
   if(transient&&this.confirmed&&this.age()<=this.feedbackDeadline()){
    if(this.readFault!==why){this.readFault=why;this.trace('report_read_delayed',why);}
    return this.snapshot();
   }
   return this.failReport(e);
  }
  if(this.frame!==f)return this.active?this.snapshot():{usb:'disconnected',board:{}};
  this.readMs=Date.now()-start;
  try{this.acceptReport(report,f);return this.snapshot();}
  catch(e){return this.failReport(e);}
 }
 failReport(e){
  this.trace('report_failed',fault(e));this.clear();this.notice(e.message);
  return {usb:'error',board:{},board_age:null,error:e.message};
 }
 request(path,b){
  if(path==='/api/action'&&b?.action==='heartbeat'&&this.board?.battery_valid===false&&this.board.gimbal!=='connected')return;
  if(path==='/api/action'&&b?.action==='heartbeat'&&this.board?.head_pan_test&&this.board.battery_valid===false&&!this.commands?.holds['/api/joystick']&&!this.board.gimbal_moving)return;
  if(b?.kind==='configure')throw Error('Connect USB to change wheel calibration.');
  const attempt=this.history?.current;
  return this.commands.request(path,b).catch(e=>{
   if(attempt&&attempt===this.history?.current)try{this.history.rejected(this,path,b,e);}catch{/* Preserve the control error. */}
   throw e;
  });
 }
}
