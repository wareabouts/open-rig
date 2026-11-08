// Video-only template tracking and bounded simulated framing. No transport imports.
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
export function gray(rgba){const out=new Float32Array(rgba.length/4);for(let i=0;i<out.length;i++)out[i]=.299*rgba[i*4]+.587*rgba[i*4+1]+.114*rgba[i*4+2];return out;}
function patch(pixels,width,height,cx,cy,size){const values=[];for(let y=-size;y<=size;y++)for(let x=-size;x<=size;x++)values.push(pixels[clamp(Math.round(cy+y),0,height-1)*width+clamp(Math.round(cx+x),0,width-1)]);const mean=values.reduce((a,b)=>a+b,0)/values.length;return values.map(v=>v-mean);}
export function selectTemplate(pixels,width,height,x,y,size=6){const cx=clamp(x,0,1)*(width-1),cy=clamp(y,0,1)*(height-1),data=patch(pixels,width,height,cx,cy,size),contrast=Math.sqrt(data.reduce((s,v)=>s+v*v,0)/data.length);if(contrast<10)throw Error('Choose a subject with more texture or contrast. Click a detailed edge on the video.');return {data,size,width,height,x:cx,y:cy,contrast};}
export function trackTemplate(pixels,template,radius=20){const {width,height,size,data}=template;let best=Infinity,position=null;const candidates=[];for(let y=Math.max(size,Math.round(template.y-radius));y<=Math.min(height-size-1,template.y+radius);y++)for(let x=Math.max(size,Math.round(template.x-radius));x<=Math.min(width-size-1,template.x+radius);x++){const p=patch(pixels,width,height,x,y,size);let error=0;for(let i=0;i<data.length;i++)error+=(data[i]-p[i])**2;error=Math.sqrt(error/data.length);candidates.push({x,y,error});if(error<best){best=error;position={x,y};}}if(!position)return {confidence:0,x:template.x/(width-1),y:template.y/(height-1)};const second=Math.min(...candidates.filter(p=>Math.hypot(p.x-position.x,p.y-position.y)>size).map(p=>p.error));const quality=clamp(1-best/Math.max(20,template.contrast*2),0,1),distinct=clamp((second-best)/Math.max(10,template.contrast*.2),0,1),confidence=quality*distinct;if(confidence>=.45)Object.assign(template,position);return {x:position.x/(width-1),y:position.y/(height-1),confidence};}
export class FramingController {
 constructor(){this.queue=[];this.pan=0;this.tilt=0;}
 reset(){this.queue=[];this.pan=this.tilt=0;}
 step(target,now,dt,settings){
  if(!target||now-target.receivedAt>500||target.confidence<.45){this.reset();return {pan:0,tilt:0,state:target?'lost':'waiting'};}
  this.queue.push({at:now,target});while(this.queue.length>1&&this.queue[1].at<=now-settings.delay*1000)this.queue.shift();
  const delayed=this.queue[0];if(delayed.at>now-settings.delay*1000)return {pan:0,tilt:0,state:'delayed'};
  const axis=e=>Math.abs(e)<=settings.deadzone?0:clamp((e-Math.sign(e)*settings.deadzone)*120,-settings.speed,settings.speed);
  const alpha=1-Math.exp(-Math.min(dt,.1)/Math.max(.02,settings.smoothing));
  this.pan+=(axis(delayed.target.x-settings.x)-this.pan)*alpha;this.tilt+=(axis(settings.y-delayed.target.y)-this.tilt)*alpha;
  return {pan:this.pan,tilt:this.tilt,state:'tracking'};
 }
}
export function applyFraming(pose,velocity,dt,limits){const next={...pose};next.pan=clamp(pose.pan+velocity.pan*dt,limits.panMin??-90,limits.panMax??90);next.tilt=clamp(pose.tilt+velocity.tilt*dt,limits.tiltMin??-45,limits.tiltMax??45);return next;}
