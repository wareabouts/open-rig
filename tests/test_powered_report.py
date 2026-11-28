import json
import unittest
from diagnostics.powered_bench import analyze

def row(raw,ms):
    return dict(type='sample',boot=1,ms=ms,stage='left_dir0',left=dict(raw=raw,status=32),right=dict(raw=10,status=32))

class PoweredReportTests(unittest.TestCase):
    def test_wrap_and_incomplete(self):
        data=b'\n'.join(json.dumps(r).encode() for r in [row(4090,10),row(10,60)])
        r=analyze(data);self.assertFalse(r['complete']);self.assertEqual(r['stages'][0]['net_counts'],16)
    def test_fault_and_partial_line_retained(self):
        a=row(-1,10);a['left']['status']=-1
        r=analyze(json.dumps(a).encode()+b'\n{"unfinished":')
        self.assertEqual(r['malformed_lines'],[2]);self.assertEqual(r['stages'][0]['read_errors'],1)
    def test_completion_requires_event(self):
        self.assertTrue(analyze(b'{"type":"complete"}\n')['complete'])
