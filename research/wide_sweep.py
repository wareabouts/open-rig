"""Drive one existing bounded survey at a time; stop and save every outcome."""
import json,sys,time,urllib.request,urllib.error
from pathlib import Path
base='http://127.0.0.1:8765'
def get():return json.load(urllib.request.urlopen(base+'/api/state',timeout=4))
s=get();h={'Origin':base,'X-Control-Token':s['token'],'Content-Type':'application/json'}
def post(path,data={}):
 try:return json.load(urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(data).encode(),headers=h),timeout=5))
 except urllib.error.HTTPError as e:raise RuntimeError(json.load(e).get('error',str(e))) from e
axis,speed,duration=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]);record=dict(axis=axis,speed=speed,duration=duration,start_epoch=time.time(),log=s['log_path']);error=None
try:
 s=post('/api/axis/survey',dict(axis=axis,speed=speed,duration=duration));identity=s['position']['id'];seq=0;deadline=time.monotonic()+duration+12
 while s['position']['active']:
  if time.monotonic()>deadline:raise RuntimeError('Survey deadline exceeded')
  s=post('/api/position/heartbeat',dict(id=identity,sequence=seq));seq+=1;time.sleep(.08)
except Exception as e:error=str(e)
finally:
 try:post('/api/stop')
 except Exception as e:error=(error or '')+' Cleanup: '+str(e)
 s=get();record.update(result=s['position'],error=error,end_epoch=time.time(),phase=s['phase'])
 with open('runs/horizontal-wide-sweeps.jsonl','a') as f:f.write(json.dumps(record)+'\n')
 print(json.dumps(record),flush=True)
if error or record['result'].get('status')!='complete':sys.exit(1)
