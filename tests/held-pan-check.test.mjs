import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
function rig(b={},q='?bench=1'){
 const el=()=>({children:[],append(...nodes){this.children.push(...nodes);},setAttribute(){}}),host=el(),slider={value:'428'},events=[],calls=[],timers=new Map(),on={};
 const ctx=vm.createContext({URLSearchParams,location:{search:q},document:{hasFocus:()=>true,createElement:el,getElementById:()=>slider,addEventListener(){}},
  window:{addEventListener:(k,fn)=>on[k]=fn,dispatchEvent:e=>events.push(e.detail)},CustomEvent:class{constructor(_,o){this.detail=o.detail;}},
  setTimeout:(f,m)=>{timers.set(m,f);return m;},clearTimeout:id=>timers.delete(id)});
 vm.runInContext(fs.readFileSync('usb_web/held-pan-check.mjs','utf8').replace('export function','function')+';this.mount=mountHeldPanCheck',ctx);
 const state={ready:true,board:{cloud_owner:true,battery_valid:false,armed:false,moving:false,gimbal:'connected',gimbal_status_fresh:true,gimbal_encoder_deg:[0,0,0],head_ok:[0,0,0,0,0,0,0,0],head_stop:[0,0,0],...b}};
 ctx.mount({gimbal:{key:(k,v)=>calls.push([k,v]),stop:()=>calls.push('stop')},host,state:()=>state});
 return {btn:host.children[0]?.children,events,calls,timers,on,state,slider,host};
}
test('only present on opt-in URL; powered wheels cannot start the check',()=>{assert.equal(rig({},'').host.children.length,0);let f=rig({battery_valid:true});f.btn[0].onclick();assert.equal(f.calls.length,0);});
test('one actual keydown, one keyup, restore slider and wait for an independent release',()=>{let f=rig();f.btn[0].onclick();f.btn[1].onclick();assert.equal(f.slider.value,'75');f.timers.get(1400)();assert.equal(f.slider.value,'428');f.btn[1].onclick();assert.deepEqual(f.calls,[['arrowleft',true],['arrowleft',false]]);
 f.state.board={...f.state.board,gimbal_encoder_deg:[2.5,0,0],head_ok:[1,9,1,0,3,1,9,3000],uptime_ms:3800,gimbal_angle_age_ms:10};f.timers.get(150)();assert.match(f.btn.at(-1).textContent,/2.5° left/);});
test('blur aborts without a later release or fresh start',()=>{let f=rig();f.btn[1].onclick();f.on.blur();f.on.blur();assert.deepEqual(f.events.map(e=>e.edge),['down','cancel']);assert.equal(f.timers.size,0);assert.equal(f.slider.value,'428');assert.deepEqual(f.calls,[['arrowright',true],'stop']);});
