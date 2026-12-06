// Each entry describes a control's location. Only its containing UI may open.
const controls={
 'OpenRig':['#esp-status'], 'Posed Path':['#plan-tab'], 'Help':['#help-tab'], 'Upgrade':['#upgrade'],
 'Field note':['#feedback'], 'Remote Control':['#remote-tab'], 'Phone':['#stream-status'], 'Gimbal':['#gimbal-status'], 'Controller':['#controller-status'],
 'Connect USB':['#usb-pick','rig'], 'Disconnect USB':['#usb-disconnect','rig'], 'Add Wi-Fi network':['.wifi-form summary','rig'],
 'Save and join':['.wifi-form button','form'], 'Connect Wi-Fi':['#wifi-pick','rig'],
 'Allow control':['#wifi-pick','wifi-prompt'], 'Search again':['#wifi-pick','wifi-prompt'],
 'Allow receiver':['#stream-settings button.primary','receiver-prompt'],
 'Sign in with Google':['[data-login]','rig'], 'Pair USB rig to my account':['[data-pair]','cloud'],
 'Your rigs':['[aria-label="Cloud rig"]','cloud'], 'Refresh rigs':['[data-refresh]','cloud'], 'Connect cloud':['[data-connect]','cloud'],
 'Connection history':['[data-history] summary','rig'], 'Install firmware':['#usb-install','upgrade'],
 'Recover interrupted update':['#usb-retry','upgrade'], 'Live base':['#base-live-tab','remote'],
 'Keyboard / buttons':['#rc-source','remote'], 'Controller test, no motion':['#rc-source','remote'], 'Game controller':['#rc-source','remote'],
 'Connect PowerA USB':['#rc-usb-connect','controller'], 'Connect gimbal':['#rc-gimbal-connect','gimbal'],
 'Pan left':['[data-gimbal="left"]','remote'], 'Pan right':['[data-gimbal="right"]','remote'],
 'Connect receiver':['#stream-settings button.primary','phone'], 'Start / retry':['#camera-start','phone'],
 'camera preview':['#view-camera']
};
export const controlNames=Object.keys(controls);
export function controlId(name){return controls[name]?.[0];}
const visible=n=>Boolean(n?.getClientRects().length);
export async function locateControl(name,showWorkspace){
 const [selector,panel]=controls[name], q=s=>document.querySelector(s);
 if(['rig','upgrade','cloud','form','wifi-prompt'].includes(panel)){
   if(!q('#usb-panel').open)q(panel==='upgrade'?'#upgrade':'#esp-status').click();
   if(panel==='form')q('.wifi-form').open=true;
 }else if(['phone','gimbal','controller','receiver-prompt'].includes(panel)){
   const chip=q('#'+({phone:'stream','receiver-prompt':'stream',gimbal:'gimbal',controller:'controller'}[panel])+'-status');
   if(chip.getAttribute('aria-expanded')!=='true')chip.click();
 }else if(panel==='remote'&&!await showWorkspace('remote'))return;
 let target=q(selector),hint=name;
 if(panel==='wifi-prompt')hint='Choose Connect Wi-Fi, then '+name+' in the Mac bridge prompt.';
 if(panel==='receiver-prompt')hint='Choose Connect receiver, then Allow receiver in the Mac bridge prompt.';
 if(!visible(target)){
   if(panel==='remote'){target=q('#base-live-tab');hint='Select Live base to see '+name;}
   else if(panel==='cloud'){target=q('[data-login]');hint='Sign in to see '+name;}
   else if(name==='Recover interrupted update'){target=q('#usb-release');hint='Recovery appears only after an interrupted update';}
   else if(name==='Connect PowerA USB'){target=q('#rc-controller-status');hint='A controller is already connected';}
   else if(name==='Sign in with Google'){target=q('[data-signout]');hint='Already signed in';}
 }
 if(!visible(target))return;
 target.scrollIntoView({block:'nearest',inline:'nearest'});
 const root=target.closest('dialog')||document.body;
 const label=document.createElement('div');label.className='control-location';label.setAttribute('role','status');label.textContent='Here · '+hint;
 const clear=()=>{label.remove();target.classList.remove('control-located');document.removeEventListener('pointerdown',clear,true);document.removeEventListener('keydown',clear,true);};
 document.dispatchEvent(new Event('openrig-location-clear'));document.addEventListener('openrig-location-clear',clear,{once:true});
 root.append(label);target.classList.add('control-located');
 const r=target.getBoundingClientRect();
 label.style.left=Math.max(6,Math.min(innerWidth-label.offsetWidth-6,r.left))+'px';
 label.style.top=(r.bottom+label.offsetHeight+10<innerHeight?r.bottom+6:Math.max(5,r.top-label.offsetHeight-6))+'px';
 document.addEventListener('pointerdown',clear,true);document.addEventListener('keydown',clear,true);
 setTimeout(()=>{clear();document.removeEventListener('openrig-location-clear',clear);},6500);
}
