import test from 'node:test';
import assert from 'node:assert/strict';
import {blank,origin,point,validate,independentTracks,sampleRaw,total,trackDoc,insertTrackKey,removeTrackKey,fitTiming,motionPlan,anchorPathAtHome} from '../usb_web/sequence.mjs';
import {retime,arrivals} from '../usb_web/curves.mjs';
import {rigDefaults} from '../usb_web/motion.mjs';
const shot=()=>({...blank(),points:[point({...origin(),tx:0,ty:3,tz:1},'a','A'),point({...origin(),y:2,pan:50,tx:2,ty:4,tz:2},'b','B')]});
test('legacy migration preserves every channel and keeps tracks independent through export',()=>{
 const d=shot(),before=Array.from({length:31},(_,i)=>sampleRaw(d,i/10).pose);independentTracks(d);validate(d);
 for(let i=0;i<31;i++)for(const k of ['x','y','heading','pan','tilt','roll','tx','ty','tz'])assert.equal(sampleRaw(d,i/10).pose[k]||0,before[i][k]||0);
 const copy=validate(JSON.parse(JSON.stringify(d)));assert.deepEqual(copy,d);assert.notEqual(copy.points[0].id,copy.gimbalPoints[0].id);
});
test('gimbal retiming leaves base keys and sampling unchanged, holds shorter track at its last key',()=>{
 const d=independentTracks(shot()),base=structuredClone(d.points),old=sampleRaw(d,1).pose;retime(trackDoc(d,'gimbal'),1,6);
 assert.deepEqual(d.points,base);assert.equal(total(d),6);assert.equal(sampleRaw(d,1).pose.y,old.y);assert.notEqual(sampleRaw(d,1).pose.pan,old.pan);assert.equal(sampleRaw(d,5).pose.y,2);assert.equal(sampleRaw(d,5).done,false);assert.equal(sampleRaw(d,6).done,true);
});
test('capture and delete only affect the chosen track, preserving later arrival times',()=>{
 const d=independentTracks(shot()),base=structuredClone(d.points);const id=insertTrackKey(d,'gimbal',1,{...origin(),pan:20,tx:1,ty:2,tz:1},'new');
 assert.deepEqual(arrivals(trackDoc(d,'gimbal')),[0,1,3]);assert.deepEqual(d.points,base);removeTrackKey(d,id);assert.deepEqual(arrivals(trackDoc(d,'gimbal')),[0,3]);assert.deepEqual(d.points,base);
 assert.throws(()=>insertTrackKey(d,'gimbal',0,origin(),'bad'),/already exists/);
});
test('empty base supports an independent aim animation and malformed tracks are rejected',()=>{
 const d=independentTracks(shot());d.points=[];assert.equal(sampleRaw(d,1).pose.x,0);assert.ok(sampleRaw(d,1).pose.pan>0);validate(d);
 d.gimbalPoints[1].duration=NaN;assert.throws(()=>validate(d),/finite/);
 assert.throws(()=>validate({...shot(),version:2}),/missing/);
 assert.throws(()=>validate({...shot(),gimbalPoints:[]}),/version 2/);
});
test('automatic timing scales both tracks by the same factor and reports gimbal limits against its own keys',()=>{
 const d=independentTracks(shot());d.rig={...rigDefaults,baseMode:'keyed',maxAimRate:5};retime(trackDoc(d,'gimbal'),1,5);const ratio=5/3;
 assert.ok(fitTiming(d).adjusted);assert.ok(Math.abs(d.gimbalPoints[1].duration/d.points[1].duration-ratio)<1e-9);assert.ok(motionPlan(d).requiredScale<1.001);
 const e=independentTracks(shot());e.rig={...rigDefaults,baseMode:'keyed',panMax:10};assert.ok(motionPlan(e).issues.some(i=>i.code==='pan'&&i.track==='gimbal'&&i.index===1));
});
test('home transforms the independent target path without changing its timing',()=>{
 const d=independentTracks(shot());d.points[0].heading=90;d.gimbalPoints[1].duration=5;const out=anchorPathAtHome(d);assert.equal(out.gimbalPoints[1].duration,5);assert.ok(Math.abs(out.gimbalPoints[1].tx+4)<1e-9);assert.ok(Math.abs(out.gimbalPoints[1].ty-2)<1e-9);
});
