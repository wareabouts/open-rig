import time
import unittest
from unittest.mock import Mock, patch

from usb_bridge_server import Bridge


class BridgeSafetyTests(unittest.TestCase):
    def setUp(self):
        self.bridge = Bridge()
        self.bridge.stop_event.set()
        self.bridge.record = Mock()
        self.bridge.port = Mock()
        self.bridge.usb = 'connected'
        self.bridge.updated = time.monotonic()
        self.bridge.browser_seen = time.monotonic()
        self.bridge.board = {'gimbal': 'connected', 'status_fresh': True, 'moving': False, 'stopping': False}

    def test_status_clients_share_discovery_and_read_current_board(self):
        with patch('usb_bridge_server.usb_ports', return_value=[{'path': 'rig'}]) as scan:
            self.assertEqual(self.bridge.snapshot()['ports'], [{'path': 'rig'}])
            self.bridge.board['moving'] = True
            self.assertTrue(self.bridge.snapshot()['board']['moving'])
            scan.assert_called_once()
            self.bridge.next_discovery = 0
            self.bridge.snapshot()
            self.assertEqual(scan.call_count, 2)

    def test_motion_requires_live_page_and_status(self):
        for field, value in [('updated', 0), ('browser_seen', 0)]:
            with self.subTest(field=field):
                original = getattr(self.bridge, field)
                setattr(self.bridge, field, value)
                with self.assertRaises(ValueError):
                    self.bridge.action('pan_left')
                self.bridge.port.write.assert_not_called()
                setattr(self.bridge, field, original)
        self.bridge.board['status_fresh'] = False
        with self.assertRaises(ValueError):
            self.bridge.action('pan_right')
        self.bridge.port.write.assert_not_called()

    def test_moving_and_stopping_reject_new_pulses(self):
        for field in ['moving', 'stopping']:
            self.bridge.board[field] = True
            with self.assertRaises(ValueError):
                self.bridge.action('pan_right')
            self.bridge.board[field] = False
        self.bridge.port.write.assert_not_called()

    def test_valid_pulse_and_duplicate_rejection(self):
        self.bridge.action('pan_left')
        sent = [call.args[0] for call in self.bridge.port.write.call_args_list]
        self.assertEqual(sent, [b'HEARTBEAT\n', b'PAN_LEFT\n'])
        with self.assertRaises(ValueError):
            self.bridge.action('pan_right')
        self.assertEqual(self.bridge.port.write.call_count, 2)

    def test_stop_allowed_when_status_and_browser_are_stale(self):
        self.bridge.updated = self.bridge.browser_seen = 0
        self.bridge.board['status_fresh'] = False
        self.bridge.action('stop')
        self.bridge.port.write.assert_called_once_with(b'STOP\n')

    def test_disconnect_stops_before_releasing_usb(self):
        port = self.bridge.port
        self.bridge.disconnect()
        self.assertEqual([c.args[0] for c in port.write.call_args_list], [b'STOP\n', b'DISCONNECT\n'])
        port.close.assert_called_once()
        self.assertEqual(self.bridge.usb, 'disconnected')
        self.assertIsNone(self.bridge.port)

    def test_serial_failure_blocks_future_motion(self):
        import serial
        self.bridge.port.write.side_effect = serial.SerialException('unplugged')
        with self.assertRaises(ValueError):
            self.bridge.action('pan_left')
        self.assertEqual(self.bridge.usb, 'error')
        self.assertIsNone(self.bridge.port)
        with self.assertRaises(ValueError):
            self.bridge.action('pan_right')

    def test_browser_lease_expiry_sends_stop(self):
        # Deterministically drive two watchdog ticks, then exit.
        self.bridge.stop_event = Mock()
        self.bridge.stop_event.wait.side_effect = [False, False, True]
        current = time.monotonic()
        self.bridge.browser_seen = self.bridge.updated = current
        with patch('usb_bridge_server.time.monotonic', side_effect=[current, current, current+1.1, current+1.1]):
            self.bridge._watchdog()
        self.assertEqual([c.args[0] for c in self.bridge.port.write.call_args_list], [b'HEARTBEAT\n', b'STOP\n'])

    def test_local_teaching_survives_page_expiry_but_explicit_stop_is_sent(self):
        self.bridge.board['teach_active'] = True
        self.bridge.stop_event = Mock()
        self.bridge.stop_event.wait.side_effect = [False, False, True]
        current = time.monotonic()
        self.bridge.browser_seen = self.bridge.updated = current
        with patch('usb_bridge_server.time.monotonic', side_effect=[current, current, current+1.1, current+1.1]):
            self.bridge._watchdog()
        self.assertEqual([c.args[0] for c in self.bridge.port.write.call_args_list], [b'HEARTBEAT\n'])
        with self.assertRaisesRegex(ValueError, 'On-rig teaching'):
            self.bridge.action('pan_left')
        self.bridge.action('stop')
        self.assertEqual(self.bridge.port.write.call_args.args[0], b'STOP\n')

    def prepare_joystick(self):
        self.bridge.board['protocol'] = 3
        self.bridge.joystick({'kind':'start','gesture':'test-hold','max_speed':480})

    def test_end_before_delayed_start_blocks_motion(self):
        self.bridge.board['protocol'] = 3
        self.bridge.joystick({'kind':'end','gesture':'test-hold'})
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'start','gesture':'test-hold'})
        self.bridge.port.write.assert_not_called()

    def test_release_blocks_late_update(self):
        self.prepare_joystick()
        self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':1,'pan':20,'tilt':-20})
        self.bridge.joystick({'kind':'end','gesture':'test-hold'})
        count=self.bridge.port.write.call_count
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':2,'pan':20,'tilt':20})
        self.assertEqual(count,self.bridge.port.write.call_count)
        self.assertEqual(self.bridge.port.write.call_args.args[0],b'STOP\n')

    def test_joystick_timeout_blocks_restart(self):
        self.prepare_joystick()
        self.bridge.hold['updated']-=.5
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':1,'pan':20,'tilt':0})
        self.assertIsNone(self.bridge.hold)
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'start','gesture':'test-hold'})

    def test_joystick_rejects_diagonal_exceeding_speed_limit(self):
        self.prepare_joystick()
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':1,'pan':480,'tilt':480})
        self.assertIsNone(self.bridge.hold)

    def test_joystick_ignores_out_of_order_updates(self):
        self.prepare_joystick()
        self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':2,'pan':0,'tilt':20})
        count=self.bridge.port.write.call_count
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':1,'pan':20,'tilt':0})
        self.assertEqual(count,self.bridge.port.write.call_count)

    def test_general_heartbeat_does_not_extend_joystick_timeout(self):
        self.prepare_joystick()
        before=self.bridge.hold['updated']
        self.bridge.action('heartbeat')
        self.assertEqual(before,self.bridge.hold['updated'])

    def test_joystick_accepts_tested_speed_boundary(self):
        self.prepare_joystick()
        for seq, (pan, tilt) in enumerate([(480,0),(-480,0),(0,480),(0,-480),(339,339)], 1):
            self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':seq,'pan':pan,'tilt':tilt})
            self.assertTrue(self.bridge.port.write.call_args.args[0].endswith(f' {pan} {tilt}\n'.encode()))

    def test_joystick_rejects_speed_above_tested_boundary(self):
        self.prepare_joystick()
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'test-hold','sequence':1,'pan':481,'tilt':0})
        self.assertIsNone(self.bridge.hold)


    def test_smooth_release_and_settings(self):
        self.bridge.board['protocol'] = 3
        self.bridge.joystick({'kind':'start','gesture':'smooth','acceleration_ms':1200,'deceleration_ms':2400,'max_speed':100})
        wire_id = self.bridge.hold['id']
        self.assertEqual(self.bridge.port.write.call_args.args[0], f'JSTART {wire_id} 1200 2400 100\n'.encode())
        self.bridge.joystick({'kind':'end','gesture':'smooth','smooth':True})
        self.assertEqual(self.bridge.port.write.call_args.args[0], f'JEND {wire_id}\n'.encode())
        self.assertIsNone(self.bridge.hold)
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'smooth','sequence':1,'pan':100,'tilt':0})

    def test_selected_speed_is_enforced(self):
        self.bridge.board['protocol'] = 3
        self.bridge.joystick({'kind':'start','gesture':'limited','max_speed':20})
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'update','gesture':'limited','sequence':1,'pan':21,'tilt':0})
        self.assertEqual(self.bridge.port.write.call_args.args[0], b'STOP\n')

    def test_invalid_ramp_settings_rejected(self):
        self.bridge.board['protocol'] = 3
        for field, value in [('acceleration_ms',3001),('deceleration_ms',-1),('acceleration_ms',True)]:
            with self.assertRaises(ValueError):
                self.bridge.joystick({'kind':'start','gesture':'invalid',field:value})
        self.bridge.port.write.assert_not_called()

    def test_combined_gimbal_can_start_while_base_moves_and_release_only_gimbal(self):
        self.bridge.board.update(protocol=3, firmware='base-remote-v1', moving=True,
                                 gimbal_moving=False, gimbal_stopping=False, gimbal_status_fresh=True)
        self.bridge.joystick({'kind':'start','gesture':'combined'})
        self.bridge.joystick({'kind':'end','gesture':'combined'})
        self.assertEqual(self.bridge.port.write.call_args.args[0], b'JSTOP\n')

    def test_combined_base_freshness_cannot_authorize_stale_gimbal(self):
        self.bridge.board.update(protocol=3, gimbal_status_fresh=False, status_fresh=True)
        with self.assertRaises(ValueError):
            self.bridge.joystick({'kind':'start','gesture':'stale-gimbal'})
        self.bridge.port.write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
