"""Offline positioning evidence; reads journals, never controls hardware."""
import json,sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime
import numpy as np
import cv2
from pan_position import angle_delta

def timestamp(r):return datetime.fromisoformat(r['time']).timestamp()
def mean_rotation(frames):
 matrices=[r['rotation'] for r in frames if r.get('valid') and r.get('rotation')]
 if not matrices:return None
 u,_,v=np.linalg.svd(np.mean(matrices,axis=0));d=np.eye(3);d[-1,-1]=np.linalg.det(u@v)
 return u@d@v

def analyze(path):
 rows=[json.loads(line) for line in Path(path).read_text().splitlines()]
 results=[]
 for result in (r for r in rows if r['event']=='position_result'):
  start=next((r for r in rows if r['event']=='position_start' and r['id']==result['id']),None)
  if not start:continue
  ts,te=timestamp(start),timestamp(result)
  frames=[r for r in rows if r['event']=='vision_track' and r.get('valid')]
  first=mean_rotation([r for r in frames if ts-.6<=r['capture_epoch_ms']/1000<=ts])
  last=mean_rotation([r for r in frames if te-.6<=r['capture_epoch_ms']/1000<=te])
  camera=None
  if first is not None and last is not None:camera=cv2.Rodrigues(last@first.T)[0].flatten()*180/np.pi
  out={k:result.get(k) for k in ['id','status','start_angle','target','speed','easing','final_angle','final_error','settle_spread','duration','encoder_displacement']}
  out['log']=str(path)
  out['requested_delta']=angle_delta(result['target'],start['start_angle'])
  out['camera_rotation_vector']=camera.tolist() if camera is not None else None
  out['camera_rotation_deg']=float(np.linalg.norm(camera)) if camera is not None else None
  out['valid_camera_frames']=sum(ts<=r['capture_epoch_ms']/1000<=te for r in frames)
  results.append(out)
 return results
if __name__=='__main__':
 results=[r for p in sys.argv[1:] for r in analyze(p)]
 Path('runs/positioning-analysis.json').write_text(json.dumps(results,indent=2))
 for r in results:print(json.dumps(r))
