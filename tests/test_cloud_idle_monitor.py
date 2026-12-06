import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('cloud_idle_monitor',Path(__file__).resolve().parents[1]/'tools/monitor-cloud-idle.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def sample(t,**updates):
    b = dict(build='v',wifi_connected=True,cloud_owner=True,owner_tag='a',battery_valid=False,
             armed=False,moving=False,releasing=False,gimbal_moving=False,teach_active=False,
             left_rate=0,right_rate=0,boot_id=4,uptime_ms=t*1000,stop_count=0,left_pulses=0,right_pulses=0)
    return dict(kind='report',board={**b,**updates},at=1000000+t*1000,ts=1000+t)

class IdleAcceptanceTests(unittest.TestCase):
    def test_requires_three_minutes_from_one_real_time_window(self):
        w=mod.IdleWindow(180,'v')
        for t in range(180):self.assertFalse(w.observe(sample(t)))
        self.assertTrue(w.observe(sample(180)));self.assertEqual(w.samples,181)

    def test_silent_gaps_owner_changes_motion_and_resets_split_the_window(self):
        for event in (sample(1,battery_valid=True),sample(1,armed=True),sample(1,moving=True),
                      sample(1,gimbal_moving=True),sample(1,owner_tag='b'),sample(1,stop_count=1),
                      sample(1,left_pulses=1),sample(1,boot_id=5),sample(1,cloud_owner=False),
                      {'kind':'stream_end'},sample(10),dict(sample(1),ts=1015)):
            with self.subTest(event=event):
                w=mod.IdleWindow(2,'v');w.observe(sample(0));self.assertFalse(w.observe(event))
                self.assertFalse(w.observe(sample(2)))

    def test_traces_cannot_store_credentials(self):
        r=mod.redact({'at':123,'board':dict(rig_id='rig',cloud_session='secret',cloud_owner=True,
                                             cloud_unit='private-id',auth='private-bearer',cloud_get_ms=[12,24],
                                             cpu_idle_pct=[84,52],alloc_fails=7,cloud_tls_failure=[32794,12288])},'rig')
        self.assertEqual((r['board']['cpu_idle_pct'],r['board']['alloc_fails'],r['board']['cloud_tls_failure']),([84,52],7,[32794,12288]))
        self.assertEqual(r['board']['cloud_get_ms'],[12,24]);self.assertNotIn('private',str(r));self.assertNotIn('secret',str(r))
