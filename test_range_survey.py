import unittest
from range_survey import Travel, encoders

class SurveyTests(unittest.TestCase):
    def test_unwrap_and_plateau(self):
        t=Travel(dict(pan=179,tilt=0,roll=0))
        self.assertIsNone(t.sample(0,dict(pan=-179,tilt=0,roll=0)))
        self.assertEqual(t.total['pan'],2)
        for i in range(1,12):r=t.sample(i/10,dict(pan=-179,tilt=0,roll=0))
        self.assertEqual(r,'Motion plateau detected')
    def test_motion_does_not_plateau(self):
        t=Travel(dict.fromkeys(('pan','tilt','roll'),0))
        for i in range(30):self.assertIsNone(t.sample(i/10,dict(pan=0,tilt=i/2,roll=0)))
    def test_jump_invalid_and_budget(self):
        t=Travel(dict(pan=0,tilt=0,roll=0))
        with self.assertRaises(RuntimeError):t.sample(0,dict(pan=6,tilt=0,roll=0))
        with self.assertRaises(RuntimeError):encoders(dict(encoder_deg=dict(pan=0,tilt=float('nan'),roll=0)))
        for i in range(1,61):r=t.sample(i/10,dict(pan=i,tilt=0,roll=0))
        self.assertEqual(r,'60° travel budget reached')


class SurveyFailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_failure_still_stops(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        from range_survey import run_survey
        c=SimpleNamespace(phase='positioning',connected=True,telemetry={},zeros=AsyncMock(),journal=Mock(),log=Mock())
        p=SimpleNamespace(c=c,now=lambda:1.,read=AsyncMock(side_effect=RuntimeError('feedback failed')),identity='test',result={})
        await run_survey(p,'pan',50,10)
        c.zeros.assert_awaited_once()
        self.assertFalse(p.result['active'])
        self.assertEqual(c.error,'feedback failed')
    async def test_failed_stop_requires_reconnection(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        from range_survey import run_survey
        c=SimpleNamespace(phase='positioning',connected=True,telemetry={},zeros=AsyncMock(side_effect=TimeoutError()),journal=Mock(),log=Mock())
        p=SimpleNamespace(c=c,now=lambda:1.,read=AsyncMock(side_effect=RuntimeError('feedback failed')),identity='test',result={})
        await run_survey(p,'roll',50,10)
        self.assertFalse(c.connected)
        self.assertEqual(c.phase,'disconnected')

class EncoderWrapTests(unittest.TestCase):
    def test_roll_zero_to_360_is_continuous(self):
        start=encoders({'encoder_deg':dict(pan=0,tilt=87,roll=.1)})
        t=Travel(start)
        t.sample(0,encoders({'encoder_deg':dict(pan=0,tilt=87,roll=359.8)}))
        self.assertAlmostEqual(t.total['roll'],-.3)
