import pathlib
import subprocess
import tempfile
import unittest

class RampTests(unittest.TestCase):
 def test_actual_ramp_and_firmware_release_path(self):
  root=pathlib.Path('firmware/base_remote').resolve()
  source=(root/'base_remote.ino').read_text()
  release=source[source.index(' if(sscanf(s.c_str(),"BRELEASE'):source.index(' if(sscanf(s.c_str(),"BEND')]
  tick=source[source.index(' if(!teach.owns()&&millis()-ramped>=5)'):source.index(' // Avoid a synchronous flash')]
  code=f'#include "{root}/DriveRamp.h"\n#include "{root}/DriveLease.h"\n'+r'''
#include <cassert>
#include <cstdio>
#include <string>
#define portENTER_CRITICAL(x)
#define portEXIT_CRITICAL(x)
struct { bool owns(){return false;} }teach;
DriveRamp ramp;DriveLease drive;uint32_t now=0,ticks=0,deadline=0,ramped=0,idleAt=0;int mux=0,rates[2]={0,0};bool running=false,releasePending=false;
uint32_t millis(){return now;}void report(){}
void outputsOff(){running=false;rates[0]=rates[1]=0;ramp.clear();}
struct Recorder {void note(const char*,const char*,uint32_t,uint32_t,uint32_t){}} recorder;
void releaseCommand(const std::string& s){unsigned n,id;char extra;
'''+release+'}\nvoid loopRamp(){\n'+tick+r'''
}
void advance(int ms){for(int i=0;i<ms/5;i++){now+=5;ticks+=100;loopRamp();}}
int main(){
 assert(!DriveRamp::valid(-1,300,2000));assert(!DriveRamp::valid(1,2001,2000));
 drive.calibrated=true;drive.arm(1);assert(drive.start(1,1,1,now));ramp.configure(1000,300,2000);running=true;
 drive.left=drive.right=2000;advance(500);assert(rates[0]==1000);advance(500);assert(rates[0]==2000);
 releaseCommand("BRELEASE 1 0");assert(drive.holding); // stale release cannot affect a newer hold
 releaseCommand("BRELEASE 1 1");assert(!drive.holding&&ramp.releasing&&running);
 uint32_t firstDeadline=deadline;advance(150);assert(rates[0]==1000);
 releaseCommand("BRELEASE 1 1");assert(deadline==firstDeadline); // duplicate cannot extend movement
 advance(150);assert(!running&&!ramp.releasing&&rates[0]==0);
 assert(drive.start(1,2,1,now));ramp.configure(500,300,10000);drive.left=10000;drive.right=-10000;running=true;
 advance(500);assert(rates[0]==10000&&rates[1]==-10000);
 releaseCommand("BRELEASE 1 2");advance(50);outputsOff();drive.stop();advance(100);assert(rates[0]==0&&!ramp.releasing);
 drive.arm(2);assert(drive.start(2,1,1,now));ramp.configure(0,300,2000);drive.left=2000;advance(5);assert(rates[0]==2000);
 releaseCommand("BRELEASE 2 1");advance(150);assert(rates[0]==1000);
 assert(drive.start(2,2,1,now));ramp.configure(1000,300,2000);drive.left=2000;advance(250);assert(rates[0]==1500); // new hold picks up current velocity
 drive.left=-2000;advance(300);assert(rates[0]<0&&rates[0]>-1000); // reversal brakes before accelerating
 ramp.configure(0,0,2000);drive.left=-2000;advance(5);assert(rates[0]==-2000);
 releaseCommand("BRELEASE 2 2");assert(rates[0]==0&&!running);
 ramp.configure(1000,2000,2000);ramp.velocity[0]=2000;ramp.release(0xfffffff0u);ramp.tick(0xfffffff0u+2000u,5,false,0,0);assert(!ramp.releasing&&ramp.velocity[0]==0); // clock wrap
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
