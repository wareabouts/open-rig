// Presentation state only. Never feed this output into measurements or controls.
class OverlayHold {
  constructor(){this.reset();}
  reset(){this.last=null;}
  sample(result,now,predict=false){
    if(result.valid && now-result.capture_epoch_ms<200)this.last=result;
    const age=this.last?Math.max(0,now-this.last.capture_epoch_ms):Infinity;
    if(result.valid && age<100)return {pose:result,held:false,alpha:1,age};
    if(age>=500)return {pose:result,held:false,alpha:1,age};
    const forecasts=predict && age<=100 && this.last?.motion_estimate?.forecasts;
    const forecast=forecasts?.length?forecasts.reduce((a,b)=>Math.abs(a.horizon_ms-age)<Math.abs(b.horizon_ms-age)?a:b):null;
    return {predicted:!!forecast,pose:{...this.last,...(forecast||{}),valid:false,detections:[]},held:true,alpha:age<=200?1:(500-age)/300,age};
  }
}
