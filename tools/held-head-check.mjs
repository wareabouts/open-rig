// One supervised, USB-only head gesture. All writes pass ordinary operator rules.
// The actual CloudLink and mountLiveGimbal implement the protocol and key handling.
// For real key/focus events in Chrome, use the hosted app's ?bench=1 instead.
import {execFileSync} from 'node:child_process';
import {openSync,writeSync,closeSync} from 'node:fs';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import {CloudLink} from '../hosting/cloud-link.mjs';
import {apiKey,db,watchReport} from '../hosting/cloud-auth.mjs';
import {fault} from '../hosting/cloud-history.mjs';
import {mountLiveGimbal} from '../usb_web/live-gimbal.js';

const limit=75,holdMs=1400;
class BenchError extends Error{constructor(code){super(code);this.code=code;}}
const refuse=code=>{throw new BenchError(code);};
export function physical(b,base){
 return b?.firmware==='base-remote-v1'&&b.wifi_connected===true&&b.battery_valid===false&&Number.isFinite(b.battery_adc_mv)&&b.battery_adc_mv>=0&&b.battery_adc_mv<200&&
  ['armed','moving','releasing','teach_active','menu_open','stop_button_pressed'].every(k=>b[k]===false)&&b.left_rate===0&&b.right_rate===0&&
  b.gimbal==='connected'&&b.gimbal_status_fresh===true&&Number.isInteger(b.left_pulses)&&Number.isInteger(b.right_pulses)&&
  (!base||b.cloud_boot===base.cloud_boot&&b.left_pulses===base.left_pulses&&b.right_pulses===base.right_pulses&&b.stop_count===base.stop_count);
}
const idle=b=>b?.gimbal_moving===false&&b.gimbal_stopping===false;
const fresh=b=>Number.isFinite(b?.cloud_time)&&Date.now()-b.cloud_time>=-100&&Date.now()-b.cloud_time<500;
async function operatorAuth(){
 let google;try{google=execFileSync('gcloud',['auth','print-access-token','--quiet'],{encoding:'utf8',stdio:['ignore','pipe','ignore'],timeout:12000}).trim();}catch{refuse('developer_login_unavailable');}
 const resp=await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signInWithIdp?key='+apiKey,{method:'POST',redirect:'error',signal:AbortSignal.timeout(6500),headers:{'Content-Type':'application/json'},body:JSON.stringify({requestUri:'https://openrig-cd7c9.web.app',autoCreate:false,returnSecureToken:true,postBody:new URLSearchParams({providerId:'google.com',access_token:google}).toString()})});
 if(!resp.ok)refuse('google_credential_not_accepted_by_firebase');
 const v=await resp.json();if(v.providerId!=='google.com'||!v.idToken||v.email!=='alexdfiel@gmail.com')refuse('operator_not_authorized');
 return v.idToken;
}
function globals(token){
 const contents=new Map([['openrig.operator',JSON.stringify({token,expires:Date.now()+90000})]]),elements=new Map();
 const node=()=>({value:'75',textContent:'',append(){},querySelectorAll(){return [];}});
 globalThis.sessionStorage={getItem:k=>contents.get(k)||null,removeItem:k=>contents.delete(k),setItem:(k,v)=>contents.set(k,v)};
 globalThis.document={hidden:false,hasFocus:()=>true,createElement:node,getElementById(id){if(!elements.has(id))elements.set(id,node());return elements.get(id);}};
 return node();
}
export function validSlot(line,side){
 if(['PRESENT','SESSION','BYE','HEARTBEAT','JSTOP'].includes(line))return true;
 if(/^JSTART [1-9]\d{0,9} 600 300 75$/.test(line)||/^JEND [1-9]\d{0,9}$/.test(line))return true;
 const m=/^J [1-9]\d{0,9} [1-9]\d{0,9} (-?\d+) 0$/.exec(line);
 return !!m&&+m[1]===(side==='left'?-limit:limit);
}
const onlyStaleOrEmpty=c=>c==null||Number.isFinite(c.at)&&Date.now()-c.at>8000;
export async function run({side,token,emit,readWrite=db,watch=watchReport}){
 const container=globals(token);
 const registry=await readWrite('rigRegistry'),entries=Object.entries(registry||{});
 if(entries.length!==1||!(/^[A-Za-z0-9]{20,36}$/).test(entries[0][0])||!(/^[a-f0-9]{12}$/).test(entries[0][1]))refuse('expected_one_registered_rig');
 const [[unit,rig]]=entries,path='rigLive/'+unit+'/';
 const initial=(await readWrite(path+'report'))?.board,old=await readWrite(path+'control');
 if(!physical(initial)||!idle(initial)||initial.cloud_owner!==false||initial.rig_id!==rig||!onlyStaleOrEmpty(old))refuse('check_usb_power_head_and_existing_owner');
 if(Date.now()-initial.cloud_time>12000||Date.now()-initial.cloud_time< -100||!Number.isFinite(initial.cloud_time))refuse('no_recent_idle_report');
 let stage='claim',releaseAt=0,link,gimbal,lastOrder=0,starts=0,timer,gestureTimer,stopped=false,apiError,down=false;
 function verifyBoard(b){return physical(b,initial)&&b.rig_id===rig;}
 const request=async(p,m='GET',v)=>{
  if(p!==path+'report'&&p!==path+'control')refuse('wrong_path');
  if(m==='GET'){
   const result=await readWrite(p);
   if(p.endsWith('/report')&&stage==='claim'&&(!verifyBoard(result?.board)||!idle(result.board)||result.board.cloud_owner&&result.board.cloud_session!==link?.frame?.session))refuse('rig_changed_before_claim');
   return result;
  }
  if(m!=='PUT'||p!==path+'control'||!link.frame||v.session!==link.frame.session||v.boot!==initial.cloud_boot)refuse('wrong_control_target');
  const rows=v.events.split('|').filter(Boolean).map(r=>r.split(','));
  const ours=link.confirmed&&link.board.cloud_session===v.session&&link.board.cloud_owner===true;
  for(const [num,,line] of rows){
   if(!validSlot(line,side))refuse('unexpected_control');
   if(+num<=lastOrder)continue;
   if(line.startsWith('JSTART')||line.startsWith('J ')){
    if(stage!=='held'||!ours||!link.fresh||!verifyBoard(link.board)||Date.now()>releaseAt)refuse('motion_guard');
    if(line.startsWith('JSTART')&&++starts!==1)refuse('second_start');
   }
   lastOrder=+num;
  }
  return readWrite(p,m,v);
 };
 link=new CloudLink(()=>true,()=>{},request,watch);
 const safeStop=()=>{stopped=true;if(down){emit('cancel',side);down=false;}stage='cleanup';if(gimbal)gimbal.stop();};
 const interrupt=()=>safeStop();
 process.once('SIGINT',interrupt);process.once('SIGTERM',interrupt);
 try{
  await link.connect(unit);
  const api=async(p,b)=>{try{return await link.request(p,b);}catch(e){if(e.code!=='held_input_needs_report')apiError=e;throw e;}};
  api.cloudHeadStatus=()=>link.active?{board:link.board,age:link.age(),session:link.frame.session,owned:link.confirmed&&link.board?.cloud_session===link.frame.session&&!link.idleWriteFailures&&!link.frame.closing}:null;
  gimbal=mountLiveGimbal({container,schedule:(fn,ms)=>gestureTimer=setInterval(fn,ms),api});
  timer=setInterval(()=>{if(link.active&&!link.frame.closing)link.status().catch(e=>apiError=e);},250);
  async function state(){
   if(stopped||apiError)refuse(stopped?'interrupted':'control_error_'+fault(apiError));
   if(!link.active)refuse('cloud_disconnected');
   const b=link.board;
   if(!verifyBoard(b))refuse('power_base_or_head_changed');
   if(link.confirmed&&b.cloud_owner&&b.cloud_session===link.frame.session){
    gimbal.update(b,link.fresh,true,!link.fresh&&link.age()>=500&&link.age()<725,true);
    return b;
   }
   if(stage!=='claim')refuse('owner_lost');
  }
  const until=Date.now()+5200;
  while(true){
   const b=await state();if(b&&link.fresh&&idle(b))break;
   if(Date.now()>until)refuse('fresh_owner_timeout');await sleep(25);
  }
  const key='arrow'+side;
  stage='held';down=true;releaseAt=Date.now()+holdMs;
  emit('down',side);gimbal.key(key,true);
  // The key-up has its own timer, independent of network reads and acks.
  const up=()=>{if(!down)return;down=false;stage='released';emit('up',side);gimbal.key(key,false);};
  const releaseTimer=setTimeout(up,holdMs);let beat=Date.now();
  try{
   while(down){await state();
    if(Date.now()-beat>=250&&link.fresh){beat=Date.now();link.request('/api/action',{action:'heartbeat'}).catch(e=>apiError=e);}
    await sleep(25);
   }
  }finally{clearTimeout(releaseTimer);if(down)safeStop();}
  const settle=Date.now()+5000;
  while(true){
   const b=await state();
   if(link.fresh&&idle(b)&&b.cloud_time>=releaseAt+350&&starts===1&&b.head_ok?.[0]>initial.head_ok?.[0]&&b.head_ok?.[1]>initial.head_ok?.[1]&&b.head_ok?.[2]+b.head_ok?.[3]>initial.head_ok?.[2]+initial.head_ok?.[3]){emit('idle_after_release',side);break;}
   if(Date.now()>settle)refuse('no_fresh_start_update_release_receipts');await sleep(30);
  }
 }finally{
  if(timer)clearInterval(timer);if(gestureTimer)clearInterval(gestureTimer);
  if(down)safeStop();stage='cleanup';
  try{if(link.active)await link.close();}finally{link.clear();process.off('SIGINT',interrupt);process.off('SIGTERM',interrupt);}
 }
}

async function main(args){
 const usage='node --experimental-eventsource tools/held-head-check.mjs --usb-only --run-one-hold left|right [--token-stdin]';
 const flags=new Set(args);const side=args[2];
 if(args[0]!=='--usb-only'||args[1]!=='--run-one-hold'||!['left','right'].includes(side)||args.length>(flags.has('--token-stdin')?4:3)||args[3]&&args[3]!=='--token-stdin'){console.error(usage);return 2;}
 if(typeof EventSource!=='function')refuse('enable_node_eventsource');
 let token;
 if(flags.has('--token-stdin')){
  if(process.stdin.isTTY)refuse('do_not_paste_token_into_terminal');let s='';for await(const b of process.stdin){s+=b;if(s.length>12000)refuse('invalid_token');}
  token=s.trim();if(!/^eyJ[\w-]+\.[\w-]+\.[\w-]+$/.test(token))refuse('invalid_token');
 }else token=await operatorAuth();
 const start=Date.now(),file=fileURLToPath(new URL('../runs/held-key-'+start+'-'+side+'.jsonl',import.meta.url));
 const fd=openSync(file,'wx',0o600);console.log(file);
 const emit=(edge,direction,reason)=>{const now=Date.now();writeSync(fd,JSON.stringify({kind:'browser_edge',edge,side:direction,ts:now/1000,at_ms:now,elapsed_ms:now-start,...(reason?{reason}:{})})+'\n');};
 try{await run({side,token,emit});emit('done',side);return 0;}catch(e){emit('failed',side,e instanceof BenchError?e.code:fault(e));throw e;}finally{closeSync(fd);}
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 main(process.argv.slice(2)).then(code=>process.exit(code)).catch(e=>{console.error(e instanceof BenchError?e.code:fault(e));process.exit(1);});
}
