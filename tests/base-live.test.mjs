import {remember,readNumber} from '../usb_web/preferences.mjs';
import {PowerAUsb} from '../usb_web/powera-usb.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
import {mixDrive,ControllerInput} from '../usb_web/rc-input.mjs';
import {webcrypto} from 'node:crypto';
function fixture(){
 const elements=new Map();
 const el=()=>({set id(value){elements.set(value,this);},value:'25',hidden:false,style:{},dataset:{},textContent:'',setAttribute(){},append(){},prepend(){},after(){},addEventListener(){},querySelector(){return get('child');},querySelectorAll(){return [];}});
 const get=id=>{if(!elements.has(id))elements.set(id,el());return elements.get(id);};
 const calls=[],timers=[],pads=[];const board={firmware:'base-remote-v1',armed:true,arm_id:1,status_fresh:true,calibrated:true,connect_enables_drive:true};
 const ctx=vm.createContext({remember,readNumber,PowerAUsb,mixDrive,ControllerInput,mountHeldPanCheck:()=>{},mountLiveGimbal:()=>({stop(){},update(){},setVector(){}}),navigator:{getGamepads:()=>pads},document:{hasFocus:()=>true,hidden:false,getElementById:get,createElement:el,querySelector:get,addEventListener(){}},window:{addEventListener(){}},crypto:webcrypto,setInterval:(fn,ms)=>timers.push({fn,ms}),console});
 vm.runInContext(fs.readFileSync('usb_web/base-live.js','utf8').replace(/^import .*;$/gm,'').replace('export function','function')+'\nthis.mount=mountBaseRemote;',ctx);
 const api=async(path,body)=>{calls.push({path,body});return path==='/api/state'?{usb:'connected',board_age:.01,board:{...board}}:{};};
 get('rc-source').value='keyboard';get('rc-steering').value='50';
 const control=ctx.mount({api,openSettings(){},onModeChange(){}});
 return {control,calls,timers,get,board,pads};
}
test('live drive sends wheel rates and ends its hold on release',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);f.get('base-speed').value='25';
 f.control.press('w');await new Promise(r=>setImmediate(r));await f.timers.find(t=>t.ms===75).fn();
 const update=f.calls.find(c=>c.body?.kind==='update')?.body;
 assert.equal(update?.left,25);assert.equal(update?.right,25);
 f.control.release('w');assert.equal(f.calls.at(-1).body.kind,'end');
});
test('steering mixes rates and mode changes terminate the hold',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);f.get('base-speed').value='50';
 f.control.press('w');f.control.press('d');await new Promise(r=>setImmediate(r));await f.timers.find(t=>t.ms===75).fn();
 const u=f.calls.find(c=>c.body?.kind==='update').body;assert.equal(u.left,50);assert.equal(u.right,17);
 f.control.setActive(false);assert.ok(f.calls.some(c=>c.body?.kind==='end'));assert.equal(f.calls.at(-1).body.kind,'stop');
});
test('actual keyboard handler accepts WASD on speed slider but not text fields',()=>{
 const src=fs.readFileSync('usb_web/studio.js','utf8');const start=src.indexOf("document.addEventListener('keydown',e=>{");const end=src.indexOf("document.addEventListener('keyup'",start);
 let handler;const pressed=[];const speed={closest:()=>true},ramp={closest:()=>true},source={closest:()=>true};const drawer={hidden:true};
 const ctx=vm.createContext({workspace:'remote',document:{querySelector:()=>null,addEventListener:(type,fn)=>handler=fn},baseRemote:{active:true,press:k=>pressed.push(k)},$:id=>id==='base-speed'?speed:id==='base-start-ramp'?ramp:id==='rc-source'?source:drawer,isField:e=>e.target.closest(),globalStop(){}});
 vm.runInContext(src.slice(start,end),ctx);
 const event={key:'w',code:'KeyW',target:speed,preventDefault(){},repeat:false};handler(event);assert.deepEqual(pressed,['w']);
 handler({...event,target:ramp});assert.deepEqual(pressed,['w','w']);
 handler({...event,target:source});assert.deepEqual(pressed,['w','w','w']);
 handler({...event,target:{closest:()=>true}});handler({...event,ctrlKey:true});assert.deepEqual(pressed,['w','w','w']);
});

test('a Stop and ready transition cancels held keys instead of resuming motion',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);
 f.control.press('w');await new Promise(r=>setImmediate(r));await f.timers.find(t=>t.ms===75).fn();
 f.board.arm_id=2;await f.timers.find(t=>t.ms===250).fn();
 assert.equal(f.calls.at(-2).body.kind,'end');
 const updates=f.calls.filter(c=>c.body?.kind==='update').length;
 await f.timers.find(t=>t.ms===75).fn();assert.equal(f.calls.filter(c=>c.body?.kind==='update').length,updates);
 f.control.release('w');f.control.press('w');await new Promise(r=>setImmediate(r));
 assert.equal(f.calls.filter(c=>c.body?.kind==='start').at(-1).body.arm_id,2);
});

test('firmware faults are visible beside controls and clear after recovery',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);
 f.board.armed=false;f.board.error='Release physical stop button';
 await f.timers.find(t=>t.ms===250).fn();
 assert.equal(f.get('drive-message').textContent,'Release physical stop button');
 f.board.armed=true;f.board.error='';await f.timers.find(t=>t.ms===250).fn();
 assert.equal(f.get('drive-message').textContent,'');
});

test('live slider follows firmware limit without increasing the selected speed',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);
 assert.equal(f.get('base-speed').max,'200');
 f.board.max_step_rate=10000;await f.timers.find(t=>t.ms===250).fn();
 assert.equal(f.get('base-speed').max,'10000');assert.equal(f.get('base-speed').value,'200');
});

test('unavailable onboard logging is visible while laptop control remains ready',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);
 f.board.local_log_ok=false;await f.timers.find(t=>t.ms===250).fn();
 assert.match(f.get('drive-message').textContent,/Onboard logging unavailable/);
 f.board.local_log_ok=true;await f.timers.find(t=>t.ms===250).fn();assert.equal(f.get('drive-message').textContent,'');
});

test('a recoverable encoder gap keeps the held control active and clears on recovery',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);
 f.control.press('w');await new Promise(r=>setImmediate(r));
 f.board.encoder_sample_ok=false;f.board.position_continuous=false;await f.timers.find(t=>t.ms===250).fn();
 await f.timers.find(t=>t.ms===75).fn();
 assert.equal(f.calls.at(-1).body.kind,'update');assert.ok(!f.calls.some(c=>c.body?.kind==='end'));
 assert.match(f.get('base-diagnostics').textContent,/uncertain across a missed reading/);
 f.board.encoder_sample_ok=true;await f.timers.find(t=>t.ms===250).fn();await f.timers.find(t=>t.ms===75).fn();
 assert.equal(f.calls.at(-1).body.kind,'update');
});

test('smoothing settings reach the hold and only a normal release requests a ramp',async()=>{
 const f=fixture();f.board.rc_smoothing=true;await new Promise(r=>setImmediate(r));await f.timers.find(t=>t.ms===250).fn();f.control.setActive(true);
 f.get('base-start-ramp').value='1000';f.get('base-release-ramp').value='300';f.get('base-speed').value='2000';
 f.control.press('w');await new Promise(r=>setImmediate(r));
 const start=f.calls.find(c=>c.body?.kind==='start').body;assert.equal(start.start_ms,1000);assert.equal(start.release_ms,300);assert.equal(start.speed,2000);
 assert.equal(f.calls.at(-1).body.kind,'update'); // First command need not wait for the 75 ms timer.
 f.control.release('w');assert.equal(f.calls.at(-1).body.smooth,true);
 f.control.stop();assert.equal(f.calls.at(-1).body.kind,'stop'); // Cancel a release ramp on blur/Stop.
 f.control.press('w');await new Promise(r=>setImmediate(r));f.control.release('w',false);assert.equal(f.calls.at(-1).body.smooth,false);
});


test('connected board without battery shows motor-power notice and clears on valid voltage',async()=>{
 const f=fixture();f.board.battery_valid=false;f.board.battery_voltage=null;await new Promise(r=>setImmediate(r));f.control.setActive(true);
 await f.timers.find(t=>t.ms===250).fn();
 f.control.press('w');await new Promise(r=>setImmediate(r));
 assert.ok(!f.calls.some(c=>c.body?.kind==='start'));
 const notice=f.get('base-battery-readout');assert.match(notice.textContent,/gimbal can still pan and tilt/);assert.equal(notice.dataset.state,'missing');assert.match(notice.textContent,/Wheels disabled/);assert.match(notice.title,/motor/i);assert.doesNotMatch(notice.textContent,/0%/);
 f.board.battery_valid=true;f.board.battery_voltage=19.5;f.board.battery_percent=74;await f.timers.find(t=>t.ms===250).fn();
 assert.equal(notice.dataset.state,'available');assert.equal(notice.textContent,'Battery 74%');
});

test('simulated controller input updates preview but never starts physical drive',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.get('drawer').hidden=true;f.get('rc-source').value='controller';
 f.pads.push({id:'test',index:0,mapping:'standard',connected:true,axes:[0,0,0,0],buttons:[]});
 const poll=f.timers.find(t=>t.ms===50).fn;poll();f.pads[0].axes=[0,-.8,0,0];poll();
 assert.ok(f.control.preview.forward>0);assert.equal(f.calls.filter(c=>c.body?.kind==='start'||c.body?.kind==='update').length,0);
});
test('preview stops after a live connection becomes stale',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.control.setActive(true);f.control.press('w');await new Promise(r=>setImmediate(r));assert.ok(f.control.preview.forward>0);
 f.board.armed=false;await f.timers.find(t=>t.ms===250).fn();assert.equal(f.control.preview.forward,0);
});

test('on-rig playback blocks keyboard holds and exposes cancellation',async()=>{
 const f=fixture();await new Promise(r=>setImmediate(r));f.board.teach_active=true;f.board.teach_state='playing';f.board.teach_progress=25;
 await f.timers.find(t=>t.ms===250).fn();await new Promise(r=>setImmediate(r));
 f.control.setActive(true);f.control.press('w');await new Promise(r=>setImmediate(r));
 assert.equal(f.calls.filter(c=>c.body?.kind==='start').length,0);
 assert.equal(f.get('teach-status').hidden,false);await f.get('teach-cancel').onclick();assert.equal(f.calls.at(-1).body.kind,'stop');
});

test('remembered live rate survives a temporary hardware cap and never changes simulated speed',async()=>{
 const old=globalThis.localStorage;
 const values=new Map();
 globalThis.localStorage={getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v)};
 try{
  remember('base-live',2400);remember('base-sim',.45);
  const f=fixture();await new Promise(r=>setImmediate(r));
  assert.equal(f.control.active,false);
  assert.equal(f.get('base-speed').value,'0.45');
  f.control.setActive(true);assert.equal(f.get('base-speed').value,'200');
  f.board.max_step_rate=10000;await f.timers.find(t=>t.ms===250).fn();
  assert.equal(f.get('base-speed').value,'2400');
  f.control.setActive(false);assert.equal(f.get('base-speed').value,'0.45');
  assert.ok(!f.calls.some(c=>c.body?.kind==='start'));
  remember('base-live','Infinity');assert.equal(readNumber('base-live',200,25,10000),200);
 }finally{globalThis.localStorage=old;}
});
