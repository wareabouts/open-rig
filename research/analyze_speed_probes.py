"""Compare telemetry fits with independently timed camera rotation fits."""
import sys,json,csv,math
from pathlib import Path
from datetime import datetime
import numpy as np
import cv2

def epoch(row):return datetime.fromisoformat(row['time']).timestamp()
rows=[json.loads(l) for path in sys.argv[1:] for l in Path(path).read_text().splitlines()]
out=[]
for result in rows:
 if result['event']!='speed_probe_result':continue
 for leg in result['legs']:
  stop=next(x for x in rows if x['event']=='speed_probe_stop' and x['id']==result['id'] and x['speed']==leg['speed'])
  begin=epoch(stop)-stop['elapsed'];end=epoch(stop)
  frames=[x for x in rows if x['event']=='vision_track' and x.get('valid') and begin+.25<=x.get('capture_epoch_ms',0)/1000<=end-.1]
  optical=None;fit_seconds=0
  if len(frames)>=4:
   first=np.array(frames[0]['rotation']);vectors=np.array([cv2.Rodrigues(first.T@np.array(x['rotation']))[0].ravel()*180/math.pi for x in frames])
   axis=vectors[-1];norm=np.linalg.norm(axis)
   t=np.array([x['capture_epoch_ms']/1000 for x in frames]);t-=t[0];fit_seconds=float(t[-1])
   if norm>.2:optical=float(np.polyfit(t,vectors@(axis/norm),1)[0])
  out.append(dict(axis=result['axis'],raw=leg['speed'],telemetry_deg_s=leg['rate_deg_s'],camera_deg_s=optical,
    fit_seconds=leg['fit_seconds'],camera_fit_seconds=fit_seconds,post_stop_deg=leg['post_stop_travel_deg'],error=result['error'],id=result['id']))
Path('runs/speed-map.json').write_text(json.dumps(out,indent=2))
if out:
 with open('runs/speed-map.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
for r in out:print(r['axis'],r['raw'],round(r['telemetry_deg_s'],2) if r['telemetry_deg_s'] is not None else None,round(r['camera_deg_s'],2) if r['camera_deg_s'] is not None else None,'stop',round(r['post_stop_deg'],2),'error',r['error'])
