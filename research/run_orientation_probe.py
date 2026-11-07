"""Run the shared guarded orientation probe, keeping the UI Stop button active."""
import json,time,urllib.request
b='http://127.0.0.1:8765'
def get():return json.load(urllib.request.urlopen(b+'/api/state',timeout=5))
s=get();h={'Origin':b,'X-Control-Token':s['token'],'Content-Type':'application/json'}
def post(p,data={}):return json.load(urllib.request.urlopen(urllib.request.Request(b+p,data=json.dumps(data).encode(),headers=h),timeout=5))
r={'log':s['log_path'],'start_epoch':time.time()}
try:
 s=post('/api/orientation/probe');identity=s['position']['id'];seq=0;deadline=time.monotonic()+12
 while s['position']['active']:
  if time.monotonic()>deadline:raise RuntimeError('Probe deadline exceeded')
  s=post('/api/position/heartbeat',dict(id=identity,sequence=seq));seq+=1;time.sleep(.04)
except Exception as e:r['error']=str(e)
finally:
 try:post('/api/stop')
 except Exception as e:r['stop_error']=str(e)
 r.update(end_epoch=time.time(),state=get());r['state'].pop('token',None)
 open('runs/orientation-switch-probe.json','w').write(json.dumps(r,indent=2));print(json.dumps({k:v for k,v in r.items() if k!='state'}));print(json.dumps(r['state']['position']))
