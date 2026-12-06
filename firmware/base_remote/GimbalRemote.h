#pragma once
#include <NimBLEDevice.h>
#include <NimBLECppVersion.h>
static_assert(NIMBLE_CPP_VERSION == NIMBLE_CPP_VERSION_VAL(2,5,2), "Review dependency before changing NimBLE version");
#include <atomic>
#include <mbedtls/md.h>
#include "VelocityRamp.h"
#include "TeachHead.h"
#include "StatusJson.h"
#include "GimbalQuerySchedule.h"
#include "HeadCommandTrace.h"
#include "HeadAngleHistory.h"
#include "GimbalDeadline.h"
namespace GimbalRemote {
// USB protocol v2: expiring pan/tilt holds plus legacy bounded pan pulses.
enum Phase { IDLE, SCANNING, CONNECTING, READY, ERROR_STATE };
static std::atomic<int> phase(IDLE);
static std::atomic<bool> workerBusy(false), cancelConnect(false);
static std::atomic<uint32_t> lastStatus(0), lastFeedback(0), replies(0);
static std::atomic<unsigned> mode(0);
static std::atomic<const char *> errorText("");
static NimBLEClient *client;
static NimBLERemoteCharacteristic *writer = nullptr;
static std::atomic<int> encoderPan(0),encoderTilt(0),encoderRoll(0);
static std::atomic<uint32_t> angleAt(0),workerStackFree(0);
static std::atomic<int> pitch(0);
static std::atomic<bool> headBlocked(true);
static int16_t bankSpeed=0;
static bool playbackWriteFailed=false;
static HeadCommandTrace trace;
static HeadAngleHistory history;
static portMUX_TYPE historyLock=portMUX_INITIALIZER_UNLOCKED;
static size_t appendUsbAngles(char* report,size_t n,size_t size){
 HeadAngleHistory snapshot;portENTER_CRITICAL(&historyLock);snapshot=history;portEXIT_CRITICAL(&historyLock);
 n=snapshot.append(report,n,size);
 if(n&&report[n-1]=='}'&&size-n>86){
  const auto& a=trace.marks;int k=snprintf(report+n-1,size-n+1,",\"head_hold_marks\":[%lu,%lu,%lu,%lu,%lu]}",(unsigned long)a[0],(unsigned long)a[1],(unsigned long)a[2],(unsigned long)a[3],(unsigned long)a[4]);
  if(k>0)n=n-1+k;
 }
 return n;
}
static GimbalQuerySchedule queries;
static uint8_t angleQuery[]={0xaa,0x55,6,0,0,0x84,0x8a,0xff};
static RTC_SLOW_ATTR uint8_t rx[1024];
static size_t used = 0;
static uint8_t query[] = {0xaa,0x55,6,0,0,0x57,0x5d,0xff};
static bool moving = false, releasing = false;
static std::atomic<bool> disconnectPending(false);
static VelocityRamp ramp;
static constexpr int MAX_JOYSTICK_SPEED = 480;
static int16_t speed = 0, tiltSpeed = 0;
static uint32_t holdId = 0, holdSequence = 0, holdUpdate = 0;
static uint32_t began = 0, lastSend = 0, heartbeat = 0, lastQuery = 0, lastReport = 0;
static unsigned stopsLeft = 0;
static uint32_t panTest[5]={}; // received, accepted, direction, result, uptime
static char command[384];
static size_t commandLength = 0;
static bool overflow = false;

static void discard(size_t n) { memmove(rx, rx+n, used-n); used -= n; }
static void notify(NimBLERemoteCharacteristic *, uint8_t *data, size_t size, bool) {
  for (size_t i=0; i<size; ++i) {
    if (used == sizeof(rx)) discard(1);
    rx[used++] = data[i];
    while (used >= 2) {
      if (rx[0]!=0xaa || rx[1]!=0x55) { discard(1); continue; }
      if (used<4) break;
      size_t n = (size_t(rx[3])<<8) + rx[2] + 2;
      if (n<8 || n>sizeof(rx)) { discard(1); continue; }
      if (used<n) break;
      uint8_t sum=0;
      for(size_t j=2;j<n-2;++j) sum+=rx[j];
      if(rx[n-1]!=0xff || rx[n-2]!=sum) { discard(1); continue; }
      if(n==24 && rx[4]==0 && rx[5]==0x57) {
        mode.store(rx[20]); lastStatus.store(millis()); lastFeedback.store(millis()); replies.fetch_add(1);
      }

      if(n>=20 && rx[4]==0 && rx[5]==0x84){angleAt.store(0);headBlocked.store(n<36||rx[27]!=0||rx[28]!=0);pitch.store(int16_t((rx[6]<<8)|rx[7]));encoderTilt.store(int16_t((rx[12]<<8)|rx[13]));encoderRoll.store(int16_t((rx[14]<<8)|rx[15]));int16_t panReading=int16_t((rx[16]<<8)|rx[17]);uint32_t at=millis();encoderPan.store(panReading);angleAt.store(at);lastFeedback.store(at);
       portENTER_CRITICAL(&historyLock);history.record(at,panReading);portEXIT_CRITICAL(&historyLock);}
      discard(n);
    }
  }
}

static bool submit(uint8_t *data, size_t n) {
  if (!client || !writer || !client->isConnected()) return false;
  bool ok=writer->writeValue(data,n,false);if(ok)queries.sent(millis());return ok;
}
static bool pan(int16_t value, int16_t tilt = 0, int16_t bank = 0) {
  uint16_t bits=static_cast<uint16_t>(value), tiltBits=static_cast<uint16_t>(tilt);
  uint8_t packet[]={0xaa,0x55,12,0,0,0x67,uint8_t(bits>>8),uint8_t(bits),uint8_t(tiltBits>>8),uint8_t(tiltBits),uint8_t(uint16_t(bank)>>8),uint8_t(bank),0,0xff};
  for(size_t j=2;j<12;++j) packet[12]+=packet[j];
  bool ok=submit(packet,sizeof(packet));trace.submitted(ok,value||tilt||bank,millis());return ok;
}
enum LocalAction { None, Nod, Home, Playback };
static LocalAction local=None, pending=None;
static Aim aim(){
 uint32_t at=angleAt.load();
 Aim a={false,encoderPan.load(),encoderTilt.load(),encoderRoll.load(),pitch.load()};
 a.valid=phase.load()==READY&&!disconnectPending&&at&&angleAt.load()==at&&millis()-at<1000;
 return a.valid?a:Aim{};
}
static void stopMotion() { local=pending=None;moving=false; releasing=false; ramp.reset(); speed=0; tiltSpeed=bankSpeed=0; holdId=0; stopsLeft=phase.load()==READY?5:0; lastSend=millis()-60; }
static bool headConnected(){return phase.load()==READY;}
static bool trackHead(TeachHead::Output command){
 if(playbackWriteFailed || !headConnected() || workerBusy || disconnectPending || headBlocked || holdId || pending!=None || (moving&&local!=Playback))return false;
 if(stopsLeft)return true;
 local=Playback;moving=true;speed=command.pan;tiltSpeed=command.pitch;bankSpeed=command.bank;return true;
}
static bool freshStatus() { return lastFeedback.load()!=0 && millis()-lastFeedback.load()<6000; }

static void report() {} // The base publishes one combined status frame.
// Discovery may block in the BLE library. Keep it off the command/motion loop.
// Callback-only scan retains no unrelated advertisers.
static std::atomic<bool> targetFound(false);
static NimBLEAddress targetAddress;
// Preserve the existing paired target without publishing its raw identifiers.
static bool targetMatches(const std::string& value,const uint8_t* expected){
 uint8_t digest[32];
 return !value.empty() && !mbedtls_md(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
   reinterpret_cast<const unsigned char*>(value.data()),value.size(),digest)
   && !memcmp(digest,expected,32);
}
class TargetScan : public NimBLEScanCallbacks {
 void onResult(const NimBLEAdvertisedDevice* device) override {
  if(cancelConnect.load()){NimBLEDevice::getScan()->stop();return;}
  if(targetFound.load())return;
  static const uint8_t addressHash[]={249,135,26,57,181,147,92,13,86,203,36,56,12,126,237,149,72,17,153,212,123,142,216,243,111,221,243,142,96,104,254,194};
  static const uint8_t nameHash[]={188,163,97,20,217,88,113,192,82,15,160,180,219,131,40,120,3,226,93,19,135,104,145,69,125,53,205,231,97,48,209,78};
  if(!targetMatches(device->getAddress().toString(),addressHash)&&!targetMatches(device->getName(),nameHash))return;
  targetAddress=device->getAddress();
  targetFound.store(true);NimBLEDevice::getScan()->stop();
 }
};
static TargetScan targetScan;
static std::atomic<GimbalDeadline::Stage> stage(GimbalDeadline::Search);
static std::atomic<uint32_t> stageAt(0);
static void startStage(GimbalDeadline::Stage next){
  stageAt.store(millis());
  stage.store(next);
}
static uint32_t stageRemaining(){
  auto which=stage.load();
  auto at=stageAt.load();
  return GimbalDeadline::remaining(which,at,millis());
}
// Initialize Bluetooth only on an explicit connection request. An idle head
// needs no controller or host tasks during Firebase TLS negotiation.
static void connectionTask(void *) {
  if(!client){
    if(NimBLEDevice::init("Open Rig"))client=NimBLEDevice::createClient();
    if(!client){phase.store(ERROR_STATE);errorText.store("Bluetooth memory unavailable. Retry Connect gimbal.");workerBusy.store(false);vTaskDelete(nullptr);return;}
  }
  startStage(GimbalDeadline::Search);
  const char *failure="Gimbal not found. Keep Hohem Joy closed and disconnect it from the Mac, then retry Connect gimbal.";
  NimBLEScan *scan=NimBLEDevice::getScan();
  scan->clearResults();targetFound.store(false);
  scan->setScanCallbacks(&targetScan,true);scan->setMaxResults(0);
  scan->setActiveScan(true);scan->setInterval(80);scan->setWindow(40);
  scan->start(GimbalDeadline::budget(GimbalDeadline::Search),false);
  while(stageRemaining()&&scan->isScanning()&&!targetFound.load()&&!cancelConnect.load())delay(20);
  scan->stop();
  delay(50); // Allow the scan callback to return before service discovery.
  bool ok=false;
  do {
    if(!targetFound.load() || cancelConnect.load())break;
    startStage(GimbalDeadline::Link);
    phase.store(CONNECTING);
    failure="Bluetooth connection failed. Power-cycle the gimbal and retry Connect gimbal.";
    client->setConnectTimeout(GimbalDeadline::budget(GimbalDeadline::Link));
    if(!client->connect(targetAddress)) break;
    if(cancelConnect.load()||!stageRemaining()) break;
    startStage(GimbalDeadline::Verify);
    failure="Expected gimbal control service is missing. Disconnect and verify the paired gimbal is powered on.";
    auto *service=client->getService(NimBLEUUID(uint16_t(0xffe0)));
    if(cancelConnect.load()||!stageRemaining())break;
    writer=service?service->getCharacteristic(NimBLEUUID(uint16_t(0xffe1))):nullptr;
    if(cancelConnect.load()||!stageRemaining())break;
    auto *reader=service?service->getCharacteristic(NimBLEUUID(uint16_t(0xffe2))):nullptr;
    if(!writer || !reader || !writer->canWrite() || !writer->canWriteNoResponse() || !reader->canNotify()) break;
    if(cancelConnect.load()||!stageRemaining()) break;
    used=0;
    if(!reader->subscribe(true,notify))break;
    delay(200);
    uint32_t before=replies.load();
    failure="No valid status reply. Disconnect, power-cycle the gimbal and retry Connect gimbal.";
    if(cancelConnect.load()||!stageRemaining())break;
    if(!writer->writeValue(query,sizeof(query),true)) break;
    while(replies.load()==before && client->isConnected() && !cancelConnect.load() && stageRemaining()) delay(20);
    ok=stageRemaining() && replies.load()!=before && client->isConnected() && !cancelConnect.load();
    break;
  }
  while(false);
  scan->clearResults();
  if(ok) { errorText.store(""); phase.store(READY); }
  else {
    if(client->isConnected()) client->disconnect();
    writer=nullptr;
    errorText.store(cancelConnect.load()?"":failure);
    phase.store(cancelConnect.load()?IDLE:ERROR_STATE);
  }
  workerStackFree.store(uxTaskGetStackHighWaterMark(nullptr));
  workerBusy.store(false);
  vTaskDelete(nullptr);
}

static void handle(const char *text) {
 if(!strcmp(text,"JSTOP")){if(!workerBusy.load()){trace.acceptedCmd(HeadCommandTrace::Stop,holdId,holdSequence,millis());stopMotion();}else trace.rejected(HeadCommandTrace::Stop,HeadCommandTrace::LinkBusy,holdId,holdSequence,millis());return;}
  if(!strcmp(text,"DISCONNECT")) {
    cancelConnect.store(true); disconnectPending=true;
    if(phase.load()==READY && !workerBusy.load()) stopMotion();
    report(); return;
  }
  if(!strcmp(text,"CONNECT")) {
    if(workerBusy.load() || phase.load()==READY || disconnectPending) return;
    cancelConnect.store(false); errorText.store(""); lastStatus.store(0); lastFeedback.store(0);angleAt.store(0);
    startStage(GimbalDeadline::Search);phase.store(SCANNING); workerBusy.store(true);
    if(xTaskCreate(connectionTask,"gimbal-connect",4096,nullptr,1,nullptr)!=pdPASS) {
      workerBusy.store(false); phase.store(ERROR_STATE); errorText.store("Could not start Bluetooth. Reset the ESP32 and reconnect USB.");
    }
    report(); return;
  }
  unsigned long id=0, sequence=0;
  int panValue=0, tiltValue=0, accelMs=0, decelMs=0, maxSpeed=0;
  char extra;
  if(sscanf(text,"JSTART %lu %d %d %d %c", &id, &accelMs, &decelMs, &maxSpeed, &extra)==4) {
    using T=HeadCommandTrace;
    uint32_t now=millis();
    unsigned reason=!id||accelMs<0||accelMs>3000||decelMs<0||decelMs>3000||maxSpeed<1||maxSpeed>MAX_JOYSTICK_SPEED?T::Invalid:
      phase.load()!=READY?T::Disconnected:workerBusy.load()||disconnectPending?T::LinkBusy:!freshStatus()?T::FeedbackOld:
      !heartbeat||now-heartbeat>=800?T::HeartbeatOld:moving||stopsLeft||holdId?T::AlreadyMoving:0;
    if(!reason){
      ramp.reset(); ramp.accelerationMs=accelMs; ramp.decelerationMs=decelMs; ramp.limit=maxSpeed; releasing=false;
      holdId=id; holdSequence=0; holdUpdate=now; tiltSpeed=0; speed=0;
      errorText.store("");trace.acceptedCmd(T::Start,id,0,now);
    }else{trace.rejected(T::Start,T::Reason(reason),id,0,now);errorText.store("Joystick blocked. Release, wait for fresh status, and try again.");}
    report(); return;
  }
  if(sscanf(text,"JEND %lu %c", &id, &extra)==1) {
    if(holdId && id==holdId) {
      trace.acceptedCmd(HeadCommandTrace::End,id,holdSequence,millis());holdId=0; speed=tiltSpeed=0;
      if(ramp.stopped() || !ramp.decelerationMs) stopMotion();
      else { releasing=true; moving=true; }
    }else trace.rejected(HeadCommandTrace::End,HeadCommandTrace::WrongHold,id,0,millis());
    report(); return;
  }
  if(sscanf(text,"J %lu %lu %d %d %c", &id, &sequence, &panValue, &tiltValue, &extra)==4) {
    using T=HeadCommandTrace;
    uint32_t now=millis();
    if(!holdId || id!=holdId || sequence<=holdSequence){
      trace.rejected(T::Update,!holdId||id!=holdId?T::WrongHold:T::OldSequence,id,sequence,now);return;
    }
    unsigned reason=now-holdUpdate>400?T::UpdateExpired:!freshStatus()?T::FeedbackOld:disconnectPending?T::LinkBusy:
      (panValue < -MAX_JOYSTICK_SPEED || panValue > MAX_JOYSTICK_SPEED || tiltValue < -MAX_JOYSTICK_SPEED || tiltValue > MAX_JOYSTICK_SPEED || panValue*panValue+tiltValue*tiltValue>ramp.limit*ramp.limit)?T::OutsideLimit:0;
    if(reason){trace.rejected(T::Update,T::Reason(reason),id,sequence,now);
      stopMotion(); errorText.store("Joystick updates expired or were invalid. Release and press again."); return;}
    trace.acceptedCmd(T::Update,id,sequence,now);holdSequence=sequence; holdUpdate=now; speed=panValue; tiltSpeed=tiltValue;
    moving=true; return;
  }
  if(!strcmp(text,"PAN_LEFT") || !strcmp(text,"PAN_RIGHT")) {
    ++panTest[0];panTest[2]=!strcmp(text,"PAN_LEFT")?1:2;panTest[3]=2;panTest[4]=millis();
    if(phase.load()!=READY || workerBusy.load() || disconnectPending || !aim().valid || headBlocked || digitalRead(33)==LOW || !freshStatus() || !heartbeat || millis()-heartbeat>800 || moving || stopsLeft || holdId || pending!=None) {
      errorText.store("Move blocked. Wait for fresh gimbal status and an idle connection, then press a pan button again.");
    } else if(!pan(0)) {
      panTest[3]=3;errorText.store("Initial stop could not be sent. Reconnect the gimbal before retrying.");
    } else {
      speed=!strcmp(text,"PAN_LEFT")?-100:100; ++panTest[1];panTest[3]=1;
      errorText.store(""); moving=true; began=millis(); lastSend=millis();
    }
    report(); return;
  }
}
static void disconnectTask(void*){if(client&&client->isConnected())client->disconnect();writer=nullptr;phase.store(IDLE);lastStatus.store(0);disconnectPending=false;errorText.store("");workerBusy.store(false);vTaskDelete(nullptr);}
static void tick(uint32_t hostHeartbeat){heartbeat=hostHeartbeat;
  uint32_t now=millis();
  if(!workerBusy.load()) {
    if(phase.load()==READY && !client->isConnected()) {
      local=pending=None; moving=false; releasing=false; ramp.reset(); holdId=0; stopsLeft=0; phase.store(ERROR_STATE); lastStatus.store(0);
      errorText.store("Bluetooth disconnected. If motion persists, power off the gimbal. Retry Connect gimbal when ready.");
    }
    if(pending!=None && digitalRead(33)==HIGH){
      LocalAction request=pending;pending=None;
      if(!aim().valid||stopsLeft||moving||holdId)errorText.store("Wait for angle feedback, then retry.");
      else{
        errorText.store("");local=request;began=now;moving=true;lastSend=now-60;
        if(local==Home){
          uint8_t home[]={0xaa,0x55,6,0,0,0x47,0x4d,0xff};
          if(!submit(home,sizeof(home))){errorText.store("Home failed. Reconnect.");stopMotion();}
        }
      }
    }
    if(local==Playback){
      if(digitalRead(33)==LOW||headBlocked||!aim().valid)stopMotion();
    }else if(local!=None){
      uint32_t t=now-began;
      if(!aim().valid){errorText.store("Angle reply lost. Reconnect.");stopMotion();}
      else if(digitalRead(33)==LOW||t>=1680)stopMotion();
      else if(local==Nod){
        // Two balanced tilt cycles, zero pan, eased reversals.
        speed=0;tiltSpeed=int16_t(240*sinf(6.2831853f*t/840.f));
      }
    }else if(moving || holdId){
      using T=HeadCommandTrace;
      unsigned reason=!holdId&&!releasing&&now-began>=500?T::PulseComplete:
        holdId&&now-holdUpdate>400?T::UpdateExpired:now-heartbeat>800?T::HeartbeatOld:
        !freshStatus()?T::FeedbackOld:digitalRead(33)==LOW?T::ButtonDown:0;
      if(reason){trace.stopped(T::Reason(reason),now);stopMotion();}
    }
    if(phase.load()==READY && now-lastSend>=60 && queries.available(now)) {
      if(stopsLeft) {
        if(!pan(0)) errorText.store("Stop delivery failed. Power off the gimbal if it is still moving, then reconnect.");
        --stopsLeft; lastSend=now;
      } else if(moving && local!=Home) {
        if(holdId || releasing) ramp.step(speed,tiltSpeed, min(uint32_t(60),now-lastSend));
        else { ramp.pan=speed; ramp.tilt=tiltSpeed; }
        if(!pan(int16_t(ramp.pan),int16_t(ramp.tilt),bankSpeed)) { if(local==Playback)playbackWriteFailed=true; errorText.store("Motion write failed. Stop requested; reconnect before retrying."); stopMotion(); }
        else { lastSend=now; if(releasing && ramp.stopped()) stopMotion(); }
      }
    }
    if(disconnectPending && !stopsLeft) {
      workerBusy.store(true);
      if(xTaskCreate(disconnectTask,"gimbal-disconnect",4096,nullptr,1,nullptr)!=pdPASS){workerBusy.store(false);errorText.store("Disconnect failed. Stop and retry.");}
    }
    if(phase.load()==READY){
      // A BLE write above may have advanced the clock. Using the earlier tick
      // here made a negative interval wrap and issued back-to-back writes.
      uint32_t queryNow=millis();
      bool velocityActive=stopsLeft||(moving&&local!=Home);
      int due=queries.due(queryNow,velocityActive,lastSend);
      if(due==57 && submit(query,sizeof(query)))queries.sent(millis(),57);
      else if(due==84 && submit(angleQuery,sizeof(angleQuery)))queries.sent(millis(),84);
    }
  }
}
static void appendFields(StatusJson& j){
 const char *names[]={"disconnected","scanning","connecting","connected","error"};
 j.text("gimbal",disconnectPending?"disconnecting":names[phase.load()]);
 j.boolean("gimbal_status_fresh",phase.load()==READY&&freshStatus());
 j.boolean("gimbal_moving",moving);j.boolean("gimbal_stopping",stopsLeft||releasing);
 j.text("gimbal_error",errorText.load());j.number("mode_code",mode.load());
 j.number("output_pan",int(ramp.pan));j.number("output_tilt",int(ramp.tilt));
 j.number("gimbal_feedback_age_ms",lastFeedback.load()?millis()-lastFeedback.load():UINT32_MAX);
 j.boolean("gimbal_status_delayed",phase.load()==READY&&lastStatus.load()&&millis()-lastStatus.load()>=6000);
 j.number("gimbal_status_count",replies.load());j.number("gimbal_status_age_ms",lastStatus.load()?millis()-lastStatus.load():UINT32_MAX);j.number("gimbal_worker_stack_free",workerStackFree.load());
 j.angles("gimbal_encoder_deg",encoderPan.load()/10.f,encoderTilt.load()/10.f,encoderRoll.load()/10.f);
 j.boolean("head_pan_test",true);j.uints("pan_test",panTest);j.decimal("gimbal_pitch_deg",pitch.load()/10.f,1);
 j.number("gimbal_angle_age_ms",angleAt.load()?millis()-angleAt.load():UINT32_MAX);
 trace.append(j);
}
static void emergencyStop(){cancelConnect.store(true);if(!workerBusy.load()){stopMotion();if(phase.load()==READY)pan(0);}}
}
