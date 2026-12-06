import test from 'node:test';
import assert from 'node:assert/strict';
import {bridgePanel} from '../hosting/bridge-panel.mjs';

test('embedded approvals reject other origins, other frames and retired sessions',()=>{
 const listeners={},frames=[],notes=[],ports=[];
 globalThis.window={addEventListener(key,cb){listeners[key]=cb}};
 globalThis.document={createElement(tag){assert.equal(tag,'iframe');return {setAttribute(){},contentWindow:{},remove(){this.isConnected=false}}}};
 const panel=bridgePanel('wifi',{append(frame){frame.isConnected=true;frames.push(frame)}},x=>notes.push(x),p=>ports.push(p),()=>{});
 const local='http://127.0.0.1:8766',port={};
 const send=(source,origin,data='rig-ready')=>listeners.message({source,origin,data,ports:[port]});
 try{
  panel.open();assert(panel.linked);const one=frames[0].contentWindow;
  send(one,'https://example.org');send({},local);send(one,local,'receiver-ready');assert.equal(ports.length,0);
  panel.open();send(one,local);assert.equal(ports.length,0);
  const two=frames[1].contentWindow;send(two,local,'bridge-mounted');assert.equal(notes.at(-1),'');
  send(two,local);assert.deepEqual(ports,[port]);assert(frames[1].hidden);send(two,local);assert.equal(ports.length,1);
  panel.close();send(two,local);assert.equal(ports.length,1);assert(!panel.linked);
 }finally{panel.close();delete globalThis.window;delete globalThis.document}
});
