#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>
// One replaceable snapshot, never a backlog. The clock comes from the last
// rig report observed by the browser. A new boot invalidates all older input.
struct CloudFrame {char session[25]={};char events[851]={};uint32_t seq=0,minTick=0;bool fenced=false;};
struct CloudInput {
 char session[25]={};uint32_t seq=0,event=0,seen=0;bool owns=false,inhibited=false;
 // A quiet session is only a reservation. Any active or recently active
 // gesture still uses the original deadline, even if a wheel watchdog fired first.
 static constexpr uint32_t idleLeaseMs=8000,activeLeaseMs=700;
 uint32_t lastActive=0,lateEvents=0,slowPresence=0;int32_t lastLateAge=0;
 bool recentlyActive=false,idleReservation=false,headEndPending=false;
 uint32_t headEndWriteFailures=0,headEndWatchdogs=0,settledHeadCount=0,lastSettledHead=0;
 void headEnded(uint32_t failures,uint32_t watchdogs){headEndPending=true;headEndWriteFailures=failures;headEndWatchdogs=watchdogs;}
 void invalidateHeadEnd(){headEndPending=false;}
 void expire(uint32_t now,bool idle=false,bool headSettled=false){
  if(!owns)return;
  if(!idle){lastActive=now;recentlyActive=true;}
  if(idle&&headSettled&&headEndPending&&uint32_t(now-seen)<=activeLeaseMs){
   recentlyActive=false;headEndPending=false;++settledHeadCount;lastSettledHead=now;
  }
  if(recentlyActive&&uint32_t(now-lastActive)>3500)recentlyActive=false;
  idleReservation=idle&&!recentlyActive;
  if(uint32_t(now-seen)>(idleReservation?idleLeaseMs:activeLeaseMs))yield();
 }
 void yield(){invalidateHeadEnd();owns=false;inhibited=true;idleReservation=false;}
 static bool allowed(const char* s){
  if(!strcmp(s,"PAN_LEFT")||!strcmp(s,"PAN_RIGHT")||!strcmp(s,"STOP")||!strcmp(s,"JSTOP")||!strcmp(s,"CONNECT")||!strcmp(s,"DISCONNECT")||!strcmp(s,"HEARTBEAT"))return true;
  const char* names[]={"BSTART ","B ","BEND ","BRELEASE ","JSTART ","J ","JEND "};
  for(const auto prefix:names)if(!strncmp(s,prefix,strlen(prefix))){
    const char* p=s+strlen(prefix);if(!*p)return false;
    for(;*p;p++)if(*p!=' '&&*p!='-'&&(*p<'0'||*p>'9'))return false;
    return true;
  }return false;
 }
 template<class Dispatch> void consume(CloudFrame& f,uint32_t now,bool local,Dispatch issue){
  if(!f.seq||strlen(f.session)!=24)return;
  bool same=!strcmp(session,f.session);
  if(!same){invalidateHeadEnd();if(owns)issue("CLOUD_RELEASE");strcpy(session,f.session);seq=event=0;owns=false;inhibited=false;recentlyActive=false;idleReservation=false;}
  if(f.seq<=seq)return;
  seq=f.seq;
  if(local){yield();return;}
  // A fresh neutral CONNECTED event explicitly opens a new operator session.
  char* next=nullptr;
  for(char* row=strtok_r(f.events,"|",&next);row;row=strtok_r(nullptr,"|",&next)){
   unsigned order,tick;int offset=0;
   if(sscanf(row,"%u,%u,%n",&order,&tick,&offset)!=2||!offset||order<=event)continue;
   event=order;int32_t age=int32_t(now-tick);const char* cmd=row+offset;
   if(f.fenced&&int32_t(tick-f.minTick)<0)continue;
   if(age < -100 || age > 650){
    // Only neutral presence from the *existing* idle owner can renew late.
    // Never dispatch a stale gesture, heartbeat, session claim, or gimbal action.
    if(owns&&idleReservation&&age>650&&age<2000&&!strcmp(cmd,"PRESENT")){++slowPresence;seen=now;}
    else{++lateEvents;lastLateAge=age;}
    continue;
   }
   if(!strcmp(cmd,"SESSION")&&!inhibited){owns=true;seen=now;continue;}
   if(!owns)continue;
   if(!strcmp(cmd,"BYE")){issue("CLOUD_RELEASE");yield();return;}
   if(!strcmp(cmd,"PRESENT")){seen=now;continue;}
   if(!allowed(cmd))continue;
   if(strcmp(cmd,"HEARTBEAT"))invalidateHeadEnd();
   seen=now;issue(cmd);
  }
 }
};
