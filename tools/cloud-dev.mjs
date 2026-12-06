// Serve the production UI with an in-memory rig. No network beyond loopback.
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
const root=new URL('../hosting/public/',import.meta.url);
const types={html:'text/html',mjs:'text/javascript',js:'text/javascript',css:'text/css',svg:'image/svg+xml',png:'image/png',json:'application/json'};
createServer(async(req,res)=>{
 try{
  if(req.method!=='GET'||req.headers.host!=='127.0.0.1:8784')throw Error();
  let name=req.url.split('?')[0].slice(1)||'index.html';
  if(!/^[\w./-]+$/.test(name)||name.includes('..')||name.startsWith('/')||name==='firmware.bin')throw Error();
  const type=types[name.split('.').pop()];if(!type)throw Error();
  const f=name==='cloud-auth.mjs'?new URL('./cloud-dev-auth.mjs',import.meta.url):new URL(name,root);
  let data=await readFile(f);
  if(name==='index.html')data=data.toString().replace(/(<body[^>]*>)/,'$1<aside style="background:#ffda75;color:#111;padding:6px;text-align:center">Developer simulator · no hardware or Firebase access</aside>');
  res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store','Permissions-Policy':'usb=(), serial=(), hid=(), bluetooth=()','Content-Security-Policy':"default-src 'self'; connect-src 'self'; frame-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; form-action 'none'"});res.end(data);
 }catch{res.writeHead(404);res.end();}
}).listen(8784,'127.0.0.1',()=>console.log('Developer simulator at http://127.0.0.1:8784/#wifi'));
