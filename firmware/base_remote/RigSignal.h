#pragma once
#include <stdint.h>

// One envelope drives the lamp, OLED activity mark and edit highlight.
namespace RigSignal {
enum Mode {Idle, Ready, Joining, Linking, Browse, Record, Move, Fault};
inline Mode choose(bool moving,bool fault,bool recording,bool menu,bool wifiPage,bool linkPage,
                   bool joining,bool linking,bool armed){
 if(moving)return Move;
 if(fault)return Fault;
 if(recording)return Record;
 if(linking&&(!menu||linkPage))return Linking;
 if(joining&&(!menu||wifiPage))return Joining;
 if(menu)return Browse;
 return armed?Ready:Idle;
}
inline uint8_t duty(Mode m,uint32_t t,uint8_t cursor){
 switch(m){
 case Move:return t%800<400?255:0;
 case Fault:return t%2000<200||(t%2000>=400&&t%2000<600)?255:0;
 case Record:return t%2000<220?0:220;
 case Browse:return cursor;
 case Joining:case Linking:return t%1700<165||(t%1700>=510&&t%1700<805)?145:0;
 case Ready:return 110;
 default:{
  uint32_t x=t%4000;x=x>2000?4000-x:x;
  return 4+96*x*x/4000000;
 }
 }
}
inline const char* name(Mode m){
 const char* names[]={"Idle","Ready","Joining Wi-Fi","Gimbal link","Menu","Recording","Moving","Fault"};
 return names[m];
}
}
