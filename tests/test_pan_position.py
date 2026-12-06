import asyncio
import math
import unittest
from unittest.mock import AsyncMock
from pan_position import PanServo, PositionRequest, PanPositioner, angle_delta, wrap_angle, camera_angle
from controller_backend import Controller

class ServoTests(unittest.TestCase):
    def test_wrap_takes_short_path(self):
        self.assertAlmostEqual(angle_delta(-178,179),3)
        self.assertAlmostEqual(angle_delta(179,-178),-3)
        servo=PanServo(179,-178,40,'smooth')
        self.assertEqual(servo.target,182)
        self.assertEqual(wrap_angle(182),-178)
    def test_requests_reject_invalid_values_and_far_target(self):
        for data in [dict(target=float('nan'),speed=40,easing='smooth'),dict(target=0,speed=True,easing='smooth'),dict(target=0,speed=51,easing='smooth'),dict(target=0,speed=20,easing='unknown')]:
            with self.assertRaises(ValueError):PositionRequest.parse(data)
        with self.assertRaises(ValueError):PanServo(0,15,40,'smooth')
        with self.assertRaises(ValueError):PanServo(0,10,5,'smooth')
    def test_simulated_lag_and_wrap_both_directions(self):
        for distance in [-5,5]:
            for easing in ['linear','smooth']:
                angle=179.;rate=0.;dt=.08
                servo=PanServo(angle,wrap_angle(angle+distance),50,easing)
                for i in range(1,126):
                    r=servo.step(wrap_angle(angle),i*dt)
                    self.assertLessEqual(abs(r['value']),50)
                    rate+=.35*(-.05*r['value']-rate)
                    angle+=rate*dt
                self.assertLess(abs(angle_delta(wrap_angle(179+distance),angle)),.5)
    def test_jump_rejected(self):
        with self.assertRaises(RuntimeError):PanServo(0,3,40,'smooth').step(6,.1)
    def test_camera_relative_rotation(self):
        a={'rotation':[[1,0,0],[0,1,0],[0,0,1]]};t=math.radians(5)
        b={'rotation':[[math.cos(t),0,math.sin(t)],[0,1,0],[-math.sin(t),0,math.cos(t)]]}
        self.assertAlmostEqual(camera_angle(a,b),5)

class RunnerSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def make(self):
        c=Controller();c.connected=True;c.phase='ready';c.mode=2
        c.tracking_observation={'time':asyncio.get_running_loop().time(),'pose':{'valid':True}}
        c.sent=[]
        async def write(packet,response=True):c.sent.append(packet)
        c.write=write;c.zeros=AsyncMock();c.restore_test_mode=AsyncMock()
        return c
    async def test_stale_camera_rejected_before_task(self):
        c=await self.make();c.tracking_observation['time']-=1
        with self.assertRaises(RuntimeError):await c.positioner.start(dict(target=0,speed=40,easing='smooth'))
        self.assertIsNone(c.motion)
    async def test_encoder_timeout_stops_and_restores(self):
        c=await self.make()
        await c.positioner.start(dict(target=0,speed=40,easing='smooth'))
        await c.motion
        c.zeros.assert_awaited_once();c.restore_test_mode.assert_awaited_once()
        self.assertEqual(c.positioner.result['status'],'stopped')
        self.assertIn('timed out',c.positioner.result['message'])
        self.assertFalse(any(p[5]==0x67 and any(p[6:12]) for p in c.sent))
    async def test_failed_stop_never_returns_ready(self):
        c=await self.make();c.positioner.read=AsyncMock(side_effect=asyncio.TimeoutError())
        c.zeros=AsyncMock(side_effect=RuntimeError('stop delivery failed'))
        await c.positioner.start(dict(target=0,speed=40,easing='smooth'));await c.motion
        self.assertEqual(c.phase,'error');self.assertFalse(c.connected)
        self.assertIn('TimeoutError',c.positioner.result['message'])
    async def test_optional_camera_still_checks_heartbeat(self):
        c=await self.make();c.tracking_observation=None;p=c.positioner;p.require_camera=False;p.seen=p.now()
        p.guard();p.seen-=1
        with self.assertRaisesRegex(RuntimeError,'heartbeat'):p.guard()
    async def test_heartbeat_cannot_revive_expired_session(self):
        c=await self.make();p=c.positioner;p.identity='test';p.seen=p.now()-1
        with self.assertRaises(RuntimeError):await p.heartbeat({'id':'test','sequence':1})
    async def test_invalid_target_never_changes_mode(self):
        c=await self.make();c.positioner.read=AsyncMock(return_value=0)
        await c.positioner.start(dict(target=20,speed=40,easing='smooth'));await c.motion
        self.assertEqual(c.positioner.result['status'],'stopped')
        self.assertEqual(c.sent,[])

class CompletionRaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_last_heartbeat_after_completion_is_noop(self):
        c=Controller();p=c.positioner
        p.result={'id':'finished','active':False,'status':'reached'}
        await p.heartbeat({'id':'finished','sequence':99})
        self.assertIsNone(p.identity)
        self.assertEqual(p.seen,0)
        with self.assertRaises(ValueError):await p.heartbeat({'id':'other','sequence':0})

class GuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_user_stop_and_lost_pose_abort_guard(self):
        c=Controller();p=c.positioner;p.seen=p.now()
        c.tracking_observation={'time':p.now(),'pose':{'valid':True}}
        c.stop_event=asyncio.Event();p.guard()
        c.stop_event.set()
        with self.assertRaisesRegex(RuntimeError,'Stopped by user'):p.guard()
        c.stop_event.clear();c.tracking_observation['pose']['valid']=False
        with self.assertRaisesRegex(RuntimeError,'Camera tracking'):p.guard()
