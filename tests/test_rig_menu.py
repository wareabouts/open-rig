import pathlib, subprocess, tempfile, unittest

class RigMenuTests(unittest.TestCase):
 def test_gestures_stop_and_navigation(self):
  header=pathlib.Path('firmware/base_remote/RigMenu.h').resolve()
  code=f'#include "{header}"\n'+r'''
#include <cassert>
int main(){
 RigMenu m;unsigned t=100;
 auto tick=[&](bool down,unsigned dt,bool moving=false){t+=dt;auto event=m.tick(down,moving,t);m.apply(event);return event;};
 auto tap=[&](){tick(true,1);tick(true,21);tick(false,50);tick(false,21);};
 auto hold=[&](){tick(true,1);tick(true,21);assert(tick(true,700)==RigMenu::Select);
   assert(tick(true,1000)==RigMenu::None);tick(false,1);tick(false,21);tick(false,400);};
 auto back=[&](){tap();tick(false,100);tap();tick(false,400);};
 tap();assert(m.open&&!m.detail&&m.item==RigMenu::Teach);
 tick(false,321);assert(m.item==0&&!m.dirty); // no second advance
 assert(RigMenu::ItemCount==6);
 for(unsigned i=1;i<=6;i++){tap();assert(m.item==i%6&&!m.detail);tick(false,350);}
 back();assert(!m.open);
 hold();assert(m.open&&!m.detail);
 tap();tick(false,350);tap();assert(m.item==RigMenu::Network);
 hold();tap();assert(m.page==1);tick(false,350);tap();assert(m.page==2);tick(false,350);
 back();tap();assert(m.item==RigMenu::Smoothing);
 hold();assert(m.detail&&m.smoothing==1&&!m.dirty); // select the new highlight, don't change it
 hold();assert(m.smoothing==2&&m.dirty);
 back();assert(m.open&&!m.detail&&m.item==RigMenu::Smoothing);
 tick(false,31000);assert(!m.open);
 auto e=tick(true,1,true);assert(e==RigMenu::Stop);tick(true,21);tick(true,900);tick(false,1);tick(false,21);tick(false,400);assert(!m.open);
 // Teach uses a delayed single tap. A double must never start playback.
 m.teaching=true; m.open=m.detail=true;
 auto checkTap=[&](){tick(true,1);tick(true,21);tick(false,50);return tick(false,21);};
 assert(checkTap()==RigMenu::None);tick(false,100);assert(checkTap()==RigMenu::Back);
 assert(tick(false,400)==RigMenu::None);assert(checkTap()==RigMenu::None);
 assert(tick(false,321)==RigMenu::Next);tick(false,31000);assert(m.open);
 assert(checkTap()==RigMenu::None);m.teaching=false;
 assert(tick(false,321)==RigMenu::None); // cancelled by the app while tap was pending
 // Diagnostic details stay open while spinning a wheel; Back retains selection.
 m.open=true;m.item=RigMenu::Diagnostics;m.detail=false;
 hold();assert(m.detail&&!m.debugPage);tap();tick(false,350);
 assert(m.probe==RigMenu::Right);hold();assert(m.debugPage&&m.resetDelta);
 tick(false,90000);assert(m.open&&m.debugPage);
 m.resetDelta=false;hold();assert(m.resetDelta);
 back();assert(!m.debugPage&&m.detail&&m.probe==RigMenu::Right);
 back();assert(!m.detail&&m.item==RigMenu::Diagnostics);
 back();assert(!m.open);
 RigMenu led;led.open=true;
 assert(led.pulse(0)==255&&led.pulse(700)==0);
 // Debounce ignores a short glitch.
 RigMenu bounce;assert(bounce.tick(true,false,0)==RigMenu::None);assert(bounce.tick(false,false,5)==RigMenu::None);assert(bounce.tick(false,false,500)==RigMenu::None);
 // Unsigned time calculations tolerate wraparound.
 RigMenu wrap;wrap.tick(true,false,0xfffffff0);wrap.tick(true,false,10);assert(wrap.tick(true,false,711)==RigMenu::Select);
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True);subprocess.run([str(p/'test')],check=True)
