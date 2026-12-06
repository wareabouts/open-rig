#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
// Send at most one complete RFC 6455 client frame per pump. The SDK's WS
// sender writes its header and payload separately. Coalesce both in one TLS
// record here. This also leaves valid boundaries for incoming ping/pong.
struct WsTextUpload {
 static constexpr size_t maxPayload=1280;
 const char* spans[3]={};size_t sizes[3]={},total=0,offset=0;
 uint32_t began=0;bool active=false;
 int failure=0,lastRC=0,wireSize=0,lastErrno=0;
 void begin(const char* a,const char* b,const char* c,uint32_t now){
  spans[0]=a;spans[1]=b;spans[2]=c;total=offset=0;failure=lastRC=wireSize=lastErrno=0;began=now;
  for(int i=0;i<3;i++){sizes[i]=strlen(spans[i]);total+=sizes[i];}active=total>0;
 }
 // Return 0 when still pending, 1 when delivered, -1 on terminal failure.
 // Any uncertain partial write invalidates the socket. It is never replayed.
 template<class Ready,class Write,class Random> int step(uint32_t now,Ready ready,Write write,Random random){
  if(!active)return failure?-1:1;
  uint32_t age=now-began;
  if(age>=1200){failure=1;active=false;return -1;}
  lastRC=ready();if(!lastRC)return 0;
  if(lastRC<0){failure=2;active=false;return -1;}
  uint8_t frame[maxPayload+8];size_t count=total-offset;if(count>maxPayload)count=maxPayload;
  size_t pos=0;frame[pos++]=(offset?0x00:0x01)|(offset+count==total?0x80:0);
  if(count<126)frame[pos++]=uint8_t(0x80|count);
  else{frame[pos++]=0xfe;frame[pos++]=uint8_t(count>>8);frame[pos++]=uint8_t(count);}
  uint8_t* mask=frame+pos;random(mask);pos+=4;size_t skip=offset,copied=0;
  for(int i=0;i<3&&copied<count;i++){
   if(skip>=sizes[i]){skip-=sizes[i];continue;}
   size_t n=sizes[i]-skip;if(n>count-copied)n=count-copied;
   for(size_t k=0;k<n;k++){frame[pos+copied]=uint8_t(spans[i][skip+k])^mask[copied&3];++copied;}
   skip=0;
  }
  wireSize=int(pos+count);int budget=int(1200-age);if(budget>120)budget=120;
  lastRC=write((const char*)frame,wireSize,budget);
  if(lastRC!=wireSize){failure=3;active=false;return -1;}
  offset+=count;if(offset==total){active=false;return 1;}return 0;
 }
};
