#pragma once
#include <stddef.h>
// The authenticated Wi-Fi owner is the only command source during its session.
// USB UART noise must not reset that session or turn a truncated suffix into a command.
struct SerialCommandBuffer {
 enum Result { None, Complete, Invalid };
 unsigned long ignored=0,invalid=0;
 char text[769] = {}; size_t length=0; bool discard=false;
 Result feed(char c, bool wifiOwns) {
  if(wifiOwns){ignored++;length=0;discard=false;return None;}
  if(c=='\r')return None;
  if(c=='\n'){
   if(discard){discard=false;length=0;return None;}
   text[length]=0;length=0;return Complete;
  }
  if(discard)return None;
  if(c<32||c>126||length>=sizeof(text)-1){invalid++;length=0;discard=true;return Invalid;}
  text[length++]=c;return None;
 }
};
