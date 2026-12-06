"""Compile the real OLED frame writer against a 50 kHz, 5 ms I2C bus."""
import pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class OledTests(unittest.TestCase):
 def test_screen_fits_bus_timeout_and_retries_failed_frame(self):
  screen='void screen(){oledHealthy=displayWriter.send(buses[1],displayAddress,oled.getBuffer());}'
  header=ROOT/'firmware/base_remote/OledFrameWriter.h'
  code='''
#include <cstdint>
#include <cstring>
#include <cassert>
#include <cstdio>
#include <algorithm>
struct Bus {
 unsigned hz=50000,wireUs=0;
 bool setClock(unsigned speed){hz=speed;return true;}
 int count=0,errors=0,failAt=-1,transactions=0,dataBytes=0;bool data=false;
 void beginTransmission(uint8_t){count=0;data=false;}
 size_t write(uint8_t v){if(!count)data=v==0x40;count++;return 1;}
 size_t write(const uint8_t*,size_t n){count+=n;return n;}
 uint8_t endTransmission(){transactions++;wireUs+=(count+1)*9000000/hz;if((count+1)*9*1000>hz*5||transactions==failAt){errors++;return 4;}if(data)dataBytes+=count-1;return 0;}
} buses[2];
struct OLED {
 uint8_t buffer[1024]={};
 void clearDisplay(){} void setTextColor(int){} void setTextWrap(bool){}
 void setTextSize(int){} void setCursor(int,int){} template<class T>void print(T){}
 uint8_t* getBuffer(){return buffer;}
 void display(){for(int o=0;o<1024;o+=127){buses[1].beginTransmission(0x3c);buses[1].write(0x40);buses[1].write(buffer+o,std::min(127,1024-o));buses[1].endTransmission();}}
} oled;
struct {bool holding=false,armed=false,calibrated=false;}drive;
struct {bool connected(){return true;} const char* address(){return "192.168.50.197";}}network;
bool displayReady=true,oledHealthy=false;uint8_t displayAddress=0x3c;
constexpr int SSD1306_WHITE=1;void stop(const char*){}
'''
  if header.exists():code+=f'\n#include "{header}"\nOledFrameWriter displayWriter;\n'
  code+=screen+'\nint main(){screen();assert(buses[1].errors==0);assert(buses[1].dataBytes==1024);'
  if header.exists():code+='''
  fprintf(stderr,"Full-screen bus time %u us\\n",buses[1].wireUs);assert(buses[1].wireUs<100000);
  screen();assert(buses[1].dataBytes==1024); // Unchanged frame sends no pixels.
  memset(oled.buffer,255,1024);int polls=0;assert(displayWriter.send(buses[1],displayAddress,oled.buffer,[&](){polls++;return true;}));assert(polls==64); // Encoders get a turn after every changed chunk.
  oled.buffer[0]=42;buses[1].failAt=buses[1].transactions+2;screen();assert(!oledHealthy&&displayWriter.hz()==50000&&buses[1].hz==50000);
  buses[1].failAt=-1;int before=buses[1].dataBytes;screen();assert(oledHealthy);assert(buses[1].dataBytes-before==1024);
  '''
  code+='}'
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
