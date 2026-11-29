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
A healthy app connection makes manual controls ready without moving the wheels.
The physical button cancels the move and blocks readiness while held. After
release, a new direction press is required. Both encoders, timer, OLED and a
recent controller heartbeat are required. LED on means ready.

## Operator flow

1. USB only, battery and buck OUT+ disconnected: provision a password-protected
   local 2.4 GHz network in the existing ESP32 connection settings. Passwords and
   pairing keys are excluded from journals. Firmware starts stopped; app heartbeats establish readiness.
2. Disconnect USB transport and cable before restoring battery/buck power.
   Laptop/phone stay on the same network. Search/select the paired rig, or use
   its OLED IP and rig ID in manual connection settings.
3. Switch the existing controls to Live base, open Wheel directions in Settings, and lift both wheels. The controls become ready on connection.
   Hold each wheel's forward test. Check actual side and forward rotation.
4. If needed, flip that side's forward DIR choice and Apply directions. This
   stops the rig before saving. Repeat the wheel checks. Once both are
   verified, tick both confirmations and Confirm both checked. Confirmation
   also stops and saves in one action. Directions and confirmation persist in
   NVS across power cycles; repeat checks after rewiring or mechanical changes.
5. Stop before lowering onto a clear floor. Hold direction
   buttons or WASD. Release stops commands immediately. Speed is
   bounded by the firmware-advertised timer limit, currently 10,000 STEP pulses/s per wheel; single-wheel tests use 100 pulses/s.
   Rates are not m/s or calibrated wheel rotation. Initial limit is for checking
   signs, steering and communications, not a high-speed performance characterization.

## Execution and stop behavior

DriveLease.h enforces a random arm nonce, strictly increasing hold IDs,
per-hold update sequences, 400 ms update expiry and per-mode rate limits. Stale
commands cannot revive a released hold or cross a Stop/reconnect boundary.
BSTART is followed by B updates; it produces no movement by itself.
BEND immediately zeroes outputs. STOP ends the session; a healthy heartbeat
establishes a new nonce. The browser cancels held keys when that nonce changes,
and the bridge rejects updates belonging to the old session. Readiness can
return automatically, but movement requires a fresh press.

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
loss, heartbeat expiry (800 ms), Stop or control expiry cancels the hold.
Healthy reconnection restores readiness, never the old move.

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

## Connected driving and serial fault recovery, November 28

The battery/Wi-Fi session repeatedly reported `Serial command too long`, rotating
the enable ticket before the UI could use it. The USB-only test had missed this.
`connected-drive-v4` discards inactive UART input while authenticated Wi-Fi owns
control. Its bounded serial parser drops malformed lines through the next newline
instead of interpreting a truncated suffix. Enable is no longer an operator step.

Firmware reports serial ignored-byte/invalid-line counts, rejected commands,
stop count/last reason, physical-stop state, OLED health/errors and encoder health.
The bridge records these in its existing JSONL journal. Wheel directions settings
include Connection diagnostics, and active faults appear beside the controls.
No diagnostic stores Wi-Fi credentials. Logs supplement visible recovery advice.

Automated regression: `node --test tests/base-live.test.mjs` checks cancellation
across session changes. `tests/test_base_remote.py` compiles the real serial parser,
lease and pulse timer to exercise noise, truncated commands, stale holds and timeouts.
Stationary hardware regression: with motor power disconnected and bridge disconnected,
run `.venv/bin/python research/check_base_connection.py --motor-power-disconnected`.
It uses paired Wi-Fi plus USB, injects UART noise, checks ready/Stop/reconnect and
old-command rejection, and records frames to `runs/connected-drive-check.jsonl`.
It never sends velocity commands. This does not replace loaded driving tests.

The base firmware network sender also uses a bounded pending-frame buffer.
Partial writes and temporary EAGAIN preserve the unsent suffix; a stalled frame
expires after 800 ms. Telemetry skips enqueueing while a previous frame is pending.
Network drop count/reason are reported. A C++ regression covers partial writes,
EAGAIN, fatal write errors and expiry. This was added after an app Wi-Fi check
revealed connection resets; their precise original network cause was not captured.

Final verification: 69 JavaScript and 35 Python/C++ checks passed. The stationary
hardware script passed with 10,245 injected UART bytes, 5,085 received/ignored
bytes, 45 seconds of sustained authenticated Wi-Fi readiness, Stop, old-command
rejection, fresh zero-rate hold acceptance and disconnect stopping. App diagnostics
showed healthy encoders/OLED, zero invalid serial lines, and the recorded Stop.
The board was USB-powered with motor power disconnected; battery-powered loaded
driving remains an operator check. No wheel-rate commands were sent by the agent.

## Onboard recording and speed range, November 28

Build `recorded-drive-v5` advertises `max_step_rate: 10000`. The live slider uses
that capability, defaults to 200 and never raises an already selected speed on
reconnect. Older firmware retains the 200 limit. Single-wheel direction checks
remain at 100. The 20 kHz timer permits at most 10,000 pulses/s with a full low
tick between pulses. This is a pulse-generation ceiling, not measured loaded
motor performance. Acceleration remains 400 pulses/s²; release and faults stop
immediately. Host C++ tests exercise maximum-rate pulses and physical-stop logic.

`BaseFlightRecorder.h` mounts LittleFS without formatting it. It writes boot/reset
reason, boot ID, drive starts, releases and stops to `/base-events.jsonl`, rotating
to `/base-events.previous.jsonl` at 64 KiB. Files from earlier diagnostics are
untouched. A 32-sample RAM ring records rates, raw unwrapped counts and health bits
at up to 4 Hz; it is flushed after outputs are disabled. Start records are flushed
before outputs are enabled. No flash writes occur during an active moving hold.
An abrupt power cut can lose the unsaved tail. Mount/write failures are explicit
in telemetry/UI. The log contains no network credentials.

Disconnect the bridge, leave motor power off and use USB to download:
`.venv/bin/python research/read_base_logs.py --output runs/base-onboard.jsonl`.
The `BLOG` USB command is accepted only outside a hold and outside Wi-Fi ownership.
It leaves outputs off. Log extraction validates its begin/end markers and skips
incomplete records from interrupted writes. Files survive subsequent firmware uploads.

USB telemetry now uses a bounded nonblocking buffer and is suppressed while Wi-Fi
owns control. Firmware reports maximum main-loop and command-update gaps. Stale
updates after a Stop no longer overwrite its original reason with another Stop.
`research/check_base_stream.py --motor-power-disconnected` sends zero-rate updates
at the actual 75 ms app cadence plus 200 ms heartbeats, and checks Stop latency.
A 60-second attempt reproduced a control timeout after about 33 seconds; telemetry
showed 250–290 ms received-command gaps despite the 75 ms sender cadence. Wi-Fi
modem sleep is disabled for the next comparison; this does not relax timeouts.

The next hardware run reproduced an outgoing-network failure with the ESP32 still
running. Modem sleep alone did not eliminate it. TCP_NODELAY is now explicit on
the laptop, and network diagnostics include errno, queued bytes and frame age;
network stop reasons are persisted locally. A later 45-second full-rate run passed
with Stop acknowledged in 237 ms. The intermittent battery dropout is not yet
proven resolved by these changes. Do not treat a passing stationary run as loaded
or field reliability certification.

Downloaded `runs/base-onboard-before-reset.jsonl` contained 41 records spanning
three boots, including the reproduced control timeout and preceding 32 samples.
Recorder tests cover mount/write failures, ring overwrite, rotation and preservation
of `/powered.jsonl`. Current automated checks: 71 JavaScript and 37 Python/C++.

The final 90-second stream retained its session without a hold interruption, but
Stop acknowledgement measured 524 ms and failed the test's 500 ms bound. This is
host-observed acknowledgement latency, not a measurement of physical stopping.
Keep this failed check as an outstanding responsiveness issue. Final onboard
records were downloaded to `runs/base-onboard-final.jsonl`.

## Responsiveness follow-up, November 28

`responsive-drive-v6` publishes the stopped logical state immediately after
motor outputs are disabled, before saving the recorder's samples to flash.
Previously the synchronous flash write happened before `drive.stop()` and the
next status report. The regression compiles the actual `stop()` function and
asserts that outputs, session state and feedback change before the recorder is
called; it failed on the previous implementation and passes with this change.
Motor deadlines remain 400 ms. No timeout was relaxed to make a test pass.
Telemetry also includes the device's stop timestamp, Wi-Fi RSSI and sleep mode.

The timed pre-change 90-second run passed, but showed a 431 ms host receive gap
between reports generated 104 ms apart. Host command sends stayed within 85 ms
and write calls took at most 2 ms. This identifies Wi-Fi-path delivery jitter
separately from the flash-before-feedback ordering fault; it does not identify
the cause of the earlier battery disconnect.

After the fix, 20 ten-second command-stream cycles passed over Wi-Fi while USB
powered the rig and motor power was disconnected. Stop acknowledgements were
13–121 ms. Across 1,964 status frames there were zero network drops, rejected
commands or OLED errors; onboard recording remained healthy. RSSI at each stop
was -50 to -56 dBm, and sleep mode was 0. Use `--cycles` to repeat the hardware
check. The timing sidecar records actual host send times and write durations.

`research/check_base_app_stream.py --motor-power-disconnected` exercises the
running application's HTTP endpoints, bridge watchdog, Wi-Fi transport and
end-hold/Stop sequence. It requests only zero wheel rates, saves status snapshots
and fails on update errors, unexpected stops or Stop acknowledgements above
500 ms. This complements the direct transport test rather than bypassing the
application path.

The completed app-level run (`runs/base-app-responsive-v6-repeat.jsonl`) passed
three 60-second holds at the normal 75 ms command cadence. App Stop acknowledgement
was 158, 149 and 131 ms; the slowest update HTTP request was 12 ms. Across 695
snapshots, status age remained below 222 ms. Network drops stayed constant at two
intentional earlier test disconnects; rejected commands, OLED errors and recorder
errors remained zero. The preceding run passed its first minute but exposed an
old-snapshot comparison in the test between cycles; the repeated run excludes
snapshots older than the current cycle's baseline. The direct and app tests now
pass the previously failing 500 ms Stop-feedback bound. Automated checks passed:
71 JavaScript tests and 38 Python/C++ tests.

These checks were stationary and USB powered. The original battery-run failure
was not reproduced during this follow-up, so they establish responsiveness in
this setup, not the absence of battery-power or motor-related interference.

USB extraction saved 588 onboard records in
`runs/base-onboard-responsive-v6.jsonl`, spanning test boot 8 and subsequent USB
boot 9. All three app cycles retained their start, release and Stop records after
that reset; there were no timeout, expiry, send-errno or fault events in the
retained log. The recorder's two-file rotation bounded the retained history as
intended. The app was returned to USB after extraction.

## Encoder recovery and I2C isolation, November 28

The next battery test reproduced a left I2C read failure at boot 11 uptime
28,829 ms. Right feedback remained available. Driving resumed, then telemetry
ended at 34,397 ms. `runs/base-onboard-battery-failure.jsonl` retained 614 records,
including the encoder stop and the next hold, but no final timeout/disconnect
record. Its unsaved tail was lost on power removal. This does not establish
whether the subsequent freeze was a bus stall, a controller-wide fault or power.

`recovering-drive-v7` changes the confirmed single-read shutdown behavior:

- `EncoderFeedback.h` permits manual driving while each wheel's last valid
  reading is less than 500 ms old. A failed read increments diagnostics and queues
  a local warning without cancelling the hold. Recovered samples accumulate the
  shortest wrapped angle delta from the last valid sample. Any missed sample
  marks position continuity uncertain: multi-turn movement across a gap cannot
  be reconstructed uniquely from a single-turn encoder. Do not use these counts
  as a validated playback reference.
- `BaseSensorIo.h` owns both Wire buses and the OLED on a separate task. The
  control loop only copies a bounded snapshot under a short critical section.
  No I2C transaction or bus mutex wait occurs on the driving/network loop.
  A stuck sensor task therefore cannot block network/button processing. After
  sustained stale readings the hold ends, the network remains available, and
  the user can start a new hold after recovery. The former hold never restarts.
- OLED errors are reported and retried without disabling manual driving.
- The recorder queues gap/recovery notes in RAM during motion and persists them
  on release/Stop. The bounded note queue exposes dropped-note count. Sustained
  sensor faults save the active I2C phase and elapsed time before the Stop event.
  Read failures and invalid magnet status now have separate diagnostic codes.
- Inactive UART noise during the first 800 ms of boot no longer counts as an
  active USB controller: a real USB heartbeat must have been seen first.

A regression using the original `sample()` call site failed on a single missed
read. The updated call-site test covers recovery, wrapped delta, uncertain
position and a stale worker snapshot. On actual USB-powered hardware, a temporary
`BASE_FAULT_TEST` build injected a missed left read and a 1.5-second I2C worker
stall. The first retained its session; the second stopped on stale readings while
Wi-Fi telemetry continued, with maximum gap 134 ms. Readings then recovered.
`research/check_base_sensor_recovery.py` reproduces these checks. Injection
commands are compiled out of the normal firmware and verified absent from its
binary. This tests containment of an I2C stall, not proof that I2C caused the
original battery freeze.

Verification: 72 JavaScript and 40 Python/C++ checks passed. The normal build
passed two 60-second app-level holds with no drops, rejected commands, encoder
errors or OLED errors. Maximum observed status age was 192 ms; Stop feedback was
246 and 351 ms. A final 30-second run after adding timeout-note details passed
with Stop feedback at 199 ms and maximum HTTP update time 8 ms. All wheel-rate
commands were zero and motor power was disconnected. The normal binary contains
neither fault-injection command. `runs/base-onboard-recovery-tests.jsonl` retained
706 records including both injected gap/recovery pairs after a reset. The running
app's expanded diagnostics were visually checked against v7 Wi-Fi telemetry.


## RC ramps and battery evidence, November 28

Battery boot 19 on `recovering-drive-v7` ran about 2.5 minutes of driving without
network drops, rejected commands or fault stops. Laptop capture is
`runs/20261129T064348Z-battery-watch.jsonl`. Peak sampled pulse rate was 3113/s.
44 encoder issues recovered without stopping; position continuity remains
uncertain. The bounded onboard note queue dropped two detailed notes, while
aggregate counters and laptop samples retained the failures.

The former fixed 400 steps/s² ramp required five seconds to reach 2000/s and
25 seconds to reach 10000/s. The observed short holds mostly ended before reaching
high selected speeds. Clean high-rate intervals had median encoder-count/pulse
ratios around 1.27 left and 1.26 right, near the prior 16-microstep/200-full-step
setup's 4096/3200 ratio. This is supporting evidence of tracking during those
intervals, not calibrated physical speed or proof of maximum motor speed.

`smooth-drive-v8` adds `DriveRamp.h` and the `rc_smoothing` capability. Live RC
Start ramp and Release ramp each span 0–2000 ms, default 1000/300. Start describes
zero to selected pulse rate; a full release ramps from the current rates to zero
in the release duration. Steering/speed reductions use the release slew rate;
reversals brake through zero before accelerating. Ramp preferences persist in
browser storage and are sent per hold, separate from simulated motion settings.

Extended `BSTART nonce hold mode start_ms release_ms reference_rate` atomically
starts a configured hold; the original three-argument command retains the old
ramp for older clients and wheel checks. Explicit `BRELEASE nonce hold` applies
only to the matching active hold and closes its command lease. Duplicate/stale
releases cannot extend movement. A new hold can pick up the current release
velocity. `BEND`, Stop, physical button, cancelled pointer, lost focus, connection
loss and expired control updates bypass smoothing. During release the timer's
independent deadline is release duration plus 50 ms; physical Stop remains checked
on every timer tick. Browser heartbeat and sensor-health stops remain active.

The app sends its first rate update as soon as start returns. Firmware queues the
start event in RAM instead of synchronously writing flash before every press.
Release samples/notes flush after outputs stop and 500 ms of idle time. Another
hold defers this flush; Stop flushes after publishing the stopped state. Sudden
power loss can still lose the RAM tail. Idle flash work can still briefly delay a
subsequent incoming command; it is not performed during a release ramp.

Telemetry now includes requested left/right rates and release state beside
actual generated pulse rates. These are not measured wheel speeds. The
`research/check_base_ramps.py --motor-power-disconnected` check deliberately
requests nonzero pulses and must only run with all driver power disconnected.

Verification: 73 JavaScript and 43 Python/C++ checks passed; the firmware compiled
and was installed over USB with battery and buck OUT+ disconnected. On hardware,
`runs/base-ramps-v8-verified.jsonl` confirmed a one-second ramp to 2000 steps/s,
300 ms release with stopped feedback at 410 ms, re-press during deceleration,
and Stop interruption feedback at 36 ms. Withheld control updates stopped in
373 ms via the bridge watchdog. An initial check expected the firmware timeout
message, but the bridge correctly ended the hold first; the check now accepts
that explicitly logged path. These were STEP-pulse tests with unpowered drivers,
not motor/load performance tests. Six recoverable left encoder errors occurred
across the initial USB-powered checks; no rejected commands or OLED errors.

A further 30-second app-level Wi-Fi hold passed with no new network drops,
encoder errors or rejected commands. Maximum HTTP update time was 9 ms and
Stop feedback 50 ms. `runs/base-onboard-battery-v7-success.jsonl` saved 855 records,
including 549 from battery boot 19 with all 30 start/release pairs. A subsequent
USB extraction, `runs/base-onboard-smoothing-v8.jsonl`, confirmed persisted v8
ramp settings, release requests and samples after reset. Driver microstepping
was not changed; loaded acceleration and release feel await the next battery run.

The running app was returned to USB, showing Ready, 25–10000 steps/s, enabled
ramp sliders and zero output. The Immediate label and restoration to 1.00 s were
checked in-app. Screenshot: `output/base-rc-ramps-v8.jpg`. No driver power was
connected during these checks.
