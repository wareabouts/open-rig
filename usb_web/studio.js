import {mountBaseRemote} from './base-live.js';
let baseRemote=null;
import {mountCameraTrack} from './camera-track-editor.js';
import {createWorkspaceStore} from './workspace-store.mjs';
import {mountTeaching} from './teaching.js';
import {mountCameraman} from './cameraman.js';
import {mountConnections} from './connections.js';
import {mountCameraMonitor} from './camera-monitor.js';
import {rigDefaults,pivotPose,manualStep} from './motion.mjs';
import {mountRigControls} from './rig-controls.js';
import {mountDivider,mountTooltips,toast} from './ui-tools.js';
import {arrivals,applyPreset} from './curves.mjs';
import {mountRoute} from './route-view.js';
import {mountTrackGraphs} from './graph-editor.js';
import {blank,origin,point,relative,validate,total,sample,stepManual,distanceFactor,MAX_POINTS,motionPlan,invalidateMotion,fitTiming,anchorPathAtHome,independentTracks,trackDoc,aimPoints,insertTrackKey,removeTrackKey} from './sequence.mjs';
import {icon} from './icons.js';
import {mountFeedback} from './feedback.js';
const $=id=>document.getElementById(id);
const store=createWorkspaceStore(localStorage);let corruptDraft=false,cameraman=null;
let cameraTrackView=null;
let rigView=null,manualAim=null,onionSpacing=.5;
let key='open-gimbal-shot-v1',docMode='plan',home=null,returning=null,routeView=null,graphView=null;
let doc=blank(),pose=origin(),selected=null,referenced=false,playing=false,elapsed=0,workspace='plan',kind='forward',transport='usb',snapshot=null,token=null,keys=new Set(),aim={x:0,y:0},history=[],events=[],frames=[],lastFrame=0,pendingEditor=false,captureShot=null;
const remotePreview={points:[],units:'ft'};
const canPreview=()=>total(doc)>0&&(Math.max(doc.points.length,doc.gimbalPoints?.length||0)>=2||(doc.cameraTrack?.keys.length||0)>0);
const clone=x=>structuredClone(x),esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function decorate(root=document){root.querySelectorAll('[data-icon]').forEach(b=>{if(!b.querySelector('svg'))b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon));});}
decorate();
for(const [id,glyph,label] of [['view-fit','frame','Frame the route'],['go-start','start','Go to start'],['play','play','Preview animation'],['pause','pause','Pause preview'],['sim-stop','stop','Stop preview'],['settings','gear','Settings']]){const b=$(id);b.innerHTML=icon(glyph);b.setAttribute('aria-label',label);b.title=label;b.classList.add('icon-button');}

function receipt(message,bad=false){$('notice-text').textContent=message;$('notice').classList.toggle('error',bad);events.push({time:new Date().toISOString(),message});events=events.slice(-300);$('undo').hidden=!history.length;}
function persist(){try{if(corruptDraft)throw Error('Recover or export the damaged draft first.');store.save(key,doc);return true;}catch{receipt("Couldn't save this shot: browser storage is full or unavailable. Export it before closing.",true);return false;}}
try{doc=store.load(key,validate)||blank();}catch{corruptDraft=true;receipt("Couldn't load the saved shot: its format is invalid. Import a backup; the saved data has been kept.",true);}
function change(message,fn){
  if(corruptDraft){receipt('Saved shot is damaged. Open Settings → Recover previous save before editing; the original data is preserved.',true);return;}
  if(playing){receipt('Pause the rehearsal before editing points.',true);return;}
  const before=clone(doc);let fitted;try{fn();validate(doc);fitted=fitTiming(doc);validate(doc);}catch(e){doc=before;receipt(e.message,true);return;}
  history.push({doc:before});history=history.slice(-20);pendingEditor=false;try{localStorage.removeItem('open-gimbal-editor');}catch{}render();
  if(persist()){const unresolved=doc.rig?.autoTiming!==false&&motionPlan(doc)?.requiredScale>1.001;receipt(message+' · saved in this browser'+(unresolved?' · timing limit reached; review Motion issues':''),unresolved);if(fitted?.adjusted)toast('Outside configured rig limits · timing adjusted'+(fitted.remaining?' · review remaining issues':''));}return true;
}
function undo(){if(playing)return;const old=history.pop();if(old){doc=old.doc;if(old.origin){pose=old.origin.pose;home=old.origin.home;elapsed=old.origin.elapsed??0;referenced=old.origin.referenced??true;manualAim=old.origin.manualAim??null;const {otherKey,otherRaw}=old.origin;try{if(otherRaw===null)localStorage.removeItem(otherKey);else localStorage.setItem(otherKey,otherRaw);}catch{receipt('Origin restored here; other draft storage could not be restored. Import its backup.',true);}}if(!old.origin){elapsed=Math.min(elapsed,total(doc));pose=sample(doc,elapsed).pose;}selected=null;pendingEditor=false;try{localStorage.removeItem('open-gimbal-editor');}catch{}render();if(persist())receipt('Undone · shot restored');}}
$('undo').onclick=undo;
function distance(v){return (v/distanceFactor(doc.units)).toFixed(2)+' '+doc.units;}
function newPoint(p=pose){const a=(p.heading+p.pan)*Math.PI/180,t=p.tilt*Math.PI/180;return point({...p,tx:p.x+2*Math.sin(a)*Math.cos(t),ty:p.y+2*Math.cos(a)*Math.cos(t),tz:1.1+2*Math.sin(t)},crypto.randomUUID(),String.fromCharCode(65+doc.points.length%26)+(doc.points.length>=26?'2':''));}
function requireReference(){if(!referenced){receipt('Set Home before capturing your first simulated pose.',true);$('reference').focus();return false;}return true;}
function add(p,message){change(message,()=>{independentTracks(doc);const time=doc.points.length||doc.gimbalPoints.length?total(doc)+3:0;selected=insertTrackKey(doc,'base',time,p,p.id);insertTrackKey(doc,'gimbal',time,p,'g-'+p.id);});}
function render(){
  independentTracks(doc);
  doc.rig={...rigDefaults,...doc.rig};invalidateMotion(doc);routeView?.invalidate();
  $('undo').hidden=!history.length;
  $('aim-edit-tools').hidden=doc.rig.aimMode!=='target';$('onion-unit').textContent=doc.units;$('onion-spacing').value=Number((onionSpacing/distanceFactor(doc.units)).toFixed(3));$('shot-name').value=doc.name;$('feet').classList.toggle('active',doc.units==='ft');$('meters').classList.toggle('active',doc.units==='m');
  rigView?.render();const aimControls=$('aim-controls');if(aimControls){if(workspace==='remote')$('manual-overlay').querySelector('.manual-title').after(aimControls);else $('graph-editor').querySelector('[data-track=gimbal] .graph-tools').after(aimControls);$('aim-mode').value=doc.rig.aimMode;$('world-direction').hidden=doc.rig.aimMode!=='world';$('world-direction').value=doc.rig.worldAim;$('follow-time').hidden=doc.rig.aimMode!=='pov';$('follow-time').value=doc.rig.followTime||.6;$('aim-description').textContent={relative:'Axis curves are relative to the base.',world:'World yaw overrides pan keys. Tilt and roll remain editable.',target:'Drag the aim target in the viewer or edit Aim X/Y/height curves. Pan and tilt are derived.',pov:'Simulated smooth yaw follow. Pan keys set the follow offset; tilt and roll remain authored.'}[doc.rig.aimMode];}$('restore-timing').disabled=playing||!doc.originalTiming;$('fit-timing').disabled=playing;if(aimControls)$('aim-mode').disabled=playing;
  const issues=motionPlan(doc)?.issues||[];
  $('point-count').textContent=doc.points.length+' / '+MAX_POINTS;
  $('relative-label').textContent=kind==='forward'?'Distance ('+doc.units+')':'Angle (°)';
  $('points').innerHTML=doc.points.length?doc.points.map((p,i)=>'<button class="point-row '+(selected===p.id?'selected':'')+(issues.some(issue=>issue.index===i)?' motion-warning':'')+'" data-point-id="'+esc(p.id)+'" data-component="PointRow" aria-pressed="'+(selected===p.id)+'">'+icon('pin')+'<span><strong>'+esc(p.name)+'</strong><small>'+distance(p.x)+' X · '+distance(p.y)+' Y · '+(doc.rig.baseMode==='follow'?sample(doc,arrivals(doc)[i]).pose.heading:p.heading).toFixed(0)+'°</small></span><span>'+ (i?arrivals(doc)[i].toFixed(1)+' s':'Start')+'<small>keyframe</small></span></button>').join(''):'<p class="empty">No poses yet. Capture a pose in Posed Path, add a step in Sequenced Route, or load an example copy.</p>';
  $('points').querySelectorAll('button').forEach(b=>b.onclick=()=>select(b.dataset.pointId));
  const p=doc.points.find(p=>p.id===selected);$('point-editor').hidden=!p;
  document.querySelectorAll('.distance-unit').forEach(el=>el.textContent=doc.units);
  if(p&&!pendingEditor){$('point-x').value=Number((p.x/distanceFactor(doc.units)).toFixed(5));$('point-y').value=Number((p.y/distanceFactor(doc.units)).toFixed(5));$('point-heading').value=doc.rig.baseMode==='follow'&&p.motion!=='pivot'?Number(sample(doc,arrivals(doc)[doc.points.indexOf(p)]).pose.heading.toFixed(3)):p.heading;$('point-name').value=p.name;$('point-motion').value=p.motion||'path';$('duration').value=p.duration;$('wait').value=p.wait;$('pan').value=p.pan;$('tilt').value=p.tilt;$('roll').value=p.roll||0;$('smooth').checked=p.easing==='smooth';}
  $('play').disabled=!canPreview()||playing;$('play').title=!canPreview()?'Save two motion poses or a timed camera key to rehearse.':'Runs a simulated shot; no hardware movement.';
  $('pause').disabled=!playing;$('go-start').disabled=!doc.points.length;
  for(const id of ['capture','reference','example','import','relative-value','point-name','point-x','point-y','point-heading','duration','wait','pan','tilt','roll','smooth','update-base','update-aim','move-here','hold','duplicate','earlier','later','delete'])$(id).disabled=playing;
  $('relative-form').querySelector('button:not([type])').disabled=playing;
  $('edit-form').querySelector('button').disabled=playing;
  for(const id of ['pan','tilt','roll'])$(id).closest('label').hidden=true;$('update-aim').hidden=true;
  $('point-heading').disabled=playing||(doc.rig.baseMode==='follow'&&p?.motion!=='pivot');$('point-heading').title=doc.rig.baseMode==='follow'?'Derived from path; choose an axle turn or keyed rotation to edit.':'Set the keyed base heading.';
  $('reference-status').textContent=home?'Home set · +Y forward':referenced?'Scene origin':'Set Home to drive';
  renderPose();renderPlayback();graphView?.render(elapsed);cameraTrackView?.render();baseRemote?.refresh();
}
function commitEditor(){
  const p=doc.points.find(p=>p.id===selected);if(!p||!pendingEditor)return true;
  if(!$('edit-form').reportValidity())return false;
  const values={x:Number($('point-x').value)*distanceFactor(doc.units),y:Number($('point-y').value)*distanceFactor(doc.units),heading:$('point-heading').disabled?p.heading:Number($('point-heading').value),name:$('point-name').value.trim(),duration:Number($('duration').value),wait:Number($('wait').value),pan:Number($('pan').value),tilt:Number($('tilt').value),roll:Number($('roll').value),easing:$('smooth').checked?'smooth':'linear'};
  if(!values.name){receipt('Enter a name for the selected point.',true);return false;}
  return !!change('Updated '+values.name,()=>{Object.assign(p,values);if(p.motion==='pivot'){const i=doc.points.indexOf(p);if(i){const a=doc.points[i-1],q=pivotPose(a,p.heading-a.heading,doc.rig.offset);p.x=q.x;p.y=q.y;}}});
}
function select(id){if(!commitEditor())return;selected=id;render();}
$('edit-form').oninput=()=>{
 pendingEditor=true;
 try{localStorage.setItem('open-gimbal-editor',JSON.stringify({selected,values:Object.fromEntries(['point-name','point-x','point-y','point-heading','duration','wait','pan','tilt','roll'].map(id=>[id,$(id).value])),smooth:$('smooth').checked}));}catch{receipt('Point edits could not be saved locally. Apply edits and export the shot before closing.',true);}
};
$('edit-form').onsubmit=e=>{e.preventDefault();commitEditor();};
function renderPose(updateReadout=true){
  if(updateReadout)$('pose-readout').textContent='X '+distance(pose.x)+' · Y '+distance(pose.y)+' · rotation '+pose.heading.toFixed(1)+'°\nPan '+pose.pan.toFixed(1)+'° · tilt '+pose.tilt.toFixed(1)+'° · roll '+(pose.roll||0).toFixed(1)+'°';
  const previewDoc=routeView?.getPreview()||graphView?.getPreview()||doc;remotePreview.units=doc.units;remotePreview.rig=workspace==='cameraman'?{...doc.rig,aimMode:'relative'}:doc.rig;routeView?.draw(['remote','cameraman'].includes(workspace)?remotePreview:previewDoc,previewDoc!==doc?sample(previewDoc,elapsed).pose:pose,selected,home,elapsed);
}
function renderPlayback(){
  const length=total(doc);$('progress').max=Math.max(length,.1);$('progress').value=elapsed;
  $('playback-status').textContent=!canPreview()?'Save two motion poses or a timed camera key to rehearse.':(playing?'Rehearsing':elapsed>=length?'Complete':elapsed?'Paused / stopped':'Ready to rehearse')+' · '+elapsed.toFixed(1)+' / '+length.toFixed(1)+' s · simulation only';
}
function stopPreview(message='Rehearsal stopped'){cameraman?.pause();playing=false;returning=null;keys.clear();aim={x:0,y:0};drawAim();render();receipt(message);}
function drawAim(){$('aim-thumb').style.transform='translate('+aim.x*60+'px,'+aim.y*60+'px)';}
$('reference').onclick=()=>{
 if(!commitEditor()||playing)return;
 const oldPose=clone(pose),oldHome=clone(home),oldElapsed=elapsed,oldReferenced=referenced,oldManualAim=manualAim;
 const otherKey=key==='open-gimbal-shot-v1'?'open-gimbal-route-v1':'open-gimbal-shot-v1';let otherRaw=null,other=null,next;
 try{otherRaw=localStorage.getItem(otherKey);if(otherRaw)other=anchorPathAtHome(validate(JSON.parse(otherRaw)));next=anchorPathAtHome(doc);}
 catch(e){receipt('Home unchanged: '+e.message+' Fix the affected draft or import a backup.',true);return;}
 if(change('Home set to current position and forward · paths start here',()=>{doc=next;})){
  history.at(-1).origin={pose:oldPose,home:oldHome,elapsed:oldElapsed,referenced:oldReferenced,manualAim:oldManualAim,otherKey,otherRaw};
  if(other){try{localStorage.setItem(otherKey,JSON.stringify(other));}catch{undo();receipt('Home reset cancelled because the other draft could not be saved.',true);return;}}
  pose={...oldPose,x:0,y:0,heading:0};if(pose.tx!==undefined){const angle=oldPose.heading*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle),x=oldPose.tx-oldPose.x,y=oldPose.ty-oldPose.y;pose.tx=c*x-s*y;pose.ty=s*x+c*y;}
  home=clone(pose);referenced=true;manualAim=null;elapsed=0;returning=null;keys.clear();aim={x:0,y:0};drawAim();render();
 }
};
$('point-motion').onchange=()=>selectedAction(p=>{p.motion=$('point-motion').value;if(p.motion==='pivot'){const i=doc.points.indexOf(p);if(i){const a=doc.points[i-1],q=pivotPose(a,p.heading-a.heading,doc.rig.offset);p.x=q.x;p.y=q.y;delete p.curves;}}},'Changed pose movement type');
$('return-home').onclick=()=>{
 if(!home){receipt('Set Home first to establish origin.',true);return;}stopPreview();
 const r=doc.rig,rad=Math.PI/180,ax=pose.x+r.offset*Math.sin(pose.heading*rad),ay=pose.y+r.offset*Math.cos(pose.heading*rad),bx=home.x+r.offset*Math.sin(home.heading*rad),by=home.y+r.offset*Math.cos(home.heading*rad),distance=Math.hypot(bx-ax,by-ay),bearing=distance>1e-6?Math.atan2(bx-ax,by-ay)/rad:pose.heading,delta=((bearing-pose.heading+540)%360)-180;
 const a=point(pose,'home-start','Start'),b=point(pivotPose(a,delta,r.offset),'home-align','Align'),c=point(relative(b,'forward',distance),'home-drive','Drive'),d=point(pivotPose(c,home.heading-c.heading,r.offset),'home-arrive','Home');
 b.motion=d.motion='pivot';b.duration=Math.max(.5,Math.abs(delta)/30);c.duration=Math.max(.5,distance/Number($('base-speed').value));d.duration=Math.max(.5,Math.abs(d.heading-c.heading)/30);
 const trip={...blank(),rig:{...r,baseMode:'keyed'},points:[a,b,c,d]};returning={doc:trip,t:0,duration:total(trip)};receipt('Returning to origin · axle turns and drive · simulation only');
};
$('capture').onclick=()=>{if(commitEditor()&&requireReference())add(newPoint(),'Saved simulated point');};
$('shot-name').onchange=()=>change('Renamed shot',()=>doc.name=$('shot-name').value.trim()||'Untitled shot');
for(const [id,unit] of [['feet','ft'],['meters','m']])$(id).onclick=()=>{if(commitEditor())change('Changed display units',()=>doc.units=unit);};
for(const [id,k] of [['forward-kind','forward'],['turn-kind','turn']])$(id).onclick=()=>{kind=k;$('forward-kind').classList.toggle('active',k==='forward');$('turn-kind').classList.toggle('active',k==='turn');$('relative-label').textContent=k==='forward'?'Distance ('+doc.units+')':'Angle (°)';};
$('relative-form').onsubmit=e=>{e.preventDefault();if(!commitEditor())return;const value=Number($('relative-value').value)*(kind==='forward'?distanceFactor(doc.units):1);try{change('Added relative '+kind+' step',()=>{if(!doc.points.length)doc.points.push({...newPoint(origin()),name:'Start'});const start=doc.points.at(-1),next=kind==='turn'?pivotPose(start,value,doc.rig.offset):relative(start,kind,value);const p=newPoint(next);if(kind==='turn')p.motion='pivot';doc.points.push(p);selected=p.id;referenced=true;});}catch(e){receipt(e.message,true);}};
$('example').onclick=()=>{if(!commitEditor())return;change('Loaded example copy',()=>{doc={...blank(),name:'Example copy',points:[point(origin(),crypto.randomUUID(),'A'),point({...origin(),y:.9144,pan:15},crypto.randomUUID(),'B'),point({...origin(),y:.9144,heading:30,pan:-15},crypto.randomUUID(),'C')]};referenced=true;selected=doc.points[0].id;pose=origin();elapsed=0;});};
function selectedAction(fn,message){if(!commitEditor())return;const p=doc.points.find(p=>p.id===selected);if(p)change(message,()=>fn(p));}
$('update-base').onclick=()=>{if(requireReference())selectedAction(p=>{for(const k of ['x','y','heading'])p[k]=pose[k];},'Updated simulated base position');};
$('update-aim').onclick=()=>selectedAction(p=>{p.pan=pose.pan;p.tilt=pose.tilt;p.roll=pose.roll||0;if(doc.rig.aimMode==='target'){const t=newPoint(pose);p.tx=t.tx;p.ty=t.ty;p.tz=t.tz;}},'Updated simulated aim');
$('hold').onclick=()=>{if(doc.points.length>=MAX_POINTS){receipt('Delete a pose before adding a hold; the limit is 32.',true);return;}selectedAction(p=>{const q={...clone(p),curves:{},id:crypto.randomUUID(),name:(p.name+' hold').slice(0,60),duration:1,wait:0};doc.points.splice(doc.points.indexOf(p)+1,0,q);selected=q.id;},'Added 1-second hold · drag its keyframe to adjust the length');};
$('duplicate').onclick=()=>{if(doc.points.length>=MAX_POINTS){receipt('The 32-point limit has been reached.',true);return;}selectedAction(p=>{const q={...p,id:crypto.randomUUID(),name:(p.name+' copy').slice(0,60)};doc.points.splice(doc.points.indexOf(p)+1,0,q);selected=q.id;},'Duplicated point');};
for(const [id,delta] of [['earlier',-1],['later',1]])$(id).onclick=()=>selectedAction(p=>{const i=doc.points.indexOf(p),j=i+delta;if(j>=0&&j<doc.points.length){doc.points.splice(i,1);doc.points.splice(j,0,p);}},'Reordered point');

function captureTrack(group){if(!commitEditor()||playing)return;change('Captured '+group+' key at playhead',()=>{selected=insertTrackKey(doc,group,elapsed,{...newPoint(pose),...pose},crypto.randomUUID());});}
function holdTrack(group){if(!commitEditor()||playing)return;const list=trackDoc(doc,group).points,p=list.find(p=>p.id===selected);if(!p){receipt('Select a '+group+' key before adding a hold.',true);return;}change('Inserted '+group+' hold key',()=>{if(list.length>=MAX_POINTS)throw Error('Delete a key first; the track limit is 32.');const q={...clone(p),id:crypto.randomUUID(),curves:{},curveMix:{},name:(p.name+' hold').slice(0,60),duration:1,wait:0};list.splice(list.indexOf(p)+1,0,q);selected=q.id;});}
function deletePose(id){if(!id||(Array.isArray(id)&&!id.length)||!commitEditor())return;change('Deleted key · Undo restores it',()=>{for(const target of (Array.isArray(id)?[...id].reverse():[id]))removeTrackKey(doc,target);selected=null;invalidateMotion(doc);elapsed=Math.min(elapsed,total(doc));pose=sample(doc,elapsed).pose;});}
$('delete').onclick=()=>deletePose(selected);
$('move-here').onclick=()=>{if(!commitEditor())return;const p=doc.points.find(p=>p.id===selected);if(p){pose=sample(doc,arrivals(doc)[doc.points.indexOf(p)]).pose;referenced=true;renderPose();receipt('Preview moved to '+p.name+' · no hardware movement');}};
$('go-start').onclick=()=>{if(!commitEditor())return;stopPreview('Preview returned to start');elapsed=0;pose=sample(doc,0).pose;referenced=true;render();};
$('play').onclick=()=>{if(!commitEditor()||!canPreview())return;if(elapsed>=total(doc))elapsed=0;pose=sample(doc,elapsed).pose;referenced=true;playing=true;keys.clear();frames=[];captureShot=clone(doc);render();receipt('Rehearsal started · no hardware movement');};
$('pause').onclick=()=>stopPreview('Rehearsal paused · press Rehearse to resume');
$('sim-stop').onclick=()=>stopPreview();
for(const id of ['base-speed','aim-speed'])$(id).oninput=()=>$(id+'-value').textContent=$(id).value+(id==='base-speed'?(baseRemote?.active?' steps/s':' m/s'):'°/s');
document.querySelectorAll('[data-drive]').forEach(b=>{const k={forward:'w',back:'s',left:'a',right:'d'}[b.dataset.drive];b.onpointerdown=e=>{if(baseRemote?.active){if(e.button!==0)return;b.setPointerCapture(e.pointerId);baseRemote.press(k);return;}if(playing||returning||!referenced)return;b.setPointerCapture(e.pointerId);keys.add(k);};for(const event of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(event,()=>{keys.delete(k);baseRemote?.release(k,event==='pointerup');});});
$('aim-pad').onpointerdown=e=>{if(baseRemote?.active)return;if(playing||returning||!referenced)return;e.preventDefault();$('aim-pad').focus();$('aim-pad').setPointerCapture(e.pointerId);aimPoint(e);};
function aimPoint(e){const r=$('aim-pad').getBoundingClientRect();let x=(e.clientX-r.left-r.width/2)/60,y=(e.clientY-r.top-r.height/2)/60,n=Math.max(1,Math.hypot(x,y));aim={x:x/n,y:y/n};drawAim();}
$('aim-pad').onpointermove=e=>{if($('aim-pad').hasPointerCapture(e.pointerId))aimPoint(e);};
for(const ev of ['pointerup','pointercancel','lostpointercapture'])$('aim-pad').addEventListener(ev,()=>{aim={x:0,y:0};drawAim();});
const isField=e=>e.target.closest('input,textarea,select,[contenteditable]');
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();globalStop();return;}
  if(isField(e)&&!(baseRemote?.active&&['base-speed','base-start-ramp','base-release-ramp'].some(id=>e.target===$(id))))return;
  if(baseRemote?.active&&(e.ctrlKey||e.metaKey||e.altKey))return;
  if(baseRemote?.active){if(e.code==='Space'){e.preventDefault();globalStop();return;}const k=e.key.toLowerCase();if(['w','a','s','d'].includes(k)&&$('drawer').hidden){e.preventDefault();if(!e.repeat)baseRemote.press(k);}return;}
  if((e.ctrlKey||e.metaKey)&&e.key==='z'){e.preventDefault();undo();return;}
  if(e.code==='Space'&&$('drawer').hidden&&$('live-panel').hidden&&['plan','sequence'].includes(workspace)){e.preventDefault();if(e.repeat)return;if(playing)$('pause').click();else $('play').click();return;}
  if(!$('live-panel').hidden||!['plan','remote'].includes(workspace)||playing||returning||!referenced||!$('drawer').hidden)return;
  const k=e.key.toLowerCase();if(['w','a','s','d'].includes(k)||(e.target===$('aim-pad')&&e.key.startsWith('Arrow'))){e.preventDefault();keys.add(k);}
});
document.addEventListener('keyup',e=>{keys.delete(e.key.toLowerCase());baseRemote?.release(e.key.toLowerCase());});
window.addEventListener('blur',()=>{keys.clear();aim={x:0,y:0};drawAim();if(playing||returning)stopPreview('Simulation paused because the window lost focus');});
document.addEventListener('visibilitychange',()=>{if(document.hidden){keys.clear();if(playing||returning)stopPreview('Simulation paused while the page is hidden');}});
let previous=performance.now();
function tick(now){
 const dt=Math.min((now-previous)/1000,.1);previous=now;
 if(['plan','remote','sequence'].includes(workspace)){
  if(playing){elapsed+=dt;let result=sample(doc,elapsed);pose=result.pose;if(result.done){if($('repeat').checked){elapsed=0;pose=sample(doc,0).pose;receipt('Preview loop restarted · simulated reset to A');}else{elapsed=total(doc);playing=false;render();receipt('Rehearsal complete · no hardware movement');}}graphView?.setTime(elapsed);cameraTrackView?.setTime(elapsed);}
  else if(returning){returning.t+=dt;const result=sample(returning.doc,returning.t);pose=result.pose;if(result.done){returning=null;receipt('Returned to origin · simulation only');}}
  else if(!baseRemote?.active&&referenced&&workspace!=='sequence'&&$('live-panel').hidden){const old=pose,base=manualStep(old,Number(keys.has('w'))-Number(keys.has('s')),Number(keys.has('d'))-Number(keys.has('a')),dt,Number($('base-speed').value),doc.rig);pose=stepManual(pose,Number(keys.has('w'))-Number(keys.has('s')),Number(keys.has('d'))-Number(keys.has('a')),aim.x+Number(keys.has('arrowright'))-Number(keys.has('arrowleft')),aim.y+Number(keys.has('arrowdown'))-Number(keys.has('arrowup')),dt,Number($('base-speed').value),Number($('aim-speed').value));Object.assign(pose,{x:base.x,y:base.y,heading:base.heading});if(doc.rig.aimMode==='world'){manualAim??=doc.rig.worldAim;manualAim+=(aim.x+Number(keys.has('arrowright'))-Number(keys.has('arrowleft')))*Number($('aim-speed').value)*dt;pose.pan=manualAim-pose.heading;}else if(doc.rig.aimMode==='pov'){manualAim??=old.pan;manualAim+=(aim.x+Number(keys.has('arrowright'))-Number(keys.has('arrowleft')))*Number($('aim-speed').value)*dt;const desired=pose.heading+manualAim,current=old.heading+old.pan,delta=((desired-current+540)%360)-180;pose.pan=current+delta*(1-Math.exp(-dt/(doc.rig.followTime||.6)))-pose.heading;}else if(doc.rig.aimMode==='target'&&pose.tx!==undefined){const dx=pose.tx-pose.x,dy=pose.ty-pose.y;pose.pan=Math.atan2(dx,dy)*180/Math.PI-pose.heading;pose.tilt=Math.atan2(pose.tz-1.1,Math.hypot(dx,dy))*180/Math.PI;}}
  renderPose(now-lastFrame>100);
  if(now-lastFrame>100){renderPlayback();if(playing)frames.push({t:elapsed,pose:clone(pose)});frames=frames.slice(-18000);lastFrame=now;}
 }requestAnimationFrame(tick);
}requestAnimationFrame(tick);
async function api(path,body,retry=true){if(!token&&path!=='/api/session')token=(await api('/api/session')).token;const r=await fetch(path,{method:body?'POST':'GET',headers:{'X-Session-Token':token||'',...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(10000)});if(r.status===403&&retry&&path!=='/api/session'){token=null;return api(path,body,false);}const data=await r.json();if(!r.ok)throw Error(data.error||'Request failed');return data;}

async function globalStop(){baseRemote?.stop();stopPreview('Stopped rehearsal; requesting hardware Stop if connected');try{if(token&&snapshot?.usb==='connected'){await api('/api/action',{action:'stop'});receipt('Stop requested from ESP32 · verify the rig has stopped');}else receipt('Preview stopped · no connected ESP32');}catch{receipt("Couldn't deliver Stop: USB bridge unavailable. Use the physical stop or power off the rig if it is moving.",true);}}
$('global-stop').onclick=globalStop;
async function closeLive(){if($('live-panel').hidden)return;await globalStop();$('live-frame').removeAttribute('src');$('live-panel').hidden=true;document.querySelector('.preview-viewport').append($('camera-monitor'));}
async function showWorkspace(next){
 if(!commitEditor())return;
 saveView();await closeLive();stopPreview('Workspace changed · simulation only');
 if(next==='live'){workspace='remote';document.body.dataset.workspace='remote';$('live-panel').hidden=false;$('live-frame').title='Live ESP32 gimbal controls';$('live-frame').src='/live.html';$('live-panel').querySelector('.live-warning').textContent='Live gimbal control · base and planned motion remain simulated.';}
 else {
  workspace=next;
  if(['plan','sequence'].includes(next)&&next!==docMode){persist();key=next==='sequence'?'open-gimbal-route-v1':'open-gimbal-shot-v1';docMode=next;corruptDraft=false;try{doc=store.load(key,validate)||blank();}catch{corruptDraft=true;doc=blank();receipt('Saved workspace could not be loaded. Import a backup to recover it.',true);}doc.rig={...rigDefaults,baseMode:next==='sequence'?'keyed':'follow',...doc.rig};if(doc.rig.autoTiming===undefined){doc.rig.autoTiming=true;doc.rig.direction='forward';if(next==='sequence')doc.rig.baseMode='keyed';}selected=null;elapsed=0;history=[];}
  document.body.dataset.workspace=next;if(['plan','sequence'].includes(next))restoreView();
 }
 $('plan-tab').classList.toggle('active',workspace==='plan');$('remote-tab').classList.toggle('active',workspace==='remote');$('sequence-tab').classList.toggle('active',workspace==='cameraman');cameraman?.activate(workspace==='cameraman');
 document.querySelector('.preview-viewport').append($('camera-monitor'));if(next==='live')$('live-panel').append($('camera-monitor'));
 render();if(next==='sequence')receipt('Editing the preserved route draft · Posed Path returns to your other shot.');if(doc.rig.autoTiming!==false&&motionPlan(doc)?.requiredScale>1.001)change('Adjusted route timing',()=>{});
}
$('plan-tab').onclick=()=>showWorkspace('plan');$('remote-tab').onclick=()=>showWorkspace('remote');$('sequence-tab').onclick=()=>showWorkspace('cameraman');$('live-tab').onclick=()=>showWorkspace('live');$('base-live-tab').onclick=async()=>{if(baseRemote.active)return;await showWorkspace('remote');baseRemote.setActive(true);};$('base-sim-tab').onclick=()=>baseRemote.setActive(false);
const closeButton=document.createElement('button');closeButton.id='close-live';closeButton.textContent='Close live controls';closeButton.onclick=closeLive;$('live-panel').prepend(closeButton);
function openSettings(section){baseRemote?.stop();$('drawer').hidden=false;keys.clear();aim={x:0,y:0};if(playing||returning)stopPreview('Simulation paused for settings');if(section)$(section).scrollIntoView({block:'start'});}
$('settings').onclick=()=>{if($('drawer').hidden)openSettings();else $('drawer').hidden=true;};
document.addEventListener('open-settings',e=>openSettings(e.detail));
$('view-poses').onclick=()=>openSettings('pose-library');
$('gimbal-status').onclick=()=>openSettings();
$('manual-collapse').onclick=()=>{const collapsed=$('manual-overlay').classList.toggle('collapsed');$('manual-collapse').textContent=collapsed?'+':'−';$('manual-collapse').setAttribute('aria-label',collapsed?'Expand controls':'Collapse controls');};
$('close-settings').onclick=()=>{baseRemote?.stop();$('drawer').hidden=true;};
$('open-live').onclick=()=>{$('drawer').hidden=true;showWorkspace('live');};
function download(name,value,type='application/json'){const url=URL.createObjectURL(new Blob([typeof value==='string'?value:JSON.stringify(value,null,2)],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('export').onclick=()=>{if(commitEditor()){download('gimbal-shot.json',doc);receipt('Shot export prepared · check browser downloads');}};
$('import').onclick=()=>{if(commitEditor())$('import-file').click();};
$('import-file').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{if(f.size>100000)throw Error('Shot file is too large; use a JSON export under 100 KB.');const imported=validate(JSON.parse(await f.text()));if(corruptDraft){localStorage.setItem(key+'-before-recovery',localStorage.getItem(key));corruptDraft=false;}change('Imported '+imported.name,()=>{doc=imported;selected=null;elapsed=0;});}catch(e){receipt("Couldn't import shot: "+e.message+' Existing shot kept.',true);}finally{e.target.value='';}};
function logs(){return '== environment ==\n'+JSON.stringify({version:'studio-1',time:new Date().toISOString(),browser:navigator.userAgent,workspace,transport:snapshot?.transport||transport})+'\n== overview ==\n'+JSON.stringify({hardware:snapshot,simulation:{referenced,playing,elapsed,pose},shot:doc.name})+'\n== stats ==\n'+JSON.stringify({points:doc.points.length,captureFrames:frames.length})+'\n== log ==\n'+events.map(e=>e.time+' '+e.message).join('\n');}
$('copy-logs').onclick=async()=>{try{await navigator.clipboard.writeText(logs());receipt('Logs copied to clipboard');}catch{receipt("Couldn't copy logs: clipboard unavailable. Use Download logs.",true);}};
$('download-logs').onclick=()=>download('gimbal-diagnostics.txt',logs(),'text/plain');
$('save-capture').onclick=()=>{download('gimbal-rehearsal-capture.json',{version:1,kind:'simulation',shot:captureShot||doc,frames,events});receipt('Rehearsal capture prepared · simulated data only');};
mountFeedback({api,receipt,icon,logs});
$('refresh-notes').onclick=async()=>{try{const notes=await api('/api/feedback');$('notes-list').replaceChildren();for(const n of notes){const row=document.createElement('div');row.className='note-row';row.textContent=n.status+' · '+n.text;const b=document.createElement('button');b.textContent=n.status==='done'?'Reopen':'Mark done';b.onclick=async()=>{try{await api('/api/feedback',{...n,status:n.status==='done'?'open':'done'});$('refresh-notes').click();}catch(e){receipt(e.message,true);}};row.append(b);$('notes-list').append(row);}if(!notes.length)$('notes-list').textContent='No feedback yet. Use Note to mark an element.';}catch{receipt("Couldn't read notes: restart the updated bridge, then retry.",true);}};
async function poll(){try{if(!token)token=(await api('/api/session')).token;snapshot=await api('/api/state');const connected=snapshot.usb==='connected',fresh=snapshot.board_age!==null&&snapshot.board_age<3,gimbal=connected&&fresh?(snapshot.board?.gimbal||'unknown'):'unknown';$('esp-status').textContent='ESP32 · '+(connected?(snapshot.transport==='wifi'?'Wi-Fi':'USB'):snapshot.usb);$('esp-status').dataset.state=connected?'live':'off';$('gimbal-status').textContent='Gimbal · '+gimbal;$('gimbal-status').dataset.state=gimbal==='connected'?'live':'off';$('gimbal-status').title='ESP32 reports '+gimbal+'. Signal strength is not available from this bridge.';}catch{$('esp-status').textContent='ESP32 · offline';$('esp-status').dataset.state='off';$('gimbal-status').textContent='Gimbal · unknown';$('gimbal-status').dataset.state='off';}setTimeout(poll,1000);}
doc.rig={...rigDefaults,...doc.rig};if(doc.rig.autoTiming===undefined){doc.rig.autoTiming=true;doc.rig.direction='forward';}
independentTracks(doc);
document.body.dataset.workspace='plan';
const pathMenu=document.createElement('div');pathMenu.className='curve-menu';pathMenu.id='path-easing-menu';pathMenu.setAttribute('role','menu');pathMenu.hidden=true;document.body.append(pathMenu);
function closePathMenu(){pathMenu.hidden=true;}
function openPathMenu({id,aim,x,y}){
 const heading=document.createElement('div');heading.textContent=(aim?'Aim XYZ':'Base XY')+' · adjacent segments';heading.className='muted';pathMenu.replaceChildren(heading);
 for(const [kind,label] of [['smooth','Smooth path'],['linear','Linear'],['in','Ease in'],['out','Ease out']]){
  const button=document.createElement('button');button.textContent=label;button.setAttribute('role','menuitem');button.title=kind==='smooth'?'Align spatial handles through this vertex to round the path.':'Replace '+(aim?'aim':'base')+' curve handles on both sides of this pose with '+label.toLowerCase()+'.';
  button.onclick=()=>{closePathMenu();if(playing){receipt('Pause playback before changing easing.',true);return;}if(!commitEditor())return;change('Applied '+label.toLowerCase()+' to '+(aim?'aim':'base')+' curves',()=>applyPreset(trackDoc(doc,aim?'gimbal':'base'),id,aim?['tx','ty','tz']:['x','y'],kind));};pathMenu.append(button);
 }
 pathMenu.hidden=false;pathMenu.style.left=Math.max(8,Math.min(innerWidth-pathMenu.offsetWidth-8,x))+'px';pathMenu.style.top=Math.max(8,Math.min(innerHeight-pathMenu.offsetHeight-8,y))+'px';pathMenu.querySelector('button').focus();
}
document.addEventListener('pointerdown',e=>{if(!pathMenu.contains(e.target))closePathMenu();});
document.addEventListener('keydown',e=>{if(pathMenu.hidden)return;if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();closePathMenu();$('map').focus();}else if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();const buttons=[...pathMenu.querySelectorAll('button')],i=buttons.indexOf(document.activeElement);buttons[e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length].focus();}},true);
document.addEventListener('scroll',closePathMenu,true);window.addEventListener('resize',closePathMenu);
const routeTrash=document.createElement('button');routeTrash.id='route-delete';routeTrash.className='point-trash';routeTrash.hidden=true;routeTrash.innerHTML=icon('trash');$('map').parentElement.append(routeTrash);routeTrash.onclick=()=>deletePose(routeTrash.dataset.pointId);
routeView=mountRoute($('map'),{select,selectionPosition:anchor=>{routeTrash.hidden=!anchor||playing||workspace==='remote';if(!anchor)return;routeTrash.dataset.pointId=anchor.id;routeTrash.title='Delete '+(doc.gimbalPoints.some(p=>p.id===anchor.id)?'gimbal':'base')+' key '+anchor.name+'. Other track is unchanged; Undo restores it.';routeTrash.setAttribute('aria-label','Delete pose '+anchor.name+' from preview');routeTrash.style.left=Math.max(2,Math.min(anchor.width-34,anchor.point[0]+16))+'px';routeTrash.style.top=Math.max(2,Math.min(anchor.height-30,anchor.point[1]-34))+'px';},contextMenu:openPathMenu,canEdit:()=>{if(playing){receipt('Pause playback before moving points or handles.',true);return false;}return commitEditor();},
 commit:(next,message)=>change(message,()=>{doc=next;pose=sample(doc,elapsed).pose;}),
 preview:()=>graphView?.render(elapsed),cancel:()=>render()
});
for(const [id,view] of [['view-orbit','orbit'],['view-top','top'],['view-fit','fit']])$(id).onclick=()=>routeView.view(view);
graphView=mountTrackGraphs($('graph-editor'),{add:captureTrack,hold:holdTrack,getDoc:()=>routeView?.getPreview()||doc,getSelected:()=>selected,select,remove:deletePose,receipt,isPlaying:()=>playing,preview:next=>routeView.draw(next,sample(next,elapsed).pose,selected,home,elapsed),
 commit:(next,message)=>{if(!commitEditor())return;change(message,()=>{doc=next;pose=sample(doc,elapsed).pose;});},
 scrub:t=>{if(!commitEditor())return;elapsed=t;pose=sample(doc,t).pose;referenced=true;render();}
});
const aimControls=document.createElement('div');aimControls.id='aim-controls';aimControls.innerHTML='<label>Gimbal aim <select id="aim-mode"><option value="relative">Axis keyframes</option><option value="world">World locked</option><option value="target">Aim target</option><option value="pov">Smooth follow · simulated</option></select></label><input id="world-direction" type="number" aria-label="World aim direction in degrees" title="World aim direction (degrees)" step="1"><input id="follow-time" type="number" aria-label="Follow smoothing in seconds" title="Follow smoothing (seconds)" min=".05" max="5" step=".05"><span id="aim-description" class="muted"></span>';$('graph-editor').querySelector('[data-track=gimbal] .graph-tools').after(aimControls);
$('aim-mode').onchange=()=>{if(!commitEditor())return;const mode=$('aim-mode').value;change('Changed gimbal aim mode',()=>{const taught=arrivals(trackDoc(doc,'gimbal')).map(t=>sample(doc,t).pose);doc.rig.aimMode=mode;manualAim=null;if(mode==='world')doc.rig.worldAim=pose.heading+pose.pan;if(mode==='target'){const t=newPoint(pose);pose.tx=t.tx;pose.ty=t.ty;pose.tz=t.tz;}if(mode==='target')aimPoints(doc).forEach((p,i)=>{if(p.tx===undefined){const t=newPoint(taught[i]);p.tx=t.tx;p.ty=t.ty;p.tz=t.tz;}});});};
$('world-direction').onchange=()=>change('Updated world aim',()=>{doc.rig.worldAim=Number($('world-direction').value);manualAim=null;});
$('follow-time').onchange=()=>change('Updated smooth follow',()=>{const n=Number($('follow-time').value);if(n<.05||n>5)throw Error('Set follow smoothing between 0.05 and 5 seconds.');doc.rig.followTime=n;});
$('restore-timing').onclick=()=>change('Restored original timing · automatic timing disabled',()=>{const previous=doc.originalTiming;if(!Array.isArray(previous))return;for(const p of [...doc.points,...(doc.gimbalPoints||[])]){const t=previous.find(t=>t.id===p.id);if(t){p.duration=t.duration;p.wait=t.wait;}}doc.rig.autoTiming=false;if(doc.originalCameraTiming){for(const k of doc.cameraTrack?.keys||[]){const old=doc.originalCameraTiming.find(v=>v.id===k.id);if(old)k.time=old.time;}delete doc.originalCameraTiming;}delete doc.originalTiming;});
$('fit-timing').onclick=()=>change('Fitted timing to configured limits',()=>{doc.rig.autoTiming=true;});
$('aim-edit-axis').onchange=()=>routeView.aimAxis($('aim-edit-axis').value);
$('view-onion').onclick=()=>{const enabled=$('view-onion').getAttribute('aria-pressed')!=='true';$('view-onion').setAttribute('aria-pressed',String(enabled));$('view-onion').classList.toggle('active',enabled);routeView.onion(enabled,Number($('onion-before').value),Number($('onion-after').value),Number($('onion-spacing').value)*distanceFactor(doc.units));};
$('onion-spacing').onchange=()=>{const n=Number($('onion-spacing').value);$('onion-spacing').value=Number.isFinite(n)&&n>0?Math.min(100,n):.5;onionSpacing=Number($('onion-spacing').value)*distanceFactor(doc.units);routeView.onion($('view-onion').getAttribute('aria-pressed')==='true',Number($('onion-before').value),Number($('onion-after').value),Number($('onion-spacing').value)*distanceFactor(doc.units));};
for(const id of ['onion-before','onion-after'])$(id).onchange=()=>{const n=Math.min(5,Math.max(0,Math.round(Number($(id).value)||0)));$(id).value=n;routeView.onion($('view-onion').getAttribute('aria-pressed')==='true',Number($('onion-before').value),Number($('onion-after').value),Number($('onion-spacing').value)*distanceFactor(doc.units));};
$('view-follow').onclick=()=>{const enabled=$('view-follow').getAttribute('aria-pressed')!=='true';$('view-follow').setAttribute('aria-pressed',String(enabled));$('view-follow').classList.toggle('active',enabled);routeView.follow(enabled);};
$('view-camera').innerHTML='<span class="camera-signal">'+icon('camera')+icon('wifi')+'</span>';
rigView=mountRigControls({getDoc:()=>doc,change,getPlan:()=>motionPlan(doc),select,receipt,beforeOpen:()=>stopPreview('Motion settings opened'),onRigChange:()=>{manualAim=null;}});mountDivider();mountTooltips();
render();if(doc.rig.autoTiming!==false&&motionPlan(doc)?.requiredScale>1.001)change('Adjusted loaded shot timing',()=>{});
try {
 const draft=JSON.parse(localStorage.getItem('open-gimbal-editor')||'null');
 if(draft&&doc.points.some(p=>p.id===draft.selected)){selected=draft.selected;render();for(const [id,value] of Object.entries(draft.values))if(['point-name','point-x','point-y','point-heading','duration','wait','pan','tilt','roll'].includes(id))$(id).value=value;$('smooth').checked=draft.smooth;pendingEditor=true;receipt('Restored unapplied point edits · Apply edits to include them in the shot');}
 const capture=JSON.parse(localStorage.getItem('open-gimbal-capture')||'null');
 if(capture?.kind==='simulation'&&Array.isArray(capture.frames)){captureShot=validate(capture.shot);frames=capture.frames.slice(-18000);}
}catch{receipt('Some saved editor or capture data could not be restored. The shot itself is still available.',true);}
setInterval(()=>{if(playing&&captureShot)try{localStorage.setItem('open-gimbal-capture',JSON.stringify({version:1,kind:'simulation',shot:captureShot,frames}));}catch{}},1000);
mountCameraMonitor();
mountTeaching({api,openSettings});
baseRemote=mountBaseRemote({api,openSettings,onModeChange:()=>{keys.clear();aim={x:0,y:0};receipt(baseRemote?.active?'Live base controls · route preview remains simulated':'Simulated controls · no hardware movement');}});
cameraTrackView=mountCameraTrack($('graph-editor'),{getDoc:()=>doc,getTime:()=>elapsed,change:(message,fn)=>{if(commitEditor())return change(message,fn);},isPlaying:()=>playing,scrub:t=>{if(!commitEditor())return;elapsed=t;pose=sample(doc,t).pose;render();}});cameraTrackView.render();
mountConnections({api,openSettings,openLive:()=>showWorkspace('live'),getSnapshot:()=>snapshot});
cameraman=mountCameraman({getPose:()=>pose,getRig:()=>doc.rig,onPose:p=>{pose=p;renderPose();}});
const recovery=document.createElement('section');recovery.innerHTML='<div class="panel-label">Draft recovery</div><div class="tools"><button id="recover-shot" title="Restore the previous saved revision; preserve the current raw data separately">Recover previous save</button><button id="export-raw" title="Download the original stored draft, including invalid data">Export stored draft</button><button id="legacy-route" title="Open the preserved Sequenced Route draft without replacing Posed Path">Open saved route</button></div>';$('pose-library').append(recovery);
$('legacy-route').onclick=()=>{showWorkspace('sequence');$('drawer').hidden=true;};
$('export-raw').onclick=()=>download('stored-draft.json',localStorage.getItem(key)||'{}');
$('recover-shot').onclick=()=>{if(playing)return;try{const recovered=store.recover(key,validate);doc=recovered;corruptDraft=false;selected=null;elapsed=0;pose=sample(doc,0).pose;history=[];render();toast('Previous save recovered');receipt('Recovered previous save. Original data retained in browser storage.');}catch(e){receipt(e.message,true);}};
function saveView(){if(workspace==='cameraman')return;try{store.view(key,{elapsed,selected,home,referenced,pose,route:routeView.getState(),graphs:graphView.getState(),manualCollapsed:$('manual-overlay').classList.contains('collapsed')});}catch{}}
function restoreView(){independentTracks(doc);try{const v=store.view(key);if(v){elapsed=Math.max(0,Math.min(total(doc),Number(v.elapsed)||0));selected=[...doc.points,...doc.gimbalPoints].some(p=>p.id===v.selected)?v.selected:null;const validPose=p=>p&&['x','y','heading','pan','tilt'].every(k=>Number.isFinite(p[k]));home=validPose(v.home)?v.home:null;pose=validPose(v.pose)?v.pose:sample(doc,elapsed).pose;referenced=!!v.referenced;routeView.setState(v.route);graphView.setState(v.graphs);onionSpacing=routeView.getState().onionSpacing;for(const [id,value] of [['view-onion',v.route?.onion],['view-follow',v.route?.following]]){$(id).setAttribute('aria-pressed',String(!!value));$(id).classList.toggle('active',!!value);}for(const [id,value] of [['onion-before',v.route?.onionBefore],['onion-after',v.route?.onionAfter]])if(Number.isFinite(value))$(id).value=value;if(!!v.manualCollapsed!==$('manual-overlay').classList.contains('collapsed'))$('manual-collapse').click();render();}}catch{}}
restoreView();
setInterval(saveView,1000);window.addEventListener('pagehide',saveView);
document.addEventListener('keydown',e=>{if(e.target.closest('input,textarea,select,[contenteditable=true]'))return;if(e.target===$('map')&&['Delete','Backspace'].includes(e.key)){e.preventDefault();deletePose(selected);}});

poll();
