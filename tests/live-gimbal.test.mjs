import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';
function fixture(cloud=null,clock=Date,record=null){
 const elements=new Map(),calls=[],timers=[];
 const button={dataset:{gimbal:'left'},events:{},setPointerCapture(){},addEventListener(name,fn){this.events[name]=fn;}};
 const el=()=>({hidden:false,value:'20',textContent:'',append(){},querySelectorAll(){return [button];}});
 const get=id=>{if(!elements.has(id))elements.set(id,el());return elements.get(id);};
 const context=vm.createContext({Date:clock,document:{createElement:el,getElementById:get},crypto:webcrypto,setInterval:fn=>timers.push(fn)});
 vm.runInContext(fs.readFileSync('usb_web/live-gimbal.js','utf8').replace('export function','function')+';this.mount=mountLiveGimbal',context);
 const api=async(p,b)=>calls.push(b);if(cloud)api.cloudHeadStatus=cloud;if(record)api.recordHeadEdge=record;
 const c=context.mount({api,container:el()});
 c.update({gimbal:'connected',gimbal_status_fresh:true},true,true);
 return {c,calls,button,get,tick:()=>timers[0]()};
}
test('right stick starts an independent bounded diagonal hold',async()=>{
 const f=fixture();f.c.setVector(1,1);await f.tick();
 assert.equal(f.calls[0].kind,'start');assert.equal(f.calls[1].kind,'update');
 assert.ok(Math.hypot(f.calls[1].pan,f.calls[1].tilt)<=20);
});
test('neutral eases gimbal, then Stop cancels release ramp',async()=>{
 const f=fixture();f.c.setVector(1,0);await f.tick();f.c.setVector(0,0);await f.tick();
 assert.equal(f.calls.at(-1).kind,'end');assert.equal(f.calls.at(-1).smooth,true);
 f.c.stop();assert.equal(f.calls.at(-1).kind,'stop');
});
test('stale gimbal cannot resume held right stick until neutral',async()=>{
 const f=fixture();f.c.setVector(1,0);await f.tick();f.c.update({gimbal:'connected',gimbal_status_fresh:false},true,true);
 f.c.update({gimbal:'connected',gimbal_status_fresh:true},true,true);const count=f.calls.length;
 f.c.setVector(1,0);await f.tick();assert.equal(f.calls.length,count);
 f.c.setVector(0,0);await f.tick();f.c.setVector(1,0);await f.tick();assert.equal(f.calls.at(-1).kind,'update');
});
test('inactive workspace and stale base report cannot start a hold',async()=>{
 for(const [fresh,active] of [[false,true],[true,false]]){const f=fixture();f.c.update({gimbal:'connected',gimbal_status_fresh:true},fresh,active);f.c.setVector(1,0);await f.tick();assert.equal(f.calls.length,0);}
});

test('pointer release keeps the smooth stop when capture is released',async()=>{
 const f=fixture();f.button.onpointerdown({button:0,pointerId:4,preventDefault(){}});await f.tick();
 f.button.events.pointerup({pointerId:4});f.button.events.lostpointercapture({pointerId:4});
 assert.equal(f.calls.at(-1).kind,'end');assert.equal(f.calls.at(-1).smooth,true);
});

test('USB-only arrow press starts the head independently and keyup ends the hold',async()=>{
 const f=fixture();f.c.update({battery_valid:false,armed:false,gimbal:'connected',gimbal_status_fresh:true},true,true);
 f.c.key('arrowleft',true);await new Promise(r=>setImmediate(r));assert.equal(f.calls[0].kind,'start');assert(f.calls.some(v=>v.pan<0));f.c.key('arrowleft',false);assert.equal(f.calls.at(-1).kind,'end');
});

test('bounded pan confirmation requires a fresh post-stop angle in the requested direction',async()=>{
 for(const [side,angle,end,expected] of [['left',179,-178.4,/Confirmed left pan · 2.6/],['right',-179.9,177.3,/Confirmed right pan · 2.8/],['right',177,179.2,/opposite direction/],['left',177,177.1,/No clear movement/]]){
  const f=fixture(),b={boot_id:9,armed:false,battery_valid:false,head_pan_test:true,gimbal:'connected',gimbal_status_fresh:true,gimbal_angle_age_ms:11,gimbal_encoder_deg:[angle],pan_test:[0,0,0,0,0]};
  f.c.update(b,true,true);await f.get('rc-gimbal-test-'+side).onclick();assert.equal(f.calls.at(-1).action,'pan_'+side);
  const result=f.get('rc-gimbal-test-result');Object.assign(b,{pan_test:[1,1,side==='left'?1:2,1,12000],uptime_ms:12800,gimbal_angle_age_ms:320,gimbal_encoder_deg:[end]});
  f.c.update(b,true,true);assert.match(result.textContent,/Waiting for the final angle/);
  b.gimbal_angle_age_ms=40;f.c.update(b,true,true);assert.match(result.textContent,expected);
 }
});
test('held arrow waits through a short report gap without sending and keyup cancels it',async()=>{
 const board={gimbal:'connected',gimbal_status_fresh:true,battery_valid:false};
 for(const release of [false,true]){
  const f=fixture();f.c.key('arrowleft',true);await new Promise(r=>setImmediate(r));
  f.c.update(board,false,true,true);const count=f.calls.length;await f.tick();
  assert.equal(f.calls.length,count);
  if(release){f.c.key('arrowleft',false);assert.equal(f.calls.at(-1).kind,'end');}
  f.c.update(board,true,true);await f.tick();
  assert.equal(f.calls.at(-1).kind,release?'end':'update');
  assert.equal(f.calls.filter(b=>b.kind==='start').length,1);
 }
});
test('USB arrow or pointer pressed at 561ms waits for the same cloud owner, and early release or failure cancels',async()=>{
 for(const mode of ['recover','release','blur','timeout','switch_owner','fault','pointer','pointer_cancel']){
  let now=1000,age=561,owner='a';
  const b={cloud_boot:5,gimbal:'connected',gimbal_status_fresh:true,battery_valid:false};
  const f=fixture(()=>({owned:true,board:b,age,session:owner}),{now:()=>now});
  f.c.update(b,true,true,false,true); // Old presentation still says ready. Input must use live 561ms.
  if(mode.startsWith('pointer'))f.button.onpointerdown({pointerId:7,button:0,preventDefault(){}});
  else f.c.key('arrowleft',true);
  await f.tick();assert.equal(f.calls.length,0,mode+' must wait for fresh rig data');
  if(mode==='release')f.c.key('arrowleft',false);
  if(mode==='pointer_cancel')f.button.events.pointercancel({pointerId:7});
  if(mode==='blur')f.c.stop();
  if(mode==='switch_owner')owner='b';
  if(mode==='fault'){b.stop_button_pressed=true;await f.tick();b.stop_button_pressed=false;}
  now+=mode==='timeout'?300:90;age=13;await f.tick();
  assert.equal(f.calls.filter(c=>c.kind==='start').length,['recover','pointer'].includes(mode)?1:0,mode);
 }
});
test('normal Live input logs only paired, deduplicated direction edges with the actual gate',async()=>{
 const rows=[],b={cloud_boot:9,gimbal:'connected',gimbal_status_fresh:true};
 let age=561;const f=fixture(()=>({owned:true,board:b,age,session:'secret_session'}),{now:()=>908},(...v)=>rows.push(v));
 f.c.key('secret-from-unrelated-field',true);f.c.key('secret-from-unrelated-field',false);f.c.key('arrowup',false);
 f.c.key('arrowleft',true);f.c.key('arrowleft',true);f.c.key('arrowleft',false);
 assert.deepEqual(rows,[['keyboard','left','down','wait_report',908],['keyboard','left','up','wait_report',908]]);
 age=100;f.button.onpointerdown({pointerId:4,button:0,preventDefault(){}});
 f.button.events.pointercancel({pointerId:4});f.button.events.lostpointercapture({pointerId:4});
 assert.deepEqual(rows.slice(2),[['pointer','left','down','ready',908],['pointer','left','cancel','ready',908]]);
 b.stop_button_pressed=true;f.c.key('arrowdown',true);f.c.key('arrowdown',false);assert.equal(rows.at(-1)[3],'physical_stop');
 b.stop_button_pressed=false;
 const n=rows.length;f.c.key('arrowright',true,'bench');f.c.key('arrowright',false,'bench');assert.equal(rows.length,n);
 f.c.key('arrowup',true);f.c.stop();f.c.key('arrowup',false);assert.deepEqual(rows.slice(n).map(r=>r[2]),['down','cancel']);
});
test('a held press at the observed 783 ms gap starts only if fresh feedback arrives within 250 ms',async()=>{
 for(const [ageAtDown,elapsed,shouldStart] of [[783,90,true],[783,260,false],[1001,90,false]]){
  let age=ageAtDown,now=1000;
  const b={cloud_boot:9,gimbal:'connected',gimbal_status_fresh:true};
  const f=fixture(()=>({owned:true,board:b,age,session:'a'}),{now:()=>now});
  f.c.key('arrowright',true);await f.tick();assert.equal(f.calls.length,0);
  age=70;now+=elapsed;await f.tick();assert.equal(f.calls.some(x=>x.kind==='start'),shouldStart);
  f.c.key('arrowright',false);
 }
});
