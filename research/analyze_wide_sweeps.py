"""Report optical coverage and joint deltas without filling occluded intervals."""
import json,datetime
from pathlib import Path
import numpy as np,cv2
records=[json.loads(l) for l in open('runs/horizontal-wide-sweeps.jsonl')]
windows=[dict(record=r,frames=[]) for r in records]
for p in set(r['log'] for r in records):
 for line in open(p):
  if '"vision_track"' not in line:continue
  f=json.loads(line);t=f.get('capture_epoch_ms',0)/1000
  for w in windows:
   r=w['record']
   if r['start_epoch']<=t<=r['end_epoch']:w['frames'].append(f);break
out=[]
for w in windows:
 r=w['record'];frames=w['frames'];valid=[f for f in frames if f.get('valid') and f.get('rotation')]
 endpoints=[]
 for side in [frames[:30],frames[-30:]]:
  fs=[f for f in side if f.get('valid') and f.get('rotation')]
  if len(fs)>=15:
   u,_,v=np.linalg.svd(np.mean([f['rotation'] for f in fs],axis=0));d=np.eye(3);d[-1,-1]=np.linalg.det(u@v);endpoints.append(u@d@v)
  else:endpoints.append(None)
 angle=None
 if all(x is not None for x in endpoints):angle=float(np.linalg.norm(cv2.Rodrigues(endpoints[1]@endpoints[0].T)[0])*180/np.pi)
 row=dict(axis=r['axis'],speed=r['speed'],start=r['result'].get('encoder_start'),end=r['result'].get('encoder_end'),delta=r['result'].get('encoder_delta'),reason=r['result'].get('reason'),status=r['result'].get('status'),camera_valid_fraction=len(valid)/len(frames) if frames else 0,frames=len(frames),camera_endpoint_rotation_deg=angle,faces=sorted(set(tuple(f.get('visible_ids',[])) for f in valid)))
 out.append(row)
Path('runs/horizontal-wide-analysis.json').write_text(json.dumps(out,indent=2))
for r in out:print(json.dumps(r))
