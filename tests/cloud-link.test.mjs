import test from 'node:test';
import assert from 'node:assert/strict';
import {CloudLink,InputFrame} from '../hosting/cloud-link.mjs';
import {Commands} from '../hosting/commands.mjs';

test('each axis keeps its own gesture lease and issue time; releases supersede queued movement',async()=>{
 const f=new InputFrame('rig','boot');let tick=90;
 const rig={fresh:true,board:{armed:true,battery_valid:true,hold_id:0,arm_id:17},send:line=>f.set(line,tick++)};
 const cmd=new Commands(rig,()=>true);f.set('SESSION',tick++);
 await cmd.request('/api/action',{action:'heartbeat'});
 await cmd.request('/api/base',{kind:'start',gesture:'a',arm_id:17,mode:'drive',start_ms:100,release_ms:200,speed:500});
 await cmd.request('/api/base',{kind:'update',gesture:'a',sequence:1,left:120,right:140});
 await cmd.request('/api/joystick',{kind:'start',gesture:'g',acceleration_ms:100,deceleration_ms:200,max_speed:50});
 await cmd.request('/api/joystick',{kind:'update',gesture:'g',sequence:1,pan:12,tilt:-5});
 const initial=f.packet(123).events;assert.match(initial,/BSTART 17 1 1 100 200 500/);assert.match(initial,/J 2 1 12 -5/);
 const saved=initial.split('|').find(s=>s.includes('B 17 '));await cmd.request('/api/action',{action:'heartbeat'});assert(f.packet(124).events.includes(saved));
 await cmd.request('/api/base',{kind:'end',gesture:'a',smooth:true});const release=f.packet(125).events;assert.match(release,/BRELEASE 17 1/);assert(!release.includes('BSTART')&&!release.includes('B 17'));
 await cmd.request('/api/action',{action:'stop'});assert.match(f.packet(126).events,/^\d+,\d+,STOP$/);
});
test('an old report or a missing rig never establishes control',async()=>{
 const link=new CloudLink(()=>true,()=>{},async()=>({board:{cloud_time:0}}));await assert.rejects(link.connect('A'.repeat(28)),/recent rig report/);assert(!link.active);
});
test('another browser cannot grant itself control by merely reading telemetry',async()=>{
 const board={cloud_time:Date.now(),cloud_boot:'1'.repeat(16),uptime_ms:30000,cloud_owner:true,cloud_session:'another tab'};
 const writes=[],link=new CloudLink(()=>true,()=>{},async(path,method,body)=>{if(method){writes.push(body);return;}return {board};});
 await link.connect('A'.repeat(28));try{
  assert.equal((await link.status()).usb,'connecting');assert.throws(()=>link.send('HEARTBEAT'));
  board.cloud_session=writes[0].session;assert.equal((await link.status()).usb,'connected');
  board.cloud_owner=false;assert.equal((await link.status()).usb,'error');assert(!link.active);
 }finally{link.clear();}
});
test('developer simulation runs the cloud handshake and both axes with no network or credentials',async()=>{
 const {db}=await import('../tools/cloud-dev-auth.mjs');const id=Object.keys(await db('rigRegistry'))[0];
 const link=new CloudLink(()=>true,()=>{},db);
 try{
  await link.connect(id);assert.equal((await link.status()).usb,'connected');
  await link.send('CONNECT');await link.send('HEARTBEAT');await link.status();
  await link.request('/api/base',{kind:'start',gesture:'b',arm_id:1,mode:'drive',speed:400,start_ms:200,release_ms:200});
  await link.request('/api/base',{kind:'update',gesture:'b',sequence:1,left:200,right:240});
  await link.request('/api/joystick',{kind:'start',gesture:'j',acceleration_ms:100,deceleration_ms:100,max_speed:50});
  await link.request('/api/joystick',{kind:'update',gesture:'j',sequence:1,pan:10,tilt:15});
  assert((await link.status()).board.moving&&link.board.gimbal_moving);
  await link.request('/api/action',{action:'stop'});await link.status();assert(!link.board.moving&&!link.board.gimbal_moving);
  await link.close();assert(!link.active);
 }finally{link.clear();}
});
test('two UI polls share a single telemetry read and cannot reorder the session acknowledgement',async()=>{
 let done,reads=0;const board={cloud_boot:'11',cloud_time:Date.now(),uptime_ms:200};
 const l=new CloudLink(()=>true,()=>{},()=>{reads++;return new Promise(r=>done=r);});l.frame=new InputFrame('ab','11');
 const a=l.status(),b=l.status();assert.equal(reads,1);done({board});assert.deepEqual(await a,await b);l.clear();
});

test('server-pushed rig reports update the session without waiting for a UI poll',async()=>{
 const sessionBoard={cloud_time:Date.now(),cloud_boot:'boot',uptime_ms:12000};
 let emit,reads=0,closed=0;const messages=[];
 const link=new CloudLink(()=>false,t=>messages.push(t),async(path,method)=>{
  if(method)return;reads++;return {board:sessionBoard};
 },(path,receive)=>{emit=receive;return ()=>closed++;});
 try{
  await link.connect('A'.repeat(28));
  const board={...sessionBoard,cloud_owner:true,cloud_session:link.frame.session,uptime_ms:12300};
  emit({board});assert.equal(link.confirmed,true);assert.equal((await link.status()).board.uptime_ms,12300);assert.equal(reads,1);
  emit({board:{...board,uptime_ms:12200,cloud_owner:false}});assert.equal(link.confirmed,true);
  emit({board:{...board,uptime_ms:13000,cloud_owner:false,last_stop:'Cloud control expired'}});
  assert.equal(link.active,false);assert.match(messages.at(-1),/expired/);assert.equal(closed,1);
  emit({board});assert.equal(link.active,false);
 }finally{link.clear();}
});

test('loss of telemetry stream falls back to fresh reads without sending a new command',async()=>{
 let reads=0,writes=0,push,offline;
 const board={cloud_time:Date.now(),cloud_boot:'one',uptime_ms:1000};
 const link=new CloudLink(()=>false,()=>{},async(path,method)=>{if(method){writes++;return;}reads++;return {board};},
  (_,next,fallBack)=>{push=next;offline=fallBack;return ()=>{};});
 try{
  await link.connect('B'.repeat(28));push({board});await link.status();assert.equal(reads,1);
  offline();await link.status();assert.equal(reads,2);assert.equal(writes,1);assert.equal(link.confirmed,false);
 }finally{link.clear();}
});

test('a quiet connection can wait for reports while driving still expires promptly',async()=>{
 const si=globalThis.setInterval,ci=globalThis.clearInterval,doc=globalThis.document;
 let interval,live=false,notices=[];const board={cloud_time:Date.now(),cloud_boot:'same',uptime_ms:1000,armed:false,moving:false,gimbal_moving:false};
 const link=new CloudLink(()=>live,t=>notices.push(t),async(path,method)=>method?undefined:{board});
 try{
  globalThis.document={hidden:false};globalThis.setInterval=fn=>(interval=fn,1);globalThis.clearInterval=()=>{};
  await link.connect('R'.repeat(28));board.cloud_owner=true;board.cloud_session=link.frame.session;await link.status();
  board.cloud_time=Date.now()-7600;interval();await link.writing;
  assert(link.active);assert.equal(link.fresh,false);assert.throws(()=>link.send('B 1 2 3 4 5'),/delayed/);
  live=true;interval();await link.writing;assert(link.active,"A workspace change alone must preserve an idle owner");
  board.gimbal_moving=true;interval();await new Promise(resolve=>setImmediate(resolve));
  assert(!link.active);assert.match(notices.at(-1),/1.8 seconds/);
 }finally{link.clear();globalThis.setInterval=si;globalThis.clearInterval=ci;if(doc===undefined)delete globalThis.document;else globalThis.document=doc;}
});

test('the idle reservation still expires at fifteen seconds without feedback',async()=>{
 const si=globalThis.setInterval,ci=globalThis.clearInterval,doc=globalThis.document;
 let tick;const board={cloud_time:Date.now(),cloud_boot:'boot',uptime_ms:8000,armed:false,moving:false,gimbal_moving:false};
 const link=new CloudLink(()=>false,()=>{},async(_,method)=>method?undefined:{board});
 try{
  globalThis.document={hidden:false};globalThis.setInterval=fn=>(tick=fn,1);globalThis.clearInterval=()=>{};
  await link.connect('A'.repeat(28));board.cloud_owner=true;board.cloud_session=link.frame.session;await link.status();
  board.cloud_time=Date.now()-15050;tick();await new Promise(r=>setImmediate(r));assert(!link.active);
 }finally{link.clear();globalThis.setInterval=si;globalThis.clearInterval=ci;if(doc===undefined)delete globalThis.document;else globalThis.document=doc;}
});

test('a failed snapshot leaves a fresher pushed acknowledgement intact but an auth error ends it',async()=>{
 const boot={cloud_time:Date.now(),cloud_boot:'boot',uptime_ms:1000};
 let receive,rejectRead,initial=true;
 const link=new CloudLink(()=>false,()=>{},(p,m)=>{
  if(m)return Promise.resolve();
  if(initial){initial=false;return Promise.resolve({board:boot});}
  return new Promise((_,reject)=>{rejectRead=reject;});
 },(_,push)=>{receive=push;return ()=>{};});
 try{
  await link.connect('A'.repeat(28));
  const snapshot=link.status();
  receive({board:{...boot,uptime_ms:1050,cloud_owner:true,cloud_session:link.frame.session}});
  rejectRead(new TypeError('Failed to fetch'));
  assert.equal((await snapshot).usb,'connected');assert(link.active);
  link.streaming=false;
  const denied=link.status();rejectRead(Object.assign(Error('Access denied'),{status:403}));
  assert.equal((await denied).usb,'error');assert(!link.active);
 }finally{link.clear();}
});

test('a failed PUT from a retired session cannot drop the next session or swallow its claim',async()=>{
 let oldFailure;
 const writes=[],board={cloud_time:Date.now(),cloud_boot:'b',uptime_ms:20000};
 const link=new CloudLink(()=>false,()=>{},(p,m,body)=>{
  if(!m)return Promise.resolve({board});
  writes.push(body);
  if(writes.length===2)return new Promise((_,reject)=>{oldFailure=reject;});
  return Promise.resolve();
 });
 try{
  await link.connect('A'.repeat(28));
  const old=link.close();
  link.clear();
  const reconnect=link.connect('A'.repeat(28));
  await new Promise(r=>setImmediate(r));
  oldFailure(new TypeError('Failed to fetch'));await assert.rejects(old);
  await reconnect;
  assert(link.active);assert.match(writes.at(-1).events,/SESSION$/);assert.notEqual(writes[0].session,writes.at(-1).session);
 }finally{link.clear();}
});

test('USB-only cloud control reserves the rig without arming an unpowered base; the gimbal retains heartbeats',async()=>{
 const {db}=await import('../tools/cloud-dev-auth.mjs');const unit=Object.keys(await db('rigRegistry'))[0];
 const link=new CloudLink(()=>true,()=>{},db);
 try{
  await link.connect(unit);await link.status();link.board={...link.board,battery_valid:false,gimbal:'disconnected'};
  await link.request('/api/action',{action:'heartbeat'});assert.equal(link.heartbeats,0);
  link.board.gimbal='connected';await link.request('/api/action',{action:'heartbeat'});assert.equal(link.heartbeats,1);
 }finally{link.clear();}
});

test('acknowledged writes release their UI caller while later presence writes are in flight',async()=>{
 const pending=[],received=[];
 const link=new CloudLink(()=>true,()=>{},(p,m,packet)=>{received.push(packet);return new Promise(r=>pending.push(r));});
 const f=new InputFrame('session-a','boot');link.frame=f;
 try{
  f.set('PRESENT',101);let ack=false;const first=link.flush().then(()=>{ack=true;});
  f.set('PRESENT',120);const second=link.flush();
  pending.shift()();await new Promise(r=>setImmediate(r));
  const firstSettled=ack;
  pending.shift()();await Promise.all([first,second]);
  assert(firstSettled);assert.equal(received.length,2);assert.deepEqual(received.map(x=>x.events),['1,101,PRESENT','2,120,PRESENT']);
 }finally{link.clear();}
});

test('idle presence stays slow in Live until a gesture or measured movement',async()=>{
 const si=globalThis.setInterval,ci=globalThis.clearInterval,doc=globalThis.document,clock=Date.now;
 let interval,now=100000,live=false,receive;const writes=[],notes=[];
 const board={cloud_boot:'boot',cloud_time:now,uptime_ms:10000,armed:false,moving:false,gimbal_moving:false};
 const link=new CloudLink(()=>live,t=>notes.push(t),async(_,method,body)=>{if(method)writes.push(body);else return {board};},(_,fn)=>{receive=fn;return ()=>{};});
 const step=async()=>{now+=190;interval();await link.writing;};
 try{
  Date.now=()=>now;globalThis.document={hidden:false};globalThis.setInterval=fn=>(interval=fn,1);globalThis.clearInterval=()=>{};
  await link.connect('Q'.repeat(28));await step();await step();assert.equal(writes.length,3);
  receive({board:{...board,cloud_time:now,cloud_owner:true,cloud_session:link.frame.session}});
  for(let i=0;i<12;i++)await step();
  assert.equal(writes.length,6);assert(link.active);assert(!link.fresh);assert.match(notes.at(-1),/waiting for rig feedback/i);
  receive({board:{...link.board,cloud_time:now,uptime_ms:13000}});assert.match(notes.at(-1),/feedback restored/i);
  live=true;await step();await step();assert.equal(writes.length,6);
  live=false;
  receive({board:{...link.board,gimbal_moving:true,cloud_time:now}});await step();assert.equal(writes.length,7);
  receive({board:{...link.board,gimbal_moving:false,cloud_time:now}});assert.equal(link.idleReservation(),false);
  now+=3300;assert.equal(link.idleReservation(),false);
  now+=800;assert.equal(link.idleReservation(),true);
 }finally{link.clear();Date.now=clock;globalThis.setInterval=si;globalThis.clearInterval=ci;if(doc===undefined)delete globalThis.document;else globalThis.document=doc;}
});

test('stale streamed feedback limits recovery GETs and each action still requires genuinely fresh telemetry',async()=>{
 let now=100000,reads=0,receive;const clock=Date.now;
 const board={cloud_time:now,cloud_boot:'boot',uptime_ms:10000};
 const link=new CloudLink(()=>false,()=>{},async(_,method)=>{if(method)return;reads++;return {board};},(_,fn)=>{receive=fn;return ()=>{};});
 try{
  Date.now=()=>now;await link.connect('Q'.repeat(28));board.cloud_owner=true;board.cloud_session=link.frame.session;receive({board});
  now+=600;for(let i=0;i<6;i++){await link.status();now+=180;}
  assert.equal(reads,2);assert.throws(()=>link.send('BSTART 1 1 1'),/delayed/);
  now+=600;await link.status();assert.equal(reads,3);
  receive({board:{...board,cloud_owner:false,last_stop:'Cloud control expired'}});
  assert(!link.active);
 }finally{link.clear();Date.now=clock;}
});

test('the simulator keeps a neutral claim between 760 ms pulses and expires it after an idle outage',async()=>{
 const {db}=await import('../tools/cloud-dev-auth.mjs?lease-test');const unit=Object.keys(await db('rigRegistry'))[0],path='rigLive/'+unit+'/';
 const clock=Date.now;let now=100000;
 try{
  Date.now=()=>now;const b=(await db(path+'report')).board;
  const f=new InputFrame('a'.repeat(24),b.cloud_boot);f.set('SESSION',b.uptime_ms);await db(path+'control','PUT',f.packet(now));
  now+=760;assert((await db(path+'report')).board.cloud_owner);
  now+=8001;assert(!(await db(path+'report')).board.cloud_owner);
 }finally{Date.now=clock;}
});

test('bounded left and right pan work in USB-only Live and fresh input is required',async()=>{
 const f=new InputFrame('s','b'),rig={board:{head_pan_test:true,battery_valid:false,armed:false,gimbal:'connected',gimbal_status_fresh:true},fresh:true,send:v=>f.set(v,89)};
 const c=new Commands(rig,()=>true);await c.request('/api/action',{action:'pan_left'});assert.match(f.packet(0).events,/PAN_LEFT$/);
 await c.request('/api/action',{action:'pan_right'});assert.match(f.packet(0).events,/^2,89,PAN_RIGHT$/);
 rig.fresh=false;await assert.rejects(c.request('/api/action',{action:'pan_right'}));rig.fresh=true;rig.board.battery_valid=true;
 await assert.rejects(c.request('/api/action',{action:'pan_right'}));f.set('JSTOP',95);assert(!f.packet(0).events.includes('PAN'));
});

test('focus changes leave a fresh idle head alone and an explicit stop keeps fast presence during settling',async()=>{
 const board={cloud_time:Date.now(),cloud_boot:'boot',uptime_ms:120,armed:false,moving:false,gimbal_moving:false};
 const writes=[],link=new CloudLink(()=>true,()=>{},async(p,method,b)=>method?writes.push(b):{board});
 try{
  await link.connect('R'.repeat(28));Object.assign(board,{cloud_owner:true,cloud_session:link.frame.session});await link.status();
  await link.pauseManual();assert.equal(writes.length,1);
  await link.request('/api/action',{action:'stop'});assert.match(writes.at(-1).events,/STOP$/);assert.equal(link.idleReservation(),false);
  link.lastMotionAt=-Infinity;board.gimbal_moving=true;await link.pauseManual();assert.match(writes.at(-1).events,/STOP$/);
 }finally{link.clear();}
});

test('one denied pure presence checks its owner, gates motion and retries only neutral with server time',async()=>{
 for(const sameOwner of [true,false]){
  const board={cloud_time:Date.now(),cloud_boot:'boot',uptime_ms:1300,armed:false,moving:false,gimbal_moving:false};
  let frame,fail=false;const writes=[];
  const l=new CloudLink(()=>true,()=>{},async(path,method,b)=>{
   if(method){writes.push(b);if(fail){fail=false;throw Object.assign(Error('denied'),{status:401});}frame=b;return;}
   return path.endsWith('control')?{session:sameOwner?frame.session:'other',boot:frame.boot}:{board};
  });
  try{
   await l.connect('R'.repeat(28));Object.assign(board,{cloud_owner:true,cloud_session:frame.session});await l.status();
   // A completed historical pan must not be delivered with a fresh envelope.
   l.frame.set('PAN_LEFT',1);l.frame.set('PRESENT',1300);fail=true;
   if(!sameOwner){await assert.rejects(l.flush());assert(!l.active);continue;}
   await l.flush();assert(l.active&&!l.fresh);assert.throws(()=>l.send('PAN_LEFT'),/delayed/);
   l.frame.set('PRESENT',1310);await l.flush();assert(l.fresh);
   assert.deepEqual(writes.at(-1).at,{'.sv':'timestamp'});assert.match(writes.at(-1).events,/^\d+,1310,PRESENT$/);
  }finally{l.clear();}
 }
});

test('USB-only head hold starts with a fresh heartbeat and first sample in the same Firebase write, then releases through delayed feedback',async()=>{
 const old=Date.now;let now=100000;Date.now=()=>now;
 const b={cloud_boot:'boot',cloud_time:now,uptime_ms:1000,battery_valid:false,armed:false,hold_id:0,gimbal:'connected',gimbal_status_fresh:true};
 const writes=[],l=new CloudLink(()=>true,()=>{},async(p,m,v)=>m?writes.push(v):{board:b});
 try{
  await l.connect('R'.repeat(28));b.cloud_owner=true;b.cloud_session=l.frame.session;await l.status();
  await l.request('/api/joystick',{kind:'start',gesture:'held',acceleration_ms:600,deceleration_ms:300,max_speed:75,initial_pan:-75,initial_tilt:0});
  assert.match(writes.at(-1).events,/HEARTBEAT\|\d+,1000,JSTART 1 600 300 75\|\d+,1000,J 1 1 -75 0$/);
  now+=230;await l.request('/api/action',{action:'heartbeat'});
  assert.match(writes.at(-1).events,/1000,HEARTBEAT\|\d+,1000,JSTART/);
  now+=190;await l.request('/api/joystick',{kind:'update',sequence:2,pan:-75,tilt:0,gesture:'held'});
  now+=110;const count=writes.length;
  await l.request('/api/joystick',{kind:'update',sequence:3,pan:-75,tilt:0,gesture:'held'});
  assert.equal(writes.length,count,'read-only gap cannot authorize another motion write');
  assert.equal(l.snapshot().usb,'connected');
  now+=75;l.acceptReport({at:now,board:{...b,cloud_time:now,uptime_ms:1605}},l.frame);
  await l.request('/api/joystick',{kind:'update',sequence:4,pan:-75,tilt:0,gesture:'held'});assert.match(writes.at(-1).events,/J 1 4 -75 0/);
  now+=510;await l.request('/api/joystick',{kind:'end',gesture:'held',smooth:true});
  assert.match(writes.at(-1).events,/JSTOP$/);assert.doesNotMatch(writes.at(-1).events,/JSTART|,J /);
  now+=300;l.acceptReport({at:now,board:{...b,cloud_time:now,uptime_ms:2415}},l.frame);
  await assert.rejects(l.request('/api/joystick',{kind:'update',sequence:5,pan:75,tilt:0,gesture:'held'}),/expired/);
 }finally{l.clear();Date.now=old;}
});
test('delayed write drops expired movement even across board uptime wrap and preserves stop',()=>{
 const f=new InputFrame('session','boot'),t=0xffffff00;
 f.headStart('JSTART 1 600 300 75','J 1 1 75 0',t);
 assert.match(f.packet(1,(t+649)>>>0).events,/JSTART/);
 assert.equal(f.packet(1,(t+651)>>>0).events,'');
 f.set('JSTOP',t);assert.match(f.packet(1,(t+651)>>>0).events,/JSTOP$/);
});
test('keyup overtakes a queued start while a separate Firebase PUT is in flight',async()=>{
 const b={cloud_boot:'boot',cloud_time:Date.now(),uptime_ms:1000,battery_valid:false,armed:false,hold_id:0,gimbal:'connected',gimbal_status_fresh:true};
 let unblock,delay=false;const writes=[],l=new CloudLink(()=>true,()=>{},async(p,m,v)=>{
  if(!m)return {board:b};writes.push(v);
  if(delay){delay=false;await new Promise(done=>unblock=done);}
 });
 try{
  await l.connect('R'.repeat(28));b.cloud_owner=true;b.cloud_session=l.frame.session;await l.status();
  delay=true;l.frame.set('PRESENT',l.tick());const prior=l.flush();
  const press=l.request('/api/joystick',{kind:'start',gesture:'x',acceleration_ms:600,deceleration_ms:300,max_speed:75,initial_pan:75,initial_tilt:0});
  const release=l.request('/api/joystick',{kind:'end',gesture:'x',smooth:true});
  unblock();await Promise.all([prior,press,release]);
  assert.match(writes.at(-1).events,/JEND 1$/);assert(!writes.some(p=>p.events.includes('JSTART')||p.events.includes(',J ')));
 }finally{l.clear();}
});
test('held samples coalesce while Firebase acknowledges a previous write and release replaces the queued input',async()=>{
 const b={cloud_boot:'boot',cloud_time:Date.now(),uptime_ms:1000,battery_valid:false,armed:false,hold_id:0,gimbal:'connected',gimbal_status_fresh:true};
 let unblock,delay=false;const writes=[],l=new CloudLink(()=>true,()=>{},async(p,m,v)=>{
  if(!m)return {board:b};writes.push(v);
  if(delay){delay=false;await new Promise(done=>unblock=done);}
 });
 try{
  await l.connect('R'.repeat(28));b.cloud_owner=true;b.cloud_session=l.frame.session;await l.status();
  delay=true;await l.request('/api/joystick',{kind:'start',gesture:'held',acceleration_ms:600,deceleration_ms:300,max_speed:75,initial_pan:-75,initial_tilt:0});
  await l.request('/api/joystick',{kind:'update',gesture:'held',sequence:2,pan:-75,tilt:0});
  const queued=l.frame.queued;
  for(let s=3;s<=7;s++)await l.request('/api/joystick',{kind:'update',gesture:'held',sequence:s,pan:-75,tilt:0});
  assert.equal(queued,l.frame.queued);assert.equal(writes.length,2);assert.match(l.frame.slots.get('J').line,/J 1 7 -75/);
  unblock();await queued;assert.match(writes.at(-1).events,/J 1 7 -75/);
  const hold=l.commands.holds['/api/joystick'];b.cloud_time=Date.now()-561;
  b.head_ok=[1,2,0,0,2,1,7,999];assert(l.continueHead(hold));
  await l.request('/api/joystick',{kind:'update',gesture:'held',sequence:8,pan:-75,tilt:0});assert.match(l.frame.slots.get('J').line,/J 1 8 -75/);
  b.head_stop=[1,9,1000];assert(!l.continueHead(hold));const n=writes.length;
  await l.request('/api/joystick',{kind:'update',gesture:'held',sequence:9,pan:-75,tilt:0});assert.equal(writes.length,n);
  await l.request('/api/joystick',{kind:'end',gesture:'held',smooth:true});assert.match(writes.at(-1).events,/JSTOP$/);assert(!writes.at(-1).events.includes('JSTART'));
 }finally{l.clear();}
});
