#pragma once
#include <stdint.h>
#include <stdlib.h>
// Main-loop protocol state. Physical arm nonce and increasing hold IDs reject
// delayed commands after Stop, reconnect, release, or re-arming.
struct DriveLease {
 static constexpr int maxRate=10000;
 bool armed=false, calibrated=false, holding=false;
 uint32_t nonce=0,id=0,seq=0,updated=0;int mode=0,left=0,right=0;
 void stop(){armed=false;holding=false;left=right=0;}
 void arm(uint32_t n){stop();armed=true;nonce=n;id=seq=0;}
 bool start(uint32_t n,uint32_t next,int m,uint32_t now){
  if(!armed||n!=nonce||holding||next<=id||m<1||m>3||(m==1&&!calibrated))return false;
  id=next;seq=0;mode=m;holding=true;updated=now;left=right=0;return true;
 }
 bool update(uint32_t n,uint32_t hold,uint32_t order,int l,int r,uint32_t now){
  if(!armed||!holding||n!=nonce||hold!=id||order<=seq)return false;
  if(uint32_t(now-updated)>=400||abs(l)>maxRate||abs(r)>maxRate||(mode==2&&(r!=0||abs(l)>100))||(mode==3&&(l!=0||abs(r)>100))){stop();return false;}
  seq=order;updated=now;left=l;right=r;return true;
 }
 void end(uint32_t n,uint32_t hold){if(n==nonce&&hold>=id){id=hold;holding=false;left=right=0;}}
};
