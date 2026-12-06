import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from rig_network import LocalStatusDecoder


class LocalValuesTests(unittest.TestCase):
    def test_expansion_and_session_boundaries(self):
        d=LocalStatusDecoder()
        with self.assertRaises(OSError): d.decode('[3,"ready"]')
        sample='{"protocol":3,"lan_values_v1":true,"gimbal":"connected","test":[1,2]}'
        self.assertEqual(d.decode(sample),sample)
        live='[3,true,"disconnected",[2,1]]'
        self.assertEqual(json.loads(d.decode(live)),dict(protocol=3,lan_values_v1=True,gimbal='disconnected',test=[2,1]))
        with self.assertRaises(OSError):d.decode('[3,true]')
        newer='{"protocol":3,"lan_values_v1":true,"gimbal":"ready","extra":false}'
        d.decode(newer)
        self.assertEqual(json.loads(d.decode('[3,true,"ready",true]'))['extra'],True)

    def test_board_encoder_and_schema_changes(self):
        header=Path('firmware/base_remote/LocalStatusValues.h').resolve()
        code=r'''
#include <cassert>
#include <cstring>
int main(){
 char b[160];uint64_t first,second;
 const char *json=R"({"protocol":3,"label":"a\",:[b]","pair":[1,2],"ok":false})";
 assert(localValues(json,b,sizeof b,first));
 assert(strcmp(b,R"([3,"a\",:[b]",[1,2],false])")==0);
 assert(localValues(R"({"protocol":4,"label":"diff","pair":[],"ok":true})",b,sizeof b,second)&&first==second);
 assert(localValues(R"({"protocol":4,"ok":true})",b,sizeof b,second)&&first!=second);
 assert(!localValues(json,b,4,second));
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'test.cpp';src.write_text(f'#include "{header}"\n'+code)
            subprocess.run(['clang++','-std=c++17',str(src),'-o',tmp+'/t'],check=True)
            subprocess.run([tmp+'/t'],check=True)

class FreshnessTests(unittest.TestCase):
    def test_arrival_after_queue_stall_retains_sample_age(self):
        from rig_network import LocalSampleClock
        clock=LocalSampleClock()
        self.assertEqual(clock.sample(1500,100),100)
        self.assertAlmostEqual(clock.sample(1700,101.7),100.2)
        self.assertEqual(clock.sample(3500,102),102)

    def test_clock_wraps_but_rejects_regression(self):
        from rig_network import LocalSampleClock
        clock=LocalSampleClock()
        clock.sample(2**32-20,4)
        self.assertAlmostEqual(clock.sample(30,4.08),4.05)
        with self.assertRaises(OSError):clock.sample(20,4.09)
