import runpy
import unittest
from pathlib import Path

evaluate = runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/score-head-bench.py'))['evaluate']


class HeadBenchTests(unittest.TestCase):
    def trace(self, final_angle=-179):
        owner = {'owner_tag':'one', 'boot_tag':'boot'}
        b = dict(**owner, cloud_owner=True, battery_valid=False, armed=False, left_pulses=0, right_pulses=0, stop_count=2,
                 gimbal='connected', gimbal_status_fresh=True, gimbal_angle_age_ms=10, gimbal_encoder_deg=[179],
                 pan_test=[0,0,0,0,0], uptime_ms=950, gimbal_moving=False, gimbal_stopping=False)
        return [dict(kind='report', ts=1, board=b), dict(**owner, kind='input', ts=1.05, tick=1000, verb='PAN_LEFT', initial=False),
                dict(kind='report', ts=2.05, board={**b,'pan_test':[1,1,1,1,1200],'gimbal_encoder_deg':[final_angle],'uptime_ms':1980})]

    def test_encoder_wrap_is_valid_but_reverse_is_not(self):
        result=list(evaluate(self.trace()))[0]
        self.assertTrue(result['verified'])
        self.assertEqual(result['encoder_delta_deg'],2)
        self.assertFalse(list(evaluate(self.trace(177)))[0]['verified'])

    def test_gap_or_different_owner_cannot_prove_motion(self):
        data=self.trace()
        data.insert(2,dict(kind='stream_gap',ts=1.4))
        self.assertFalse(list(evaluate(data))[0]['verified'])
        data=self.trace()
        data[-1]['board']['owner_tag']='different'
        self.assertFalse(list(evaluate(data))[0]['verified'])

    def test_ignore_initial_input_snapshot_and_require_poststop_angle(self):
        data=self.trace()
        data[1]['initial']=True
        self.assertEqual(list(evaluate(data)),[])
        data=self.trace()
        data[-1]['board']['gimbal_angle_age_ms']=400
        self.assertFalse(list(evaluate(data))[0]['verified'])
