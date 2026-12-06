"""Offline calibration/pose differential test; never sends motor commands."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from research.analyze_positioning import timestamp,mean_rotation
cv2.setNumThreads(1)
saved=json.load(open('runs/vision/calibration-samples.json'))
points=[np.float32(c).reshape(-1,2) for c in saved['corners']]
obj=np.zeros((54,3),np.float32);obj[:,:2]=np.mgrid[0:9,0:6].T.reshape(-1,2)*20
cal=json.load(open('runs/vision/calibration.json'))
k=np.array(cal['matrix']);d=np.array(cal['distortion'])
rows=[json.loads(l) for l in open('runs/20261026T213955.623389Z-status.jsonl')]
start=next(r for r in rows if r['event']=='position_start' and r['id']=='ZjVr_zXMk0U2GdtyVu3mVZPL_KKOQccW')
end=next(r for r in rows if r['event']=='position_result' and r['id']==start['id'])
a,b=timestamp(start),timestamp(end)
frames=[[r for r in rows if r['event']=='vision_track' and r.get('valid') and t-.6<=r['capture_epoch_ms']/1000<=t] for t in (a,b)]
marker=np.array([[-25,-25,0],[25,-25,0],[25,25,0],[-25,25,0]],np.float64)
def measure(k,d,solver):
 rots=[]
 for group in frames:
  rr=[]
  for f in group:
   ok,r,t=cv2.solvePnP(marker,np.array(f['corners']),k,d,flags=solver)
   if ok:rr.append({'valid':True,'rotation':cv2.Rodrigues(r)[0].tolist()})
  rots.append(mean_rotation(rr))
 return float(np.linalg.norm(cv2.Rodrigues(rots[1]@rots[0].T)[0])*180/np.pi)
results=[]
for name,kk,dd,rms in [('saved',k,d,cal['rms'])]:
 for solver in [cv2.SOLVEPNP_IPPE,cv2.SOLVEPNP_ITERATIVE]:results.append(dict(fit=name,solver=solver,rms=rms,fx=kk[0,0],angle=measure(kk,dd,solver)))
for name,flags in [('no_k3',cv2.CALIB_FIX_K3),('radial1',cv2.CALIB_FIX_K2|cv2.CALIB_FIX_K3|cv2.CALIB_ZERO_TANGENT_DIST),('zero_distortion',cv2.CALIB_FIX_K1|cv2.CALIB_FIX_K2|cv2.CALIB_FIX_K3|cv2.CALIB_ZERO_TANGENT_DIST)]:
 rms,kk,dd,*_=cv2.calibrateCamera([obj]*len(points),points,tuple(saved['size']),None,None,flags=flags)
 results.append(dict(fit=name,solver='IPPE',rms=rms,fx=kk[0,0],fy=kk[1,1],angle=measure(kk,dd,cv2.SOLVEPNP_IPPE)))
for factor in [.8,.9,1.1,1.2]:
 kk=k.copy();kk[0,0]*=factor;kk[1,1]*=factor
 results.append(dict(fit=f'focal_{factor}',angle=measure(kk,d,cv2.SOLVEPNP_IPPE)))
for label,idx in [('first_half',range(11)),('second_half',range(10,21))]:
 pp=[points[i] for i in idx];rms,kk,dd,*_=cv2.calibrateCamera([obj]*len(pp),pp,tuple(saved['size']),None,None)
 results.append(dict(fit=label,rms=rms,fx=kk[0,0],angle=measure(kk,dd,cv2.SOLVEPNP_IPPE)))
Path('runs/angle-calibration-differential.json').write_text(json.dumps(results,indent=2))
for r in results:print(json.dumps(r))
print('Saved-pose mismatch:',measure(k,d,cv2.SOLVEPNP_IPPE)-abs(end['encoder_displacement']))
