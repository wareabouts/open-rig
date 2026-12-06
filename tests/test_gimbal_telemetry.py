import unittest
from gimbal_telemetry import decode,query,READ_QUERIES
from gimbal_status import Frames

class TelemetryTests(unittest.TestCase):
    def test_live_recorded_state(self):
        frame=bytes.fromhex('aa552200008400490000061e0362007806cefd080300021d3e0383000080000000002fff')
        self.assertEqual(Frames().feed(frame),[frame])
        r=decode(frame)
        self.assertEqual(r['encoder_deg'],dict(tilt=86.6,roll=12.,pan=174.2))
        self.assertEqual(r['voltage'],7.486)
        self.assertEqual(r['battery_total_bars'],3)
        self.assertTrue(r['charging'])
    def test_versions_recorded_from_hardware(self):
        self.assertEqual(decode(bytes.fromhex('aa550d0000340101000101030149ff'))['ble_version_v2'],'1.003.001')
        self.assertEqual(decode(bytes.fromhex('aa5516000035362e3031312e3336312e3130302e303056ff'))['gimbal_version'],'6.011.36')
    def test_queries_are_valid_and_allowlisted(self):
        for name in READ_QUERIES:
            packet=query(name)
            self.assertEqual(Frames().feed(packet),[packet])
        with self.assertRaises(KeyError): query('firmware_update')
    def test_short_state_is_retained_without_invented_fields(self):
        r=decode(bytes.fromhex('aa55060000848aff'))
        self.assertNotIn('encoder_deg',r)

    def test_extended_fields_from_recorded_state(self):
        r=decode(bytes.fromhex('aa552200008400490000061e0362007806cefd080300021d3e0383000080000000002fff'))
        self.assertEqual(r['ai_state_raw'],0)
        self.assertEqual(r['unknown_tail_hex'],'00000000')
    def test_remote_version_and_date_records(self):
        def frame(op,payload):
            body=bytes([6+len(payload),0,0,op])+payload
            return b'\xaa\x55'+body+bytes([sum(body)&255,255])
        r=decode(frame(0xcb,bytes.fromhex('010100010101050000000000')))
        self.assertEqual(r['remote_version_1'],'1.000.001')
        self.assertEqual(r['remote_version_2'],'1.001.005')
        r=decode(frame(0x54,b'2026042700003795'))
        self.assertEqual(r['production_date'],'2026-04-27')
        self.assertEqual(r['serial_code_ascii'],'00003795')
