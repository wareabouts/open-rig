const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('web/timeline.js','utf8');
const clock=source.slice(source.indexOf('let clockRun='),source.indexOf('function animateTimeline'));
function run(code){const context=vm.createContext({state:{position:{id:'a',elapsed:0,status:'moving'}},performance:{now:()=>context.time},time:0});vm.runInContext(code,context);const read=()=>vm.runInContext('visualElapsed()',context);read();context.time=150;const before=read();context.state.position.elapsed=.11;context.time=160;const after=read();assert.ok(after>=before,`playhead moved backward: ${before} -> ${after}`);context.state.position={id:'b',elapsed:0,status:'moving'};assert.equal(read(),0);}
const old="let sampleElapsed=null,sampleReceived=0;function visualElapsed(){const p=state.position;if(p.elapsed!==sampleElapsed){sampleElapsed=p.elapsed;sampleReceived=performance.now();}return sampleElapsed+Math.min(.35,(performance.now()-sampleReceived)/1000);}";
try{run(old);throw Error('Old implementation unexpectedly passed');}catch(e){if(!e.message.includes('playhead moved backward'))throw e;console.log('RED old clock:',e.message);}
run(clock);console.log('PASS current clock: monotonic interpolation and reset on new run');
