import pathlib
import subprocess
import tempfile
import unittest

class PoweredMotionTests(unittest.TestCase):
    def test_real_pulse_scheduler_boundaries(self):
        header=(pathlib.Path('firmware/powered_guided_bench/MotionPlan.h').resolve())
        code='''#include <cassert>\n#include "'''+str(header)+'''"
int main(){
 MotionPlan p;assert(!p.pulse(100));
 p.start(0,0,100,10000);assert(!p.pulse(9999));assert(p.pulse(10000));
 assert(!p.pulse(10000));assert(p.count==1);
 // A stalled loop emits one pulse on return, never bursts to catch up.
 assert(p.pulse(500000));assert(!p.pulse(500001));assert(p.count==2);
 for(unsigned t=510000;p.count<100;t+=10000)assert(p.pulse(t));
 assert(p.finished());p.stop();assert(!p.pulse(9999999));
 p.start(0xfffffff0u,0xfffffff0u,2,10000);
 assert(!p.expired(0xfffffff5u));assert(p.pulse(uint32_t(0xfffffff0u+10000)));
 assert(p.expired(uint32_t(0xfffffff0u+2020)));
 p.stop();assert(!p.active);
}
'''
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder);(p/'test.cpp').write_text(code)
            subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)
