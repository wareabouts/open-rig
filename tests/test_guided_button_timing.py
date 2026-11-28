"""Exercise firmware button polling during the real display transfer loop."""
import re
import pathlib
import subprocess
import tempfile
import unittest

SOURCE=pathlib.Path('firmware/usb_guided_bench/usb_guided_bench.ino')
def function(source,name):
    start=re.search(r'^(?:void|bool) '+name+r'\([^;]*?\)\s*\{', source,re.M).start()
    brace=source.index('{',start);depth=1;end=brace+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]

class ButtonTimingTest(unittest.TestCase):
    def check_press(self, duration, expected):
        source=SOURCE.read_text()
        code=r'''
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <cassert>
uint32_t clockUs=0, changedAt=0,pressedAt=0;
bool rawButton=true,stableButton=true,buttonArmed=false,displayDirty=false;
int downs=0,ups=0,advances=0;
uint32_t millis(){return clockUs/1000;}
int digitalRead(int){return !(millis()>=60 && millis()<140);}
void event(const char* type,const char*){if(!strcmp(type,"button_down"))downs++;if(!strcmp(type,"button_up"))ups++;}
void advance(bool){advances++;}
void pollButton();
uint8_t oledAddress=60;
struct Bus {int bytes=0;void beginTransmission(int){bytes=1;}void write(int){bytes++;}void write(const uint8_t*,size_t n){bytes+=n;}int endTransmission(){clockUs+=bytes*180;return 0;}} leftBus;
struct Display{uint8_t buffer[1024]={};uint8_t* getBuffer(){return buffer;}}oled;
'''.replace('millis()<140',f'millis()<{60+duration}')+function(source,'bool showBuffer'.split()[-1])+'\n'+function(source,'pollButton')+r'''
int main(){pollButton();showBuffer();while(millis()<350){clockUs+=1000;pollButton();}assert(downs==1);assert(ups==1);assert(advances==1);}
'''
        code=code.replace('downs==1',f'downs=={expected}').replace('ups==1',f'ups=={expected}').replace('advances==1',f'advances=={expected}')
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder);(p/'test.cpp').write_text(code)
            subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True)
            result=subprocess.run([str(p/'test')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_80ms_press_inside_oled_transfer(self):self.check_press(80,1)
    def test_30ms_press_inside_oled_transfer(self):self.check_press(30,1)
    def test_5ms_bounce_is_rejected(self):self.check_press(5,0)
