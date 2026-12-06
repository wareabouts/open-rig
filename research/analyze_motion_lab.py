"""Summarize tracked holds from journals without sending any commands."""
import json,sys
from pathlib import Path
from datetime import datetime
import numpy as np

def seconds(row):return datetime.fromisoformat(row['time']).timestamp()
def summarize(path):
 rows=[json.loads(x) for x in Path(path).read_text().splitlines()]
 starts=[(i,r) for i,r in enumerate(rows) if r['event']=='ui' and r.get('message','').startswith('Live pan/tilt hold started')]
 trials=[]
 for n,(i,start) in enumerate(starts):
  end=starts[n+1][0] if n+1<len(starts) else len(rows)
  segment=rows[i:end]
  stop=next((r for r in segment if r.get('message')=='Stop requested.'),None)
  if not stop:continue
  t=seconds(start);duration=seconds(stop)-t
  camera=[r for r in rows if r['event']=='vision_track' and r.get('valid') and t-1<=r['capture_epoch_ms']/1000<t+duration+2]
  c=np.array([[r['capture_epoch_ms']/1000-t,r['relative_rotation_deg'][1]] for r in camera])
  if len(c):
   baseline=c[c[:,0]<0,1];c[:,1]-=np.median(baseline) if len(baseline) else c[0,1]
  e=np.array([[seconds(r)-t,r['encoder_deg']['pan']] for r in segment if r['event']=='decoded_frame' and 'encoder_deg' in r and seconds(r)<=t+duration])
  if len(e):e[:,1]=np.rad2deg(np.unwrap(np.deg2rad(e[:,1])));e[:,1]-=e[0,1]
  writes=[r for r in segment if r['event']=='write_attempt' and seconds(r)<=t+duration and bytes.fromhex(r['hex'])[5] in (0x67,0x68,0x6e)]
  controls=[int.from_bytes(bytes.fromhex(r['hex'])[6:8],'big',signed=True) for r in writes]
  def slope(data,a,b):
   d=data[(data[:,0]>=a)&(data[:,0]<b)] if len(data) else []
   return round(float(np.polyfit(d[:,0],d[:,1],1)[0]),3) if len(d)>2 else None
  mode=next((r['work_mode_raw'] for r in segment if r['event']=='decoded_frame' and 'work_mode_raw' in r),None)
  out=dict(log=str(path),trial=n+1,opcode=start.get('opcode','67'),profile=start.get('profile'),mode=mode,duration=round(duration,2),controls=sorted(set(controls)),encoder_early_deg_s=slope(e,.5,2.5),encoder_late_deg_s=slope(e,max(2.5,duration-2),duration),camera_early_deg_s=slope(c,.5,2.5),camera_late_deg_s=slope(c,max(2.5,duration-2),duration),camera=c.tolist(),encoder=e.tolist())
  trials.append(out)
 return trials
if __name__=='__main__':
 trials=[t for p in sys.argv[1:] for t in summarize(p)]
 Path('runs/motion-lab-analysis.json').write_text(json.dumps(trials,indent=2))
 for t in trials:print(json.dumps({k:v for k,v in t.items() if k not in ('camera','encoder')}))
