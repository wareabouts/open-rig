import pathlib
import subprocess
import tempfile
import unittest
from tests.test_guided_button_timing import function

class ButtonLedTest(unittest.TestCase):
    def test_toggle_debounce_and_held_button(self):
        source=pathlib.Path('firmware/button_led_bench/button_led_bench.ino').read_text()
        code='''
#include <cstdint>
#include <cassert>
bool ledOn=false,raw=true,stable=true,armed=false,dirty=true;
uint32_t changed=0,presses=0,now=0;int level=1,out=0;
uint32_t millis(){return now;}int digitalRead(int){return level;}
constexpr int HIGH=1,LOW=0;void digitalWrite(int,int value){out=value;}
struct SerialStub {template<class...T>void printf(const char*,T...){}}Serial;
'''+function(source,'pollButton')+'''
void tick(int input,uint32_t ms){level=input;now=ms;pollButton();}
int main(){
 tick(1,20);tick(0,21);tick(0,40);assert(presses==1&&out==1);
 tick(0,500);assert(presses==1);tick(1,501);tick(1,520);tick(1,521);
 tick(0,522);tick(1,526);tick(1,550);assert(presses==1);
 tick(0,551);tick(0,570);assert(presses==2&&out==0);
 // Boot while held: no turn-on until a stable release and a new press.
 raw=stable=false;armed=false;presses=0;ledOn=false;changed=0;
 tick(0,1000);assert(presses==0);tick(1,1001);tick(1,1020);tick(1,1021);
 tick(0,1022);tick(0,1040);assert(presses==1&&out==1);
}
'''
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder);(p/'test.cpp').write_text(code)
            subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)
