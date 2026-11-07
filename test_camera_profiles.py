import tempfile
import unittest
from pathlib import Path
import numpy as np
from vision import Vision

class Profiles(unittest.TestCase):
 def test_switch_resolution_camera_and_restart_preserves_work(self):
  with tempfile.TemporaryDirectory() as d:
   v=Vision(Path(d))
   v.select_profile({'camera':'A','size':[1280,720]})
   v.samples=[np.zeros((54,2),np.float32)]
   v.calibration={'camera':'A','size':[1280,720],'rms':0.2}
   v.save_samples()
   v.select_profile({'camera':'A','size':[1920,1080]})
   self.assertIsNone(v.calibration);self.assertEqual(len(v.samples),0)
   v.samples=[np.ones((54,2),np.float32)];v.save_samples()
   v.select_profile({'camera':'B','size':[1280,720]})
   self.assertIsNone(v.calibration);self.assertEqual(len(v.samples),0)
   v=Vision(Path(d))
   v.select_profile({'camera':'A','size':[1280,720]})
   self.assertEqual(v.calibration['rms'],0.2);self.assertEqual(len(v.samples),1)
   v.request('reset',{})
   v.select_profile({'camera':'A','size':[1920,1080]})
   self.assertEqual(float(v.samples[0][0,0]),1)
   v.select_profile({'camera':'A','size':[1280,720]})
   self.assertEqual(len(v.samples),0);self.assertIsNotNone(v.calibration)

class ReuseProfiles(unittest.TestCase):
 def test_copy_requires_confirmation_and_matching_resolution(self):
  with tempfile.TemporaryDirectory() as folder:
   v=Vision(Path(folder));v.calibration={'camera':'browser','size':[1280,720],'rms':.2};v.persist_profile()
   key=v.profile_key('browser',[1280,720]);v.select_profile({'camera':'native:cam','size':[1920,1080]})
   data={'profile':key,'same_physical_camera':True,'_native_image':np.zeros((1080,1920),np.uint8),'camera':'native:cam'}
   with self.assertRaisesRegex(ValueError,'different resolution'):v.request('reuse_profile',data)
   self.assertIsNone(v.calibration)
   v.select_profile({'camera':'native:cam','size':[1280,720]});data['_native_image']=np.zeros((720,1280),np.uint8)
   v.request('reuse_profile',data)
   self.assertEqual(v.calibration['camera'],'native:cam');self.assertEqual(v.profiles[key]['calibration']['camera'],'browser')
   self.assertEqual(len(v.info()['profiles']),2)

if __name__=='__main__':unittest.main()
