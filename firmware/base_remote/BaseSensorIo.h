#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "OledFrameWriter.h"
#include "RigDisplay.h"
#include "RigMenu.h"

// The I2C owner never runs on the control loop. Even a driver that ignores its
// timeout cannot block network commands, the physical button or fault logging.
class BaseSensorIo {
public:
 struct Wheel {int raw=-1,magnet=-1;uint32_t at=0,sequence=0,errors=0;bool ok=false;uint32_t errorAt=0;uint8_t errorKind=0;};
 struct State {Wheel wheel[2];bool oledOK=false;uint32_t oledErrors=0,oledFrames=0,oledMaxMs=0,oledKHz=0;uint8_t oledError=0;uint8_t phase=0;uint32_t phaseAt=0;};
 using Screen=RigScreen;
private:
 TwoWire buses[2]={TwoWire(0),TwoWire(1)};
 Adafruit_SSD1306 oled{128,64,&buses[1],-1,50000,50000};
 OledFrameWriter writer;uint8_t address=0;bool ready=false,busReady[2]={false,false};
 portMUX_TYPE lock=portMUX_INITIALIZER_UNLOCKED;State state;Screen requested;
 TaskHandle_t task=nullptr;
#ifdef BASE_FAULT_TEST
 volatile uint32_t stallMs=0;volatile unsigned failReads=0;
#endif
 void phase(uint8_t value){portENTER_CRITICAL(&lock);state.phase=value;state.phaseAt=millis();portEXIT_CRITICAL(&lock);}
 bool read(unsigned i,uint8_t* v){
  auto& b=buses[i];if(!busReady[i])return false;
  b.beginTransmission(0x36);b.write(uint8_t(0x0b));
  if(b.endTransmission(false)||b.requestFrom(uint8_t(0x36),size_t(3),true)!=3)return false;
  for(int j=0;j<3;j++)v[j]=b.read();return true;
 }
 uint32_t lastPoll=0;
 void poll(){
  lastPoll=millis();
  for(unsigned i=0;i<2;i++){
   phase(i+1);
#ifdef BASE_FAULT_TEST
   if(i==0&&stallMs){uint32_t delayMs=stallMs;stallMs=0;vTaskDelay(pdMS_TO_TICKS(delayMs));}
#endif
   uint8_t v[3];bool ok=read(i,v);
#ifdef BASE_FAULT_TEST
   if(i==0&&failReads){failReads--;ok=false;}
#endif
   int raw=ok?((v[1]<<8)|v[2])&4095:-1,magnet=ok?v[0]:-1;
   uint8_t errorKind=!ok?1:((magnet&0x38)==0x20?0:2);ok=errorKind==0;
   portENTER_CRITICAL(&lock);auto& w=state.wheel[i];w.raw=raw;w.magnet=magnet;w.ok=ok;w.at=millis();w.sequence++;if(!ok){w.errors++;w.errorAt=w.at;w.errorKind=errorKind;}portEXIT_CRITICAL(&lock);
  }
  phase(0);
 }
 void draw(const Screen& s){
  if(!ready)return;phase(3);
  static uint8_t contrast=207;
  if(contrast!=s.contrast){oled.ssd1306_command(SSD1306_SETCONTRAST);oled.ssd1306_command(s.contrast);contrast=s.contrast;}
  uint32_t began=millis();
  renderRigScreen(oled,s);
  bool ok=writer.send(buses[1],address,oled.getBuffer(),[&](){
   if(millis()-lastPoll<(s.teaching||s.holding?8u:24u))return true;
   if(!buses[1].setClock(50000))return false;
   poll();phase(3);
   return buses[1].setClock(writer.hz());
  });
  uint32_t duration=millis()-began;
  portENTER_CRITICAL(&lock);state.oledMaxMs=max(duration,state.oledMaxMs);state.oledKHz=writer.hz()/1000;state.oledOK=ok;state.oledErrors=writer.errors;state.oledFrames=writer.frames;state.oledError=writer.lastError;portEXIT_CRITICAL(&lock);phase(0);
 }
 void run(){
  uint32_t screenAt=0;
  Screen shown;
  for(;;){
   if(millis()-lastPoll>=40)poll();
   Screen s;portENTER_CRITICAL(&lock);s=requested;portEXIT_CRITICAL(&lock);
   uint32_t elapsed=millis()-screenAt;
   bool navigation=s.menu!=shown.menu||s.menuItem!=shown.menuItem||
                   s.debugPage!=shown.debugPage||s.probe!=shown.probe||s.teaching!=shown.teaching||s.detail!=shown.detail;
   if(elapsed>=250||(!writer.lastError&&(navigation||elapsed>=50))){
    screenAt=millis();draw(s);shown=s;
   }
   vTaskDelay(pdMS_TO_TICKS(10));
  }
 }
 static void entry(void* self){static_cast<BaseSensorIo*>(self)->run();}
public:
 bool begin(){
  busReady[0]=buses[0].begin(13,14,50000);busReady[1]=buses[1].begin(15,4,50000);for(auto& b:buses)b.setTimeOut(5);
  for(uint8_t a:{uint8_t(0x3c),uint8_t(0x3d)}){buses[1].beginTransmission(a);if(!buses[1].endTransmission()){address=a;ready=oled.begin(SSD1306_SWITCHCAPVCC,a,false,false);break;}}
  oled.setRotation(2);draw(requested);poll();
  return xTaskCreatePinnedToCore(entry,"base-i2c",6144,this,1,&task,0)==pdPASS;
 }
 State snapshot(){portENTER_CRITICAL(&lock);State result=state;portEXIT_CRITICAL(&lock);return result;}
 void screen(const Screen& s){portENTER_CRITICAL(&lock);requested=s;portEXIT_CRITICAL(&lock);}
 void screen(bool armed,bool holding,bool calibrated,const char* ip,int batteryPercent=-1){Screen s;s.batteryPercent=batteryPercent;s.armed=armed;s.holding=holding;s.calibrated=calibrated;snprintf(s.address,sizeof(s.address),"%s",ip);portENTER_CRITICAL(&lock);requested=s;portEXIT_CRITICAL(&lock);}
#ifdef BASE_FAULT_TEST
 void inject(unsigned failures,uint32_t stall){failReads=failures;stallMs=stall;}
#endif
};
