import runpy
from pathlib import Path
import unittest
score=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/score-cloud-releases.py'))['score']

def event(v,t,args):
    return dict(kind='input',initial=False,verb=v,tick=t,args=args,boot_tag='a',owner_tag='b')
def board(t,active,**fields):
    b=dict(boot_tag='a',owner_tag='b',uptime_ms=t,moving=active,releasing=False,
           left_rate=int(active)*20,right_rate=0,stop_count=1,gimbal='connected',
           gimbal_status_fresh=True,gimbal_moving=active,gimbal_stopping=False)
    return dict(kind='report',board={**b,**fields})

class ReleaseMeasurement(unittest.TestCase):
    def test_active_and_stopped_samples_bound_smoothed_release(self):
        rows=[event('BSTART',100,[4,1,1,500,700,100]),event('B',110,[4,1,1,20,10]),
              board(200,True),event('BRELEASE',300,[4,1]),board(400,True),board(530,False)]
        self.assertEqual((score(rows)[0]['low_ms'],score(rows)[0]['high_ms'],score(rows)[0]['configured_ramp_ms']),(100,230,700))
        self.assertFalse(score([r for r in rows if r.get('verb')!='B']))
        rows[-1]['board']['stop_count']=2
        self.assertIn('unresolved',score(rows)[0])
    def test_gimbal_stop_requires_completion_of_stop_sequence(self):
        rows=[event('JSTART',100,[1,300,600,100]),event('J',150,[1,1,20,10]),board(220,True),event('JEND',300,[1]),
              board(400,False,gimbal_stopping=True),board(510,False)]
        self.assertEqual(score(rows)[0]['high_ms'],210)
        rows[-1]['board']['gimbal_status_fresh']=False
        self.assertIn('unresolved',score(rows)[0])
