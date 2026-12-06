import {icon} from './icons.js';

const chapters=[
 ['base-direction-settings','usb','Live base','Check wheel direction, calibrate the base and inspect its connection.'],
 ['rig-settings','scale','Motion model','Set the dimensions and movement limits used to plan a shot.'],
 ['pose-library','route','Shot & poses','Edit saved points, add a relative move or recover a previous save.'],
 ['diag-settings','download','Diagnostics','Copy events or save a rehearsal to investigate a problem.'],
 ['note-settings','flag','Field notes','Read the observations you saved from this browser.'],
 ['welcome-settings','start','Getting started','Replay the four-step tour or show it the next time you visit.']
];

export function mountSettings(){
 const drawer=document.getElementById('drawer');
 const head=drawer.querySelector('.drawer-top'),nav=document.createElement('nav');
 nav.className='settings-index';nav.setAttribute('aria-label','Settings contents');
 const label=document.createElement('small');label.textContent='JUMP TO';nav.append(label);head.after(nav);
 const contents=document.createElement('button');contents.type='button';contents.textContent='Contents ↑';contents.className='settings-to-top';
 contents.setAttribute('aria-label','Back to settings contents');head.querySelector('button').before(contents);
 contents.onclick=()=>{drawer.scrollTop=0;nav.querySelector('button').focus({preventScroll:true});};
 const entries=chapters.map(([id,glyph,title,desc])=>{
   const section=document.getElementById(id);section.classList.add('settings-chapter');
   const old=section.querySelector(':scope > .panel-label');if(old)old.hidden=true;
   if(id==='base-direction-settings')section.querySelector('.row strong').hidden=true;
   if(id==='rig-settings')section.querySelector(':scope > p.muted').textContent='Update the geometry when you change the tripod leg extension.';
   const h=document.createElement('h2');h.id=id+'-heading';h.tabIndex=-1;h.innerHTML=icon(glyph);h.append(title);
   section.setAttribute('aria-labelledby',h.id);
   const detail=document.createElement('p');detail.className='chapter-description';detail.textContent=desc;
   section.prepend(h,detail);drawer.append(section);
   const link=document.createElement('button');link.type='button';link.innerHTML=icon(glyph);link.append(title);link.setAttribute('aria-controls',id);
   link.onclick=()=>{section.scrollIntoView({block:'start'});h.focus({preventScroll:true});};
   nav.append(link);return {section,link};
 });
 const mark=()=>{
   if(drawer.hidden)return;
   const y=head.getBoundingClientRect().bottom+20;
   let current=entries[0];for(const e of entries)if(e.section.getBoundingClientRect().top<=y)current=e;
   if(drawer.scrollTop>0&&drawer.scrollTop+drawer.clientHeight>=drawer.scrollHeight-3)current=entries.at(-1);
   for(const e of entries){if(e===current)e.link.setAttribute('aria-current','location');else e.link.removeAttribute('aria-current');}
 };
 drawer.addEventListener('scroll',mark,{passive:true});
 new MutationObserver(mark).observe(drawer,{attributes:true,attributeFilter:['hidden']});
}
