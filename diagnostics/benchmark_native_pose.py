"""Synthetic full-resolution pose benchmark; does not read or change live calibration."""
import sys,time,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from test_cube_tracking import CubeTrackingTests
from vision import Vision
fixture=CubeTrackingTests();fixture.setUp();fixture.k*=1.5;fixture.k[2,2]=1
frames=[]
for angle in np.linspace(.5,1.3,20):
 r=cv2.Rodrigues(np.array([.2,angle,.1]))[0];corners,ids=fixture.observations(r);image=np.full((1080,1920),255,np.uint8)
 for pts,mid in zip(corners,ids.flatten()):
  marker=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),int(mid),300)
  h=cv2.getPerspectiveTransform(np.array([[0,0],[299,0],[299,299],[0,299]],np.float32),pts.reshape(4,2).astype(np.float32))
  image=np.minimum(image,cv2.warpPerspective(marker,h,(1920,1080),borderValue=255))
 frames.append(image)
with tempfile.TemporaryDirectory() as directory:
 v=Vision(Path(directory));v.calibration=dict(camera='synthetic1080',size=[1920,1080],matrix=fixture.k.tolist(),distortion=fixture.d.tolist())
 v.request('target',{'target':'cube','layout':fixture.doc});durations=[];valid=0;faces=set()
 for i in range(200):
  start=time.perf_counter();out=v.track(dict(_native_image=frames[i%len(frames)],camera='synthetic1080',capture_epoch_ms=i*1000/60))
  durations.append((time.perf_counter()-start)*1000);valid+=int(out['valid']);faces.add(len(out['visible_ids']))
 print(json.dumps(dict(source='synthetic rendered cube, not live accuracy validation',frames=200,valid=valid,face_counts=sorted(faces),mean_ms=float(np.mean(durations)),p95_ms=float(np.percentile(durations,95)),pipeline_capacity_fps=1000/float(np.mean(durations)))))
 assert valid==200
