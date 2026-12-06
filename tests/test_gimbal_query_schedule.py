import pathlib,subprocess,tempfile,unittest
class GimbalScheduleTests(unittest.TestCase):
 def test_queries_and_motion_never_share_write_burst(self):
  p=pathlib.Path('firmware/base_remote/GimbalQuerySchedule.h').resolve()
  code=f'#include "{p}"\n'+r'''
#include <cassert>
int main(){GimbalQuerySchedule q;unsigned motionAt=0,status=0,angle=0,motion=0,previous=0;
 for(unsigned now=1;now<=10000;now++){
  if(now-motionAt>=60&&q.available(now)){assert(now-previous>=20);q.sent(now);motionAt=previous=now;motion++;}
  int due=q.due(now,true,motionAt);if(due){assert(now-previous>=20);q.sent(now,due);previous=now;status+=due==57;angle+=due==84;}
 }
 assert(status>=4&&angle>=70&&motion==166);
 // A 4 ms write can finish after the outer loop timestamp. Query against
 // the actual clock then leave the next velocity packet 20 ms of headroom.
 q.sent(104);assert(!q.due(104,true,100));assert(!q.due(145,true,100));
 q.packetAt=0xfffffff0;assert(!q.available(0));assert(q.available(10));
}
'''
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);(root/'t.cpp').write_text(code);subprocess.run(['clang++','-std=c++17',str(root/'t.cpp'),'-o',str(root/'t')],check=True);subprocess.run([str(root/'t')],check=True)
