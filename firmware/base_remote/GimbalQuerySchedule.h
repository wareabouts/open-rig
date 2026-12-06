#pragma once
#include <stdint.h>
struct GimbalQuerySchedule {
 uint32_t packetAt=0,statusAt=0,angleAt=0;
 bool available(uint32_t now)const{return uint32_t(now-packetAt)>=20;}
 // Status has priority; never place two characteristic writes in one BLE burst.
 int due(uint32_t now,bool velocityActive=false,uint32_t velocityAt=0)const{
  // A query must also leave the next velocity/zero packet its full 20 ms slot.
  if(!available(now)||(velocityActive&&uint32_t(now-velocityAt)>40))return 0;if(uint32_t(now-statusAt)>=2000)return 57;if(uint32_t(now-angleAt)>=(velocityActive?120u:250u))return 84;return 0;}
 void sent(uint32_t now,int kind=0){packetAt=now;if(kind==57)statusAt=now;if(kind==84)angleAt=now;}
};
