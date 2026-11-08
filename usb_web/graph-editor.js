import {channels,channelNames,controls,curveValue,arrivals,retime,retimeSelection,applyPreset,editCurveHandle} from './curves.mjs';
import {icon} from './icons.js';
import {distanceFactor,total,trackDoc} from './sequence.mjs';
const NS='http://www.w3.org/2000/svg';
export function mountGraph(root,{getDoc,getSelected,select,commit,scrub,receipt,isPlaying,preview,remove=()=>{},group=null,getDuration=()=>total(getDoc()),add=()=>{},hold=()=>{}}){
 let visible=new Set([group==='gimbal'?'pan':'y']),selectedKeys=new Set(),selectionOwner=null;
 let channel=group==='gimbal'?'pan':'y',draft=null,drag=null,lastTime=0,geometry;
 root.innerHTML=`<div class="graph-tools"><button id="track-toggle" type="button" class="track-toggle"></button><div id="channels" class="channel-groups"><div class="channel-group" role="group" aria-label="Base channels"><span>Base</span><div id="base-channels" class="segmented"></div></div><div class="channel-group" role="group" aria-label="Gimbal channels"><span>Gimbal</span><div id="gimbal-channels" class="segmented"></div></div></div><button id="key-add" title="Capture this part at the playhead; other track is unchanged">+ Key</button><button id="keys-all" title="Select every pose for grouped timing edits">Select all keys</button><label title="Scale selected arrival times about zero; 50% takes half as long">Timing % <input id="keys-scale" type="number" min="1" max="1000" value="100" style="width:65px"></label><button id="keys-scale-apply" title="Scale selected pose times while preserving values and curve shapes">Scale timing</button><button id="curve-type" aria-haspopup="menu">Keyframe type ▾</button><div id="curve-menu" class="curve-menu" role="menu" hidden><button id="curve-flat" role="menuitem">Smooth</button><button id="curve-linear" role="menuitem">Linear</button><button id="curve-in" role="menuitem">Ease in</button><button id="curve-out" role="menuitem">Ease out</button><button id="curve-hold" role="menuitem">Insert hold pose</button></div></div><div class="graph-wrap"><button id="graph-delete" class="point-trash" hidden></button><button id="curve-fit" class="graph-fit" aria-label="Frame all keyframes" title="Frame all keyframes">⛶</button><svg id="curve-plot" role="img" aria-label="Animation graph. Drag diamonds to edit keyframes and circles to edit Bézier handles." tabindex="0"></svg></div><form id="key-form" class="key-fields"><label title="How the opposite handle follows a drag">Handles <select id="handle-mode"><option value="free">Free</option><option value="aligned">Aligned</option><option value="linked">Linked</option></select></label><span id="key-label">Select a keyframe</span><label>Time (s)<input id="key-time" type="number" step="any" min="0"></label><label><span id="key-value-label">Value</span><input id="key-value" type="number" step="any"></label><button>Apply keyframe</button><span class="muted">Shift-click: add channels/keys · multi-key drag: move times · Alt-drag: scale · circle: handle · empty: scrub</span></form>`;
 root.querySelectorAll('[id]').forEach(el=>{el.dataset.localId=el.id;if(group)el.id=group+'-'+el.id;});
 const $=id=>root.querySelector('[data-local-id="'+id+'"]'),svg=$('curve-plot');
 if(group)$(group==='base'?'gimbal-channels':'base-channels').parentElement.hidden=true;
 const title=group==='gimbal'?'Gimbal':'Base',toggle=$('track-toggle');
 toggle.innerHTML=icon('chevron')+'<span>'+title+'</span>';toggle.setAttribute('aria-controls',group+'-curve-plot');
 const collapseKey='open-rig-track-collapsed-'+(group||'all');
 function collapse(value){root.classList.toggle('collapsed',value);toggle.setAttribute('aria-expanded',String(!value));toggle.setAttribute('aria-label',(value?'Expand ':'Collapse ')+title.toLowerCase()+' timeline');toggle.title=(value?'Expand ':'Collapse ')+title.toLowerCase()+' timeline';$('curve-menu').hidden=true;render();}
 toggle.onclick=()=>{const value=!root.classList.contains('collapsed');collapse(value);try{localStorage.setItem(collapseKey,String(value));}catch{}};
 for(const [id,glyph,label] of [['key-add','plus','Capture key at playhead'],['keys-all','select','Select all keys'],['keys-scale-apply','scale','Scale selected timing'],['curve-type','curve','Keyframe easing'],['curve-fit','frame','Frame all keyframes']]){const b=$(id);b.innerHTML=icon(glyph);b.setAttribute('aria-label',label);b.classList.add('icon-button');if(!b.title)b.title=label;}
 const apply=$('key-form').querySelector('button');apply.innerHTML=icon('check');apply.setAttribute('aria-label','Apply keyframe');apply.title='Apply the time and value edits to this keyframe';apply.classList.add('icon-button');
 $('key-add').onclick=add;
 $('graph-delete').innerHTML=icon('trash');$('graph-delete').onclick=()=>{if(!isPlaying()&&getSelected())remove(getSelected());};
 $('handle-mode').onchange=()=>{if(isPlaying())return;const d=structuredClone(getDoc()),p=d.points.find(p=>p.id===getSelected());if(!p)return;p.handleModes??={};p.handleModes[channel]=$('handle-mode').value;commit(d,'Changed handle linkage');};
 channels.forEach(k=>{const b=document.createElement('button');b.textContent=channelNames[k];b.dataset.channel=k;b.onclick=e=>{if(e.shiftKey){if(visible.has(k)&&visible.size>1)visible.delete(k);else visible.add(k);}else visible=new Set([k]);channel=visible.has(k)?k:[...visible].at(-1);render();};$( ['x','y','heading'].includes(k)?'base-channels':'gimbal-channels').append(b);});
 function openMenu(x,y){if(isPlaying())return;const menu=$('curve-menu');menu.hidden=false;menu.style.left=Math.max(8,Math.min(innerWidth-190,x))+'px';menu.style.top=Math.max(8,Math.min(innerHeight-210,y))+'px';}
 $('curve-type').onclick=()=>{const r=$('curve-type').getBoundingClientRect();if(!$('curve-menu').hidden)$('curve-menu').hidden=true;else openMenu(r.left,r.bottom+4);};
 svg.oncontextmenu=e=>{e.preventDefault();const key=e.target.closest('[data-key]');if(key)select(key.dataset.key);openMenu(e.clientX,e.clientY);};
 document.addEventListener('pointerdown',e=>{if(!e.target.closest('[data-local-id=curve-menu],[data-local-id=curve-type]'))$('curve-menu').hidden=true;});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('curve-menu').hidden){$('curve-menu').hidden=true;e.stopImmediatePropagation();}},true);
 const channelColor=k=>({x:'#f09090',y:'#83d5a0',heading:'#e5c36f',pan:'#7bb9ee',tilt:'#d296ed',roll:'#ecac72',tx:'#f09090',ty:'#83d5a0',tz:'#7bb9ee'}[k]);
 const factor=doc=>['x','y','tx','ty','tz'].includes(channel)?distanceFactor(doc.units):1;
 const limit=v=>Math.max(-(['x','y','tx','ty','tz'].includes(channel)?1000:channel==='tilt'?90:channel==='heading'?36000:180),Math.min(['x','y','tx','ty','tz'].includes(channel)?1000:channel==='tilt'?90:channel==='heading'?36000:180,v));
 function element(tag,attrs,text){const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);if(text!==undefined)el.textContent=text;svg.append(el);return el;}
 function render(time=lastTime){
  lastTime=time;if(root.classList.contains('collapsed'))return;const doc=draft||getDoc();if(channel==='heading'&&doc.rig?.baseMode==='follow')channel='y';if(['tx','ty','tz'].includes(channel)&&doc.rig?.aimMode!=='target')channel='pan';if(['pan','tilt'].includes(channel)&&doc.rig?.aimMode==='target')channel='tx';if(channel==='pan'&&doc.rig?.aimMode==='world')channel='tilt';if(selectionOwner!==getSelected()){selectedKeys=new Set(getSelected()?[getSelected()]:[]);selectionOwner=getSelected();}const allowed=k=>!(k==='heading'&&doc.rig?.baseMode==='follow')&&(!['tx','ty','tz'].includes(k)||doc.rig?.aimMode==='target')&&(!['pan','tilt'].includes(k)||doc.rig?.aimMode!=='target')&&!(k==='pan'&&doc.rig?.aimMode==='world');visible=new Set([...visible].filter(allowed));visible.add(channel);selectedKeys=new Set([...selectedKeys].filter(id=>doc.points.some(p=>p.id===id)));const selected=getSelected(),times=arrivals(doc),f=factor(doc),w=Math.max(300,svg.clientWidth),h=Math.max(110,svg.clientHeight),pad=44;
  let values=[];for(const k of visible){const f=['x','y','tx','ty','tz'].includes(k)?distanceFactor(doc.units):1;doc.points.forEach((p,i)=>{values.push((p[k]||0)/f);if(i){const c=controls(doc.points[i-1],p,k);values.push(((doc.points[i-1][k]||0)+c[1])/f,((p[k]||0)+c[3])/f);if(p.curveMix?.[k])for(let j=0;j<=80;j++)values.push(curveValue(doc.points[i-1],p,k,j/80)/f);}});}

  let min=Math.min(0,...values),max=Math.max(1,...values),margin=(max-min)*.2;min-=margin;max+=margin;
  // Freeze graph bounds while dragging so the pointer never chases rescaling axes.
  if(drag){({min,max}=drag.bounds);}
  const end=drag?drag.bounds.end:Math.max(3,getDuration())*1.1,x=t=>pad+t/end*(w-pad-15),y=v=>h-28-(v/f-min)/(max-min)*(h-48);
  geometry={w,h,pad,min,max,end,x,y,f};
  svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.replaceChildren();
  for(let i=0;i<=5;i++){const t=end*i/5,yy=20+(h-48)*i/5;element('line',{x1:x(t),y1:20,x2:x(t),y2:h-28,class:'graph-grid'});element('text',{x:x(t),y:h-8,class:'graph-tick'},t.toFixed(1)+'s');element('line',{x1:pad,y1:yy,x2:w-15,y2:yy,class:'graph-grid'});element('text',{x:3,y:yy+4,class:'graph-tick'},(max-(max-min)*i/5).toFixed(1));}
  element('text',{x:4,y:12,class:'graph-tick'},new Set([...visible].map(k=>['x','y','tx','ty','tz'].includes(k)?doc.units:'deg')).size>1?doc.units+' / deg':['x','y','tx','ty','tz'].includes(channel)?doc.units:'deg');
  for(const channel of visible){const f=['x','y','tx','ty','tz'].includes(channel)?distanceFactor(doc.units):1,y=v=>h-28-(v/f-min)/(max-min)*(h-48);
  doc.points.forEach((p,i)=>{
   if(i){const a=doc.points[i-1],start=times[i-1]+a.wait,c=controls(a,p,channel),x1=x(start+c[0]*p.duration),x2=x(start+c[2]*p.duration),y1=y((a[channel]||0)+c[1]),y2=y((p[channel]||0)+c[3]);
    if(p.curveMix?.[channel]){const points=Array.from({length:81},(_,j)=>`${j?'L':'M'} ${x(start+p.duration*j/80)} ${y(curveValue(a,p,channel,j/80))}`).join(' ');element('path',{d:points,class:'curve-line',style:`stroke:${channelColor(channel)}`});}
    else element('path',{d:`M ${x(start)} ${y(a[channel]||0)} C ${x1} ${y1}, ${x2} ${y2}, ${x(times[i])} ${y(p[channel]||0)}`,class:'curve-line',style:`stroke:${channelColor(channel)}`});
    if(!p.curveMix?.[channel]&&(selected===a.id||selected===p.id)){
     for(const [side,hx,hy,kx,ky,id] of [[0,x1,y1,x(start),y(a[channel]||0),a.id],[2,x2,y2,x(times[i]),y(p[channel]||0),p.id]])if(selected===id){element('line',{x1:kx,y1:ky,x2:hx,y2:hy,class:'handle-line'});element('circle',{cx:hx,cy:hy,r:6,class:'curve-handle','data-index':i,'data-side':side,'data-axis':channel});}
    }
   }
   if(p.wait)element('line',{x1:x(times[i]),y1:y(p[channel]||0),x2:x(times[i]+p.wait),y2:y(p[channel]||0),class:'curve-line hold-line'});
   const px=x(times[i]),py=y(p[channel]||0);element('path',{d:`M${px} ${py-6}l6 6 -6 6 -6 -6Z`,class:'curve-key '+(selectedKeys.has(p.id)?'selected':''),'data-key':p.id,'data-index':i,'data-axis':channel,style:`fill:${selectedKeys.has(p.id)?'#fff':channelColor(channel)}`});
  });
  }
  for(const k of visible){const p=doc.points.at(-1);if(p&&times.at(-1)+p.wait<getDuration()){const yy=h-28-((p[k]||0)/(['x','y','tx','ty','tz'].includes(k)?distanceFactor(doc.units):1)-min)/(max-min)*(h-48);element('line',{x1:x(times.at(-1)+p.wait),y1:yy,x2:x(getDuration()),y2:yy,class:'curve-line hold-line',style:`stroke:${channelColor(k)}`});}}
  element('line',{x1:x(time),y1:16,x2:x(time),y2:h-28,class:'playhead'});
  for(const id of ['curve-flat','curve-linear','curve-in','curve-out','curve-type','curve-hold'])$(id).disabled=isPlaying();$('key-form').querySelector('button').disabled=isPlaying()||!selected;
  const index=doc.points.findIndex(p=>p.id===selected),p=doc.points[index];$('key-form').querySelector('.muted').textContent=p?.curveMix?.[channel]||doc.points[index+1]?.curveMix?.[channel]?'Rotated compound curve · keys remain editable; choose a Keyframe type preset to replace its handles.':'Shift-click: add channels/keys · multi-key drag: move times · Alt-drag: scale · circle: handle · empty: scrub';$('key-label').textContent=p?`${p.name} · ${channelNames[channel]}`:'Select a keyframe';if(selectedKeys.size>1)$('key-label').textContent=selectedKeys.size+' poses selected · drag horizontally to retime';
  $('handle-mode').disabled=!p||isPlaying();$('handle-mode').value=p?.handleModes?.[channel]||'free';
  const trash=$('graph-delete');trash.hidden=!p||isPlaying()||!!drag;if(p){trash.title='Delete '+(group||'whole pose')+' key '+p.name+'. Undo restores it.';trash.setAttribute('aria-label','Delete '+(group||'pose')+' key '+p.name+' from graph');trash.style.left=Math.max(2,Math.min(w-34,x(times[index])+12))+'px';trash.style.top=Math.max(2,Math.min(h-30,y(p[channel]||0)-34))+'px';}
  $('key-value-label').textContent=`Value (${['x','y','tx','ty','tz'].includes(channel)?doc.units:'°'})`;
  for(const id of ['key-time','key-value'])$(id).disabled=!p||isPlaying();$('key-time').disabled=!p||index===0||isPlaying();
  if(document.activeElement!==$('key-time'))$('key-time').value=p?Number(times[index].toFixed(3)):'';
  if(document.activeElement!==$('key-value'))$('key-value').value=p?Number(((p[channel]||0)/f).toFixed(3)):'';
  root.querySelectorAll('[data-channel]').forEach(b=>{b.hidden=(group==='gimbal'&&['x','y','heading'].includes(b.dataset.channel))||(group==='base'&&!['x','y','heading'].includes(b.dataset.channel))||(['tx','ty','tz'].includes(b.dataset.channel)?doc.rig?.aimMode!=='target':['pan','tilt'].includes(b.dataset.channel)&&doc.rig?.aimMode==='target');b.classList.toggle('active',visible.has(b.dataset.channel));b.setAttribute('aria-pressed',String(visible.has(b.dataset.channel)));b.style.borderBottomColor=channelColor(b.dataset.channel);b.disabled=(b.dataset.channel==='heading'&&doc.rig?.baseMode==='follow')||(b.dataset.channel==='pan'&&doc.rig?.aimMode==='world');b.title=b.disabled?(b.dataset.channel==='pan'?'Pan counter-rotates automatically. Edit the world direction beside Gimbal aim.':'Rotation follows the path. Choose keyed rotation in Motion settings to edit it.'):'Edit '+channelNames[b.dataset.channel]+'. Shift-click to show multiple channels.';});
 }
 $('keys-all').onclick=()=>{selectedKeys=new Set(getDoc().points.map(p=>p.id));selectionOwner=getSelected();render();};
 $('keys-scale-apply').onclick=()=>{if(isPlaying())return;try{if(!selectedKeys.size)throw Error('Select keys or choose Select all keys first.');const d=structuredClone(getDoc());retimeSelection(d,[...selectedKeys],Number($('keys-scale').value)/100,true);commit(d,'Scaled selected timing');}catch(error){receipt(error.message,true);}};
 function mode(kind){const d=structuredClone(getDoc());try{applyPreset(d,getSelected(),[channel],kind);commit(d,'Applied '+kind+' interpolation');$('curve-menu').hidden=true;}catch(error){receipt(error.message,true);}}
 $('curve-flat').onclick=()=>mode('smooth');$('curve-linear').onclick=()=>mode('linear');$('curve-in').onclick=()=>mode('in');$('curve-out').onclick=()=>mode('out');$('curve-hold').onclick=()=>{$('curve-menu').hidden=true;hold();};$('curve-fit').onclick=()=>render();
 $('key-form').onsubmit=e=>{e.preventDefault();const d=structuredClone(getDoc()),index=d.points.findIndex(p=>p.id===getSelected());if(index<0)return;try{const time=Number($('key-time').value);if(index&&time!==Number(arrivals(d)[index].toFixed(3)))retime(d,index,time);const shown=Number(((d.points[index][channel]||0)/factor(d)).toFixed(3)),entered=Number($('key-value').value),value=entered===shown?(d.points[index][channel]||0):entered*factor(d);if(!Number.isFinite(value)||value!==limit(value))throw Error('Value is outside this channel’s planning limits.');d.points[index][channel]=value;commit(d,'Updated keyframe');}catch(error){receipt(error.message,true);}};
 svg.onpointerdown=e=>{
  if(e.button!==0)return;svg.focus();
  if(isPlaying()){receipt('Pause playback before editing or scrubbing.',true);return;}
  const target=e.target.closest('[data-index]'),r=svg.getBoundingClientRect();
  if(!target){scrub(Math.max(0,Math.min(geometry.end,(e.clientX-r.left-geometry.pad)/(geometry.w-geometry.pad-15)*geometry.end)));return;}
  const i=Number(target.dataset.index);channel=target.dataset.axis||channel;if(target.dataset.key){const id=target.dataset.key;if(e.shiftKey){if(selectedKeys.has(id))selectedKeys.delete(id);else selectedKeys.add(id);selectionOwner=id;select(id);render();return;}if(!selectedKeys.has(id))selectedKeys=new Set([id]);selectionOwner=id;select(id);}
  draft=structuredClone(getDoc());drag={scale:e.altKey,ids:[...selectedKeys],axis:channel,index:i,side:target.dataset.side,startX:e.clientX,startY:e.clientY,bounds:{...geometry,f:factor(draft)},original:structuredClone(draft),moved:false};svg.setPointerCapture(e.pointerId);e.preventDefault();
 };
 svg.onpointermove=e=>{
  if(!drag)return;const r=svg.getBoundingClientRect(),g=drag.bounds;
  if(Math.hypot(e.clientX-drag.startX,e.clientY-drag.startY)<3&&!drag.moved)return;drag.moved=true;
  draft=structuredClone(drag.original);const i=drag.index,p=draft.points[i],times=arrivals(draft),t=(e.clientX-r.left-g.pad)/(g.w-g.pad-15)*g.end,value=limit((g.max-(e.clientY-r.top-20)/(g.h-48)*(g.max-g.min))*g.f);
  if(drag.side===undefined){if(drag.ids.length>1){try{const delta=(e.clientX-drag.startX)/(g.w-g.pad-15)*g.end;if(drag.scale&&times[i]===0)throw Error('Drag a later selected key to scale timing about zero.');retimeSelection(draft,drag.ids,drag.scale?(times[i]+delta)/times[i]:delta,drag.scale);drag.error=null;}catch(error){drag.error=error.message;draft=structuredClone(drag.original);}}else{p[channel]=value;if(i){const lo=times[i-1]+draft.points[i-1].wait+.1,hi=i+1<times.length?times[i+1]-p.wait-.1:lo+599.9;retime(draft,i,Math.max(lo,Math.min(hi,t)));}}}
  else{const side=Number(drag.side),a=draft.points[i-1],anchor=side===0?a:p;editCurveHandle(draft,i,channel,side,(t-times[i-1]-a.wait)/p.duration,value-(anchor[channel]||0),anchor.handleModes?.[channel]||'free');}
  render();preview(draft);
 };
 function finish(cancel=false){if(!drag)return;const changed=drag.moved,next=draft,error=drag.error;draft=null;drag=null;if(error&&!cancel){render();preview(getDoc());receipt(error,true);}else if(changed&&!cancel)commit(next,'Edited curve · preview updated');else {render();preview(getDoc());}}
 svg.onpointerup=()=>finish();svg.onpointercancel=()=>finish(true);svg.onlostpointercapture=()=>finish(true);svg.onkeydown=e=>{if(e.key==='Escape')finish(true);if(['Delete','Backspace'].includes(e.key)&&!isPlaying()){e.preventDefault();remove([...selectedKeys]);}if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='a'){e.preventDefault();$('keys-all').click();}};
 try{collapse(localStorage.getItem(collapseKey)==='true');}catch{collapse(false);}
 new ResizeObserver(()=>render()).observe(svg);
 function setTime(time){lastTime=time;if(!geometry)return;const line=svg.querySelector('.playhead');if(line){const x=geometry.x(time);line.setAttribute('x1',x);line.setAttribute('x2',x);}}
 return {render,setTime,getPreview:()=>draft,getState:()=>({channel,visible:[...visible]}),setState(s){if(!s)return;const allowed=channels.filter(k=>group==='base'?['x','y','heading'].includes(k):!['x','y','heading'].includes(k));if(allowed.includes(s.channel))channel=s.channel;if(Array.isArray(s.visible))visible=new Set(s.visible.filter(k=>allowed.includes(k)));render();}};
}

// Each graph edits a projection of one track. Merge only that list back into the
// shot so edits cannot silently overwrite the other part's keys.
export function mountTrackGraphs(root,options){
 const views=[];
 for(const group of ['gimbal','base']){
  const panel=document.createElement('section');panel.className='track-editor';panel.dataset.track=group;
  panel.setAttribute('aria-label',group==='gimbal'?'Gimbal timeline':'Base timeline');root.append(panel);
  let sourceCache,trackCache,merged;
  const merge=track=>{const source=options.getDoc();if(sourceCache!==source||trackCache!==track){sourceCache=source;trackCache=track;merged={...source,[group==='gimbal'?'gimbalPoints':'points']:track.points};}return merged;};
  const view=mountGraph(panel,{...options,group,getDoc:()=>trackDoc(options.getDoc(),group),
   getDuration:()=>total(options.getDoc()),getSelected:()=>trackDoc(options.getDoc(),group).points.some(p=>p.id===options.getSelected())?options.getSelected():null,
   commit:(d,message)=>options.commit(merge(d),group+' · '+message),preview:d=>options.preview(merge(d)),
   add:()=>options.add(group),hold:()=>options.hold(group)});
  views.push({view,merge});
 }
 return {getState:()=>views.map(({view})=>view.getState()),setState:s=>{if(Array.isArray(s))views.forEach(({view},i)=>view.setState(s[i]));},render:t=>views.forEach(({view})=>view.render(t)),setTime:t=>views.forEach(({view})=>view.setTime(t)),getPreview:()=>{const v=views.find(({view})=>view.getPreview());return v?v.merge(v.view.getPreview()):null;}};
}
