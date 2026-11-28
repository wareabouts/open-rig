import unittest
from diagnostics.guided_usb_bench import summarize

def sample(raw,ms=100,**extra):
    return dict(type='sample',stage='left_forward',side='left',raw=raw,ms=ms,
                boot=1,ok=True,field_ok=True,read_us=100,**extra)

class GuidedBenchTests(unittest.TestCase):
    def test_wrap_is_small_positive_movement(self):
        g=summarize([sample(4090),sample(10,200)])['stages'][0]
        self.assertEqual(g['net_counts'],16)
    def test_fault_breaks_continuity(self):
        bad=sample(0,200);bad['ok']=False
        g=summarize([sample(100),bad,sample(3000,300)])['stages'][0]
        self.assertEqual(g['net_counts'],0);self.assertEqual(g['read_errors'],1)
    def test_reboot_does_not_look_like_motion(self):
        second=sample(2000,200);second['boot']=2
        report=summarize([sample(0),second]);self.assertEqual(report['boot_count'],2)
        self.assertEqual(report['stages'][0]['net_counts'],0)
    def test_skipped_is_not_completed(self):
        result=summarize([dict(type='stage_end',detail='operator_skipped')])
        self.assertFalse(result['complete'])

if __name__=='__main__':unittest.main()
