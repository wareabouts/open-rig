// Execute the real tracking loop with a deterministic 10 ms local response.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('web/tracking.js','utf8');
const loop=source.slice(source.indexOf('async function trackLoop('),source.indexOf("$('tracking').onclick="));
const responseMs=Number(process.argv[2]||10);
let now=0,nextFrameRequests=0;
const context={tracking:true,trackingGeneration:1,measurements:[],frame:()=>({}),
 visionRequest:async()=>{now+=responseMs;return {valid:false,message:'fixture',capture_epoch_ms:now};},
 $:()=>({checked:false}),drawTrackerOverlay:()=>{},plotMeasurements:()=>{},clearTrackerOverlay:()=>{},
 frameClock:{next:()=>{nextFrameRequests++;}},performance:{now:()=>now},Date:{now:()=>now}};
vm.createContext(context);
vm.runInContext(loop+'; trackLoop(1)',context).then(()=>{
 assert.equal(nextFrameRequests,1,'Exactly one fresh frame must be scheduled after response');
 console.log('Tracking loop requests the next video frame after processing; no timer backlog');
});
