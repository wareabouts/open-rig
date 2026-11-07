import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
from speed_probe import duration_for,slope,run_speed,probe_parameters

class SpeedProbeTests(unittest.TestCase):
 def test_budgets(self):
  for speed in (50,75,100,150,200,280,400,480,510):
   self.assertLessEqual(duration_for(speed)*speed,350)
   self.assertLessEqual(duration_for(speed),2.5)
  for speed in (0,-50,True,511,560,1000):
   with self.assertRaises(ValueError):duration_for(speed)
 def test_rate_fit(self):
  self.assertAlmostEqual(slope([(0,2),(1,5),(2,8)]),3)
  self.assertIsNone(slope([(0,0),(1,1)]))
 def test_extended_windows_do_not_change_default_probe_or_accept_unmapped_levels(self):
  self.assertEqual(probe_parameters('pan',400), (duration_for(400),30,35,10))
  self.assertGreater(probe_parameters('pan',400,True)[0], duration_for(400))
  self.assertLessEqual(probe_parameters('roll',510,True)[1],45)
  for axis,speed,extended in [('pan',480,True),('pan',510,True),('roll',560,True),('tilt',50,'true')]:
   with self.assertRaises(ValueError):probe_parameters(axis,speed,extended)
class SpeedStopTests(unittest.IsolatedAsyncioTestCase):
 async def test_feedback_failure_stops_and_does_not_reverse(self):
  c=SimpleNamespace(phase='positioning',connected=True,zeros=AsyncMock(),write=AsyncMock(),journal=Mock(),log=Mock())
  p=SimpleNamespace(c=c,read=AsyncMock(side_effect=RuntimeError('feedback lost')),result={},identity='test')
  await run_speed(p,'pan',100,2)
  c.zeros.assert_awaited_once();c.write.assert_not_awaited()
  self.assertFalse(p.result['active']);self.assertEqual(c.error,'feedback lost')
 async def test_failed_stop_disables_connection(self):
  c=SimpleNamespace(phase='positioning',connected=True,zeros=AsyncMock(side_effect=RuntimeError('stop lost')),journal=Mock(),log=Mock())
  p=SimpleNamespace(c=c,read=AsyncMock(side_effect=RuntimeError('feedback lost')),result={},identity='test')
  await run_speed(p,'pan',100,2)
  self.assertFalse(c.connected);self.assertEqual(c.phase,'disconnected')
