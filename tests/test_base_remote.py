import pathlib
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock
from usb_bridge_server import Bridge

class BaseRemoteTests(unittest.TestCase):
 def setUp(self):
  self.b=Bridge();self.b.stop_event.set();self.b.record=Mock();self.b.port=Mock();self.b.usb='connected'
  self.b.updated=self.b.browser_seen=time.monotonic()
  self.b.board=dict(firmware='base-remote-v1',armed=True,arm_id=10,hold_id=0,status_fresh=True,calibrated=False)
 def start(self,mode='left',gesture='g'):
  self.b.base_remote.action(dict(kind='start',mode=mode,gesture=gesture,arm_id=10))
 def test_teaching_rejects_drive_but_stop_cancels(self):
  self.b.board.update(teach_active=True,calibrated=True)
  with self.assertRaisesRegex(ValueError,'On-rig teaching'):self.start('drive')
  self.b.port.write.assert_not_called()
  self.b.base_remote.action(dict(kind='stop'))
  self.assertEqual(self.b.port.write.call_args.args[0],b'STOP\n')
 def test_requires_calibration_for_drive_but_allows_single_wheel_test(self):
  with self.assertRaises(ValueError):self.start('drive')
  self.start();self.assertIn(b'BSTART 10 1 2\n',[c.args[0] for c in self.b.port.write.call_args_list])
 def test_release_before_start_blocks_late_start(self):
  self.b.base_remote.action(dict(kind='end',gesture='g'))
  with self.assertRaises(ValueError):self.start()
  self.b.port.write.assert_not_called()
 def test_cross_wheel_test_command_ends_hold(self):
  self.start()
  with self.assertRaises(ValueError):self.b.base_remote.action(dict(kind='update',gesture='g',sequence=1,left=100,right=1))
  self.assertIsNone(self.b.base_remote.hold)
  self.assertEqual(self.b.port.write.call_args.args[0],b'BEND 10 1\n')
 def test_stale_status_and_changed_arm_reject(self):
  self.b.updated-=2
  with self.assertRaises(ValueError):self.start()
  self.b.updated=time.monotonic();self.b.board['arm_id']=11
  with self.assertRaises(ValueError):self.start()
 def test_expired_hold_ends_and_cannot_restart_same_gesture(self):
  self.start();self.b.base_remote.hold['updated']-=1;self.b.base_remote.watchdog()
  with self.assertRaises(ValueError):self.start()
 def test_configure_stops_before_saving_directions(self):
  p=dict(kind='configure',left=False,right=True,confirmed=True)
  self.b.base_remote.action(p)
  writes=[c.args[0] for c in self.b.port.write.call_args_list]
  self.assertEqual(writes[-2],b'STOP\n')
  self.assertEqual(self.b.port.write.call_args.args[0],b'BCONFIG 0 1 1\n')
 def test_enable_requires_capability_health_and_current_ticket(self):
  p=dict(kind='enable',enable_id=12)
  with self.assertRaises(ValueError):self.b.base_remote.action(p)
  self.b.board.update(armed=False,on_screen_enable=True,enable_id=12)
  self.b.base_remote.action(p);self.assertEqual(self.b.port.write.call_args.args[0],b'BENABLE 12\n')
  self.b.board['enable_id']=13
  with self.assertRaises(ValueError):self.b.base_remote.action(p)
  self.b.board.update(enable_id=12,status_fresh=False)
  with self.assertRaises(ValueError):self.b.base_remote.action(p)
 def test_rate_limit_uses_firmware_capability_and_keeps_legacy_limit(self):
  self.b.board['calibrated']=True;self.start('drive')
  with self.assertRaises(ValueError):self.b.base_remote.action(dict(kind='update',gesture='g',sequence=1,left=1000,right=1000))
  self.b.board['max_step_rate']=10000;self.start('drive','new')
  self.b.base_remote.action(dict(kind='update',gesture='new',sequence=1,left=10000,right=-10000))
  self.assertEqual(self.b.port.write.call_args.args[0],b'B 10 2 1 10000 -10000\n')
  with self.assertRaises(ValueError):self.b.base_remote.action(dict(kind='update',gesture='new',sequence=2,left=10001,right=0))
 def test_smoothing_negotiated_per_hold_and_only_explicit_release_coasts(self):
  self.b.board.update(calibrated=True,rc_smoothing=True)
  self.b.base_remote.action(dict(kind='start',mode='drive',gesture='smooth',arm_id=10,start_ms=500,release_ms=300,speed=2000))
  self.assertEqual(self.b.port.write.call_args.args[0],b'BSTART 10 1 1 500 300 2000\n')
  self.b.base_remote.action(dict(kind='end',gesture='smooth',smooth=True))
  self.assertEqual(self.b.port.write.call_args.args[0],b'BRELEASE 10 1\n')
  self.b.base_remote.action(dict(kind='start',mode='drive',gesture='again',arm_id=10,start_ms=500,release_ms=300,speed=2000))
  self.b.base_remote.hold['updated']-=1;self.b.base_remote.watchdog()
  self.assertEqual(self.b.port.write.call_args.args[0],b'BEND 10 2\n')
 def test_smoothing_invalid_parameters_do_not_start_hold(self):
  self.b.board.update(calibrated=True,rc_smoothing=True)
  for bad in [-1,2001,True,1.5]:
   with self.assertRaises(ValueError):self.b.base_remote.action(dict(kind='start',mode='drive',gesture='bad',arm_id=10,start_ms=bad,release_ms=300,speed=2000))
  self.assertIsNone(self.b.base_remote.hold)
 def test_actual_firmware_lease_replay_bounds_and_timeout(self):
  header=pathlib.Path('firmware/base_remote/DriveLease.h').resolve()
  code=f'#include "{header}"\n#include <cassert>\n'+'''
int main(){DriveLease d;
 assert(!d.start(1,1,2,0));d.arm(1);assert(!d.start(1,1,1,0));
 assert(d.start(1,1,2,0));assert(d.update(1,1,1,100,0,50));
 assert(!d.update(1,1,1,100,0,100));d.end(1,1);assert(!d.update(1,1,2,100,0,100));assert(!d.start(1,1,2,100));
 assert(d.start(1,2,3,100));assert(!d.update(1,2,1,1,100,150));assert(!d.armed);
 d.arm(2);assert(!d.start(1,3,2,200));assert(d.start(2,1,2,200));assert(!d.update(2,1,1,100,0,600));assert(!d.armed);
 d.arm(3);d.calibrated=true;assert(d.start(3,1,1,0));assert(d.update(3,1,1,-10000,10000,10));assert(!d.update(3,1,2,10001,0,20));assert(!d.armed);
}
'''
  self.compile_run(code)
 def compile_run(self,code):
  with tempfile.TemporaryDirectory() as folder:
   p=pathlib.Path(folder);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
 def test_serial_noise_cannot_interrupt_wifi_or_become_command_suffix(self):
  header=pathlib.Path('firmware/base_remote/SerialCommandBuffer.h').resolve()
  self.compile_run(f'#include "{header}"\n#include <cassert>\n#include <cstring>\n#include <initializer_list>\n'+r'''
int main(){
 SerialCommandBuffer p;
 assert(p.feed('\n',false)==SerialCommandBuffer::None);
 assert(p.feed('\r',false)==SerialCommandBuffer::None);
 assert(p.feed('\n',false)==SerialCommandBuffer::None);
 for(const char* bad: {"","x","{}","123","SITE!","HEARTBEAT?"})assert(!p.claimsUsb(bad));
 for(const char* ok: {"SITE","HEARTBEAT"})assert(p.claimsUsb(ok));
 assert(p.allowDuringCloud("STOP")&&p.allowDuringCloud("HELLO"));
 assert(!p.allowDuringCloud("BLOG")&&!p.allowDuringCloud("B 1 2 3 4 5")&&!p.allowDuringCloud("garbage"));
 for(int i=0;i<10000;i++)assert(p.feed(char(i%256),true)==SerialCommandBuffer::None);
 for(char c: "HEARTBEAT")if(c)assert(p.feed(c,false)==SerialCommandBuffer::None);
 assert(p.feed('\n',false)==SerialCommandBuffer::Complete);assert(!strcmp(p.text,"HEARTBEAT"));
 for(int i=0;i<769;i++)p.feed('x',false);
 for(char c: "STOP")if(c)assert(p.feed(c,false)==SerialCommandBuffer::None);
 assert(p.feed('\n',false)==SerialCommandBuffer::None);
 for(char c: "STOP")if(c)p.feed(c,false);
 assert(p.feed('\n',false)==SerialCommandBuffer::Complete);assert(!strcmp(p.text,"STOP"));
}
''')
 def test_nonblocking_network_write_keeps_partial_frame_and_bounds_stalls(self):
  header=pathlib.Path('firmware/base_remote/PendingNetworkWrite.h').resolve()
  self.compile_run(f'#include "{header}"\n#include <cassert>\n#include <string>\n'+r'''
int main(){PendingNetworkWrite w;std::string received;
 assert(w.queue("abcdef",6,0));assert(!w.queue("other",5,0));
 assert(w.flush([&](const char* p,size_t n){received.append(p,2);return 2;},1));
 assert(w.pending());assert(w.flush([](const char*,size_t){errno=EAGAIN;return -1;},2));
 assert(w.flush([&](const char* p,size_t n){received.append(p,n);return int(n);},3));
 assert(received=="abcdef"&&!w.pending());
 assert(w.queue("x",1,10));assert(!w.flush([](const char*,size_t){return 1;},811));
 w.clear();assert(w.queue("x",1,0));assert(!w.flush([](const char*,size_t){errno=EPIPE;return -1;},1));
}
''')
 def test_wifi_writer_recovers_short_backpressure_but_bounds_dead_peer(self):
  header=pathlib.Path('firmware/base_remote/PendingNetworkWrite.h').resolve()
  self.compile_run(f'#include "{header}"\n#include <cassert>\n#include <string>\n'+r'''
int main(){PendingNetworkWrite w(2500);std::string received;
 assert(w.queue("abcdef",6,0));
 assert(w.flush([&](const char* p,size_t){received.append(p,2);return 2;},1));
 for(unsigned t: {100u,801u,1400u})
  assert(w.flush([](const char*,size_t){errno=EAGAIN;return -1;},t));
 assert(w.flush([&](const char* p,size_t n){received.append(p,n);return int(n);},1401));
 assert(received=="abcdef"&&!w.pending());
 assert(w.queue("blocked",7,2000));
 assert(!w.flush([](const char*,size_t){errno=EAGAIN;return -1;},4501));
 assert(w.lastError==ETIMEDOUT);
}
''')
 def test_stop_publishes_disabled_state_before_flash_write(self):
  s=pathlib.Path('firmware/base_remote/base_remote.ino').read_text()
  start=s.index('void stop(const char* why)')
  fn=s[start:s.index('\n}',start)+2]
  code=r'''
#include <cstdint>
#include <string>
#include <cassert>
using String=std::string;
struct Teach {bool cancelled=false;void cancel(const char*){cancelled=true;}} teach;
namespace CloudRemote {struct Input {bool pending=true;void invalidateHeadEnd(){pending=false;}} input;}
namespace GimbalRemote {bool stopped=false;void emergencyStop(){stopped=true;}}
struct Drive {bool armed=true,holding=true;uint32_t nonce=17,id=23;void stop(){armed=holding=false;nonce=0;id=0;}} drive;
bool releasePending=false;bool off=false,published=false;uint32_t stopCount=0,enableTicket=0,lastStopAt=0;String lastStop,problem;
void outputsOff(){off=true;}uint32_t millis(){return 100;}uint32_t esp_random(){return 123;}
void report(){assert(off&&teach.cancelled&&!drive.armed&&!drive.holding&&problem=="test");published=true;}
struct Recorder {void event(const char*,const char*,uint32_t,uint32_t session,uint32_t hold){assert(off&&published);assert(session==17&&hold==23);}} recorder;
'''+fn+'\nint main(){stop("test");assert(stopCount==1&&published&&GimbalRemote::stopped&&!CloudRemote::input.pending);}\n'
  self.compile_run(code)
 def test_actual_timer_stops_without_main_loop(self):
  s=pathlib.Path('firmware/base_remote/base_remote.ino').read_text();fn=s[s.index('void ARDUINO_ISR_ATTR timerTick'):s.index('\nvoid outputsOff')]
  code='''
#include <cstdint>
#include <cstdlib>
#include <cassert>
#define ARDUINO_ISR_ATTR
#define portENTER_CRITICAL_ISR(x)
#define portEXIT_CRITICAL_ISR(x)
const int LOW=0,HIGH=1,STEP[2]={27,16},DIR[2]={12,2},EN[2]={26,17};
int mux=0,pins[40]={},button=1,edges=0;bool forwardHigh[2]={false,false};
volatile uint32_t ticks=0,deadline=0;volatile int rates[2]={0,0};volatile bool running=false;volatile int trip=0;volatile int32_t pulses[2]={0,0};
int digitalRead(int){return button;}void digitalWrite(int pin,int v){if((pin==27||pin==16)&&v)edges++;pins[pin]=v;}
'''+fn+'''
int main(){
 running=true;rates[0]=rates[1]=200;deadline=8000;
 for(int i=0;i<1000;i++)timerTick();assert(edges>0);
 button=0;timerTick();assert(!running&&trip==1&&pins[26]==HIGH&&pins[17]==HIGH);
 int old=edges;for(int i=0;i<100;i++)timerTick();assert(edges==old);
 button=1;running=true;rates[0]=100;rates[1]=-100;trip=0;deadline=ticks+8000;
 for(int i=0;i<8001;i++)timerTick();assert(!running&&trip==2&&pins[26]==HIGH&&pins[17]==HIGH);
 old=edges;for(int i=0;i<1000;i++)timerTick();assert(edges==old);
 button=1;running=true;rates[0]=10000;rates[1]=0;trip=0;deadline=ticks+40000;pulses[0]=0;
 for(int i=0;i<20000;i++)timerTick();assert(pulses[0]>=9999&&pulses[0]<=10000);
 button=0;timerTick();assert(!running&&pins[26]==HIGH&&pins[17]==HIGH);

}
'''
  self.compile_run(code)
