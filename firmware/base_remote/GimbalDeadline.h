#pragma once
#include <stdint.h>

namespace GimbalDeadline {
 enum Stage {Search,Link,Verify};
 constexpr uint32_t budget(Stage s){return s==Search?10000:s==Link?15000:10000;}
 inline uint32_t remaining(Stage s,uint32_t began,uint32_t now){
  uint32_t elapsed=now-began;
  return elapsed<budget(s)?budget(s)-elapsed:0;
 }
}
