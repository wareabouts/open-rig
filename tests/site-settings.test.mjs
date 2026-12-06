import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {permitted} from '../usb_web/receiver.mjs';
import {encodeNote} from '../usb_web/field-notes.mjs';
const read=name=>readFileSync(new URL('../usb_web/'+name,import.meta.url),'utf8');

test('playback cannot disable removed toolbar controls at startup',()=>{
  const disabled=read('studio.js').split('\n').find(l=>l.includes("['capture','reference'"));
  const html=read('index.html');
  for(const [,id] of disabled.matchAll(/'([\w-]+)'/g))assert(html.includes('id="'+id+'"'),id);
  assert(!html.includes('import-file'));
});
test('receiver permission is limited to video and exact paths',()=>{
 for(const path of ['/api/action','/api/session','/api/video/../session','http://example.org/api/video'])
  for(const post of [true,false])assert(!permitted(path,post));
 assert(permitted('/api/video/frame',false)&&!permitted('/api/video/frame',true));
 assert(permitted('/api/video/start',true)&&!permitted('/api/video/start',false));
});
test('cloud notes preserve anchors but omit surrounding text and secret attributes',()=>{
 const n=encodeNote({text:'My comment',targets:[{text:'secret',data:{pointId:'p1',secret:'abc'}}],agent:'secret'});
 assert(!JSON.stringify(n).includes('secret'));
 assert.equal(JSON.parse(n.context).targets[0].data.pointId,'p1');
});
test('network form uses bounded UTF-8 hex fields on USB',async()=>{
 const {wifiFields}=await import('data:text/javascript;base64,'+Buffer.from(read('connections.js')).toString('base64'));
 assert.equal(wifiFields({ssid:'a ö',password:'12345678'}),'6120c3b6 3132333435363738');
 assert.throws(()=>wifiFields({ssid:'ö'.repeat(20),password:'12345678'}));
});
test('Wi-Fi approval excludes files, provisioning, video and wheel configuration',async()=>{
 const {permitted}=await import('../usb_web/wifi-client.mjs');
 for(const path of ['/api/session','/api/video','/api/provision_wifi','/api/site-pair'])
   assert(!permitted(path,{}));
 assert(!permitted('/api/base',{kind:'configure'}));
 assert(permitted('/api/action',{action:'stop'}));
});
