import test from 'node:test';
import assert from 'node:assert/strict';
import {decodePowerA,PowerAUsb} from '../usb_web/powera-usb.mjs';
function report(){const b=new Uint8Array(18);b.set([0x20,0,1,14,0x20]);const d=new DataView(b.buffer);d.setInt16(10,32767,true);d.setInt16(12,32767,true);d.setInt16(14,-32768,true);return d;}
test('PowerA report becomes standard axes and B stop; malformed data is rejected',()=>{
 const p=decodePowerA(report());assert.deepEqual(p.axes,[1,-1,-1,0]);assert.equal(p.buttons[1].pressed,true);
 assert.equal(decodePowerA(new DataView(new ArrayBuffer(3))),null);
 const bad=report();bad.setUint8(3,64);assert.equal(decodePowerA(bad),null);
 bad.setUint8(3,14);bad.setUint8(0,7);assert.equal(decodePowerA(bad),null);
});
test('direct USB requires exact device, initializes and retains steady input and fails closed on cable removal',async()=>{
 let now=0,resolveRead;const writes=[];const alt={alternateSetting:0,interfaceClass:255,endpoints:[{direction:'in',type:'interrupt',endpointNumber:1,packetSize:64},{direction:'out',type:'interrupt',endpointNumber:2,packetSize:64}]};
 const device={vendorId:0x20d6,productId:0x200d,productName:'PowerA',configuration:{interfaces:[{interfaceNumber:0,alternates:[alt]}]},async open(){},async claimInterface(){},async selectAlternateInterface(){},async transferOut(ep,data){writes.push([...data]);return {status:'ok'};},transferIn(){return new Promise(r=>resolveRead=r);},async close(){}};
 let unplug;const usb={addEventListener(type,fn){if(type==='disconnect')unplug=fn;},async requestDevice(){return device;}};const input=new PowerAUsb(usb,()=>now);await input.connect();assert.deepEqual(writes[0],[5,32,0,1,0]);assert.equal(input.sample(),null);
 resolveRead({status:'ok',data:report()});await new Promise(r=>setImmediate(r));assert.equal(input.sample().buttons[1].pressed,true);
 now=10000;assert.equal(input.sample().buttons[1].pressed,true);unplug({device});assert.equal(input.sample(),null);await input.disconnect();
 device.productId=123;await assert.rejects(input.connect(),/PowerA/);assert.equal(writes.length,2);
});

test('decoded USB input uses existing neutral, preview and Stop gates',async()=>{
 const {ControllerInput}=await import('../usb_web/rc-input.mjs');const control=new ControllerInput();
 const neutral=report();neutral.setUint8(4,0);for(const offset of [10,12,14,16])neutral.setInt16(offset,0,true);
 const moved=report();moved.setUint8(4,0);
 assert.equal(control.read(decodePowerA(moved),false).ready,false);
 assert.equal(control.read(decodePowerA(moved),true).ready,false);
 assert.equal(control.read(decodePowerA(neutral),true).ready,true);
 const drive=control.read(decodePowerA(moved),true);assert.ok(Math.abs(drive.forward-Math.SQRT1_2)<1e-12);assert.equal(drive.turn,drive.forward);assert.equal(drive.pan,-1);
 assert.equal(control.read(decodePowerA(report()),true).stop,true);
 assert.equal(control.read(null,true).ready,false);
});
