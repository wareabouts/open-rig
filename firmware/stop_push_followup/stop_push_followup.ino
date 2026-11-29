#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <LittleFS.h>
#include <esp_system.h>
#include "MotionPlan.h"
// November 28 wiring. LED cues operator actions. Lift wheels for stop test; manual push is on floor.
// Flash is never automatically formatted; setup is performed over USB.
constexpr int STEP[2]={16,27},DIR[2]={2,12},ENABLE[2]={17,26};
TwoWire buses[2]={TwoWire(0),TwoWire(1)};
Adafruit_SSD1306 oled(128,64,&buses[0],-1,50000,50000);
bool busReady[2],displayReady=false,storageReady=false,locked=false,session=false;
uint8_t displayAddress=0;uint32_t bootId=0,sequence=0,lastSample=0;
MotionPlan motion;
struct Reading{int raw=-1,status=-1,agc=-1,mag=-1;bool ok=false;uint32_t ageAt=0;};
Reading readings[2];
struct Frame{uint32_t ms;uint16_t pulses;int16_t raw[2],status[2],agc[2],mag[2];};
Frame frames[640];uint16_t frameCount=0;bool frameOverflow=false;
uint8_t stage=7;bool awaitingReview=false,observing=false;uint32_t observationAt=0;
const char* names[]={"idle_power","left_dir0","left_dir1","right_dir0","right_dir1","both_dir0","both_dir1","button_stop","manual_push","complete"};
const char* titles[]={"POWER","LEFT A","LEFT B","RIGHT A","RIGHT B","BOTH A","BOTH B","STOP TEST","PUSH TEST","SAVED"};
uint8_t mask=0;bool direction=false,stopRelease=false,pressArmed=false,stable=true,raw=true;
bool releasePending=false;uint32_t pendingDuration=0;
uint32_t changeAt=0,downAt=0;String serialLine;String issue;bool screenDirty=true;bool retryStep=false;
const char* logfile="/followup.jsonl";
void pollButton();
void disableMotors(){for(int i=0;i<2;i++){digitalWrite(ENABLE[i],HIGH);digitalWrite(STEP[i],LOW);}motion.stop();}
bool append(const String &line){
 if(!storageReady)return false;
 File f=LittleFS.open(logfile,FILE_APPEND);if(!f)return false;
 size_t n=f.println(line);f.flush();f.close();return n==line.length()+2;
}
void failure(const char* why){disableMotors();observing=false;locked=true;issue=why;screenDirty=true;}
String prefix(const char* type){return String("{\"type\":\"")+type+"\",\"boot\":"+bootId+",\"ms\":"+millis()+",\"stage\":\""+names[stage]+"\"";}
bool event(const char* type,const char* detail){
 bool ok=append(prefix(type)+",\"detail\":\""+detail+"\"}");
 if(!ok)failure("Log write failed");return ok;
}
bool marker(const char* name,const char* content){File f=LittleFS.open(name,FILE_WRITE);if(!f)return false;size_t n=f.print(content);f.flush();f.close();return n==strlen(content);}
bool readRegisters(TwoWire &bus,uint8_t reg,uint8_t* out,size_t n){
 bus.beginTransmission(0x36);bus.write(reg);if(bus.endTransmission(false))return false;
 if(bus.requestFrom(uint8_t(0x36),n,true)!=n){while(bus.available())bus.read();return false;}
 for(size_t i=0;i<n;i++)out[i]=bus.read();return true;
}
void sample(){
 lastSample=millis();sequence++;
 for(int i=0;i<2;i++){uint8_t a[3],b[3];Reading r;
  if(busReady[i]&&readRegisters(buses[i],0x0b,a,3)&&readRegisters(buses[i],0x1a,b,3)){
   r.raw=((a[1]<<8)|a[2])&4095;r.status=a[0];r.agc=b[0];r.mag=((b[1]<<8)|b[2])&4095;r.ok=(a[0]&0x38)==0x20;r.ageAt=millis();
  }readings[i]=r;
 }
 if(session&&(motion.active||observing)){
  if(frameCount>=640){frameOverflow=true;return;}
  Frame &f=frames[frameCount++];f.ms=millis();f.pulses=motion.count;
  for(int i=0;i<2;i++){f.raw[i]=readings[i].raw;f.status[i]=readings[i].status;f.agc[i]=readings[i].agc;f.mag[i]=readings[i].mag;}
 }
}
bool healthy(){return readings[0].ok&&readings[1].ok&&millis()-readings[0].ageAt<250&&millis()-readings[1].ageAt<250;}
bool persistFrames(){
 disableMotors();File f=LittleFS.open(logfile,FILE_APPEND);if(!f){failure("Log open failed");return false;}
 bool ok=true;
 for(int j=0;j<frameCount;j++){Frame &v=frames[j];char line[340];
  int n=snprintf(line,sizeof(line),"{\"type\":\"sample\",\"boot\":%lu,\"ms\":%lu,\"stage\":\"%s\",\"pulses\":%u,\"left\":{\"raw\":%d,\"status\":%d,\"agc\":%d,\"magnitude\":%d},\"right\":{\"raw\":%d,\"status\":%d,\"agc\":%d,\"magnitude\":%d}}\n",(unsigned long)bootId,(unsigned long)v.ms,names[stage],v.pulses,v.raw[0],v.status[0],v.agc[0],v.mag[0],v.raw[1],v.status[1],v.agc[1],v.mag[1]);
  if(n<=0||n>=int(sizeof(line))||f.write((uint8_t*)line,n)!=size_t(n)){ok=false;break;}
 }f.flush();f.close();frameCount=0;if(!ok)failure("Log storage full");return ok;
}
bool showBuffer(){
 static uint8_t sent[1024];static bool valid=false;
 for(int offset=0;offset<1024;offset+=16){
  pollButton(); // Queue button events without recursively drawing or starting motion.
  if(valid&&!memcmp(sent+offset,oled.getBuffer()+offset,16))continue;
  uint8_t page=offset/128,col=offset%128;uint8_t cmd[]={0x21,col,uint8_t(col+15),0x22,page,page};
  buses[0].beginTransmission(displayAddress);buses[0].write(0);buses[0].write(cmd,sizeof(cmd));
  if(buses[0].endTransmission()){valid=false;return false;}
  buses[0].beginTransmission(displayAddress);buses[0].write(0x40);buses[0].write(oled.getBuffer()+offset,16);
  if(buses[0].endTransmission()){valid=false;return false;}
  memcpy(sent+offset,oled.getBuffer()+offset,16);
 }valid=true;return true;
}
void textLine(int y,const char* text,int size=1){oled.setTextSize(size);oled.setCursor(5,y);oled.print(text);}
void screen(const char* heading=nullptr,const char* a=nullptr,const char* b=nullptr){
 if(!displayReady)return;oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextWrap(false);
 if(heading){textLine(4,heading,2);textLine(29,a?a:"");textLine(45,b?b:"");}
 else if(locked){textLine(4,"STOPPED",2);textLine(26,issue.c_str());textLine(40,"Battery OFF. USB");textLine(52,"to retrieve logs.");}
 else if(!storageReady){textLine(4,"NO LOGS",2);textLine(30,"USB setup required");}
 else if(stage==9){textLine(4,"ALL SAVED",2);textLine(29,"Battery + buck OFF");textLine(45,"Then USB for logs");}
 else if(!session){textLine(4,"LIFT RIG",2);textLine(27,"Wheels OFF floor");textLine(40,"Hold button 2 sec");textLine(52,"Release to confirm");}
 else if(awaitingReview){textLine(4,stage==7?"STOP OK":"PUSH OK",2);textLine(29,"Recorded on board");textLine(45,stage==7?"Tap: floor setup":"Tap: finish guide");}
 else if(stage==8){textLine(4,"ON FLOOR",2);textLine(27,"Motors OFF. Lower");textLine(40,"rig; tap to record");textLine(52,"Then PUSH for 30s");}
 else {textLine(4,"STOP TEST",2);textLine(27,"Wheels OFF floor");textLine(40,"Tap: start motors");textLine(52,"Then PRESS to stop");}
 if(!showBuffer())failure("OLED link failed");screenDirty=false;
}

void finish(const char* reason,bool fault=false){
 bool hadMotion=motion.active;disableMotors();observing=false;
 int travel[2]={0,0},position[2]={0,0},low[2]={0,0},high[2]={0,0};
 for(int side=0;side<2;side++)for(int n=1;n<frameCount;n++){
  int a=frames[n-1].raw[side],b=frames[n].raw[side];
  if(a>=0&&b>=0){int d=(b-a+6144)%4096-2048;travel[side]+=abs(d);position[side]+=d;low[side]=min(low[side],position[side]);high[side]=max(high[side],position[side]);}
 }
 retryStep=false;
 if(stage==7&&!strcmp(reason,"stop_button_not_tested")){fault=false;retryStep=true;}
 if(stage==8&&!fault&&(high[0]-low[0]<32||high[1]-low[1]<32)){reason="manual_motion_insufficient";retryStep=true;}
 if(!append(prefix("observed_travel")+",\"left_counts\":"+travel[0]+",\"right_counts\":"+travel[1]+",\"left_span\":"+(high[0]-low[0])+",\"right_span\":"+(high[1]-low[1])+"}")){failure("Log write failed");return;}

 if(hadMotion&&!fault&&!retryStep&&strcmp(reason,"button_stop_observed")){
  for(int side=0;side<2;side++)if(mask&(1<<side)){
   int travel=0;for(int n=1;n<frameCount;n++){int a=frames[n-1].raw[side],b=frames[n].raw[side];if(a>=0&&b>=0){int d=(b-a+6144)%4096-2048;travel+=abs(d);}}
   if(travel<2){reason="no_encoder_motion";fault=true;}
  }
 }
 if(!persistFrames())return;
 char result[240];snprintf(result,sizeof(result),"{\"type\":\"result\",\"boot\":%lu,\"ms\":%lu,\"stage\":\"%s\",\"reason\":\"%s\",\"pulses\":%u,\"max_pulse_gap_us\":%lu,\"buffer_overflow\":%s}",(unsigned long)bootId,(unsigned long)millis(),names[stage],reason,motion.count,(unsigned long)motion.maxGapUs,frameOverflow?"true":"false");
 if(!append(result)){failure("Result save failed");return;}
 if(fault||frameOverflow){failure(reason);return;}
 if(retryStep){awaitingReview=false;screen(stage==7?"TRY STOP":"NO PUSH",stage==7?"No stop press seen":"Need BOTH wheels",stage==7?"Tap: retry motors":"Tap: retry pushing");return;}
 awaitingReview=true;screenDirty=true;

}
void beginStep(){
 if(!healthy()){issue="Encoder not ready";screen("CHECK", "Encoder / magnet", "Fix power OFF");return;}
 if(!displayReady||!storageReady||locked)return;
 if(LittleFS.totalBytes()-LittleFS.usedBytes()<120000){failure("Not enough log space");return;}
 frameCount=0;frameOverflow=false;motion.count=0;motion.maxGapUs=0;
 if(!event("stage_start","explicit_button_start"))return;
 if(!append(prefix("command_plan")+",\"step_left\":16,\"step_right\":27,\"enable_left\":17,\"enable_right\":26,\"battery_voltage_measured\":false}")){failure("Plan save failed");return;}
 if(stage==8){disableMotors();screen("PUSH NOW", "Slow forward + turn", "30 sec; tap to save");if(locked)return;observing=true;observationAt=millis();sample();return;}
 if(stage==0){screen("IDLE","Hold still 10 sec","Press to abort");if(locked)return;observing=true;observationAt=millis();return;}
 mask=stage<=2?1:stage<=4?2:3;direction=stage==2||stage==4||stage==6;
 screen("PRESS NOW", "Motors starting", "PRESS button to STOP");
 sample();if(locked||!healthy()||digitalRead(33)==LOW||releasePending){event("start_cancelled","Button held or sensor not ready");screenDirty=true;return;}
 for(int i=0;i<2;i++)digitalWrite(DIR[i],direction?HIGH:LOW);
 uint16_t pulses=stage==7?800:stage>=5?200:100;uint32_t interval=10000;
 motion.start(millis(),micros(),pulses,interval);
 for(int i=0;i<2;i++)digitalWrite(ENABLE[i],mask&(1<<i)?LOW:HIGH);
}
void shortPress(uint32_t duration){
 if(locked||!storageReady||stage==9||!LittleFS.exists("/followup-prepared"))return;
 if(!session){
  if(duration<2000){screen("HOLD 2s","Wheels OFF ground","Then release");return;}
  if(!healthy()){screen("CHECK","Encoder / magnet","Fix power OFF");return;}
  if(!marker("/followup-active","incomplete")){failure("Cannot save marker");return;}
  session=true;if(!event("session_start","operator_confirmed_wheels_lifted"))return;screenDirty=true;return;
 }
 if(duration>=2000){event("operator_abort","Test ended by long press");failure("Operator ended test");return;}
 if(awaitingReview){awaitingReview=false;stage++;if(stage==9){
   if(!event("complete","All stages recorded; review before floor use"))return;
   if(!marker("/followup-complete","complete")){failure("Final save failed");return;}
  }screenDirty=true;return;}
 beginStep();
}
void pollButton(){
 bool value=digitalRead(33);if(value!=raw){raw=value;changeAt=millis();}
 if(millis()-changeAt<15)return;
 if(raw&&stable)pressArmed=true;
 if(raw!=stable){stable=raw;if(!stable)downAt=millis();else{
  if(stopRelease){stopRelease=false;pressArmed=false;return;}
  if(pressArmed){pressArmed=false;pendingDuration=millis()-downAt;releasePending=true;}
 }}
}
void status(){Serial.printf("{\"type\":\"status\",\"firmware\":\"stop-push-v1\",\"boot\":%lu,\"reset_reason\":%d,\"storage\":%s,\"prepared\":%s,\"active\":%s,\"complete\":%s,\"locked\":%s,\"stage\":%u,\"motor_active\":%s,\"selftest\":%s}\n",(unsigned long)bootId,int(esp_reset_reason()),storageReady?"true":"false",storageReady&&LittleFS.exists("/followup-prepared")?"true":"false",storageReady&&LittleFS.exists("/followup-active")?"true":"false",storageReady&&LittleFS.exists("/followup-complete")?"true":"false",locked?"true":"false",stage,motion.active?"true":"false",storageReady&&LittleFS.exists("/selftest")?"true":"false");}
void command(String cmd){
 if(motion.active||observing){finish("usb_command_stop",true);return;}
 if(cmd=="STATUS"){status();Serial.printf("{\"type\":\"hardware\",\"oled\":%s,\"left_raw\":%d,\"right_raw\":%d,\"left_healthy\":%s,\"right_healthy\":%s,\"enable_left\":%d,\"enable_right\":%d}\n",displayReady?"true":"false",readings[0].raw,readings[1].raw,readings[0].ok?"true":"false",readings[1].ok?"true":"false",digitalRead(17),digitalRead(26));return;}

 if(cmd=="PREPARE"&&storageReady&&!LittleFS.exists("/followup-active")&&!LittleFS.exists(logfile)){
  if(!marker("/followup-prepared","stop-push-v1")){failure("Prepare save failed");return;}locked=false;screenDirty=true;status();return;
 }
 if(cmd=="VERIFY_STORAGE"&&storageReady){File f=LittleFS.open("/selftest");bool ok=f&&f.readString()=="persistent-storage-check";f.close();Serial.println(ok?"VERIFY_STORAGE_OK":"VERIFY_STORAGE_FAILED");return;}
 if(cmd=="SELFTEST"&&storageReady&&!LittleFS.exists("/followup-active")){
  bool ok=marker("/selftest","persistent-storage-check");File f=LittleFS.open("/selftest");ok=ok&&f.readString()=="persistent-storage-check";f.close();Serial.println(ok?"SELFTEST_OK":"SELFTEST_FAILED");return;
 }
 if(cmd=="EXPORT"&&storageReady){File f=LittleFS.open(logfile);Serial.printf("BEGIN_POWERED_LOG %u\n",f?unsigned(f.size()):0);if(f){while(f.available())Serial.write(f.read());f.close();}Serial.println("END_POWERED_LOG");return;}
 Serial.println("COMMAND_REFUSED");
}
void setup(){
 for(int i=0;i<2;i++){digitalWrite(ENABLE[i],HIGH);pinMode(ENABLE[i],OUTPUT);digitalWrite(STEP[i],LOW);pinMode(STEP[i],OUTPUT);digitalWrite(DIR[i],LOW);pinMode(DIR[i],OUTPUT);}disableMotors();
 digitalWrite(32,LOW);pinMode(32,OUTPUT);pinMode(33,INPUT_PULLUP);digitalWrite(25,LOW);pinMode(25,OUTPUT);
 Serial.begin(115200);bootId=esp_random();
 busReady[0]=buses[0].begin(15,4,50000);busReady[1]=buses[1].begin(13,14,50000);for(auto &b:buses)b.setTimeOut(5);
 if(busReady[0])for(uint8_t a:{uint8_t(0x3c),uint8_t(0x3d)}){buses[0].beginTransmission(a);if(!buses[0].endTransmission()){displayAddress=a;break;}}
 if(displayAddress)displayReady=oled.begin(SSD1306_SWITCHCAPVCC,displayAddress,false,false);oled.setRotation(2);
 storageReady=LittleFS.begin(false);
 if(storageReady){
  if(LittleFS.exists("/followup-active")){locked=true;issue=LittleFS.exists("/followup-complete")?"Saved run on board":"Interrupted run";
   append(prefix("boot_after_run")+",\"reset_reason\":"+int(esp_reset_reason())+"}");
  }else if(!LittleFS.exists("/followup-prepared")){locked=true;issue="USB setup required";}
 }
 raw=stable=digitalRead(33);sample();status();screen();
}
void loop(){
 // Solid = ready for input; fast blink = press now to stop; slow blink = recording.
 bool light=!locked&&storageReady&&stage!=9;
 if(motion.active)light=(millis()/125)%2==0;
 else if(observing)light=(millis()/500)%2==0;
 digitalWrite(25,light?HIGH:LOW);
 // Stop on raw contact closure while active; debouncing is only for starts.
 if((motion.active||observing)&&digitalRead(33)==LOW){bool wasStopTest=stage==7,wasManual=stage==8;finish(wasManual?"manual_saved_by_button":wasStopTest?"button_stop_observed":"operator_stop",!wasStopTest&&!wasManual);stopRelease=true;}
 if(motion.active&&motion.expired(millis()))finish(stage==7?"stop_button_not_tested":"motion_deadline",true);
 if(millis()-lastSample>=50){sample();if((motion.active||observing)&&!healthy())finish("encoder_fault",true);}
 if(frameOverflow&&(motion.active||observing))finish("sample_buffer_full",true);
 if(motion.active){
  if(!healthy())finish("stale_encoder",true);
  else if(motion.pulse(micros())){for(int i=0;i<2;i++)if(mask&(1<<i))digitalWrite(STEP[i],HIGH);delayMicroseconds(5);for(int i=0;i<2;i++)digitalWrite(STEP[i],LOW);
   if(motion.finished())finish(stage==7?"stop_button_not_tested":"pulse_limit",stage==7);
  }
 }
 if(observing&&millis()-observationAt>=(stage==8?30000u:10000u))finish(stage==8?"manual_time_complete":"idle_complete");
 pollButton();
 if(releasePending){releasePending=false;if(!motion.active&&!observing)shortPress(pendingDuration);}
 if(!motion.active&&!observing){
  while(Serial.available()){char c=Serial.read();if(c=='\n'){command(serialLine);serialLine="";}else if(c!='\r'){if(serialLine.length()<40)serialLine+=c;else serialLine="";}}
  if(screenDirty)screen();
 }
 delayMicroseconds(100);
}
