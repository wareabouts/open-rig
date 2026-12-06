import {icon} from './icons.js';
export function rigChip(s){
 const fresh=s?.usb==='connected'&&s.board_age!=null&&s.board_age<3,b=s?.board||{};
 const cloud=s?.usb==='connected'&&s.transport==='firebase';
 const link=cloud?'Cloud':s?.usb==='connected'?(fresh?(s.transport==='wifi'?'Wi-Fi':'USB'):'feedback delayed'):s?.usb==='connecting'?'connecting':'disconnected';
 const percent=fresh&&b.battery_valid&&Number.isInteger(b.battery_percent)&&b.battery_percent>=0?Math.min(100,b.battery_percent):null;
 return {link,percent,warning:s?.usb==='error'||(s?.usb==='connected'&&!fresh),detail:s?.error||(!fresh?(cloud?'Cloud controller connected. Rig feedback is delayed. Release controls and wait for a fresh report.':'Select OpenRig to connect or retry.'):b.battery_valid?'Estimated remaining battery.':'No battery voltage sensed. USB can power the board without motor power. If the battery is on, power off and check the sense connection.')};
}
export function renderRigChip(chip,s){
 const r=rigChip(s);chip.replaceChildren();
 const label=document.createElement('span');label.textContent='OpenRig · '+r.link;chip.append(label);
 if(s?.usb==='connected'){
  const battery=document.createElement('span');battery.className='battery-chip';battery.setAttribute('aria-label',r.percent==null?'Battery unavailable':`Battery ${r.percent}%`);
  const outline=document.createElement('span');outline.className='battery-icon';outline.dataset.known=String(r.percent!=null);outline.style.setProperty('--battery-level',(r.percent??0)+'%');const text=document.createElement('span');text.textContent=r.percent==null?'—':`${r.percent}%`;const contrast=text.cloneNode(true);contrast.className='battery-contrast';contrast.setAttribute('aria-hidden','true');outline.append(text,contrast);battery.append(outline);chip.append(battery);
 }
 chip.dataset.state=r.warning?'warning':s?.usb==='connected'?'live':'off';chip.title=r.detail;
}
export function devicePopover(chip,title,content){
 const root=document.createElement('section');root.className='connection-popover device-popover';root.hidden=true;root.setAttribute('aria-label',title);
 const header=document.createElement('div');header.className='tools';const heading=document.createElement('strong');heading.textContent=title;const close=document.createElement('button');close.className='close-icon';close.innerHTML=icon('close');close.title='Close '+title;close.setAttribute('aria-label',close.title);header.append(heading,close);root.append(header,content);document.body.append(root);
 const hide=()=>{root.hidden=true;chip.setAttribute('aria-expanded','false');};close.onclick=hide;
 chip.onclick=()=>{root.hidden=!root.hidden;chip.setAttribute('aria-expanded',String(!root.hidden));if(!root.hidden){const r=chip.getBoundingClientRect();root.style.left=Math.max(8,Math.min(innerWidth-root.offsetWidth-8,r.left))+'px';root.style.top=(r.bottom+6)+'px';}};
 document.addEventListener('pointerdown',e=>{if(!root.contains(e.target)&&!chip.contains(e.target))hide();});document.addEventListener('keydown',e=>{if(e.key==='Escape')hide();});return root;
}
export function recovery(text){
 if(/couldn't deliver stop|timer fault|invalid command/i.test(text))return {level:'critical',summary:'Stop or control fault',detail:text+' Use the physical Stop or disconnect motor power if movement continues.',action:'Open diagnostics',target:'diagnostics'};

 if(/saved shot|draft|save this shot|storage|import.*backup/i.test(text))return {level:'warning',summary:'Saved shot needs attention',detail:text,action:'Recover draft',target:'draft'};
 if(/OLED|display update/i.test(text))return {level:'warning',summary:'Display connection interrupted',detail:text+' Stop and switch off power before reseating the display connector.',action:'Inspect display',target:'diagnostics'};
 if(/gimbal/i.test(text))return {level:'warning',summary:'Gimbal needs attention',detail:text+' Power on the gimbal, close Hohem Joy, then use Connect gimbal.',action:'Gimbal connection',target:'gimbal'};

 if(/encoder|magnet/i.test(text))return {level:'warning',summary:'Encoder readings interrupted',detail:text+' Release the controls and clear any wheel obstruction. If readings recover, press a direction again. If this repeats, switch off motor power and reseat the affected leg connector; inspect the encoder magnet.',action:'Inspect encoders',target:'diagnostics'};
 if(/menu open|on-rig menu|double-click back to home/i.test(text))return {level:'info',summary:'On-rig menu open',detail:'Double-press the rig button to go back. Repeat until the battery screen appears, then release and press a direction.',action:'Rig connection',target:'rig'};
 if(/connect|bridge|fetch|feedback|timeout|stale|network/i.test(text))return {level:'warning',summary:'Rig connection needs attention',detail:text+' Release the controls. Open OpenRig and retry the connection.',action:'Reconnect rig',target:'rig'};
 if(/fault|failed|unavailable|invalid|error/i.test(text))return {level:/timer|invalid command/i.test(text)?'critical':'warning',summary:text.split('.')[0],detail:text,action:'Open diagnostics',target:'diagnostics'};
 return {level:'info',summary:text,detail:text,action:'',target:''};
}
export function mountDeviceUi({openSettings}){
 const $=id=>document.getElementById(id);
 const controller=document.createElement('div');controller.append($('rc-controller-status'),$('rc-controller-axes'),$('rc-usb-connect'));devicePopover($('controller-status'),'Game controller',controller);
 const gimbal=document.createElement('div');gimbal.append($('rc-gimbal-connect'),$('rc-gimbal-status'),$('rc-gimbal-message'));devicePopover($('gimbal-status'),'Gimbal',gimbal);
 // Use one copy of stream settings, so credentials and retry state stay intact.
 devicePopover($('stream-status'),'Phone · Blackmagic Camera',$('stream-settings'));
 const feed=document.createElement('details');feed.id='activity-feed';feed.innerHTML='<summary>Activity · no issues</summary><ol></ol>';document.body.append(feed);const list=feed.querySelector('ol'),summary=feed.querySelector('summary');let last='';
 function add(text){if(!text||text===last)return;last=text;const r=recovery(text),row=document.createElement('li');row.dataset.level=r.level;
  const stamp=document.createElement('time');stamp.textContent=new Date().toLocaleTimeString();const detail=document.createElement('details');const title=document.createElement('summary');title.textContent=r.summary;title.title=r.detail;const p=document.createElement('p');p.textContent=r.detail;detail.append(title,p);row.append(stamp,detail);
  if(r.action){const button=document.createElement('button');button.textContent=r.action;button.onclick=()=>r.target==='rig'?$('esp-status').click():r.target==='gimbal'?$('gimbal-status').click():openSettings(r.target==='draft'?'pose-library':'base-direction-settings');row.append(button);}
  list.prepend(row);while(list.children.length>60)list.lastElementChild.remove();summary.textContent='Activity · '+r.summary;feed.dataset.level=r.level;
 }
 const messages=['drive-message','rc-gimbal-message','notice-text'];for(const id of messages){const node=$(id);new MutationObserver(()=>{if(node.textContent)add(node.textContent);else if(id==='drive-message'){last='';summary.textContent='Activity · controls recovered';feed.dataset.level='info';}}).observe(node,{childList:true,characterData:true,subtree:true});}
 function closes(){for(const b of document.querySelectorAll('[data-close],#close-settings,#close-live,#camera-hide,#fb-close,#fb-cancel,.toast button')){if(b.classList.contains('close-icon'))continue;b.classList.add('close-icon');b.innerHTML=icon('close');b.setAttribute('aria-label',b.title||'Close panel');}}
 closes();new MutationObserver(closes).observe(document.body,{childList:true,subtree:true});
 return {add};
}
