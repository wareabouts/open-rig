import io
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from native_capture import NativeCapture, read_exact
from vision import Vision

class NativeTests(unittest.TestCase):
 def test_partial_pipe_and_eof(self):
  self.assertEqual(read_exact(io.BytesIO(b'abc'),3),b'abc')
  self.assertIsNone(read_exact(io.BytesIO(b'ab'),3))
 def test_direct_frame_matches_encoded_pose_path(self):
  import cv2,base64
  from tests.test_vision import VisionTests
  fixture=VisionTests();fixture.setUp()
  try:
   fixture.configure();image=fixture.marker(.2)
   a=fixture.v.track(dict(_native_image=image,camera='synthetic',capture_epoch_ms=100))
   fixture.v.reference=None;fixture.v.last_rotation=None
   b=fixture.v.track(dict(image=base64.b64encode(cv2.imencode('.png',image)[1]).decode(),camera='synthetic',capture_epoch_ms=100))
   self.assertTrue(a['valid']);self.assertEqual(a['valid'],b['valid'])
   np.testing.assert_allclose(a['relative_rotation_deg'],b['relative_rotation_deg'],atol=1e-6)
  finally:fixture.doCleanups()
 def test_start_rejects_unsupported_modes_before_process(self):
  with tempfile.TemporaryDirectory() as folder:
   service=NativeCapture(Vision(Path(folder)),threading.RLock(),lambda x:None)
   device={'id':'cam','modes':[{'width':1920,'height':1080,'max_fps':30}]}
   with patch('native_capture.cameras',return_value=[device]),patch('native_capture.CaptureSession') as session:
    with self.assertRaisesRegex(ValueError,'lower'):service.request('start',dict(device='cam',width=1920,height=1080,fps=60))
    session.assert_not_called()

class NativeSessionAccess(unittest.TestCase):
 def test_preview_and_status_are_bound_to_session(self):
  from types import SimpleNamespace
  from unittest.mock import Mock
  service=NativeCapture(None,None,None)
  service.session=SimpleNamespace(id='current',lock=threading.RLock(),previews={5:b'jpeg'},snapshot=Mock(return_value={'active':True}))
  self.assertIsNone(service.preview(5,None));self.assertIsNone(service.preview(5,'old'))
  self.assertEqual(service.preview(5,'current'),b'jpeg')
  self.assertFalse(service.snapshot(session='old')['active']);service.session.snapshot.assert_not_called()
  self.assertTrue(service.snapshot(session='current')['active'])
 def test_packet_pairs_exact_pose_and_image_and_skips_duplicates(self):
  import json,struct
  from types import SimpleNamespace
  service=NativeCapture(None,None,None)
  descriptor={'sequence':7,'pose':{'sequence':7,'valid':True},'capture_epoch_ms':123}
  service.session=SimpleNamespace(id='current',lock=threading.RLock(),previews={7:b'jpeg7'},preview_result=descriptor)
  self.assertIsNone(service.preview_packet(0,'old'))
  self.assertIsNone(service.preview_packet(7,'current'))
  packet=service.preview_packet(6,'current');length=struct.unpack('<I',packet[:4])[0]
  self.assertEqual(json.loads(packet[4:4+length]),descriptor)
  self.assertEqual(packet[4+length:],b'jpeg7')

if __name__=='__main__':unittest.main()
