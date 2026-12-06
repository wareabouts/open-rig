#pragma once
#include <stdint.h>
// Let a receiver prove the datagram path before reducing TCP redundancy.
// A firewall that drops UDP should see only occasional probes after startup.
struct LocalReportSchedule {
 uint32_t opened=0,ackAt=0;bool enabled=false,confirmed=false;
 void begin(uint32_t now){enabled=true;confirmed=false;opened=now;}
 void acknowledge(uint32_t now){if(enabled){confirmed=true;ackAt=now;}}
 bool recent(uint32_t now)const{return confirmed&&uint32_t(now-ackAt)<1800;}
 bool trial(uint32_t now)const{return enabled&&uint32_t(now-opened)<1000;}
 unsigned tcpInterval(uint32_t now,bool packed)const{
  if(recent(now))return 750;
  if(trial(now))return 300;
  return packed?90:200;
 }
 unsigned udpInterval(uint32_t now)const{return recent(now)||trial(now)?90:900;}
};
