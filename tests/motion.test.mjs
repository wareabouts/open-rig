import test from 'node:test';import assert from 'node:assert/strict';
import {rigDefaults,pivotPose,manualStep} from '../usb_web/motion.mjs';
import {blank,origin,point,sample,motionPlan,validate} from '../usb_web/sequence.mjs';
const make=(a,b,rig={})=>({...blank(),rig:{...rigDefaults,maxWheelSpeed:10,maxWheelAccel:100,maxYawRate:1000,maxAimRate:1000,...rig},points:[point(a,'a','A'),point(b,'b','B')]});
test('camera follows a curved path while front axle satisfies no-sideways-slip constraint',()=>{
 const d=make(origin(),{...origin(),x:1,y:1},{direction:'forward'});d.points[1].duration=6;d.points[1].curves={x:[1/3,.55,2/3,0],y:[1/3,0,2/3,-.55]};
 const plan=motionPlan(d);assert.ok(Math.max(...plan.frames.slice(1).map(f=>Math.abs(f.lateral)))<.01);assert.ok(Math.abs(sample(d,3).pose.heading)>10);assert.ok(!plan.issues.some(i=>i.code==='slip'));assert.equal(sample(d,6).pose.x,1);assert.equal(sample(d,6).pose.y,1);
});
test('keyed sideways movement is identified instead of presented as executable',()=>{
 const d=make(origin(),{...origin(),x:1},{baseMode:'keyed'});assert.ok(motionPlan(d).issues.some(i=>i.code==='slip'));
});
test('world lock counter-rotates and automatic reverse can avoid pan limit',()=>{
 const d=make(origin(),{...origin(),y:1},{aimMode:'world',worldAim:180,panMin:-20,panMax:20,direction:'auto'});const plan=motionPlan(d);assert.equal(plan.direction,'reverse');assert.ok(!plan.issues.some(i=>i.code==='pan'));for(const f of plan.frames)assert.ok(Math.abs(f.pose.heading+f.pose.pan-180)<1e-8);
});
test('pivot rotates the camera around the axle, not in place at camera center',()=>{
 const d=make(origin(),pivotPose(origin(),90,.22),{baseMode:'keyed'});d.points[1].motion='pivot';const p=sample(d,1.5).pose;assert.ok(Math.abs(p.heading-45)<.01);assert.ok(Math.abs(p.x+.22*Math.sin(p.heading*Math.PI/180))<1e-8);assert.ok(Math.abs(p.y+.22*Math.cos(p.heading*Math.PI/180)-.22)<1e-8);
 const manual=manualStep(origin(),0,1,1,0,rigDefaults);assert.notEqual(manual.x,0);
});
test('invalid rig settings and limit violations are explicit',()=>{
 const d=make(origin(),{...origin(),y:1,tilt:80});assert.ok(motionPlan(d).issues.some(i=>i.code==='tilt'));d.rig.track=0;assert.throws(()=>validate(d));
});

test('automatic timing preserves shape and curves while meeting sampled speed and acceleration limits',async()=>{
 const {fitTiming,total,sampleRaw}=await import('../usb_web/sequence.mjs');
 const d=make(origin(),{...origin(),x:1,y:1,pan:40},{...rigDefaults});d.points[1].duration=.5;d.points[1].curves={x:[.3,.4,.7,0],y:[.3,0,.7,-.4]};
 const before=structuredClone(d),length=total(before);assert.equal(fitTiming(d).adjusted,true);assert.ok(motionPlan(d).requiredScale<=1.001);assert.ok(total(d)>length);assert.deepEqual(d.points[1].curves,before.points[1].curves);
 for(let i=0;i<=20;i++){const a=sampleRaw(before,length*i/20).pose,b=sampleRaw(d,total(d)*i/20).pose;for(const k of ['x','y','pan'])assert.ok(Math.abs(a[k]-b[k])<1e-8);}
 const original=structuredClone(d.originalTiming);assert.equal(fitTiming(d).adjusted,false);assert.deepEqual(d.originalTiming,original);
});
test('slowing cannot hide sideways travel or angle range violations',async()=>{
 const {fitTiming}=await import('../usb_web/sequence.mjs');const d=make(origin(),{...origin(),x:1,tilt:80},{...rigDefaults,baseMode:'keyed',maxWheelSpeed:.01});fitTiming(d);assert.ok(motionPlan(d).issues.some(i=>i.code==='slip'));assert.ok(motionPlan(d).issues.some(i=>i.code==='tilt'));
});
test('target aim points at interpolated world coordinates and preserves roll',()=>{
 const a={...origin(),tx:2,ty:2,tz:2.1,roll:8},b={...a,x:1,y:1,heading:45};const d=make(a,b,{baseMode:'keyed',aimMode:'target'});
 const p=sample(d,1.5).pose;assert.ok(Math.abs(p.heading+p.pan-45)<.001);assert.ok(Math.abs(p.tilt-Math.atan2(1,Math.hypot(1.5,1.5))*180/Math.PI)<.001);assert.equal(p.roll,8);
});
test('smooth follow lags a base turn and is deterministic when scrubbing',()=>{
 const d=make(origin(),pivotPose(origin(),90,.22),{baseMode:'keyed',aimMode:'pov',followTime:.6});d.points[1].motion='pivot';const p=sample(d,1.5).pose;assert.ok(p.pan<0);assert.ok(p.heading+p.pan>0);assert.deepEqual(sample(d,1.5),sample(d,1.5));
});
