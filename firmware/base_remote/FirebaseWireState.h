#pragma once
#include <stdint.h>
#include <string.h>

// One RTDB v5 connection. Only a fresh push on the acknowledged subscription
// may reach CloudInput. Each connection establishes its own motion-time fence.
struct FirebaseWireState {
 enum Stage : uint8_t { Hello,Auth,Listen,FirstReport,Ready };
 Stage stage=Hello;
 uint32_t nextId=3,pending=0,fence=0,start=0,sent=0,ackedAt=0;
 bool hello(){if(stage!=Hello)return false;stage=Auth;return true;}
 bool ack(uint32_t id,bool ok,uint32_t now){
  if(!ok)return false;
  if(stage==Auth&&id==1){stage=Listen;return true;}
  if(stage==Listen&&id==2){stage=FirstReport;return true;}
  if(!pending||id!=pending)return false;
  pending=0;ackedAt=now;if(stage==FirstReport){stage=Ready;fence=now;}
  return true;
 }
 bool canSend()const{return stage>=FirstReport&&!pending;}
 uint32_t report(uint32_t now){if(!canSend())return 0;pending=nextId++;sent=now;return pending;}
 bool accepts()const{return stage==Ready;}
 static constexpr uint32_t ackSoft=2500,ackQuiet=4500,ackWithInput=8000;
 bool ackLate(uint32_t now)const{return pending&&uint32_t(now-sent)>ackSoft;}
 bool expired(uint32_t now,bool freshInbound=false)const{
  if(stage!=Ready&&uint32_t(now-start)>6000)return true;
  return pending&&uint32_t(now-sent)>(stage==Ready&&freshInbound?ackWithInput:ackQuiet);
 }
};

// Sanitized metadata for the frame that ended a socket. No string payloads,
// paths, IDs, tokens, or server error text are retained.
struct FirebaseFrameInfo {
 uint32_t stage=0,sub=0,opcode=0,fin=0,length=0,layer=0,action=0,version=0,ack=0,path=0;
 static uint32_t samePath(const char* incoming,const char* expected){
  if(!incoming||!*incoming)return 0;
  if(!strcmp(incoming,expected))return 1;
  if(expected[0]=='/'&&!strcmp(incoming,expected+1))return 2;
  if(!strcmp(incoming,"/"))return 3;
  return 4;
 }
};
