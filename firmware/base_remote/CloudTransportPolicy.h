#pragma once
#include <stdint.h>

// ESP-IDF applies the socket timeout per blocking transport operation. Once TLS
// connects, switch to the request timeout before sending headers or reading data.
struct CloudTransportPolicy {
 static constexpr int authMs=4500,connectMs=2400,readMs=1200,writeMs=1000;
 static constexpr uint32_t firstRetryMs=300,repeatRetryMs=900;
 static int timeout(bool token,bool connected,bool writing){
  return token?authMs:!connected?connectMs:writing?writeMs:readMs;
 }
 uint8_t readsNeeded=0,writeFailures=0;
 uint32_t lastFailedWrite=0;
 void afterRead(bool ok){if(!ok)readsNeeded=2;else if(readsNeeded)--readsNeeded;}
 bool mayWrite(uint32_t now)const{
  return !readsNeeded&&(!writeFailures||now-lastFailedWrite>=(writeFailures==1?firstRetryMs:repeatRetryMs));
 }
 void afterWrite(bool ok,uint32_t now){
  if(ok){writeFailures=0;return;}
  if(writeFailures<2)++writeFailures;
  readsNeeded=2;lastFailedWrite=now;
 }
};
