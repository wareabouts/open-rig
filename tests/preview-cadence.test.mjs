import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
// Exercise the real animation caller with a deterministic 60 Hz clock and no DOM.
function run(){
 const source=readFileSync(new URL('../usb_web/studio.js',import.meta.url),'utf8');
 const tick=source.slice(source.indexOf('function tick(now)'),source.indexOf('\n}requestAnimationFrame(tick);')+2);
 const counts={preview:0,graphRebuild:0,playhead:0};
 const context={cameraTrackView:null,previous:0,workspace:'plan',playing:true,elapsed:0,doc:{},pose:{},referenced:true,lastFrame:0,frames:[],returning:null,
 sample:()=>({pose:{x:0},done:false}),total:()=>100,renderPose:()=>counts.preview++,renderPlayback:()=>{},render:()=>{},receipt:()=>{},
 graphView:{render:()=>counts.graphRebuild++,setTime:()=>counts.playhead++},requestAnimationFrame:()=>{},clone:structuredClone};
 vm.createContext(context);vm.runInContext(tick,context);for(let i=1;i<=60;i++)context.tick(i*1000/60);return counts;
}
test('moving preview updates at display cadence without rebuilding graph geometry',()=>{
 const result=run();console.log('One second at 60 Hz:',result);
 assert.ok(result.preview>=59,`Only ${result.preview} preview updates at 60 Hz`);
 assert.equal(result.graphRebuild,0,'Playback must move the playhead, not rebuild the SVG graph');
});
