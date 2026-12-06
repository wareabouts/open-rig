// ESP32 ROM only. No stub, mass erase, arbitrary address or user-supplied image.
import {isolated,sleep} from './serial.mjs';
const hex=bytes=>Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
function words(...values){
  return values.flatMap(x=>[x&255,x>>>8&255,x>>>16&255,x>>>24]);
}
export function packet(op,data,sum=0){
  const bytes=[192];
  for(const x of [0,op,data.length&255,data.length>>>8,...words(sum),...data]){
    if(x===192)bytes.push(219,220);
    else if(x===219)bytes.push(219,221);
    else bytes.push(x);
  }
  bytes.push(192);
  return Uint8Array.from(bytes);
}
class Rom{
  constructor(rig){
    this.rig=rig;
    let bytes=[],escape=false;
    rig.raw=chunk=>{
      for(let x of chunk){
        if(x===192){
          if(!escape && bytes.length>=12 && bytes[0]===1 && bytes.length===8+bytes[2]+256*bytes[3])
            this.reply?.(bytes);
          bytes=[];escape=false;
        }else if(x===219)escape=true;
        else{
          if(escape)x=x===220?192:219;
          escape=false;
          if(bytes.length<512)bytes.push(x);
        }
      }
    };
  }
  async call(op,data,sum=0,ms=3000){
    let timeout;
    const received=new Promise((resolve,reject)=>{
      timeout=setTimeout(()=>reject(Error('ESP32 timed out on command '+op+'.')),ms);
      this.reply=b=>{
        if(b[1]!==op)return;
        if(b.at(-4))reject(Error('ESP32 rejected command '+op+' (code '+b.at(-3)+').'));
        else resolve(b);
      };
    });
    try{
      const [b]=await Promise.all([received,this.rig.writer.write(packet(op,data,sum))]);
      return b;
    }finally{clearTimeout(timeout);this.reply=null;}
  }
  async reset(download){
    const signals=(d,r)=>this.rig.port.setSignals({dataTerminalReady:d,requestToSend:r});
    await signals(false,true);await sleep(120);
    await signals(download,false);await sleep(80);
    await signals(false,false);
  }
  async enter(){
    for(let i=0;i<3;i++){
      await this.reset(true);await sleep(250);
      for(let attempt=0;attempt<3;attempt++)try{await this.call(8,[7,7,18,32,...Array(32).fill(85)],0,800);return;}catch{}
    }
    throw Error('Bootloader did not respond. Hold BOOT during the next connection attempt and release at “Checking board”.');
  }
  async register(address){
    const b=await this.call(10,words(address));
    return new DataView(Uint8Array.from(b).buffer).getUint32(4,true);
  }
  async md5(address,size){
    const b=await this.call(19,words(address,size,0,0),0,20000);
    return String.fromCharCode(...b.slice(8,-4)).toLowerCase();
  }
  async check(id){
    if(await this.register(0x40001000)!==0x00f01d83)throw Error('Only classic ESP32 is supported.');
    const efuse=0x3ff5a000;
    const mac=words(await this.register(efuse+4),await this.register(efuse+8)).slice(0,6);
    if(hex(mac)!==id)throw Error('Board identity changed. Choose the original rig.');
    if((await this.register(efuse)&0x07f00000)||(await this.register(efuse+24)&0x30))
      throw Error('Protected ESP32. Use the original signed update procedure.');
    await this.call(13,words(0,0));
    await this.call(11,words(0,4194304,65536,4096,256,65535));
    if(await this.md5(0x8000,3072)!=='a542b7b97958192dd0382a933a1515bf')
      throw Error('Different flash layout. Use the desktop firmware tools for this board.');
  }
}
export async function update(rig,image,release,{confirmed,recovery,save,progress}){
  const id=recovery||rig.board?.rig_id;
  if(!confirmed || rig.updating || !id)throw Error('Confirm USB-only power and select an OpenRig first.');
  const digest=hex(new Uint8Array(await crypto.subtle.digest('SHA-256',image)));
  if(digest!==release.sha256 || image.length!==release.size || image.length>0x280000 ||
     image[0]!==233 || image[12]!==0 || image[13]!==0)throw Error('Firmware integrity check failed. Reload and retry.');
  if(rig.updating || (rig.board ? !rig.fresh||rig.board.rig_id!==id||!isolated(rig.board) : !recovery))
    throw Error('Stop the rig and isolate all external power. Reconnect with USB only.');
  rig.updating=true;rig.at=-Infinity;
  const rom=new Rom(rig);
  let writing=false;
  try{
    progress('Opening bootloader',0);await rom.enter();
    progress('Checking board and partition map',0);await rom.check(id);
    save(id); // Persist recovery BEFORE erase.
    const count=Math.ceil(image.length/1024);
    progress('Preparing application slot',0);
    writing=true;
    await rom.call(2,words(count*1024,count,1024,65536),0,60000);
    for(let seq=0;seq<count;seq++){
      const block=new Uint8Array(1024).fill(255);
      block.set(image.subarray(seq*1024,(seq+1)*1024));
      await rom.call(3,[...words(1024,seq,0,0),...block],block.reduce((a,b)=>a^b,239));
      progress('Writing firmware',Math.floor(95*(seq+1)/count));
    }
    progress('Verifying flash',96);
    if(await rom.md5(65536,image.length)!==release.md5)throw Error('Flash readback failed.');
    rig.raw=null;rig.line='';
    progress('Restarting and checking firmware',99);
    await rom.reset(false);
    await rig.wait(b=>b.build===release.build && b.rig_id===id,15000);
    save(null);progress('Verified '+release.build,100);
  }catch(e){
    if(!writing)await rom.reset(false).catch(()=>{});
    throw Error(e.message+(writing?' Keep external power off. Reconnect the same board and retry the update.':' No firmware was written.'));
  }finally{rig.raw=null;rig.updating=false;}
}
