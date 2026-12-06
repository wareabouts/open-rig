// Allowlist user preferences. Never persist power confirmations, device
// permissions, passwords, Live mode, holds or commands.
const prefix='openrig:control:';
export function readSetting(key,fallback){
  try{return localStorage.getItem(prefix+key)??fallback;}catch{return fallback;}
}
let warned=false;
export function remember(key,value){
  try{localStorage.setItem(prefix+key,String(value));}
  catch{
    if(!warned && typeof document!=='undefined'){
      warned=true;
      const info=document.createElement('p');info.setAttribute('role','alert');
      info.textContent='Preferences could not be saved. Enable site storage or free space, then adjust the control again.';
      document.querySelector('.toolbar, main')?.prepend(info);
    }
  }
}
export function readNumber(key,fallback,min,max){
  const v=readSetting(key,null);
  if(v===null||!/^\d*\.?\d+$/.test(v))return fallback;
  const n=Number(v);
  return n>=min&&n<=max?n:fallback;
}
export function applyPreferences(root=document){
  const fire=(e,event)=>e.dispatchEvent(new Event(event,{bubbles:true}));
  for(const id of ['aim-speed','rc-gimbal-speed','rc-steering','rc-source','speed','acceleration','deceleration',
                   'aim-edit-axis','repeat','onion-before','onion-after']){
    const e=root.getElementById(id);if(!e)continue;
    const event=e.type==='range'?'input':'change';
    const saved=readSetting(id,null);
    if(saved!==null){
      if(e.type==='checkbox')e.checked=saved==='true';
      else if(e.options){if(Array.from(e.options).some(o=>o.value===saved))e.value=saved;}
      else e.value=readNumber(id,e.value,Number(e.min),Number(e.max));
      fire(e,event);
    }
    e.addEventListener(event,()=>remember(id,e.type==='checkbox'?e.checked:e.value));
  }
  for(const id of ['view-onion','view-follow']){
    const e=root.getElementById(id);if(!e)continue;
    const enabled=()=>e.getAttribute('aria-pressed');
    if(readSetting(id,enabled())!==enabled())e.click();
    e.addEventListener('click',()=>remember(id,enabled()));
  }
}
