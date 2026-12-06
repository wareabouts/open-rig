#pragma once
#include <memory>
#include <new>
#include <lwip/sockets.h>
#include "LocalStatusValues.h"
#include "SignedReport.h"
#include "LocalReportSchedule.h"

// Telemetry only. The destination address always comes from the authenticated
// TCP peer. Send each whole report once and leave lost samples behind.
class LatestLocalStatus {
 static constexpr size_t limit=1440;
 std::unique_ptr<char[]> packet;
 sockaddr_in target{};
 int fd=-1;
 uint32_t seq=0,last=0,setupAt=0;
 uint32_t peerAddress=0;uint16_t requestedPort=0;
public:
 LocalReportSchedule schedule;
 uint32_t sent=0,missed=0;int error=0;
 uint16_t port()const{return requestedPort;}
 void close(){
  if(fd>=0)::close(fd);fd=-1;packet.reset();seq=last=setupAt=0;schedule={};peerAddress=0;requestedPort=0;
 }
 void open(uint32_t address,uint16_t port){
  if(fd>=0||port<1024||!address)return;
  peerAddress=address;requestedPort=port;setupAt=millis();
  packet.reset(new(std::nothrow) char[limit]);if(!packet){error=ENOMEM;return;}
  fd=::socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP);if(fd<0){error=errno;packet.reset();return;}
  schedule.begin(millis());target.sin_len=sizeof(target);target.sin_family=AF_INET;target.sin_addr.s_addr=address;target.sin_port=htons(port);
 }
 void ack(uint32_t now){if(fd>=0&&sent)schedule.acknowledge(now);}
 template<class Sign> void send(const char* json,uint32_t now,Sign sign){
  if(fd<0&&requestedPort&&uint32_t(now-setupAt)>1000)open(peerAddress,requestedPort);
  if(fd<0||(last&&uint32_t(now-last)<schedule.udpInterval(now)))return;
  last=now;char* b=packet.get();
  int pos=snprintf(b,limit,"%lu|",(unsigned long)++seq);
  int start=pos+17;uint64_t layout;
  if(!localValues(json,b+start,limit-start-66,layout)){++missed;error=EMSGSIZE;return;}
  char id[17];snprintf(id,sizeof(id),"%08lx%08lx",(unsigned long)(layout>>32),(unsigned long)uint32_t(layout));
  memcpy(b+pos,id,16);b[pos+16]='|';
  int n=start+strlen(b+start);
  size_t len=finishSignedReport(b,limit,n,sign);
  if(len&&::sendto(fd,b,len-1,MSG_DONTWAIT,(sockaddr*)&target,sizeof(target))==ssize_t(len-1)){++sent;error=0;}
  else {++missed;error=len?errno:EINVAL;}
 }
};
