import {fieldNotes,mountNoteList} from './field-notes.mjs';
import {toast} from './ui-tools.js';
// Element anchors map data-component roots to the modules listed in docs/APP.md.
export function describe(element){
 const e=element.closest('button,input,textarea,select,[data-component],section,form,[role]')||element;
 const r=e.getBoundingClientRect();
 return {id:e.id,tag:e.tagName,component:e.closest('[data-component]')?.dataset.component||'Studio',text:(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,80),data:{...e.dataset},rect:{x:r.x,y:r.y,w:r.width,h:r.height}};
}
export function mountFeedback({api,receipt,icon}){
 mountNoteList();
 const root=document.createElement('div');root.dataset.feedbackLayer='';root.id='feedback-layer';document.body.append(root);
 let mode=null,targets=[],elements=[],region=null,down=null,noteId=null,via='field-note',recognition=null;
 const styles=document.createElement('style');styles.textContent=`
 #feedback-layer{position:fixed;inset:0;pointer-events:none;z-index:50}#feedback-layer.find,#feedback-layer.pick{box-shadow:inset 0 0 0 3px var(--bad);background:#0005}
 #feedback-pill{pointer-events:auto;position:absolute;top:8px;left:50%;transform:translateX(-50%);display:flex;gap:6px;align-items:center;padding:8px;background:var(--surface);border:1px solid var(--border-strong);border-radius:6px;font-size:13px;white-space:nowrap}
 #feedback-composer{pointer-events:auto;position:absolute;right:12px;top:65px;width:min(360px,calc(100vw - 24px));padding:12px;background:var(--surface);border:1px solid var(--accent);border-radius:6px;box-shadow:0 8px 30px #0008}
 #feedback-composer .drag-handle{cursor:move;touch-action:none;display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}#feedback-composer textarea{height:120px;resize:vertical;font-size:14px}#feedback-composer .targets{font-size:12px;margin:8px 0;max-height:100px;overflow:auto}#feedback-composer .targets div{display:flex;align-items:center;gap:5px;margin:4px 0}#feedback-composer .targets span{flex:1}
 .feedback-mark{position:absolute;border:2px solid var(--accent);color:var(--bg);background:transparent;pointer-events:none}.feedback-mark span{background:var(--accent);padding:0 3px;font-size:11px}
 `;document.head.append(styles);
 const inside=e=>e.target.closest('[data-feedback-layer]');
 function cancel(){recognition?.stop();mode=null;root.className='';root.replaceChildren();targets=[];elements=[];region=null;down=null;}
 function marks(){root.querySelectorAll('.feedback-mark').forEach(e=>e.remove());targets.forEach((t,i)=>{const m=document.createElement('div');m.className='feedback-mark';Object.assign(m.style,{left:t.rect.x+'px',top:t.rect.y+'px',width:t.rect.w+'px',height:t.rect.h+'px'});m.innerHTML='<span>'+(i+1)+'</span>';root.append(m);});}
 function pill(){
  root.replaceChildren();root.className=mode;
  const p=document.createElement('div');p.id='feedback-pill';p.innerHTML=mode==='find'?'Find it, then <button id="fb-ready">✓</button>':'Pick an element <button id="fb-whole">Whole screen</button>';
  p.insertAdjacentHTML('beforeend','<button id="fb-cancel" aria-label="Cancel field note">'+icon('close')+'</button>');root.append(p);
  p.onpointerdown=e=>e.stopPropagation();p.querySelector('#fb-cancel').onclick=cancel;
  if(mode==='find')p.querySelector('#fb-ready').onclick=()=>{mode='pick';pill();};else p.querySelector('#fb-whole').onclick=()=>compose();
 }
 function compose(){
  mode='compose';root.className='';noteId=crypto.randomUUID();
  root.replaceChildren();const c=document.createElement('div');c.id='feedback-composer';
  c.innerHTML='<div class="drag-handle"><strong>Field note</strong><button id="fb-close" aria-label="Cancel note">'+icon('close')+'</button></div><div class="targets"></div><textarea id="fb-text" maxlength="2000" placeholder="What should change here?"></textarea><div class="tools"><button id="fb-save" class="primary" disabled>Save note</button><button id="fb-copy">Copy text</button><button id="fb-mic" hidden>'+icon('mic')+' Dictate</button></div><p role="status" id="fb-state" class="muted">Save sends this note and selected control locations to Firebase.</p>';
  root.append(c);function chips(){const list=c.querySelector('.targets');list.replaceChildren();targets.forEach((t,i)=>{const row=document.createElement('div'),label=document.createElement('span');label.textContent=(i+1)+'. '+t.component+' · '+t.text;row.append(label);const up=document.createElement('button');up.textContent='↑';up.title='Select parent element';up.onclick=()=>{if(elements[i]?.parentElement){elements[i]=elements[i].parentElement;targets[i]=describe(elements[i]);chips();marks();}};const remove=document.createElement('button');remove.textContent='×';remove.title='Remove target';remove.onclick=()=>{targets.splice(i,1);elements.splice(i,1);chips();marks();};row.append(up,remove);list.append(row);});}
  chips();marks();const text=c.querySelector('textarea'),save=c.querySelector('#fb-save');
  try{text.value=localStorage.getItem('open-gimbal-feedback-draft')||'';}catch{}
  text.oninput=()=>{save.disabled=!text.value.trim();try{localStorage.setItem('open-gimbal-feedback-draft',text.value);}catch{}};text.oninput();
  c.querySelector('#fb-close').onclick=cancel;
  c.querySelector('#fb-copy').onclick=async()=>{try{await navigator.clipboard.writeText(text.value);c.querySelector('#fb-state').textContent='Text copied';}catch{c.querySelector('#fb-state').textContent='Select and copy the text above; clipboard access is unavailable.';}};
  save.onclick=async()=>{
   if(!text.value.trim()||save.disabled)return;save.disabled=true;
   const value=text.value.trim(),coarse=matchMedia('(pointer:coarse)').matches;
   const note={id:noteId,text:value,targets:targets.map((t,i)=>elements[i]?.isConnected?describe(elements[i]):t),region,status:'open',route:location.pathname+(document.documentElement.dataset.uiDesign?'?design='+document.documentElement.dataset.uiDesign:''),viewport:{w:innerWidth,h:innerHeight},device:coarse?(innerWidth<700?'mobile':'tablet'):'desktop',via,workspace:document.body.dataset.workspace};
   recognition?.stop();c.inert=true;
   c.querySelector('#fb-state').textContent='Saving to Firebase…';
   try{
    await fieldNotes(note);
    if(c.isConnected){
     try{localStorage.removeItem('open-gimbal-feedback-draft')}catch{}
     cancel();
    }
    receipt('Field note saved in Firebase');toast('Field note saved');
   }catch(e){
    c.inert=false;save.disabled=false;save.textContent='Retry save';
    c.querySelector('#fb-state').textContent=e.message;
    receipt(e.message,true);
   }
  };
  c.onkeydown=e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter'){e.preventDefault();save.click();}};
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(Speech){const mic=c.querySelector('#fb-mic');mic.hidden=false;mic.onclick=()=>{if(recognition){recognition.stop();recognition=null;return;}recognition=new Speech();recognition.interimResults=false;recognition.onresult=e=>{text.value+=(text.value?' ':'')+e.results[0][0].transcript;text.oninput();};recognition.onerror=()=>c.querySelector('#fb-state').textContent='Microphone unavailable. Allow microphone access to dictate, or type the note.';recognition.onend=()=>recognition=null;recognition.start();};}
  const handle=c.querySelector('.drag-handle');let drag;
  handle.onpointerdown=e=>{if(e.target.closest('button'))return;const r=c.getBoundingClientRect();drag={x:e.clientX-r.x,y:e.clientY-r.y};handle.setPointerCapture(e.pointerId);};
  handle.onpointermove=e=>{if(!drag)return;c.style.right='auto';c.style.left=Math.max(8,Math.min(innerWidth-c.offsetWidth-8,e.clientX-drag.x))+'px';c.style.top=Math.max(8,Math.min(innerHeight-c.offsetHeight-8,e.clientY-drag.y))+'px';};
  handle.onpointerup=()=>drag=null;text.focus();
 }
 document.getElementById('feedback').onclick=()=>{cancel();mode='find';via='field-note';pill();};
 let swallowUntil=0;
 document.addEventListener('pointerdown',e=>{
  if(inside(e))return;
  // The graph owns Alt-drag for proportional retiming; explicit Note picking still works.
  if(!mode&&e.altKey&&e.button===0&&e.target.closest('#curve-plot'))return;
  if(mode==='pick'||e.altKey){e.preventDefault();e.stopImmediatePropagation();down={x:e.clientX,y:e.clientY,target:e.target};via=e.altKey?'alt-click':'field-note';}
  else if(mode==='compose'&&e.shiftKey){e.preventDefault();e.stopImmediatePropagation();targets.push(describe(e.target));elements.push(e.target);compose();}
 },true);
 document.addEventListener('pointermove',e=>{if(!down)return;e.preventDefault();const box=document.getElementById('fb-region')||document.createElement('div');box.id='fb-region';box.className='feedback-mark';Object.assign(box.style,{left:Math.min(down.x,e.clientX)+'px',top:Math.min(down.y,e.clientY)+'px',width:Math.abs(e.clientX-down.x)+'px',height:Math.abs(e.clientY-down.y)+'px'});root.append(box);},true);
 document.addEventListener('pointerup',e=>{
  if(!down)return;e.preventDefault();e.stopImmediatePropagation();swallowUntil=performance.now()+250;
  const d=down;down=null;targets=[];elements=[];
  if(Math.hypot(e.clientX-d.x,e.clientY-d.y)>6){
   region={x:Math.min(d.x,e.clientX),y:Math.min(d.y,e.clientY),w:Math.abs(e.clientX-d.x),h:Math.abs(e.clientY-d.y)};if(via==='alt-click')via='alt-drag';
   document.querySelectorAll('[data-component],button,input,label').forEach(el=>{const r=el.getBoundingClientRect();const overlap=Math.max(0,Math.min(r.right,region.x+region.w)-Math.max(r.left,region.x))*Math.max(0,Math.min(r.bottom,region.y+region.h)-Math.max(r.top,region.y));if(!el.closest('[data-feedback-layer]')&&r.width>=8&&r.height>=8&&overlap>=.6*r.width*r.height&&elements.length<25&&!elements.some(p=>p.contains(el))){elements.push(el);targets.push(describe(el));}});
  }else{elements=[d.target];targets=[describe(d.target)];}
  compose();
 },true);
 document.addEventListener('click',e=>{if(!inside(e)&&performance.now()<swallowUntil){e.preventDefault();e.stopImmediatePropagation();}},true);
 document.addEventListener('contextmenu',e=>{if(e.altKey){e.preventDefault();e.stopImmediatePropagation();if(mode!=='compose'){elements=[e.target];targets=[describe(e.target)];via='alt-click';compose();}}},true);
 document.addEventListener('keydown',e=>{if(mode&&e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();cancel();}},true);
}
