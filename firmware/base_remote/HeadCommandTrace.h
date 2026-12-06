#pragma once
#include "StatusJson.h"
// Loop-owned diagnostic counters. BLE writes use write-without-response: success
// means NimBLE accepted the write. Only independent 0x84 readings describe motion.
struct HeadCommandTrace {
 enum Verb : uint32_t { Start=1, Update, End, Stop };
 enum Reason : uint32_t { Invalid=1, Disconnected, LinkBusy, FeedbackOld, HeartbeatOld,
                          AlreadyMoving, WrongHold, OldSequence, UpdateExpired, OutsideLimit,
                          ButtonDown, PulseComplete };
 uint32_t accepted[4]={},okId=0,okSeq=0,okVerb=0,okAt=0;
 uint32_t rejects=0,badId=0,badSeq=0,badVerb=0,badReason=0,badAt=0;
 uint32_t marks[5]={}; // USB: latest hold, start, first BLE motion write, end, first BLE zero after end
 uint32_t nonzeroWrites=0,zeroWrites=0,writeFails=0,lastWrite=0;
 uint32_t watchdogCount=0,watchdogReason=0,watchdogAt=0;
 void acceptedCmd(Verb v,uint32_t id,uint32_t seq,uint32_t now){
  if(v==Start){marks[0]=id;marks[1]=now;marks[2]=marks[3]=marks[4]=0;}
  if(v==End&&id==marks[0])marks[3]=now;
  ++accepted[v-1];okVerb=v;okId=id;okSeq=seq;okAt=now;
 }
 void rejected(Verb v,Reason r,uint32_t id,uint32_t seq,uint32_t now){
  ++rejects;badVerb=v;badReason=r;badId=id;badSeq=seq;badAt=now;
 }
 void submitted(bool success,bool nonzero,uint32_t now){
  if(!success)++writeFails;else if(nonzero)++nonzeroWrites;else ++zeroWrites;
  if(success&&marks[0]){
   if(nonzero&&!marks[2]&&!marks[3])marks[2]=now;
   if(!nonzero&&marks[3]&&!marks[4])marks[4]=now;
  }
  lastWrite=now;
 }
 void stopped(Reason r,uint32_t now){++watchdogCount;watchdogReason=r;watchdogAt=now;}
 void append(StatusJson& j)const{
  // Leave room for existing signed-LAN framing even at uint32 maxima. If the
  // ordinary report has unusually long errors, omit only this optional group.
  if(j.remaining()<400)return;
  const uint32_t ok[]={accepted[0],accepted[1],accepted[2],accepted[3],okVerb,okId,okSeq,okAt};
  const uint32_t bad[]={rejects,badVerb,badReason,badId,badSeq,badAt};
  const uint32_t tx[]={nonzeroWrites,zeroWrites,writeFails,lastWrite};
  const uint32_t wd[]={watchdogCount,watchdogReason,watchdogAt};
  j.uints("head_ok",ok);j.uints("head_rej",bad);j.uints("head_ble",tx);j.uints("head_stop",wd);
 }
};
