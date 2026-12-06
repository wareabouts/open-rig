import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Commands} from '../hosting/commands.mjs';
import {isRig,isolated} from '../hosting/serial.mjs';
import {packet,update} from '../hosting/flash.mjs';

const idle={firmware:'base-remote-v1',protocol:3,base:true,build:'combined-rc-v28',
  rig_id:'aabbccddeeff',moving:false,armed:false,releasing:false,gimbal_moving:false,
  teach_active:false,battery_valid:false,battery_adc_mv:142,hold_id:1,arm_id:2};
test('updates need positive device identification and isolated idle telemetry',()=>{
  assert.ok(isolated(idle));assert.ok(!isRig(null));
  for(const key of Object.keys(idle).slice(0,-2))
    assert.ok(!isolated({...idle,[key]:undefined}),key);
  for(const key of ['armed','moving','releasing','teach_active','gimbal_moving','battery_valid'])
    assert.ok(!isolated({...idle,[key]:true}));
  assert.ok(!isolated({...idle,battery_adc_mv:940}));
});
test('no serial reset or write when confirmation is missing or download corrupted',async()=>{
  const rig={board:idle,fresh:true};
  await assert.rejects(update(rig,new Uint8Array(),{},{}),/Confirm/);
  await assert.rejects(update(rig,new Uint8Array(),{},{confirmed:true}),/integrity/);
  assert.equal(rig.raw,undefined);
});
test('ROM packet escapes both SLIP markers including the checksum',()=>{
  assert.deepEqual([...packet(3,[192,219],192)],[192,0,3,2,0,219,220,0,0,0,219,220,219,221,192]);
});
test('preview, stale updates and expired gestures never move the rig',async()=>{
  let active=false;
  const sent=[],rig={board:{...idle,armed:true,battery_valid:true},fresh:true,send:s=>sent.push(s)};
  const c=new Commands(rig,()=>active);
  const base=b=>c.request('/api/base',{gesture:'first',...b});
  const start=()=>base({kind:'start',arm_id:2,mode:'drive',speed:500,start_ms:100,release_ms:200});
  await c.request('/api/action',{action:'heartbeat'});
  await assert.rejects(start());assert.equal(sent.length,0);
  active=true;await start();
  const move=()=>base({kind:'update',sequence:1,left:500,right:250});
  await move();await assert.rejects(move());
  rig.fresh=false;await assert.rejects(move());rig.fresh=true;
  await c.stop();await assert.rejects(move());
  assert.deepEqual(sent,['BSTART 2 2 1 100 200 500','B 2 2 1 500 250','STOP']);
  rig.board.teach_active=true;
  await c.stop();assert.equal(sent.length,3);
  await c.stop(true);assert.equal(sent.length,4);
});
