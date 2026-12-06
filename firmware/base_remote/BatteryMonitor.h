#pragma once
#include <stdint.h>
#include <math.h>

// ADC1 / GPIO34, 100k high-side and 5.1k low-side, 100nF to GND.
// Monitoring only: this module never changes motor readiness or outputs.
class BatteryMonitor {
 uint32_t sum=0;unsigned count=0;
public:
 float displayVolts=0;
 float factor=21.2f,adcMv=0,volts=0;
 uint32_t at=0,errors=0;
 bool valid=false,calibrated=false;
 static bool validFactor(float f){return isfinite(f)&&f>=15&&f<=30;}
 bool observe(uint32_t mv,uint32_t now){
  if(mv<100||mv>1400){sum=0;count=0;valid=false;errors++;at=now;return true;}
  sum+=mv;if(++count<8)return false;
  adcMv=float(sum)/count;sum=0;count=0;at=now;
  volts=adcMv*factor/1000;valid=volts>=8&&volts<=26;
  if(!valid)errors++;
  else displayVolts=displayVolts?displayVolts+.08f*(volts-displayVolts):volts;
  return true;
 }
 int percent(uint32_t now)const{return fresh(now)&&calibrated?int(fmaxf(0,fminf(100,roundf((displayVolts-17.f)*100.f/3.4f)))):-1;}
 bool fresh(uint32_t now)const{return valid&&uint32_t(now-at)<1000;}
 bool calibrationFactor(float reference,uint32_t now,float &result)const{
  if(!fresh(now)||!isfinite(reference)||reference<12||reference>22)return false;
  result=reference*1000/adcMv;return validFactor(result);
 }
 void apply(float f){factor=f;calibrated=true;volts=adcMv*factor/1000;}
};
