#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "OledFrameWriter.h"

// The I2C owner never runs on the control loop. Even a driver that ignores its
// timeout cannot block network commands, the physical button or fault logging.
class BaseSensorIo {
public:
 struct Wheel {int raw=-1,magnet=-1;uint32_t at=0,sequence=0,errors=0;bool ok=false;uint32_t errorAt=0;uint8_t errorKind=0;};
 struct State {Wheel wheel[2];bool oledOK=false;uint32_t oledErrors=0,oledFrames=0;uint8_t oledError=0;uint8_t phase=0;uint32_t phaseAt=0;};
 struct Screen {bool armed=false,holding=false,calibrated=false;char address[40]={};};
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
 void poll(){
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
  if(!ready||s.holding)return;phase(3);
  oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextWrap(false);oled.setTextSize(2);oled.setCursor(5,4);oled.print(s.armed?"READY":"STOPPED");oled.setTextSize(1);oled.setCursor(5,28);
  oled.print(s.armed?"Press button: STOP":"Connect / release");oled.setCursor(5,41);oled.print(s.address[0]?s.address:"Set Wi-Fi in app");oled.setCursor(5,53);oled.print(s.calibrated?"Base remote ready":"Check wheel dirs");
  bool ok=writer.send(buses[1],address,oled.getBuffer());
  portENTER_CRITICAL(&lock);state.oledOK=ok;state.oledErrors=writer.errors;state.oledFrames=writer.frames;state.oledError=writer.lastError;portEXIT_CRITICAL(&lock);phase(0);
 }
 void run(){uint32_t screenAt=0;for(;;){poll();Screen s;portENTER_CRITICAL(&lock);s=requested;portEXIT_CRITICAL(&lock);if(millis()-screenAt>=1000&&!s.holding){screenAt=millis();draw(s);}vTaskDelay(pdMS_TO_TICKS(40));}}
 static void entry(void* self){static_cast<BaseSensorIo*>(self)->run();}
public:
 bool begin(){
  busReady[0]=buses[0].begin(13,14,50000);busReady[1]=buses[1].begin(15,4,50000);for(auto& b:buses)b.setTimeOut(5);
  for(uint8_t a:{uint8_t(0x3c),uint8_t(0x3d)}){buses[1].beginTransmission(a);if(!buses[1].endTransmission()){address=a;ready=oled.begin(SSD1306_SWITCHCAPVCC,a,false,false);break;}}
  oled.setRotation(2);draw(requested);poll();
  return xTaskCreatePinnedToCore(entry,"base-i2c",6144,this,1,&task,0)==pdPASS;
 }
 State snapshot(){portENTER_CRITICAL(&lock);State result=state;portEXIT_CRITICAL(&lock);return result;}
 void screen(bool armed,bool holding,bool calibrated,const char* ip){Screen s;s.armed=armed;s.holding=holding;s.calibrated=calibrated;snprintf(s.address,sizeof(s.address),"%s",ip);portENTER_CRITICAL(&lock);requested=s;portEXIT_CRITICAL(&lock);}
#ifdef BASE_FAULT_TEST
 void inject(unsigned failures,uint32_t stall){failReads=failures;stallMs=stall;}
#endif
};
