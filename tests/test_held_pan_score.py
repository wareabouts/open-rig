import runpy
import unittest
from pathlib import Path
score=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/score-held-pan.py'))['score']


class Held(unittest.TestCase):
    def setup_rows(self):
        rows=[]
        for t in range(0,5501,100):
            # Positive encoder motion across the wrap for a left pan.
            angle=1790+max(0,min(18,(t-1300)//100))*2
            ended=t>=2600
            b=dict(cloud_time=100000+t,uptime_ms=t,boot_id=42,head_samples=[[t,(angle+1800)%3600-1800]],owner_tag='one',battery_valid=False,armed=False,moving=False,left_pulses=0,right_pulses=0,head_ok=[int(t>=1300),max(0,min(10,(t-1200)//100)),int(ended),0,3 if ended else 2,1,10,2600],head_stop=[0,0,0])
            rows.append(dict(kind='report',at=b['cloud_time'],board=b))
        return rows
    def test_real_angles(self):
        result=score(self.setup_rows(),101000,102400,'left')
        self.assertTrue(result['passed']); self.assertEqual(result['onset_ms'],[400,500]);self.assertEqual(result['release_dispatched_ms'],200)
    def test_watchdog_and_wrong_direction(self):
        rows=self.setup_rows()
        for r in rows[14:]:r['board']['head_stop']=[1,9,1400]
        self.assertFalse(score(rows,101000,102400,'left')['passed'])
        self.assertFalse(score(rows,101000,102400,'right')['passed'])
