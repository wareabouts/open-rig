"""Read-only check that the marker's image geometry changed while stopped."""
import json,sys
from pathlib import Path
from datetime import datetime
import numpy as np,cv2
rows=[json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
def ts(row):return datetime.fromisoformat(row['time']).timestamp()
last_result=next(r for r in reversed(rows) if r['event']=='position_result' and 'final_angle' in r)
frames=[r for r in rows if r['event']=='vision_track' and r.get('valid')]
anchor=ts(last_result)
before=[r for r in frames if anchor<=ts(r)<=anchor+2]
latest=ts(frames[-1]);after=[r for r in frames if latest-2<=ts(r)]
def mean(group,key):return np.mean([r[key] for r in group],axis=0)
def rotation(group):
 u,_,v=np.linalg.svd(mean(group,'rotation'));return u@v
if min(len(before),len(after))<3:raise SystemExit('Need three valid frames in both windows.')
center_before=mean(before,'corners').mean(axis=0);center_after=mean(after,'corners').mean(axis=0)
result=dict(baseline_pan=last_result['final_angle'],baseline_time=last_result['time'],latest_time=frames[-1]['time'],center_before_px=center_before.tolist(),center_after_px=center_after.tolist(),center_shift_px=float(np.linalg.norm(center_after-center_before)),translation_change_mm=float(np.linalg.norm(mean(after,'translation_mm')-mean(before,'translation_mm'))),rotation_change_deg=float(np.linalg.norm(cv2.Rodrigues(rotation(after)@rotation(before).T)[0])*180/np.pi),frames=[len(before),len(after)])
Path('runs/camera-viewpoint-check.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
