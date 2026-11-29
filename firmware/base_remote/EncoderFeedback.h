#pragma once
#include <stdint.h>
// Short read gaps may use the last measurement for manual driving. Counts across
// a gap use the shortest wrapped delta, but are explicitly marked uncertain.
struct EncoderFeedback {
 static constexpr uint32_t graceMs=500;
 bool seen=false,latestOK=false,continuous=true;
 int previous=-1;int64_t count=0;
 uint32_t goodAt=0,sequence=0,errors=0;
 bool observe(uint32_t seq,uint32_t at,int raw,bool ok,uint32_t failed){
  if(seq==sequence)return false;sequence=seq;
  if(failed!=errors||!ok)continuous=false;
  errors=failed;latestOK=ok;
  if(ok){if(previous>=0)count+=(raw-previous+6144)%4096-2048;previous=raw;goodAt=at;seen=true;}
  return true;
 }
 bool usable(uint32_t now)const{return seen&&uint32_t(now-goodAt)<graceMs;}
 uint32_t age(uint32_t now)const{return seen?uint32_t(now-goodAt):UINT32_MAX;}
};
