#pragma once
#include "RigDisplay.h"
#include "TeachPlayback.h"
#include "GimbalDeadline.h"

namespace RigPages {
inline void line(char (&out)[22],const char* text){snprintf(out,sizeof(out),"%.21s",text);}
inline void teach(RigScreen& s,const TeachPlayback& t){
 using T=TeachPlayback;
 line(s.lines[0],t.title());
 switch(t.state){
 case T::Idle:
  line(s.lines[1],s.gimbalConnected?"8 poses / base + head":"8 poses / base only");s.hold="Set start";break;
 case T::Recording:
  snprintf(s.lines[0],22,"Record  %u/8 stops",t.stops);
  line(s.lines[1],t.waitingEncoder?"Encoder wait":!strcmp(t.message,"Move before next stop")?"Move before next stop":"Push to next pose");
  snprintf(s.lines[2],22,"Aim %u/%u%s",t.aimCount,t.stops,
   t.poses[t.stops-1].aim.valid?" saved":" missing");
  if(!strcmp(t.message,"Aim missing; retry")||!strcmp(t.message,"Retry pose")||!strcmp(t.message,"Move and save a stop"))line(s.lines[1],t.message);
  s.tap="Save";s.hold="Finish";s.back="Exit";break;
 case T::Duration:
  s.duration=true;
  if(t.seconds())snprintf(s.lines[1],22,"%us",t.seconds());
  else line(s.lines[1],"Fastest");
  snprintf(s.lines[2],22,"%.1fs",t.plannedMs()/1000.0);
  s.tap="Next";s.hold="Select";s.back="Exit";break;
 case T::ReturnPrompt:case T::Done:
  line(s.lines[1],"Clear path to start");s.beginReturn=true;s.hold="Begin return move";s.back="Exit";break;
 case T::ReturnPending:
  s.bar=100;line(s.lines[1],"Release to return");s.back=nullptr;break;
 case T::Returning:case T::Playing:
  s.bar=t.state==T::Returning?100-t.progress():t.progress();
  if(t.headPaused)line(s.lines[1],"Waiting for head");
  else if(t.waitingEncoder)line(s.lines[1],"Encoder wait");
  else if(t.elapsed>=t.totalMs)line(s.lines[1],"Settling at pose");
  else snprintf(s.lines[1],22,"%lu / %lu s",(unsigned long)(t.elapsed/1000),(unsigned long)((t.totalMs+999)/1000));
  s.tap="STOP";s.back=nullptr;break;
 case T::Ready:
  s.bar=0;s.tap="Play";s.back="Exit";
  if(!strcmp(t.message,"Check start aim"))line(s.lines[1],t.message);
  if(t.startError>128){line(s.lines[1],"Move back to start");s.tap="Retry";}
  break;
 case T::Cancelled:case T::Fault:{
  const char* msg=t.message;
  int split=21;
  if(strlen(msg)>21){
   while(split>0&&msg[split]!=' ')split--;
   if(!split)split=21;
   line(s.lines[2],msg+split+(msg[split]==' '));
  }
  snprintf(s.lines[1],22,"%.*s",split,msg);s.hold="Teach again";s.back="Exit";break;
 }
 }
}

// Keep identifiers on the device. Never show the password or pairing key.
inline void network(RigScreen& s,int page,const char* ssid,const char* mac,
                    uint32_t remaining,int reason,unsigned count=1,unsigned attempt=0,const char* state="",int visible=-1){
 s.tap="Next";
 if(page>0&&page<=int(count?count:1)){
  snprintf(s.lines[0],22,"Saved %d/%u%s",page,count,page==1&&count?" * Active":"");
  if(count){s.highlightName=true;s.hold=page==1?"Retry":"Use";}
  else line(s.lines[0],"Saved networks");
  if(!*ssid)line(s.lines[1],"None saved");
  for(int i=0;ssid[i]&&i<32;i++)
   s.lines[1+i/21][i%21]=(ssid[i]>=32&&ssid[i]<=126)?ssid[i]:'?';
 }else if(page>0){
  line(s.lines[0],"Wi-Fi MAC");line(s.lines[1],mac);
  if(s.wifiConnected)snprintf(s.lines[2],22,"IP %.15s",s.address);
 }else{
  snprintf(s.lines[0],22,"Wi-Fi  attempt %u",attempt+1);
  if(*ssid)s.hold="Retry";
  if(!strcmp(state,"save_failed")||!strcmp(state,"start_failed")){
   line(s.lines[1],!strcmp(state,"save_failed")?"Save failed":"Radio start failed");
   line(s.lines[2],"Retry or use USB");
  }else if(s.wifiConnected){
   line(s.lines[1],"Connected");snprintf(s.lines[2],22,"IP %.15s",s.address);
  }else if(remaining){
   snprintf(s.lines[1],22,"%s %us",!strcmp(state,"searching")?"Searching":visible==0?"Not seen; try":"Joining",unsigned((remaining+999)/1000));
   s.bar=remaining/200;
  }else if(!*ssid){
   line(s.lines[1],"No saved network");line(s.lines[2],"Use desktop USB");
  }else{
   line(s.lines[1],visible==0?"Network not seen":visible==1?"Found / join failed":"Wi-Fi offline");
   line(s.lines[2],visible==0||reason==201?"Next: choose network":reason==202||reason==204||reason==15?"Check password":reason==210||reason==211?"Check WPA2 settings":"Retry / check router");
   s.hold="Retry";
  }
 }
}

inline void connecting(RigScreen& s,GimbalDeadline::Stage stage,uint32_t remaining){
 const char* titles[]={"Searching","Connecting","Checking reply"};
 line(s.lines[0],"Gimbal");
 if(remaining){
  snprintf(s.lines[1],22,"%s  %us",titles[stage],unsigned((remaining+999)/1000));
  s.bar=(100*remaining)/GimbalDeadline::budget(stage);s.hold="Cancel";
 }else{
  line(s.lines[1],"Timeout - closing");s.bar=0;
 }
}

struct EncoderProbe {
 int64_t origin=0;
 bool started=false;
 uint32_t errorsAtStart=0;
 void render(RigScreen& s,bool reset,bool fresh,int raw,int64_t counts,uint32_t errors,int errorKind){
  if(reset)started=false;
  if(fresh&&!started){origin=counts;errorsAtStart=errors;started=true;}
  snprintf(s.lines[0],22,"%s wheel  Err %lu",s.probe==RigMenu::Left?"Left":"Right",(unsigned long)errors);
  if(!fresh){
   line(s.lines[1],errorKind==2?"Magnet out of range":errorKind==1?"Read failed":"No fresh sample");
   line(s.lines[2],errorKind==2?"Check magnet gap":"Check leg connector");
   return;
  }
  snprintf(s.lines[1],22,"Raw %4d / 4095",raw);
  if(errors!=errorsAtStart)line(s.lines[2],"Gap - zero to retry");
  else snprintf(s.lines[2],22,"Change %+lld",(long long)(counts-origin));
  s.hold="Zero";
 }
};
}
