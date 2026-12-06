import pathlib, subprocess, tempfile, unittest

class TeachPlaybackTests(unittest.TestCase):
 def test_return_play_cancel_and_failures(self):
  header=pathlib.Path('firmware/base_remote/TeachPlayback.h').resolve()
  code=f'#include "{header}"\n'+r'''
#include <cassert>
#include <cstdio>
int main(){
 TeachPlayback p;uint32_t now=100;double l=0,r=0;
 auto teach=[&](){
  assert(p.begin(0,0,now,true));l=r=0;
  for(int i=1;i<=40;i++){now+=50;l=-i*32;r=i*24;p.tick(now,llround(l),llround(r),true,true,false);}
  p.mark(llround(l),llround(r));assert(p.stops==2);
  for(int i=1;i<=20;i++){now+=50;l=-1280-i*16;r=960-i*24;p.tick(now,llround(l),llround(r),true,true,false);}
  p.finish(llround(l),llround(r));assert(p.state==TeachPlayback::Duration&&p.stops==3);
  p.chooseDuration();p.requestReturn();p.tick(++now,llround(l),llround(r),true,true,true);assert(!p.moving());
  now+=501;p.tick(now,llround(l),llround(r),true,true,false);assert(p.state==TeachPlayback::Returning);
 };
 auto run=[&](){
  int64_t measuredL=llround(l),measuredR=llround(r);
  for(unsigned n=0;n<30000&&p.moving();n++){
   l+=p.output[0]*p.ratio[0]*.009;r+=p.output[1]*p.ratio[1]*.011;now+=10;
   if(n%5==0){measuredL=llround(l);measuredR=llround(r);}
   p.tick(now,measuredL,measuredR,true,true,false);
   assert(abs(p.output[0])<=2400&&abs(p.output[1])<=2400);
  }
 };
 teach();run();if(p.state!=TeachPlayback::Ready)printf("return: %s %s\n",p.name(),p.message);assert(p.state==TeachPlayback::Ready);assert(fabs(l)<9&&fabs(r)<9);
 p.play(now,llround(l),llround(r));assert(p.state==TeachPlayback::Playing);run();assert(p.state==TeachPlayback::Done);assert(fabs(l+1600)<9&&fabs(r-480)<9);
 teach();p.tick(now+10,llround(l),llround(r),true,true,true);assert(p.state==TeachPlayback::Cancelled&&!p.output[0]&&!p.output[1]);
 teach();p.tick(now+10,llround(l),llround(r),false,true,false);assert(p.moving()&&!p.output[0]);p.tick(now+3010,llround(l),llround(r),false,true,false);assert(p.state==TeachPlayback::Fault);
 teach();p.tick(now+10,llround(l),llround(r),true,false,false);assert(p.state==TeachPlayback::Fault);
 teach();for(int i=0;i<2000&&p.moving();i++){now+=10;p.tick(now,llround(l),llround(r),true,true,false);}assert(p.state==TeachPlayback::Fault); // stalled motor
 teach();run();p.play(now,500,500);assert(p.state==TeachPlayback::Ready); // preserve path after a large displacement
 teach();run();l+=40;r-=30;p.play(now,llround(l),llround(r));assert(p.moving());run();assert(p.state==TeachPlayback::Done); // button/settling movement
 teach();p.tick(now+10,llround(l)+600,llround(r),true,true,false);assert(p.moving()); // transient tracking error
 teach();run();p.play(now,llround(l),llround(r));l+=2049;now+=32;p.tick(now,llround(l),llround(r),true,true,false);assert(p.moving());run();assert(p.state==TeachPlayback::Done); // boot 103: fresh feedback at 2049 counts
 p.begin(0,0,now,true);p.finish(0,0);assert(p.state==TeachPlayback::Recording); // cannot replay a single pose
 p.tick(now+50,2000,0,true,true,false);assert(p.state==TeachPlayback::Fault); // alias-prone push
 p.begin(0,0,now,true);p.tick(now+120001,0,0,true,true,false);assert(p.state==TeachPlayback::Fault);
 p.begin(0,0,now,true);p.tick(now+50,0,0,false,true,false);assert(p.state==TeachPlayback::Recording);p.tick(now+3050,0,0,false,true,false);assert(p.state==TeachPlayback::Fault);
 p.begin(0,0,now,true);for(int i=1;i<8;i++){p.mark(i*32,i*32);}assert(p.state==TeachPlayback::Duration&&p.stops==8);
 p.leave();assert(!p.owns());assert(!p.begin(0,0,now,false));assert(p.state==TeachPlayback::Fault);
 p.begin(0,0,now,true,{true,100,10,2});
 p.tick(now+50,500,400,true,true,false);assert(p.sampleCount()==1);
 p.mark(-100,100,{});assert(p.stops==1);p.mark(-100,100,{true,-100,20,2});p.finish(-200,200,{true,-300,50,1});
 assert(p.aimCount==3&&p.poses[1].aim.valid&&p.poses[2].aim.pan==-300);
 assert(p.sampleCount()==3&&p.seconds()==0);
 // Timer wrap must not end a short recording or delay a return indefinitely.
 now=0xfffffff0;p.begin(0,0,now,true);p.tick(50,-32,32,true,true,false);assert(p.state==TeachPlayback::Recording);
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)

 def test_wheel_acceleration_and_reversal(self):
  header=pathlib.Path('firmware/base_remote/PlaybackWheel.h').resolve()
  code=f'#include "{header}"\n#include <cassert>\n'+r"""
int main(){
 PlaybackWheel wheel;wheel.reset(0,0);int previous=0;float lastAcceleration=0;
 for(unsigned now=10;now<=5000;now+=10){
  float requested=now<1400?1800:now<3000?-1800:0;
  int rate=wheel.update(requested,0,1,10);
  float acceleration=(rate-previous)*100;
  assert(fabsf(acceleration)<=1700);
  assert(fabsf(acceleration-lastAcceleration)<=450);
  // The wheel can traverse the same encoder count again after reversing.
  int count=int(400*sin(now*.002));
  assert(!wheel.stalled(now,count));
  previous=rate;lastAcceleration=acceleration;
 }
 wheel.reset(5100,0);assert(wheel.update(0,0,1,10)==0);
}
"""
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)

 def test_brief_encoder_gap_retains_route(self):
  header=pathlib.Path('firmware/base_remote/TeachPlayback.h').resolve()
  code=f'#include "{header}"\n#include <cassert>\n'+r"""
int main(){
 TeachPlayback p;p.begin(0,0,100,true);p.mark(-100,100);p.finish(-200,200);
 p.chooseDuration();p.requestReturn();p.tick(200,-200,200,true,true,true);
 p.tick(701,-200,200,true,true,false);assert(p.moving());
 p.tick(951,-200,200,false,true,false);
 assert(p.moving()); // A brief read gap must not discard the move.
 assert(!p.output[0]&&!p.output[1]); // Never chase an old position.
 p.tick(1151,-200,200,true,true,false);assert(p.moving());
 p.tick(1201,-200,200,false,true,false);
 p.tick(4301,-200,200,false,true,false);assert(p.state==TeachPlayback::Fault);
}
"""
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)

 def test_continuous_whole_path_timing_and_gap_recovery(self):
  header=pathlib.Path('firmware/base_remote/TeachPlayback.h').resolve()
  code=f'#include "{header}"\n#include <cassert>\n'+r"""
int main(){
 for(unsigned smooth=0;smooth<3;smooth++)for(unsigned duration : {0u,3u,5u}){
  TeachPlayback p;p.smoothing=smooth;p.durationIndex=duration;uint32_t now=100;
  p.begin(0,0,now,true);
  for(int i=1;i<=80;i++){now+=50;p.tick(now,-i*40,i*40,true,true,false);if(i==40)p.mark(-i*40,i*40);}
  p.finish(-3200,3200);assert(p.state==TeachPlayback::Duration);
  assert(p.sampleCount()==3&&p.durationIndex==0);p.durationIndex=duration;
  p.state=TeachPlayback::Ready;double l=0,r=0;p.play(now,0,0);
  const uint32_t durationMs=p.totalMs,start=now;bool mid=false,gap=false;
  if(duration)assert(durationMs==p.seconds()*1000);
  for(int i=0;i<40000&&p.moving();i++){
   l+=p.output[0]*p.ratio[0]*.01;r+=p.output[1]*p.ratio[1]*.01;now+=10;
   bool healthy=!(now-start>durationMs/3&&now-start<durationMs/3+650);
   p.tick(now,llround(l),llround(r),healthy,true,false);
   if(!healthy){gap=true;assert(p.moving()&&!p.output[0]&&!p.output[1]);}
   if(p.elapsed>durationMs/2-30&&p.elapsed<durationMs/2+30){mid=true;assert(abs(p.output[0])>20&&abs(p.output[1])>20);}
   assert(abs(p.output[0])<=2400&&abs(p.output[1])<=2400);
  }
  assert(mid&&gap&&p.gaps==1&&p.recoveries==1);
  assert(p.state==TeachPlayback::Done&&fabs(l+3200)<9&&fabs(r-3200)<9);
  assert(now-start>=durationMs+600&&now-start<durationMs+2500);
 }
}
"""
  code=code.replace('#include <cassert>', '#include <cassert>\n#include <initializer_list>')
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)

 def test_firmware_entry_requires_confirmed_directions_and_timer(self):
  source=pathlib.Path('firmware/base_remote/base_remote.ino').read_text()
  fn=source[source.index('void beginTeach(){'):source.index('void screen(){')]
  header=pathlib.Path('firmware/base_remote/TeachPlayback.h').resolve()
  code=f'#include "{header}"\n#include <cassert>\n'+r"""
unsigned loggedStops=0,sampled=99;namespace GimbalRemote{bool headConnected(){return false;}bool headBlocked=false,playbackWriteFailed=false;Aim aim(){return {};}}
TeachPlayback teach;struct {bool calibrated=false;}drive;void* pulseTimer=nullptr;
struct {unsigned smoothing=1;}menu;int64_t counts[2]={0,0};bool sensorOK=true;uint32_t millis(){return 100;}
"""+fn+r"""
int main(){beginTeach();assert(teach.state==TeachPlayback::Fault);drive.calibrated=true;beginTeach();assert(teach.state==TeachPlayback::Fault);pulseTimer=&teach;beginTeach();assert(teach.state==TeachPlayback::Recording);sensorOK=false;beginTeach();assert(teach.state==TeachPlayback::Fault);}
"""
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)

 def test_actual_remote_stop_exits_teaching_and_menu(self):
  source=pathlib.Path('firmware/base_remote/base_remote.ino').read_text()
  branch=next(line.strip() for line in source.splitlines() if line.strip().startswith('if(s=="STOP")'))
  root=pathlib.Path('firmware/base_remote').resolve()
  code=f'#include "{root}/TeachPlayback.h"\n#include "{root}/RigMenu.h"\n#include <cassert>\n#include <string>\n'+r"""
TeachPlayback teach;RigMenu menu;bool stopped=false;
void stop(const char* why){stopped=true;teach.cancel(why);}
void command(std::string s){
"""+branch+r"""
}
int main(){teach.begin(0,0,100,true);menu.open=menu.detail=true;command("STOP");assert(stopped&&!teach.owns()&&!menu.open&&!menu.detail);}
"""
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
