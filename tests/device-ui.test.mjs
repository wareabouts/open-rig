import test from 'node:test';
import assert from 'node:assert/strict';
import {rigChip,recovery} from '../usb_web/device-ui.js';
test('disconnected is neutral, failed connection has a recovery explanation',()=>{
 assert.deepEqual(rigChip({usb:'disconnected'}).link,'disconnected');assert.equal(rigChip({usb:'disconnected'}).warning,false);
 const r=rigChip({usb:'error',error:'Connection refused. Retry Wi-Fi.'});assert.equal(r.link,'disconnected');assert.equal(r.warning,true);assert.match(r.detail,/Retry/);
});
test('battery percentage requires fresh valid readings and preserves zero',()=>{
 const state={usb:'connected',transport:'wifi',board_age:.1,board:{battery_valid:true,battery_percent:0}};assert.equal(rigChip(state).percent,0);
 assert.equal(rigChip({...state,board_age:4}).percent,null);assert.equal(rigChip({...state,board:{battery_valid:false,battery_percent:99}}).percent,null);
});
test('encoder and connection faults provide specific recovery actions',()=>{
 const r=recovery('Left encoder unavailable for 500 ms');assert.equal(r.level,'warning');assert.equal(r.target,'diagnostics');assert.match(r.detail,/leg connector/);
 assert.equal(recovery('Failed to fetch').target,'rig');assert.equal(recovery('Timer fault').level,'critical');
});
test('menu recovery works from either the grid or a submenu',()=>{
 for(const message of ['Rig menu open. Double-click back to home','Double-click back to home to drive']){
  const hint=recovery(message);
  assert.equal(hint.level,'info');assert.match(hint.detail,/Repeat until the battery screen/);
 }
});
test('confirmed cloud ownership stays visible when report data is delayed',()=>{
 const s={usb:'connected',board_age:4,transport:'firebase'};
 assert.equal(rigChip(s).link,'Cloud');assert.equal(rigChip(s).warning,true);assert.match(rigChip(s).detail,/feedback is delayed/);
 assert.equal(rigChip({...s,usb:'connecting'}).link,'connecting');
});
