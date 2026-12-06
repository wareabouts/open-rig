// Reading a guide never opens a device, requests permission or sends a motion command.
export const TOUR_KEY = 'openrig.welcome.v1';
export const steps = [
 ['Meet your rig', 'Start in simulation', 'OpenRig moves a wheeled tripod and aims its gimbal. You can explore Posed Path and preview camera moves without connecting anything. Your drafts stay in this browser.'],
 ['First connection', 'Set up Wi-Fi over USB', 'Switch off rig and bench power. In desktop Chrome or Edge, plug in a USB data cable. Click OpenRig in the device row, then Connect USB. Open Add Wi-Fi network, enter a 2.4 GHz network and choose Save and join. Wait for Wi-Fi joined.'],
 ['Choose a connection', 'Connect the controller', 'For local control, start the paired Mac bridge on the rig’s network and choose OpenRig → Connect Wi-Fi. For cloud control, sign in with an approved Google account and pair the rig over USB first. Help has both walkthroughs.'],
 ['First movement', 'Test with the wheels raised', 'Disconnect USB in the app and unplug the cable before switching on motor power. Open Remote Control → Live base, choose Keyboard / buttons and start at low speed. Release to stop. Keep the rig’s power switch within reach.'],
 ['Back here anytime', 'Find help and firmware', 'Help covers the gimbal, game controller, phone camera and connection recovery. Upgrade shows the current firmware. Replay this introduction from Settings → Replay welcome tour.']
];

export const guides = [
 ['Connect the rig', [
  ['Set up USB and save a Wi-Fi network', [
    'Switch off rig and bench power, or remove the battery and switch off bench power. Use a USB data cable and desktop Chrome or Edge.',
    'Click OpenRig → Connect USB. Select the ESP32 serial port and wait for its build to appear. “No battery sensed” is expected on USB alone.',
    'Open Add Wi-Fi network. Enter the exact 2.4 GHz network name and password, then Save and join. Wait for Wi-Fi joined and an IP address.'],
   'No port? Close other serial monitors and try a data-capable cable. If joining fails, correct the name or password and use Save and join again.'],
  ['Drive over local Wi-Fi with the Mac bridge', [
    'Put the Mac and rig on the same network. Start the OpenRig Mac bridge. For first pairing on a new Mac, use the local controller at 127.0.0.1:8766 to connect USB and save the rig’s Wi-Fi network. This gives that Mac its own pairing key.',
    'Disconnect USB in the controller and unplug the cable before you power the wheels. Open the hosted app on that Mac and choose OpenRig → Connect Wi-Fi.',
    'Allow local network access if prompted. Choose the paired rig, select Allow control and wait for Wi-Fi connected.'],
   'No paired rig? Check the network shown on the OLED, confirm the bridge is running on this Mac, then choose Search again.'],
  ['Connect through the cloud', [
    'With the rig on USB only, save Wi-Fi first. Choose OpenRig → Sign in with Google using an approved account. Reconnect USB if sign-in closed it.',
    'Choose Pair USB rig to my account and wait for pairing to finish. Disconnect USB and unplug the cable before switching on motor power.',
    'Open OpenRig, choose your rig under Your rigs, then Connect cloud. Wait for fresh rig feedback before using the controls.'],
   'Rig missing? Use Refresh rigs and check the signed-in account. A new owner needs access from the project administrator. If feedback is delayed, release the controls and wait. Reconnect if the session ends.']
 ]],
 ['Controls and camera', [
  ['Try the keyboard or a game controller', [
    'Support both wheels, keep the area clear and set a low speed. Choose Remote Control → Live base. With Keyboard / buttons selected, hold W or S to drive and A or D to steer. Release to stop.',
    'To check a gamepad, select Controller test, no motion. Click the page, press A, then open Controller in the device row and check the axes. For a wired PowerA in Chrome, choose Connect PowerA USB.',
    'Center both sticks before selecting Game controller. The left stick drives and steers. The right stick aims a connected gimbal.'],
   'Wheels still? USB alone powers the ESP32 while the motor drivers have no battery power. Exit the on-rig menus, check the battery indicator and wait for fresh feedback. Use the physical stop or power switch if movement continues.'],
  ['Connect and aim the gimbal', [
    'Power on the gimbal near the rig and close Hohem Joy or any other app using the head. Connect the controller to OpenRig first.',
    'Open Gimbal in the device row and select Connect gimbal. Wait for connected, then close the panel.',
    'In Remote Control → Live base, choose Keyboard / buttons. Use the arrow keys or hold Pan left / Pan right. A powered head can be tested with the base on USB only.'],
   'If discovery times out, power-cycle just the head, confirm other apps released it, then choose Connect gimbal again.'],
  ['Show a Blackmagic Camera phone stream', [
    'Start the Mac bridge and put the phone and Mac on the same Wi-Fi. Open Phone → Connect receiver, then Allow receiver.',
    'Choose the Mac’s network address and Start / retry. In Blackmagic Camera on the phone, configure a custom SRT stream in caller mode using the displayed destination, port and passphrase. Start with H.264.',
    'Start streaming on the phone. Wait for Phone · Live, then use the camera preview button. Video stays on the local network.'],
   'Waiting for video? Confirm the Mac address and stream settings, select Start / retry and restart streaming on the phone.']
 ]],
 ['Updates and recovery', [
  ['Install or recover firmware', [
    'Stop motion, exit Teach, switch off the rig and bench supply, and connect USB only. In desktop Chrome or Edge, open Upgrade → Connect USB and select the rig.',
    'Compare Available with the build on your board. Already installed means no update is needed. Otherwise confirm USB-only power and choose Install firmware.',
    'Leave USB connected and the tab open through writing, verification and restart. Wait for Verified and the new build before disconnecting.'],
   'Interrupted during writing? Leave external power off. In the same browser, open Upgrade and choose Recover interrupted update for the same board.'],
  ['Recover after a dropped connection', [
    'Release all controls. If the rig keeps moving, use its physical stop or switch off motor power.',
    'Check the OLED network and battery status. In OpenRig, reconnect using your original method. Cloud users can open Connection history for recent status changes.',
    'Wait for fresh readings. Start a new gesture with the wheels raised before returning the rig to the ground.'],
   'For a repeatable problem, choose Field note and describe the connection method, what you pressed and what happened.']
 ]]
];

function el(tag, text, cls) {
 const node=document.createElement(tag);
 if(text)node.textContent=text;
 if(cls)node.className=cls;
 return node;
}
function button(text, handler) {
 const b=el('button',text); b.type='button'; b.onclick=handler; return b;
}
export function shouldWelcome(seen, url, dialogOpen) {
 return !seen && !url.hash && !url.searchParams.has('upgrade') && !dialogOpen;
}
export function mountHelp(showWorkspace) {
 const byId=id=>document.getElementById(id);
 const css=el('link'); css.rel='stylesheet'; css.href='/help.css'; document.head.append(css);
 const page=el('main',null,'help-page'); page.id='help-page';
 const title=el('h1','OpenRig help'); title.tabIndex=-1; page.append(title,el('p','Choose a task for steps and troubleshooting.'));
 const tourButton=button('Replay welcome tour',()=>start(tourButton)); page.append(tourButton);
 for(const [group,items] of guides){
   const section=el('section'); section.append(el('h2',group));
   for(const [label,lines,tip] of items){
     const entry=el('details'), list=el('ol');
     for(const line of lines)list.append(el('li',line));
     entry.append(el('summary',label),list,el('p',tip,'help-tip')); section.append(entry);
   }
   page.append(section);
 }
 byId('planner').after(page);
 const help=button('Help',async()=>{
   if(!await showWorkspace('help'))return;
   byId('drawer').hidden=true;
   title.focus();
 });help.id='help-tab';help.setAttribute('aria-controls',page.id);byId('sequence-tab').after(help);
 const settings=el('section');settings.append(el('h3','Getting started'));
 const replay=button('Replay welcome tour',()=>start(replay));
 const result=el('p');result.setAttribute('role','status');
 const reset=button('Show tour on next visit',()=>{
   try{localStorage.removeItem(TOUR_KEY);result.textContent='The tour will open on your next visit to the home page.';}
   catch{result.textContent='This browser could not save that preference. Use Replay welcome tour instead.';}
 });
 settings.append(replay,reset,result);
 document.querySelector('#drawer .drawer-top').after(settings);
 const dlg=el('dialog',null,'welcome-tour');dlg.setAttribute('aria-labelledby','welcome-title');
 const count=el('small'),heading=el('h2'),body=el('p'),progress=el('progress'),actions=el('div',null,'welcome-actions');
 heading.id='welcome-title';heading.tabIndex=-1;dlg.setAttribute('aria-describedby','welcome-copy');body.id='welcome-copy';
 progress.max=steps.length;progress.setAttribute('aria-label','Tour progress');
 let index=0,opener;
 const skip=button('Skip tour',()=>dlg.close()),prev=button('Back',()=>draw(index-1)),next=button('Next',()=>index===steps.length-1?dlg.close():draw(index+1));
 next.className='primary';actions.append(skip,prev,next);dlg.append(count,progress,heading,body,actions);document.body.append(dlg);
 function draw(i){index=i;const [section,name,copy]=steps[i];count.textContent='Step '+(i+1)+' of '+steps.length+' · '+section;
   progress.value=i+1; heading.textContent=name;body.textContent=copy;prev.disabled=i===0;next.textContent=i===steps.length-1?'Finish':'Next';heading.focus();}
 function start(from){opener=from;dlg.showModal();draw(0);}
 // Keep tour keys out of the planner’s document-level rehearsal shortcuts.
 dlg.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();dlg.close();}else e.stopPropagation();});
 dlg.addEventListener('cancel',e=>{e.preventDefault();dlg.close();});
 dlg.addEventListener('close',()=>{try{localStorage.setItem(TOUR_KEY,'done');}catch{}(opener||help).focus();});
 let seen;try{seen=localStorage.getItem(TOUR_KEY);}catch{seen=true;}
 function openHelpLink(){if(location.hash==='#help'&&!document.querySelector('dialog[open]'))help.click();}
 window.addEventListener('hashchange',openHelpLink);
 if(shouldWelcome(seen,new URL(location.href),Boolean(document.querySelector('dialog[open]'))))start(null);
 else openHelpLink();
}
