import unittest
from pan_mapping import PanMap
from pan_position import PositionRequest
class MappingTests(unittest.TestCase):
 def setUp(self):
  self.m=PanMap(dict(encoder_nodes=[164,167,170],physical_nodes=[-5,-2.7,0],configuration=dict(work_mode=0,orientation_packed_raw=0,tilt_encoder=89.2,roll_encoder=2.75,tolerance_deg=1.5)))
 def test_inverse_and_boundary(self):
  for x in [164,165.5,167,168.5,170]:self.assertAlmostEqual(self.m.encoder(self.m.physical(x)),x)
  for x in [163.99,170.01,float('nan')]:
   with self.assertRaises(ValueError):self.m.physical(x)
 def test_configuration_change_rejected(self):
  state=dict(work_mode_raw=0,orientation_packed_raw=0,encoder_deg=dict(pan=168,tilt=89.2,roll=2.75))
  self.m.validate(state)
  for field,value in [('work_mode_raw',2),('orientation_packed_raw',1)]:
   with self.assertRaises(ValueError):self.m.validate({**state,field:value})
  with self.assertRaises(ValueError):self.m.validate({**state,'encoder_deg':dict(pan=168,tilt=0,roll=2.75)})
 def test_corrected_requires_camera_and_single_target(self):
  data=dict(target=1,speed=40,easing='smooth',coordinate='corrected')
  self.assertEqual(PositionRequest.parse(data).coordinate,'corrected')
  with self.assertRaises(ValueError):PositionRequest.parse({**data,'require_camera':False})
  with self.assertRaises(ValueError):PositionRequest.parse({**data,'points':[]})
 def test_nonmonotone_map_rejected(self):
  with self.assertRaises(ValueError):PanMap(dict(encoder_nodes=[0,1,2],physical_nodes=[0,2,1]))

class ProfileTests(unittest.TestCase):
 def test_horizontal_and_vertical_profiles_stay_separate(self):
  import json,tempfile
  from pathlib import Path
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder)/'pan-map.json'
   for name,tilt in [('vertical',89.2),('horizontal',.5)]:
    root.with_name('pan-map-'+name+'.json').write_text(json.dumps(dict(encoder_nodes=[164,179],physical_nodes=[-5,10],configuration=dict(work_mode=0,orientation_packed_raw=0,tilt_encoder=tilt,roll_encoder=2.6,tolerance_deg=1.5))))
   with patch('pan_mapping.MAP_PATH',root):
    vertical=PanMap.load('vertical');horizontal=PanMap.load('horizontal')
    pose=dict(work_mode_raw=0,orientation_packed_raw=0,encoder_deg=dict(pan=170,tilt=.5,roll=2.6))
    horizontal.validate(pose)
    with self.assertRaises(ValueError):vertical.validate(pose)
    with self.assertRaises(ValueError):PanMap.load('../other')

class MapCleanupTests(unittest.IsolatedAsyncioTestCase):
 async def test_failed_corrected_run_clears_map_before_other_experiments(self):
  from unittest.mock import AsyncMock
  from controller_backend import Controller
  c=Controller();c.connected=True;c.zeros=AsyncMock();c.restore_test_mode=AsyncMock()
  p=c.positioner;p.mapping=object();p.result={};p.read=AsyncMock(side_effect=RuntimeError('feedback unavailable'))
  await p.run(PositionRequest(170,40,'smooth'))
  self.assertIsNone(p.mapping)
  c.zeros.assert_awaited_once()
if __name__=='__main__':unittest.main()
