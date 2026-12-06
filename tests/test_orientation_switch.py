import asyncio,unittest
from types import SimpleNamespace
from orientation_switch import run_switch,TOGGLE

class Journal:
 def add(self,*a,**k):pass
class Probe:
 def __init__(self,tilt=0,fail=False):
  self.writes=[];self.stopped=False;self.reads=0;self.identity='test';self.result={};self.fail=fail
  self.c=SimpleNamespace(telemetry={'84':{'encoder_deg':{'tilt':tilt,'roll':0,'pan':170},'gyro_deg':{'tilt':0,'roll':0}}},journal=Journal(),write=self.write,zeros=self.zeros,phase='ready',connected=True,log=lambda *a:None,tracking_observation={'time':0,'pose':{'valid':True}})
 def now(self):return 0
 async def read(self):self.reads+=1
 def guard(self):raise RuntimeError('Position heartbeat expired')
 async def write(self,packet):self.writes.append(packet)
 async def zeros(self):self.stopped=True
class Tests(unittest.IsolatedAsyncioTestCase):
 async def test_unexpected_posture_never_toggles(self):
  p=Probe(45);await run_switch(p);self.assertEqual(p.writes,[]);self.assertTrue(p.stopped);self.assertEqual(p.result['status'],'stopped')
 async def test_vertical_start_sends_once_and_preserves_heartbeat_stop(self):
  p=Probe(90);await run_switch(p);self.assertEqual(p.writes,[TOGGLE]);self.assertTrue(p.stopped);self.assertEqual(p.result['starting_orientation'],'vertical');self.assertEqual(p.result['status'],'stopped')
 async def test_heartbeat_failure_stops_without_repeating_toggle(self):
  p=Probe();await run_switch(p);self.assertEqual(p.writes,[TOGGLE]);self.assertTrue(p.stopped);self.assertEqual(p.result['status'],'stopped')
if __name__=='__main__':unittest.main()
