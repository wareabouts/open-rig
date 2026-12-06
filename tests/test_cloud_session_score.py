import copy
import runpy
import unittest
from pathlib import Path

score=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/score-cloud-session.py'))['evaluate']
EPOCH=1_790_000_000_000
BUILD='combined-rc-v47'


def inputs():
    rows=[]
    for t in range(0,7100,100):
        started=t>=2100
        end=t>=3200
        angle=max(0,min(10,(t-2100)//100))*2
        ok=[int(started),max(0,min(10,(t-2100)//100)),int(end),0,3 if end else 1 if t==2100 else 2 if started else 0,7 if started else 0,1,3200 if end else t]
        b=dict(build=BUILD,cloud_time=EPOCH+t,uptime_ms=t,boot_id=42,boot_tag='b',owner_tag='s',cloud_owner=True,
               wifi_connected=True,battery_valid=False,armed=False,moving=False,releasing=False,left_rate=0,right_rate=0,
               left_pulses=0,right_pulses=0,head_ok=ok,head_stop=[0,0,0],head_samples=[[t,angle]])
        rows.append(dict(kind='report',at=EPOCH+t+10,ts=(EPOCH+t+20)/1000,board=b))
    cmd=dict(kind='input',initial=False,verb='JSTART',owner_tag='s',boot_tag='b',args=[7,120,120,10],
             packet_at=EPOCH+2030,ts=(EPOCH+2060)/1000)
    edges=[dict(event='head_input_edge',edge=e,direction='left',edgeAt=EPOCH+t,boot=42)
           for t,e in [(2000,'down'),(3100,'up')]]
    return rows+[cmd],copy.deepcopy(rows),edges


class Session(unittest.TestCase):
    def test_correlates_hil_and_reports_timing(self):
        x=score(*inputs(),BUILD,6,3500)
        self.assertTrue(x['continuous_session_verified']);self.assertEqual(x['verified_pans']['left'],1)
        self.assertEqual(x['windows'][0]['cloud']['sample_to_firebase']['p95_ms'],10)
        g=x['gestures'][0]
        self.assertEqual(g['cloud_start_dispatch'],{'exact_ms':100})
        self.assertEqual(g['usb_start_dispatch'],{'exact_ms':100})
        self.assertEqual(g['edge_to_observed_cloud_input_ms'],60)
        self.assertEqual(g['usb_encoder']['watchdogs'],0)
    def test_reconnects_and_observer_gaps_do_not_add_together(self):
        c,u,e=inputs()
        c.insert(31,dict(kind='stream_gap',stream='report'))
        x=score(c,u,e,BUILD,6,3500)
        self.assertFalse(x['continuous_session_verified']);self.assertEqual(x['gestures'][0]['status'],'inconclusive')
        c,u,e=inputs()
        for row in c[40:-1]:row['board']['owner_tag']='new'
        self.assertFalse(score(c,u,e,BUILD,6,3500)['continuous_session_verified'])
        c,u,e=inputs()
        x=score(c[:10]+c[50:],u,e,BUILD,6,3500)
        self.assertFalse(x['continuous_session_verified']);self.assertEqual(x['cloud_arrival_gaps_including_outages']['max_ms'],4100)
    def test_wheel_and_watchdog_faults(self):
        c,u,e=inputs()
        for r in u[32:]:r['board']['head_stop']=[1,9,3180]
        x=score(c,u,e,BUILD,6,3500)
        self.assertEqual(x['gestures'][0]['status'],'fail');self.assertEqual(x['gestures'][0]['usb_encoder']['watchdogs'],1)
        for r in c[5:10]:r['board']['left_pulses']=10
        self.assertFalse(score(c,u,e,BUILD,6,3500)['continuous_session_verified'])
    def test_encoder_hole_and_cumulative_only_start(self):
        c,u,e=inputs()
        for rows in (c[:-1],u):
            b=rows[21]['board'];b['head_ok'][4]=2
        for r in u[25:34]:r['board']['head_samples']=[]
        x=score(c,u,e,BUILD,6,3500)
        self.assertEqual(x['gestures'][0]['cloud_start_dispatch'],{'bounds_ms':[0,100]})
        self.assertEqual(x['gestures'][0]['status'],'inconclusive')
        self.assertGreater(x['gestures'][0]['encoder_max_gap_ms'],500)
    def test_preexisting_encoder_drift_does_not_count_as_a_pan(self):
        c,u,e=inputs()
        for r in u[:20]:
            t=r['board']['uptime_ms']
            r['board']['head_samples']=[[t,t//100]]
        x=score(c,u,e,BUILD,6,3500)
        self.assertEqual(x['encoder_confirmed_directions']['left'],0)
        self.assertEqual(x['gestures'][0]['status'],'inconclusive')
        self.assertGreater(x['gestures'][0]['baseline_range_deg'],.3)
    def test_unmatched_edge_and_other_build(self):
        c,u,e=inputs()
        x=score(c,u,e[:1],BUILD,6,3500)
        self.assertEqual(len(x['incomplete_edges']),1);self.assertEqual(x['gestures'],[])
        self.assertFalse(score(c,u,e,'v99',6,3500)['continuous_session_verified'])
