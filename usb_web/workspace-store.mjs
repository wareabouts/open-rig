// Keep recoverable copies separate from the current draft. Never overwrite an
// invalid draft merely because the page booted with an empty fallback.
export function createWorkspaceStore(storage){
 return {
  load(key,validate){const raw=storage.getItem(key);if(!raw)return null;return validate(JSON.parse(raw));},
  save(key,doc){const value=JSON.stringify(doc),old=storage.getItem(key);if(old&&old!==value)storage.setItem(key+'-backup',old);storage.setItem(key,value);},
  recover(key,validate){const raw=storage.getItem(key+'-backup');if(!raw)throw Error('No recovery copy is available. The draft is preserved. Try the other workspace or contact the project owner.');const doc=validate(JSON.parse(raw));const broken=storage.getItem(key);if(broken)storage.setItem(key+'-before-recovery',broken);storage.setItem(key,raw);return doc;},
  view(key,value){if(value!==undefined){storage.setItem(key+'-view',JSON.stringify(value));return value;}try{return JSON.parse(storage.getItem(key+'-view')||'null');}catch{return null;}}
 };
}
