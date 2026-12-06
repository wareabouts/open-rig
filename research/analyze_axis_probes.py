import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from research.analyze_positioning import timestamp,mean_rotation
rows=[json.loads(l) for l in open(sys.argv[1])]
for r in rows:
 if r['event']!='axis_probe_result':continue
 s=next(x for x in rows if x['event']=='axis_probe_start' and x['id']==r['id']);t0,t1=timestamp(s),timestamp(r)
 frames=[x for x in rows if x['event']=='vision_track' and x.get('valid')]
 a=mean_rotation([x for x in frames if t0-.5<=x['capture_epoch_ms']/1000<=t0]);b=mean_rotation([x for x in frames if t1-.5<=x['capture_epoch_ms']/1000<=t1]);vec=cv2.Rodrigues(b@a.T)[0].flatten()*180/np.pi if a is not None and b is not None else None
 print(json.dumps(dict(axis=r['axis'],raw=r['speed'],seconds=r['duration'],encoder=r['encoder_delta'],camera_vector=vec.tolist() if vec is not None else None,error=r['error'])))
