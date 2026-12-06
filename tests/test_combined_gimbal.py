import pathlib, subprocess, tempfile, unittest

class CombinedGimbalTests(unittest.TestCase):
 def test_actual_joystick_command_guards_and_release(self):
  source=pathlib.Path('firmware/base_remote/GimbalRemote.h').read_text()
  commands=source[source.index('  unsigned long id=0, sequence=0;'):source.index('  if(!strcmp(text,"PAN_LEFT")')]
  header=pathlib.Path('firmware/base_remote/VelocityRamp.h').resolve()
  sketch=(header.parent/'base_remote.ino').read_text()
  sync=next(line for line in sketch.splitlines() if line.startswith('void noteHeartbeat('))
  self.assertIn('noteHeartbeat(millis());if(usb)',sketch)
  self.assertIn('){noteHeartbeat(millis());return;}',sketch)
  sync=sync.replace('GimbalRemote::heartbeat','heartbeat')
  code=f'#include "{header}"\n#include "{header.parent / "HeadCommandTrace.h"}"\n#include "{header.parent / "CloudInput.h"}"\n'+r'''
#include <atomic>
#include <cstdio>
#include <cstdint>
#include <cassert>
uint32_t clockMs=100;uint32_t millis(){return clockMs;}
enum {READY};std::atomic<int> phase(READY);std::atomic<bool> workerBusy(false);
std::atomic<const char*> errorText("");bool disconnectPending=false,status=true,moving=false,releasing=false;
uint32_t heartbeat=100,holdId=0,holdSequence=0,holdUpdate=0;int speed=0,tiltSpeed=0,stopsLeft=0;
HeadCommandTrace trace;constexpr int MAX_JOYSTICK_SPEED=480;VelocityRamp ramp;
bool freshStatus(){return status;}void report(){}void stopMotion(){moving=releasing=false;holdId=0;speed=tiltSpeed=0;stopsLeft=5;}
void handle(const char* text){
'''+commands+r'''
}
uint32_t lastHeartbeat=0;
'''+sync+r'''
int main(){
 handle("JSTART 1 600 300 20");assert(holdId==1);
 handle("J 1 1 10 -10");assert(moving&&speed==10&&tiltSpeed==-10);
 handle("J 1 1 20 0");assert(speed==10 && trace.badReason==HeadCommandTrace::OldSequence && trace.badSeq==1 && trace.badId==1); // Duplicate sequence cannot alter target.
 handle("JEND 2");assert(holdId==1); // Other gesture cannot end this hold.
 ramp.pan=10;handle("JEND 1");assert(!holdId&&releasing && trace.okVerb==HeadCommandTrace::End && trace.okId==1 && trace.okSeq==1);
 stopMotion();stopsLeft=0;clockMs=200;heartbeat=200;
 handle("JSTART 2 0 0 20");handle("J 2 1 20 20");assert(!holdId&&stopsLeft==5);
 stopsLeft=0;handle("JSTART 3 0 0 20");clockMs=601;handle("J 3 1 5 0");assert(!holdId);
 stopsLeft=0;heartbeat=601;status=false;handle("JSTART 4 0 0 20");assert(!holdId);
 status=true;workerBusy=true;handle("JSTART 5 0 0 20");assert(!holdId);
 workerBusy=false;disconnectPending=true;handle("JSTART 6 0 0 20");assert(!holdId);
 assert(trace.badReason==HeadCommandTrace::LinkBusy && trace.rejects==7 && trace.accepted[0]==3 && trace.accepted[1]==1);
 trace.submitted(true,true,602);trace.submitted(true,false,603);trace.submitted(false,true,604);
 assert(trace.nonzeroWrites==1 && trace.zeroWrites==1 && trace.writeFails==1 && trace.lastWrite==604);
 char buf[4096];StatusJson report(buf,sizeof(buf));trace.append(report);assert(report.finish() && strstr(buf,"head_ble"));
 char small[385];StatusJson shortReport(small,sizeof(small));shortReport.boolean("gimbal_moving",false);trace.append(shortReport);
 assert(shortReport.finish() && !strstr(small,"head_ble") && strstr(small,"gimbal_moving"));
 // Exact threshold with every counter saturated still leaves space for the
 // ten-digit signed-LAN sequence, separators, SHA-256 and trailing newline.
 char full[4096],pad[3689];memset(pad,'x',sizeof(pad)-1);pad[sizeof(pad)-1]=0;
 StatusJson big(full,sizeof(full));big.text("p",pad);assert(big.remaining()==401);
 for(auto& n:trace.accepted)n=UINT32_MAX;
 trace.okId=trace.okSeq=trace.okAt=trace.rejects=trace.badId=trace.badSeq=trace.badAt=UINT32_MAX;
 trace.nonzeroWrites=trace.zeroWrites=trace.writeFails=trace.lastWrite=trace.watchdogCount=trace.watchdogAt=UINT32_MAX;
 trace.append(big);assert(big.finish() && strstr(full,"head_stop") && big.remaining()>=78);
 // Exercise the real cloud event loop and JSTART guard in the same frame.
 stopMotion();stopsLeft=0;disconnectPending=false;heartbeat=1;clockMs=2500;
 handle("JSTART 20 0 0 20");assert(!holdId&&trace.badReason==HeadCommandTrace::HeartbeatOld);
 CloudInput in;CloudFrame f;f.seq=1;strcpy(f.session,"123456789012345678901234");
 strcpy(f.events,"1,2480,SESSION|2,2481,HEARTBEAT|3,2482,JSTART 20 0 0 40|4,2483,J 20 1 24 0");
 in.consume(f,clockMs,false,[](const char* msg){if(!strcmp(msg,"HEARTBEAT"))noteHeartbeat(millis());else handle(msg);});
 assert(holdId==20&&speed==24&&heartbeat==2500&&lastHeartbeat==2500);
 trace.submitted(false,true,2510);assert(!trace.marks[2]);trace.submitted(true,true,2530);
 clockMs=2600;handle("JEND 99");assert(!trace.marks[3]);handle("JEND 20");
 trace.submitted(false,false,2650);assert(!trace.marks[4]);trace.submitted(true,false,2700);
 trace.submitted(true,false,2750);assert(trace.marks[0]==20&&trace.marks[1]==2500&&trace.marks[2]==2530&&trace.marks[3]==2600&&trace.marks[4]==2700);
}
'''
  with tempfile.TemporaryDirectory() as directory:
   p=pathlib.Path(directory);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
 def test_partition_preserves_persistent_data(self):
  rows={v[0].strip():[x.strip() for x in v] for line in pathlib.Path('firmware/base_remote/partitions.csv').read_text().splitlines() if not line.startswith('#') and (v:=line.split(','))}
  self.assertEqual(rows['nvs'][3:5],['0x9000','0x5000'])
  self.assertEqual(rows['spiffs'][3:5],['0x290000','0x160000'])
  self.assertEqual(int(rows['app0'][3],16)+int(rows['app0'][4],16),int(rows['spiffs'][3],16))
