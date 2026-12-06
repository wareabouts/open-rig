import json, runpy, unittest
from pathlib import Path
observer=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/monitor-cloud-drive.py'))
class HeadObserverTests(unittest.TestCase):
    def test_presence_and_motion_share_redacted_packet_keys_but_repeated_slots_do_not_repeat_commands(self):
        events=observer['packet_inputs']; seen={}
        a=dict(boot='private-boot',session='private-session',at=1234,seq=51,events='1,200,SESSION|2,220,HEARTBEAT|3,225,JSTART 7 600 300 20')
        rows=list(events(a,seen,True))
        self.assertEqual([r['verb'] for r in rows],['SESSION','HEARTBEAT','JSTART'])
        self.assertTrue(all(r['initial'] for r in rows))
        b=dict(a,seq=52,events=a['events']+'|4,240,J 7 1 -20 0|5,241,PRESENT|6,242,WIFI pass|7,243,J private-pass')
        rows=list(events(b,seen,False))
        self.assertEqual([(r['verb'],r['packet_seq'],r['order']) for r in rows],[('J',52,4),('PRESENT',52,5)])
        self.assertNotIn('private',json.dumps(rows))
    def test_usb_and_firebase_retain_application_and_feedback_without_private_identifiers(self):
        payload=dict(rig_id='unit',cloud_boot='private-boot',cloud_session='private-owner',cloud_owner=True,
                     head_ok=[1,2,0,0,2,7,2,500],head_rej=[1,2,7,8,3,510],head_ble=[2,1,0,512],
                     head_stop=[0,0,0],output_pan=12,output_tilt=0,gimbal_feedback_age_ms=50,
                     gimbal_encoder_deg=[12,1,0],cloud_rx=[52,4,510],head_samples=[[320,18],[440,18]],cloud_upload_age=[2,184],cloud_nodelay=0,wifi_ssid='private-name')
        clean=observer['common']['redact']({'at':790,'board':payload},'unit')['board']
        self.assertEqual(clean['head_rej'],payload['head_rej']);self.assertEqual(clean['output_pan'],12)
        self.assertEqual(clean['cloud_rx'],[52,4,510]);self.assertIn('boot_tag',clean)
        self.assertEqual(clean['head_samples'],[[320,18],[440,18]])
        self.assertEqual((clean['cloud_upload_age'],clean['cloud_nodelay']),([2,184],0))
        self.assertNotIn('private',json.dumps(clean))

    def test_summary_handles_rejection_without_claiming_physical_motion_and_does_not_attrib_before_gap(self):
        def status(ms,**fields):
            return dict(kind='report',ts=ms/1000,board=dict(boot_id=1,owner_tag='abc',uptime_ms=ms,**fields))
        rows=[status(100,head_rej=[0]*6),status(320,head_rej=[1,1,5,9,0,319],gimbal_encoder_deg=[5,0,0],gimbal_angle_age_ms=6000),
              dict(kind='stream_gap',stream='report'),status(400,head_rej=[3,2,7,8,3,380])]
        result=list(observer['head_evidence'](rows))
        self.assertEqual(result[1]['rejected'],dict(count=1,verb='start',reason='stale_heartbeat',hold=9,sequence=0,at_ms=319))
        self.assertEqual(result[1]['gimbal_angle_age_ms'],6000)
        self.assertIn('head_rej_baseline',result[-1]);self.assertNotIn('rejected',result[-1])
