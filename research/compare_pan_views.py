"""Replay paired camera/encoder endpoints; --assert-agreement exposes mismatch."""
import sys,json,math
from pathlib import Path
from datetime import datetime
import numpy as np,cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from research.analyze_positioning import mean_rotation,timestamp
rows=[json.loads(l) for l in Path(sys.argv[1]).read_text().splitlines()]
frames=[r for r in rows if r['event']=='vision_track' and r.get('valid')]
ends=[r for r in rows if r['event']=='position_result' and r.get('final_angle') is not None and not r.get('timeline_points')]
cal=json.load(open('runs/vision/calibration.json'));K=np.array(cal['matrix']);D=np.array(cal['distortion'])
marker=np.array([[-25,-25,0],[25,-25,0],[25,25,0],[-25,25,0]],np.float64)
out=[]
for end in ends:
 start=next(r for r in rows if r['event']=='position_start' and r['id']==end['id'])
 groups=[[f for f in frames if t-1<=f['capture_epoch_ms']/1000<=t] for t in [timestamp(start),timestamp(end)]]
 if min(map(len,groups))<3:continue
 rotations=[mean_rotation(g) for g in groups]
 vector=cv2.Rodrigues(rotations[1]@rotations[0].T)[0].ravel()*180/math.pi
 angle=float(np.linalg.norm(vector));encoder=abs(end['encoder_displacement'])
 rates=[]
 for flag in [cv2.SOLVEPNP_IPPE,cv2.SOLVEPNP_ITERATIVE]:
  rr=[]
  for group in groups:
   matrices=[]
   for frame in group:
    ok,r,t=cv2.solvePnP(marker,np.array(frame['corners']),K,D,flags=flag)
    if ok:matrices.append(dict(valid=True,rotation=cv2.Rodrigues(r)[0].tolist()))
   rr.append(mean_rotation(matrices))
  rates.append(float(np.linalg.norm(cv2.Rodrigues(rr[1]@rr[0].T)[0])*180/math.pi))
 states=[]
 for t in [timestamp(start),timestamp(end)]:
  ss=[r for r in rows if r['event']=='decoded_frame' and r.get('opcode')=='84' and t-1<=timestamp(r)<=t]
  states.append(ss[-1] if ss else {})
 out.append(dict(id=end['id'],time=start['time'],start=end['start_angle'],end=end['final_angle'],encoder=end['encoder_displacement'],camera=angle,ratio=angle/encoder if encoder else None,difference=angle-encoder,vector=vector.tolist(),pnp_ippe=rates[0],pnp_iterative=rates[1],frames=list(map(len,groups)),state_before=states[0],state_after=states[1]))
Path('runs/pan-view-comparison.json').write_text(json.dumps(out,indent=2))
for r in out:print(f"{r['start']:7.2f} → {r['end']:7.2f}: encoder {r['encoder']:+.3f}°, camera {r['camera']:.3f}°, ratio {r['ratio']:.3f}, ITERATIVE {r['pnp_iterative']:.3f}°")
if '--assert-agreement' in sys.argv:
 bad=[r for r in out if abs(r['difference'])>.5]
 assert not bad,f'{len(bad)} moves disagree by more than0.5°'
