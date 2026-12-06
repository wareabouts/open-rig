#pragma once
#include <stdio.h>
#include <string.h>
#include "RigMenu.h"
#include "RigSignal.h"
#include "RigQr.h"

struct RigScreen {
 int batteryPercent=-1;
 bool armed=false,holding=false,calibrated=false;
 char address[40]={};
 bool wifiConnected=false,gimbalConnected=false,siteConnected=false;
 bool menu=false,detail=false,teaching=false,cursorOn=true;
 uint8_t menuItem=0,contrast=207;
 bool debugPage=false;
 uint8_t probe=0;
 RigSignal::Mode signal=RigSignal::Idle;
 uint8_t level=0;
 bool qrPage=false,duration=false,beginReturn=false;
 int bar=-1,selection=-1;
 bool highlightName=false;
 const char *tap=nullptr,*hold=nullptr,*back="Back"; // static strings only
 char lines[3][22]={};
};

namespace RigDisplay {
 // Monochrome glyphs drawn for this panel. A two-pixel gutter keeps the
 // disconnected slash distinct from the underlying symbol.
 template<class Panel> void status(Panel& p,int x,int symbol,bool connected){
  static const uint16_t bits[3][13]={
   {0,0x03f8,0x0ffe,0x1803,0,0x01f0,0x060c,0x0404,0x00e0,0x0110,0,0x00e0,0x0040},
   {0x0040,0x0040,0x01f0,0x0248,0x0404,0x0444,0x1eeF,0x0444,0x0404,0x0248,0x01f0,0x0040,0x0040},
   {0,0,0x071c,0x0ffe,0x0dfe,0x18f7,0x1def,0x1fff,0x1fff,0x1c07,0x1803,0,0}
  };
  for(int y=0;y<13;y++)for(int col=0;col<13;col++){
   int diagonal=col+y-12;
   bool lit=(bits[symbol][y]&(0x1000u>>col))!=0;
   if(!connected&&diagonal>=-2&&diagonal<=2)lit=diagonal==0;
   if(lit)p.drawPixel(x+col,y+1,1);
  }
 }
 template<class Panel> void label(Panel& p,int x,int y,const char* value){
  p.setCursor(x,y);p.print(value);
 }
 template<class Panel> void battery(Panel& p,int percent,bool wide=false){
  const int x=wide?13:2,y=18,w=wide?99:85,h=24;
  p.drawRoundRect(x,y,w,h,4,1);p.fillRect(x+w,y+8,3,8,1);
  if(percent<0){label(p,x+(w-60)/2,y+8,"no battery");return;}
  char value[6]="--";
  if(percent>=0&&percent<=100)snprintf(value,sizeof(value),"%d%%",percent);
  p.setTextSize(2);
  label(p,x+(w-int(strlen(value))*12+2)/2,y+5,value);
  if(percent>0&&percent<=100)p.fillRect(x+2,y+2,(w-4)*percent/100,h-4,2); // XOR text over fill
  p.setTextSize(1);
 }
 template<class Panel> void gestures(Panel& p,const char* tap,const char* hold,const char* back){
  p.drawFastHLine(2,52,124,1);
  const char* labels[]={tap,hold,back};
  const int widths[]={7,14,13};
  int used=0,n=0;
  for(int i=0;i<3;i++)if(labels[i]){used+=widths[i]+6*int(strlen(labels[i]));n++;}
  int gap=n>1?(126-used)/(n-1):0;
  int x=n==1?(128-used)/2:1;
  for(int i=0;i<3;i++){
   if(!labels[i])continue;
   p.fillRect(x,57,i==1?12:5,5,1);
   if(i==2)p.fillRect(x+6,57,5,5,1);
   label(p,x+widths[i],56,labels[i]);
   x+=widths[i]+6*int(strlen(labels[i]))+gap;
  }
 }
 template<class Panel> void qr(Panel& p,bool large){
  int scale=large?2:1,margin=large?7:4,x=large?64:94,y=large?0:16;
  int side=25*scale+2*margin;
  p.fillRect(x,y,side,side,1);
  for(int r=0;r<25;r++)for(int c=0;c<25;c++)
   if(rigQr[r]&(1u<<(24-c)))p.fillRect(x+margin+c*scale,y+margin+r*scale,scale,scale,0);
 }
 template<class Panel> void duration(Panel& p,const RigScreen& s){
  p.fillRect(2,18,5,5,1);label(p,10,17,"Next");label(p,72,17,"Total");
  p.drawRoundRect(1,28,54,19,4,1);
  label(p,28-3*int(strlen(s.lines[1])),34,s.lines[1]);
  if(s.cursorOn)p.fillRoundRect(2,29,52,17,3,2);
  label(p,59,34,"->");label(p,73,34,s.lines[2]);
  gestures(p,nullptr,s.hold,s.back);
 }
 template<class Panel> void grid(Panel& p,const RigScreen& s){
  const char* names[]={"Teach","Gimbal","Wi-Fi","Smoothing","Diagnostics","About"};
  const char* checks[]={"Left wheel","Right wheel","Display","Power"};
  bool checksMenu=s.detail;
  int rows=checksMenu?2:3;
  if(checksMenu)label(p,2,17,"Diagnostics");
  for(int i=0;i<(checksMenu?int(RigMenu::ProbeCount):int(RigMenu::ItemCount));i++){
   int x=i<rows?1:(checksMenu?77:56),y=(checksMenu?29:19)+11*(i%rows);
   bool selected=i==(checksMenu?s.probe:s.menuItem);
   int width=i<rows?(checksMenu?75:54):127-x;
   if(selected)p.fillRect(x,y-1,width,10,1);
   p.setTextColor(selected?0:1);label(p,x+2,y,checksMenu?checks[i]:names[i]);p.setTextColor(1);
  }
  gestures(p,"Next","Select","Back");
 }
}

template<class Panel> void renderRigScreen(Panel& p,const RigScreen& s){
 using namespace RigDisplay;
 p.clearDisplay();p.setTextColor(1);p.setTextWrap(false);p.setTextSize(1);
 label(p,2,4,"OPENRIG");
 if(s.qrPage){
  qr(p,true);label(p,3,22,"Scan for");label(p,3,33,"OpenRig");
  p.fillRect(3,54,5,5,1);label(p,11,53,"About");return;
 }
 p.drawFastHLine(49,7,18,1);
 status(p,73,0,s.wifiConnected);status(p,93,1,s.gimbalConnected);status(p,113,2,s.siteConnected);
 if(!s.menu){
  battery(p,s.batteryPercent,s.siteConnected);
  if(!s.siteConnected)qr(p,false);
  int shift=s.siteConnected?18:0;
  const char* message=s.signal==RigSignal::Idle||s.signal==RigSignal::Ready?
    (s.armed&&s.batteryPercent>=0?"Ready":s.wifiConnected?"Wi-Fi connected":"Wi-Fi offline"):
    s.signal==RigSignal::Fault?"See Diagnostics":RigSignal::name(s.signal);
  label(p,shift+(92-int(strlen(message))*6)/2,45,message);
  p.fillRect(shift+30,57,5,5,1);label(p,shift+38,56,s.signal==RigSignal::Move?"STOP":"Menu");
 }else if(!s.detail||(s.menuItem==RigMenu::Diagnostics&&!s.debugPage))grid(p,s);
 else if(s.duration)duration(p,s);
 else if(s.beginReturn){
  label(p,1,18,s.lines[0]);label(p,1,29,s.lines[1]);
  p.fillRect(2,41,5,5,1);p.fillRect(8,41,5,5,1);label(p,16,40,"Exit");
  gestures(p,nullptr,s.hold,nullptr);
 }
 else{
  label(p,1,18,s.lines[0]);label(p,1,29,s.lines[1]);
  if(s.bar<0)label(p,1,40,s.lines[2]);
  else{
   p.drawRoundRect(2,40,124,9,2,1);
   if(s.bar>0)p.fillRect(4,42,120*(s.bar>100?100:s.bar)/100,5,1);
  }
  if(s.highlightName)p.fillRect(0,28,128,*s.lines[2]?21:10,2);
  if(s.selection>=0)p.fillRect(0,17+s.selection*11,128,10,2);
  gestures(p,s.tap,s.hold,s.back);
 }
}
