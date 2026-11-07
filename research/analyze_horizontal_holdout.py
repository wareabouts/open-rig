import json,sys
from pathlib import Path
import numpy as np,cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pan_position import angle_delta
from cube_tracking import CubeTarget
cal=json.loads(Path("runs/vision/calibration.json").read_text());K=np.array(cal["matrix"]);D=np.array(cal["distortion"])
cube=CubeTarget(json.loads(Path("output/cube-tags/p1s-cube/layout.json").read_text()))
records=json.loads(Path('runs/horizontal-pan-holdout.json').read_text())
windows=[w for r in records for w in (r['before'],r['after'])]
for w in windows:w['frames']=[]
for path in set(r['log'] for r in records):
 for line in open(path):
  if '"vision_track"' not in line:continue
  r=json.loads(line);t=r.get('capture_epoch_ms',0)
  for w in windows:
   if w['start_ms']<=t<=w['end_ms']:w['frames'].append(r)
def pose(w):
 f=[r for r in w['frames'] if r.get('valid') and r.get('rotation')]
 if len(f)<20:raise ValueError('Insufficient valid settled frames')
 u,_,v=np.linalg.svd(np.mean([r['rotation'] for r in f],axis=0));d=np.eye(3);d[-1,-1]=np.linalg.det(u@v)
 return u@d@v,dict(frames=len(f),total=len(w['frames']),faces=sorted(set(tuple(sorted(r['visible_ids'])) for r in f)),fit=float(np.mean([r['reprojection_px'] for r in f])))
from pan_mapping import PanMap
mapping=PanMap.load("horizontal")
training=json.loads(Path('runs/horizontal-pan-comparison.json').read_text())
axis=np.mean([np.array(v['rotation_vector'])*np.sign(v['encoder_delta'])/v['camera_delta'] for v in training],axis=0);axis/=np.linalg.norm(axis)
anchor,_=pose(records[0]['before'])
anchor_physical=mapping.physical(float(np.mean([x['encoder_deg']['pan'] for x in records[0]['before']['readings']])))
summary=[]
for r in records:
 a,qa=pose(r['before']);b,qb=pose(r['after']);vec=cv2.Rodrigues(b@a.T)[0].ravel()*180/np.pi
 def delta(kind):
  x=[p[kind]['pan'] for p in r['before']['readings']];y=[p[kind]['pan'] for p in r['after']['readings']]
  return float(np.mean([angle_delta(t,x[0]) for t in y])-np.mean([angle_delta(t,x[0]) for t in x]))
 enc=delta('encoder_deg');gyro=delta('gyro_deg');angle=float(np.linalg.norm(vec))
 independent={}
 for mid in (1,5):
  means=[];counts=[]
  for w in (r['before'],r['after']):
   rotations=[]
   for f in w['frames'][::3]:
    det=next((x for x in f.get('detections',[]) if x['id']==mid),None)
    if det is None:continue
    solved=cube.solve([np.array(det['corners'],dtype=np.float64)],np.array([[mid]]),K,D)
    if solved['valid']:rotations.append(solved['rotation'])
   counts.append(len(rotations))
   if rotations:
    u,_,v=np.linalg.svd(np.mean(rotations,axis=0));means.append(u@v)
  if len(means)==2 and min(counts)>=5:
   independent[str(mid)]=dict(angle=float(np.linalg.norm(cv2.Rodrigues(means[1]@means[0].T)[0])*180/np.pi),counts=counts)
 expected=r['physical_target']-mapping.physical(float(np.mean([x['encoder_deg']['pan'] for x in r['before']['readings']])))
 signed_camera=float(vec@axis)
 anchor_vector=cv2.Rodrigues(b@anchor.T)[0].ravel()*180/np.pi
 camera_final=anchor_physical+float(anchor_vector@axis)
 summary.append(dict(physical_target=r['physical_target'],camera_final=camera_final,anchored_error=camera_final-r['physical_target'],move_error=signed_camera-expected,mapped_encoder_error=r['result']['physical_error'],start_encoder=float(np.mean([x['encoder_deg']['pan'] for x in r['before']['readings']])),end_encoder=float(np.mean([x['encoder_deg']['pan'] for x in r['after']['readings']])),independent_faces=independent,target=r['target'],encoder_delta=enc,attitude_delta=gyro,camera_delta=angle,camera_encoder_ratio=angle/abs(enc),rotation_vector=vec.tolist(),before=qa,after=qb))
Path('runs/horizontal-pan-validation.json').write_text(json.dumps(summary,indent=2))
for r in summary:print(json.dumps({k:v for k,v in r.items() if k not in ('before','after','rotation_vector')}))
