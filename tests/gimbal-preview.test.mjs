import {test} from 'node:test';
import assert from 'node:assert/strict';
import {aimRates,LiveAim} from '../usb_web/gimbal-preview.mjs';
test('maximum slider pan and tilt reproduce the measured X3 SE rates',()=>{
 assert.deepEqual(aimRates(1,0,480),{pan:24.62,tilt:0});assert.deepEqual(aimRates(0,-1,480),{pan:0,tilt:-11.98});
 assert.equal(aimRates(-1,0,50).pan,-2.98);assert(aimRates(1,1,200).pan<13.44);
});
test('live aim uses fresh measured deltas, unwraps pan and reanchors after reconnect',()=>{
 const m=new LiveAim(),p={pan:12,tilt:10};const b={boot_id:9,gimbal:'connected',gimbal_angle_age_ms:40,gimbal_status_fresh:true,gimbal_encoder_deg:[179],gimbal_pitch_deg:0};
 m.sample(p,b);m.sample(p,{...b,gimbal_encoder_deg:[-179],gimbal_pitch_deg:2});assert.deepEqual(p,{pan:10,tilt:12});
 m.sample(p,{...b,gimbal_angle_age_ms:5000});m.sample(p,null);m.sample(p,b);assert.deepEqual(p,{pan:10,tilt:12});
});
