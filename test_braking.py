import unittest
from braking import PanBraking
from trajectory import PanTimeline
from pan_position import PanServo

class BrakingTests(unittest.TestCase):
    def test_margin_covers_measured_low_speed_coast(self):
        self.assertGreaterEqual(PanBraking.distance(3),.48)
        self.assertAlmostEqual(PanBraking.distance(-3),PanBraking.distance(3))
    def test_cuts_drive_before_crossing_both_directions(self):
        for sign in (-1,1):
            command,distance,active=PanBraking.constrain(-50*sign,.5*sign,3*sign)
            self.assertEqual(command,0)
            self.assertTrue(active)
    def test_does_not_brake_departing_target(self):
        self.assertEqual(PanBraking.constrain(-50,3,-2)[0],-50)
    def test_reversal_target_not_final_return_to_origin(self):
        t=PanTimeline([dict(time=0,pan=0),dict(time=3,pan=3),dict(time=6,pan=0)])
        self.assertEqual(t.braking_target(1),3)
        self.assertEqual(t.braking_target(4),0)
    def test_same_direction_key_is_not_forced_stop(self):
        t=PanTimeline([dict(time=0,pan=0),dict(time=3,pan=3),dict(time=6,pan=6)])
        self.assertEqual(t.braking_target(1),6)
    def test_brake_overrides_slew_and_reports_model(self):
        servo=PanServo(0,3,50,'smooth');servo.position=2.5;servo.previous=2.5;servo.rate=3;servo.output=-50
        step=servo.step(2.6,.1)
        self.assertEqual(step['value'],0)
        self.assertTrue(step['braking'])
