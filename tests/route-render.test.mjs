import test from 'node:test';
import assert from 'node:assert/strict';
import {mountRoute} from '../usb_web/route-view.js';
import {blank,point,origin} from '../usb_web/sequence.mjs';
test('unchanged route geometry is reused during camera and rig movement, invalidated on edits',()=>{
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 const ctx=new Proxy({},{get:()=>()=>{},set:()=>true});
 const canvas={getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300}),setPointerCapture:()=>{}};
 let evaluations=0;const p=point({...origin(),y:2},'b','B');p.curves={};Object.defineProperty(p.curves,'y',{enumerable:true,get(){evaluations++;return [.2,0,.8,0];}});
 const doc={...blank(),points:[point(origin(),'a','A'),p]},view=mountRoute(canvas,{select(){}});
 view.draw(doc,origin(),null,null);const first=evaluations;
 const start=performance.now();for(let i=0;i<60;i++)view.draw(doc,{...origin(),y:i/60},null,null);
 console.log({initialCurveReads:first,repeatedCurveReads:evaluations-first,sixtyDrawsMs:Number((performance.now()-start).toFixed(2))});
 assert.equal(evaluations-first,0,'Moving the rig must not resample the unchanged route');
 p.y=3;view.invalidate();view.draw(doc,origin(),null,null);assert.ok(evaluations>first,'Editing a pose must invalidate cached route geometry');
});
test('following view keeps rig projection fixed and translates the grid without zooming',()=>{
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};let paths=[],path=[],style;
 const ctx=new Proxy({beginPath(){path=[];},moveTo(x,y){path.push([x,y]);},lineTo(x,y){path.push([x,y]);},stroke(){paths.push({style,points:path});}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>{if(k==='strokeStyle')style=v;o[k]=v;return true;}});
 const canvas={getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300})};const view=mountRoute(canvas,{select(){}}),doc=blank();view.follow(true);view.draw(doc,origin(),null,null);const first=paths;paths=[];view.draw(doc,{...origin(),x:.1,y:.1},null,null);
 assert.deepEqual(paths.findLast(p=>p.style==='#fff'),first.findLast(p=>p.style==='#fff'));
 assert.notDeepEqual(paths.find(p=>p.style==='#303641'),first.find(p=>p.style==='#303641'));
});
test('aim target animates independently of the rig; ghosts show neighboring poses without changing the shot',()=>{
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 let circles=[],alpha=1,stack=[];
 const ctx=new Proxy({save(){stack.push(alpha);},restore(){alpha=stack.pop();},arc(x,y,r){circles.push({x,y,r,alpha});},clearRect(){circles=[];}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>{if(k==='globalAlpha')alpha=v;o[k]=v;return true;}});
 const canvas={getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300})},view=mountRoute(canvas,{select(){}});
 const a=point({...origin(),tx:0,ty:2,tz:1},'a','A'),b=point({...origin(),y:2,tx:2,ty:3,tz:1},'b','B');
 const doc={...blank(),rig:{aimMode:'target'},points:[a,b]},before=structuredClone(doc);
 view.draw(doc,a,null,null,1);const first=circles.at(-2);view.draw(doc,{...a,tx:1},null,null,1);
 assert.notEqual(circles.at(-2).x,first.x,'Aim-only animation must invalidate render cache');
 view.onion(true);assert.ok(circles.some(c=>c.alpha===.16));assert.ok(circles.some(c=>c.alpha===.26));assert.deepEqual(doc,before);
 view.onion(false);assert.ok(circles.every(c=>c.alpha===1));
});
test('onion skin counts cap neighboring keys and fade farther poses',()=>{
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 let fades=[],alpha=1,stack=[];
 const ctx=new Proxy({save(){stack.push(alpha);},restore(){alpha=stack.pop();},arc(){fades.push(alpha);},clearRect(){fades=[];}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>{if(k==='globalAlpha')alpha=v;o[k]=v;return true;}});
 const view=mountRoute({getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300})},{select(){}});
 const doc={...blank(),rig:{aimMode:'target'},points:Array.from({length:5},(_,i)=>point({...origin(),x:i,tx:i,ty:2,tz:1},String(i),String(i)))};
 view.draw(doc,origin(),null,null,7);view.onion(true,2,2);
 for(const fade of [.16,.08,.26,.13])assert.ok(fades.includes(fade),`Missing opacity ${fade}`);
 view.onion(true,0,0);assert.ok(fades.every(a=>a===1));
});
test('past ghosts are blue and future ghosts violet without tinting the current rig',()=>{
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 let strokes=[],style,alpha=1,stack=[];
 const ctx=new Proxy({save(){stack.push(alpha);},restore(){alpha=stack.pop();},stroke(){strokes.push({style,alpha});},clearRect(){strokes=[];}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>{if(k==='strokeStyle')style=v;if(k==='globalAlpha')alpha=v;o[k]=v;return true;}});
 const view=mountRoute({getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300})},{select(){}});
 const a=point({...origin(),tx:1,ty:1,tz:1},'a','A'),b=point({...origin(),y:4,tx:2,ty:2,tz:1},'b','B'),doc={...blank(),rig:{aimMode:'target'},points:[a,b]};
 view.draw(doc,a,null,null,1.5);view.onion(true,1,1,.5);
 assert.ok(strokes.some(s=>s.style==='#70aaff'&&s.alpha===.16));assert.ok(strokes.some(s=>s.style==='#c8a4ed'&&s.alpha===.26));assert.ok(strokes.some(s=>s.style==='#c3cbd6'&&s.alpha===1));
});

test('ground uses a projected radial fade and restores compositing before drawing rig',()=>{
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 let stops=[],mode='source-over',saved=[],rigMode;
 const ctx=new Proxy({save(){saved.push(mode);},restore(){mode=saved.pop();},createRadialGradient(){return {addColorStop:(...args)=>stops.push(args)};},stroke(){if(this.strokeStyle==='#fff')rigMode=mode;}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>{if(k==='globalCompositeOperation')mode=v;o[k]=v;return true;}});
 const view=mountRoute({getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300})},{select(){}});view.draw(blank(),origin(),null,null);
 assert.deepEqual(stops.at(-1),[1,'rgba(0,0,0,0)']);assert.deepEqual(stops[0],[0,'#000']);assert.equal(rigMode,'source-over');
});
