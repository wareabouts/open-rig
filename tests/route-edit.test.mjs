import test from 'node:test';
import assert from 'node:assert/strict';
import {mountRoute} from '../usb_web/route-view.js';
import {blank,point,origin,independentTracks} from '../usb_web/sequence.mjs';
function setup(aim=false,split=false){
 globalThis.devicePixelRatio=1;globalThis.ResizeObserver=class{observe(){}};
 let menus=[],labels=[],arcs=[],commits=[],previews=[],cancelled=0;
 const ctx=new Proxy({fillText:(...args)=>labels.push(args),arc:(...args)=>arcs.push(args),clearRect:()=>{arcs=[];}},{get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>(o[k]=v,true)});
 const canvas={getContext:()=>ctx,getBoundingClientRect:()=>({width:800,height:300,left:0,top:0}),setPointerCapture(){}};
 const doc={...blank(),points:[point(origin(),'a','A'),point({...origin(),y:2},'b','B')]};
 if(aim){doc.rig={...doc.rig,aimMode:'target'};doc.points.forEach((p,i)=>Object.assign(p,{tx:i+1,ty:1,tz:1}));}
 if(split)independentTracks(doc);
 const view=mountRoute(canvas,{contextMenu:m=>menus.push(m),select(){},commit:d=>commits.push(d),preview:d=>previews.push(d),cancel:()=>cancelled++});view.view('top');view.draw(doc,origin(),'a',null);
 return {view,menus,labels,canvas,doc,commits,previews,arcs:()=>arcs,cancelled:()=>cancelled};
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

test('aim handle drag shapes XYZ curves without moving the base or changing timing',()=>{
 const s=setup(true),[x,y]=s.arcs().find(a=>a[2]===6&&a[0]!==400);
 s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x+25,y-20));s.canvas.onpointerup();
 const d=s.commits[0];assert.ok(d,'Handle must commit');
 assert.ok(d.points[1].curves.tx[1]>0);assert.ok(d.points[1].curves.ty[1]>0);
 assert.equal(d.points[1].curves.tz[1],0);
 for(let i=0;i<2;i++)for(const k of ['x','y','heading','duration','wait','tx','ty','tz'])assert.equal(d.points[i][k],s.doc.points[i][k]);
 assert.equal(d.points[1].curves.tx[0],d.points[1].curves.tz[0]);
});
test('aim height drag edits Z only and cancellation discards the target draft',()=>{
 const s=setup(true);s.view.aimAxis('z');const label=s.labels.find(l=>l[0]==='Aim A'),x=label[1]-5,y=label[2]+5;
 s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x,y-25));s.canvas.onpointerup();
 const p=s.commits[0].points[0];assert.ok(p.tz>1);assert.equal(p.tx,1);assert.equal(p.ty,1);
 const t=setup(true);t.view.aimAxis('z');const l=t.labels.find(l=>l[0]==='Aim A');t.canvas.onpointerdown(event(l[1]-5,l[2]+5));t.canvas.onpointermove(event(l[1]-5,l[2]-20));t.canvas.onpointercancel();assert.equal(t.commits.length,0);assert.equal(t.cancelled(),1);
});
test('aim handle height drag preserves XY while changing the vertical curve',()=>{
 const s=setup(true);s.view.aimAxis('z');const [x,y]=s.arcs().find(a=>a[2]===6&&a[0]!==400);
 s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x,y-25));s.canvas.onpointerup();const c=s.commits[0].points[1].curves;
 assert.ok(c.tz[1]>0);assert.equal(c.tx[1],0);assert.equal(c.ty[1],0);
});

test('right-click opens the correct base or aim menu without starting a drag',()=>{
 const s=setup(true),[x,y]=s.arcs()[0];assert.equal(s.commits.length,0);
 s.canvas.onpointerdown({...event(x,y),button:2});s.canvas.onpointerup();assert.equal(s.menus[0].aim,false);assert.equal(s.menus[0].id,'a');
 const l=s.labels.find(l=>l[0]==='Aim A');s.canvas.onpointerdown({...event(l[1]-5,l[2]+5),button:2});s.canvas.onpointerup();assert.equal(s.menus[1].aim,true);assert.equal(s.menus[1].id,'a');
 s.canvas.onpointerdown({...event(1,1),button:2});s.canvas.onpointerup();assert.equal(s.menus.length,2);
});

test('right drag pans even over a vertex and opens no easing menu',()=>{
 const s=setup(),[x,y]=s.arcs()[0];s.canvas.onpointerdown({...event(x,y),button:2});s.canvas.onpointermove(event(x+30,y+20));s.canvas.onpointerup();s.canvas.oncontextmenu(event(x+30,y+20));
 assert.equal(s.menus.length,0);assert.equal(s.commits.length,0);assert.equal(s.arcs()[0][0],x+30);assert.equal(s.arcs()[0][1],y+20);
});

test('aim gizmo constrains X/Y/Z drags including height in top view',()=>{
 for(const [label,key] of [['X','tx'],['Y','ty'],['Z','tz']]){
  const s=setup(true),l=s.labels.find(l=>l[0]==='Aim A'),center=[l[1]-5,l[2]+5];
  s.canvas.onpointerdown(event(...center));s.canvas.onpointerup();
  const tip=s.labels.findLast(l=>l[0]===label);assert.ok(tip);
  const end=[tip[1]-5,tip[2]+5],dx=end[0]-center[0],dy=end[1]-center[1];
  const x=center[0]+dx*.8,y=center[1]+dy*.8;
  s.canvas.onpointerdown(event(x,y));s.canvas.onpointermove(event(x+dx*.3,y+dy*.3));s.canvas.onpointerup();
  const p=s.commits[0]?.points[0];assert.ok(p,`${label} handle commits`);assert.ok(p[key]>s.doc.points[0][key]);
  for(const k of ['tx','ty','tz','x','y','duration'].filter(k=>k!==key))assert.equal(p[k],s.doc.points[0][k]);
 }
});

test('spatial aim edits use the gimbal list after track migration',()=>{
 const s=setup(true,true),l=s.labels.find(l=>l[0]==='Aim A');s.canvas.onpointerdown(event(l[1]-5,l[2]+5));s.canvas.onpointermove(event(l[1]+25,l[2]-15));s.canvas.onpointerup();
 assert.deepEqual(s.commits[0].points,s.doc.points);assert.notEqual(s.commits[0].gimbalPoints[0].tx,s.doc.gimbalPoints[0].tx);
});
