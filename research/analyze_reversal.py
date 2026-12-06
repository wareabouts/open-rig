"""Reprocess recorded experiment images; never sends motor commands."""
import json,csv,base64,sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime
import cv2,numpy as np
from vision import Vision
LOG=Path(sys.argv[1] if len(sys.argv)>1 else 'runs/20261026T203404.561755Z-status.jsonl')
PREFIX=sys.argv[2] if len(sys.argv)>2 else 'reversal'
rows=[json.loads(x) for x in LOG.read_text().splitlines()]
starts=[r for r in rows if r['event']=='ui' and r.get('message','').startswith('Live control pan')]
v=Vision();params=cv2.aruco.DetectorParameters();params.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
v.detector=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),params)
summary=[];csvrows=[]
for index,start in enumerate(starts):
 t=datetime.fromisoformat(start['time']).timestamp()*1000
 frames=[r for r in rows if r['event']=='vision_track' and 'frame_path' in r and -1.5<=(r['capture_epoch_ms']-t)/1000<6]
 samples=[];v.reference=None
 for f in frames:
  p=Path(f['frame_path'])
  data=dict(image=base64.b64encode(p.read_bytes()).decode(),camera=f['camera'])
  pose=v.track(data)
  if pose['valid']:
   samples.append(((f['capture_epoch_ms']-t)/1000,pose['relative_rotation_deg'][1]))
   csvrows.append(dict(trial=index+1,value=start['value'],seconds=(f['capture_epoch_ms']-t)/1000,camera_y_degrees=pose['relative_rotation_deg'][1],reprojection_px=pose['reprojection_px'],image=str(p)))
 a=np.array(samples)
 def slope(lo,hi):
  b=a[(a[:,0]>=lo)&(a[:,0]<hi)]
  return round(float(np.polyfit(b[:,0],b[:,1],1)[0]),3) if len(b)>2 else None
 baseline=a[a[:,0]<0,1]
 bins=[]
 for lo in np.arange(0,6,.5):
  b=a[(a[:,0]>=lo)&(a[:,0]<lo+.5),1]
  bins.append([float(lo),round(float(np.median(b)),3) if len(b) else None])
 commands=[]
 for r in rows:
  if r['event']=='write_completed' and t <= datetime.fromisoformat(r['time']).timestamp()*1000 < t+4000:
   packet=bytes.fromhex(r['hex'])
   if packet[5]==0x67:commands.append(int.from_bytes(packet[6:8],'big',signed=True))
 result=dict(trial=index+1,value=start['value'],start=start['time'],valid_refined=len(samples),frames=len(frames),baseline_std_deg=round(float(np.std(baseline)),3),early_slope_deg_s=slope(.5,2.5),late_slope_deg_s=slope(2.5,4),command_values=sorted(set(commands)),halfsecond_medians=bins)
 summary.append(result)
 print(json.dumps(result))
Path(f'runs/{PREFIX}-analysis.json').write_text(json.dumps(summary,indent=2))
with open(f'runs/{PREFIX}-analysis.csv','w') as out:
 writer=csv.DictWriter(out,fieldnames=list(csvrows[0]));writer.writeheader();writer.writerows(csvrows)
