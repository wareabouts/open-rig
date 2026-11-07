import json,sys
import numpy as np,cv2
rs=[json.loads(l) for l in open('runs/horizontal-wide-sweeps.jsonl')];axis=sys.argv[1]
ends=[r for r in rs if r['axis']==axis and r['result'].get('reason')=='Motion plateau detected' and r['result'].get('status')=='complete'][-2:]
if len(ends)!=2:raise ValueError('Need two completed endpoints')
fs=[[],[]]
for line in open(ends[0]['log']):
 if '"vision_track"' not in line:continue
 r=json.loads(line);t=r.get('capture_epoch_ms',0)/1000
 for i,e in enumerate(ends):
  next_start=min([x['start_epoch'] for x in rs if x['start_epoch']>e['end_epoch']]+[e['end_epoch']+3])
  if e['end_epoch']-1<t<min(next_start-.1,e['end_epoch']+3) and r.get('valid') and r.get('rotation'):fs[i].append(r)
means=[]
for f in fs:
 if len(f)<15:raise ValueError('Endpoint is not optically verified')
 u,_,v=np.linalg.svd(np.mean([r['rotation'] for r in f],axis=0));d=np.eye(3);d[-1,-1]=np.linalg.det(u@v);means.append(u@d@v)
result=dict(axis=axis,ids=[e['result']['id'] for e in ends],endpoint_encoder=[e['result']['encoder_end'] for e in ends],camera_shortest_rotation_deg=float(np.linalg.norm(cv2.Rodrigues(means[1]@means[0].T)[0])*180/np.pi),frames=[len(f) for f in fs],scatter_p95_deg=[float(np.percentile([np.linalg.norm(cv2.Rodrigues(np.array(r['rotation'])@m.T)[0])*180/np.pi for r in f],95)) for f,m in zip(fs,means)],faces=[sorted(set(tuple(r['visible_ids']) for r in f)) for f in fs])
open('runs/horizontal-'+axis+'-endpoints.json','w').write(json.dumps(result,indent=2));print(json.dumps(result))
