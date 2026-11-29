#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "RigNetwork.h"
#include "DriveLease.h"
#include "SerialCommandBuffer.h"
#include "OledFrameWriter.h"
#include "BaseFlightRecorder.h"
#include <esp_system.h>
// Physical left/right viewed from behind, facing between front legs.
// Swapped from November 28 diagnostic labels at the operator's request.
constexpr int STEP[2]={27,16},DIR[2]={12,2},EN[2]={26,17};
TwoWire buses[2]={TwoWire(0),TwoWire(1)}; // left bus 13/14; right bus 15/4 + OLED
Adafruit_SSD1306 oled(128,64,&buses[1],-1,50000,50000);
RigNetwork network;DriveLease drive;
BaseFlightRecorder recorder;PendingNetworkWrite serialReport;uint32_t serialReportDrops=0,maxLoopUs=0,lastLoopUs=0,lastUpdateAt=0,maxUpdateGap=0;
Preferences directionPrefs;uint32_t enableTicket=0;SerialCommandBuffer serialCommands;uint32_t stopCount=0,rejectedCommands=0,lastStopAt=0;String lastStop="";
OledFrameWriter displayWriter;bool oledHealthy=false;uint8_t displayAddress=0;
hw_timer_t *pulseTimer=nullptr;portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
volatile uint32_t ticks=0,deadline=0;volatile int rates[2]={0,0};
volatile bool running=false;volatile int trip=0;volatile int32_t pulses[2]={0,0};
bool forwardHigh[2]={false,false},displayReady=false,busReady[2];
int rawAngle[2]={-1,-1},magnet[2]={-1,-1};int64_t counts[2]={0,0};int previousRaw[2]={-1,-1};
uint32_t sampled=0,reported=0,lastHeartbeat=0,usbSeen=0,ramped=0,screenAt=0;
bool sensorOK=false,rawButton=true,stableButton=true;
uint32_t buttonChanged=0;float velocity[2]={0,0};String problem="Connect app";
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
void outputsOff(){portENTER_CRITICAL(&mux);running=false;rates[0]=rates[1]=0;for(int i=0;i<2;i++){digitalWrite(STEP[i],LOW);digitalWrite(EN[i],HIGH);}portEXIT_CRITICAL(&mux);velocity[0]=velocity[1]=0;}
void report();
void stop(const char* why){
 bool log=drive.armed||drive.holding||lastStop!=why;
 uint32_t session=drive.nonce,hold=drive.id,at=millis();
 stopCount++;lastStopAt=at;lastStop=why;outputsOff();drive.stop();
 enableTicket=esp_random()%2147483646+1;problem=why;
 // Publish the stopped state before synchronous flash I/O can delay feedback.
 report();
 if(log)recorder.event("stop",why,at,session,hold);
}
bool registers(TwoWire &b,uint8_t reg,uint8_t *out,size_t n){b.beginTransmission(0x36);b.write(reg);if(b.endTransmission(false))return false;if(b.requestFrom(uint8_t(0x36),n,true)!=n)return false;for(size_t i=0;i<n;i++)out[i]=b.read();return true;}
void sample(){
 sampled=millis();sensorOK=true;
 for(int i=0;i<2;i++){uint8_t v[3];bool ok=busReady[i]&&registers(buses[i],0x0b,v,3);
  rawAngle[i]=ok?((v[1]<<8)|v[2])&4095:-1;magnet[i]=ok?v[0]:-1;
  ok=ok&&(magnet[i]&0x38)==0x20;sensorOK&=ok;
  if(ok&&previousRaw[i]>=0)counts[i]+=(rawAngle[i]-previousRaw[i]+6144)%4096-2048;
  previousRaw[i]=ok?rawAngle[i]:-1;
 }
 if(!sensorOK&&drive.armed)stop("Encoder fault: power off, check cables/magnets");
}
void report(){
 int l,r;int32_t pl,pr;portENTER_CRITICAL(&mux);l=rates[0];r=rates[1];pl=pulses[0];pr=pulses[1];portEXIT_CRITICAL(&mux);
 String s="{\"protocol\":3,\"firmware\":\"base-remote-v1\",\"gimbal\":\"unavailable\",\"base\":true,\"armed\":"+String(drive.armed?"true":"false")+",\"arm_id\":"+drive.nonce+",\"hold_id\":"+drive.id+",\"calibrated\":"+(drive.calibrated?"true":"false")+",\"status_fresh\":"+(sensorOK?"true":"false")+",\"moving\":"+((l||r)?"true":"false")+",\"left_rate\":"+l+",\"right_rate\":"+r+",\"left_pulses\":"+pl+",\"right_pulses\":"+pr+",\"left_raw\":"+rawAngle[0]+",\"right_raw\":"+rawAngle[1]+",\"left_counts\":"+String((long long)counts[0])+",\"right_counts\":"+String((long long)counts[1])+",\"left_forward_high\":"+(forwardHigh[0]?"true":"false")+",\"right_forward_high\":"+(forwardHigh[1]?"true":"false")+",\"error\":\""+problem+"\",\"rig_id\":\""+network.id+"\",\"wifi_connected\":"+(network.connected()?"true":"false")+",\"wifi_ip\":\""+network.address()+"\"}";
 s.remove(s.length()-1);s+=",\"build\":\"responsive-drive-v6\",\"oled_ok\":"+String(oledHealthy?"true":"false")+",\"oled_errors\":"+displayWriter.errors+",\"oled_last_error\":"+displayWriter.lastError+",\"oled_frames\":"+displayWriter.frames+",\"uptime_ms\":"+millis()+",\"reset_reason\":"+int(esp_reset_reason())+"}";
 s.remove(s.length()-1);s+=",\"connect_enables_drive\":true,\"on_screen_enable\":true,\"enable_id\":"+String(enableTicket)+"}";
 s.remove(s.length()-1);s+=",\"serial_ignored_bytes\":"+String(serialCommands.ignored)+",\"serial_invalid_lines\":"+String(serialCommands.invalid)+",\"stop_count\":"+String(stopCount)+",\"last_stop_ms\":"+String(lastStopAt)+",\"rejected_commands\":"+String(rejectedCommands)+",\"last_stop\":\""+lastStop+"\",\"stop_button_pressed\":"+String(digitalRead(33)==LOW?"true":"false")+"}";
 s.remove(s.length()-1);s+=",\"network_drops\":"+String(network.dropCount)+",\"wifi_rssi_dbm\":"+String(WiFi.RSSI())+",\"wifi_sleep\":"+String(int(WiFi.getSleep()))+",\"last_network_drop\":\""+String(network.lastDrop)+"\"}";
 s.remove(s.length()-1);s+=",\"max_step_rate\":"+String(DriveLease::maxRate)+",\"local_log_ok\":"+String(recorder.healthy?"true":"false")+",\"local_log_errors\":"+String(recorder.errors)+",\"local_log_writes\":"+String(recorder.writes)+",\"local_log_pending\":"+String(recorder.pending())+",\"boot_id\":"+String(recorder.boot)+",\"max_loop_us\":"+String(maxLoopUs)+",\"max_update_gap_ms\":"+String(maxUpdateGap)+",\"serial_report_drops\":"+String(serialReportDrops)+"}";
 if(drive.holding)recorder.sample(millis(),l,r,counts[0],counts[1],(sensorOK?1:0)|(oledHealthy?2:0),maxLoopUs,maxUpdateGap);
 network.report(s.c_str());
 if(!network.owned()&&!serialReport.pending()){s+='\n';if(!serialReport.queue(s.c_str(),s.length(),millis()))serialReportDrops++;}
 reported=millis();
}
void command(const String &s,bool usb){
 if(s=="STOP"||s=="DISCONNECT"){stop("Stopped. Release controls");return;}
 if(usb&&network.owned()&&s!="HELLO")return;
 if(s=="BLOG"&&usb&&!drive.holding){stop("Reading local logs");serialReport.clear();Serial.println();recorder.dump(Serial);return;}
 if(s=="HELLO"){report();return;}
 if(s=="HEARTBEAT"){
  lastHeartbeat=millis();if(usb)usbSeen=millis();
  if(!drive.armed&&sensorOK&&oledHealthy&&pulseTimer&&millis()-sampled<250&&digitalRead(33)==HIGH){
   outputsOff();drive.arm(esp_random()%2147483646+1);problem="";
  }else if(!drive.armed){
   problem=digitalRead(33)==LOW?"Release physical stop button":!sensorOK?"Encoder fault: power off, check cables/magnets":!oledHealthy?"Display fault: power off, check OLED cable":!pulseTimer?"Timer fault: restart rig":"Waiting for fresh encoder feedback";
  }
  return;
 }
 if(s.startsWith("WIFI ")&&usb&&!drive.armed){network.provision(s.c_str());return;}
 unsigned n,id,seq;int mode,l,r;char extra;
 if(sscanf(s.c_str(),"BENABLE %u %c",&n,&extra)==1){
  if(n!=enableTicket||drive.armed)return;
  if(!sensorOK||!oledHealthy||!pulseTimer||millis()-sampled>250||millis()-lastHeartbeat>800||digitalRead(33)==LOW){problem="Release stop button; check connection and sensors";return;}
  outputsOff();drive.arm(esp_random()%2147483646+1);enableTicket=esp_random()%2147483646+1;problem="";return;
 }
 if(sscanf(s.c_str(),"BCONFIG %d %d %d %c",&l,&r,&mode,&extra)==3&&!drive.armed&&(l==0||l==1)&&(r==0||r==1)&&(mode==0||mode==1)){
  forwardHigh[0]=l;forwardHigh[1]=r;drive.calibrated=mode;directionPrefs.putUChar("config",uint8_t(0x80|(l?1:0)|(r?2:0)|(mode?4:0)));problem=mode?"Directions saved. Enable driving in app":"Directions changed. Recheck both wheels";return;
 }
 if(!pulseTimer||!sensorOK||millis()-sampled>250||millis()-lastHeartbeat>800)return;
 if(sscanf(s.c_str(),"BSTART %u %u %d %c",&n,&id,&mode,&extra)==3){
  if(drive.start(n,id,mode,millis())){recorder.event("drive_start","",millis(),n,id);drive.updated=millis();lastUpdateAt=millis();problem="";portENTER_CRITICAL(&mux);deadline=ticks+8000;running=true;portEXIT_CRITICAL(&mux);}else rejectedCommands++;return;
 }
 if(sscanf(s.c_str(),"BEND %u %u %c",&n,&id,&extra)==2){if(n==drive.nonce&&id>=drive.id){outputsOff();drive.end(n,id);recorder.event("release","",millis(),n,id);}return;}
 if(sscanf(s.c_str(),"B %u %u %u %d %d %c",&n,&id,&seq,&l,&r,&extra)==5){
  bool wasArmed=drive.armed;uint32_t gap=millis()-lastUpdateAt;
  if(drive.update(n,id,seq,l,r,millis())){maxUpdateGap=max(maxUpdateGap,gap);lastUpdateAt=millis();portENTER_CRITICAL(&mux);deadline=ticks+8000;portEXIT_CRITICAL(&mux);}
  else {rejectedCommands++;if(wasArmed&&!drive.armed)stop("Invalid or expired hold. Release controls");}return;
 }
}
void screen(){
 if(!displayReady||drive.holding)return;oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextWrap(false);oled.setTextSize(2);oled.setCursor(5,4);oled.print(drive.armed?"READY":"STOPPED");oled.setTextSize(1);oled.setCursor(5,28);
 oled.print(drive.armed?"Press button: STOP":"Connect / release");oled.setCursor(5,41);oled.print(network.connected()?network.address():"Set Wi-Fi in app");oled.setCursor(5,53);oled.print(drive.calibrated?"Base remote ready":"Check wheel dirs");oledHealthy=displayWriter.send(buses[1],displayAddress,oled.getBuffer());if(!oledHealthy)stop("OLED update failed. Power off and check display cable; reconnect USB");
}
void setup(){
 for(int i=0;i<2;i++){digitalWrite(EN[i],HIGH);pinMode(EN[i],OUTPUT);pinMode(STEP[i],OUTPUT);digitalWrite(STEP[i],LOW);pinMode(DIR[i],OUTPUT);}
 digitalWrite(32,LOW);pinMode(32,OUTPUT);pinMode(33,INPUT_PULLUP);digitalWrite(25,LOW);pinMode(25,OUTPUT);Serial.begin(115200);
 busReady[0]=buses[0].begin(13,14,50000);busReady[1]=buses[1].begin(15,4,50000);for(auto &b:buses)b.setTimeOut(5);
 for(uint8_t a:{uint8_t(0x3c),uint8_t(0x3d)}){buses[1].beginTransmission(a);if(!buses[1].endTransmission()){displayAddress=a;displayReady=oled.begin(SSD1306_SWITCHCAPVCC,a,false,false);break;}}oled.setRotation(2);
 pulseTimer=timerBegin(1000000);if(pulseTimer){timerAttachInterrupt(pulseTimer,&timerTick);timerAlarm(pulseTimer,50,true,0);}else problem="Pulse timer unavailable";
 directionPrefs.begin("base-directions",false);uint8_t saved=directionPrefs.getUChar("config",0);
 if(saved&0x80){forwardHigh[0]=saved&1;forwardHigh[1]=saved&2;drive.calibrated=saved&4;}
 uint32_t boot=directionPrefs.getUInt("boot",0)+1;directionPrefs.putUInt("boot",boot);recorder.begin(boot);recorder.event("boot",String(int(esp_reset_reason())).c_str(),millis(),0,0);
 enableTicket=esp_random()%2147483646+1;network.begin();sample();screen();report();
}
void loop(){
 uint32_t nowUs=micros();if(lastLoopUs)maxLoopUs=max(maxLoopUs,uint32_t(nowUs-lastLoopUs));lastLoopUs=nowUs;
 if(network.owned())serialReport.clear();
 else if(!serialReport.flush([](const char* p,size_t n){int available=Serial.availableForWrite();if(!available){errno=EAGAIN;return -1;}return int(Serial.write((const uint8_t*)p,min(n,size_t(available))));},millis())){serialReport.clear();serialReportDrops++;}
 int tr;portENTER_CRITICAL(&mux);tr=trip;trip=0;portEXIT_CRITICAL(&mux);if(tr)stop(tr==1?"Physical stop. Release controls":"Control timeout. Release controls");
 if(millis()-sampled>=50)sample();
 if(drive.armed&&millis()-lastHeartbeat>800)stop("Controller heartbeat lost. Release controls");
 bool value=digitalRead(33);if(value!=rawButton){rawButton=value;buttonChanged=millis();}
 if(millis()-buttonChanged>=20&&value!=stableButton){stableButton=value;if(!value)stop("Physical stop. Release controls");}

 String net=network.poll(millis()-usbSeen<800);if(network.takeLost())stop((String("Wi-Fi: ")+network.lastDrop).c_str());if(net.length())command(net,false);
 for(int budget=0;budget<256&&Serial.available();budget++){
  auto result=serialCommands.feed(char(Serial.read()),network.owned());
  if(result==SerialCommandBuffer::Complete)command(String(serialCommands.text),true);
  else if(result==SerialCommandBuffer::Invalid&&millis()-usbSeen<800)stop("Invalid USB command. Reconnect USB");
 }
 if(drive.holding&&millis()-drive.updated>=400)stop("Hold expired. Release controls and release controls");
 if(millis()-ramped>=5){float dt=min(uint32_t(20),millis()-ramped)/1000.f;ramped=millis();int target[2]={drive.left,drive.right};
  for(int i=0;i<2;i++){float d=target[i]-velocity[i],limit=400.f*dt;velocity[i]+=constrain(d,-limit,limit);}
  portENTER_CRITICAL(&mux);rates[0]=drive.holding?int(velocity[0]):0;rates[1]=drive.holding?int(velocity[1]):0;portEXIT_CRITICAL(&mux);
 }
 digitalWrite(25,drive.armed?HIGH:LOW);
 if(millis()-reported>=100)report();if(millis()-screenAt>=1000&&!drive.holding){screenAt=millis();screen();}
 delay(1);
}
