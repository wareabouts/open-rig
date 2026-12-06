import test from 'node:test';
import assert from 'node:assert/strict';
import {stick,mixDrive,ControllerInput} from '../usb_web/rc-input.mjs';
const pad=(axes=[0,0,0,0])=>({id:'test',index:0,mapping:'standard',connected:true,axes,buttons:[]});
test('stick center noise, invalid values and diagonal stay bounded',()=>{
 assert.deepEqual(stick(.02,-.03),{x:0,y:0});assert.deepEqual(stick(NaN,0),{x:0,y:0});
 const d=stick(1,1);assert.ok(Math.hypot(d.x,d.y)<=1.000001);
 assert.ok(stick(.5,0).x>0&&stick(.5,0).x<.5);
});
test('moving turns retain forward travel, while neutral turns pivot',()=>{
 assert.deepEqual(mixDrive(1,0,200),{left:200,right:200});
 assert.deepEqual(mixDrive(1,1,200),{left:200,right:67});
 assert.deepEqual(mixDrive(0,1,200),{left:200,right:-200});
 assert.deepEqual(mixDrive(-1,-1,200),{left:-200,right:-67});
});
test('controller needs neutral after connect, Stop, loss and mode change',()=>{
 const input=new ControllerInput(),p=pad([0,-1,1,0]);
 assert.equal(input.read(p,true).ready,false);
 assert.equal(input.read(pad(),true).ready,true);
 let r=input.read(p,true);assert.equal(r.forward,1);assert.equal(r.pan,1);
 p.buttons[1]={pressed:true};assert.equal(input.read(p,true).stop,true);
 p.buttons=[];assert.equal(input.read(p,true).ready,false);
 input.read(pad(),true);input.read(null,true);assert.equal(input.read(p,true).ready,false);
 input.read(pad(),true);input.read(p,false);assert.equal(input.read(p,true).ready,false);
});
test('unknown mapping cannot authorize driving',()=>{
 const input=new ControllerInput();assert.equal(input.read({...pad(),mapping:''},true).ready,false);
});
