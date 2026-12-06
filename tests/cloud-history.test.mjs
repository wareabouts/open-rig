import test from 'node:test';
import assert from 'node:assert/strict';
import {CloudHistory,fault} from '../hosting/cloud-history.mjs';
import {CloudLink} from '../hosting/cloud-link.mjs';
const store=()=>Object.assign(Object.create({getItem(k){return this[k]??null;},setItem(k,v){this[k]=v;},removeItem(k){delete this[k];}}),{});
const id='A'.repeat(28),ctx=()=>({live:false,online:true,focus:true,hidden:false,dialog:true});
test('diagnostic transitions survive reload and upload after network recovery without credentials or commands',async()=>{
 const storage=store(),writes=[];let time=1e12,down=true;
 const sink=async(...a)=>{if(down)throw Error('Failed to fetch');writes.push(a);};
 const hist=new CloudHistory(storage,sink,ctx,()=>time);hist.start(id);
 const link={board:{cloud_time:time,cloud_boot:'secret-a',cloud_session:'secret-b',last_stop:'bad private value',wifi_connected:true},frame:{seq:2,session:'secret-b'},fresh:true};
 hist.record(link,'connect_requested');time+=200;link.fresh=false;hist.record(link,'observed','',false);hist.record(link,'observed','',false);hist.record(link,'disconnect_requested','feedback_timeout');
 assert.equal(hist.current.rows.length,3);assert.equal(hist.current.rows[1].fresh,false);
 await hist.sync();assert.equal(hist.syncError,'network_error');down=false;
 const reloaded=new CloudHistory(storage,sink,ctx,()=>time);await reloaded.sync();await reloaded.sync();
 assert.equal(writes.length,1);assert.equal(writes[0][0],'rigDiagnostics/'+id+'/0');assert.doesNotMatch(JSON.stringify(writes),/secret-|private value/);
 assert.equal(reloaded.attempts()[0].saved,3);assert.equal(JSON.parse(writes[0][2].events).at(-1).reason,'feedback_timeout');
});
test('bounded history retains the start and end and fits the production size cap',()=>{
 const h=new CloudHistory(store(),()=>{},ctx);h.start(id);
 const link={board:{}};h.record(link,'connect_requested');for(let i=0;i<140;i++)h.record(link,'observed');
 h.record(link,'bye_delivered');assert.equal(h.current.rows.length,96);assert.equal(h.current.rows[0].event,'connect_requested');assert.equal(h.current.rows.at(-1).event,'bye_delivered');assert(JSON.stringify(h.current.rows).length<65536);
});
test('missing reports and failed claim writes save the failing step',async()=>{
 const link=new CloudLink(()=>false,()=>{},async(p,m)=>{if(m)throw Error('Access denied');return {board:{uptime_ms:1000,cloud_time:Date.now(),cloud_boot:'boot'}};});
 link.history=new CloudHistory(store(),()=>{},ctx);await assert.rejects(link.connect(id));
 assert(link.history.current.rows.some(r=>r.event==='control_write_failed'&&r.reason==='access_denied'));
 assert.equal(fault(Error('Rig did not acknowledge this controller.')),'ack_timeout');
 link.history=null;
});

test('records the close reason before BYE and samples the rig twice after close without writing controls',async()=>{
 const timers=[],saved=globalThis.setTimeout,requests=[];
 const board={cloud_boot:'test',cloud_time:Date.now(),uptime_ms:8000,wifi_connected:true};
 const link=new CloudLink(()=>false,()=>{},async(p,m,b)=>{requests.push([p,m,b]);return m?null:{at:Date.now(),board};});
 link.history=new CloudHistory(store(),()=>{},ctx);
 try{
  await link.connect(id);
  globalThis.setTimeout=(f,t)=>(timers.push([t,f]),0);
  await link.close('No fresh rig feedback for 3.5 seconds.');
  assert.deepEqual(timers.map(t=>t[0]),[1200,5000]);const count=requests.length;
  for(const [,f] of timers)await f();
  assert(requests.slice(count).every(([p,m])=>p.endsWith('/report')&&!m));assert.equal(requests.length,count+2);
  const rows=link.history.current.rows;assert.deepEqual(rows.slice(-5).map(r=>r.event),['disconnect_requested','bye_delivered','closed','after_disconnect','after_disconnect']);
  assert.equal(rows.at(-5).reason,'feedback_timeout');
 }finally{globalThis.setTimeout=saved;link.clear();}
});
test('disconnect is visibly distinct from the panel close control',async()=>{
 const {readFile}=await import('node:fs/promises');const panel=await readFile(new URL('../hosting/cloud-panel.mjs',import.meta.url),'utf8');
 assert.match(panel,/<button data-cloud-disconnect hidden>Disconnect cloud<\/button>/);
 assert.doesNotMatch(panel,/\bdata-close\b/);
});

test('firmware transport timings and late events fit Firebase even across a noisy long session',()=>{
 let now=1e12;
 const h=new CloudHistory(store(),()=>{},ctx,()=>now);h.start(id);
 const board={cloud_get_ms:[345,6734],cloud_put_ms:[262,2345],cloud_gap_ms:[800,9234],cloud_late:[8,6],cloud_late_age:[2733,966],cloud_io_status:[200,-1],cloud_io_errors:[5,1],cloud_io_idf:[0,10],cloud_io_errno:[0,60],cloud_seq_gap:3,cloud_slow_presence:4};
 const link={board};h.record(link,'connect_requested');
 now+=200;board.cloud_late=[9,6];h.record(link,'observed','',false);
 assert.equal(h.current.rows.length,2);
 assert.deepEqual(h.current.rows.at(-1).late,[9,6]);assert.deepEqual(h.current.rows.at(-1).getMs,[345,6734]);assert.deepEqual(h.current.rows.at(-1).ioStatus,[200,-1]);assert.deepEqual(h.current.rows.at(-1).ioIdf,[0,10]);assert.deepEqual(h.current.rows.at(-1).ioErrno,[0,60]);
 for(let i=0;i<160;i++){now+=200;h.record(link,'observed');}
 assert.ok(JSON.stringify(h.current.rows).length<=65536);assert.equal(h.current.rows[0].event,'connect_requested');assert.equal(h.current.rows.at(-1).at,now);
});

test('cloud history records the actual accepted Firebase gesture separately from gimbal feedback and denied input',async()=>{
 const supplied='do-not-log-this-gesture',board={cloud_time:Date.now(),cloud_boot:'boot-secret',uptime_ms:1000,
  armed:false,battery_valid:false,gimbal:'connected',gimbal_status_fresh:true,hold_id:0,stop_button_pressed:false,
  cloud_rx:[4,7,315],pan_test:[1,1,1,1,100],head_ok:[2,3,4,5,2,8,17,320],head_rej:[2,2,4,8,19,530],head_ble:[7,9,0,530],head_stop:[0,0,0],output_pan:-23,output_tilt:0,gimbal_angle_age_ms:110,gimbal_encoder_deg:[-2.4,1.2,0],alloc_fails:2,largest_heap_block:12000};
 const link=new CloudLink(()=>true,()=>{},async(p,m)=>m?null:{at:Date.now(),board});
 link.history=new CloudHistory(store(),()=>{},ctx);
 try{
  await link.connect(id);board.cloud_session=link.frame.session;board.cloud_owner=true;await link.status();
  await link.request('/api/joystick',{kind:'start',gesture:supplied,acceleration_ms:500,deceleration_ms:100,max_speed:50});
  for(let i=1;i<=15;i++)await link.request('/api/joystick',{kind:'update',gesture:supplied,sequence:i,pan:-22,tilt:0});
  await link.request('/api/joystick',{kind:'end',gesture:supplied,smooth:true});
  await assert.rejects(link.request('/api/base',{kind:'start',mode:'drive',gesture:supplied}));
  const rows=link.history.current.rows,entries=rows.filter(r=>r.event==='input_written');
  assert.deepEqual(entries.map(r=>r.reason),['head_start','head_update','head_end']);
  assert.deepEqual(entries.map(r=>r.controlOrder),[2,3,18]);assert.ok(entries.every(r=>r.packetSeq>0));
  assert.equal(entries[1].holdId,1);assert.equal(entries[1].updateSeq,1);assert.deepEqual(rows.at(-1).head_ok,board.head_ok);assert.deepEqual(rows.at(-1).head_rej,board.head_rej);assert.deepEqual(rows.at(-1).cloud_rx,board.cloud_rx);assert.deepEqual(rows.at(-1).pan_test,board.pan_test);
  assert.equal(rows.at(-1).event,'input_failed');assert.equal(rows.at(-1).reason,'base_power_or_arm');
  assert.equal(rows.at(-1).input,'base_start');assert.equal(rows.at(-1).battery,false);
  assert.equal(rows.at(-1).headFresh,true);assert.deepEqual(rows.at(-1).output,[-23,0]);assert.equal(rows.at(-1).heapBlock,12000);
  assert.doesNotMatch(JSON.stringify(rows),/do-not-log|boot-secret|JSTART|cloud_session/);
 }finally{link.clear();}
});

test('a rejected database write cannot appear as a written input',async()=>{
 let fail=false;const board={cloud_time:Date.now(),cloud_boot:'boot',uptime_ms:1000,hold_id:0};
 const link=new CloudLink(()=>true,()=>{},async(p,m)=>{if(m&&fail)throw Error('offline credential-secret');return {board};});
 link.history=new CloudHistory(store(),()=>{},ctx);
 try{
  await link.connect(id);board.cloud_session=link.frame.session;board.cloud_owner=true;await link.status();
  fail=true;await assert.rejects(link.request('/api/joystick',{kind:'start',gesture:'private',acceleration_ms:0,deceleration_ms:0,max_speed:20}));
  const rows=link.history.current.rows;
  assert(!rows.some(r=>r.event==='input_written'));
  assert(rows.some(r=>r.event==='input_failed'&&r.input==='head_start'&&r.reason==='network_error'));
  assert.doesNotMatch(JSON.stringify(rows),/credential-secret/);
 }finally{link.clear();}
});

test('bounded pan diagnostics distinguish write receipt, device receipt, and rejection without retaining raw commands',()=>{
 const h=new CloudHistory(store(),()=>{},ctx,()=>100000);h.start(id);const link={board:{pan_test:[1,1,1,1,900],cloud_rx:[3,5,899]}};
 h.written(link,{seq:4,events:'1,910,PAN_LEFT|2,912,PRESENT'});h.written(link,{seq:5,events:'1,910,PAN_LEFT|3,920,PRESENT'});
 h.rejected(link,'/api/action',{action:'pan_right'},new Error('credential-secret'));
 assert.deepEqual(h.current.rows.map(r=>[r.event,r.reason]),[['input_written','pan_test_left'],['input_failed','other']]);
 assert.equal(h.current.rows[1].input,'pan_test_right');assert.deepEqual(h.current.rows[1].pan_test,[1,1,1,1,900]);
 assert.doesNotMatch(JSON.stringify(h.current.rows),/credential-secret|PAN_LEFT/);
});

test('routine screen refreshes cannot evict the only pan receipt or the preceding write error',()=>{
 const h=new CloudHistory(store(),()=>{},ctx);h.start(id);
 const l={board:{}};h.record(l,'connect_requested');h.record(l,'input_written','pan_test_right');h.record(l,'idle_presence_failed','http_401');
 for(let i=0;i<170;i++)h.record(l,i%2?'observed':'screen');
 assert.deepEqual(h.current.rows.slice(0,3).map(r=>r.event),['connect_requested','input_written','idle_presence_failed']);
 assert.equal(fault('Cloud control expired'),'rig_timeout');
 assert.equal(fault('Control expired. Release and press again.'),'gesture_expired');
});
test('ordinary head input history accepts only typed direction, edge and eligibility fields',()=>{
 const h=new CloudHistory(store(),()=>{},ctx,()=>1000);h.start(id);const link={board:{}};
 h.headEdge(link,'keyboard','right','down','wait_report',998);
 h.headEdge(link,'keyboard','right','up','ready',999);
 for(const bad of [['free-text','right','down','ready',1000],['keyboard','private','up','ready',1000],['key','left','password','ready',1000],['keyboard','left','down','arbitrary message',1000],['keyboard','left','up','ready',Infinity]])h.headEdge(link,...bad);
 assert.deepEqual(h.current.rows.map(r=>[r.event,r.edgeSource,r.direction,r.edge,r.reason,r.edgeAt]),[
  ['head_input_edge','keyboard','right','down','wait_report',998],['head_input_edge','keyboard','right','up','ready',999]
 ]);
 assert.doesNotMatch(JSON.stringify(h.current.rows),/private|password|free-text|arbitrary/);
});
test('socket history distinguishes a delayed acknowledgement from an incomplete telemetry write',()=>{
 const h=new CloudHistory(store(),()=>{},ctx);h.start(id);
 const b={cloud_ws:[1,4,177,75,12],cloud_ws_ack:[1,1,2708,0,0],cloud_ws_tx:[0,0,0,0,0],cloud_ws_write_rc:[-1,35],cloud_ws_frame:['never copy untyped protocol data']};
 h.record({board:b},'observed');const r=h.current.rows.at(-1);
 assert.deepEqual(r.cloud_ws_ack,b.cloud_ws_ack);assert.deepEqual(r.cloud_ws_write_rc,[-1,35]);assert.equal(r.cloud_ws_frame,undefined);
});
