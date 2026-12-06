import runpy,unittest
from pathlib import Path
import cv2
import numpy as np
score=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/score-optical-pan.py'))['score']

class Witness(unittest.TestCase):
    def test_known_rotation_jitter_and_reversed_direction(self):
        times=np.arange(98,105.1,.03333);rows=[]
        for t in times:
            angle=min(3,max(0,(t-100.3)*2))
            R=cv2.Rodrigues(np.deg2rad(np.array([0,angle+.1*np.sin(t*9),0])))[0]
            rows.append(dict(ts=t,valid=True,usable_faces=[5],rotation=R.tolist(),reprojection_px=.1))
        result=score(rows,100,101.4,'left')
        self.assertTrue(result['signed_motion_confirmed']);self.assertAlmostEqual(result['end_y_deg'],3,delta=.25)
        self.assertGreater(result['threshold_onset_ms'][0],450);self.assertLess(result['threshold_onset_ms'][1],850)
        self.assertIsNotNone(result['within_final_band_ms'])
        self.assertIn('reason',score(rows,100,101.4,'right'))
        self.assertIn('reason',score([r for r in rows if not 100.1<r['ts']<100.5],100,101.4,'left'))
