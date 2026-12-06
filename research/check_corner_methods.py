import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from research.analyze_positioning import timestamp,mean_rotation
cv2.setNumThreads(1)
rows=[json.loads(l) for l in open('runs/20261026T213955.623389Z-status.jsonl')]
s=next(r for r in rows if r['event']=='position_start' and r['id']=='ZjVr_zXMk0U2GdtyVu3mVZPL_KKOQccW');e=next(r for r in rows if r['event']=='position_result' and r['id']==s['id']);a,b=timestamp(s),timestamp(e)
groups=[[r for r in rows if r['event']=='vision_track' and r.get('valid') and r.get('frame_path') and t-.6<=r['capture_epoch_ms']/1000<=t] for t in (a,b)]
c=json.load(open('runs/vision/calibration.json'));k=np.array(c['matrix']);d=np.array(c['distortion']);obj=np.array([[-25,-25,0],[25,-25,0],[25,25,0],[-25,25,0]],float)
for method in [cv2.aruco.CORNER_REFINE_NONE,cv2.aruco.CORNER_REFINE_SUBPIX,cv2.aruco.CORNER_REFINE_CONTOUR,cv2.aruco.CORNER_REFINE_APRILTAG]:
 p=cv2.aruco.DetectorParameters();p.cornerRefinementMethod=method;det=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),p);rots=[]
 for group in groups:
  rs=[]
  for f in group:
   im=cv2.imread(f['frame_path'],0);cs,ids,_=det.detectMarkers(im)
   if ids is None or 0 not in ids.flatten():continue
   pts=cs[list(ids.flatten()).index(0)].reshape(4,2);ok,rv,t=cv2.solvePnP(obj,pts,k,d,flags=cv2.SOLVEPNP_IPPE)
   if ok:rs.append({'valid':True,'rotation':cv2.Rodrigues(rv)[0].tolist()})
  rots.append(mean_rotation(rs))
 if all(r is not None for r in rots):print(method,float(np.linalg.norm(cv2.Rodrigues(rots[1]@rots[0].T)[0])*180/np.pi))
