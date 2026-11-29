import pathlib
import subprocess
import tempfile
import unittest
from tests.test_guided_button_timing import function

class PoweredLoopTests(unittest.TestCase):
    def test_actual_loop_stop_and_fault_ordering(self):
        source=pathlib.Path('firmware/powered_guided_bench/powered_guided_bench.ino').read_text()
        header=pathlib.Path('firmware/powered_guided_bench/MotionPlan.h').resolve()
        code='''
#include <cassert>
#include <string>
#include "'''+str(header)+'''"
constexpr int LOW=0,HIGH=1;int button=1,writesHigh=0,stage=1;uint32_t now=0,lastSample=0,observationAt=0,pendingDuration=0;
bool observing=false,stopRelease=false,frameOverflow=false,releasePending=false,screenDirty=false,health=true;
int mask=1;const int STEP[]={16,27};MotionPlan motion;std::string reason,serialLine;
uint32_t millis(){return now;}uint32_t micros(){return now*1000;}
int digitalRead(int){return button;}void digitalWrite(int,int v){if(v==HIGH)writesHigh++;}
void delayMicroseconds(int){}void sample(){lastSample=now;}bool healthy(){return health;}
void finish(const char*r,bool=false){reason=r;motion.stop();observing=false;}
void pollButton(){}void shortPress(uint32_t){}void screen(){}void command(std::string){}
struct SerialStub{int available(){return 0;}char read(){return 0;}}Serial;
'''+function(source,'loop')+'''
void reset(){motion.start(0,0,100,10000);now=100;lastSample=0;button=1;health=true;writesHigh=0;reason="";stage=1;}
int main(){
 reset();button=0;loop();assert(!motion.active);assert(writesHigh==0);assert(reason=="operator_stop");
 reset();health=false;loop();assert(!motion.active);assert(writesHigh==0);assert(reason=="encoder_fault");
 reset();now=4000;loop();assert(!motion.active);assert(writesHigh==0);assert(reason=="motion_deadline");
 reset();motion.count=99;loop();assert(!motion.active);assert(writesHigh==1);assert(reason=="pulse_limit");
 reset();stage=7;motion.count=99;loop();assert(!motion.active);assert(reason=="stop_button_not_tested");
 reset();stage=8;motion.stop();observing=true;observationAt=now;button=0;loop();assert(!motion.active);assert(!observing);assert(writesHigh==0);assert(reason=="manual_saved_by_button");
 reset();stage=8;motion.stop();observing=true;observationAt=0;now=30000;loop();assert(!motion.active);assert(!observing);assert(writesHigh==0);assert(reason=="manual_time_complete");
 reset();stage=7;button=0;loop();assert(!motion.active);assert(reason=="button_stop_observed");
}
'''
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder);(p/'test.cpp').write_text(code)
            subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)
