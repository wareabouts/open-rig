import pathlib, tempfile, subprocess, unittest
class CloudTests(unittest.TestCase):
 def test_stale_input_replay_cancel_and_local_priority(self):
  header=pathlib.Path('firmware/base_remote/CloudInput.h').resolve()
  code=f'#include "{header}"\n'+r"""
#include <cassert>
#include <vector>
#include <string>
int main(){CloudInput in;CloudFrame f;std::vector<std::string> seen;
 auto apply=[&](const char* data,unsigned now,bool local=false){
   ++f.seq;strcpy(f.events,data);in.consume(f,now,local,[&](const char* c){seen.push_back(c);});};
 strcpy(f.session,"123456789012345678901234");
 apply("1,300,SESSION|2,301,HEARTBEAT|3,302,BSTART 3 1 1|4,303,JSTART 2 20 20 50",310);
 assert(in.owns&&seen.size()==3);
 apply("4,303,JSTART 2 20 20 50|5,303,WIFI secret|6,303,BLOG|7,303,BATCAL 1|8,303,BCONFIG 1 1 1|9,304,B 3 1 1 10 30",315);
 assert(seen.size()==4&&seen.back()=="B 3 1 1 10 30");
 apply("10,303,B 3 1 2 10 30|11,1030,JSTOP",1040);assert(seen.size()==5&&seen.back()=="JSTOP");
 in.expire(1800);assert(!in.owns);apply("12,1810,SESSION|13,1810,HEARTBEAT",1815);assert(!in.owns&&seen.size()==5);
 f.session[0]='a';apply("1,1900,SESSION|2,1901,HEARTBEAT",1905);assert(in.owns&&seen.size()==6);
 apply("3,1906,CONNECT",1910,true);assert(!in.owns&&seen.size()==6);
 f.session[0]='b';apply("1,2000,SESSION",2000);in.expire(2950,true);assert(in.owns);
 apply("2,2010,JSTART 3 10 10 20|3,2950,PRESENT",2960);assert(in.owns&&seen.size()==6);
 assert(in.lateEvents==2&&in.lastLateAge==950); // two distinct expired rows, never resent slots
 in.expire(6500,true);assert(in.owns); // a quiet session can ride out one HTTPS stall
 apply("4,5820,PRESENT|5,5820,JSTART 3 10 10 20",6500);
 assert(in.owns&&in.seen==6500&&in.slowPresence==1&&in.lateEvents==3&&seen.size()==6);
 in.expire(6800,false);apply("6,6000,PRESENT",6900); // active or recently active, no grace
 assert(in.seen==6500&&in.lateEvents==4);
 in.expire(14501,true);assert(!in.owns);
 f.session[0]='c';apply("1,7000,SESSION",7000);in.expire(7200,false);
 in.expire(7750,true);assert(!in.owns);
 f.session[0]='d';apply("1,8000,SESSION|2,8000,JSTART 4 0 0 40",8000);in.expire(8020,false);
 apply("3,8050,JEND 4",8050);in.headEnded(0,3);in.expire(8080,false,false);
 apply("4,8100,PRESENT",8100);in.expire(8120,true,true);
 assert(in.owns&&in.idleReservation&&in.settledHeadCount==1);
 in.expire(9500,true);assert(in.owns); // owner rides out a quiet gap after its own completed release
 apply("5,9530,JSTART 5 0 0 40",9530);in.expire(9540,false);
 in.expire(10231,true,true);assert(!in.owns); // no release on this new gesture
 f.session[0]='e';apply("1,11000,SESSION",11000);in.expire(11030,false);in.headEnded(0,0);
 in.expire(11701,true,false);assert(!in.owns); // no stop confirmation / watchdog release
 f.session[0]='f';apply("1,12000,SESSION",12000);in.expire(12030,false);in.headEnded(0,0);
 in.expire(12701,true,true);assert(!in.owns); // confirmation past the 700ms deadline cannot resurrect ownership
}
"""
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
