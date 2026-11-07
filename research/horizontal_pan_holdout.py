"""Bounded pan moves through the existing camera/heartbeat-guarded controller."""
import json,time,urllib.request,urllib.error,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pan_mapping import PanMap
mapping=PanMap.load("horizontal")
base='http://127.0.0.1:8765'
def get():return json.load(urllib.request.urlopen(base+'/api/state',timeout=3))
s=get();headers={'Origin':base,'X-Control-Token':s['token'],'Content-Type':'application/json'}
def post(path,data={}):
 try:
  return json.load(urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(data).encode(),headers=headers),timeout=4))
 except urllib.error.HTTPError as exc:
  raise RuntimeError(json.load(exc).get('error',str(exc))) from exc
def settled():
 values=[];start=time.time()*1000
 for _ in range(8):
  r=post('/api/pan/read');values.append(r['telemetry']['84']);time.sleep(.12)
 return dict(start_ms=start,end_ms=time.time()*1000,readings=values)
out=Path('runs/horizontal-pan-holdout.json');records=json.loads(out.read_text()) if out.exists() else []
try:
 for target in map(float,sys.argv[1:]):
  before=settled()
  state=post('/api/position/start',dict(target=mapping.physical(target),speed=50,easing='smooth',require_camera=True,coordinate='corrected',map_profile='horizontal'));identity=state['position']['id'];seq=0;deadline=time.monotonic()+22
  while state['position']['active']:
   if time.monotonic()>deadline:raise RuntimeError('Bounded test deadline exceeded')
   state=post('/api/position/heartbeat',dict(id=identity,sequence=seq));seq+=1;time.sleep(.08)
  result=state['position'];print(json.dumps({k:result.get(k) for k in ['status','start_angle','final_angle','encoder_displacement','camera_rotation_deg','physical_target','physical_final','physical_error','message']}),flush=True)
  if result['status'] not in ('reached','missed'):raise RuntimeError(result['message'])
  after=settled();records.append(dict(target=target,physical_target=mapping.physical(target),before=before,after=after,result=result,log=state['log_path']));out.write_text(json.dumps(records,indent=2))
finally:post('/api/stop')
