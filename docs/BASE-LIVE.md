# Live base bench control — November 28, 2026

The existing Remote Control controls, switched from Simulated to Live base, is the first manual base executor.
The surrounding route preview, Posed Path, Return Home, teaching and autonomous
following remain simulated or gated. This firmware has no BLE gimbal controller.
Physical stop/manual encoder evidence: research/STOP-PUSH-FOLLOWUP-2026-11-28.md.
Those checks used the preceding diagnostic, not this new timer/Wi-Fi executor.

## Hardware map

User reported diagnostic left/right reversed. Physical left/right here are viewed
from behind, facing forward between the two driven legs:

| Physical side | STEP | DIR | active-low EN | Encoder SDA / SCL |
| --- | --- | --- | --- | --- |
| Left | 27 | 12 | 26 | 13 / 14 |
| Right | 16 | 2 | 17 | 15 / 4 |

OLED shares right encoder bus 15/4, rotation 180 degrees. Button C32 LOW / NO33
pull-up, transistor LED25; extra LED-series resistor retained with regulated 5 V.
Click Enable driving in the app to arm without movement. The physical hold
remains an optional shortcut; any press while armed stops/disarms. A held stop press cannot re-arm on release. Both encoders, timer
OLED and a recent controller heartbeat are required for arming. LED on means armed.

## Operator flow

1. USB only, battery and buck OUT+ disconnected: provision a password-protected
   local 2.4 GHz network in the existing ESP32 connection settings. Passwords and
   pairing keys are excluded from journals. Firmware starts disarmed.
2. Disconnect USB transport and cable before restoring battery/buck power.
   Laptop/phone stay on the same network. Search/select the paired rig, or use
   its OLED IP and rig ID in manual connection settings.
3. Switch the existing controls to Live base, open Wheel directions in Settings, and lift both wheels. Click Enable wheel checks.
   Hold each wheel's forward test. Check actual side and forward rotation.
4. If needed, flip that side's forward DIR choice and Apply directions. This
   stops the rig before saving. Enable wheel checks and repeat. Once both are
   verified, tick both confirmations and Confirm both checked. Confirmation
   also stops and saves in one action. Directions and confirmation persist in
   NVS across power cycles; repeat checks after rewiring or mechanical changes.
5. Stop before lowering onto a clear floor. Click Enable driving. Hold direction
   buttons or WASD. Release stops commands immediately. Speed is
   capped at 200 STEP pulses/s per wheel; single-wheel tests use 100 pulses/s.
   Rates are not m/s or calibrated wheel rotation. Initial limit is for checking
   signs, steering and communications, not a high-speed performance characterization.

## Execution and stop behavior

DriveLease.h enforces a random arm nonce, strictly increasing hold IDs,
per-hold update sequences, 400 ms update expiry and per-mode rate limits. Stale
commands cannot revive a released hold or cross a re-arm boundary. The authenticated enable API requires a current one-use enable ticket.
Stop invalidates that ticket, so a delayed enable cannot undo a later Stop. BSTART is followed by B updates; it produces no movement by itself.
BEND immediately zeroes outputs while preserving arm state. STOP disarms.

The hardware timer runs a 50 µs pulse tick with separate wheel accumulators and
50 µs STEP high pulses. It checks raw stop contact and a 400 ms control deadline
without relying on the main loop. Direction changes get a setup tick before STEP.
Startup is disabled; reset-time behavior still depends on hardware pull-ups.
Target changes ramp at 400 STEP pulses/s². Release/Stop and faults are immediate,
not cinematic deceleration. Driver disable does not guarantee physical braking.

Both AS5600 channels read at approximately 20 Hz / 50 kHz I2C. Invalid magnet/read
status or stale sensors blocks/stops motion. These are validity checks, not
closed-loop stall/slip detection. Raw counts unwrap by shortest delta; no measured
world pose is claimed. OLED transfers happen only outside active holds. Network
loss, heartbeat expiry (800 ms), Stop or control expiry requires clicking Enable driving again.

The bridge journals reported encoder counts, target/current rate status and hold
lifecycle in runs/*-usb-web.jsonl. Data are live laptop journals, not offline flash
recording. Existing /powered.jsonl and /followup.jsonl are untouched. Default
ESP32 partition layout is retained, unlike the larger combined gimbal build.

## Modules and protocol

- firmware/base_remote/: standalone base-only firmware, DriveLease and a frozen
  copy of RigNetwork.h from the existing gimbal bridge. Keep authentication fixes
  synchronized across both copies until shared firmware includes are extracted.
- base_remote.py: authenticated local API validation and browser gesture lease.
- usb_bridge_server.py: /api/base dispatch and base watchdog, existing USB/Wi-Fi.
- usb_web/base-live.js: live hold lifecycle and wheel-direction settings.
  studio.js routes the existing D-pad/WASD and speed slider here only in Live base mode.
  Simulation, home and capture controls cannot command the hardware.

Base reports protocol 3, firmware base-remote-v1, gimbal unavailable and base true.
BSTART arm hold mode (1 drive / 2 left / 3 right), B arm hold seq left right,
BEND arm hold; BENABLE enable_id enables controls without moving; BCONFIG leftForwardHigh rightForwardHigh confirmed only disarmed.
HELLO, HEARTBEAT, STOP, DISCONNECT and USB WIFI provisioning retain bridge semantics.
Raw motor commands are accepted only from the authenticated Wi-Fi owner or USB
when no network owner exists. USB STOP remains available regardless of ownership.

## Verification and remaining gates

Host tests execute the actual firmware lease and timer callback: late start after
release, stale nonce, stale/out-of-order updates, cross-wheel test rejection, rate
bounds, raw button stop and timer deadline with no main loop. Bridge tests cover
readiness, configuration and update expiry. Existing planner/bridge tests remain
required. Compile with esp32:esp32:esp32 on Arduino ESP32 3.3.12.

Before claiming physical drive validation: verify actual wheel mapping/directions,
physical button stop under this executor, release stop, browser-close and network
loss stop with wheels lifted, then low-speed floor steering. USB healthy telemetry
alone does not validate these. Wi-Fi authentication/discovery and live battery
motion must be recorded separately as observed. Calibrated odometry, measured
speed, loaded traction, pose recall and gimbal integration are future work.

## Driving UI repair, November 28

The mode selector has separate Simulated and Live base positions above the
controls. Selecting Live base starts at 25 steps/s; changing workspace or
reloading never restores a live hold. Unsupported gimbal/home/capture controls
are hidden in live base mode. Input errors appear beside the drive controls.
WASD remains available with the base speed range focused, but not while typing
into text fields or using modifier shortcuts.

A regression in the original integration shadowed the speed slider with a local
`speed` variable, throwing before the first wheel-rate update. Single-wheel
checks bypassed that branch. `node --test tests/base-live.test.mjs` reproduces the
actual module's hold/update path with a fake transport, checks forward/turn
rates and release/mode-change stopping, and exercises the studio keyboard
handler with slider and text-field focus. No real movement is sent by these tests.

Build app-enable-v3 adds on_screen_enable and enable_id telemetry. The bridge
configuration action sends STOP before BCONFIG, and saves the combined direction
and confirmation bits in one NVS value. Startup always remains stopped.

USB verification on November 28: app-enable-v3 accepted an enable command without motion, rejected its old enable ticket after Stop, and preserved the operator-confirmed LOW/LOW wheel directions across reset. Restart remained stopped. OLED status was healthy throughout. Evidence: `runs/app-enable-20261128.jsonl`.
