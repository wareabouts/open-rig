#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
// One bounded frame. A partial nonblocking send must retain its unsent suffix.
struct PendingNetworkWrite {
 int lastError=0;char data[2048];size_t size=0,offset=0;uint32_t started=0;
 bool pending()const{return offset<size;}
 void clear(){size=offset=0;}
 bool queue(const char* text,size_t length,uint32_t now){
  if(pending()||length>sizeof(data))return false;
  lastError=0;memcpy(data,text,length);size=length;offset=0;started=now;return true;
 }
 template<class Send> bool flush(Send send,uint32_t now){
  if(!pending())return true;
  if(uint32_t(now-started)>800){lastError=ETIMEDOUT;return false;}
  int n=send(data+offset,size-offset);
  if(n<0){int e=errno;if(e==EAGAIN||e==EWOULDBLOCK||e==EINTR)return true;lastError=e;return false;}
  if(n==0||size_t(n)>size-offset){lastError=ECONNRESET;return false;}
  offset+=n;if(offset==size)clear();return true;
 }
};
