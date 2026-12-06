#pragma once
#include <stdint.h>
#include <string.h>

// At 50 kHz a 128-byte Wire transfer needs >23 ms; the encoder bus timeout
// is 5 ms. Send 16 framebuffer bytes at a time (~3.24 ms including address/control).
// Address each chunk explicitly so a partial write cannot shift later pixels.
class OledFrameWriter {
 uint8_t sent[1024]={};
 bool valid=false;
public:
 uint32_t errors=0,frames=0;
 // The shared encoder stays at 50 kHz. Any write error latches the
 // display to that conservative speed until reboot.
 unsigned hz()const{return errors?50000:200000;}
 uint8_t lastError=0;
 template<class Bus> bool send(Bus &bus,uint8_t address,const uint8_t *buffer){return send(bus,address,buffer,[](){return true;});}
 template<class Bus,class Between> bool send(Bus &bus,uint8_t address,const uint8_t *buffer,Between between){
  if(valid&&!memcmp(sent,buffer,1024)){frames++;return true;}
  if(!bus.setClock(hz())){bus.setClock(50000);return failed(4);}
  bool ok=writeChunks(bus,address,buffer,between);
  if(!bus.setClock(50000))return failed(4);
  return ok;
 }
private:
 template<class Bus,class Between> bool writeChunks(Bus &bus,uint8_t address,const uint8_t *buffer,Between between){
  // Panel mounted upside down: highest RAM addresses appear at top left.
  for(int offset=1008;offset>=0;offset-=16){
   if(valid&&!memcmp(sent+offset,buffer+offset,16))continue;
   uint8_t page=offset/128,col=offset%128;
   uint8_t command[]={0x20,0x00,0x21,col,uint8_t(col+15),0x22,page,page};
   bus.beginTransmission(address);bus.write(uint8_t(0));bus.write(command,sizeof(command));
   uint8_t rc=bus.endTransmission();if(rc)return failed(rc);
   bus.beginTransmission(address);bus.write(uint8_t(0x40));bus.write(buffer+offset,16);
   rc=bus.endTransmission();if(rc)return failed(rc);
   memcpy(sent+offset,buffer+offset,16);
   if(!between())return failed(4);
  }
  valid=true;lastError=0;frames++;return true;
 }
private:
 bool failed(uint8_t code){valid=false;lastError=code;errors++;return false;}
};
