import unittest
from trajectory import PanTimeline,bezier
from pan_position import PositionRequest
class TimelineTests(unittest.TestCase):
 def test_wrap_and_endpoints(self):
  t=PanTimeline([dict(time=0,pan=179),dict(time=2,pan=-179),dict(time=4,pan=179)])
  self.assertAlmostEqual(t.at(1)[0],180,places=5);self.assertEqual(t.at(5),(179,0))
 def test_monotone_handles(self):
  for h in ([.33,0,.67,1],[.1,.1,.9,.9]):
   samples=[bezier(i/100,h)[0] for i in range(101)]
   self.assertEqual(samples,sorted(samples))
 def test_bad_keyframes(self):
  for points in [[],[dict(time=1,pan=0),dict(time=2,pan=1)],[dict(time=0,pan=0),dict(time=.1,pan=1)],[dict(time=0,pan=0),dict(time=2,pan=11)],[dict(time=0,pan=0),dict(time=2,pan=1,curve=[.9,1,.1,0])]]:
   with self.assertRaises(ValueError):PanTimeline(points)
 def test_request_uses_final_target(self):
  r=PositionRequest.parse(dict(speed=40,points=[dict(time=0,pan=1),dict(time=2,pan=2)]))
  self.assertEqual(r.target,2);self.assertEqual(r.timeline.duration,2)

 def test_long_timeline_and_limit(self):
  self.assertEqual(PanTimeline([dict(time=0,pan=0),dict(time=60,pan=2)]).duration,60)
  with self.assertRaises(ValueError):PanTimeline([dict(time=0,pan=0),dict(time=61,pan=2)])

 def test_length_holds_final_pose_after_last_key(self):
  t=PanTimeline([dict(time=0,pan=1),dict(time=2,pan=3)],12)
  self.assertEqual(t.duration,12);self.assertEqual(t.at(8),(3,0))
  with self.assertRaises(ValueError):PanTimeline([dict(time=0,pan=1),dict(time=2,pan=3)],1)
