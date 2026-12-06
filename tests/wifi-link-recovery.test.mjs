import test from 'node:test';
import assert from 'node:assert/strict';
import {wifiLink} from '../hosting/wifi-link.mjs';

test('a confirmed dead rig session releases the panel and allows a fresh approval',async()=>{
 const events={},frames=[],notices=[];
 globalThis.window={addEventListener(k,f){events[k]=f}};
 globalThis.document={createElement(){return {setAttribute(){},contentWindow:{},remove(){this.isConnected=false}}}};
 const link=wifiLink({host:{append(f){frames.push(f);f.isConnected=true}},live:()=>true,changed:m=>notices.push(m)});
 let reply,closed=false;
 const port={close(){closed=true},postMessage(m){queueMicrotask(()=>port.onmessage({data:{id:m.id,...reply}}))}};
 try{
  link.open();events.message({origin:'http://127.0.0.1:8766',source:frames[0].contentWindow,data:'rig-ready',ports:[port]});
  reply={value:{usb:'connected',board_age:1.05,board:{}}};await link.status();
  assert.match(notices.at(-1),/Local Wi-Fi linked.*Release controls/);assert(link.active);
  reply={value:{usb:'connected',board_age:null,board:{}}};await link.status();
  assert.match(notices.at(-1),/first rig reading/);
  reply={error:'Temporary bridge delay'};await link.status();assert(link.active);
  reply={error:'Local Wi-Fi stopped reporting. Release controls and reconnect.',ended:true};
  await link.status();assert(!link.active);assert(closed);assert.match(notices.at(-1),/Release controls/);
  link.open();assert.equal(frames.length,2);assert(!link.active);
 }finally{await link.close();delete globalThis.window;delete globalThis.document}
});
