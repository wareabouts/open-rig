import {test} from 'node:test';
import assert from 'node:assert/strict';
import {blank,point,origin,relative,sample,total,validate,stepManual} from '../usb_web/sequence.mjs';
test('relative steps use heading and preserve aim',()=>{
 let p=relative({...origin(),pan:12},'forward',.9144);
 p=relative(p,'turn',30);p=relative(p,'forward',1.2192);
 assert.ok(Math.abs(p.x-.6096)<1e-9);assert.ok(Math.abs(p.y-(.9144+1.2192*Math.cos(Math.PI/6)))<1e-9);assert.equal(p.pan,12);
});
test('timeline waits and arrives at final pose',()=>{
 const doc={...blank(),points:[{...point(origin(),'a','A'),wait:1},{...point({...origin(),y:3,pan:30},'b','B'),duration:2,wait:1,easing:'linear'}]};
 assert.equal(total(doc),4);assert.equal(sample(doc,.5).phase,'waiting');
 assert.equal(sample(doc,2).pose.y,1.5);assert.equal(sample(doc,3.5).phase,'waiting');
 assert.equal(sample(doc,4).done,true);assert.equal(sample(doc,4).pose.pan,30);
});
test('invalid imports and excessive points cannot replace a valid shot',()=>{
 for(const mutate of [d=>d.points[0].pan=NaN,d=>d.points[0].duration=-1,d=>d.points.push({...d.points[0]}),d=>d.points=Array.from({length:33},(_,i)=>point(origin(),String(i),'P')),d=>d.units='yards']){
 const d={...blank(),points:[point(origin(),'a','A')]};mutate(d);assert.throws(()=>validate(d));
 }
});
test('smooth transition and zero input preserve endpoints',()=>{
 const doc={...blank(),points:[point(origin(),'a','A'),point({...origin(),y:3},'b','B')]};
 assert.equal(sample(doc,1.5).pose.y,1.5);assert.equal(sample(doc,3).pose.y,3);
 assert.deepEqual(stepManual(origin(),0,0,0,0,.1,.2,30),origin());
});
