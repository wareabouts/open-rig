// Usage: node research/replay_rehearsal.mjs path/to/gimbal-rehearsal-capture.json
import fs from 'node:fs';
import {validate,sample} from '../usb_web/sequence.mjs';
const capture=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
if(capture.kind!=='simulation'||!Array.isArray(capture.frames))throw Error('Expected a simulation capture, not a hardware log.');
validate(capture.shot);
let worst=0;
for(const frame of capture.frames){
 if(!Number.isFinite(frame.t)||!frame.pose)throw Error('Invalid frame');
 const expected=sample(capture.shot,frame.t).pose;
 for(const k of ['x','y','heading','pan','tilt']){
  if(!Number.isFinite(frame.pose[k]))throw Error('Invalid pose');
  worst=Math.max(worst,Math.abs(expected[k]-frame.pose[k]));
 }
}
console.log(JSON.stringify({frames:capture.frames.length,maxCoordinateDifference:worst,pass:worst<1e-6},null,2));
if(worst>=1e-6)process.exitCode=1;
