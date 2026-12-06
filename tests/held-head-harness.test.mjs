import test from 'node:test';
import assert from 'node:assert/strict';
import {run,physical,validSlot} from '../tools/held-head-check.mjs';
const unit='A'.repeat(25),rig='0'.repeat(12);
function mock(){
 const b={firmware:'base-remote-v1',rig_id:rig,wifi_connected:true,battery_valid:false,battery_adc_mv:30,menu_open:false,teach_active:false,stop_button_pressed:false,moving:false,releasing:false,armed:false,uptime_ms:2000,left_rate:0,right_rate:0,left_pulses:3,right_pulses:1,cloud_owner:false,cloud_boot:'123456abcdef4321',cloud_session:'',stop_count:3,gimbal:'connected',gimbal_status_fresh:true,gimbal_moving:false,gimbal_stopping:false,hold_id:0,head_ok:[0,0,0,0,0,0,0,0]};
 let order=0,old=null,send;const writes=[],edges=[];
 const report=()=>({at:Date.now(),board:{...b,head_ok:[...b.head_ok],cloud_time:Date.now(),uptime_ms:2000+Date.now()%1000000}});
 const rw=async(p,m,v)=>{
  if(p==='rigRegistry')return {[unit]:rig};
  if(!m||m==='GET')return p.endsWith('/control')?old:report();
  writes.push(v);old=v;
  for(const line of v.events.split('|')){
   const [num,,cmd]=line.split(',');if(+num<=order)continue;order=+num;
   if(cmd==='SESSION'){b.cloud_owner=true;b.cloud_session=v.session;}
   if(cmd.startsWith('JSTART '))b.head_ok[0]++;
   if(cmd.startsWith('J ')){b.head_ok[1]++;b.gimbal_moving=true;}
   if(cmd.startsWith('JEND ')){b.head_ok[2]++;b.gimbal_moving=false;}
   if(cmd==='JSTOP'){b.head_ok[3]++;b.gimbal_moving=false;}
   if(cmd==='BYE'){b.cloud_owner=false;b.cloud_session='';}
  }
 };
 return {b,writes,edges,args:{side:'left',token:'unused',readWrite:rw,watch:(_p,cb)=>{send=setInterval(()=>cb(report()),100);return()=>clearInterval(send);},emit:(e,s)=>edges.push([e,s])}};
}
test('USB-only harness rejects other owners or a powered base without any writes',async()=>{
 for(const changes of [{cloud_owner:true},{battery_valid:true},{battery_adc_mv:710},{gimbal:'disconnected'},{stop_button_pressed:true},{moving:true}]){
  const f=mock();Object.assign(f.b,changes);await assert.rejects(run(f.args));assert.equal(f.writes.length,0);
 }
});
test('only the selected bounded horizontal gesture is permitted',()=>{
 for(const line of ['JSTART 2 600 300 120','J 2 3 75 0','J 2 3 -75 1','B 1 2 3 4','CONNECT','PAN_LEFT','STOP','J 2 3 -275 0'])assert(!validSlot(line,'left'));
 for(const line of ['JSTART 2 600 300 75','J 2 3 -75 0','JEND 2','JSTOP','PRESENT','BYE'])assert(validSlot(line,'left'));
 const f=mock();assert(physical(f.b));assert(!physical({...f.b,left_pulses:4},f.b));
});
test('offline rig runs the real CloudLink and held-key handlers then observes its release',async()=>{
 const f=mock();await run(f.args);
 assert.deepEqual(f.edges.map(e=>e[0]),['down','up','idle_after_release']);assert.equal(f.b.head_ok[0],1);assert(f.b.head_ok[1]>=2);assert(f.b.head_ok[2]+f.b.head_ok[3]>=1);
 assert.equal(f.b.cloud_owner,false);assert(f.writes.some(p=>p.events.includes('JSTART')&&p.events.includes('HEARTBEAT')));
});
