import pathlib
import subprocess
import tempfile
import unittest
from tests.test_guided_button_timing import function

class FollowupLoopTests(unittest.TestCase):
    def test_actual_loop_stop_and_fault_ordering(self):
        source=pathlib.Path('firmware/stop_push_followup/stop_push_followup.ino').read_text()
        header=pathlib.Path('firmware/powered_guided_bench/MotionPlan.h').resolve()
        code='''
#include <cassert>
#include <string>
#include "'''+str(header)+'''"
constexpr int LOW=0,HIGH=1;int button=1,writesHigh=0,stage=1;uint32_t now=0,lastSample=0,observationAt=0,pendingDuration=0;
bool locked=false,storageReady=true,observing=false,stopRelease=false,frameOverflow=false,releasePending=false,screenDirty=false,health=true;
int mask=1;const int STEP[]={16,27};MotionPlan motion;std::string reason,serialLine;
uint32_t millis(){return now;}uint32_t micros(){return now*1000;}
int digitalRead(int){return button;}void digitalWrite(int pin,int v){if(pin!=25&&v==HIGH)writesHigh++;}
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

    def test_manual_movement_span_rejects_jitter_and_handles_wrap(self):
        source=pathlib.Path('firmware/stop_push_followup/stop_push_followup.ino').read_text()
        block=source[source.index(' int travel[2]'):source.index(' retryStep=false;',source.index(' int travel[2]'))]
        code='''
#include <algorithm>
#include <cstdlib>
#include <cassert>
using std::min;using std::max;
struct Frame {int raw[2];};Frame frames[640];int frameCount=600;
bool moved(){
'''+block+'''
 return high[0]-low[0]>=32&&high[1]-low[1]>=32;
}
int main(){
 for(int i=0;i<600;i++)frames[i]={{100+(i%2),200+(i%2)}};
 assert(!moved());
 for(int i=0;i<600;i++)frames[i]={{(4000+i)%4096,(100-i+4096)%4096}};
 assert(moved());
 for(int i=0;i<600;i++)frames[i].raw[1]=100;
 assert(!moved());
}
'''
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder);(p/'test.cpp').write_text(code)
            subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)
