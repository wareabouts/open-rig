import {channels,channelNames,controls,curveValue,arrivals,retime} from './curves.mjs';
import {distanceFactor,total} from './sequence.mjs';
const NS='http://www.w3.org/2000/svg';
export function mountGraph(root,{getDoc,getSelected,select,commit,scrub,receipt,isPlaying,preview}){
 let channel='y',draft=null,drag=null,lastTime=0,geometry;
 root.innerHTML=`<div class="graph-tools"><div id="channels" class="channel-groups"><div class="channel-group" role="group" aria-label="Base channels"><span>Base</span><div id="base-channels" class="segmented"></div></div><div class="channel-group" role="group" aria-label="Gimbal channels"><span>Gimbal</span><div id="gimbal-channels" class="segmented"></div></div></div><button id="curve-type" aria-haspopup="menu">Keyframe type ▾</button><div id="curve-menu" class="curve-menu" role="menu" hidden><button id="curve-flat" role="menuitem">Smooth</button><button id="curve-linear" role="menuitem">Linear</button><button id="curve-in" role="menuitem">Ease in</button><button id="curve-out" role="menuitem">Ease out</button><button id="curve-hold" role="menuitem">Insert hold pose</button></div></div><div class="graph-wrap"><button id="curve-fit" class="graph-fit" aria-label="Frame all keyframes" title="Frame all keyframes">⛶</button><svg id="curve-plot" role="img" aria-label="Animation graph. Drag diamonds to edit keyframes and circles to edit Bézier handles." tabindex="0"></svg></div><form id="key-form" class="key-fields"><span id="key-label">Select a keyframe</span><label>Time (s)<input id="key-time" type="number" step=".1" min="0"></label><label><span id="key-value-label">Value</span><input id="key-value" type="number" step=".1"></label><button>Apply keyframe</button><span class="muted">Drag diamond: time/value · circle: free Bézier handle · empty graph: scrub</span></form>`;
 const $=id=>root.querySelector('#'+id),svg=$('curve-plot');
 channels.forEach(k=>{const b=document.createElement('button');b.textContent=channelNames[k];b.dataset.channel=k;b.onclick=()=>{channel=k;render();};$( ['x','y','heading'].includes(k)?'base-channels':'gimbal-channels').append(b);});
 function openMenu(x,y){if(isPlaying())return;const menu=$('curve-menu');menu.hidden=false;menu.style.left=Math.max(8,Math.min(innerWidth-190,x))+'px';menu.style.top=Math.max(8,Math.min(innerHeight-210,y))+'px';}
 $('curve-type').onclick=()=>{const r=$('curve-type').getBoundingClientRect();if(!$('curve-menu').hidden)$('curve-menu').hidden=true;else openMenu(r.left,r.bottom+4);};
 svg.oncontextmenu=e=>{e.preventDefault();const key=e.target.closest('[data-key]');if(key)select(key.dataset.key);openMenu(e.clientX,e.clientY);};
 document.addEventListener('pointerdown',e=>{if(!e.target.closest('#curve-menu,#curve-type'))$('curve-menu').hidden=true;});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('curve-menu').hidden){$('curve-menu').hidden=true;e.stopImmediatePropagation();}},true);
 const factor=doc=>['x','y','tx','ty','tz'].includes(channel)?distanceFactor(doc.units):1;
 const limit=v=>Math.max(-(['x','y','tx','ty','tz'].includes(channel)?1000:channel==='tilt'?90:channel==='heading'?36000:180),Math.min(['x','y','tx','ty','tz'].includes(channel)?1000:channel==='tilt'?90:channel==='heading'?36000:180,v));
 function element(tag,attrs,text){const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);if(text!==undefined)el.textContent=text;svg.append(el);return el;}
 function render(time=lastTime){
  lastTime=time;const doc=draft||getDoc();if(channel==='heading'&&doc.rig?.baseMode==='follow')channel='y';if(['tx','ty','tz'].includes(channel)&&doc.rig?.aimMode!=='target')channel='pan';if(['pan','tilt'].includes(channel)&&doc.rig?.aimMode==='target')channel='tx';if(channel==='pan'&&doc.rig?.aimMode==='world')channel='tilt';const selected=getSelected(),times=arrivals(doc),f=factor(doc),w=Math.max(300,svg.clientWidth),h=Math.max(110,svg.clientHeight),pad=44;
  let values=doc.points.map(p=>(p[channel]||0)/f);doc.points.forEach((p,i)=>{if(i){const c=controls(doc.points[i-1],p,channel);values.push(((doc.points[i-1][channel]||0)+c[1])/f,((p[channel]||0)+c[3])/f);}});
  doc.points.forEach((p,i)=>{if(i&&p.curveMix?.[channel])for(let j=0;j<=80;j++)values.push(curveValue(doc.points[i-1],p,channel,j/80)/f);});
  let min=Math.min(0,...values),max=Math.max(1,...values),margin=(max-min)*.2;min-=margin;max+=margin;
  // Freeze graph bounds while dragging so the pointer never chases rescaling axes.
  if(drag){({min,max}=drag.bounds);}
  const end=drag?drag.bounds.end:Math.max(3,total(doc))*1.1,x=t=>pad+t/end*(w-pad-15),y=v=>h-28-(v/f-min)/(max-min)*(h-48);
  geometry={w,h,pad,min,max,end,x,y,f};
  svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.replaceChildren();
  for(let i=0;i<=5;i++){const t=end*i/5,yy=20+(h-48)*i/5;element('line',{x1:x(t),y1:20,x2:x(t),y2:h-28,class:'graph-grid'});element('text',{x:x(t),y:h-8,class:'graph-tick'},t.toFixed(1)+'s');element('line',{x1:pad,y1:yy,x2:w-15,y2:yy,class:'graph-grid'});element('text',{x:3,y:yy+4,class:'graph-tick'},(max-(max-min)*i/5).toFixed(1));}
  element('text',{x:4,y:12,class:'graph-tick'},['x','y','tx','ty','tz'].includes(channel)?doc.units:'deg');
  doc.points.forEach((p,i)=>{
   if(i){const a=doc.points[i-1],start=times[i-1]+a.wait,c=controls(a,p,channel),x1=x(start+c[0]*p.duration),x2=x(start+c[2]*p.duration),y1=y((a[channel]||0)+c[1]),y2=y((p[channel]||0)+c[3]);
    if(p.curveMix?.[channel]){const points=Array.from({length:81},(_,j)=>`${j?'L':'M'} ${x(start+p.duration*j/80)} ${y(curveValue(a,p,channel,j/80))}`).join(' ');element('path',{d:points,class:'curve-line'});}
    else element('path',{d:`M ${x(start)} ${y(a[channel]||0)} C ${x1} ${y1}, ${x2} ${y2}, ${x(times[i])} ${y(p[channel]||0)}`,class:'curve-line'});
    if(!p.curveMix?.[channel]&&(selected===a.id||selected===p.id)){
     for(const [side,hx,hy,kx,ky,id] of [[0,x1,y1,x(start),y(a[channel]||0),a.id],[2,x2,y2,x(times[i]),y(p[channel]||0),p.id]])if(selected===id){element('line',{x1:kx,y1:ky,x2:hx,y2:hy,class:'handle-line'});element('circle',{cx:hx,cy:hy,r:6,class:'curve-handle','data-index':i,'data-side':side});}
    }
   }
   if(p.wait)element('line',{x1:x(times[i]),y1:y(p[channel]||0),x2:x(times[i]+p.wait),y2:y(p[channel]||0),class:'curve-line hold-line'});
   const px=x(times[i]),py=y(p[channel]||0);element('path',{d:`M${px} ${py-6}l6 6 -6 6 -6 -6Z`,class:'curve-key '+(p.id===selected?'selected':''),'data-key':p.id,'data-index':i});
  });
  element('line',{x1:x(time),y1:16,x2:x(time),y2:h-28,class:'playhead'});
  for(const id of ['curve-flat','curve-linear','curve-in','curve-out','curve-type','curve-hold'])$(id).disabled=isPlaying();$('key-form').querySelector('button').disabled=isPlaying()||!selected;
  const index=doc.points.findIndex(p=>p.id===selected),p=doc.points[index];$('key-form').querySelector('.muted').textContent=p?.curveMix?.[channel]||doc.points[index+1]?.curveMix?.[channel]?'Rotated compound curve · keys remain editable; choose a Keyframe type preset to replace its handles.':'Drag diamond: time/value · circle: free Bézier handle · empty graph: scrub';$('key-label').textContent=p?`${p.name} · ${channelNames[channel]}`:'Select a keyframe';
  $('key-value-label').textContent=`Value (${['x','y','tx','ty','tz'].includes(channel)?doc.units:'°'})`;
  for(const id of ['key-time','key-value'])$(id).disabled=!p||isPlaying();$('key-time').disabled=!p||index===0||isPlaying();
  if(document.activeElement!==$('key-time'))$('key-time').value=p?Number(times[index].toFixed(3)):'';
  if(document.activeElement!==$('key-value'))$('key-value').value=p?Number(((p[channel]||0)/f).toFixed(3)):'';
  root.querySelectorAll('[data-channel]').forEach(b=>{b.hidden=['tx','ty','tz'].includes(b.dataset.channel)?doc.rig?.aimMode!=='target':['pan','tilt'].includes(b.dataset.channel)&&doc.rig?.aimMode==='target';b.classList.toggle('active',b.dataset.channel===channel);b.disabled=(b.dataset.channel==='heading'&&doc.rig?.baseMode==='follow')||(b.dataset.channel==='pan'&&doc.rig?.aimMode==='world');b.title=b.disabled?(b.dataset.channel==='pan'?'Pan counter-rotates automatically. Edit the world direction beside Gimbal aim.':'Rotation follows the path. Choose keyed rotation in Motion settings to edit it.'):'Edit '+channelNames[b.dataset.channel]+'.';});
 }
 function mode(kind){const d=structuredClone(getDoc()),index=d.points.findIndex(p=>p.id===getSelected());if(index<0){receipt('Select a keyframe before changing its handles.',true);return;}for(const i of [index,index+1]){if(i<1||i>=d.points.length)continue;const a=d.points[i-1],b=d.points[i],delta=(b[channel]||0)-(a[channel]||0);b.curves??={};if(b.curveMix)delete b.curveMix[channel];b.curves[channel]=kind==='linear'?[1/3,delta/3,2/3,-delta/3]:kind==='in'?[.42,0,1,0]:kind==='out'?[0,0,.58,0]:[1/3,0,2/3,0];}commit(d,'Applied '+kind+' interpolation');$('curve-menu').hidden=true;}
 $('curve-flat').onclick=()=>mode('smooth');$('curve-linear').onclick=()=>mode('linear');$('curve-in').onclick=()=>mode('in');$('curve-out').onclick=()=>mode('out');$('curve-hold').onclick=()=>{$('curve-menu').hidden=true;document.getElementById('hold').click();};$('curve-fit').onclick=()=>render();
 $('key-form').onsubmit=e=>{e.preventDefault();const d=structuredClone(getDoc()),index=d.points.findIndex(p=>p.id===getSelected());if(index<0)return;try{if(index)retime(d,index,Number($('key-time').value));const value=Number($('key-value').value)*factor(d);if(!Number.isFinite(value)||value!==limit(value))throw Error('Value is outside this channel’s planning limits.');d.points[index][channel]=value;commit(d,'Updated keyframe');}catch(error){receipt(error.message,true);}};
 svg.onpointerdown=e=>{
  if(isPlaying()){receipt('Pause playback before editing or scrubbing.',true);return;}
  const target=e.target.closest('[data-index]'),r=svg.getBoundingClientRect();
  if(!target){scrub(Math.max(0,Math.min(total(getDoc()),(e.clientX-r.left-geometry.pad)/(geometry.w-geometry.pad-15)*geometry.end)));return;}
  const i=Number(target.dataset.index);if(target.dataset.key)select(target.dataset.key);
  draft=structuredClone(getDoc());drag={index:i,side:target.dataset.side,startX:e.clientX,startY:e.clientY,bounds:{...geometry},original:structuredClone(draft),moved:false};svg.setPointerCapture(e.pointerId);e.preventDefault();
 };
 svg.onpointermove=e=>{
  if(!drag)return;const r=svg.getBoundingClientRect(),g=drag.bounds;
  if(Math.hypot(e.clientX-drag.startX,e.clientY-drag.startY)<3&&!drag.moved)return;drag.moved=true;
  draft=structuredClone(drag.original);const i=drag.index,p=draft.points[i],times=arrivals(draft),t=(e.clientX-r.left-g.pad)/(g.w-g.pad-15)*g.end,value=limit((g.max-(e.clientY-r.top-20)/(g.h-48)*(g.max-g.min))*g.f);
  if(drag.side===undefined){p[channel]=value;if(i){const lo=times[i-1]+draft.points[i-1].wait+.1,hi=i+1<times.length?times[i+1]-p.wait-.1:lo+599.9;retime(draft,i,Math.max(lo,Math.min(hi,t)));}}
  else{const side=Number(drag.side),a=draft.points[i-1],c=[...controls(a,p,channel)],fraction=(t-times[i-1]-a.wait)/p.duration;c[side]=Math.max(side===0?0:c[0],Math.min(side===0?c[2]:1,fraction));c[side+1]=value-(side===0?(a[channel]||0):(p[channel]||0));p.curves??={};p.curves[channel]=c;if(p.curveMix)delete p.curveMix[channel];}
  render();preview(draft);
 };
 function finish(cancel=false){if(!drag)return;const changed=drag.moved,next=draft;draft=null;drag=null;if(changed&&!cancel)commit(next,'Edited curve · preview updated');else {render();preview(getDoc());}}
 svg.onpointerup=()=>finish();svg.onpointercancel=()=>finish(true);svg.onlostpointercapture=()=>finish(true);svg.onkeydown=e=>{if(e.key==='Escape')finish(true);};
 new ResizeObserver(()=>render()).observe(svg);
 function setTime(time){lastTime=time;if(!geometry)return;const line=svg.querySelector('.playhead');if(line){const x=geometry.x(time);line.setAttribute('x1',x);line.setAttribute('x2',x);}}
 return {render,setTime,getPreview:()=>draft};
}
