import asyncio
import unittest
from gimbal_motion import velocity, pulse

class MotionTests(unittest.IsolatedAsyncioTestCase):
    def test_captured_vectors(self):
        self.assertEqual(velocity(500).hex(), 'aa550c00006701f40000000068ff')
        self.assertEqual(velocity(-290).hex(), 'aa550c000067fede000000004fff')
        self.assertEqual(velocity(0).hex(), 'aa550c00006700000000000073ff')

    async def test_write_failure_still_stops(self):
        sent = []
        async def write(data):
            sent.append(data)
            if data == velocity(20):
                raise OSError('link trouble')
        with self.assertRaises(OSError):
            await pulse(write, 20, 0.1)
        self.assertEqual(sent[-5:], [velocity(0)] * 5)

    async def test_cancel_still_stops(self):
        sent, moving = [], asyncio.Event()
        async def write(data):
            sent.append(data)
            if data == velocity(20):
                moving.set()
        task = asyncio.create_task(pulse(write, 20, 0.5))
        await moving.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(sent[-5:], [velocity(0)] * 5)

    async def test_limit_before_writes(self):
        async def write(data):
            self.fail('Unexpected BLE write')
        for speed, duration in [(51, 0.5), (500, 0.5), (20, 1), (20, float('nan'))]:
            with self.assertRaises(ValueError):
                await pulse(write, speed, duration)

if __name__ == '__main__':
    unittest.main()

class PositionProbeTests(unittest.TestCase):
    def test_position_probe_encoding_and_limits(self):
        from gimbal_motion import position_probe
        self.assertEqual(position_probe(1).hex(),'aa551200006c005b0186a000000186a0010028ff')
        self.assertEqual(position_probe(-1).hex(),'aa551200006cffa50186a000000186a0010071ff')
        for value in (0,2,50,True,1.0):
            with self.assertRaises(ValueError):position_probe(value)

class FirmwareVelocityBoundaryTests(unittest.TestCase):
    def test_rejects_values_that_can_wrap_direction(self):
        for axis in ('pan','tilt','roll'):
            for value in (-560,-511,511,560):
                args={'pan':0,'tilt':0,'roll':0};args[axis]=value
                with self.assertRaisesRegex(ValueError,'reverse direction'):velocity(**args)
        self.assertEqual(len(velocity(510,tilt=-510,roll=510)),14)
