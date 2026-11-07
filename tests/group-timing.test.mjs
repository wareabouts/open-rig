import test from 'node:test';
import assert from 'node:assert/strict';
import {arrivals,retimeSelection,distanceSamples,curveValue} from '../usb_web/curves.mjs';
const shot=()=>({points:[{id:'a',x:0,duration:1,wait:0},{id:'b',x:2,duration:4,wait:0,curves:{x:[.2,1,.8,-.5]}},{id:'c',x:4,duration:6,wait:0}]});
test('group translation deduplicates axes and holds the first pose at zero',()=>{const d=shot();retimeSelection(d,['a','b','b','c'],-1);assert.deepEqual(arrivals(d),[0,3,9]);});
test('group scale preserves sampled spatial curve and relative arrival timing',()=>{const d=shot(),old=structuredClone(d);retimeSelection(d,['a','b','c'],.5,true);assert.deepEqual(arrivals(d),[0,2,5]);for(let f=0;f<=1;f+=.1)assert.equal(curveValue(d.points[0],d.points[1],'x',f),curveValue(old.points[0],old.points[1],'x',f));});
test('invalid group edits are atomic and cannot cross keys or holds',()=>{const d=shot();d.points[0].wait=2;const old=structuredClone(d);assert.throws(()=>retimeSelection(d,['b'],-5));assert.deepEqual(d,old);assert.throws(()=>retimeSelection(d,['b','c'],NaN,true));assert.deepEqual(d,old);});
test('distance ghosts interpolate between keys and use accumulated travel through reversals',()=>{const path=[{t:0,distance:0},{t:2,distance:2},{t:4,distance:4}];assert.deepEqual(distanceSamples(path,2,.5,2,2),[{time:1.5,step:1,sign:-1},{time:1,step:2,sign:-1},{time:2.5,step:1,sign:1},{time:3,step:2,sign:1}]);});
test('distance ghosts stop at endpoints and do not stack on stationary paths',()=>{assert.deepEqual(distanceSamples([{t:0,distance:0},{t:5,distance:0}],2,.5,5,5),[]);assert.equal(distanceSamples([{t:0,distance:0},{t:2,distance:2}],0,1,5,5).length,2);});
