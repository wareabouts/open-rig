#pragma once
#include <Arduino.h>
#include <LittleFS.h>
// Flash is touched only before a hold starts or after outputs are disabled.
// Recent moving telemetry stays in RAM until then; sudden power loss can lose it.
class BaseFlightRecorder {
 struct Sample {uint32_t ms;int left,right;int64_t lc,rc;uint8_t health;uint32_t loopGap,commandGap;int batteryMv,trackingError,pacePercent;};
 struct Note {char kind[24],reason[96];uint32_t ms,session,hold;};
 Note notes[16];unsigned noteCount=0;
 Sample samples[32];unsigned head=0,count=0;uint32_t sampledAt=0;
 static constexpr const char* path="/base-events.jsonl";
 static constexpr const char* oldPath="/base-events.previous.jsonl";
public:
 bool healthy=false;uint32_t boot=0,errors=0,writes=0,overwritten=0,noteDrops=0;
 void begin(uint32_t bootId){boot=bootId;healthy=LittleFS.begin(false);if(!healthy)errors++;}
 unsigned pending()const{return count+noteCount;}
 // Capture recoverable issues without touching flash during motion.
 void note(const char* kind,const char* reason,uint32_t ms,uint32_t session,uint32_t hold){
  if(noteCount==16){noteDrops++;return;}
  auto& n=notes[noteCount++];snprintf(n.kind,sizeof(n.kind),"%s",kind);snprintf(n.reason,sizeof(n.reason),"%s",reason);n.ms=ms;n.session=session;n.hold=hold;
 }
 void sample(uint32_t ms,int l,int r,int64_t lc,int64_t rc,uint8_t health,uint32_t loopGap=0,uint32_t commandGap=0,int batteryMv=0,int trackingError=0,int pacePercent=100){
  if(ms-sampledAt<250)return;sampledAt=ms;
  samples[head]={ms,l,r,lc,rc,health,loopGap,commandGap,batteryMv,trackingError,pacePercent};head=(head+1)%32;if(count<32)count++;else overwritten++;
 }
 void event(const char* kind,const char* reason,uint32_t ms,uint32_t session,uint32_t hold){
  if(!healthy)return;
  File check=LittleFS.open(path,"r");size_t size=check?check.size():0;check.close();
  if(size>=65536){
   if(LittleFS.exists(oldPath)&&!LittleFS.remove(oldPath)){fail();return;}
   if(!LittleFS.rename(path,oldPath)){fail();return;}
  }
  File f=LittleFS.open(path,"a");if(!f){fail();return;}
  char line[384];bool ok=true;
  for(unsigned i=0;i<count;i++){
   auto &s=samples[(head+32-count+i)%32];
   int n=snprintf(line,sizeof(line),"{\"boot\":%lu,\"ms\":%lu,\"event\":\"sample\",\"left_rate\":%d,\"right_rate\":%d,\"left_counts\":%lld,\"right_counts\":%lld,\"health_bits\":%u,\"max_loop_us\":%lu,\"max_update_gap_ms\":%lu,\"battery_mv\":%d,\"tracking_error_counts\":%d,\"path_pace_percent\":%d}\n",(unsigned long)boot,(unsigned long)s.ms,s.left,s.right,(long long)s.lc,(long long)s.rc,s.health,(unsigned long)s.loopGap,(unsigned long)s.commandGap,s.batteryMv,s.trackingError,s.pacePercent);
   ok=ok&&n>0&&n<int(sizeof(line))&&f.write((const uint8_t*)line,n)==size_t(n);
  }
  for(unsigned i=0;i<noteCount;i++){
   const auto& note=notes[i];
   int n=snprintf(line,sizeof(line),"{\"boot\":%lu,\"ms\":%lu,\"event\":\"%s\",\"reason\":\"%s\",\"session\":%lu,\"hold\":%lu}\n",(unsigned long)boot,(unsigned long)note.ms,note.kind,note.reason,(unsigned long)note.session,(unsigned long)note.hold);
   ok=ok&&n>0&&n<int(sizeof(line))&&f.write((const uint8_t*)line,n)==size_t(n);
  }
  int n=snprintf(line,sizeof(line),"{\"boot\":%lu,\"ms\":%lu,\"event\":\"%s\",\"reason\":\"%s\",\"session\":%lu,\"hold\":%lu}\n",(unsigned long)boot,(unsigned long)ms,kind,reason,(unsigned long)session,(unsigned long)hold);
  ok=ok&&n>0&&n<int(sizeof(line))&&f.write((const uint8_t*)line,n)==size_t(n);
  f.flush();f.close();if(ok){count=0;noteCount=0;writes++;}else fail();
 }
 void dump(Stream &out){
  out.println("BASELOG BEGIN");
  for(const char* p:{oldPath,path}){File f=LittleFS.open(p,"r");if(!f)continue;while(f.available()){out.print("BASELOG ");out.println(f.readStringUntil('\n'));}f.close();}
  out.println(healthy?"BASELOG END":"BASELOG ERROR logging unavailable");
 }
private:
 void fail(){healthy=false;errors++;}
};
