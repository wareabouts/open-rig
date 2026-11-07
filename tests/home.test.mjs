import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import {readFileSync} from 'node:fs';
import * as sequence from '../usb_web/sequence.mjs';import {rigDefaults} from '../usb_web/motion.mjs';
function clickHome(){
 const source=readFileSync(new URL('../usb_web/studio.js',import.meta.url),'utf8'),handler=source.slice(source.indexOf("$('reference').onclick="),source.indexOf("$('point-motion').onchange"));
 const doc={...sequence.blank(),rig:{...rigDefaults,baseMode:'keyed'},points:[sequence.point({...sequence.origin(),x:2,y:3,heading:90},'a','A'),sequence.point({...sequence.origin(),x:3,y:3,heading:90},'b','B')]};
 const elements={reference:{}},storage=new Map(),ctx={...sequence,doc,pose:{...sequence.origin(),x:8,y:-4,heading:45,pan:12},home:null,referenced:true,manualAim:null,elapsed:2,returning:null,keys:new Set(),aim:{x:0,y:0},playing:false,key:'open-gimbal-shot-v1',history:[],clone:structuredClone,commitEditor:()=>true,receipt:()=>{},render:()=>{},drawAim:()=>{},routeView:{invalidate(){},resetHome(){}},$:(id)=>elements[id]??={},localStorage:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)}};
 ctx.change=(msg,fn)=>{ctx.history.push({doc:structuredClone(ctx.doc)});fn();sequence.validate(ctx.doc);return true;};vm.createContext(ctx);vm.runInContext(handler,ctx);elements.reference.onclick();return ctx;
}
test('Set Home anchors the first path pose here and makes current forward local zero',()=>{
 const c=clickHome();assert.equal(c.pose.x,0);assert.equal(c.pose.y,0);assert.equal(c.pose.heading,0);assert.equal(c.pose.pan,12);assert.equal(c.doc.points[0].x,0);assert.equal(c.doc.points[0].y,0);assert.ok(Math.abs(c.doc.points[1].x)<1e-8);assert.ok(Math.abs(c.doc.points[1].y-1)<1e-8);assert.equal(c.doc.points[0].heading,0);assert.equal(c.elapsed,0);
});
test('home transform preserves independently timed curves, targets and duration exactly',()=>{
 const a={...sequence.origin(),x:2,y:3,heading:37,tx:5,ty:6,tz:2},b={...a,x:4,y:6,tx:7,ty:4,heading:65};
 const doc={...sequence.blank(),rig:{...rigDefaults,baseMode:'keyed',worldAim:50},points:[sequence.point(a,'a','A'),sequence.point(b,'b','B')]};doc.points[1].curves={x:[.2,.8,.6,-.2],y:[.4,.1,.9,-.7],tx:[.1,1,.7,0],ty:[.3,-.2,.8,.1]};
 const result=sequence.anchorPathAtHome(doc),c=Math.cos(37*Math.PI/180),s=Math.sin(37*Math.PI/180);
 for(let i=0;i<=100;i++){const p=sequence.sampleRaw(doc,3*i/100).pose,q=sequence.sampleRaw(result,3*i/100).pose;for(const [x,y] of [['x','y'],['tx','ty']]){assert.ok(Math.abs(q[x]-(c*(p[x]-2)-s*(p[y]-3)))<1e-8);assert.ok(Math.abs(q[y]-(s*(p[x]-2)+c*(p[y]-3)))<1e-8);}}
 assert.equal(sequence.total(result),sequence.total(doc));assert.equal(result.rig.worldAim,13);assert.equal(doc.points[0].x,2);assert.doesNotThrow(()=>sequence.validate(JSON.parse(JSON.stringify(result))));
});
test('path-following shot begins at zero heading after anchoring and remains stable on repeat',()=>{
 const d={...sequence.blank(),rig:{...rigDefaults,direction:'forward'},points:[sequence.point({...sequence.origin(),x:2,y:3},'a','A'),sequence.point({...sequence.origin(),x:4,y:5},'b','B')]};
 const home=sequence.anchorPathAtHome(d),again=sequence.anchorPathAtHome(home);for(const result of [home,again]){const p=sequence.sample(result,0).pose;assert.ok(Math.abs(p.x)<1e-8);assert.ok(Math.abs(p.y)<1e-8);assert.ok(Math.abs(p.heading)<.01);}
});

test('Undo after Set Home restores the prior rig pose, heading and playback time',()=>{
 const c=clickHome(),source=readFileSync(new URL('../usb_web/studio.js',import.meta.url),'utf8');c.persist=()=>true;c.pendingEditor=false;c.selected=null;
 vm.runInContext(source.slice(source.indexOf('function undo(){'),source.indexOf("$('undo').onclick=undo;")),c);c.undo();
 assert.equal(c.pose.x,8);assert.equal(c.pose.y,-4);assert.equal(c.pose.heading,45);assert.equal(c.elapsed,2);assert.equal(c.doc.points[0].x,2);assert.equal(c.doc.points[0].heading,90);
});
