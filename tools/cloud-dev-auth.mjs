// Served only by the loopback developer server. No cloud credentials or network calls.
const unit='DevelopmentRig00000000000001', rig='0000000000fe';
const board={firmware:'base-remote-v1',protocol:3,base:true,rig_id:rig,build:'combined-rc-v40',
 cloud_boot:'00000000000000fe',cloud_owner:false,cloud_session:'',armed:false,arm_id:1,hold_id:0,
 calibrated:true,battery_valid:true,battery_percent:75,connect_enables_drive:true,status_fresh:true,
 gimbal:'disconnected',gimbal_status_fresh:false,wifi_connected:true,teach_active:false,menu_open:false};
let lastOrder=0,lastSeen=0,lastMotionAt=-Infinity;
export const operator=()=>({email:'Local developer · simulated rig'});
export function signOut(){throw Error('This simulator has no Google session.');}
export const googleLogin=signOut,finishLogin=signOut;
export function deviceIdentity(){throw Error('USB pairing is disabled in this simulator.');}
export async function db(path,method='GET',value){
 if(path.startsWith('rigDiagnostics/'+unit+'/')&&method==='PUT')return null;
 if(path==='rigRegistry'&&method==='GET')return {[unit]:rig};
 const now=Date.now(),uptime=Math.round(performance.now());
 if(board.moving||board.gimbal_moving)lastMotionAt=now;
 const motionActive=board.moving||board.gimbal_moving||now-lastMotionAt<=3500;
 if(now-lastSeen>(motionActive?700:8000)){board.armed=board.moving=board.gimbal_moving=board.cloud_owner=false;}
 if(path==='rigLive/'+unit+'/report'&&method==='GET')return {at:now,board:{...board,cloud_time:now,uptime_ms:uptime}};
 if(path!=='rigLive/'+unit+'/control'||method!=='PUT'||value.boot!==board.cloud_boot)throw Error('Unavailable in this simulator.');
 if(board.cloud_session!==value.session){lastOrder=0;board.cloud_session=value.session;}
 for(const e of value.events.split('|')){
  const [n,t,line]=e.split(',');if(+n<=lastOrder||Math.abs(uptime-t)>650)continue;lastOrder=+n;
  const [verb]=line.split(' ');
  if(verb==='SESSION')board.cloud_owner=true;
  if(!board.cloud_owner)continue;
  lastSeen=now;
  if(['BSTART','B','BRELEASE','BEND','JSTART','J','JEND'].includes(verb))lastMotionAt=now;
  if(verb==='HEARTBEAT')board.armed=true;
  if(verb==='BYE')board.cloud_owner=false;
  if(verb==='STOP'||verb==='BYE')board.moving=board.gimbal_moving=board.armed=false;
  if(verb==='B')board.moving=true;
  if(['BRELEASE','BEND'].includes(verb))board.moving=false;
  if(verb==='CONNECT'||verb==='DISCONNECT'){board.gimbal_status_fresh=verb==='CONNECT';board.gimbal=board.gimbal_status_fresh?'connected':'disconnected';}
  if(verb==='J'&&board.gimbal_status_fresh)board.gimbal_moving=true;
  if(verb==='JEND'||verb==='JSTOP')board.gimbal_moving=false;
 }
}

export function watchReport(_path,_next,fallback){fallback('simulated');return ()=>{};}
