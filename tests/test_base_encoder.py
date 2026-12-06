import pathlib,subprocess,tempfile,unittest

class EncoderTests(unittest.TestCase):
 def run_cpp(self,code):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
 def test_real_sample_tolerates_gap_recovers_counts_and_stops_only_on_stale_feedback(self):
  source=pathlib.Path('firmware/base_remote/base_remote.ino').read_text()
  fn=source[source.index('void sample(){'):source.index('\nvoid report(){')]
  header=pathlib.Path('firmware/base_remote/EncoderFeedback.h').resolve()
  code=f'#include "{header}"\n'+r'''
#include <cassert>
#include <string>
#include <cstdio>
uint32_t now=100;uint32_t millis(){return now;}uint32_t sampled=0;
bool sensorOK=false,ioWorkerOK=true,oledHealthy=true;
int rawAngle[2],magnet[2];int64_t counts[2]={0,0};EncoderFeedback feedback[2];
struct Wheel{int raw=0,magnet=32;uint32_t at=100,sequence=1,errors=0;bool ok=true;uint32_t errorAt=150;uint8_t errorKind=1;};
struct State{Wheel wheel[2];bool oledOK=true;uint8_t phase=1;uint32_t phaseAt=200;} ioState;
struct IO{State value;State snapshot(){return value;}}sensorIo;
struct {bool armed=true;uint32_t nonce=1,id=2;}drive;
struct {bool active=false;bool owns(){return active;}}teach;
int stops=0,notes=0;void stop(const char*){stops++;drive.armed=false;}
struct {void note(const char*,const char*,uint32_t,uint32_t,uint32_t){notes++;}}recorder;
'''+fn+r'''
int main(){
 sensorIo.value.wheel[0].raw=4090;sample();assert(sensorOK);
 now=150;sensorIo.value.wheel[0]={-1,-1,150,2,1,false};sample();assert(sensorOK&&stops==0&&notes==1);
 now=200;sensorIo.value.wheel[0]={8,32,200,3,1,true};sensorIo.value.wheel[1]={0,32,200,2,0,true};sample();
 assert(sensorOK&&stops==0&&notes==2&&counts[0]==14&&!feedback[0].continuous);
 // A blocked worker cannot refresh its timestamps: control detects the stale copy.
 now=699;sample();assert(sensorOK&&stops==0);
 now=700;teach.active=true;sample();assert(!sensorOK&&stops==0);
 teach.active=false;sample();assert(!sensorOK&&stops==1);
 now=750;sensorIo.value.wheel[0]={18,32,750,4,1,true};sensorIo.value.wheel[1]={0,32,750,3,0,true};sample();
 assert(sensorOK&&stops==1&&counts[0]==24); // Feedback recovery does not resume an old hold.
}
'''
  self.run_cpp(code)
 def test_unknown_and_missed_failed_samples_do_not_claim_position_continuity(self):
  header=pathlib.Path('firmware/base_remote/EncoderFeedback.h').resolve()
  self.run_cpp(f'#include "{header}"\n#include <cassert>\n'+r'''
int main(){EncoderFeedback f;assert(!f.usable(0));
 f.observe(1,100,100,true,0);assert(f.usable(100)&&f.continuous);
 f.observe(3,200,120,true,1);assert(!f.continuous&&f.count==20); // Reader skipped an intermediate failed sample.
 assert(f.usable(699)&&!f.usable(700));
 f.observe(4,750,130,false,2);assert(f.count==20&&!f.usable(750));
 f.observe(5,800,140,true,2);assert(f.count==40&&f.usable(800));
}
''')
