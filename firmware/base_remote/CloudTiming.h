#pragma once
#include <atomic>
#include <stdint.h>
#include <string.h>

// One network worker updates each counter. The loop reads independent samples;
// no heap, shared String or lock is needed for inspection.
struct CloudDuration {
 std::atomic<uint32_t> last{0},peak{0},slow{0};
 void observe(uint32_t ms){last=ms;if(ms>650)++slow;if(ms>peak.load())peak=ms;}
};
struct CloudIoTiming {
 CloudDuration get,put,gap,reportGap;std::atomic<int> getCode{0},putCode{0};
 std::atomic<uint32_t> getErrors{0},putErrors{0};uint32_t lastGood=0,lastPut=0;bool haveGood=false,havePut=false;
 void read(uint32_t begin,uint32_t end,int code){
  get.observe(end-begin);getCode=code;
  if(code!=200){++getErrors;return;}
  if(haveGood)gap.observe(end-lastGood);lastGood=end;haveGood=true;
 }
 void write(uint32_t begin,uint32_t end,int code){
  put.observe(end-begin);putCode=code;
  if(code!=200&&code!=204){++putErrors;return;}
  if(havePut)reportGap.observe(end-lastPut);lastPut=end;havePut=true;
 }
};
struct CloudEnvelopeTiming {
 char session[25]={};uint32_t sequence=0;
 std::atomic<uint32_t> gaps{0},late{0};std::atomic<int32_t> lateAge{0};
 bool fresh(const char* id,uint32_t seq,int64_t age){
  bool same=!strcmp(session,id);
  if(same&&seq<=sequence)return false;
  if(same)gaps+=seq-sequence-1;
  else memcpy(session,id,25);
  sequence=seq;
  if(age < -1500 || age>=2000){
   ++late;lateAge=age>INT32_MAX?INT32_MAX:age<INT32_MIN?INT32_MIN:int32_t(age);return false;
  }
  return true;
 }
};
