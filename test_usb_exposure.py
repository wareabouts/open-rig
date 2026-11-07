import unittest
from unittest.mock import patch
from usb_exposure import USBExposure
class USBTests(unittest.TestCase):
 def test_target_requires_usb_identity_and_unique_device(self):
  u=USBExposure()
  with self.assertRaises(ValueError):u.target('OBS Virtual Camera')
  with patch.object(u,'run',return_value='0 0x046d:0x0893 StreamCam\n1 0x046d:0x0893 StreamCam'):
   with self.assertRaises(ValueError):u.target('StreamCam (046d:0893)')
 def test_bad_range_never_writes(self):
  u=USBExposure();key='0x046d:0x0893';u.original[key]={}
  with patch.object(u,'target',return_value=key),patch.object(u,'read',return_value=dict(values={'auto-exposure-mode':8},minimum_ms=.3,maximum_ms=204.7,step_ms=.1)),patch.object(u,'run') as run:
   for value in [-1,0,500,8.35]:
    with self.assertRaises(ValueError):u.request('apply',{'mode':'manual','milliseconds':value})
   run.assert_not_called()
