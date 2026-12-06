#pragma once
#include <stdint.h>
#include <math.h>
// Pulse-rate ramp, independent of motor calibration. Stop always clears it.
class DriveRamp {
 float releaseFrom[2]={0,0};uint32_t releaseAt=0;
 int startMs=0,releaseMs=0,reference=200;bool legacy=true;
 static float toward(float value,float target,float amount){return value<target?fminf(value+amount,target):fmaxf(value-amount,target);}
public:
 float velocity[2]={0,0};bool releasing=false;
 static bool valid(int start,int release,int speed){return start>=0&&start<=2000&&release>=0&&release<=2000&&speed>=25&&speed<=10000;}
 void configure(int start,int release,int speed,bool old=false){startMs=start;releaseMs=release;reference=speed;legacy=old;releasing=false;}
 int releaseDuration()const{return releaseMs;}
 void referenceRate(int speed){if(speed>reference)reference=speed;}
 void clear(){velocity[0]=velocity[1]=0;releasing=false;}
 void release(uint32_t now){releaseAt=now;for(int i=0;i<2;i++)releaseFrom[i]=velocity[i];releasing=releaseMs>0&&(velocity[0]!=0||velocity[1]!=0);if(!releasing)clear();}
 void tick(uint32_t now,uint32_t elapsed,bool holding,int left,int right){
  if(releasing){
   uint32_t age=now-releaseAt;if(age>=uint32_t(releaseMs)){clear();return;}
   for(int i=0;i<2;i++)velocity[i]=releaseFrom[i]*(1.f-float(age)/releaseMs);
   return;
  }
  if(!holding){clear();return;}
  int target[2]={left,right};float dt=fminf(elapsed,20)/1000.f;
  for(int i=0;i<2;i++){
   float v=velocity[i],t=target[i],remaining=dt;
   if(legacy){velocity[i]=toward(v,t,400.f*dt);continue;}
   float up=startMs?reference*1000.f/startMs:0,down=releaseMs?reference*1000.f/releaseMs:0;
   // A reversal first brakes to zero, then accelerates in the new direction.
   if(v*t<0){float time=down?fabsf(v)/down:0;v=down?toward(v,0,down*remaining):0;remaining=fmaxf(0,remaining-time);}
   if(v*t>=0){bool slowing=fabsf(t)<fabsf(v);float rate=slowing?down:up;v=rate?toward(v,t,rate*remaining):t;}
   velocity[i]=v;
  }
 }
};
