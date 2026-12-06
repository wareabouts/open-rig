// Firebase web API key identifies the project. RTDB rules enforce ownership.
const key='AIzaSyAQ2vxsLr-md3q-yoyf_4rK6bnsRPcHcYw', credential='openrig-field-identity';
const db='https://openrig-cd7c9-default-rtdb.firebaseio.com/fieldNotes/';
let session, signing;
async function request(url,options={}){
  let r;
  try{r=await fetch(url,{...options,cache:'no-store',signal:AbortSignal.timeout(10000)})}
  catch{throw Error('Firebase didn’t respond. Check your internet connection and retry.')}
  if(!r.ok){
    session=null;
    throw Error('Firebase rejected the request ('+r.status+'). Retry, or copy the note and ask the project owner to check access.');
  }
  return r.json();
}
async function signIn(){
  let token;
  try{token=localStorage.getItem(credential)}
  catch{throw Error('Allow site storage to remember your private note access, then retry.')}
  if(token&&session?.token===token&&Date.now()<session.until)return session;
  const data=token?
    await request('https://securetoken.googleapis.com/v1/token?key='+key,{
      method:'POST',body:new URLSearchParams({grant_type:'refresh_token',refresh_token:token})}):
    await request('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key='+key,{
      method:'POST',headers:{'Content-Type':'application/json'},body:'{"returnSecureToken":true}'});
  token=data.refreshToken||data.refresh_token;
  const uid=data.localId||data.user_id,auth=data.idToken||data.id_token;
  if(!token||!uid||!auth)throw Error('Firebase sign-in failed. Retry.');
  try{localStorage.setItem(credential,token)}
  catch{throw Error('Enable site storage or free space, then retry.')}
  return session={token,uid,auth,until:Date.now()+50*60000};
}
function identity(){
  if(!signing)signing=(globalThis.navigator?.locks?navigator.locks.request(credential,signIn):signIn())
    .finally(()=>{signing=null});
  return signing;
}
function bounds(rect){
  if(!rect)return undefined;
  return Object.fromEntries(['x','y','w','h'].filter(k=>Number.isFinite(rect[k])).map(k=>[k,Math.round(rect[k])]));
}
export function encodeNote(n){
  const short=x=>typeof x==='string'?x.slice(0,64):undefined;
  const targets=(n.targets||[]).slice(0,25).map(t=>({
    id:short(t.id),component:short(t.component),tag:short(t.tag),
    data:{pointId:short(t.data?.pointId),rig:short(t.data?.rig)},rect:bounds(t.rect)
  }));
  const context=JSON.stringify({targets,region:bounds(n.region),viewport:bounds(n.viewport),
    device:short(n.device),via:short(n.via),workspace:short(n.workspace)});
  if(context.length>12000)throw Error('Remove a few targets and retry.');
  return {context,text:n.text.trim(),status:n.status==='done'?'done':'open',createdAt:n.createdAt||Date.now()};
}
export async function fieldNotes(n){
  const {uid,auth}=await identity();
  const url=id=>db+uid+id+'.json?auth='+encodeURIComponent(auth);
  if(n){
    if(!/^[a-f0-9-]{36}$/.test(n.id))throw Error('Invalid note ID. Copy the text into a new field note.');
    return request(url('/'+n.id),{method:'PUT',body:JSON.stringify(encodeNote(n))});
  }
  const rows=await request(url(''));
  return Object.entries(rows||{}).map(([id,{context,...row}])=>({...JSON.parse(context),...row,id}))
    .sort((a,b)=>b.createdAt-a.createdAt);
}

export function mountNoteList(){
  const $=id=>document.getElementById(id),refresh=$('refresh-notes'),list=$('notes-list'),status=$('notes-status');
  const legacy=$('old-notes');
  async function run(button,task){
    button.disabled=true;status.textContent='Contacting Firebase…';
    try{await task();status.textContent='Up to date in Firebase.'}
    catch(e){status.textContent=e.message}
    finally{button.disabled=false}
  }
  async function render(){
    const notes=await fieldNotes();
    list.replaceChildren();
    for(const n of notes){
      const row=document.createElement('div'),b=document.createElement('button');
      row.className='note-row';row.textContent=n.status+' · '+n.text;
      b.textContent=n.status==='done'?'Reopen':'Mark done';
      b.onclick=()=>run(b,async()=>{await fieldNotes({...n,status:n.status==='done'?'open':'done'});await render()});
      row.append(b);list.append(row);
    }
    if(!notes.length)list.textContent='Use Field note to mark an element.';
  }
  refresh.onclick=()=>run(refresh,render);
  try{
    const old=JSON.parse(localStorage.getItem('openrig-preview-notes-v1')||'[]');
    if(!old.length)return;
    legacy.hidden=false;
    for(const n of old){
      const p=document.createElement('p');
      const anchors=(n.targets||[]).map(t=>[t.component,t.id,t.text].filter(Boolean).join(' · '));
      p.textContent=[n.status,n.text,...anchors].join(' — ');legacy.append(p);
      if(n.status!=='done'){
        const done=document.createElement('button');done.textContent='Mark older note done';
        done.onclick=()=>{
          try{
            const rows=JSON.parse(localStorage.getItem('openrig-preview-notes-v1'));
            rows.find(r=>r.id===n.id).status='done';
            localStorage.setItem('openrig-preview-notes-v1',JSON.stringify(rows));
            n.status='done';p.textContent=['done',n.text,...anchors].join(' — ');done.remove();
          }catch{status.textContent='Couldn’t update this browser copy. Allow site storage and retry.'}
        };
        p.append(done);
      }
    }
    const button=document.createElement('button');
    button.textContent='Copy these notes to Firebase';legacy.append(button);
    button.onclick=()=>run(button,async()=>{
      const ids=new Set((await fieldNotes()).map(n=>n.id));
      for(const n of old)if(!ids.has(n.id))await fieldNotes({...n,createdAt:Date.parse(n.createdAt)||Date.now()});
      await render();legacy.open=false;
    });
  }catch{status.textContent='Could not read older notes. Allow site storage and reload.'}
}
