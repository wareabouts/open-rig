import test from 'node:test';
import assert from 'node:assert/strict';
import {curveValue,retime,arrivals,applyPreset} from '../usb_web/curves.mjs';
import {blank,point,origin,sample,validate} from '../usb_web/sequence.mjs';
const shot=()=>({...blank(),points:[point(origin(),'a','A'),point({...origin(),y:3,roll:45},'b','B'),point({...origin(),y:5},'c','C')]});
test('Bézier time inversion changes velocity without changing endpoints',()=>{
 const d=shot(),[a,b]=d.points;b.curves={y:[.1,2,.6,-.2]};
 assert.ok(Math.abs(curveValue(a,b,'y',0))<1e-8);assert.ok(Math.abs(curveValue(a,b,'y',1)-3)<1e-8);
 assert.ok(sample(d,1.5).pose.y>2);assert.ok(Math.abs(sample(d,1.5).pose.y-curveValue(a,b,'y',.5))<1e-10);
 assert.equal(sample(d,3).pose.roll,45);
});
test('retiming keeps following poses fixed and respects holds',()=>{
 const d=shot();d.points[0].wait=1;retime(d,1,2);assert.deepEqual(arrivals(d),[0,2,7]);
 assert.throws(()=>retime(d,1,.5));assert.throws(()=>retime(d,0,1));assert.throws(()=>retime(d,1,7));
});
test('malformed curves and roll are rejected on import',()=>{
 const d=shot();d.points[1].curves={y:[.8,0,.2,0]};assert.throws(()=>validate(d));
 d.points[1].curves={y:[.2,Infinity,.8,0]};assert.throws(()=>validate(d));
 d.points[1].curves={};d.points[1].roll=181;assert.throws(()=>validate(d));
});
test('equal-value flat keys produce a real hold across all channels',()=>{
 const d=shot();d.points[2]={...structuredClone(d.points[1]),id:'c',duration:2,curves:{y:[1/3,0,2/3,0]}};
 const p=sample(d,4).pose;assert.equal(p.y,3);assert.equal(p.roll,45);
});

test('spatial easing changes adjacent axes only, preserving timing and unrelated curves',()=>{
 const d=shot();d.points.forEach((p,i)=>Object.assign(p,{tx:i,ty:i*2,tz:1}));d.points[1].curves={pan:[.1,2,.9,-2]};const before=structuredClone(d);
 applyPreset(d,'b',['x','y'],'linear');assert.deepEqual(arrivals(d),arrivals(before));assert.deepEqual(d.points[1].curves.pan,before.points[1].curves.pan);
 assert.deepEqual(d.points[1].curves.y,[1/3,1,2/3,-1]);assert.deepEqual(d.points[2].curves.y,[1/3,2/3,2/3,-2/3]);
 const base=structuredClone(d.points[1].curves.y);applyPreset(d,'b',['tx','ty','tz'],'in');assert.deepEqual(d.points[1].curves.y,base);assert.deepEqual(d.points[2].curves.tz,[.42,0,1,0]);
 assert.throws(()=>applyPreset(d,'missing',['x'],'linear'));
});

test('spatial smooth rounds a corner instead of collapsing it into straight segments',()=>{
 const d={points:[{id:'a',x:0,y:0,duration:1,wait:0},{id:'b',x:1,y:1,duration:3,wait:0},{id:'c',x:2,y:0,duration:3,wait:0}]};
 applyPreset(d,'b',['x','y'],'smooth');
 const incoming=['x','y'].map(k=>-d.points[1].curves[k][3]),outgoing=['x','y'].map(k=>d.points[2].curves[k][1]);
 assert.ok(Math.hypot(...incoming)>0,'Smooth must leave a usable incoming spatial tangent');
 assert.ok(Math.hypot(...outgoing)>0,'Smooth must leave a usable outgoing spatial tangent');
 assert.ok(Math.abs(incoming[0]*outgoing[1]-incoming[1]*outgoing[0])<1e-9);
 const x=curveValue(d.points[0],d.points[1],'x',.5),y=curveValue(d.points[0],d.points[1],'y',.5);
 assert.ok(Math.abs(x-y)>.01,'Rounded path must differ from the straight chord');
});

test('spatial smooth supports 3D targets, keeps holds stationary, and graph flatten stays flat',()=>{
 const d={points:[{id:'a',tx:0,ty:0,tz:0,duration:1,wait:0},{id:'b',tx:1,ty:1,tz:2,duration:3,wait:0},{id:'c',tx:2,ty:0,tz:4,duration:3,wait:0}]};
 const times=arrivals(d);applyPreset(d,'b',['tx','ty','tz'],'smooth');assert.ok(d.points[2].curves.tz[1]>0);assert.deepEqual(arrivals(d),times);
 applyPreset(d,'b',['tz'],'smooth');assert.equal(d.points[1].curves.tz[3],0);assert.equal(d.points[2].curves.tz[1],0);
 d.points[2]={...d.points[1],id:'c',curves:{}};applyPreset(d,'b',['tx','ty','tz'],'smooth');for(const k of ['tx','ty','tz'])assert.equal(Math.abs(d.points[2].curves[k][1]),0);
});
