#pragma once
#include <stdint.h>
struct MotionPlan {
  bool active=false; uint32_t started=0,next=0,lastPulse=0,maxGapUs=0;
  uint16_t count=0,limit=0;uint32_t interval=10000,timeout=4000;
  void start(uint32_t ms,uint32_t us,uint16_t pulses,uint32_t period){
    active=true;started=ms;next=us+10000;lastPulse=0;maxGapUs=0;count=0;limit=pulses;interval=period;
    timeout=pulses*period/1000+2000;
  }
  // Caller checks stop/freshness BEFORE asking for a pulse. No catch-up bursts.
  bool expired(uint32_t ms)const{return active&&uint32_t(ms-started)>=timeout;}
  bool pulse(uint32_t us){
    if(!active||int32_t(us-next)<0)return false;
    if(lastPulse&&uint32_t(us-lastPulse)>maxGapUs)maxGapUs=us-lastPulse;
    lastPulse=us;next=us+interval;++count;return true;
  }
  bool finished()const{return active&&count>=limit;}
  void stop(){active=false;}
};
