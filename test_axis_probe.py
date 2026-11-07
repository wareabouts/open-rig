import asyncio,unittest,struct
from unittest.mock import AsyncMock
from controller_backend import Controller
from axis_probe import start_probe
from gimbal_motion import velocity
class AxisProbeTests(unittest.IsolatedAsyncioTestCase):
 def test_roll_encoding(self):
  p=velocity(0,roll=-50)
  self.assertEqual(struct.unpack('>hhh',p[6:12]),(0,0,-50))
  self.assertEqual(p[-2],sum(p[2:-2])&255)
 async def test_invalid_probes_never_start(self):
  c=Controller()
  for data in [dict(axis='roll',speed=51,duration=.5),dict(axis='roll',speed=50,duration=1),dict(axis='pan',speed=101,duration=.5),dict(axis='pan',speed=20,duration=float('nan'))]:
   with self.assertRaises(ValueError):await start_probe(c.positioner,data)
   self.assertIsNone(c.motion)
 async def test_stale_camera_blocks_start(self):
  c=Controller();c.connected=True;c.phase='ready'
  with self.assertRaises(RuntimeError):await start_probe(c.positioner,dict(axis='roll',speed=20,duration=.5))
  self.assertIsNone(c.motion)
 async def test_roll_hold_requires_guarded_session(self):
  c=Controller();c.live_id='id';c.live_seen=asyncio.get_running_loop().time()
  with self.assertRaises(ValueError):await c.update_live(dict(id='id',sequence=0,value=0,roll=10))
