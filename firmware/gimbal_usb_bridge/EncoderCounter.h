#pragma once
#include <cstdint>
// Never infer how many revolutions occurred across a missing/unhealthy sample.
struct EncoderCounter {
 int64_t count=0;uint16_t raw=0;uint32_t epoch=0,last=0;bool valid=false,seen=false;
 void update(uint16_t next,bool healthy,uint32_t now){
  if(!healthy){valid=false;return;}
  if(seen&&valid&&now-last<=200){int delta=int(next)-int(raw);if(delta>2048)delta-=4096;if(delta< -2048)delta+=4096;count+=delta;}
  else{if(seen)epoch++;count=next;}
  raw=next;last=now;seen=valid=true;
 }
};
