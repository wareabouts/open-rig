const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const elements=new Map();
const context={setInterval(){},ready:()=>true,tracking:true,measurements:[{valid:true,capture_epoch_ms:Date.now()}],online:true,stop(){},controls(){},command(){},state:{position:{id:'speed-probe',status:'complete',active:false,legs:[]}},$:id=>{if(!elements.has(id))elements.set(id,{value:'0',textContent:'',setAttribute(){}});return elements.get(id)}};
vm.createContext(context);vm.runInContext(fs.readFileSync('web/positioning.js','utf8'),context);
vm.runInContext('positioningRun={};positionControls()',context);
assert.equal(elements.get('positionStop').disabled,false);
console.log('Starting positioning after a speed result does not throw.');
