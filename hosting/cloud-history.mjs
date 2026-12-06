// Browser-side evidence. Never persist whole board reports, commands, credentials
// or exception text. Writes use a separate RTDB branch and never block control.
const prefix='openrig.cloud-history.1.';
const maxRows=96,maxAttempts=16,maxEventChars=65536;
const n=v=>Number.isFinite(v)?Math.round(v):null;
export function fault(e){
 if(Number.isInteger(e?.status)&&e.status>=400&&e.status<=599)return 'http_'+e.status;
 const s=String(e?.message??e??'');
 for(const [re,tag] of [[/base unavailable|no battery/i,'base_power_or_arm'],[/rig feedback delayed/i,'stale_feedback'],[/home screen/i,'rig_not_ready'],[/select live base/i,'live_not_selected'],[/cloud control expired/i,'rig_timeout'],[/control state changed|control expired/i,'gesture_expired'],[/joystick blocked|move blocked/i,'head_blocked'],[/joystick updates expired/i,'head_update_expired'],[/bluetooth disconnected/i,'head_disconnected'],[/motion write failed|stop delivery failed/i,'head_write_failed'],[/heartbeat lost/i,'heartbeat_timeout'],[/cloud disconnected/i,'cloud_release'],[/stopped.*release/i,'stop_requested'],[/usb command/i,'usb_input'],[/fresh rig feedback/i,'feedback_timeout'],[/hidden/i,'tab_hidden'],[/acknowledge/i,'ack_timeout'],[/recent rig report/i,'no_recent_report'],[/access denied/i,'access_denied'],[/restarted/i,'boot_changed'],[/timestamp/i,'invalid_timestamp'],[/released cloud/i,'ownership_lost'],[/timeout|timed out/i,'request_timeout'],[/fetch|network|offline/i,'network_error'],[/Request failed \((\d{3})\)/i,'http_error']])if(re.test(s))return tag;
 return s?'other':'none';
}
function timings(board){
 const out={};
 const pairs={getMs:'cloud_get_ms',putMs:'cloud_put_ms',gapMs:'cloud_gap_ms',reportGapMs:'cloud_report_gap_ms',uploadAge:'cloud_upload_age',late:'cloud_late',lateAge:'cloud_late_age',ioErrors:'cloud_io_errors',ioStatus:'cloud_io_status',ioIdf:'cloud_io_idf',ioErrno:'cloud_io_errno'};
 for(const [key,field] of Object.entries(pairs)){
  const pair=board[field];
  if(Array.isArray(pair)&&pair.length===2&&pair.every(Number.isFinite))out[key]=pair.map(n);
 }
 if(Number.isFinite(board.cloud_seq_gap))out.seqGap=n(board.cloud_seq_gap);
 if(Number.isFinite(board.cloud_slow_presence))out.slowPresence=n(board.cloud_slow_presence);
 return out;
}
// Keep the wire evidence small and typed. Never copy free-form firmware errors or identifiers.
function rigEvidence(b){
 const out={};
 for(const [key,field] of Object.entries({battery:'battery_valid',headFresh:'gimbal_status_fresh',headStopping:'gimbal_stopping',teach:'teach_active',menu:'menu_open',stopButton:'stop_button_pressed'})){
  if(typeof b[field]==='boolean')out[key]=b[field];
 }
 for(const [key,field] of Object.entries({headAge:'gimbal_status_age_ms',angleAge:'gimbal_angle_age_ms',headReplies:'gimbal_status_count',rejected:'rejected_commands',allocFails:'alloc_fails',heapBlock:'largest_heap_block',authGen:'cloud_auth_gen'})){
  if(Number.isFinite(b[field]))out[key]=n(b[field]);
 }
 for(const [field,length] of [['head_ok',8],['head_rej',6],['head_ble',4],['head_stop',3],['cloud_rx',3],['pan_test',5],['cloud_ws',5],['cloud_ws_ack',5],['cloud_ws_tx',5],['cloud_ws_frame',11]]){
  const xs=b[field];
  if(Array.isArray(xs)&&xs.length===length&&xs.every(x=>Number.isInteger(x)&&x>=0&&x<=0xffffffff))out[field]=[...xs];
 }
 if(Array.isArray(b.cloud_ws_write_rc)&&b.cloud_ws_write_rc.length===2&&b.cloud_ws_write_rc.every(x=>Number.isInteger(x)&&x>=-2147483648&&x<=2147483647))out.cloud_ws_write_rc=[...b.cloud_ws_write_rc];
 if(['connected','disconnected','scanning','connecting','disconnecting','error'].includes(b.gimbal))out.headState=b.gimbal;
 if(b.gimbal_error)out.headFault=fault(b.gimbal_error);
 if(Number.isFinite(b.output_pan)&&Number.isFinite(b.output_tilt))out.output=[n(b.output_pan),n(b.output_tilt)];
 if(Array.isArray(b.gimbal_encoder_deg)&&b.gimbal_encoder_deg.length===3&&b.gimbal_encoder_deg.every(Number.isFinite))
  out.angles=b.gimbal_encoder_deg.map(x=>Math.round(10*x)/10);
 return out;
}
const verbLabels=new Map(Object.entries({BSTART:'base_start',B:'base_update',BRELEASE:'base_end',BEND:'base_end',
 PAN_LEFT:'pan_test_left',PAN_RIGHT:'pan_test_right',JSTART:'head_start',J:'head_update',JEND:'head_end',JSTOP:'head_stop',STOP:'all_stop',CONNECT:'head_connect',DISCONNECT:'head_disconnect'}));
function requestLabel(path,b){
 if(path==='/api/action')return ({pan_left:'pan_test_left',pan_right:'pan_test_right',stop:'all_stop',connect_gimbal:'head_connect',disconnect_gimbal:'head_disconnect'})[b?.action]||null;
 if(!['/api/base','/api/joystick'].includes(path)||!['start','update','end','stop'].includes(b?.kind))return null;
 return (path==='/api/base'?'base_':'head_')+b.kind;
}
export function sample(link,ctx,now=Date.now()){
 const b=link.board||{},age=n(now-b.cloud_time);
 return {age,beats:n(link.heartbeats),beatAge:n(now-link.lastBeatAt),boot:n(b.boot_id),up:n(b.uptime_ms),stop:n(b.stop_count),why:fault(b.last_stop),armed:!!b.armed,base:!!b.moving,head:!!b.gimbal_moving,
  wifi:!!b.wifi_connected,rssi:n(b.wifi_rssi_dbm),http:n(b.cloud_http),tls:n(b.cloud_tls),owned:!!b.cloud_owner,mine:!!link.frame&&b.cloud_session===link.frame.session,
  ready:!!link.confirmed,fresh:!!link.fresh,stream:!!link.streaming,seq:n(link.frame?.seq),serverAge:n(now-link.reportAt),writeMs:n(link.writeMs),readMs:n(link.readMs),...timings(b),...rigEvidence(b),...ctx};
}
export class CloudHistory{
 constructor(storage,write,context,clock=Date.now){this.storage=storage;this.write=write;this.context=context;this.clock=clock;this.current=null;this.pending=false;this.changed=()=>{};}
 attempts(){
  try{return Object.keys(this.storage).filter(k=>k.startsWith(prefix)).map(k=>JSON.parse(this.storage.getItem(k))).filter(a=>a?.id&&Array.isArray(a.rows)).sort((a,b)=>b.started-a.started);}
  catch{return [];}
 }
 start(unit){if(!/^[A-Za-z0-9]{20,36}$/.test(unit))return;
  const id=crypto.randomUUID(),started=this.clock(),recent=this.attempts(),last=recent.find(a=>a.unit===unit);
  this.current={unit,id,slot:((last?.slot??-1)+1)%32,started,rows:[],version:0,saved:0};this.lastKey='';this.lastAt=0;this.writtenOrder=0;this.sampled=new Map();
  for(const a of recent.slice(maxAttempts-1))try{this.storage.removeItem(prefix+a.id);}catch{}
 }
 // Log a receipt only after Firebase accepts the exact packet. This does not acknowledge firmware dispatch.
 written(link,packet){
  if(!this.current)return;
  for(const row of packet.events.split('|')){
   const [orderText,tickText,command]=row.split(','),order=Number(orderText);
   if(!Number.isSafeInteger(order)||order<=this.writtenOrder)continue;
   this.writtenOrder=order;
   const [verb,...args]=command.split(' '),label=verbLabels.get(verb);
   if(!label)continue;
   if(label.endsWith('_start'))this.sampled.delete(label.replace('_start','_update'));
   if(label.endsWith('_update')&&!this.allowSample(label,1000))continue;
   const details={packetSeq:packet.seq,controlOrder:order,issueTick:Number(tickText)};
   const idIndex=verb.startsWith('B')?1:0;
   if(['BSTART','B','BRELEASE','BEND','JSTART','J','JEND'].includes(verb)&&/^\d{1,10}$/.test(args[idIndex]))details.holdId=Number(args[idIndex]);
   if((verb==='B'||verb==='J')&&/^\d{1,10}$/.test(args[idIndex+1]))details.updateSeq=Number(args[idIndex+1]);
   this.record(link,'input_written',label,true,details);
  }
 }
 headEdge(link,source,direction,edge,gate,edgeAt){
  if(!['keyboard','pointer'].includes(source)||!['left','right','up','down'].includes(direction)||
     !['down','up','cancel'].includes(edge)||!['inactive','physical_stop','menu_open','teaching','head_disconnected','head_feedback_old','no_control','head_settling','ready','wait_report','stale_report'].includes(gate)||
     !Number.isSafeInteger(edgeAt)||edgeAt<0||edgeAt>this.clock()+1000)return;
  this.record(link,'head_input_edge',gate,true,{edgeAt,edgeSource:source,direction,edge});
 }
 allowSample(key,ms){
  const now=this.clock();if(now-(this.sampled.get(key)??-Infinity)<ms)return false;
  this.sampled.set(key,now);return true;
 }
 rejected(link,path,b,error){
  const input=requestLabel(path,b),reason=fault(error);
  if(typeof input==='string'&&this.current&&this.allowSample('failed/'+input+'/'+reason,2000))
   this.record(link,'input_failed',reason,true,{input});
 }
 record(link,event,reason='',force=true,extra={}){
  const a=this.current;if(!a)return;
  const at=this.clock(),v=sample(link,this.context(),at),key=[v.boot,v.stop,v.armed,v.base,v.head,v.wifi,v.owned,v.mine,v.ready,v.fresh,v.stream,v.hidden,v.focus,v.dialog,v.live,v.online,v.chip,v.drive,v.source,v.panEnabled,v.panTestEnabled,v.late,v.ioErrors,v.battery,v.headState,v.headFresh,v.headFault,v.headStopping,v.teach,v.menu,v.stopButton,v.allocFails,v.rejected,v.head_rej?.[0],v.head_stop?.[0],v.head_ble?.[2],v.pan_test?.[0]].join('/');
  if(!force&&key===this.lastKey&&at-this.lastAt<2000)return;
  this.lastKey=key;this.lastAt=at;
  a.rows.push({at,event,reason,...v,...extra});
  const evict=()=>{const index=a.rows.findIndex((r,i)=>i>0&&i<a.rows.length-1&&['screen','observed'].includes(r.event));return a.rows.splice(index>0?index:1,1)[0];};
  if(a.rows.length>maxRows)evict();
  let chars=JSON.stringify(a.rows).length;
  while(chars>maxEventChars&&a.rows.length>2)chars-=JSON.stringify(evict()).length+1;
  a.version++;try{this.storage.setItem(prefix+a.id,JSON.stringify(a));}catch{}
  this.changed();
 }
 async sync(){
  if(this.pending)return;this.pending=true;
  try{
   let failed=false;for(const a of this.attempts().reverse()){
    if(a.saved===a.version)continue;
    const value={started:a.started,attempt:a.id,events:JSON.stringify(a.rows)};
    try{await this.write('rigDiagnostics/'+a.unit+'/'+a.slot,'PUT',value);}
    catch(e){this.syncError=fault(e);failed=true;continue;}
    const latest=JSON.parse(this.storage.getItem(prefix+a.id)||'null');
    if(latest){latest.saved=a.version;this.storage.setItem(prefix+a.id,JSON.stringify(latest));if(this.current?.id===a.id)this.current.saved=a.version;}
   }
   if(!failed)this.syncError='';
  }catch(e){this.syncError=fault(e);}finally{this.pending=false;this.changed();}
 }
}
