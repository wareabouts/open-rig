import {mountSettings} from './settings.mjs';
import {mountHelp} from './help.mjs';
import {status,command,cloudHeadStatus,recordHeadEdge} from './usb-panel.mjs';

const offline='This action is unavailable on the website. Check OpenRig or Phone for connection options.';
export async function api(path,body){
  if(!body){
    switch(path){
      case '/api/session': return {token:'simulation'};
      case '/api/state': return status();
      case '/api/measurements': return {};
      case '/api/rigs': return {rigs:[],detail:offline};
      case '/api/video': return {state:'off',available:false};
    }
  }
  if(body&&['/api/action','/api/base','/api/joystick'].includes(path))return command(path,body);
  throw Error(offline);
}

api.cloudHeadStatus=cloudHeadStatus;api.recordHeadEdge=recordHeadEdge;

export function setupPreview(showWorkspace){
  function showDevice(){
    if(document.querySelector('dialog[open]'))return;
    if(location.hash==='#wifi'){
      document.getElementById('esp-status').click();
      document.querySelector('.wifi-form').open=true;
    }else if(location.hash==='#phone'){
      const phone=document.getElementById('stream-status');
      if(phone.getAttribute('aria-expanded')!=='true')phone.click();
    }
  }
  window.addEventListener('hashchange',showDevice);
  showDevice();
  mountHelp(showWorkspace);
  mountSettings();
  for(const id of ['teaching-settings','live-tab','open-live','network-settings']){
    const widget=document.getElementById(id);
    if(widget){widget.inert=true;widget.style.setProperty('display','none','important');}
  }
}
