import copy
import tempfile
import unittest
from pathlib import Path
from measurements import MeasurementSession, MeasurementService, DEFAULT_CALIBRATION, calibration
class Clock:
    def __init__(self):self.now=10.
    def __call__(self):return self.now
    def tick(self,n=.1):self.now+=n

def frame(n,left=0,right=0,pan=0,boot='boot',epoch=0,event=0):
    return dict(telemetry=1,rigId='rig1',bootId=boot,sequence=n,uptimeMs=n*100,wheels={s:dict(valid=True,count=v,epoch=epoch,ageMs=0) for s,v in [('left',left),('right',right)]},gimbal=dict(valid=True,ageMs=0,encoderTenths=[0,0,pan],gyroTenths=[0,0,pan]),captureEvent=event)
class MeasurementTests(unittest.TestCase):
    def setUp(self):self.clock=Clock();self.s=MeasurementSession('simulation',self.clock)
    def feed(self,n=1,**kwargs):self.clock.tick();self.s.ingest(frame(n,**kwargs))
    def settle(self,start=1,**kwargs):
        for n in range(start,start+10):self.feed(n,**kwargs)
    def test_stationary_capture_preserves_provenance(self):
        self.settle();self.s.establish();p=self.s.capture('A');self.assertEqual(p['source'],'simulation');self.assertEqual(p['raw']['gimbal']['encoderTenths'],[0,0,0]);self.assertIsNone(p['cameraOrientation']);self.assertFalse(p['recallEnabled']);self.assertEqual(p['reference']['id'],self.s.reference['id'])
    def test_no_reference_or_moving_cannot_capture(self):
        self.settle()
        with self.assertRaises(ValueError):self.s.capture('A')
        self.s.establish();self.feed(11,left=100,right=100)
        with self.assertRaises(ValueError):self.s.capture('A')
    def test_gimbal_stick_motion_blocks_capture(self):
        self.settle();self.s.establish();self.feed(11,pan=10)
        self.assertFalse(self.s.snapshot()['canCapture'])
    def test_stale_reference_stays_invalid_after_fresh_data(self):
        self.settle();self.s.establish();self.clock.tick(1);self.assertIsNone(self.s.snapshot()['reference']);self.settle(11);self.assertFalse(self.s.snapshot()['canCapture']);self.s.establish();self.assertTrue(self.s.snapshot()['canCapture'])
    def test_reboot_epoch_and_reorder_invalidate_reference(self):
        for mode in ['boot','epoch','sequence']:
            self.setUp();self.settle();self.s.establish()
            if mode=='sequence':
                with self.assertRaises(ValueError):self.feed(9)
            else:self.feed(11,**({'boot':'new'} if mode=='boot' else {'epoch':1}))
            self.assertIsNone(self.s.reference)
    def test_exact_straight_odometry_and_camera_offset_pivot(self):
        self.settle();self.s.establish();scale=self.s.profile['leftMetresPerCount'];self.feed(11,left=100,right=100);self.assertAlmostEqual(self.s.pose['y'],100*scale);self.assertAlmostEqual(self.s.pose['x'],0);self.feed(12,left=200,right=0);h=200*scale/self.s.profile['track'];self.assertAlmostEqual(self.s.pose['heading'],h*180/3.141592653589793);self.assertLess(self.s.pose['x'],0)
    def test_encoder_jump_and_bad_health_invalidate(self):
        self.settle();self.s.establish();self.feed(11,left=100000);self.assertIsNone(self.s.reference)
        self.setUp();self.settle();self.s.establish();bad=frame(11);bad['wheels']['left']['valid']=False;self.clock.tick();self.s.ingest(bad);self.assertIsNone(self.s.reference)
    def test_hardware_requires_device_bound_measured_calibration(self):
        self.s.source='hardware';self.settle()
        with self.assertRaises(ValueError):self.s.establish()
        self.s.configure({**DEFAULT_CALIBRATION,'measured':True,'rigId':'wrong'});self.settle(11)
        with self.assertRaises(ValueError):self.s.establish()
        self.s.configure({**DEFAULT_CALIBRATION,'measured':True,'rigId':'rig1'});self.settle(21);self.s.establish();self.assertTrue(self.s.snapshot()['canCapture'])
    def test_combined_arrival_and_sensor_age_blocks_capture(self):
        self.settle();self.s.establish();self.s.frame['gimbal']['ageMs']=200;self.clock.tick(.1);self.assertFalse(self.s.snapshot()['canCapture'])
    def test_calibration_rejects_aliasing_speed_and_invalid_sign(self):
        with self.assertRaises(ValueError):calibration({**DEFAULT_CALIBRATION,'leftSign':0})
        with self.assertRaises(ValueError):calibration({**DEFAULT_CALIBRATION,'maxWheelSpeed':3})
    def test_button_capture_is_deduplicated_and_not_replayed_on_connect(self):
        service=MeasurementService(clock=self.clock);s=service.sessions['hardware'];s.configure({**DEFAULT_CALIBRATION,'measured':True,'rigId':'rig1'})
        for n in range(1,11):self.clock.tick();service.ingest(frame(n,event=7))
        self.assertEqual(service.library,[]);s.establish();self.clock.tick();service.ingest(frame(11,event=8));self.assertEqual(len(service.library),1);self.clock.tick();service.ingest(frame(12,event=8));self.assertEqual(len(service.library),1)
    def test_library_survives_restart_without_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'library.json';service=MeasurementService(path,self.clock);service.sessions['simulation']=self.s;self.settle();self.s.establish();service.capture('simulation','A');restored=MeasurementService(path,self.clock);self.assertEqual(len(restored.library),1);self.assertIsNone(restored.sessions['simulation'].reference)
    def test_unknown_actions_cannot_execute_recall(self):
        with self.assertRaises(ValueError):MeasurementService(clock=self.clock).action({'action':'recall','source':'simulation'})
