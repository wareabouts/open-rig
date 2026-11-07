"""Extract settled end feedback and camera coverage per completed survey."""
import json,datetime
from pathlib import Path
rs=[json.loads(l) for l in open('runs/horizontal-wide-sweeps.jsonl')]
for r in rs:r['camera_total']=r['camera_valid']=0;r['last_state']=None
for p in set(r['log'] for r in rs):
 group=[r for r in rs if r['log']==p];i=0
 for l in open(p):
  f=json.loads(l);t=datetime.datetime.fromisoformat(f['time']).timestamp()
  while i<len(group) and t>group[i]['end_epoch']:i+=1
  if i>=len(group):break
  r=group[i]
  if t<r['start_epoch']:continue
  if f['event']=='vision_track':r['camera_total']+=1;r['camera_valid']+=bool(f.get('valid'))
  if f['event']=='decoded_frame' and f.get('opcode')=='84':r['last_state']=f
out=[]
for r in rs:
 out.append(dict(axis=r['axis'],speed=r['speed'],status=r['result'].get('status'),reason=r['result'].get('reason'),end_encoder=r['result'].get('encoder_end'),end_gyro=(r['last_state'] or {}).get('gyro_deg'),optical_coverage=round(r['camera_valid']/max(1,r['camera_total']),3)))
Path('runs/horizontal-wide-summary.json').write_text(json.dumps(out,indent=2))
for r in out:print(json.dumps(r))
