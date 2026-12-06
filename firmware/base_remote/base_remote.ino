#include "StatusJson.h"
#include <Arduino.h>
#include <esp_bt.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "RigNetwork.h"
#include "CloudRemote.h"
#include "DriveLease.h"
#include "DriveRamp.h"
#include "SerialCommandBuffer.h"
#include "OledFrameWriter.h"
#include "BaseFlightRecorder.h"
#include "BaseSensorIo.h"
#include "EncoderFeedback.h"
#include "BatteryMonitor.h"
#include "RigMenu.h"
#include "TeachPlayback.h"
#include "GimbalRemote.h"
#include "RigPages.h"
#include <esp_system.h>
#include "ResourceAudit.h"
// Provided by the matching TLS build. A stock link must not masquerade as v42.
extern "C" int openrig_tls_out_content_len(void);
// Physical left/right viewed from behind, facing between front legs.
// Swapped from November 28 diagnostic labels at the operator's request.
constexpr int STEP[2]={27,16},DIR[2]={12,2},EN[2]={26,17};
RTC_SLOW_ATTR TeachPlayback teach;
TeachPlayback::Pose tapPose;
bool tapFresh=false;
unsigned loggedStops=0;
uint32_t siteAt=0;
RigSignal::Mode indication=RigSignal::Idle;
bool ledPwm=false;int ledDuty=-1;
RigMenu menu;Preferences menuPrefs;
RigNetwork network;DriveLease drive;DriveRamp ramp;
BatteryMonitor battery;Preferences batteryPrefs;uint32_t batterySampleAt=0;
String batteryMessage="Not calibrated: compare with multimeter";
bool releasePending=false;uint32_t idleAt=0;
BaseFlightRecorder recorder;SizedNetworkWrite<4096 + HeadAngleHistory::tailBytes + 88> serialReport;uint32_t serialReportDrops=0,maxLoopUs=0,lastLoopUs=0,lastUpdateAt=0,maxUpdateGap=0;
Preferences directionPrefs;uint32_t enableTicket=0;SerialCommandBuffer serialCommands;uint32_t stopCount=0,rejectedCommands=0,lastStopAt=0;String lastStop="";
BaseSensorIo sensorIo;BaseSensorIo::State ioState;EncoderFeedback feedback[2];bool ioWorkerOK=false,oledHealthy=false;
hw_timer_t *pulseTimer=nullptr;portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
volatile uint32_t ticks=0,deadline=0;volatile int rates[2]={0,0};
volatile bool running=false;volatile int trip=0;volatile int32_t pulses[2]={0,0};
bool forwardHigh[2]={false,false};
int rawAngle[2]={-1,-1},magnet[2]={-1,-1};int64_t counts[2]={0,0};
uint32_t sampled=0,reported=0,lastHeartbeat=0,usbSeen=0,ramped=0,screenAt=0;
void noteHeartbeat(uint32_t now){GimbalRemote::heartbeat=lastHeartbeat=now;}
bool sensorOK=false,rawButton=true,stableButton=true;
uint32_t buttonChanged=0;String problem="Connect app";
void ARDUINO_ISR_ATTR timerTick(){
 static int phase[2]={0,0},direction[2]={0,0};static bool high[2]={false,false};
 portENTER_CRITICAL_ISR(&mux);ticks++;
 if(running&&(digitalRead(33)==LOW||int32_t(ticks-deadline)>=0)){
  trip=digitalRead(33)==LOW?1:2;running=false;rates[0]=rates[1]=0;
 }
 for(int i=0;i<2;i++){
  if(high[i]){digitalWrite(STEP[i],LOW);high[i]=false;}
  int rate=running?rates[i]:0;
  if(!rate){digitalWrite(EN[i],HIGH);phase[i]=0;direction[i]=0;continue;}
  digitalWrite(EN[i],LOW);int sign=rate>0?1:-1;
  if(direction[i]!=sign){direction[i]=sign;digitalWrite(DIR[i],((sign>0)==forwardHigh[i])?HIGH:LOW);phase[i]=0;continue;}
  phase[i]+=abs(rate);
  if(phase[i]>=20000){phase[i]-=20000;digitalWrite(STEP[i],HIGH);high[i]=true;pulses[i]+=sign;}
 }
 portEXIT_CRITICAL_ISR(&mux);
}
void outputsOff(){portENTER_CRITICAL(&mux);running=false;rates[0]=rates[1]=0;for(int i=0;i<2;i++){digitalWrite(STEP[i],LOW);digitalWrite(EN[i],HIGH);}portEXIT_CRITICAL(&mux);ramp.clear();}
void report();
void stop(const char* why){
 CloudRemote::input.invalidateHeadEnd();
 bool log=drive.armed||drive.holding||lastStop!=why;
 uint32_t session=drive.nonce,hold=drive.id,at=millis();
 teach.cancel(why);GimbalRemote::emergencyStop();stopCount++;lastStopAt=at;lastStop=why;outputsOff();drive.stop();
 enableTicket=esp_random()%2147483646+1;problem=why;
 // Publish the stopped state before synchronous flash I/O can delay feedback.
 report();
 releasePending=false;
 if(log)recorder.event("stop",why,at,session,hold);
}
// Persist coalesced timing evidence through the existing recorder. No flash
// writes during motion. Counters are per boot; a repeated slot is counted once.
void journalCloudTiming(bool timeout,bool canFlush){
 auto& input=CloudRemote::input;auto& io=CloudRemote::io;
 static uint32_t previous=0,loggedAt=0;
 uint32_t frames=CloudRemote::envelope.late.load();
 uint32_t total=frames+input.lateEvents+input.slowPresence+io.getErrors.load()+io.putErrors.load()+io.get.slow.load()+io.put.slow.load();
 uint32_t now=millis();
 if(!timeout&&(total==previous||(loggedAt&&uint32_t(now-loggedAt)<30000)))return;
 char note[96];snprintf(note,sizeof(note),"get=%u put=%u gap=%u late=%u/%u age=%d/%d slowP=%u",
   unsigned(io.get.last.load()),unsigned(io.put.last.load()),unsigned(io.gap.last.load()),
   unsigned(frames),unsigned(input.lateEvents),int(CloudRemote::envelope.lateAge.load()),int(input.lastLateAge),unsigned(input.slowPresence));
 const char* tag=timeout?"cloud_lease_timeout":"cloud_timing";
 if(canFlush&&!timeout)recorder.event(tag,note,now,drive.nonce,drive.id);
 else recorder.note(tag,note,now,drive.nonce,drive.id);
 previous=total;loggedAt=now;
}
void sample(){
 sampled=millis();ioState=sensorIo.snapshot();sensorOK=ioWorkerOK;
 for(int i=0;i<2;i++){
  const auto& w=ioState.wheel[i];auto& f=feedback[i];
  bool wasOK=f.latestOK;uint32_t oldErrors=f.errors;
  if(f.observe(w.sequence,w.at,w.raw,w.ok,w.errors)){
   if(f.errors!=oldErrors)recorder.note("encoder_gap",w.errorKind==2?(i?"Right magnet status invalid":"Left magnet status invalid"):(i?"Right I2C read failed":"Left I2C read failed"),w.errorAt,drive.nonce,drive.id);
   if(w.ok&&(!wasOK||f.errors!=oldErrors)&&f.errors)recorder.note("encoder_recovered",i?"Right readings resumed; position uncertain":"Left readings resumed; position uncertain",w.at,drive.nonce,drive.id);
  }
  rawAngle[i]=w.raw;magnet[i]=w.magnet;counts[i]=f.count;sensorOK&=f.usable(millis());
 }
 oledHealthy=ioState.oledOK;
 if(!sensorOK&&drive.armed&&!teach.owns()){
  char detail[96];snprintf(detail,sizeof(detail),"I2C phase %u age %lu ms; encoder ages %lu/%lu ms",unsigned(ioState.phase),(unsigned long)(millis()-ioState.phaseAt),(unsigned long)feedback[0].age(millis()),(unsigned long)feedback[1].age(millis()));
  recorder.note("sensor_timeout",detail,millis(),drive.nonce,drive.id);
  stop(!feedback[0].usable(millis())?"Left encoder unavailable for 500 ms. Release and retry after recovery":"Right encoder unavailable for 500 ms. Release and retry after recovery");
 }
}

void report(){
 int l,r;int32_t pl,pr;portENTER_CRITICAL(&mux);l=rates[0];r=rates[1];pl=pulses[0];pr=pulses[1];portEXIT_CRITICAL(&mux);
 if(drive.holding||ramp.releasing||teach.moving())recorder.sample(millis(),l,r,counts[0],counts[1],(sensorOK?1:0)|(oledHealthy?2:0),maxLoopUs,maxUpdateGap,battery.fresh(millis())?int(battery.volts*1000):0,teach.moving()?int(teach.trackingError):0,teach.moving()?int(teach.pace*100):100);
 bool cloudOnly=serialReport.pending();
 if(cloudOnly&&!CloudRemote::wantReport.load())return;
 char* statusBuffer=cloudOnly?CloudRemote::beginDirectReport():serialReport.data;
 if(!statusBuffer)return;
 StatusJson j(statusBuffer,4096);
 j.number("protocol",3);
 j.text("firmware","base-remote-v1");
 j.boolean("base",true);j.boolean("lan_values_v1",true);j.boolean("lan_udp_v1",true);
 j.boolean("armed",drive.armed);
 j.number("arm_id",drive.nonce);
 j.number("hold_id",drive.id);
 j.boolean("calibrated",drive.calibrated);
 j.boolean("status_fresh",sensorOK);
 j.boolean("moving",bool(l||r));
 j.number("left_rate",l);
 j.number("right_rate",r);
 j.number("left_pulses",pl);
 j.number("right_pulses",pr);
 j.number("left_raw",rawAngle[0]);
 j.number("right_raw",rawAngle[1]);
 j.number("left_counts",counts[0]);
 j.number("right_counts",counts[1]);
 j.boolean("left_forward_high",forwardHigh[0]);
 j.boolean("right_forward_high",forwardHigh[1]);
 j.text("error",problem.c_str());
 j.text("rig_id",network.id.c_str());
 j.boolean("wifi_connected",network.connected());
 j.text("wifi_ip",network.address());
 if(network.owned()){uint32_t udpStats[]={network.latest.port(),network.latest.sent,network.latest.missed,(uint32_t)network.latest.error};j.uints("lan_datagrams",udpStats);}
 j.number("wifi_attempt",network.setupAttempt);j.number("wifi_profiles",network.book.count);j.number("wifi_visible",network.visible);
 j.text("wifi_setup",network.setupState);
 j.number("wifi_reason",network.stationReason.load());
 CloudRemote::appendTiming(j);
 j.number("cloud_tls",CloudRemote::lastTLS.load());j.number("cloud_http",CloudRemote::lastHttp.load());j.text("cloud_unit",CloudRemote::unit);j.text("cloud_boot",CloudRemote::boot);j.text("cloud_state",CloudRemote::phase.load());j.boolean("cloud_owner",CloudRemote::input.owns);j.text("cloud_session",CloudRemote::input.owns?CloudRemote::input.session:"");
 struct timeval cloudTime;gettimeofday(&cloudTime,nullptr);j.number("cloud_time",int64_t(cloudTime.tv_sec)*1000+cloudTime.tv_usec/1000);
 j.number("cloud_auth_gen",CloudRemote::authGeneration.load());j.number("tls_tx_bytes",openrig_tls_out_content_len());j.text("build","combined-rc-v52");

 j.boolean("oled_ok",oledHealthy);
 j.boolean("teach_active",teach.owns());j.text("teach_state",teach.name());j.text("teach_title",teach.title());j.text("teach_message",teach.message);j.number("teach_stops",teach.stops);j.number("teach_progress",teach.progress());
 j.boolean("teach_head_active",teach.moving()&&teach.wantsHead());j.boolean("teach_head_wait",teach.headPaused);
 j.boolean("menu_open",menu.open);


 j.number("oled_errors",ioState.oledErrors);
 j.number("oled_last_error",ioState.oledError);

 j.number("uptime_ms",millis());
 j.number("reset_reason",int(esp_reset_reason()));
 j.boolean("connect_enables_drive",true);
 j.boolean("on_screen_enable",true);
 j.number("enable_id",enableTicket);
 j.number("serial_ignored_bytes",serialCommands.ignored);
 j.number("serial_invalid_lines",serialCommands.invalid);
 j.number("stop_count",stopCount);
 j.number("last_stop_ms",lastStopAt);
 j.number("rejected_commands",rejectedCommands);
 j.text("last_stop",lastStop.c_str());
 j.boolean("stop_button_pressed",digitalRead(33)==LOW);
 j.number("network_drops",network.dropCount);
 j.number("wifi_rssi_dbm",WiFi.RSSI());
 j.number("wifi_sleep",int(WiFi.getSleep()));
 j.text("last_network_drop",network.lastDrop.c_str());
 j.number("max_step_rate",DriveLease::maxRate);
 j.boolean("local_log_ok",recorder.healthy);
 j.number("local_log_errors",recorder.errors);
 j.number("local_log_writes",recorder.writes);
 j.number("local_log_pending",recorder.pending());
 j.number("boot_id",recorder.boot);
 j.number("max_loop_us",maxLoopUs);
 j.number("max_update_gap_ms",maxUpdateGap);
 j.number("serial_report_drops",serialReportDrops);
 j.boolean("encoder_sample_ok",feedback[0].latestOK&&feedback[1].latestOK);
 j.boolean("position_continuous",feedback[0].continuous&&feedback[1].continuous);
 j.number("io_phase",ioState.phase);
 j.number("io_phase_age_ms",millis()-ioState.phaseAt);
 j.number("local_log_note_drops",recorder.noteDrops);
 j.boolean("rc_smoothing",true);
 j.boolean("releasing",ramp.releasing);
 j.number("left_target",drive.left);
 j.number("right_target",drive.right);
 j.boolean("battery_valid",battery.fresh(millis()));
 j.boolean("battery_calibrated",battery.calibrated);
 j.number("battery_errors",battery.errors);
 j.text("battery_message",batteryMessage.c_str());
 j.number("network_send_blocked",network.sendBlockedWrites());
 j.number("network_send_max_ms",network.sendMaxFrameAge());
 j.number("battery_percent",battery.percent(millis()));
 ResourceAudit::append(j);j.number("free_heap",ESP.getFreeHeap());
 j.number("largest_heap_block",heap_caps_get_largest_free_block(MALLOC_CAP_8BIT|MALLOC_CAP_INTERNAL));
 j.number("free_byte_heap",heap_caps_get_free_size(MALLOC_CAP_8BIT|MALLOC_CAP_INTERNAL));
 j.number("signing_errors",network.signingErrors);
 j.pair("encoder_errors",feedback[0].errors,feedback[1].errors);
 j.pair("encoder_age_ms",feedback[0].age(millis()),feedback[1].age(millis()));
 j.pair("encoder_last_error",ioState.wheel[0].errorKind,ioState.wheel[1].errorKind);
 j.pair("encoder_magnet_status",magnet[0],magnet[1]);
 if(battery.fresh(millis()))j.decimal("battery_voltage",battery.volts);else j.null("battery_voltage");
 j.decimal("battery_adc_mv",battery.adcMv,2);j.decimal("battery_factor",battery.factor,5);
 // Local views retain the LED, navigation and OLED bus details. Teach
 // tracking diagnostics are also kept in cloud if teaching or any gap exists.
 size_t localFrom=j.size();
 j.text("led_state",RigSignal::name(indication));
 j.boolean("led_pwm",ledPwm);
 j.number("led_duty",ledDuty);
 j.number("menu_item",menu.item);
 j.boolean("menu_detail",menu.detail);
 j.number("menu_probe",menu.debugPage?int(menu.probe):-1);
 j.number("oled_max_ms",ioState.oledMaxMs);
 j.number("oled_khz",ioState.oledKHz);
 j.number("oled_frames",ioState.oledFrames);
 bool teachDetail=teach.owns()||teach.gaps||teach.recoveries;
 size_t localTo=j.size();
 j.boolean("teach_encoder_wait",teach.waitingEncoder);
 j.number("teach_encoder_gaps",teach.gaps);
 j.number("teach_encoder_recoveries",teach.recoveries);
 j.number("teach_duration_ms",teach.totalMs);
 j.number("teach_tracking_error",int(teach.trackingError));
 j.number("teach_start_error",int(teach.startError));
 j.number("teach_aim_count",teach.aimCount);
 if(!teachDetail)localTo=j.size();
 GimbalRemote::appendFields(j);
 bool complete=j.finish();
 if(cloudOnly){CloudRemote::finishDirectReport(complete,localFrom,localTo);reported=millis();return;}
 if(!complete){serialReportDrops++;reported=millis();return;}

 if(!network.owned())CloudRemote::publish(statusBuffer,localFrom,localTo);network.report(statusBuffer);
 // A passive serial monitor still gets status while Firebase has control.
 // Serializing every full report at 115200 baud otherwise throttles cloud feedback.
 static uint32_t lastSerialReport=0;
 const auto& hm=GimbalRemote::trace.marks;
 bool recentHead=GimbalRemote::holdId||GimbalRemote::moving||GimbalRemote::stopsLeft||(hm[3]&&millis()-hm[3]<3000);
 if(!network.owned()&&(!CloudRemote::input.owns||millis()-lastSerialReport>=(recentHead?1000u:2000u))){
  lastSerialReport=millis();size_t n=GimbalRemote::appendUsbAngles(statusBuffer,strlen(statusBuffer),sizeof(serialReport.data));statusBuffer[n++]='\n';serialReport.size=n;serialReport.offset=0;serialReport.started=millis();}
 reported=millis();
}
void command(const String &s,bool usb){
 if(s=="STOP"){stop("Stopped. Release controls");if(teach.owns()){teach.leave();menu.open=menu.detail=false;}return;}
 if(usb&&s=="CLOUDRENEW"){
  if(CloudRemote::live&&!drive.armed&&!drive.holding&&!teach.owns()&&!GimbalRemote::moving&&!GimbalRemote::releasing&&!GimbalRemote::pending&&!network.owned()&&!CloudRemote::input.owns&&!battery.fresh(millis())&&battery.adcMv<200)CloudRemote::renewRequested=true;
  return;
 }
 if(usb&&s.startsWith("CLOUD ")){
  if(!drive.armed&&!teach.owns()&&!GimbalRemote::moving&&!network.owned()&&!battery.fresh(millis())&&battery.adcMv<200){
   if(CloudRemote::provision(s.substring(6))){outputsOff();ESP.restart();}else problem="Cloud pairing rejected; retry USB setup";
  }else problem="Stop and use USB power only to pair";
  return;
 }
 if(usb&&network.owned()&&s!="HELLO")return;
 if(usb&&s=="SITE"){siteAt=millis();return;}
 if(s=="BLOG"&&usb&&!drive.holding){stop("Reading local logs");serialReport.clear();Serial.println();recorder.dump(Serial);return;}
#ifdef BASE_FAULT_TEST
 if(s=="TEST_ENCODER_GAP"&&rates[0]==0&&rates[1]==0){sensorIo.inject(1,0);return;}
 if(s=="TEST_I2C_STALL"&&rates[0]==0&&rates[1]==0){sensorIo.inject(0,1500);return;}
#endif
 if(s=="JSTOP"&&teach.moving()&&teach.wantsHead()){stop("Head stop requested");return;}
 if(teach.owns()&&s!="HELLO"&&s!="HEARTBEAT"&&s!="JSTOP"){rejectedCommands++;problem="On-rig teaching owns motion. Press Stop to cancel";return;}
 if(menu.open&&(s.startsWith("BSTART ")||s.startsWith("JSTART ")||s.startsWith("J ")||s=="PAN_LEFT"||s=="PAN_RIGHT")){problem="Double-click back to home to drive";return;}
 // This event has already passed the transport freshness and ownership checks.
 if(s=="PAN_LEFT"||s=="PAN_RIGHT"){
  if(drive.armed||drive.holding||running||battery.fresh(millis())||battery.adcMv>=200){
   problem="Pan test requires USB power only and idle wheels";++rejectedCommands;return;
  }
  noteHeartbeat(millis());
 }else if(s.startsWith("JSTART ")||s.startsWith("J ")){
  // A fresh head gesture provides its own liveness without arming the wheels.
  if(!drive.armed&&!battery.fresh(millis()))noteHeartbeat(millis());
 }
 if(s=="CONNECT"||s=="DISCONNECT"||s=="PAN_LEFT"||s=="PAN_RIGHT"||s=="JSTOP"||s.startsWith("JSTART ")||s.startsWith("JEND ")||s.startsWith("J ")){GimbalRemote::handle(s.c_str());report();return;}
 if(s.startsWith("BATCAL ")){
  float reference,factor;char tail;
  if(drive.armed||drive.holding||ramp.releasing||GimbalRemote::moving||GimbalRemote::holdId){batteryMessage="Stop and pause controller heartbeats before calibration";}
  else if(sscanf(s.c_str(),"BATCAL %f %c",&reference,&tail)!=1||!battery.calibrationFactor(reference,millis(),factor)){
   batteryMessage="Calibration rejected: need fresh battery reading and measured 12-22 V reference";
  }else if(batteryPrefs.putFloat("factor",factor)!=sizeof(float)){
   batteryMessage="Calibration save failed; retry BATCAL while stopped";
  }else{battery.apply(factor);batteryMessage="Calibration saved";recorder.event("battery_calibrated",String(factor,5).c_str(),millis(),0,0);}
  report();return;
 }
 if(s=="HELLO"){report();return;}
 if(s=="HEARTBEAT"){
  noteHeartbeat(millis());if(usb)usbSeen=millis();
  if(!drive.armed&&!battery.fresh(millis()))return;
  if(!menu.open&&!teach.owns()&&!drive.armed&&sensorOK&&pulseTimer&&millis()-sampled<250&&digitalRead(33)==HIGH){
   outputsOff();drive.arm(esp_random()%2147483646+1);problem="";
  }else if(!drive.armed){
   problem=menu.open?"Rig menu open. Double-click back to home":digitalRead(33)==LOW?"Release physical stop button":!sensorOK?"Waiting for encoder readings. Retry after recovery":!pulseTimer?"Timer fault: restart rig":"Waiting for fresh encoder feedback";
  }
  return;
 }
 if(s=="WRETRY"&&usb&&!drive.armed&&!teach.owns()&&!GimbalRemote::moving&&!GimbalRemote::pending){network.retry();return;}
 if(s.startsWith("WADD ")&&usb){network.addFromSite(s.substring(5),drive.armed||teach.owns()||GimbalRemote::moving||GimbalRemote::pending);return;}
 if(s.startsWith("WIFI ")&&usb){network.provision(s,drive.armed||teach.owns()||GimbalRemote::moving);return;}
 unsigned n,id,seq;int mode,l,r;char extra;
 if(sscanf(s.c_str(),"BENABLE %u %c",&n,&extra)==1){
  if(menu.open||n!=enableTicket||drive.armed)return;
  if(!sensorOK||!pulseTimer||millis()-sampled>250||millis()-lastHeartbeat>800||digitalRead(33)==LOW){problem="Release stop button; check connection and sensors";return;}
  outputsOff();drive.arm(esp_random()%2147483646+1);enableTicket=esp_random()%2147483646+1;problem="";return;
 }
 if(sscanf(s.c_str(),"BCONFIG %d %d %d %c",&l,&r,&mode,&extra)==3&&!drive.armed&&(l==0||l==1)&&(r==0||r==1)&&(mode==0||mode==1)){
  forwardHigh[0]=l;forwardHigh[1]=r;drive.calibrated=mode;directionPrefs.putUChar("config",uint8_t(0x80|(l?1:0)|(r?2:0)|(mode?4:0)));problem=mode?"Directions saved. Enable driving in app":"Directions changed. Recheck both wheels";return;
 }
 if(!pulseTimer||!sensorOK||millis()-sampled>250||millis()-lastHeartbeat>800)return;
 int startMs=0,releaseMs=0,reference=200;
 int fields=sscanf(s.c_str(),"BSTART %u %u %d %d %d %d %c",&n,&id,&mode,&startMs,&releaseMs,&reference,&extra);
 bool legacy=sscanf(s.c_str(),"BSTART %u %u %d %c",&n,&id,&mode,&extra)==3;
 if(fields==6||legacy){
  if((legacy||DriveRamp::valid(startMs,releaseMs,reference))&&drive.start(n,id,mode,millis())){
   ramp.configure(startMs,releaseMs,reference,legacy);releasePending=false;
   char detail[96];snprintf(detail,sizeof(detail),"start %d ms release %d ms reference %d steps/s legacy %d",startMs,releaseMs,reference,legacy);
   recorder.note("drive_start",detail,millis(),n,id);drive.updated=millis();lastUpdateAt=millis();problem="";
   portENTER_CRITICAL(&mux);deadline=ticks+8000;running=true;portEXIT_CRITICAL(&mux);
  }else rejectedCommands++;return;
 }
 if(sscanf(s.c_str(),"BRELEASE %u %u %c",&n,&id,&extra)==2){
  if(drive.armed&&drive.holding&&n==drive.nonce&&id==drive.id){
   drive.end(n,id);ramp.release(millis());recorder.note("release_requested","",millis(),n,id);releasePending=true;idleAt=millis();
   // Independent bounded deadline also stops a stalled main loop during release.
   portENTER_CRITICAL(&mux);deadline=ticks+uint32_t(ramp.releaseDuration()+50)*20;portEXIT_CRITICAL(&mux);
   if(!ramp.releasing)outputsOff();
  }return;
 }
 if(sscanf(s.c_str(),"BEND %u %u %c",&n,&id,&extra)==2){if(n==drive.nonce&&id>=drive.id){outputsOff();drive.end(n,id);recorder.note("release_immediate","",millis(),n,id);releasePending=true;idleAt=millis();}return;}
 if(sscanf(s.c_str(),"B %u %u %u %d %d %c",&n,&id,&seq,&l,&r,&extra)==5){
  bool wasArmed=drive.armed;uint32_t gap=millis()-lastUpdateAt;
  if(drive.update(n,id,seq,l,r,millis())){ramp.referenceRate(max(abs(l),abs(r)));maxUpdateGap=max(maxUpdateGap,gap);lastUpdateAt=millis();portENTER_CRITICAL(&mux);deadline=ticks+8000;portEXIT_CRITICAL(&mux);}
  else {rejectedCommands++;if(wasArmed&&!drive.armed)stop("Invalid or expired hold. Release controls");}return;
 }
}
void beginTeach(){
 if(!drive.calibrated||!pulseTimer){teach.fail("Check wheel setup");return;}
 auto aim=GimbalRemote::aim();
 if(GimbalRemote::headConnected()&&(!aim.valid||GimbalRemote::headBlocked)){teach.fail("Check head; retry");return;}
 GimbalRemote::playbackWriteFailed=false;teach.smoothing=menu.smoothing;loggedStops=0;teach.begin(counts[0],counts[1],millis(),sensorOK&&millis()-sampled<250,aim);
}
void screen(){
 BaseSensorIo::Screen s;s.armed=drive.armed;s.holding=drive.holding||ramp.releasing||GimbalRemote::moving;s.calibrated=drive.calibrated;s.batteryPercent=battery.percent(millis());
 s.wifiConnected=network.connected();s.gimbalConnected=GimbalRemote::phase.load()==GimbalRemote::READY&&GimbalRemote::freshStatus();s.siteConnected=CloudRemote::input.owns||network.owned()||(siteAt&&millis()-siteAt<3200)||(lastHeartbeat&&millis()-lastHeartbeat<800);
 snprintf(s.address,sizeof(s.address),"%s",network.address());s.menu=menu.open||teach.owns();s.menuItem=teach.owns()?RigMenu::Teach:menu.item;s.contrast=menu.contrast();
 s.teaching=teach.owns();s.detail=s.teaching||menu.detail;s.signal=indication;s.level=ledDuty<0?0:ledDuty;s.cursorOn=s.level>=64;
 s.debugPage=menu.debugPage;s.probe=menu.probe;
 if(s.menu&&s.detail){
  using RigPages::line;
  line(s.lines[0],menu.title());
  switch(s.menuItem){
   case RigMenu::Teach: RigPages::teach(s,teach);break;
   case RigMenu::Gimbal:{
    using namespace GimbalRemote;
    int state=phase.load();
    if(disconnectPending || (workerBusy.load()&&cancelConnect.load())){
     line(s.lines[1],"Closing link...");
    }else if(state==SCANNING||state==CONNECTING){
     auto current=stage.load();auto at=stageAt.load();
     RigPages::connecting(s,current,GimbalDeadline::remaining(current,at,millis()));
    }else if(state==READY){
     if(local!=None||pending!=None){
      line(s.lines[1],pending?"Release to move":local==Home?"Centering":"Nodding");
      if(local!=None){s.bar=min(100,int((millis()-began)*100/1680));s.tap="STOP";}
      s.back=nullptr;
     }else{
      line(s.lines[0],"Test motion - Nod");
      line(s.lines[1],"Home gimbal");
      line(s.lines[2],"Disconnect");
      s.selection=menu.page;s.tap="Next";s.hold="Run";
      if(menu.page<2&&(!aim().valid||*errorText.load())){
       line(s.lines[2],!aim().valid?"No aim - reconnect":"Retry or reconnect");
      }
     }
    }else if(state==ERROR_STATE){
     if(!client){line(s.lines[1],"Bluetooth unavailable");line(s.lines[2],"Restart rig");}
     else {
      auto current=stage.load();
      line(s.lines[1],current==GimbalDeadline::Search?"Gimbal not found":current==GimbalDeadline::Link?"Link failed":"No verified reply");
      line(s.lines[2],current==GimbalDeadline::Search?"Power on / close Joy":"Restart gimbal");
      s.hold="Retry";
     }
    }else{line(s.lines[1],"Disconnected");s.hold="Connect";}
    break;
   }
   case RigMenu::Network:
    RigPages::network(s,menu.page,menu.page&&menu.page<=network.book.count?network.book.entries[menu.page-1].name:network.savedName.c_str(),network.stationMac.c_str(),
                      network.remaining(millis()),network.stationReason.load(),network.book.count,network.setupAttempt,network.setupState,network.visible);break;
   case RigMenu::Smoothing:
    s.selection=1;line(s.lines[1],menu.smoothing==0?"Off":menu.smoothing==1?"Light":"Soft");
    line(s.lines[2],"Next taught route");s.hold="Change";break;
   case RigMenu::Diagnostics:
    if(!menu.debugPage)break;
    if(menu.probe<=RigMenu::Right){
     static RigPages::EncoderProbe probe;
     int i=menu.probe;auto& f=feedback[i];
     probe.render(s,menu.resetDelta,f.latestOK&&f.age(millis())<250,rawAngle[i],counts[i],f.errors,ioState.wheel[i].errorKind);
     menu.resetDelta=false;
    }else if(menu.probe==RigMenu::Display){
     snprintf(s.lines[0],22,"OLED %u kHz",unsigned(ioState.oledKHz));
     snprintf(s.lines[1],22,"Max %ums  Err %u",unsigned(ioState.oledMaxMs),unsigned(ioState.oledErrors));
     line(s.lines[2],recorder.healthy?"Local log OK":"Log error - see app");
    }else{
     line(s.lines[0],"Battery sense");
     if(battery.fresh(millis()))snprintf(s.lines[1],22,"%.2f V / %u mV ADC",battery.volts,unsigned(battery.adcMv));
     else line(s.lines[1],"No battery reading");
     line(s.lines[2],battery.calibrated?"Calibration saved":"Calibrate in app");
    }
    break;
   case RigMenu::About:
    s.qrPage=menu.page==1;s.tap="App QR";
    line(s.lines[0],"Firmware v34");line(s.lines[1],s.wifiConnected?s.address:"Wi-Fi offline");
    line(s.lines[2],s.siteConnected?"Controller online":"Controller offline");break;
  }
 }
 sensorIo.screen(s);
}

void setup(){
 ResourceAudit::begin();
 for(int i=0;i<2;i++){digitalWrite(EN[i],HIGH);pinMode(EN[i],OUTPUT);pinMode(STEP[i],OUTPUT);digitalWrite(STEP[i],LOW);pinMode(DIR[i],OUTPUT);}
 digitalWrite(32,LOW);pinMode(32,OUTPUT);pinMode(33,INPUT_PULLUP);digitalWrite(25,LOW);pinMode(25,OUTPUT);ledPwm=ledcAttach(25,4000,8);Serial.begin(115200);

 pulseTimer=timerBegin(1000000);if(pulseTimer){timerAttachInterrupt(pulseTimer,&timerTick);timerAlarm(pulseTimer,50,true,0);}else problem="Pulse timer unavailable";
 directionPrefs.begin("base-directions",false);uint8_t saved=directionPrefs.getUChar("config",0);
 if(saved&0x80){forwardHigh[0]=saved&1;forwardHigh[1]=saved&2;drive.calibrated=saved&4;}
 uint32_t boot=directionPrefs.getUInt("boot",0)+1;directionPrefs.putUInt("boot",boot);recorder.begin(boot);recorder.event("boot",String(int(esp_reset_reason())).c_str(),millis(),0,0);
 pinMode(34,INPUT);analogSetPinAttenuation(34,ADC_2_5db);
 batteryPrefs.begin("base-battery",false);float batteryFactor=batteryPrefs.getFloat("factor",0);
 if(BatteryMonitor::validFactor(batteryFactor)){battery.apply(batteryFactor);batteryMessage="Calibration loaded";}
 menuPrefs.begin("rig-menu",false);menu.smoothing=min(uint8_t(2),menuPrefs.getUChar("smoothing",1));
 enableTicket=esp_random()%2147483646+1;esp_bt_controller_mem_release(ESP_BT_MODE_CLASSIC_BT);network.begin();CloudRemote::begin();ioWorkerOK=sensorIo.begin();sample();screen();report();
}
void loop(){
 uint32_t nowUs=micros();if(lastLoopUs)maxLoopUs=max(maxLoopUs,uint32_t(nowUs-lastLoopUs));lastLoopUs=nowUs;
 if(network.owned())serialReport.clear();
 else if(!serialReport.flush([](const char* p,size_t n){int available=Serial.availableForWrite();if(!available){errno=EAGAIN;return -1;}return int(Serial.write((const uint8_t*)p,min(n,size_t(available))));},millis())){serialReport.clear();serialReportDrops++;}
 int tr;portENTER_CRITICAL(&mux);tr=trip;trip=0;portEXIT_CRITICAL(&mux);if(tr)stop(tr==1?"Physical stop. Release controls":"Control timeout. Release controls");
 if(millis()-sampled>=50)sample();
 if(millis()-batterySampleAt>=50){
  batterySampleAt=millis();bool wasValid=battery.valid;
  if(battery.observe(analogReadMilliVolts(34),batterySampleAt)&&wasValid!=battery.valid)
   recorder.note(battery.valid?"battery_recovered":"battery_unavailable",battery.valid?"Voltage readings available":"Sense missing or out of range; check battery switch and divider",millis(),drive.nonce,drive.id);
 }
 if(drive.armed&&millis()-lastHeartbeat>800)stop("Controller heartbeat lost. Release controls");
 bool moving=teach.moving()||drive.holding||ramp.releasing||GimbalRemote::moving||GimbalRemote::holdId||tr==1;
 menu.teaching=teach.owns();menu.connecting=GimbalRemote::workerBusy.load();
 menu.netPages=max(1,int(network.book.count))+2;
 bool gReady=GimbalRemote::phase.load()==GimbalRemote::READY&&!menu.connecting;
 if(menu.item==RigMenu::Gimbal&&menu.gimbalReady!=gReady)menu.page=0;
 menu.gimbalReady=gReady;
 static bool allowGimbalMove=false;
 if(digitalRead(33)==HIGH)allowGimbalMove=gReady;
 if(!gReady)allowGimbalMove=false;
 auto event=menu.tick(digitalRead(33)==LOW,moving,millis());bool wasOpen=menu.open;
 if(teach.owns()){
  bool fresh=sensorOK&&feedback[0].age(millis())<250&&feedback[1].age(millis())<250;
  if(menu.justTapped){tapPose={counts[0],counts[1],GimbalRemote::aim()};tapFresh=fresh;}
  if(event==RigMenu::Stop){stop("Physical stop. Move cancelled");menu.open=menu.detail=true;menu.item=RigMenu::Teach;}
  else if(event==RigMenu::Back){stop("On-rig move cancelled");teach.leave();menu.open=true;menu.detail=false;menu.item=RigMenu::Teach;}
  else if(event==RigMenu::Next){
   if(teach.state==TeachPlayback::Recording){if(tapFresh)teach.mark(tapPose.left,tapPose.right,tapPose.aim);else teach.message="Retry pose";}
   else if(teach.state==TeachPlayback::Duration)teach.nextDuration();
   else if(teach.state==TeachPlayback::Ready)teach.play(millis(),counts[0],counts[1],GimbalRemote::aim());
  }else if(event==RigMenu::Select){
   if(teach.state==TeachPlayback::Recording){if(fresh)teach.finish(counts[0],counts[1],GimbalRemote::aim());else teach.message="Retry pose";}
   else if(teach.state==TeachPlayback::Duration)teach.chooseDuration();
   else if(teach.state==TeachPlayback::ReturnPrompt||teach.state==TeachPlayback::Done)teach.requestReturn();
   else if(teach.state==TeachPlayback::Cancelled||teach.state==TeachPlayback::Fault)beginTeach();
  }
 }else if(menu.open&&menu.detail&&event==RigMenu::Select&&menu.item==RigMenu::Teach){
  outputsOff();drive.stop();GimbalRemote::emergencyStop();beginTeach();
 }else if(menu.open&&menu.detail&&event==RigMenu::Select&&menu.item==RigMenu::Gimbal){
  if(gReady&&menu.page<2){
   if(allowGimbalMove)GimbalRemote::pending=menu.page==0?GimbalRemote::Nod:GimbalRemote::Home;
  }else GimbalRemote::handle(GimbalRemote::phase.load()==GimbalRemote::READY||GimbalRemote::workerBusy.load()?"DISCONNECT":"CONNECT");
 }else if(menu.open&&menu.detail&&event==RigMenu::Select&&menu.item==RigMenu::Network){
  if(!menu.page)network.retry();
  else if(menu.page<=network.book.count){network.select(menu.page-1);menu.page=0;}
 }else menu.apply(event);
 if(event==RigMenu::Stop&&!tr&&!teach.owns())stop("Physical stop. Release controls");
 if(!wasOpen&&menu.open&&!teach.owns())stop("Rig menu open. Double-click back to home");
 if(menu.dirty){menu.dirty=false;bool saved=menuPrefs.putUChar("smoothing",menu.smoothing)==1;recorder.note(saved?"menu_saved":"menu_save_failed",menu.title(),millis(),0,0);}


 if(CloudRemote::live){
  auto& input=CloudRemote::input;bool was=input.owns;
  if(CloudRemote::linkDropped.exchange(false)){input.yield();xQueueReset(CloudRemote::incoming);}
  bool idle=!moving&&!running&&!GimbalRemote::pending&&!GimbalRemote::stopsLeft&&!GimbalRemote::releasing&&!teach.owns();
  bool headSettled=input.headEndPending&&GimbalRemote::headConnected()&&GimbalRemote::freshStatus()&&GimbalRemote::trace.marks[4]&&
   GimbalRemote::trace.writeFails==input.headEndWriteFailures&&GimbalRemote::trace.watchdogCount==input.headEndWatchdogs;
  input.expire(millis(),idle,headSettled);
  journalCloudTiming(was&&!input.owns,!drive.armed&&!moving&&!running&&!GimbalRemote::pending&&!GimbalRemote::stopsLeft&&!teach.owns());
  bool local=network.owned()||(usbSeen&&millis()-usbSeen<1500)||(siteAt&&millis()-siteAt<2000);
  if(local&&input.owns)input.yield();
  if(was&&!input.owns&&!teach.owns())stop("Cloud control expired");
  CloudFrame f;if(xQueueReceive(CloudRemote::incoming,&f,0)==pdTRUE)input.consume(f,millis(),local,[](const char* cmd){
   if(!strcmp(cmd,"CLOUD_RELEASE")){if(!teach.owns())stop("Cloud disconnected");return;}
   // The BLE head still needs heartbeats when powered separately. Do not
   // arm an unpowered base only to trip its independent motor watchdog.
   if(!strcmp(cmd,"HEARTBEAT")&&!drive.armed&&!battery.fresh(millis())){noteHeartbeat(millis());return;}
   uint32_t ended=GimbalRemote::trace.accepted[HeadCommandTrace::End-1];
   command(String(cmd),false);
   if(!strncmp(cmd,"JEND ",5)&&GimbalRemote::trace.accepted[HeadCommandTrace::End-1]!=ended&&
      !drive.holding&&!ramp.releasing&&!running&&!teach.owns())CloudRemote::input.headEnded(GimbalRemote::trace.writeFails,GimbalRemote::trace.watchdogCount);
  });
 }
 String net=network.poll(CloudRemote::input.owns||usbSeen&&millis()-usbSeen<800);CloudRemote::localSession(network.owned(),millis());if(network.takeLost()){if(!teach.owns())stop((String("Wi-Fi: ")+network.lastDrop).c_str());else recorder.note("teach_network_lost","On-rig ownership retained",millis(),0,0);}if(net.length())command(net,false);
 for(int budget=0;budget<256&&Serial.available();budget++){
  auto result=serialCommands.feed(char(Serial.read()),network.owned());
  if(result==SerialCommandBuffer::Complete){
   const bool claimsUsb=SerialCommandBuffer::claimsUsb(serialCommands.text);
   if(CloudRemote::input.owns&&!SerialCommandBuffer::allowDuringCloud(serialCommands.text))continue;
   if(claimsUsb){
    if(CloudRemote::input.owns){CloudRemote::input.yield();if(!teach.owns())stop("USB took control");}
    usbSeen=millis();
   }
   command(String(serialCommands.text),true);
  }
  else if(result==SerialCommandBuffer::Invalid&&usbSeen&&millis()-usbSeen<800)stop("Invalid USB command. Reconnect USB");
 }
 if(drive.holding&&millis()-drive.updated>=400)stop("Hold expired. Release controls");
 if(!teach.owns()&&millis()-ramped>=5){
  uint32_t now=millis();bool wasReleasing=ramp.releasing;
  ramp.tick(now,now-ramped,drive.holding,drive.left,drive.right);ramped=now;
  portENTER_CRITICAL(&mux);rates[0]=int(ramp.velocity[0]);rates[1]=int(ramp.velocity[1]);portEXIT_CRITICAL(&mux);
  if(wasReleasing&&!ramp.releasing){outputsOff();idleAt=now;report();}
 }
 // Avoid a synchronous flash write on the first press, or between rapid taps.
 if(releasePending&&!drive.holding&&!ramp.releasing&&!GimbalRemote::moving&&!GimbalRemote::holdId&&!GimbalRemote::stopsLeft&&millis()-idleAt>=500){releasePending=false;recorder.event("release","outputs off",millis(),drive.nonce,drive.id);}
 static uint32_t loggedGaps=0,loggedRecoveries=0;
 static TeachPlayback::State loggedTeach=TeachPlayback::Idle;
 bool wasTeachingMotion=teach.moving();
 teach.tick(millis(),counts[0],counts[1],sensorOK&&pulseTimer&&drive.calibrated&&feedback[0].age(millis())<250&&feedback[1].age(millis())<250,battery.fresh(millis())&&battery.volts>17,digitalRead(33)==LOW,GimbalRemote::aim(),GimbalRemote::headConnected()&&GimbalRemote::headBlocked);
 if(teach.moving()&&teach.wantsHead()&&!teach.headPaused&&!teach.waitingEncoder){
  if(!GimbalRemote::trackHead(teach.head))teach.fail("Check head link");
 }
 if(GimbalRemote::local==GimbalRemote::Playback&&(!teach.moving()||teach.headPaused||teach.waitingEncoder))GimbalRemote::stopMotion();
 if(teach.gaps<loggedGaps)loggedGaps=0;
 if(teach.recoveries<loggedRecoveries)loggedRecoveries=0;
 if(teach.gaps!=loggedGaps){char detail[90];snprintf(detail,sizeof(detail),"ages %lu/%lu ms; retaining path",(unsigned long)feedback[0].age(millis()),(unsigned long)feedback[1].age(millis()));recorder.note("teach_encoder_wait",detail,millis(),teach.gaps,teach.elapsed);loggedGaps=teach.gaps;}
 if(teach.recoveries!=loggedRecoveries){recorder.note("teach_encoder_resume","Feedback restored; smooth resume",millis(),teach.recoveries,teach.elapsed);loggedRecoveries=teach.recoveries;}
 if(teach.moving()){
  portENTER_CRITICAL(&mux);rates[0]=teach.output[0];rates[1]=teach.output[1];deadline=ticks+8000;running=true;portEXIT_CRITICAL(&mux);
 }else if(teach.owns()||wasTeachingMotion)outputsOff();
 if(teach.stops&&teach.stops!=loggedStops&&!teach.moving()){
  const auto& pose=teach.poses[teach.stops-1];auto a=pose.aim;
  char mark[90];snprintf(mark,sizeof(mark),"%lld/%lld aim %s %d,%d,%d pitch %d",(long long)pose.left,(long long)pose.right,a.valid?"deg10":"missing",a.pan,a.tilt,a.roll,a.pitch);
  recorder.note("teach_mark",mark,millis(),teach.stops,teach.sampleCount());loggedStops=teach.stops;
 }
 if(teach.state!=loggedTeach){
  char detail[96];snprintf(detail,sizeof(detail),"%s error %.0f counts; ages %lu/%lu; gaps %lu",teach.name(),teach.trackingError,(unsigned long)feedback[0].age(millis()),(unsigned long)feedback[1].age(millis()),(unsigned long)teach.gaps);
  recorder.note("teach_state",detail,millis(),teach.stops,teach.sampleCount());
  if(!teach.moving()){
   snprintf(detail,sizeof(detail),"%.32s | error %.0f peak %.0f | lag %u | gaps %lu",
            teach.message,teach.trackingError,teach.peakError,teach.lagEpisodes,(unsigned long)teach.gaps);
   recorder.event("teach_status",detail,millis(),teach.stops,teach.sampleCount());
  }
  loggedTeach=teach.state;
 }
 GimbalRemote::tick(lastHeartbeat);
 uint32_t at=millis();
 bool joining=network.remaining(at)>0;
 bool fault=teach.state==TeachPlayback::Fault || (!menu.open&&at>2000&&(!sensorOK||!pulseTimer));
 indication=RigSignal::choose(teach.moving()||drive.holding||ramp.releasing||GimbalRemote::moving||GimbalRemote::holdId,
   fault,teach.state==TeachPlayback::Recording,menu.open||teach.owns(),
   menu.detail&&menu.item==RigMenu::Network,menu.detail&&menu.item==RigMenu::Gimbal,
   joining,GimbalRemote::workerBusy.load(),drive.armed);
 int duty=RigSignal::duty(indication,at,menu.pulse(at));
 if(ledDuty!=duty){
  if(ledPwm)ledcWrite(25,duty);
  else digitalWrite(25,duty>=64?HIGH:LOW);
  ledDuty=duty;
 }
 if(CloudRemote::wantReport.load()||millis()-reported>=100)report();screen();
 delay(1);
}
