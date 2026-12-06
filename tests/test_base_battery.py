import pathlib, subprocess, tempfile, unittest

class BatteryTests(unittest.TestCase):
 def test_calibration_missing_input_recovery_and_staleness(self):
  header=pathlib.Path('firmware/base_remote/BatteryMonitor.h').resolve()
  code=f'#include "{header}"\n#include <cassert>\n'+r'''
int main(){
 BatteryMonitor b;float factor=0;
 assert(b.percent(0)==-1);assert(!b.fresh(0));assert(!b.calibrationFactor(20,0,factor));
 for(int i=1;i<=8;i++)b.observe(944,i*50);
 assert(b.fresh(400)&&fabs(b.volts-20.0128)<0.001);
 assert(b.calibrationFactor(20,400,factor));b.apply(factor);
 assert(b.calibrated&&fabs(b.volts-20)<0.001);
 assert(!b.calibrationFactor(NAN,400,factor));assert(!b.calibrationFactor(30,400,factor));
 assert(!b.fresh(1400));assert(!b.calibrationFactor(20,1400,factor));
 b.observe(0,1450);assert(!b.valid&&b.errors==1);
 for(int i=1;i<=7;i++)b.observe(850,1450+i*50);
 assert(!b.valid);b.observe(850,1850);assert(b.valid&&b.volts<19);
 b.observe(2000,1900);assert(!b.valid&&b.errors==2);
 b.calibrated=true;b.valid=true;b.at=2000;
 b.displayVolts=17;assert(b.percent(2000)==0);b.displayVolts=20.4;assert(b.percent(2000)==100);
 b.displayVolts=18.7;assert(b.percent(2000)==50);b.displayVolts=21;assert(b.percent(2000)==100);
 assert(b.percent(3000)==-1);
 assert(!BatteryMonitor::validFactor(INFINITY));assert(!BatteryMonitor::validFactor(0));
 for(int i=0;i<8;i++)b.observe(944,0xfffffff0u);
 assert(b.fresh(50));assert(!b.fresh(1100));
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
