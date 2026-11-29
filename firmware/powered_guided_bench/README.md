# Offline powered diagnostic

This is a separate sketch for the November 28 harness. It does not change driver
current or microstep settings. The operator has confirmed prior power/driver checks.
Keep both driven wheels securely lifted through all powered moves. The final
manual-push step is performed on the floor with drivers disabled. No camera payload
or powered floor driving is included. The tested transistor-driven button LED may remain connected to the regulated
5 V supply, with its additional 1 kΩ series resistor. GPIO25 holds it OFF throughout
this motor diagnostic; follow the OLED instructions.

## Operator flow

1. Disconnect USB before reconnecting the buck OUT+ and applying battery power.
   This build assumes the previously verified 5 V buck output feeds VIN. Never
   connect the battery directly to VIN. Do not connect USB and the external 5 V
   source together for this test.
2. Mount/support the base with both wheels clear of the ground. On READY, hold
   the button for two seconds and release to acknowledge that setup.
3. Tap to begin the idle check. After ten seconds, RECORDED means its samples
   are saved. Tap for the next instruction, then tap again to start that step.
4. Left A, Left B, Right A, Right B each request 100 pulses at up to 100 pulses/s.
   A and B are electrical directions, not calibrated forward/backward.
5. Both A and Both B request 200 pulses at up to 200 pulses/s on each wheel.
   Depending on mounting, the two wheels may oppose each other. They stay lifted.
6. STOP TEST requests at most 800 pulses at up to 200 pulses/s. Press the button
   while it moves. Reaching the pulse/time bound without pressing records failure.
7. After STOP TEST, advance to PUSH TEST. With drivers disabled, lower the rig
   onto the floor. Tap to record up to 30 seconds while gently pushing forward,
   backward and through a turn. Tap to save early, or wait for RECORDED. Do not
   force a resistant drivetrain. This is the last test; no powered moves follow.
8. Tap after the final RECORDED screen to reach SAVED. Disconnect battery, then
   disconnect buck OUT+ from the VIN connection before reconnecting USB. Download
   the log. Do not rerun or flash another sketch before collecting it.

A press during any move stops immediately in software at the next loop check.
During ordinary moves this ends the test with a recorded operator-stop condition.
Holding two seconds while idle ends the test. Faults show LOCKED and preserve logs.
Remove battery power before investigating a locked run. A software stop is not a
physical power disconnect or proof of actual stopping distance.

## Pin map and limits

Left STEP16 / DIR2 / active-low ENABLE17; right STEP27 / DIR12 / ENABLE26.
OLED and left AS5600 SDA15/SCL4; right AS5600 SDA13/SCL14. Both buses 50 kHz.
Button C32 LOW, NO33 INPUT_PULLUP. LED25 is an output held LOW, keeping the transistor-driven LED off.
Drivers are disabled in setup and between all steps. Reset-time levels still depend
on the physical wiring/pull-ups; firmware cannot control boot strapping intervals.

The sampler reads raw angle, magnet flags, AGC and magnitude from both encoders
about every 50 ms. Both sensors must be healthy and younger than 250 ms to move.
Read/field failure, buffer overflow, a deadline or no observed encoder movement
locks the run. Motion uses bounded software pulses with no catch-up bursts. Sensor
transactions introduce timing variation; maximum pulse gap is recorded. This is a
wiring/response diagnostic, not a smooth-motion controller or speed calibration.
The loop does no flash or OLED writes while the motors are enabled.

## Persistent records

LittleFS uses the default ESP32 partition at 0x290000, size 0x160000. No automatic
format or erase occurs at boot. Before initial setup, the complete original flash
was backed up under `runs/powered-preparation-20261128/flash-before.bin`.

Every stage-start record is flushed before enabling outputs. Detailed samples are
buffered in RAM during the short move, then written and flushed with outputs disabled.
This avoids flash pauses disrupting motion. Completed stages survive battery removal.
A sudden power cut can lose samples from the current stage; its durable stage-start
and active marker identify the interrupted run. There is no automatic continuation
or overwrite. Full raw traces remain local and excluded from Git.

Serial commands at 115200, newline-terminated:

- STATUS reports firmware, saved state, sensor health and current enable levels.
- INIT_STORAGE formats only if mounting failed, explicitly during initial USB setup.
- SELFTEST writes and reads a separate storage test file. VERIFY_STORAGE reads it
  without rewriting it, allowing a reset-persistence check.
- PREPARE authorizes a new guide only when no run or active marker already exists.
- EXPORT streams the original log with declared byte count and an end marker.

There is deliberately no serial command to start motors or erase an existing run.
The preparation and export commands do not require battery power. The guide starts
only through the physical hold-and-release confirmation.

Download after battery removal with:

```sh
.venv/bin/python diagnostics/powered_bench.py --port /dev/cu.usbserial-0001
```

The downloader validates export length, saves original bytes and a SHA-256 digest,
and derives a report without modifying board storage. Replay with `--replay PATH`.
Reports distinguish incomplete runs, malformed lines, read/field faults, reported
pulse counts and encoder motion. They do not infer voltage, current, torque,
absolute distance, forward sign or mechanical accuracy from the available sensors.

The manual_push stage records both raw encoders and magnet health at about 20 Hz,
with zero commanded steps. It checks teach-pose recording inputs, not calibrated
XY pose or playback accuracy. Wheel direction, gearing, wheel diameter, axle width
and slip still need calibration. Push slowly enough to avoid ambiguous encoder
wraps between samples. Up to 30 seconds are buffered; disconnecting power during
the step loses that unfinished buffer. Completed steps are retained.
