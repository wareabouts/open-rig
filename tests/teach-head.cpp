// Simulated plant. Its signed velocity mapping follows the October direction
// measurements. Physical tracking accuracy still requires a camera-mounted run.
#include "../firmware/base_remote/TeachPlayback.h"
#include <cassert>
#include <initializer_list>
int main(){
 {
  TeachPlayback rec;
  auto at=[](int pan){return Aim{true,pan,0,0,0};};
  assert(rec.begin(0,0,0,true,at(0)));
  rec.mark(40,40,at(900));
  assert(rec.state==rec.Recording && rec.stops==2 && rec.poses[1].aim.pan==900);
  rec.finish(80,80,at(1750));
  assert(rec.state==rec.Duration && rec.stops==3 && rec.wantsHead());
  assert(rec.plannedMs()>60000); // Wide aim changes receive real travel time.
  assert(TeachHead::delta(-1750,1750)==100); // Endpoint interpolation follows the shorter arc.

 }
 for(bool wide: {false,true}){
 TeachPlayback t;uint32_t now=200;double pan=1790,pitch=0,bank=0,l=0,r=0;
 auto aim=[&](){return Aim{true,TeachHead::delta(lround(pan),0),int(lround(bank)),0,int(lround(pitch))};};
 const Aim start=aim();
 assert(t.begin(0,0,now,true,start));
 pan+=(wide?900:35);pitch+=30;bank-=20;t.mark(0,0,aim());assert(t.stops==2);
 pan+=(wide?850:30);pitch-=10;bank+=10;l=-200;r=200;const Aim end=aim();
 t.finish(l,r,end);assert(t.state==t.Duration&&t.wantsHead());
 auto rewind=[&](){t.requestReturn();t.tick(++now,l,r,true,true,true,aim());now+=501;t.tick(now,l,r,true,true,false,aim());assert(t.state==t.Returning);};
 t.chooseDuration();rewind();
 auto run=[&](){
  bool signalled=false;
  for(unsigned i=0;i<20000&&t.moving();++i){
   pan-=t.head.pan*.02;pitch+=t.head.pitch*.02;bank+=t.head.bank*.02;
   l+=t.output[0]*t.ratio[0]*.02;r+=t.output[1]*t.ratio[1]*.02;
   now+=20;t.tick(now,lround(l),lround(r),true,true,false,aim());
   signalled|=(t.head.pan!=0||t.head.pitch!=0||t.head.bank!=0);
  }assert(signalled);
 };
 run();assert(t.state==t.Ready&&TeachHead::travel(start,aim())<=6);
 t.play(now,l,r,{});assert(t.state==t.Ready);
 t.play(now,l,r,aim());now+=20;t.tick(now,l,r,true,true,false,{});assert(t.moving()&&t.headPaused&&!t.output[0]&&!t.head.pan);
 run();assert(t.state==t.Done&&TeachHead::travel(end,aim())<=6);
 rewind();t.tick(++now,l,r,true,true,false,{},false);t.tick(now+3000,l,r,true,true,false,{},false);assert(t.state==t.Fault);
 t.state=t.Ready;l=r=0;pan=start.pan;pitch=start.pitch;bank=start.tilt;t.play(now,0,0,aim());t.tick(++now,0,0,true,true,false,aim(),true);assert(t.state==t.Fault);
 }
}
