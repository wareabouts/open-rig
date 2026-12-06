#pragma once
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "PlaybackWheel.h"
#include "TaughtRoute.h"
// RAM-only wheel-space rehearsal. Only explicit marks define the route;
// it is not global localization and cannot correct tire slip or lifting the rig.
#include "TeachHead.h"
class TeachPlayback {
public:
 enum State {Idle,Recording,Duration,ReturnPrompt,ReturnPending,Returning,Ready,Playing,Done,Cancelled,Fault};
 static constexpr unsigned maxStops=8;
 unsigned sampleCount()const{return route.count();}
 struct Pose { int64_t left,right; Aim aim; };
 Pose poses[maxStops]={};
 unsigned stops=0,aimCount=0;
 TeachHead::Output head{}; bool headPaused=false;
 uint32_t headWait=0,settledAt=0; int bestHead=3600;
 bool wantsHead()const{return stops>0&&aimCount==stops;}
 void remember(int64_t l,int64_t r,Aim aim){
  poses[stops-1]={l,r,aim};
  if(aim.valid)++aimCount;
 }
 State state=Idle;unsigned durationIndex=0,smoothing=1;uint32_t elapsed=0,totalMs=0;
 bool waitingEncoder=false;uint32_t gaps=0,recoveries=0;float trackingError=0,startError=0;
 int output[2]={0,0};const char* message="Hold to set start";
 unsigned lagEpisodes=0;float peakError=0,pace=1;
 // Signed counts per commanded forward pulse, from clean November 29 journals.
 static constexpr float ratio[2]={-1.28f,1.28f};
 bool owns()const{return state!=Idle;}
 bool moving()const{return state==Returning||state==Playing;}
 unsigned seconds()const{const unsigned values[]={0,3,5,10,20,30,60,120};return values[durationIndex];}
 uint32_t plannedMs(bool reverse=false)const{
  return uint32_t(ceilf(fmaxf(reverse?3.f:fmaxf(1,float(seconds())),route.seconds())*1000));
 }
 unsigned actualSeconds()const{return (plannedMs()+999)/1000;}
 const char* title()const{const char* names[]={"Teach move","Record route","Whole path time","Return to start","Release button","Returning to start","At start","Playing move","Move complete","Move cancelled","Move stopped"};return names[state];}
 const char* name()const{const char* names[]={"idle","recording","duration","return_prompt","return_pending","returning","ready","playing","done","cancelled","fault"};return names[state];}
 unsigned progress()const{return totalMs?unsigned(fminf(100,100.f*elapsed/totalMs)):0;}
 void cancel(const char* why){if(!owns())return;state=Cancelled;message=why;output[0]=output[1]=0;}
 void fail(const char* why){state=Fault;message=why;output[0]=output[1]=0;}
 void leave(){state=Idle;output[0]=output[1]=0;}
 bool begin(int64_t l,int64_t r,uint32_t now,bool healthy,Aim aim={}){
  if(!healthy){fail("Encoders not ready");return false;}
  origin[0]=l;origin[1]=r;route.reset();durationIndex=aimCount=0;stops=1;remember(l,r,aim);lastMark=0;lastObserved[0]=lastObserved[1]=0;
  waitingEncoder=false;trackingError=startError=peakError=0;elapsed=totalMs=0;lagEpisodes=gaps=recoveries=0;started=lastSample=now;state=Recording;message="Push; tap saves stop";output[0]=output[1]=0;return true;
 }
 bool append(int64_t l,int64_t r,bool force=false,float headDistance=0){
  const char* error=route.append(l-origin[0],r-origin[1],force,headDistance);
  if(error)fail(error);
  return !error;
 }
 void mark(int64_t l,int64_t r,Aim aim={}){
  if(state!=Recording)return;
  if(aimCount&&!aim.valid){message="Aim missing; retry";return;}
  if(!aimCount)aim.valid=false; // Track ownership is fixed by the start pose.
  int headStep=TeachHead::travel(poses[stops-1].aim,aim);
  // Leave at least 0.75 s per degree for the eased reference at peak speed.
  if(!append(l,r,true,headStep>=5?headStep*135.f:0))return;
  if(lastMark==sampleCount()-1){
   message="Move before next stop";return;
  }
  if(stops==maxStops){message="8 stops; hold finish";return;}
  lastMark=sampleCount()-1;++stops;remember(l,r,aim);message="Stop saved; keep moving";if(stops==maxStops){route.prepare(smoothing);state=Duration;message="8 stops; choose time";}
 }
 void finish(int64_t l,int64_t r,Aim aim={}){
  if(state!=Recording)return;
  mark(l,r,aim);
  if(state!=Recording||!strcmp(message,"Aim missing; retry"))return;
  if(sampleCount()<2){message="Move and save a stop";return;}
  route.prepare(smoothing);state=Duration;message="Tap time; hold choose";
 }
 void nextDuration(){if(state==Duration)durationIndex=(durationIndex+1)%8;}
 void chooseDuration(){if(state==Duration){state=ReturnPrompt;message="Hold: return to start";}}
 void requestReturn(){if(state==ReturnPrompt||state==Done){state=ReturnPending;message="Release to return";}}
 void play(uint32_t now,int64_t l,int64_t r,Aim aim={}){
  if(state!=Ready)return;
  if(wantsHead()&&(!aim.valid||TeachHead::travel(poses[0].aim,aim)>40)){message="Check start aim";return;}
  startError=errorTo(false,l,r);
  if(startError>128){message="Move back to start";return;}
  startMotion(false,now,l,r);
 }
 void tick(uint32_t now,int64_t l,int64_t r,bool healthy,bool powered,bool buttonDown,Aim measured={},bool headBlocked=false){
  if(!owns())return;
  if(state==Recording){
   if(!healthy){encoderWait(now);return;}
   if(waitingEncoder){waitingEncoder=false;recoveries++;message="Push; tap saves stop";}
   if(now-started>120000){fail("Teach time limit 2 min");return;}
   if(now-lastSample>=50){
    int64_t c[2]={l-origin[0],r-origin[1]};
    if(llabs(c[0]-lastObserved[0])>1024||llabs(c[1]-lastObserved[1])>1024){fail("Push slower; teach again");return;}
    lastObserved[0]=c[0];lastObserved[1]=c[1];lastSample=now;
   }return;
  }
  if(state==ReturnPending){
   if(buttonDown){released=now;return;}
   if(now-released<500)return;
   if(wantsHead()&&(headBlocked||!measured.valid||TeachHead::travel(poses[stops-1].aim,measured)>40)){fail("Check end aim; reteach");return;}
   if(!healthy||!powered){fail(!powered?"Battery power needed":"Encoders not ready");return;}
   if(errorTo(true,l,r)>32){fail("End moved; teach again");return;}
   startMotion(true,now,l,r);return;
  }
  if(!moving())return;
  if(buttonDown){cancel("Stopped by button");return;}
  if(!powered){fail("Battery reading lost");return;}
  uint32_t dt=now-lastTick;lastTick=now;
  if(wantsHead()&&headBlocked){fail("Head blocked; inspect");return;}
  if(wantsHead()&&!measured.valid){
   head={};output[0]=output[1]=0;
   if(!headPaused){headPaused=true;headWait=now;}
   if(now-headWait>=3000)fail("Head lost; reconnect");
   return;
  }
  if(headPaused){headPaused=false;dt=0;resumeAt=now;}
  if(!healthy){head={};encoderWait(now);return;}
  if(waitingEncoder){waitingEncoder=false;recoveries++;resumeAt=now;wheels[0].reset(now,l);wheels[1].reset(now,r);message="Encoder back; resume";dt=0;}
  // Advance virtual time gradually after a pause. No catch-up jump in the target.
  float resume=fminf(1,float(uint32_t(now-resumeAt))/500.f);
  // Stretch time while catching up. Slew the clock rate so both wheels
  // keep the same planned turn and resume the selected pace together.
  float wantedPace = fmaxf(.10f, fminf(1.f, 256.f / fmaxf(1.f, trackingError)));
  float paceStep = .001f * dt;
  pace += fmaxf(-paceStep, fminf(paceStep, wantedPace - pace));
  resume *= pace;
  clockMs+=dt*resume;elapsed=uint32_t(clockMs);
  float fraction=fminf(1,float(elapsed)/totalMs);
  auto target=route.sample(state==Returning,fraction,totalMs,resume);
  if(wantsHead()){
   auto g=TeachHead::target(poses[target.key].aim,poses[target.key+1].aim,target.phase);
   head=TeachHead::follow(g,measured);
   if(head.error>120){fail("Head off path; check");return;}
   if(fraction>=1){
    if(bestHead>head.error+2||!settledAt){bestHead=head.error;settledAt=now;}
    if((now-settledAt>=3500||elapsed-totalMs>=8000)&&head.error>5){fail("Head stalled; inspect");return;}
   }
  }
  float profile=fraction*fraction*(3-2*fraction);
  float largest=0;
  for(unsigned w=0;w<2;w++){

   float offset=startOffset[w]*(1-profile);
   float error=target.position[w]+offset-float((w?r:l)-origin[w]);largest=fmaxf(largest,fabsf(error));
   float correction=elapsed<totalMs?-startOffset[w]*6*fraction*(1-fraction)*1000.f/totalMs*resume:0;
   output[w] = wheels[w].update(target.velocity[w] + correction, error, ratio[w], dt);
   if(wheels[w].stalled(now,w?r:l)){fail("Stall 3s; free wheels");return;}
  }
  if (trackingError <= 512 && largest > 512) ++lagEpisodes;
  trackingError=largest;
  peakError=fmaxf(peakError,largest);
  if(elapsed>=totalMs&&(!wantsHead()||head.error<=5)&&errorTo(state!=Returning,l,r)<=8){
   state=state==Returning?Ready:Done;message=state==Ready?"Tap: play move":"Hold: return again";output[0]=output[1]=0;return;
  }
  if(elapsed < totalMs){settleError=INFINITY;settleAt=now;}
  else if(largest+4<settleError){settleError=largest;settleAt=now;}
  else if(now-settleAt>8000){fail("Check wheel traction");}

 }
private:
 PlaybackWheel wheels[2];float settleError=INFINITY;uint32_t settleAt=0;
 TaughtRoute route;unsigned lastMark=0;
 float clockMs=0,startOffset[2]={};uint32_t gapAt=0,lastTick=0,resumeAt=0;
 void encoderWait(uint32_t now){
  if(!waitingEncoder){waitingEncoder=true;gapAt=now;gaps++;}
  output[0]=output[1]=0;message="Encoder wait; retrying";
  if(now-gapAt>=3000)fail("Encoder lost 3s");
 }
 int64_t origin[2]={},lastObserved[2]={};uint32_t started=0,lastSample=0,released=0;
 float errorTo(bool end,int64_t l,int64_t r)const{
  return fmaxf(fabsf(float(l-origin[0])-(end?route.end().wheel[0]:0)),
               fabsf(float(r-origin[1])-(end?route.end().wheel[1]:0)));
 }
 void startMotion(bool reverse,uint32_t now,int64_t l,int64_t r){
  headPaused=false;head={};settledAt=0;bestHead=3600;state=reverse?Returning:Playing;started=now;elapsed=0;wheels[0].reset(now,l);wheels[1].reset(now,r);
  startOffset[0]=float(l-origin[0])-(reverse?route.end().wheel[0]:0);startOffset[1]=float(r-origin[1])-(reverse?route.end().wheel[1]:0);
  pace=1;trackingError=peakError=0;lagEpisodes=0;settleAt=now;settleError=INFINITY;clockMs=0;lastTick=now;resumeAt=now-500;waitingEncoder=false;
  totalMs=plannedMs(reverse);
  message=reverse?"Returning; press STOP":"Playing; press STOP";
 }
};
