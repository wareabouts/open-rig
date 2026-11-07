import unittest
from gimbal_status import Frames, status, STATUS_QUERY

STATUS = bytes.fromhex('aa55160000570005000300010100040302010000020184ff')


class ProtocolTests(unittest.TestCase):
    def test_captured_status_split_at_every_boundary(self):
        for split in range(1, len(STATUS)):
            decoder = Frames()
            self.assertEqual(decoder.feed(STATUS[:split]), [])
            self.assertEqual(decoder.feed(STATUS[split:]), [STATUS])
        self.assertEqual(status(STATUS)['candidate_mode_code'], 2)

    def test_noise_corruption_and_multiple_frames(self):
        bad = bytearray(STATUS)
        bad[-2] ^= 1
        self.assertEqual(Frames().feed(b'noise' + bad + STATUS_QUERY + STATUS), [STATUS_QUERY, STATUS])
        self.assertIsNone(status(STATUS_QUERY))

    def test_reassembled_telemetry_is_not_status(self):
        frame = bytes.fromhex('aa552200008400000000fe6203790014070117f9fd00011e6f030300008000000000bfff')
        decoder = Frames()
        self.assertEqual(decoder.feed(frame[:20]), [])
        self.assertEqual(decoder.feed(frame[20:]), [frame])
        self.assertIsNone(status(frame))


if __name__ == '__main__':
    unittest.main()
