// X3 SE velocity probes, opcode 0x67. Magnitudes from runs/speed-map.csv.
// Rows are raw magnitude, positive/negative pan rates, positive/negative pitch rates (degrees/s).
const rates=[
 [0,0,0,0,0],[50,3.00,2.98,1.22,1.12],[75,4.40,4.45,1.73,1.83],
 [100,5.85,5.30,2.47,2.44],[150,9.44,8.16,3.70,3.66],[200,13.44,11.11,4.89,4.90],
 [280,19.12,15.79,6.83,6.85],[400,28.04,23.74,9.82,9.82],[480,24.62,24.47,11.83,11.98]
];
export function headRate(axis,raw){
 if(!Number.isFinite(raw))return 0;
 const index=(axis==='pan'?1:3)+(raw<0?1:0),v=Math.min(480,Math.abs(raw));
 const i=rates.findIndex(row=>row[0]>=v);if(i<=0)return 0;
 const a=rates[i-1],b=rates[i];
 return Math.sign(raw)*(a[index]+(b[index]-a[index])*(v-a[0])/(b[0]-a[0]));
}
export function aimRates(x,y,speed){
 const k=speed/Math.max(1,Math.hypot(x,y));
 return {pan:headRate('pan',x*k),tilt:headRate('tilt',y*k)};
}
// Relative physical feedback, anchored to the current scene when Live opens.
export class LiveAim{
 reset(){this.last=null;}
 sample(pose,b){
  if(!b||b.gimbal!=='connected'){this.reset();return;}
  if(!b.gimbal_status_fresh||!(b.gimbal_angle_age_ms<1200)||!Number.isFinite(b.gimbal_encoder_deg?.[0]))return;
  const pan=b.gimbal_encoder_deg[0],pitch=b.gimbal_pitch_deg;
  if(this.last&&this.last.boot===b.boot_id){
   pose.pan-=((pan-this.last.pan+540)%360)-180;
   if(Number.isFinite(pitch)&&Number.isFinite(this.last.pitch))pose.tilt+=pitch-this.last.pitch;
  }
  this.last={boot:b.boot_id,pan,pitch};
 }
}
