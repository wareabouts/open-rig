import pathlib,subprocess,tempfile,unittest
class GimbalFeedbackTests(unittest.TestCase):
 def test_validated_angles_keep_connection_fresh_but_bad_frames_do_not(self):
  source=pathlib.Path('firmware/base_remote/GimbalRemote.h').read_text()
  parser=source[source.index('static void discard'):source.index('static bool submit')]
  fresh=source[source.index('static bool freshStatus()'):source.index('\n\nstatic void report()')]
  code=f'#include "{pathlib.Path("firmware/base_remote/HeadAngleHistory.h").resolve()}"\n'+r'''
#include <atomic>
#include <cstdint>
#include <cstring>
#include <cassert>
using NimBLERemoteCharacteristic=int;
uint32_t now=100;uint32_t millis(){return now;}
std::atomic<uint32_t> lastStatus(0),lastFeedback(0),replies(0),angleAt(0);
std::atomic<unsigned> mode(0);std::atomic<int> encoderPan(0),encoderTilt(0),encoderRoll(0),pitch(0);std::atomic<bool> headBlocked(true);
uint8_t rx[1024];size_t used=0;HeadAngleHistory history;int historyLock;
void portENTER_CRITICAL(int*){}void portEXIT_CRITICAL(int*){}
'''+parser+fresh+r'''
int main(){
 assert(!freshStatus());uint8_t frame[20]={0xaa,0x55,18,0,0,0x84};frame[19]=0xff;
 for(int i=2;i<18;i++)frame[18]+=frame[i];
 notify(nullptr,frame,7,false);assert(!freshStatus());notify(nullptr,frame+7,13,false);
 assert(freshStatus());assert(lastStatus==0);assert(angleAt==100&&headBlocked);
 uint8_t angle[36]={0xaa,0x55,34,0,0,0x84,0xff,0xf6};angle[35]=0xff;
 auto sendAngle=[&](){angle[34]=0;for(int i=2;i<34;i++)angle[34]+=angle[i];notify(nullptr,angle,36,false);};
 sendAngle();assert(!headBlocked&&pitch==-10);
 angle[27]=1;sendAngle();assert(headBlocked);angle[27]=0;angle[28]=1;sendAngle();assert(headBlocked);
 now=7001;assert(!freshStatus());frame[18]++;auto count=history.count;notify(nullptr,frame,20,false);assert(!freshStatus()&&history.count==count);
 frame[18]--;notify(nullptr,frame,20,false);assert(freshStatus());
 uint8_t status[24]={0xaa,0x55,22,0,0,0x57};status[20]=4;status[23]=0xff;
 for(int i=2;i<22;i++)status[22]+=status[i];now=8000;notify(nullptr,status,24,false);
 assert(freshStatus()&&mode==4&&replies==1&&lastStatus==8000);
 for(unsigned i=0;i<20;i++)history.record(0xffffffffu-19+i,-32768);
 char b[400]="{}";size_t n=history.append(b,2,sizeof(b));assert(n==strlen(b)&&n<345);
 assert(strstr(b,"[[4294967280,-32768]")&&strstr(b,"[4294967295,-32768]]}"));
 char shortBuf[22]="{}";assert(history.append(shortBuf,2,sizeof(shortBuf))==2&&!strcmp(shortBuf,"{}"));
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'t.cpp').write_text(code);subprocess.run(['clang++','-std=c++17',str(p/'t.cpp'),'-o',str(p/'t')],check=True);subprocess.run([str(p/'t')],check=True)

 def test_wire_commands_apply_measured_axis_signs_and_stop_all_three(self):
  root=pathlib.Path('firmware/base_remote').resolve()
  source=(root/'GimbalRemote.h').read_text()
  writer=source[source.index('static bool pan('):source.index('enum LocalAction')]
  code=f'#include "{root}/TeachHead.h"\n#include "{root}/HeadCommandTrace.h"\n'+r'''
#include <cassert>
#include <cstring>
HeadCommandTrace trace;uint32_t millis(){return 200;}bool writeOK=true;
uint8_t sent[14]; bool submit(uint8_t* p,size_t n){assert(n==sizeof(sent));memcpy(sent,p,n);return writeOK;}
'''+writer+r'''
int main(){
 auto o=TeachHead::follow({25,12,-7},{true,0,0,0,0});assert(pan(o.pan,o.pitch,o.bank));
 assert(sent[5]==0x67&&sent[6]==255&&sent[7]==206&&sent[8]==0&&sent[9]==24&&sent[10]==255&&sent[11]==242);
 uint8_t sum=0;for(int i=2;i<12;++i)sum+=sent[i];assert(sent[12]==sum);
 assert(pan(0));for(int i=6;i<12;++i)assert(sent[i]==0);
 writeOK=false;assert(!pan(20));assert(trace.nonzeroWrites==1&&trace.zeroWrites==1&&trace.writeFails==1);
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'t.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'t.cpp'),'-o',str(p/'t')],check=True)
   subprocess.run([str(p/'t')],check=True)
