"""Pair survey feedback with nearest measured camera frame, retaining missing poses.
Timestamps are host receive vs capture clocks; this is characterization data,
not a precision synchronised calibration or a fitted control correction.
"""
import json,datetime,csv,bisect
from pathlib import Path
records=[json.loads(l) for l in open('runs/horizontal-wide-sweeps.jsonl')]
byid={r['result']['id']:r for r in records}; samples=[];frames=[]
for p in sorted(set(r['log'] for r in records)):
 for line in open(p):
  r=json.loads(line)
  if r['event']=='range_survey_sample' and r.get('id') in byid:
   r['epoch']=datetime.datetime.fromisoformat(r['time']).timestamp();samples.append(r)
  elif r['event']=='vision_track':
   t=r.get('capture_epoch_ms',0)/1000
   if t>=records[0]['start_epoch']:
    frames.append(dict(epoch=t,valid=r.get('valid',False),rotation=r.get('rotation'),translation=r.get('translation'),visible=r.get('visible_ids'),fit=r.get('reprojection_px')))
frames.sort(key=lambda f:f['epoch']);times=[f['epoch'] for f in frames]
fields=['run_id','epoch','axis','command','encoder_pan','encoder_tilt','encoder_roll','attitude_pan','attitude_tilt','attitude_roll','camera_valid','camera_dt_ms','faces','reprojection_px']+['R'+str(i)+str(j) for i in range(3) for j in range(3)]
with open('runs/horizontal-wide-mapping.csv','w') as file:
 writer=csv.DictWriter(file,fieldnames=fields);writer.writeheader()
 for s in samples:
  r=byid[s['id']];i=bisect.bisect_left(times,s['epoch']);choices=frames[max(0,i-1):min(len(frames),i+1)];f=min(choices,key=lambda f:abs(f['epoch']-s['epoch'])) if choices else {};dt=f.get('epoch',0)-s['epoch'];valid=bool(f.get('valid') and abs(dt)<.1)
  row=dict(run_id=s['id'],epoch=s['epoch'],axis=r['axis'],command=r['speed'],camera_valid=valid,camera_dt_ms=round(dt*1000,2),faces=json.dumps(f.get('visible',[])),reprojection_px=f.get('fit'))
  for a in ('pan','tilt','roll'):row['encoder_'+a]=s['encoder'][a];row['attitude_'+a]=s['gyro'][a]
  if valid:
   for i in range(3):
    for j in range(3):row['R'+str(i)+str(j)]=f['rotation'][i][j]
  writer.writerow(row)
print('Saved',len(samples),'samples with measured camera poses or explicit gaps.')
