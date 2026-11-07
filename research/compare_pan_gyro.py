"""Compare encoder and optical motion against drifting gyro pan telemetry.
Linear drift is estimated jointly, not assumed absent; this is a cross-check,
not a calibrated inertial reference.
"""
import sys,json
from pathlib import Path
from datetime import datetime
import numpy as np
rows=[json.loads(l) for l in open(sys.argv[1])]
def ts(r):return datetime.fromisoformat(r['time']).timestamp()
out=[]
for end in rows:
 if end['event']!='position_result' or end.get('final_angle') is None or end.get('timeline_points'):continue
 start=next(x for x in rows if x['event']=='position_start' and x['id']==end['id'])
 samples=[r for r in rows if r['event']=='decoded_frame' and r.get('opcode')=='84' and ts(start)-.1<=ts(r)<=ts(end)]
 if len(samples)<10:continue
 t=np.array([ts(s)-ts(start) for s in samples]);e=np.unwrap(np.radians([s['encoder_deg']['pan'] for s in samples]))*180/np.pi;g=np.unwrap(np.radians([s['gyro_deg']['pan'] for s in samples]))*180/np.pi
 e-=e[0];g-=g[0];design=np.column_stack([e,t,np.ones(len(e))]);coef,*_=np.linalg.lstsq(design,g,rcond=None);resid=g-design@coef
 tail=t>=t[-1]-1.5
 tail_coef=np.polyfit(t[tail],g[tail],1)
 corrected=(g[-1]-g[0])-tail_coef[0]*(t[-1]-t[0])
 out.append(dict(tail_drift_deg_s=float(tail_coef[0]),tail_corrected_rotation=float(corrected),id=end['id'],start=end['start_angle'],end=end['final_angle'],gyro_per_encoder=coef[0],drift_deg_s=coef[1],residual_rms=float(np.sqrt(np.mean(resid**2))),samples=len(e)))
Path('runs/pan-gyro-comparison.json').write_text(json.dumps(out,indent=2))
for r in out:print(f"{r['start']:.2f} → {r['end']:.2f}: gyro/encoder {r['gyro_per_encoder']:.3f}, drift {r['drift_deg_s']:.3f}°/s, fit rms {r['residual_rms']:.3f}°, rest drift {r['tail_drift_deg_s']:.3f}, endpoint {r['tail_corrected_rotation']:.3f}")
