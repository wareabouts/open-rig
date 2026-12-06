import {finishLogin} from './cloud-auth.mjs';
try{await finishLogin();location.replace('/#wifi');}
catch(e){document.querySelector('[role=status]').textContent=e.message;}
