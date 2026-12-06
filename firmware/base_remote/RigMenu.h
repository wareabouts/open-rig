#pragma once
#include <stdint.h>

// Idle-only navigation. A moving press is consumed through release, never a click.
class RigMenu {
 bool raw=false,down=false,consumed=false,pending=false,deferred=false;
 uint32_t changed=0,pressedAt=0,releasedAt=0,lastAction=0;
public:
 enum Event {None,Next,Select,Back,Stop};
 bool open=false,detail=false;
 uint8_t item=0,smoothing=1;
 enum Item {Teach,Gimbal,Network,Smoothing,Diagnostics,About,ItemCount};
 enum Probe {Left,Right,Display,Power,ProbeCount};
 uint8_t probe=Left,page=0,netPages=3;
 bool justTapped=false,gimbalReady=false;
 bool debugPage=false,resetDelta=false,dirty=false,teaching=false,connecting=false;
 uint32_t timeoutMs()const{return 30000;}
 Event tick(bool pressed,bool moving,uint32_t now){
  justTapped=false;
  if(pressed!=raw){raw=pressed;changed=now;}
  if(pressed&&moving&&!consumed){consumed=true;pending=false;open=detail=debugPage=false;return Stop;}
  if(now-changed>=20&&down!=raw){
   down=raw;lastAction=now;
   if(down){pressedAt=now;}
   else if(consumed){consumed=false;pending=false;}
   else if(pending&&now-releasedAt<=320){pending=false;return Back;}
   else {
    justTapped=true;pending=true;releasedAt=now;deferred=teaching;
    // Browsing only changes the highlight. In Teach a single tap can start
    // playback, so wait for the cancel gesture before dispatching it.
    if(!deferred)return Next;
   }
  }
  if(down&&!consumed&&now-pressedAt>=700){consumed=true;pending=false;lastAction=now;return Select;}
  if(!down&&pending&&now-releasedAt>320){pending=false;if(deferred&&teaching)return Next;}
  if((debugPage&&detail&&item==Diagnostics)||(connecting&&detail&&item==Gimbal))lastAction+=((now-lastAction)/1400)*1400;
  if(open&&!teaching&&!down&&now-lastAction>timeoutMs()){open=detail=false;}
  return None;
 }
 void apply(Event event){
  if(event==Stop){open=detail=false;return;}
  if(event==Back){if(debugPage)debugPage=false;else if(detail)detail=false;else open=false;return;}
  if(event!=Next&&event!=Select)return;
  if(!open){open=true;detail=debugPage=false;item=0;return;}
  if(event==Next){if(!detail)item=(item+1)%ItemCount;
   else if(item==Network)page=(page+1)%netPages;
   else if(item==Gimbal&&gimbalReady)page=(page+1)%3;
   else if(item==About)page^=1;
   else if(item==Diagnostics&&!debugPage)probe=(probe+1)%ProbeCount;
   return;}
  if(!detail){detail=true;page=0;probe=Left;return;}
  if(item==Diagnostics){debugPage=true;resetDelta=probe<=Right;return;}
  if(item==Smoothing){smoothing=(smoothing+1)%3;dirty=true;}
 }
 // Square the brightness envelope for a softer visual fade. Button and
 // cursor use the same phase. A press immediately emphasizes the selection.
 uint8_t pulse(uint32_t now)const{
  if(down)return 255;
  uint32_t phase=(now-lastAction)%1400;
  uint32_t level=phase<=700?700-phase:phase-700;
  return uint8_t((255*level*level+245000)/490000);
 }
 const char* title()const{
  const char* names[]={"Teach move","Gimbal","Wi-Fi","Smoothing","Diagnostics","About"};return names[item];
 }
 uint8_t contrast()const{return 207;}
};
