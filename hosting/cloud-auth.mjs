// First-party Firebase REST endpoints. No OAuth or refresh token enters a URL on
// our site or localStorage. The one-use Google callback is bound to this tab.
export const apiKey='AIzaSyAQ2vxsLr-md3q-yoyf_4rK6bnsRPcHcYw';
export const database='https://openrig-cd7c9-default-rtdb.firebaseio.com';
const identity='https://identitytoolkit.googleapis.com/v1/accounts:';
const callback='https://openrig-cd7c9.web.app/auth-return.html';
const userKey='openrig.operator',pendingKey='openrig.google.pending';
export async function jsonRequest(url,options={}){
 const r=await fetch(url,{cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(6000),...options});
 if(!r.ok)throw Object.assign(Error(r.status===401||r.status===403?'Access denied. Check the Google account, rig pairing and whether another controller is connected.':'Request failed ('+r.status+'). Check the connection and retry.'),{status:r.status});
 return r.status===204?null:r.json();
}
const post=(path,data)=>jsonRequest(identity+path+'?key='+apiKey,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
export async function googleLogin(){
 const v=await post('createAuthUri',{providerId:'google.com',continueUri:callback,authFlowType:'CODE_FLOW',customParameter:{prompt:'select_account'}});
 const url=new URL(v.authUri),state=url.searchParams.get('state');
 if(url.origin!=='https://accounts.google.com'||url.searchParams.get('redirect_uri')!==callback||!state||!v.sessionId)throw Error('Google sign-in configuration is incomplete.');
 sessionStorage.setItem(pendingKey,JSON.stringify({state,session:v.sessionId,at:Date.now()}));
 location.assign(url.href);
}
export async function finishLogin(){
 const reply=new URL(location.href),pending=JSON.parse(sessionStorage.getItem(pendingKey)||'null');
 sessionStorage.removeItem(pendingKey);history.replaceState({},'',new URL(callback).pathname);
 if(!pending||Date.now()-pending.at>600000||reply.searchParams.get('state')!==pending.state||!reply.searchParams.has('code'))throw Error('Sign-in cancelled or expired. Return to OpenRig and try again.');
 const v=await post('signInWithIdp',{requestUri:reply.href,sessionId:pending.session,returnSecureToken:true});
 if(v.providerId!=='google.com'||!v.refreshToken||!v.idToken)throw Error('Google sign-in did not complete. Try again.');
 sessionStorage.setItem(userKey,JSON.stringify({email:v.email,refresh:v.refreshToken,token:v.idToken,expires:Date.now()+3000000}));
 try{await db('rigRegistry');}catch(e){if(/Access denied/.test(e.message)){signOut();throw Error('This Google account does not have rig access. Return to OpenRig and choose an approved Google account.');}throw e;}
}
export function operator(){return JSON.parse(sessionStorage.getItem(userKey)||'null');}
export function signOut(){sessionStorage.removeItem(userKey);}
let refreshing;
export async function operatorToken(){
 const u=operator();if(!u)throw Error('Sign in with Google first.');
 if(u.expires>Date.now())return u.token;
 if(!refreshing)refreshing=(async()=>{
  const v=await jsonRequest('https://securetoken.googleapis.com/v1/token?key='+apiKey,{method:'POST',body:new URLSearchParams({grant_type:'refresh_token',refresh_token:u.refresh})});
  if(operator()?.refresh!==u.refresh)throw Error('Account changed. Select the rig again.');
  sessionStorage.setItem(userKey,JSON.stringify({...u,refresh:v.refresh_token,token:v.id_token,expires:Date.now()+3000000}));return v.id_token;
 })().finally(()=>{refreshing=null});return refreshing;
}
export async function db(path,method='GET',value){
 const token=await operatorToken();
 return jsonRequest(database+'/'+path+'.json?auth='+encodeURIComponent(token)+(method==='GET'?'':'&print=silent'),{method,body:value===undefined?undefined:JSON.stringify(value)});
}
export const deviceIdentity=()=>post('signUp',{returnSecureToken:true});

// The rig replaces its complete report with each write. On a partial event or
// broken stream, let the controller resume ordinary authenticated snapshot reads.
export function watchReport(path,receive,unavailable){
 if(!/^rigLive\/[A-Za-z0-9]{20,36}\/report$/.test(path))throw Error('Invalid report path.');
 let source,closed=false;
 const stop=()=>{closed=true;source?.close();};
 const fallback=(type='unavailable')=>{if(!closed){stop();unavailable(type);}};
 operatorToken().then(token=>{
  if(closed)return;
  source=new EventSource(database+'/'+path+'.json?auth='+encodeURIComponent(token));
  source.addEventListener('put',event=>{
   if(closed)return;
   try{const v=JSON.parse(event.data);if(v.path==='/')receive(v.data);else fallback('partial');}catch{fallback('invalid_event');}
  });
  for(const event of ['error','cancel','auth_revoked','patch'])source.addEventListener(event,()=>fallback(event));
 }).catch(()=>fallback('stream_open_failed'));
 return stop;
}
