"""Exercise actual pulse ramps via the app, with all motor power disconnected.
Nonzero STEP pulses are generated. Never run with battery/driver power attached.
"""
import argparse,json,pathlib,threading,time,urllib.request,uuid
p=argparse.ArgumentParser();p.add_argument('--motor-power-disconnected',action='store_true',required=True);p.add_argument('--output',default='runs/base-ramps.jsonl');a=p.parse_args()
root='http://127.0.0.1:8766';token=json.load(urllib.request.urlopen(root+'/api/session'))['token'];rows=[];done=threading.Event();errors=[]
def api(path,payload=None):
 req=urllib.request.Request(root+path,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json','Origin':root,'X-Session-Token':token})
 with urllib.request.urlopen(req,timeout=2) as r:return json.load(r)
def wait(predicate,timeout=3):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  s=api('/api/state')
  if predicate(s):return s
  time.sleep(.02)
 raise AssertionError('Expected ramp state did not arrive')
def poll():
 last=0
 try:
  while not done.is_set():
   s=api('/api/state');rows.append({'host_s':time.monotonic(),'state':s})
   if s['usb']!='connected':raise AssertionError(s.get('error'))
   if time.monotonic()-last>.2:api('/api/action',{'action':'heartbeat'});last=time.monotonic()
   done.wait(.05)
 except Exception as e:errors.append(str(e))
def action(payload):
 rows.append({'host_s':time.monotonic(),'request':payload});api('/api/base',payload)
def start(release=300):
 b=wait(lambda s:s['board'].get('armed') and s['board_age']<.3)['board'];assert b['rc_smoothing']
 g=str(uuid.uuid4());action({'kind':'start','gesture':g,'arm_id':b['arm_id'],'mode':'drive','start_ms':1000,'release_ms':release,'speed':2000});return g
seq=0
def run(g,seconds):
 global seq
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  seq+=1;action({'kind':'update','gesture':g,'sequence':seq,'left':2000,'right':2000});time.sleep(.075)
worker=None
try:
 api('/api/connect_wifi',{'host':'192.168.50.197','id':'181f5d76efd0'});wait(lambda s:s['usb']=='connected')
 worker=threading.Thread(target=poll);worker.start()
 g=start();begin=time.monotonic();run(g,1.25)
 b=wait(lambda s:s['board']['left_rate']==2000)['board'];assert b['right_rate']==2000
 print('Reached 2000 steps/s with one-second ramp',flush=True)
 action({'kind':'end','gesture':g,'smooth':True});released=time.monotonic()
 wait(lambda s:s['board'].get('releasing'),.3);wait(lambda s:not s['board']['moving'] and not s['board'].get('releasing'),.7)
 print('Release-to-stopped feedback',round(time.monotonic()-released,3),'s',flush=True)
 # Re-press while slowing: old release must not cancel the new hold.
 g=start(2000);run(g,1.2);action({'kind':'end','gesture':g,'smooth':True});time.sleep(.15)
 g=start();run(g,.6);assert api('/api/state')['board']['left_rate']>=1900
 action({'kind':'end','gesture':g,'smooth':True});time.sleep(.08);at=time.monotonic();action({'kind':'stop'})
 wait(lambda s:not s['board']['moving'],.5);print('Stop interrupts release in',round(time.monotonic()-at,3),'s',flush=True)
 # Lost control updates remain an immediate stop, regardless of release setting.
 g=start(2000);run(g,1.2);at=time.monotonic()
 stopped=wait(lambda s:not s['board']['moving'],.7);b=stopped['board']
 assert not b['releasing']
 assert any('hold expired' in e['message'].lower() for e in stopped.get('events',[])) or 'expired' in b['last_stop'].lower() or 'timeout' in b['last_stop'].lower()
 print('Missing-update stop in',round(time.monotonic()-at,3),'s',flush=True)
 assert not errors,errors
 assert not b['rejected_commands'],b['rejected_commands']
 print('PASS firmware',b['build'],'boot',b['boot_id'],flush=True)
finally:
 try:action({'kind':'stop'})
 finally:
  done.set()
  if worker:worker.join(3)
  pathlib.Path(a.output).write_text(''.join(json.dumps(r)+'\n' for r in rows))
  api('/api/disconnect_usb',{})
