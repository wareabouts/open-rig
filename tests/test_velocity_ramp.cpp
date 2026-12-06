#include "../firmware/gimbal_usb_bridge/VelocityRamp.h"
#include <cassert>
#include <cstdio>
bool near(float a,float b) { return std::abs(a-b)<.01f; }
int main() {
  VelocityRamp r;
  for(int i=0;i<5;i++) r.step(20,0,60);
  assert(near(r.pan,10));
  for(int i=0;i<5;i++) r.step(20,0,60);
  assert(near(r.pan,20));
  r.step(0,0,400); assert(near(r.pan,10));
  r.step(0,0,400); assert(r.stopped());
  r.step(20,0,600);
  r.step(-20,0,400); assert(near(r.pan,10));
  r.step(-20,0,400); assert(r.stopped());
  r.step(-20,0,300); assert(near(r.pan,-10));
  r.reset();
  for(int i=0;i<20;i++) { r.step(12,16,60); assert(std::hypot(r.pan,r.tilt)<=20.01f); }
  assert(near(r.pan,12)&&near(r.tilt,16));
  r.accelerationMs=r.decelerationMs=0;
  r.step(0,0,60); assert(r.stopped());
  r.step(20,0,60); assert(near(r.pan,20));
  r.reset(); assert(r.stopped());
  puts("Velocity ramp timing, reversal, diagonal, zero-duration and reset checks passed.");
}
