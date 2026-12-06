"""Independent corner methods on identical saved endpoint images."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from research.analyze_positioning import timestamp,mean_rotation
cv2.setNumThreads(1)
rows=[json.loads(l) for l in open(sys.argv[1])]
c=json.load(open('runs/vision/calibration.json'));k=np.array(c['matrix']);d=np.array(c['distortion']);obj=np.array([[-25,-25,0],[25,-25,0],[25,25,0],[-25,25,0]],float)
out=[]
for end in rows:
 if end['event']!='position_result' or end.get('final_angle') is None or end.get('timeline_points'):continue
 start=next(x for x in rows if x['event']=='position_start' and x['id']==end['id'])
 groups=[[r for r in rows if r['event']=='vision_track' and r.get('valid') and r.get('frame_path') and t-1<=r['capture_epoch_ms']/1000<=t] for t in (timestamp(start),timestamp(end))]
 if min(map(len,groups))<3:continue
 result=dict(id=end['id'],start=end['start_angle'],end=end['final_angle'],encoder=end['encoder_displacement'])
 for name,method in [('none',0),('subpix',1),('contour',2),('apriltag',3)]:
  p=cv2.aruco.DetectorParameters();p.cornerRefinementMethod=method
  detector=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),p);rots=[]
  for group in groups:
   rs=[]
   for f in group:
    im=cv2.imread(f['frame_path'],0);corners,ids,_=detector.detectMarkers(im)
    if ids is None or 0 not in ids.flatten():continue
    pts=corners[list(ids.flatten()).index(0)].reshape(4,2);ok,rv,t=cv2.solvePnP(obj,pts,k,d,flags=cv2.SOLVEPNP_IPPE)
    if ok:rs.append({'valid':True,'rotation':cv2.Rodrigues(rv)[0].tolist()})
   rots.append(mean_rotation(rs))
  if all(r is not None for r in rots):result[name]=float(np.linalg.norm(cv2.Rodrigues(rots[1]@rots[0].T)[0])*180/np.pi)
 out.append(result)
Path('runs/pan-corner-comparison.json').write_text(json.dumps(out,indent=2))
for r in out:print(r)
