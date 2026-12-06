"""Check the firmware renderer against the OLED's 128 x 64 pixel bounds."""
import pathlib
import subprocess
import tempfile
import unittest


class RigDisplayTests(unittest.TestCase):
    def test_text_and_icons_fit_and_menu_advances_are_small(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        code = r'''
#include "RigPages.h"
#include "StationBook.h"
#include <cassert>
#include <string>
#include <vector>
struct Panel {
  int x,y,size;
  std::vector<std::string> labels;
  uint8_t marks[1024]={};
  void clearDisplay(){labels.clear();memset(marks,0,sizeof marks);}
  void setCursor(int a,int b){x=a;y=b;}
  void setTextSize(int s){size=s;}
  void setTextColor(int){} void setTextWrap(bool wrap){assert(!wrap);}
  void print(const char* s){
    labels.emplace_back(s);
    if(*s)bounds(x,y,(6*strlen(s)-1)*size,7*size);
  }
  void bounds(int a,int b,int w,int h){assert(a>=0&&b>=0&&a+w<=128&&b+h<=64);}
  void drawPixel(int a,int b,int){bounds(a,b,1,1);}
  void drawFastHLine(int a,int b,int w,int){bounds(a,b,w,1);}
  void drawRoundRect(int a,int b,int w,int h,int,int){bounds(a,b,w,h);}
  void fillRoundRect(int a,int b,int w,int h,int,int){bounds(a,b,w,h);}
  void fillRect(int a,int b,int w,int h,int){
    bounds(a,b,w,h);
    for(int i=a;i<a+w;i++)for(int j=b;j<b+h;j++)
      marks[127-i+(63-j)/8*128]|=1<<((63-j)%8);
  }
};
int main(){
  StationBook book;
  for(auto name:{"one","two","three","four"}) assert(book.add(name,"password","abc"));
  book.use(3); assert(!strcmp(book.entries[0].name,"one"));
  book.add("five","password","abc"); book.add("four","newpass","def");
  assert(book.valid()&&book.count==4&&!strcmp(book.entries[0].pass,"newpass"));
  assert(!strcmp(book.entries[2].name,"one")&&!strcmp(book.key,"def"));
  Panel panel;RigScreen s;
  for(int n=-1;n<=100;n++){
    s.batteryPercent=n;s.wifiConnected=n&1;s.gimbalConnected=n&2;s.siteConnected=n&4;
    renderRigScreen(panel,s);
    assert(panel.labels[1]==(n<0?"no battery":std::to_string(n)+"%"));
    assert(panel.labels.back()=="Menu");
  }
  s.menu=true;renderRigScreen(panel,s);
  for(int i=1;i<=RigMenu::ItemCount;i++){
    auto before=panel;s.menuItem=i%RigMenu::ItemCount;renderRigScreen(panel,s);
    assert(panel.labels==before.labels);
    int changed=0;
    for(int j=0;j<1024;j+=16)if(memcmp(before.marks+j,panel.marks+j,16))changed++;
    assert(changed>0&&changed<=25);
  }
  s.detail=true;strcpy(s.lines[0],"Diagnostics");
  for(int i=1;i<=2;i++)memset(s.lines[i],'X',21);
  renderRigScreen(panel,s);
  for(int i=0;i<RigMenu::ProbeCount;i++){
   s.menuItem=RigMenu::Diagnostics;s.probe=i;
   renderRigScreen(panel,s);
  }
  {
   using namespace RigSignal;
   assert(choose(true,true,true,true,true,true,true,true,true)==Move);
   assert(choose(false,false,false,true,false,false,true,false,true)==Browse);
   assert(choose(false,false,false,true,true,false,true,false,true)==Joining);
   for(int i=0;i<=int(Fault);i++){
    RigScreen r;r.signal=Mode(i);
    for(int t=0;t<4000;t+=50){
     r.level=duty(r.signal,t,128);
     if(r.signal==Move)assert(r.level==(t%800<400?255:0));
     renderRigScreen(panel,r);
    }
   }
   for(int page=0;page<3;page++)for(int mode=0;mode<4;mode++){
    RigScreen r;r.menu=r.detail=true;r.menuItem=RigMenu::Network;r.wifiConnected=mode==1;
    strcpy(r.address,"255.255.255.255");
    RigPages::network(r,page,mode?"abcdefghijklmnopqrstuvwxyz123456":"","aa:bb:cc:dd:ee:ff",mode==2?20000:0,201);
    renderRigScreen(panel,r);
    if(page==1&&mode)assert(strlen(r.lines[1])+strlen(r.lines[2])==32);
   }
   RigScreen r;r.qrPage=true;renderRigScreen(panel,r);
  }
  RigPages::EncoderProbe probe;s.debugPage=true;s.probe=0;
  probe.render(s,true,true,4094,4094,0,0);
  probe.render(s,false,true,2,4098,0,0);
  assert(std::string(s.lines[2])=="Change +4");
  probe.render(s,false,false,-1,4098,1,1);
  assert(std::string(s.lines[1])=="Read failed");
  probe.render(s,false,true,3,4099,1,0);
  assert(std::string(s.lines[2])=="Gap - zero to retry");
  probe.render(s,true,true,3,4099,1,0);
  assert(std::string(s.lines[2])=="Change +0");
  renderRigScreen(panel,s);
  {
   TeachPlayback rec;rec.begin(0,0,0,true,Aim{true,0,0,0,0});
   rec.mark(100,100,Aim{true,500,0,0,0});
   RigScreen mark;mark.menu=mark.detail=true;RigPages::teach(mark,rec);renderRigScreen(panel,mark);
   assert(rec.stops==2 && std::string(mark.tap)=="Save" && std::string(mark.hold)=="Finish");

  }
  TeachPlayback t;t.begin(0,0,0,true);
  for(int state=0;state<=TeachPlayback::Fault;state++){
   for(unsigned pct:{0,37,100}){
    s=RigScreen{};s.menu=s.detail=true;
    t.state=TeachPlayback::State(state);t.totalMs=1000;t.elapsed=pct*10;
    RigPages::teach(s,t);renderRigScreen(panel,s);
    if(t.moving())assert(s.bar==(state==TeachPlayback::Returning?100-pct:pct)&&std::string(s.tap)=="STOP"&&!s.back);
   }
  }
  for(auto phase:{GimbalDeadline::Search,GimbalDeadline::Link,GimbalDeadline::Verify}){
   unsigned start=UINT32_MAX-10,limit=GimbalDeadline::budget(phase);
   for(unsigned elapsed:{0u,limit/2,limit,limit+15}){
    s=RigScreen{};s.menu=s.detail=true;
    auto remaining=GimbalDeadline::remaining(phase,start,start+elapsed);
    RigPages::connecting(s,phase,remaining);
    assert(s.bar==(elapsed==0?100:elapsed<limit?50:0));
    renderRigScreen(panel,s);
   }
  }
}
'''
        with tempfile.TemporaryDirectory() as d:
            source = pathlib.Path(d) / 'check.cpp'
            source.write_text(code)
            binary = source.with_suffix('')
            subprocess.run(['clang++', '-std=c++17', '-I', str(root/'firmware/base_remote'),
                            str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
