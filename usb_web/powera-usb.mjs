// Direct input for the project's PowerA 20d6:200d. No installed driver or library.
// Protocol facts and review scope: docs/CONTROLLER-INPUT.md.
export function decodePowerA(data){
 if(!data || data.byteLength<18 || data.getUint8(0)!==0x20)return null;
 const size=data.getUint8(3);
 if(size<14 || size>=128 || size+4>data.byteLength || (data.getUint8(1)&0xc0))return null;
 const axis=offset=>{const n=data.getInt16(offset,true);return n/(n<0?32768:32767);};
 const buttons=Array.from({length:17},()=>({pressed:false,value:0}));
 for(let i=0;i<4;i++){const down=!!(data.getUint8(4)&(16<<i));buttons[i]={pressed:down,value:Number(down)};}
 return {connected:true,mapping:'standard',index:-1,id:'PowerA wired · direct USB',axes:[axis(10),-axis(12)||0,axis(14),-axis(16)||0],buttons};
}
export class PowerAUsb{
 constructor(usb,now=()=>performance.now()){this.usb=usb;this.now=now;this.device=null;this.pad=null;this.lastAt=0;this.reports=0;this.message='';this.generation=0;usb?.addEventListener?.('disconnect',event=>{if(event.device===this.device){this.disconnect();this.message='Controller unplugged. Reconnect the cable and click Connect PowerA USB.';}});}
 // GIP can report changes only; a steady held stick is not a missing heartbeat.
 sample(){return this.device?this.pad:null;}
 async disconnect(){++this.generation;const device=this.device;this.device=null;this.pad=null;if(device)try{await device.close();}catch{} }
 async connect(){
  if(!this.usb)throw Error('Direct USB needs Chrome. Open this app in Chrome and retry.');
  // Request must happen inside the click gesture, before any asynchronous cleanup.
  const chosen=await this.usb.requestDevice({filters:[{vendorId:0x20d6,productId:0x200d}]});
  if(chosen.vendorId!==0x20d6||chosen.productId!==0x200d)throw Error('Select the PowerA 20d6:200d controller.');
  await this.disconnect();const generation=this.generation;this.reports=0;this.message='Opening PowerA USB…';this.device=chosen;
  try{
   await chosen.open();if(!chosen.configuration)await chosen.selectConfiguration(1);
   const intf=chosen.configuration.interfaces.find(x=>x.interfaceNumber===0);
   const alt=intf?.alternates.find(x=>x.interfaceClass===255&&x.endpoints.some(e=>e.direction==='in'&&e.type==='interrupt')&&x.endpoints.some(e=>e.direction==='out'&&e.type==='interrupt'));
   if(!alt)throw Error('Expected PowerA input interface is missing.');
   await chosen.claimInterface(intf.interfaceNumber);await chosen.selectAlternateInterface(intf.interfaceNumber,alt.alternateSetting);
   const input=alt.endpoints.find(e=>e.direction==='in'&&e.type==='interrupt'),output=alt.endpoints.find(e=>e.direction==='out'&&e.type==='interrupt');
   // Enable input and the indicator; no rumble, firmware updates or rig commands.
   for(const bytes of [[5,32,0,1,0],[10,32,1,3,0,1,20]]){
    const result=await chosen.transferOut(output.endpointNumber,new Uint8Array(bytes));
    if(result.status!=='ok')throw Error('Controller initialization was not accepted.');
   }
   this.message='PowerA opened · move both sticks to verify input.';
   this.readLoop(chosen,input,generation);
  }catch(error){await this.disconnect();this.message='USB connection failed. Close Steam and other controller apps, reconnect the cable, then retry. '+error.message;throw Error(this.message);}
 }
 async readLoop(device,input,generation){
  try{
   while(this.device===device&&generation===this.generation){
    const result=await device.transferIn(input.endpointNumber,Math.min(64,input.packetSize));
    if(this.device!==device||generation!==this.generation)return;
    if(result.status!=='ok')throw Error('USB input transfer failed.');
    const pad=decodePowerA(result.data);
    if(pad){this.pad=pad;this.lastAt=this.now();this.reports++;this.message='PowerA direct USB connected';}
   }
  }catch(error){if(generation===this.generation){await this.disconnect();this.message='Controller disconnected. Reconnect the USB cable and click Connect PowerA USB. '+error.message;}}
 }
}
