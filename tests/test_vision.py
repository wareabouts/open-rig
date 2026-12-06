import base64
import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from vision import Vision

PRINT_TARGETS = Path(__file__).parent / 'fixtures' / 'print-targets'

class VisionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.v=Vision(Path(self.tmp.name))
  self.k=np.array([[900.,0,640],[0,900,360],[0,0,1.]])
 def data(self,image):
  return dict(image=base64.b64encode(cv2.imencode('.jpg',image)[1]).decode(),camera='synthetic',capture_epoch_ms=123)
 def configure(self):
  self.v.calibration=dict(camera='synthetic',size=[1280,720],matrix=self.k.tolist(),distortion=np.zeros((1,5)).tolist())
 def marker(self,angle):
  obj=np.array([[-25,25,0],[25,25,0],[25,-25,0],[-25,-25,0]],np.float32)
  # Face camera, then tilt about Y.
  r=cv2.Rodrigues(np.array([0.,angle,0.]))[0]@cv2.Rodrigues(np.array([np.pi,0.,0.]))[0]
  pts=cv2.projectPoints(obj,cv2.Rodrigues(r)[0],np.array([0.,0.,300.]),self.k,np.zeros(5))[0].reshape(4,2)
  source=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,300)
  h=cv2.getPerspectiveTransform(np.array([[0,0],[299,0],[299,299],[0,299]],np.float32),pts)
  return cv2.warpPerspective(source,h,(1280,720),borderValue=255)
 def test_relative_pose_tracks_known_rotation(self):
  self.configure()
  first=self.v.track(self.data(self.marker(.3)));second=self.v.track(self.data(self.marker(.5)))
  self.assertTrue(first['valid'],first);self.assertTrue(second['valid'],second)
  self.assertAlmostEqual(second['relative_rotation_deg'][1],np.degrees(.2),delta=2)
  self.assertAlmostEqual(second['translation_mm'][2],300,delta=5)
 def test_missing_and_mismatched_camera(self):
  self.configure()
  self.assertFalse(self.v.track(self.data(np.full((720,1280),255,np.uint8)))['valid'])
  d=self.data(self.marker(.3));d['camera']='other'
  with self.assertRaises(ValueError):self.v.track(d)
 def test_calibration_recovers_synthetic_intrinsics(self):
  obj=np.zeros((54,3),np.float32);obj[:,:2]=np.mgrid[0:9,0:6].T.reshape(-1,2)*20
  rng=np.random.default_rng(22)
  self.v.size=(1280,720);self.v.camera='synthetic'
  for _ in range(20):
   r=rng.uniform(-.4,.4,3);t=np.array([rng.uniform(-140,-30),rng.uniform(-100,10),rng.uniform(400,700)])
   pts=cv2.projectPoints(obj,r,t,self.k,np.zeros(5))[0]
   self.v.samples.append(pts.astype(np.float32).reshape(-1,2))
  result=self.v.calibrate()
  self.assertLess(result['calibration']['rms'],.01)
  np.testing.assert_allclose(result['calibration']['matrix'],self.k,atol=.1)
 def test_printed_marker_and_checkerboard_detect(self):
  marker=cv2.imread(str(PRINT_TARGETS / 'target-1.png'),0);board=cv2.imread(str(PRINT_TARGETS / 'target-2.png'),0)
  _,ids,_=self.v.detector.detectMarkers(marker)
  self.assertIn(0,ids.flatten())
  found,_=cv2.findChessboardCornersSB(board,(9,6))
  self.assertTrue(found)
 def test_real_board_duplicate_view_reports_recovery(self):
  board=cv2.imread(str(PRINT_TARGETS / 'target-2.png'),0)
  self.v.sample(self.data(board))
  with self.assertRaisesRegex(ValueError,'too similar'):
   self.v.sample(self.data(board))
 def test_same_camera_alias_requires_confirmation_and_resolution(self):
  self.configure();data=self.data(self.marker(.3));data['camera']='another-browser'
  with self.assertRaises(ValueError):self.v.request('adopt',data)
  data['same_physical_camera']=True
  self.v.request('adopt',data)
  self.assertTrue(self.v.track(data)['valid'])
 def test_insufficient_samples_preserves_calibration(self):
  self.configure();old=self.v.calibration
  with self.assertRaises(ValueError):self.v.calibrate()
  self.assertIs(self.v.calibration,old)

if __name__=='__main__':unittest.main()
