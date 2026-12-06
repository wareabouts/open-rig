#pragma once
#include <cmath>

// Vector slew limiter: times describe zero-to-selected-limit and back to zero.
struct VelocityRamp {
  float pan = 0, tilt = 0;
  float limit = 20;
  unsigned accelerationMs = 600, decelerationMs = 800;
  void reset() { pan = tilt = 0; }
  bool stopped() const { return std::hypot(pan, tilt) < .01f; }
  void step(float targetPan, float targetTilt, unsigned elapsedMs) {
    float current = std::hypot(pan, tilt), target = std::hypot(targetPan, targetTilt);
    bool reversing = pan*targetPan + tilt*targetTilt < 0;
    bool braking = target < current || reversing;
    if (reversing) targetPan = targetTilt = 0; // Brake before changing direction.
    float dx = targetPan-pan, dy = targetTilt-tilt, distance=std::hypot(dx,dy);
    unsigned duration = braking ? decelerationMs : accelerationMs;
    float amount = duration ? limit*elapsedMs/duration : distance;
    if (distance <= amount || distance < .001f) { pan=targetPan; tilt=targetTilt; }
    else { pan+=dx*amount/distance; tilt+=dy*amount/distance; }
  }
};
