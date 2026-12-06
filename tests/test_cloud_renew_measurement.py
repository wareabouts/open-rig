import runpy,unittest
from pathlib import Path
windows=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/score-cloud-renew.py'))['windows']

def report(t,**fields):
    b=dict(boot_id=7,cloud_auth_gen=2,tls_tx_bytes=2048,gimbal='connected',gimbal_status_fresh=True,wifi_connected=True,
           armed=False,moving=False,releasing=False,gimbal_moving=False,gimbal_stopping=False,teach_active=False,battery_valid=False,
           left_rate=0,right_rate=0,left_pulses=0,right_pulses=0,cloud_owner=True,owner_tag='a',stop_count=0,uptime_ms=t,cloud_io_errors=[0,0])
    return dict(kind='report',at=100000+t,ts=100+t/1000,board={**b,**fields})
class RenewalEvidence(unittest.TestCase):
    def test_owner_link_and_gimbal_are_distinct(self):
        rows=[report(t,cloud_owner=False,owner_tag='') for t in range(0,181000,1000)]
        self.assertEqual(list(windows(rows,7,2,False))[-1]['seconds'],180)
        self.assertFalse(list(windows(rows,7,2,True)))
    def test_owner_change_gaps_reboot_and_gimbal_loss_break_window(self):
        for change in (report(2000,owner_tag='b'),report(2000,gimbal_status_fresh=False),report(2000,cloud_auth_gen=1),
                       report(2000,boot_id=8),report(2000,left_pulses=1),{'kind':'stream_gap','stream':'report'}):
            with self.subTest(change=change):self.assertEqual(list(windows([report(0),report(1000),change,report(3000)],7,2,True))[-1]['seconds'],0)
        self.assertEqual(list(windows([report(0),report(5000)],7,2,True))[-1]['seconds'],0)
