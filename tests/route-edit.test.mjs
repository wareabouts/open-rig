import test from 'node:test';
import assert from 'node:assert/strict';
import {mountRoute} from '../usb_web/route-view.js';
import {blank,point,origin} from '../usb_web/sequence.mjs';
function setup(){
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 let arcs=[],commits=[],previews=[],cancelled=0;
 const ctx=new Proxy({arc:(...args)=>arcs.push(args),clearRect:()=>{arcs=[];}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>(o[k]=v,true)});
 const canvas={getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300,left:0,top:0}),setPointerCapture(){}};
 const doc={...blank(),points:[point(origin(),'a','A'),point({...origin(),y:2},'b','B')]};
 const view=mountRoute(canvas,{select(){},commit:d=>commits.push(d),preview:d=>previews.push(d),cancel:()=>cancelled++});view.view('top');view.draw(doc,origin(),'a',null);
 return {canvas,doc,commits,previews,arcs:()=>arcs,cancelled:()=>cancelled};
}
const event=(x,y)=>({clientX:x,clientY:y,pointerId:1,preventDefault(){}});
test('point drag updates X/Y only and commits once on release',()=>{
 const s=setup(),[x,y]=s.arcs()[0];s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x+30,y-20));assert.equal(s.commits.length,0);s.canvas.onpointerup();
 const p=s.commits[0].points[0];assert.ok(p.x>0&&p.y>0);assert.equal(p.heading,0);assert.equal(p.pan,0);assert.equal(s.doc.points[0].x,0);
});
test('spatial handle updates both curves while preserving pose and timing',()=>{
 const s=setup(),[x,y]=s.arcs().find(a=>a[2]===5);s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x+30,y-15));s.canvas.onpointerup();
 const p=s.commits[0].points[1];assert.ok(p.curves.x[1]>0&&p.curves.y[1]>0);assert.equal(p.x,0);assert.equal(p.y,2);assert.equal(p.duration,3);assert.equal(p.curves.x[0],p.curves.y[0]);
});
test('pointer cancellation discards a drag',()=>{const s=setup(),[x,y]=s.arcs()[0];s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x+30,y));s.canvas.onpointercancel();assert.equal(s.commits.length,0);assert.equal(s.cancelled(),1);});
