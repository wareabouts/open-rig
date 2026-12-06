// Native browser inputs. No hardware calls or dependencies in this module.
export function stick(x,y,deadzone=.12){
 if(!Number.isFinite(x)||!Number.isFinite(y))return {x:0,y:0};
 const length=Math.hypot(x,y);if(length<=deadzone)return {x:0,y:0};
 const scale=Math.min(1,(length-deadzone)/(1-deadzone))/length;
 return {x:x*scale,y:y*scale};
}
export function mixDrive(forward,turn,speed,steering=.5){
 forward=Math.max(-1,Math.min(1,forward));turn=Math.max(-1,Math.min(1,turn));
 // Full steering in place; gentler steering while translating. Scale the pair
 // together at the limit to preserve curvature rather than clip a wheel.
 const t=turn*(1-Math.abs(forward)*(1-steering));
 const l=forward+t,r=forward-t,scale=Math.max(1,Math.abs(l),Math.abs(r));
 return {left:Math.round(l/scale*speed),right:Math.round(r/scale*speed)};
}
export class ControllerInput {
 constructor(){this.identity=null;this.blocked=true;}
 reset(){this.blocked=true;}
 read(pad,enabled){
  const zero={forward:0,turn:0,pan:0,tilt:0,stop:false,ready:false};
  if(!pad?.connected){this.identity=null;this.reset();return {...zero,message:'Press a controller button to detect it. If absent, reconnect it.'};}
  if(pad.mapping!=='standard'||pad.axes.length<4){this.reset();return {...zero,message:`${pad.id}: unsupported stick mapping. Use a standard gamepad mode, then reconnect.`};}
  const identity=pad.index+':'+pad.id;
  if(identity!==this.identity){this.identity=identity;this.reset();}
  const l=stick(pad.axes[0],pad.axes[1]),r=stick(pad.axes[2],pad.axes[3]);
  const stop=!!pad.buttons[1]?.pressed; // B / circle, standard mapping.
  if(!enabled||stop)this.reset();
  if(enabled&&!stop&&!l.x&&!l.y&&!r.x&&!r.y)this.blocked=false;
  if(this.blocked)return {...zero,stop,message:enabled?'Center both sticks to resume.':'Controller preview only. Select Live base to drive.'};
  return {forward:-l.y,turn:l.x,pan:r.x,tilt:-r.y,stop,ready:true,message:'Left stick: base · right stick: gimbal · B / circle: Stop'};
 }
}
