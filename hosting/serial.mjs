export const sleep = ms => new Promise(resolve=>setTimeout(resolve,ms));
export function isRig(b){
  return b?.firmware==='base-remote-v1' && b.protocol===3 && b.base===true &&
    /^combined-rc-v\d+$/.test(b.build) && /^[0-9a-f]{12}$/.test(b.rig_id);
}
export function isolated(b){
  return isRig(b) && ['moving','releasing','armed','gimbal_moving','teach_active','battery_valid'].every(k=>b[k]===false)
    && Number.isFinite(b.battery_adc_mv) && b.battery_adc_mv<200;
}

export class SerialRig {
  constructor(port){this.port=port;this.at=-Infinity;this.line='';this.failure='';}
  get fresh(){return !this.failure && !this.raw && performance.now()-this.at<500;}
  async open(){
    await this.port.open({baudRate:115200,bufferSize:16384});
    this.writer=this.port.writable.getWriter();
    this.reader=this.port.readable.getReader();
    this.pump=this.read();
  }
  async read(){
    const decode=new TextDecoder();
    try{
      while(true){
        const {done,value}=await this.reader.read();
        if(done)break;
        if(this.raw){this.raw(value);continue;}
        const lines=(this.line+decode.decode(value,{stream:true})).split('\n');
        this.line=lines.pop().slice(-16384);
        for(const line of lines){
          let b;
          try{b=JSON.parse(line);}catch{continue;}
          if(!isRig(b))continue;
          if(this.board && this.board.rig_id!==b.rig_id)throw Error('Device changed.');
          this.at=performance.now();this.board=b;
        }
      }
    }catch(e){this.failure=e.message;}
    finally{this.failure ||= 'USB disconnected.';this.reader.releaseLock();}
  }
  async wait(test=()=>true,timeout=8000){
    const limit=performance.now()+timeout;
    while(performance.now()<limit && !this.failure){
      if(this.fresh && test(this.board))return this.board;
      await sleep(50);
    }
    throw Error(this.failure || 'No matching OpenRig status. Close other USB or Wi-Fi controllers, check the data cable and reconnect.');
  }
  send(line){
    if(!this.fresh || this.updating)throw Error('USB status unavailable. Release controls and reconnect.');
    if(this.writer.desiredSize<0 && !/^(STOP|BEND|JSTOP)/.test(line))throw Error('USB busy. Release controls and retry.');
    return this.writer.write(new TextEncoder().encode(line+'\n'));
  }
  async close(){
    if(!this.pump)return;
    this.at=-Infinity;
    try{await this.reader.cancel();}catch{}
    await this.pump;
    this.writer.releaseLock();
    await this.port.close();
  }
}
