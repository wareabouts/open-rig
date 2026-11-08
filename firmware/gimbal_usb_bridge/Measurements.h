#pragma once
#include <Arduino.h>
#include <Wire.h>
#include "EncoderCounter.h"
// Enable only after wiring inspection: -DRIG_WHEEL_TELEMETRY=1.
#ifndef RIG_WHEEL_TELEMETRY
#define RIG_WHEEL_TELEMETRY 0
#endif
// External input requires a reviewed pin assignment/pull-up. BOOT remains Stop.
#ifndef RIG_CAPTURE_PIN
#define RIG_CAPTURE_PIN -1
#endif
class RigMeasurements {
 EncoderCounter left,right;TwoWire leftBus{0},rightBus{1};bool leftReady=false,rightReady=false;
 portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;int16_t angles[6]={};uint32_t angleAt=0,sequence=0,lastPoll=0,captureEvent=0,buttonChanged=0;bool rawButton=true,stableButton=true,buttonArmed=false;
 String bootId;const char *captureResult="none";
 bool read(TwoWire &bus,uint8_t reg,uint8_t *data,size_t n){bus.beginTransmission(0x36);bus.write(reg);if(bus.endTransmission(false)!=0)return false;if(bus.requestFrom(uint8_t(0x36),n,true)!=n){while(bus.available())bus.read();return false;}for(size_t i=0;i<n;i++)data[i]=bus.read();return true;}
 void sampleWheel(EncoderCounter &w,TwoWire &bus,bool ready,uint32_t now){uint8_t data[3];bool ok=ready&&read(bus,0x0b,data,3)&&(data[0]&0x38)==0x20;
  uint16_t raw=ok?((uint16_t(data[1])<<8)|data[2])&4095:0;w.update(raw,ok,now);
 }

 String wheelJson(const EncoderCounter &w,uint32_t now){char text[160];snprintf(text,sizeof(text),"{\"valid\":%s,\"count\":%lld,\"raw\":%u,\"epoch\":%lu,\"ageMs\":%lu}",w.valid?"true":"false",(long long)w.count,w.raw,(unsigned long)w.epoch,(unsigned long)(w.seen?now-w.last:0));return String(text);}
 public:
 void acknowledge(uint32_t event,bool saved){if(event==captureEvent)captureResult=saved?"saved":"rejected";}
 void begin(){char nonce[17];snprintf(nonce,sizeof(nonce),"%08lx%08lx",(unsigned long)esp_random(),(unsigned long)esp_random());bootId=nonce;
#if RIG_WHEEL_TELEMETRY
 leftReady=leftBus.begin(21,22,50000);rightReady=rightBus.begin(32,33,50000);leftBus.setTimeOut(5);rightBus.setTimeOut(5);
#endif
#if RIG_CAPTURE_PIN >= 0
 pinMode(RIG_CAPTURE_PIN,INPUT_PULLUP);rawButton=stableButton=digitalRead(RIG_CAPTURE_PIN);buttonChanged=millis();
#endif
 }
 void gimbal(const uint8_t *payload){portENTER_CRITICAL(&mux);for(int i=0;i<6;i++)angles[i]=int16_t((uint16_t(payload[2*i])<<8)|payload[2*i+1]);angleAt=millis();portEXIT_CRITICAL(&mux);}
 bool poll(){uint32_t now=millis();
#if RIG_CAPTURE_PIN >= 0
 bool raw=digitalRead(RIG_CAPTURE_PIN);if(raw!=rawButton){rawButton=raw;buttonChanged=now;}if(now-buttonChanged>=40){if(raw)buttonArmed=true;if(stableButton!=raw){stableButton=raw;if(!raw&&buttonArmed){captureEvent++;captureResult="pending";buttonArmed=false;}}}
#endif
 if(now-lastPoll<100)return false;lastPoll=now;
#if RIG_WHEEL_TELEMETRY
 sampleWheel(left,leftBus,leftReady,now);sampleWheel(right,rightBus,rightReady,now);
#endif
 return true;
 }
 String frame(const String &rigId,bool bleReady){uint32_t now=millis(),at;int16_t a[6];portENTER_CRITICAL(&mux);at=angleAt;memcpy(a,angles,sizeof(a));portEXIT_CRITICAL(&mux);char tail[400];snprintf(tail,sizeof(tail),",\"gimbal\":{\"valid\":%s,\"ageMs\":%lu,\"gyroTenths\":[%d,%d,%d],\"encoderTenths\":[%d,%d,%d]},\"captureEvent\":%lu,\"captureResult\":\"%s\"}",bleReady&&at&&now-at<=250?"true":"false",(unsigned long)(at?now-at:0),a[0],a[1],a[2],a[3],a[4],a[5],(unsigned long)captureEvent,captureResult);
 return "{\"telemetry\":1,\"rigId\":\""+rigId+"\",\"bootId\":\""+bootId+"\",\"sequence\":"+String(++sequence)+",\"uptimeMs\":"+String(now)+",\"wheels\":{\"left\":"+wheelJson(left,now)+",\"right\":"+wheelJson(right,now)+"}"+tail;
 }
};
