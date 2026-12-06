import asyncio
import unittest
from controller_backend import Controller
from gimbal_motion import velocity

class BackendTests(unittest.IsolatedAsyncioTestCase):
    def make_controller(self):
        c = Controller()
        c.connected = True
        c.phase = 'ready'
        c.sent = []
        async def write(data):
            c.sent.append(data)
        c.write = write
        return c

    async def test_automatic_deadline(self):
        c = self.make_controller()
        await c.move(dict(axis='pan', speed=50, duration=.1))
        await asyncio.wait_for(c.motion, 1)
        self.assertIn(velocity(50), c.sent)
        self.assertEqual(c.sent[-5:], [velocity(0)]*5)
        self.assertEqual(c.phase, 'ready')

    async def test_stop_interrupts_and_rejects_overlap(self):
        c = self.make_controller()
        await c.move(dict(axis='pan',speed=-50,duration=.5))
        with self.assertRaises(ValueError):
            await c.move(dict(axis='pan',speed=50,duration=.5))
        await asyncio.sleep(.02)
        await c.stop()
        self.assertEqual(c.sent[-5:],[velocity(0)]*5)
        self.assertEqual(c.sent.count(velocity(-50)),1)

    async def test_failed_movement_still_stops(self):
        c = self.make_controller()
        async def write(data):
            c.sent.append(data)
            if data == velocity(50): raise OSError('test failure')
        c.write = write
        await c.move(dict(axis='pan',speed=50,duration=.5))
        await c.motion
        self.assertEqual(c.sent[-5:],[velocity(0)]*5)
        self.assertFalse(c.connected)
        self.assertIn('test failure', c.error)

    def test_unvalidated_axes_and_limits_rejected(self):
        for command in [dict(axis='tilt',speed=20,duration=.5),dict(axis='pan',speed=51,duration=.5),dict(axis='pan',speed=20,duration=1),dict(axis='pan',speed=True,duration=.5),dict(axis='pan',speed=20,duration=float('nan'))]:
            with self.assertRaises(ValueError): Controller.validate(command)


class LiveControlTests(unittest.IsolatedAsyncioTestCase):
    make_controller = BackendTests.make_controller
    async def test_heartbeat_expiry_stops_and_cannot_resume(self):
        c = self.make_controller()
        c.HEARTBEAT_TIMEOUT = .08
        await c.start_live()
        identity = c.live_id
        await c.update_live(dict(id=identity, sequence=0, value=50))
        await asyncio.wait_for(c.motion, 1)
        self.assertIn(velocity(50), c.sent)
        self.assertEqual(c.sent[-5:], [velocity(0)]*5)
        self.assertIsNone(c.live_id)
        with self.assertRaises(ValueError):
            await c.update_live(dict(id=identity, sequence=1, value=50))

    async def test_release_invalidates_updates(self):
        c = self.make_controller()
        await c.start_live()
        identity = c.live_id
        await c.update_live(dict(id=identity, sequence=0, value=-50))
        await asyncio.sleep(.02)
        await c.stop()
        end = len(c.sent)
        with self.assertRaises(ValueError):
            await c.update_live(dict(id=identity, sequence=1, value=50))
        self.assertEqual(len(c.sent), end)
        self.assertEqual(c.sent[-5:], [velocity(0)]*5)

    async def test_live_change_direction_and_center(self):
        c = self.make_controller()
        await c.start_live()
        identity = c.live_id
        for sequence, value in enumerate([50, -25, 0]):
            await c.update_live(dict(id=identity, sequence=sequence, value=value))
            await asyncio.sleep(.07)
        await c.stop()
        self.assertIn(velocity(50),c.sent)
        self.assertIn(velocity(-25),c.sent)
        self.assertEqual(c.sent[-5:], [velocity(0)]*5)

    async def test_hold_limit_despite_heartbeats(self):
        c = self.make_controller()
        c.HOLD_LIMIT = .15
        await c.start_live()
        identity = c.live_id
        for sequence in range(3):
            await c.update_live(dict(id=identity, sequence=sequence, value=20))
            await asyncio.sleep(.04)
        await asyncio.wait_for(c.motion, 1)
        self.assertIsNone(c.live_id)
        self.assertTrue(any('hold limit' in e['message'] for e in c.events))

    async def test_no_motion_before_first_update_and_reject_bad_values(self):
        c = self.make_controller()
        await c.start_live()
        identity = c.live_id
        for value in [51, -51, True, 1.5]:
            with self.assertRaises(ValueError):
                await c.update_live(dict(id=identity, sequence=0, value=value))
        await c.stop()
        self.assertTrue(all(p == velocity(0) for p in c.sent))

    async def test_tilt_and_diagonal_stop_all_axes(self):
        c = self.make_controller()
        await c.start_live()
        identity = c.live_id
        with self.assertRaises(ValueError):
            await c.update_live(dict(id=identity, sequence=0, value=0, tilt=51))
        await c.update_live(dict(id=identity, sequence=0, value=20, tilt=-30))
        await asyncio.sleep(.07)
        await c.stop()
        packet = next(p for p in c.sent if p[6:10] == bytes.fromhex('0014ffe2'))
        self.assertEqual(packet[10:12], bytes(2))
        self.assertEqual(sum(packet[2:-2]) & 255, packet[-2])
        self.assertEqual(c.sent[-5:], [velocity(0)]*5)

if __name__ == '__main__': unittest.main()

class CadenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_deadline_accounts_for_write_latency(self):
        intervals = {}
        for profile in ('legacy','deadline_ack','deadline_no_ack'):
            c = BackendTests.make_controller(self)
            stamps=[]; responses=[]
            async def write(data,response=True):
                if data == velocity(20):
                    stamps.append(asyncio.get_running_loop().time());responses.append(response)
                await asyncio.sleep(.02)
            c.write=write
            await c.run_motion(20,.28,profile=profile)
            intervals[profile]=sum(b-a for a,b in zip(stamps,stamps[1:]))/(len(stamps)-1)
            self.assertTrue(all(r == (profile!='deadline_no_ack') for r in responses))
        self.assertGreater(intervals['legacy'],.075)
        self.assertLess(intervals['deadline_ack'],.075)
        self.assertLess(intervals['deadline_no_ack'],.075)

    async def test_unknown_profile_cannot_start(self):
        c=BackendTests.make_controller(self)
        with self.assertRaises(ValueError): await c.start_live({'profile':'invalid'})
        self.assertIsNone(c.motion)

class ModeProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_mode_restore_on_release(self):
        c=BackendTests.make_controller(self)
        original=bytes.fromhex('00050003000101000403020100000201')
        alternate=bytearray(original);alternate[14]=0
        replies=iter([original,bytes(alternate),original])
        async def read_settings():return next(replies)
        c.read_settings=read_settings
        await c.start_live({'test_mode':'pan_follow'})
        await c.update_live(dict(id=c.live_id,sequence=0,value=20))
        await asyncio.sleep(.02)
        await c.stop()
        self.assertEqual(c.mode,2)
        self.assertIsNone(c.restore_mode)
        self.assertIn(bytes.fromhex('aa550a00007c0000000187ff'),c.sent)
        self.assertEqual(c.sent[-1],bytes.fromhex('aa550a00007c0000020189ff'))
    async def test_unexpected_mode_reply_restores_before_error(self):
        c=BackendTests.make_controller(self)
        original=bytes.fromhex('00050003000101000403020100000201')
        bad=bytearray(original);bad[0]=99
        replies=iter([original,bytes(bad),original])
        async def read_settings():return next(replies)
        c.read_settings=read_settings
        with self.assertRaises(RuntimeError):await c.start_live({'test_mode':'pan_follow'})
        self.assertIsNone(c.motion)
        self.assertEqual(c.mode,2)

class RestoreAfterStopFailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_restore_attempted_even_when_zero_writes_fail(self):
        c=BackendTests.make_controller(self)
        c.restore_attempted=False
        async def zeros(opcode=0x67):raise OSError('stop error')
        async def restore():c.restore_attempted=True
        c.zeros=zeros;c.restore_test_mode=restore
        await c.run_motion(20,.01)
        self.assertTrue(c.restore_attempted)
        self.assertEqual(c.phase,'error')
