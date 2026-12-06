import unittest,copy
import numpy as np
from motion_estimate import MotionEstimate
from tests.test_cube_tracking import CubeTrackingTests
class MotionTests(unittest.TestCase):
 setUp=CubeTrackingTests.setUp
 def sample(self,i):
  return dict(valid=True,capture_epoch_ms=1000+i*33,rotation=np.eye(3).tolist(),translation_mm=[i,0,350],visible_ids=[1,2],reprojection_px=.4)
 def test_prediction_separate_and_quality_gated(self):
  e=MotionEstimate();c=dict(matrix=self.k,distortion=self.d)
  for i in range(3):
   r=self.sample(i);original=copy.deepcopy(r);e.update(r,c,self.target)
   for key,value in original.items():self.assertEqual(r[key],value)
  self.assertTrue(r['motion_estimate']['display_only'])
  self.assertEqual([f['horizon_ms'] for f in r['motion_estimate']['forecasts']],[33,66,100])
  e.update(dict(valid=False),c,self.target)
  r=self.sample(3);e.update(r,c,self.target);self.assertIsNone(r['motion_estimate'])
 def test_weak_and_abrupt_motion_never_predict(self):
  c=dict(matrix=self.k,distortion=self.d);e=MotionEstimate()
  for i in range(3):
   r=self.sample(i);r['reprojection_px']=1.5;e.update(r,c,self.target)
  self.assertIsNone(r['motion_estimate'])
  for i in range(3):
   r=self.sample(i)
   if i==2:r['translation_mm']=[100,0,350]
   e.update(r,c,self.target)
  self.assertIsNone(r['motion_estimate'])
