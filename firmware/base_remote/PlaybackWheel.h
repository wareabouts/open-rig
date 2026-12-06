#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>

// Per-wheel feedback and rate shaping. Position trim has limited authority so
// a delayed reading cannot turn into a full-speed correction on the next tick.
class PlaybackWheel {
  float demand = 0;
  float rate = 0;
  int64_t lastProgress = 0;
  uint32_t progressAt = 0;

public:
  void reset(uint32_t now, int64_t count) {
    rate = demand = 0;
    progressAt = now;
    lastProgress = count;
  }

  int update(float feedForward, float error, float countsPerPulse, uint32_t elapsedMs) {
    float trim = fmaxf(-550, fminf(550, 2.5f * error));
    float target = fmaxf(-2400, fminf(2400, (feedForward + trim) / countsPerPulse));
    float dt = fminf(elapsedMs, 50) * .001f;
    // Slew the demand, then round its acceleration changes over 100 ms.
    float step = 1600 * dt;
    demand += fmaxf(-step, fminf(step, target - demand));
    rate += dt / (.1f + dt) * (demand - rate);
    return int(lroundf(rate));
  }

  bool stalled(uint32_t now, int64_t count) {
    if (fabsf(rate) < 100 || llabs(count - lastProgress) >= 4) {
      lastProgress = count;
      progressAt = now;
    }
    return now - progressAt >= 3000;
  }
};
