import {test} from 'node:test';
import assert from 'node:assert/strict';
import {guides,steps,shouldWelcome} from '../hosting/help.mjs';
const root='https://openrig-cd7c9.web.app/';
test('welcome appears only on ordinary first entry and leaves connection links alone',()=>{
  assert.ok(shouldWelcome(null,new URL(root),false));
  for(const [seen,path,open] of [['done','',false],[null,'#wifi',false],[null,'#phone',false],[null,'?upgrade',false],[null,'',true]])
    assert.equal(shouldWelcome(seen,new URL(root+path),open),false);
});
test('every guide includes click steps and a recovery action',()=>{
  const items=guides.flatMap(([,rows])=>rows);
  assert.equal(items.length,8); assert.ok(steps.length<=5);
  for(const [name,lines,retry] of items){assert.ok(name&&lines.length>=3&&retry.length>20);}
});
import {controlId} from '../hosting/help-targets.mjs';
test('all four welcome steps have distinct controls and no movement step',()=>{
  assert.deepEqual(steps.map(s=>controlId(s[3])),['#plan-tab','#help-tab','#esp-status','#upgrade']);
  assert.doesNotMatch(steps.flat().join(' '),/wheels raised/i);
});
